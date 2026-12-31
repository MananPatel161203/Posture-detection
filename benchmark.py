"""Benchmark synthetic components, or explicitly opt in to live camera measurement."""
import argparse
import sys
from posture_ai.benchmarking import benchmark_camera, benchmark_components, write_benchmark
from posture_ai.ml import Predictor


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--camera", type=int, help="Camera index; omit for no camera access.")
    parser.add_argument("--samples", type=int, default=120)
    parser.add_argument("--warmup", type=int, default=20)
    parser.add_argument("--ml", action="store_true", help="Include your trusted locally trained model.")
    args = parser.parse_args()
    try:
        if args.camera is not None and args.camera < 0:
            raise ValueError("Camera index must be nonnegative.")
        predictor = Predictor.load() if args.ml else None
        if args.camera is None:
            result = benchmark_components(args.samples, args.warmup, predictor)
        else:
            result = benchmark_camera(args.camera, args.samples, args.warmup, predictor)
        path = write_benchmark(result)
    except (OSError, ValueError, RuntimeError, ImportError) as exc:
        print(f"Benchmark not completed: {exc}", file=sys.stderr)
        return 1
    print(result["scope"])
    for name, timing in result["timings"].items():
        print(f"{name}: mean {timing['mean_ms']:.4f} ms; p95 {timing['p95_ms']:.4f} ms")
        if "operations_per_second" in timing:
            print(f"  {timing['operations_per_second']:.1f} operations/sec")
    if "measured_pipeline_fps" in result:
        print(f"Measured pipeline FPS: {result['measured_pipeline_fps']:.2f}")
        print(f"Valid pose frames: {result['valid_pose_fraction']:.1%}")
    print(f"Local report: {path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
