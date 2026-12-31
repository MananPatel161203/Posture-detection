# Day 6 — Model evaluation, performance benchmarks and CI

- Builds on Day 5 with Swagger OpenAPI 3.0 compatibility and deterministic Windows SQLite test-fixture cleanup preserved.
- Adds held-out test-session majority and fixed-ratio single-frame baselines plus confidence-gate coverage to training results.
- Adds evaluation CLI and aggregate HTML/JSON/confusion-matrix CSV reports without replacing the deployed model.
- Includes a deterministic synthetic demo; synthetic metrics are not real posture accuracy.
- Adds component latency/throughput benchmarks and opt-in webcam pipeline FPS / pose latency measurement.
- Adds GitHub Actions Windows/Linux Python 3.11/3.12 matrix, Ruff correctness checks, branch coverage and synthetic smoke tests.
- Adds 16 automated evaluation and benchmark tests, bringing the suite to 123.
- Leaves desktop UI, SQLite schema, local API and previously trained compatible models intact.
