# nyc-tlc-medallion-pipeline

Hourly taxi pickup forecasts for every NYC taxi zone, built on Databricks Free Edition (serverless only, $0).
NYC TLC Yellow Taxi trip files go through a bronze → silver → gold Lakeflow pipeline. A LightGBM model forecasts
trips per zone per hour one week ahead. A monthly job replays held-back months as if they were new data: it lands
the month, updates the pipeline, retrains, and only promotes the new model if it beats both a simple baseline and
the model already in use.

Every number below comes from a real run and has a row in [`reports/metrics.csv`](reports/metrics.csv).
How the code runs: [`docs/execution.md`](docs/execution.md). Why it is built this way (50 logged decisions):
[`docs/decisions.md`](docs/decisions.md).

## Architecture

```mermaid
flowchart LR
    PC["Local PC<br/>download_tlc.ps1 → files + SHA-256 manifest"] --> VOL["Unity Catalog Volume<br/>landing/ · replay/ · reference/"]
    VOL --> INV["landing_inventory<br/>sizes, SHA-256, row counts"]
    VOL --> BR["bronze.yellow_trips_raw<br/>Auto Loader"]
    BR --> SI["silver.yellow_trips<br/>typed, deduplicated, warn rules"]
    BR --> QU["silver.yellow_trips_quarantine<br/>failed rules + reason"]
    SI --> GO["gold.zone_hour_demand<br/>gold.daily_borough_summary"]
    GO --> CHK["pipeline_report<br/>row accounting + checks"]
    GO --> FE["ml.zone_hour_features<br/>dense zone × hour grid, lags ≥ 168 h"]
    FE --> TR["retrain + backtest<br/>LightGBM vs baselines, MLflow"]
    TR --> GATE{"promotion gate<br/>D-43 + D-46"}
    GATE --> RG["UC model registry<br/>champion / challenger aliases"]
    RG --> SC["batch_score<br/>gold.demand_predictions"]
    SC --> DB["AI/BI dashboard<br/>error by month, forecast vs actual, drift"]
```

The monthly job `replay_retrain` runs 7 tasks in a chain: land the next held-back month → landing inventory →
pipeline update → pipeline report → build features → retrain and evaluate → batch score. Every task is safe to
run twice (serverless jobs retry tasks automatically).

## Results

**Data (15 months, 2025-07 to 2026-09).** Bronze 58,218,617 rows = silver 56,841,028 + quarantine 1,377,589
(2.37%). Bronze rows per month match the row counts in the source files exactly. The full pipeline update
over all 15 months took 202.8 s.

**Data quality fix found by monitoring.** After adding Oct–Nov 2025, the quarantine rate jumped to 3.81%. The cause
was a rule that quarantined every negative fare; in those months many real trips had a negative fare record.
The rule was changed to quarantine only refund reversals (a negative row that matches a positive trip). This
returned 638,529 trips to silver and brought quarantine to 2.18% (D-49).

**Monthly replay: WAPE on the whole new month, all zones (lower is better).** Each model was trained only on the
months before the one it is scored on.

| Month | LightGBM | Historical mean | Model in use | Seasonal naive | Gate decision |
|---|---|---|---|---|---|
| 2026-04 | **0.1850** | 0.1929 | 0.1988 | 0.2133 | promote LightGBM |
| 2026-05 | **0.1950** | 0.2075 | 0.2011 | 0.2581 | promote LightGBM |
| 2026-06 | 0.2117 | 0.2181 | **0.2028** | 0.2468 | keep model in use (after the D-46 fix) |
| 2026-07 | **0.2335** | 0.2652 | 0.2562 | 0.2728 | promote LightGBM |
| 2026-08 | **0.2124** | 0.2829 | 0.2229 | 0.2333 | promote LightGBM |
| 2026-09 | 0.2653 | **0.2250** | 0.2632 | 0.2592 | historical mean becomes champion |

