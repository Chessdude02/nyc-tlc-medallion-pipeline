# Phase 0: Local development environment

## What we did
- Set up a local Spark + Delta Lake environment that costs $0.
- Proved it works with tests that write, read, time-travel and schema-check a Delta table.

## Versions (as installed and tested on 2026-11-28)

| Component | Version | Note |
|-----------|---------|------|
| Python | 3.13 | container default |
| Java | OpenJDK 21.0.13 | Spark 4.0 supports Java 17/21 |
| PySpark | 4.0.1 | pinned (D-09, Proposed) |
| delta-spark | 4.0.0 | must match Spark major version |
| pyarrow | 26.0.1 | parquet footer reading |
| Machine | 4 vCPU, 15 GB RAM | cloud dev container, not the benchmark cluster |

## How to reproduce
```bash
python3 -m venv .venv && . .venv/bin/activate
pip install -r requirements.txt
python -m pytest -q
```
The first Spark start downloads the Delta JARs from Maven Central (one-time, needs network).

## Evidence
- `tests/test_smoke_delta.py`: write + append + `versionAsOf` + `DESCRIBE HISTORY`, and
  schema enforcement rejecting a wrong column type.
- Result: 13 tests pass (all tests in the repo, 2026-11-28).

## Interview bullets
- **Decision:** Everything is built and tested locally on open-source Spark + Delta before any cloud spend.
- **Trade-off:** Pinned the newest Spark/Delta (4.0) for local dev, accepting a possible downgrade if the Azure option only runs Spark 3.x.
- **Result:** A $0 dev loop with Delta ACID, time travel and schema enforcement verified by tests.
