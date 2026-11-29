# nyc-tlc-medallion-pipeline

NYC TLC Yellow Taxi trip data → bronze/silver/gold Delta tables (Lakeflow pipeline) → hourly pickup-demand
forecast per zone (LightGBM, MLflow, Unity Catalog model registry) → scheduled retraining with a promotion gate.
Runs on Databricks Free Edition (serverless only).

**Status: work in progress (Phase 1 of 7).** No data has been processed yet, so this README has no results.
Real numbers will be added only from real runs (`reports/metrics.csv`).

- How the code runs: [`docs/execution.md`](docs/execution.md)
- Why it is built this way: [`docs/decisions.md`](docs/decisions.md)
