"""Training, evaluation and live inference for locally collected features."""
import json
import logging
import os
from collections import Counter, defaultdict
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path

import joblib
import numpy as np
import sklearn
from sklearn.ensemble import RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (accuracy_score, classification_report,
                             confusion_matrix, f1_score)
from sklearn.model_selection import GroupKFold, GroupShuffleSplit, cross_val_score
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from .dataset import LABELS, data_dir, read_rows
from .engine import PostureEngine, State, Thresholds
from .features import FEATURE_NAMES, SCHEMA_VERSION, validate_features

LOG = logging.getLogger(__name__)
MIN_SESSIONS = 5
MIN_PER_LABEL = 20
SEED = 42


def model_path():
    return data_dir() / "posture_model_v1.joblib"


def report_path():
    return data_dir() / "model_report_v1.json"


def prepare_dataset(path):
    rows = list(read_rows(path))
    counts = defaultdict(Counter)
    for session, label, _ in rows:
        counts[session][label] += 1
    eligible = {session for session, count in counts.items()
                if all(count[label] >= MIN_PER_LABEL for label in LABELS)}
    if len(eligible) < MIN_SESSIONS:
        raise ValueError(f"Need at least {MIN_SESSIONS} complete sessions with "
                         f"{MIN_PER_LABEL}+ samples per label; found {len(eligible)}.")
    kept = [row for row in rows if row[0] in eligible]
    groups, labels, features = zip(*kept)
    return (np.array(features), np.array(labels), np.array(groups),
            len(counts) - len(eligible))


def metrics(y, predicted):
    return {
        "accuracy": float(accuracy_score(y, predicted)),
        "macro_f1": float(f1_score(y, predicted, average="macro", zero_division=0)),
        "classification_report": classification_report(
            y, predicted, labels=list(LABELS), output_dict=True, zero_division=0),
        "confusion_matrix": confusion_matrix(y, predicted, labels=list(LABELS)).tolist(),
        "label_order": list(LABELS),
    }


def train(dataset, destination=None, report=None):
    """Hold out whole sessions; select a model using only training groups."""
    x, y, groups, excluded = prepare_dataset(dataset)
    splitter = GroupShuffleSplit(n_splits=1, test_size=.25, random_state=SEED)
    train_idx, test_idx = next(splitter.split(x, y, groups))
    train_groups, test_groups = groups[train_idx], groups[test_idx]
    assert not set(train_groups).intersection(test_groups)
    cv = GroupKFold(n_splits=min(4, len(set(train_groups))))
    def scorer(estimator, inputs, labels):
        return f1_score(labels, estimator.predict(inputs), average="macro", zero_division=0)
    candidates = {
        "logistic_regression": make_pipeline(StandardScaler(), LogisticRegression(
            max_iter=1000, class_weight="balanced", random_state=SEED)),
        "random_forest": RandomForestClassifier(
            n_estimators=120, min_samples_leaf=3, class_weight="balanced",
            random_state=SEED, n_jobs=1),
    }
    scores = {}
    for name, estimator in candidates.items():
        folds = cross_val_score(estimator, x[train_idx], y[train_idx],
                                groups=train_groups, cv=cv, scoring=scorer,
                                error_score="raise")
        scores[name] = {"mean_macro_f1": float(folds.mean()), "fold_scores": folds.tolist()}
    selected = max(scores, key=lambda name: scores[name]["mean_macro_f1"])
    estimator = candidates[selected]
    estimator.fit(x[train_idx], y[train_idx])
    evaluation = metrics(y[test_idx], estimator.predict(x[test_idx]))
    # Baselines are evaluated on exactly the same untouched test sessions.
    # The majority label is selected using training labels only. The fixed
    # ratio is a single-frame reference, NOT the calibrated temporal engine.
    majority = Counter(y[train_idx].tolist()).most_common(1)[0][0]
    fixed_rule = np.where(x[test_idx, 0] < Thresholds().enter, "slouch", "upright")
    evaluation["baselines"] = {
        "training_majority": metrics(y[test_idx], [majority] * len(test_idx)),
        "fixed_ratio_single_frame": metrics(y[test_idx], fixed_rule),
    }
    probabilities = estimator.predict_proba(x[test_idx])[:, list(estimator.classes_).index("upright")]
    confident = (probabilities <= .30) | (probabilities >= .70)
    evaluation["confidence_gate"] = {
        "covered_samples": int(confident.sum()),
        "coverage": float(confident.mean()),
        "macro_f1_covered_only": (
            float(f1_score(y[test_idx][confident], estimator.predict(x[test_idx][confident]),
                           labels=list(LABELS), average="macro", zero_division=0))
            if confident.any() else None),
        "note": "Single-frame classifier only; uncertain samples use rule fallback in the live app.",
    }
    evaluation.update({
        "feature_schema": SCHEMA_VERSION, "feature_names": list(FEATURE_NAMES),
        "created_utc": datetime.now(timezone.utc).isoformat(),
        "sklearn_version": sklearn.__version__,
        "model": selected, "candidate_training_cv": scores,
        "train_sessions": sorted(set(train_groups)),
        "test_sessions": sorted(set(test_groups)),
        "train_samples": len(train_idx), "test_samples": len(test_idx),
        "train_label_counts": dict(Counter(y[train_idx].tolist())),
        "test_label_counts": dict(Counter(y[test_idx].tolist())),
        "excluded_incomplete_sessions": excluded,
        "evaluation_scope": "Held-out recording sessions; not unseen participants.",
        "random_seed": SEED,
    })
    destination = Path(destination) if destination is not None else model_path()
    report = Path(report) if report is not None else report_path()
    destination.parent.mkdir(parents=True, exist_ok=True)
    report.parent.mkdir(parents=True, exist_ok=True)
    artifact = {"schema": SCHEMA_VERSION, "features": FEATURE_NAMES,
                "sklearn_version": sklearn.__version__, "name": selected,
                "estimator": estimator}
    # Temp paths + replace keep a previous artifact intact if serialization fails.
    temp_model = destination.with_name(destination.name + ".tmp")
    temp_report = report.with_name(report.name + ".tmp")
    try:
        joblib.dump(artifact, temp_model)
        temp_report.write_text(json.dumps(evaluation, indent=2), encoding="utf-8")
        os.replace(temp_model, destination)
        os.replace(temp_report, report)
    finally:
        temp_model.unlink(missing_ok=True)
        temp_report.unlink(missing_ok=True)
    return evaluation