LightGBM beat the refreshed historical mean in 5 of 6 months. In June the old gate promoted a model that was worse
than the one in use; the gate was fixed (D-46) and the alias corrected. In September both LightGBM models lost
to the simple mean, and the gate switched to it.

**Forward forecasts (made before the week happened), whole city, 7 days.**

| Week | Model version | WAPE | Total predicted vs actual |
|---|---|---|---|
| 2026-05-01 | 5 (LightGBM) | 0.1671 | −3.9% |
| 2026-06-01 | 6 (LightGBM) | 0.1846 | −7.1% |
| 2026-07-01 | 6 (LightGBM) | 0.4057 | +28.9% |
| 2026-08-01 | 8 (LightGBM) | 0.1917 | +0.5% |
| 2026-09-01 | 9 (LightGBM) | 0.2292 | −7.0% |

**Cost.** About 2.7 DBU per replayed month (job + pipeline, from `system.billing.usage`: 2.65 for July, 2.68 for
September; sums of the billing rows). Highest day: 8.46 DBU (sum of that day's rows).
No daily quota stop was hit. The SQL warehouse behind the dashboard was often the largest single cost.

## What does not work well (known limits)

- **Holidays and season changes.** The July 4 week was over-forecast by 28.9%; the daily chart shows the opposite error
  on Labor Day (forecast too low). In September the model lost to the historical mean. With 15 months of data the model has seen each holiday
  once and summer once. A proposed fix (D-50) is not decided yet.
- **Unexplained drop in June 2026.** From May to June, trips in quiet zones fell 56% (61,920 → 27,531) and in mid
  zones 21% (323,677 → 256,113), while busy zones barely changed. The cause is not known from the data. The same month the TLC files gained a
  `request_source` column; that is a coincidence in time, not a proven cause.
- **Quiet zones are hard.** WAPE in the quietest 50% of zones ranged from 0.76 to 2.07 across models in the April–July
  replays, because counts per hour are small. Busy zones (top 20%, most of the trips) ranged from 0.16 to 0.24.
- **Not verified:** the official meaning of `payment_type` 0 (the TLC data dictionary could not be downloaded);
  the names of two job ids in the billing data.
- **Free Edition limits:** serverless only, one pipeline, a daily compute quota whose size is not published, and the
  workspace cannot reach the TLC download host, so files are downloaded locally and uploaded with the CLI.

## How to run it

Needs Databricks CLI 1.20+ (tested with 1.28.0) logged in as profile `nyc-free`, Python 3.12, and Windows PowerShell
for the data scripts. Exact commands for every step, and what to do when something fails:
[`docs/execution.md`](docs/execution.md).

```powershell
pip install -e ".[dev]"
pytest -q
```
```powershell
.\scripts\download_tlc.ps1 -Months "2026-01","2026-02","2026-03"
.\scripts\upload_to_volume.ps1 -Months "2026-01","2026-02","2026-03" -Target landing -IncludeReference
```
```powershell
databricks bundle deploy
databricks bundle run nyc_taxi_etl
databricks bundle run pipeline_report
databricks bundle run train_model
databricks bundle run replay_retrain
```

The catalog must be created once by hand (`scripts/create_catalog.sql` in the SQL editor), see D-23.

## Code layout

- `src/nyc_taxi/`: all logic as a plain Python package, unit-tested locally with PySpark (84 tests, run in CI).
- `src/pipeline/`: Lakeflow pipeline definitions only. `src/jobs/`: thin job entry points.
- `resources/`: Declarative Automation Bundle files (jobs, pipeline, schemas, Volume, dashboard).
- `src/dashboards/sql/`: the monitoring queries; `scripts/build_dashboard.py` builds the dashboard file from them.
- `docs/callgraph.md`: function call graph, generated by `scripts/gen_callgraph.py`; CI fails if it is out of date.

Data: NYC Taxi & Limousine Commission trip records. Non-commercial portfolio project.
