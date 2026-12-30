"""Train from your local labeled features; never auto-label camera frames."""
import argparse
from collections import Counter, defaultdict
import sys
from pathlib import Path
from posture_ai.dataset import LABELS, dataset_path, read_rows
from posture_ai.ml import MIN_PER_LABEL, MIN_SESSIONS, train, model_path, report_path

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dataset", type=Path, default=dataset_path())
    parser.add_argument("--summary", action="store_true", help="Show collection progress without training.")
    args = parser.parse_args()
    try:
        if args.summary:
            counts = defaultdict(Counter)
            for session, label, _ in read_rows(args.dataset):
                counts[session][label] += 1
            print("Session   Upright   Slouch   Eligible")
            for i, count in enumerate(counts.values(), 1):
                eligible = all(count[label] >= MIN_PER_LABEL for label in LABELS)
                print(f"{i:>7} {count['upright']:>9} {count['slouch']:>8}   {'yes' if eligible else 'no'}")
            complete = sum(all(count[label] >= MIN_PER_LABEL for label in LABELS) for count in counts.values())
            print(f"Complete sessions: {complete}/{MIN_SESSIONS} minimum")
            print(f"Dataset: {args.dataset}")
            return 0
        result = train(args.dataset)
    except (OSError, ValueError) as exc:
        print(f"Training not completed: {exc}", file=sys.stderr)
        return 1
    print("Training-session cross-validation (macro F1):")
    for model, score in result["candidate_training_cv"].items():
        print(f"  {model}: {score['mean_macro_f1']:.3f}")
    print(f"Selected: {result['model']}")
    print(f"Held-out sessions: {len(result['test_sessions'])}; samples: {result['test_samples']}")
    print(f"Accuracy: {result['accuracy']:.2%}")
    print(f"Macro F1: {result['macro_f1']:.3f}")
    for label in result["label_order"]:
        row = result["classification_report"][label]
        print(f"{label}: precision={row['precision']:.3f}, recall={row['recall']:.3f}, F1={row['f1-score']:.3f}")
    print("Confusion matrix (rows=true, columns=predicted; upright, slouch):")
    print(result["confusion_matrix"])
    print(f"Model: {model_path()}\nReport: {report_path()}")
    print("Metrics describe held-out sessions of this dataset, not unseen people.")
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
