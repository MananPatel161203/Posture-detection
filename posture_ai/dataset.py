"""Local-only numeric feature dataset; no frames or images are stored."""
import csv
import os
from collections import Counter
from pathlib import Path
from uuid import uuid4

from .features import FEATURE_NAMES, SCHEMA_VERSION, validate_features

LABELS = ("upright", "slouch")
HEADER = ("schema_version", "session_id", "label", *FEATURE_NAMES)


def data_dir():
    return Path(os.environ.get("POSTUREAI_HOME", str(Path.home() / ".postureai")))


def dataset_path():
    return data_dir() / "posture_features_v1.csv"


def read_rows(path):
    with Path(path).open(encoding="utf-8", newline="") as handle:
        reader = csv.DictReader(handle)
        if tuple(reader.fieldnames or ()) != HEADER:
            raise ValueError("Dataset header does not match feature schema.")
        for row in reader:
            values = validate_features(row.get(name) for name in FEATURE_NAMES)
            if (row.get("schema_version") != str(SCHEMA_VERSION)
                    or not row.get("session_id") or row.get("label") not in LABELS
                    or values is None or None in row):
                raise ValueError(f"Invalid dataset row {reader.line_num}.")
            yield row["session_id"], row["label"], values


def append_sample(path, session, label, values):
    path = Path(path)
    values = validate_features(values)
    if not session or label not in LABELS or values is None:
        raise ValueError("Invalid training sample.")
    path.parent.mkdir(parents=True, exist_ok=True)
    new = not path.exists() or path.stat().st_size == 0
    if not new:
        with path.open(encoding="utf-8", newline="") as handle:
            if tuple(next(csv.reader(handle), ())) != HEADER:
                raise ValueError("Existing data has an incompatible schema.")
    with path.open("a", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle)
        if new:
            writer.writerow(HEADER)
        writer.writerow((SCHEMA_VERSION, session, label, *values))


class Recorder:
    """One independently identified camera session with two manual labels."""
    def __init__(self, path=None, interval=.25, target=30):
        self.path = Path(path) if path is not None else dataset_path()
        self.interval = interval
        self.target = target
        self.session = None
        self.label = None
        self.last_sample = None
        self.counts = Counter()

    def new_session(self):
        self.session = uuid4().hex
        self.counts.clear()
        self.stop()

    def start(self, label):
        if self.session is None or label not in LABELS:
            raise ValueError("Start a camera session and choose a valid label.")
        self.label = label
        self.last_sample = None
        if self.counts[label] >= self.target:
            self.stop()

    def stop(self):
        self.label = None
        self.last_sample = None

    def observe(self, values, now):
        if self.label is None or validate_features(values) is None:
            return False
        if self.last_sample is not None and now - self.last_sample < self.interval:
            return False
        label = self.label
        append_sample(self.path, self.session, label, values)
        self.counts[label] += 1
        self.last_sample = now
        if self.counts[label] >= self.target:
            self.stop()
        return True
