"""Reproducible, session-held-out evaluation, separate from deployed models."""
import csv
import html
import json
import random
from pathlib import Path
from tempfile import TemporaryDirectory, mkdtemp

from .dataset import HEADER, LABELS, data_dir
from .features import SCHEMA_VERSION
from .ml import train


def demo_dataset(path):
    """Synthetic overlapping feature distributions; not recorded human data."""
    rng = random.Random(42)
    with Path(path).open("w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle)
        writer.writerow(HEADER)
        for session in range(8):
            shift = rng.uniform(-.035, .035)
            for label in LABELS:
                center = .34 if label == "upright" else .23
                for _ in range(30):
                    ratio = max(.08, rng.gauss(center + shift, .055))
                    values = (
                        ratio, rng.gauss(0, .025), max(.15, rng.gauss(.50, .06)),
                        rng.gauss(0, .025), rng.gauss(0, .025),
                        rng.gauss(-.15 if label == "upright" else -.25, .08),
                    )
                    writer.writerow((SCHEMA_VERSION, f"demo-{session}", label, *values))


def evaluation_result(dataset=None, *, demo=False):
    """Retrain the existing grouped pipeline in temporary storage; never deploy."""
    if demo and dataset is not None:
        raise ValueError("Choose either --demo or a real dataset.")
    if not demo and dataset is None:
        raise ValueError("A labeled dataset is required.")
    with TemporaryDirectory(prefix="postureai-evaluation-") as folder:
        root = Path(folder)
        if demo:
            dataset = root / "synthetic.csv"
            demo_dataset(dataset)
        result = train(dataset, root / "model.joblib", root / "training.json")
    # Only aggregated metrics leave temporary storage. Do not publish local session IDs.
    for key in ("train_sessions", "test_sessions"):
        result[key + "_count"] = len(result.pop(key))
    result["data_origin"] = "SYNTHETIC DEMO — not human posture accuracy" if demo else "User-supplied labeled features (provenance not verified)"
    result["deployment_changed"] = False
    return result


def _pct(value):
    return "N/A" if value is None else f"{value:.1%}"


def evaluation_html(result):
    esc = lambda value: html.escape(str(value))
    models = {result["model"]: result, **result["baselines"]}
    comparison = "".join(
        f"<tr><td>{esc(name)}</td><td>{_pct(row['accuracy'])}</td><td>{_pct(row['macro_f1'])}</td></tr>"
        for name, row in models.items()
    )
    labels = result["label_order"]
    matrix = result["confusion_matrix"]
    high = max(1, max(max(row) for row in matrix))
    matrix_rows = "".join(
        "<tr><th>" + esc(label) + "</th>" + "".join(
            f'<td style="background:rgba(26,121,101,{.08 + .32 * count / high:.3f})">{count}</td>'
            for count in counts
        ) + "</tr>"
        for label, counts in zip(labels, matrix)
    )
    classes = "".join(
        f"<tr><td>{esc(label)}</td><td>{_pct(row['precision'])}</td>"
        f"<td>{_pct(row['recall'])}</td><td>{_pct(row['f1-score'])}</td><td>{row['support']:.0f}</td></tr>"
        for label in labels for row in [result["classification_report"][label]]
    )
    candidate_rows = "".join(
        f"<tr><td>{esc(name)}</td><td>{_pct(row['mean_macro_f1'])}</td>"
        f"<td>{esc(', '.join(f'{v:.3f}' for v in row['fold_scores']))}</td></tr>"
        for name, row in result["candidate_training_cv"].items()
    )
    confidence = result["confidence_gate"]
    return f"""<!doctype html><html lang="en"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>PostureAI | Model evaluation</title>
<style>body{{font:16px/1.6 system-ui;color:#192f39;background:#edf4f3;margin:0}}
main{{max-width:920px;margin:auto;padding:28px 18px}}section{{background:white;padding:20px;margin:16px 0;border-radius:12px}}
h1,h2{{line-height:1.2}}table{{border-collapse:collapse;width:100%}}td,th{{padding:9px;border-bottom:1px solid #dce8e6;text-align:left}}
small{{color:#415d67}}.origin{{padding:12px;background:#dce8e6;border-radius:8px}}@media print{{body{{background:white}}section{{break-inside:avoid}}}}</style>
<main><h1>PostureAI | Model evaluation</h1><p class="origin"><strong>{esc(result['data_origin'])}</strong></p>
<p>Selected: <strong>{esc(result['model'])}</strong> · Seed {result['random_seed']} · scikit-learn {esc(result['sklearn_version'])}</p>
<section><h2>Session-held-out results</h2><p><strong>Accuracy {_pct(result['accuracy'])} · Macro F1 {_pct(result['macro_f1'])}</strong></p>
<p>{result['train_sessions_count']} training sessions / {result['train_samples']} samples;
{result['test_sessions_count']} held-out sessions / {result['test_samples']} samples;
{result['excluded_incomplete_sessions']} incomplete sessions excluded. Model selection used training sessions only.</p>
<table><tr><th>Classifier</th><th>Accuracy</th><th>Macro F1</th></tr>{comparison}</table>
<p><small>Fixed ratio is an uncalibrated single-frame baseline, not the live temporal rule engine.</small></p></section>
<section><h2>Confusion matrix</h2><p>Rows = true label; columns = predicted label.</p><table>
<tr><th>True / predicted</th>{''.join(f'<th>{esc(label)}</th>' for label in labels)}</tr>{matrix_rows}</table></section>
<section><h2>Class metrics</h2><table><tr><th>Label</th><th>Precision</th><th>Recall</th><th>F1</th><th>Support</th></tr>{classes}</table></section>
<section><h2>Training-only grouped cross-validation</h2>
<table><tr><th>Candidate</th><th>Mean macro F1</th><th>Fold scores</th></tr>{candidate_rows}</table></section>
<section><h2>Confidence gate (single frames)</h2><p>Coverage {_pct(confidence['coverage'])} ({confidence['covered_samples']} samples); macro F1 on covered samples only: {_pct(confidence['macro_f1_covered_only'])}.</p>
<p>Not a measurement of temporal hybrid-detector performance. Held-out sessions do not represent unseen people. No medical assessment. Evaluation does not replace the deployed model.</p></section>
<small>Generated {esc(result['created_utc'])} UTC · Local aggregate report; no individual session IDs.</small></main></html>"""


def write_evaluation(result, root=None):
    root = Path(root) if root is not None else data_dir() / "evaluation"
    root.mkdir(parents=True, exist_ok=True)
    origin = "demo" if result["data_origin"].startswith("SYNTHETIC") else "recorded"
    folder = Path(mkdtemp(prefix=f"{origin}-", dir=root))
    (folder / "metrics.json").write_text(json.dumps(result, indent=2, allow_nan=False), encoding="utf-8")
    (folder / "evaluation.html").write_text(evaluation_html(result), encoding="utf-8")
    with (folder / "confusion_matrix.csv").open("w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle)
        writer.writerow(("true/predicted", *result["label_order"]))
        writer.writerows((label, *row) for label, row in zip(result["label_order"], result["confusion_matrix"]))
    return folder
