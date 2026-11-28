# nyc-tlc-medallion-pipeline

Incremental Medallion (bronze / silver / gold) pipeline on open-source Delta Lake and
Spark, built on real NYC TLC trip records, developed locally and scaled on Azure.

- **Decision log:** [docs/decisions.md](docs/decisions.md)
- **How the code runs:** [docs/execution.md](docs/execution.md)

**Status:** Phase 0 (scaffold and data feasibility) in progress. No results yet. Every
number that appears here later will come from `benchmarks/results.csv`.

## Run locally
```bash
python3 -m venv .venv && . .venv/bin/activate
pip install -r requirements.txt
python -m pytest -q
```