class Predictor:
    def __init__(self, artifact):
        if (artifact.get("schema") != SCHEMA_VERSION or
                tuple(artifact.get("features", ())) != FEATURE_NAMES or
                artifact.get("sklearn_version") != sklearn.__version__):
            raise ValueError("Model schema or scikit-learn version changed; retrain locally.")
        self.estimator = artifact["estimator"]
        self.name = artifact["name"]
        self.classes = list(self.estimator.classes_)
        if set(self.classes) != set(LABELS):
            raise ValueError("Model label set is incompatible.")

    @classmethod
    def load(cls, path=None):
        # joblib uses pickle: only load artifacts generated locally by train_model.py.
        return cls(joblib.load(Path(path) if path is not None else model_path()))

    def upright_probability(self, values):
        values = validate_features(values)
        if values is None:
            return None
        probability = float(self.estimator.predict_proba([values])[0][self.classes.index("upright")])
        return probability if 0 <= probability <= 1 else None


@dataclass(frozen=True)
class Decision:
    state: State
    source: str
    probability_upright: float | None = None


class HybridDetector:
    """Keep the rule engine warm; only trust sufficiently confident ML outputs."""
    def __init__(self, rule, predictor=None):
        self.rule = rule
        self.predictor = predictor
        self.ml_engine = PostureEngine(Thresholds(.30, .70))

    def reset(self):
        self.rule.reset()
        self.ml_engine.reset()

    def update(self, ratio, features, now, enabled):
        rule_state = self.rule.update(ratio, now)
        if not enabled or self.predictor is None or ratio is None or features is None:
            self.ml_engine.reset()
            return Decision(rule_state, "Rule-based" if not enabled else "Rule fallback")
        try:
            probability = self.predictor.upright_probability(features)
        except Exception:
            LOG.exception("ML prediction failed; disable failing model until reload")
            self.predictor = None
            probability = None
        if probability is None or .30 < probability < .70:
            self.ml_engine.reset()
            return Decision(rule_state, "Rule fallback", probability)
        # Feed hard high-confidence evidence through the same sustained-state filter.
        value = .001 if probability <= .30 else .999
        state = self.ml_engine.update(value, now)
        return Decision(state, "ML model", probability)
