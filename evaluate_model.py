"""Evaluate Day 2 classifiers on held-out sessions without deploying a model."""
import argparse
import sys
from pathlib import Path
from posture_ai.dataset import dataset_path
from posture_ai.evaluation import evaluation_result, write_evaluation


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    source = parser.add_mutually_exclusive_group()
    source.add_argument("--demo", action="store_true", help="Synthetic smoke test; not real accuracy.")
    source.add_argument("--dataset", type=Path, help="Locally recorded labeled feature CSV.")
    args = parser.parse_args()
    try:
        result = evaluation_result(None if args.demo else args.dataset or dataset_path(), demo=args.demo)
        folder = write_evaluation(result)
    except (OSError, ValueError) as exc:
        print(f"Evaluation not completed: {exc}\nCollect labeled sessions or use --demo.", file=sys.stderr)
        return 1
    print(result["data_origin"])
    print(f"Selected: {result['model']}; accuracy {result['accuracy']:.2%}; macro F1 {result['macro_f1']:.3f}")
    print(f"Held-out sessions: {result['test_sessions_count']}")
    print(f"Local reports: {folder}\nOpen evaluation.html in your browser.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
