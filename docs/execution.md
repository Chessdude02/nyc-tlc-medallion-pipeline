# Execution guide

This file must match the code at all times (rules in `CLAUDE.md`). Items marked **(planned, Phase N)** do not exist
in code yet; everything else does.

## Entry points

### Local (Windows PowerShell, from the repo root)

Needs Python 3.12 or newer (Databricks serverless runs 3.12.3).

| What | Command |
|---|---|
| Create a virtual environment | `python -m venv .venv` then `.\.venv\Scripts\Activate.ps1` |
| Install the package + dev tools | `pip install -e ".[dev]"` |
| Lint | `ruff check .` |
| Unit tests | `pytest -q` |
| Regenerate the call graph | `python scripts/gen_callgraph.py` |
| Rebuild the dashboard JSON after editing `src/dashboards/sql/*.sql` | `python scripts/build_dashboard.py` (CI runs `--check`) |
| Check the call graph is current (what CI runs) | `python scripts/gen_callgraph.py --check` |
| Read row counts/columns of TLC files at the source (footers only, no full download) | `python scripts/inspect_tlc_source.py 2025-01 2026-09` → `reports/tlc_source_footers.csv` |

**Data landing (Phase 2).** If scripts are blocked ("running scripts is disabled"), first run
`Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass` (this window only). Keep downloads **outside OneDrive**
by passing `-OutDir` / `-LocalDir` (default is `data\tlc` in the repo, which is git-ignored).

| What | Command |
|---|---|
| Download months + zone lookup, write manifest | `.\scripts\download_tlc.ps1 -Months "2026-01","2026-02","2026-03","2026-04","2026-05","2026-06" -OutDir C:\tlc_data` |
| Upload history months to landing (+ zone lookup) | `.\scripts\upload_to_volume.ps1 -Months "2026-01","2026-02","2026-03" -Target landing -IncludeReference -LocalDir C:\tlc_data` |
| Upload held-back months to replay | `.\scripts\upload_to_volume.ps1 -Months "2026-04","2026-05","2026-06" -Target replay -LocalDir C:\tlc_data` |
| List a Volume folder (no compute) | `databricks fs ls dbfs:/Volumes/nyc_taxi/raw/tlc/landing/yellow -l -p nyc-free` |

### Databricks (CLI profile `nyc-free`, from the repo root)

| What | Command |
|---|---|
| **One-time, fresh workspace only:** create the catalog | open **SQL Editor** in the workspace, paste `scripts/create_catalog.sql`, Run (D-23) |
| Check the bundle config | `databricks bundle validate` |
| Show resolved resource names (no compute) | `databricks bundle summary` |
| Create/update schemas, Volume, jobs | `databricks bundle deploy` |
| Run the Phase 1 smoke test | `databricks bundle run smoke_import` |
| Check landed files: sizes, SHA-256, footer row counts → `raw.landing_inventory` | `databricks bundle run landing_inventory` |
| Check the pipeline graph without processing data | `databricks bundle run nyc_taxi_etl --validate-only` |
| Run one pipeline update (bronze → silver → gold) | `databricks bundle run nyc_taxi_etl` |
| Rebuild every table from scratch (re-reads all files) | `databricks bundle run nyc_taxi_etl --full-refresh-all` (unverified: flag checked against the CLI reference 2026-12-05, never run in this project) |
| Count layers + run checks → `raw.pipeline_run_report` | `databricks bundle run pipeline_report` |
| Build features, train, evaluate, register (Phase 4) | `databricks bundle run train_model` |
| Replay one held-back month: land → pipeline → retrain → promote? → score (Phase 5) | `databricks bundle run replay_retrain` |
| Re-score only (e.g. after changing the champion alias) | `databricks bundle run replay_retrain --only batch_score` (flag checked against the CLI reference 2026-12-05) |
| Set a model alias by hand | `databricks registered-models set-alias nyc_taxi.ml.zone_demand_lgbm champion <version> -p nyc-free` (unverified: usage checked against the CLI reference 2026-12-05, run not confirmed) |
| Which version is `champion` | `databricks model-versions get-by-alias nyc_taxi.ml.zone_demand_lgbm champion -p nyc-free --output json` (run 2026-12-04) |
| Monitoring dashboard (deployed with the bundle) | Workspace → Dashboards → "NYC taxi demand: model monitoring" |
| Open the dashboard in a browser | `databricks bundle open nyc_taxi_monitoring` (checked against the CLI reference 2026-12-05) |
| Deploy over dashboard edits made in the UI | `databricks bundle deploy --force` (overwrites UI edits; CLI reference) |

`databricks bundle destroy` removes jobs but **cannot** remove the schemas or Volume (`prevent_destroy`, D-18), and the catalog is not managed by the bundle at all (D-23).

### CI

`.github/workflows/ci.yml` runs on every push and pull request (Ubuntu, Python 3.12):
Java 17 (for local PySpark tests), `pip install -e ".[dev]"`, `ruff check .`, `pytest -q`, `python scripts/gen_callgraph.py --check`,
`python scripts/build_dashboard.py --check`.

## Folder layout

```
.
├── CLAUDE.md                     # rules for every working session
├── README.md                     # project summary (results added only from real runs)
├── databricks.yml                # main bundle: variables, profile, sync excludes, dev target (presets, D-22)
├── resources/
│   ├── uc.yml                    # 5 schemas + Volume (D-18), prevent_destroy; catalog is NOT here (D-23)
│   ├── smoke_job.yml             # Phase 1 smoke test job (D-19)
│   ├── landing_inventory_job.yml # Phase 2 landing inventory job (D-25)
│   ├── pipeline.yml              # the Lakeflow pipeline nyc_taxi_etl (serverless, root_path src/) (D-28)
│   ├── pipeline_report_job.yml   # Phase 3 report job, gets the pipeline id from the bundle (D-30)
│   ├── training_job.yml          # Phase 4: build_features -> train_model (lightgbm from PyPI, D-39)
│   ├── replay_job.yml            # Phase 5: 7-task replay + retraining chain, schedule PAUSED (D-45)
│   └── dashboard.yml             # Phase 6: AI/BI monitoring dashboard (D-47)
├── src/
│   ├── nyc_taxi/                 # importable package, pure Python, unit-tested (D-19)
│   │   ├── config.py             # every UC name, Volume folder and file name
│   │   ├── landing.py            # month parsing, file facts, landing report (Phase 2)
│   │   ├── pipeline_checks.py    # post-update checks: accounting, landed counts, hour pattern (D-30)
│   │   ├── replay.py             # plan_landing, move_file (safe to repeat) (D-41)
│   │   ├── transforms/
│   │   │   ├── trips.py          # standardize, rules, flag/split silver vs quarantine, zones (D-26, D-27)
│   │   │   └── gold.py           # zone_hour_demand, daily_borough_summary (D-28)
│   │   ├── features/
│   │   │   ├── build.py          # dense grid, lags, rolling + long-run means, calendar; FEATURES, BASE (D-34)
│   │   │   └── calendar.py       # US holidays by rule, DST gap hours (zoneinfo)
│   │   ├── training/
│   │   │   ├── splits.py         # time split (D-35)
│   │   │   ├── metrics.py        # MAE, RMSE, WAPE, volume buckets, evaluate (D-36)
│   │   │   ├── baselines.py      # seasonal naive, historical mean (D-36)
│   │   │   ├── model.py          # LightGBM correction model: fit / predict (D-37)
│   │   │   ├── workflow.py       # shared candidate choice + monthly backtest (D-42)
│   │   │   └── gate.py           # promotion_decision (D-43), champion_decision (D-46)
│   │   ├── registry/             # registered forecasters, same input/output (D-40)
│   │   │   ├── forecasters.py    # log_lgbm, log_historical_mean, model_input
│   │   │   ├── lgbm_forecaster.py           # MLflow model-from-code (self-contained)
│   │   │   └── historical_mean_forecaster.py # MLflow model-from-code (self-contained)
│   │   └── scoring/              # placeholder package; scoring code is in jobs/batch_score.py
│   ├── pipeline/
│   │   └── nyc_taxi_pipeline.py  # dataset definitions only (pyspark.pipelines as dp)
│   ├── dashboards/
│   │   ├── sql/                  # 6 monitoring queries (tested on local Spark)
│   │   └── nyc_taxi_monitoring.lvdash.json  # generated by scripts/build_dashboard.py
│   └── jobs/
│       ├── smoke_import.py       # Phase 1 smoke test entry point
│       ├── landing_inventory.py  # Phase 2 landing inventory entry point
│       ├── pipeline_report.py    # Phase 3 report entry point
│       ├── build_features.py     # Phase 4 task 1
│       ├── train_model.py        # Phase 4 task 2
│       ├── replay_land.py        # Phase 5 task 1
│       ├── retrain_evaluate.py   # Phase 5 task 6
│       └── batch_score.py        # Phase 5 task 7
├── scripts/
│   ├── create_catalog.sql        # one-time catalog creation, run in SQL editor (D-23)
│   ├── gen_callgraph.py          # writes docs/callgraph.md (pyan3)
│   ├── build_dashboard.py        # writes the dashboard JSON from src/dashboards/sql (D-47)
│   ├── inspect_tlc_source.py     # source file footers via HTTP range requests (D-24)
│   ├── download_tlc.ps1          # download months + zone lookup, write manifest.csv (D-25)
│   └── upload_to_volume.ps1      # upload to landing/ or replay/ with the CLI (D-17)
├── tests/                        # 11 test files (config, landing, transforms, pipeline checks/definitions, calendar, features, training,
│                                 #   registry, replay, dashboard SQL); conftest.py = local Spark
├── reports/
│   ├── metrics.csv               # one row per real run
│   └── tlc_source_footers.csv    # measured source rows/bytes/columns per month (D-24)
├── data/                         # local downloads (git-ignored; default location only)
├── docs/
│   ├── decisions.md, execution.md, callgraph.md (generated), phase0_setup.md
├── phase0/feasibility_bundle/    # frozen Phase 0 evidence, not deployed (D-20)
├── pyproject.toml                # package metadata, dev deps (pinned), ruff + pytest config
├── .gitignore                    # data/, *.parquet, local Spark folders
└── .github/workflows/ci.yml
```

## End-to-end flow

All boxes exist and have run on Databricks (checked 2026-12-05).

```mermaid
flowchart LR
    PC["Owner PC: download_tlc.ps1<br/>files + manifest.csv"] --> UP["upload_to_volume.ps1<br/>databricks fs cp"]
    UP --> VOL["Volume nyc_taxi.raw.tlc<br/>landing/yellow · replay/yellow · reference · manifest"]
    VOL --> INV["landing_inventory job → raw.landing_inventory"]
    VOL --> BR["bronze.yellow_trips_raw<br/>Auto Loader streaming table"]
    BR --> FL["yellow_trips_flagged<br/>(private MV, quarantine_reasons)"]
    FL --> SI["silver.yellow_trips"]
    FL --> QU["silver.yellow_trips_quarantine"]
    VOL --> ZN["silver.taxi_zones"]
    SI --> GO["gold.zone_hour_demand"]
    SI --> GD["gold.daily_borough_summary"]
    VOL --> GO
    VOL --> GD
    GO --> REP["pipeline_report job → raw.pipeline_run_report"]
    GO --> FE["ml.zone_hour_features"] --> TR["train_model: baselines + LightGBM, MLflow"]
    TR --> EV["ml.model_evaluation"]
    TR --> RG["UC model ml.zone_demand_lgbm<br/>aliases champion / challenger"]
    REPLAY["replay_retrain: land 1 month replay → landing<br/>ml.replay_log"] --> VOL
    RE["retrain_evaluate: backtest new month, gate (D-43 + D-46)"] --> RG
    FE --> RE
    RG --> SC["batch_score → gold.demand_predictions"]
    SC --> DB["AI/BI dashboard: error by month, forecast vs actual, drift by tier, quarantine rate"]
    EV --> DB
```

## Single-run walkthrough: Phase 1 smoke test

0. Once per workspace: `scripts/create_catalog.sql` in the SQL editor creates catalog `nyc_taxi` (D-23).
1. `databricks bundle deploy` uploads the repo (minus `phase0/`, `docs/`, `tests/`, `reports/`) to
   `${workspace.file_path}` and creates: schemas `raw`, `bronze`, `silver`, `gold`, `ml`;
   managed Volume `nyc_taxi.raw.tlc` (empty); job `smoke_import` (no schedule). No name prefixes (D-22).
2. `databricks bundle run smoke_import` starts one serverless Python task (environment version 6):
   `src/jobs/smoke_import.py --src-root ${workspace.file_path}/src --catalog nyc_taxi`.
3. The script puts `--src-root` on `sys.path`, imports `nyc_taxi.config`, runs `SHOW SCHEMAS IN nyc_taxi`,
   and lists `/Volumes/nyc_taxi/raw/tlc`.
4. It prints JSON with one entry per schema (`exists: true/false`), the Volume entry count, and `status`.
   It exits with an error if anything is missing. No tables exist yet; nothing is written.

## Single-run walkthrough: Phase 2 landing

1. `download_tlc.ps1 -Months …` sends a HEAD request per file for its size, downloads to `<OutDir>\yellow\<file>.part`,
   checks the size matches the server and the file starts and ends with `PAR1`, renames it, computes SHA-256, and
   downloads `reference\taxi_zone_lookup.csv`. It writes `<OutDir>\manifest.csv` (`file_name, bytes, sha256,
   source_url, downloaded_at_utc`), keeping rows from earlier runs. Files already present with the right size are skipped.
2. `upload_to_volume.ps1 -Target landing …` lists `landing/yellow` and `replay/yellow` in the Volume, refuses any month
   already in the other folder, skips months already in the target (unless `-Force`), then `databricks fs cp` each file
   to `dbfs:/Volumes/nyc_taxi/raw/tlc/landing/yellow/`, and always uploads `manifest.csv` to `manifest/`.
   `-IncludeReference` uploads the zone lookup to `reference/`. The same with `-Target replay` for held-back months.
3. `databricks bundle run landing_inventory` (serverless Python task): `collect_file_facts` reads each file in
   `landing/yellow` and `replay/yellow` (size, SHA-256, footer `num_rows`, columns); `build_report` compares with
   `manifest.csv`, checks no month is in both folders, groups months by schema. The job counts zone lookup rows,
   overwrites `nyc_taxi.raw.landing_inventory` (one row per file), prints JSON, and fails if any check fails.
4. After this step the Volume holds 3 + 3 Parquet files, the zone lookup and the manifest; the only table is
   `raw.landing_inventory`. Nothing reads the files yet (Phase 3).

## Single-run walkthrough: Phase 3 pipeline update

Starting point: `landing/yellow` holds 2026-01..03 (Phase 2); no pipeline tables exist.

1. `databricks bundle deploy` creates pipeline `nyc_taxi_etl` (serverless, catalog `nyc_taxi`, default schema `bronze`,
   configuration `nyc_taxi.catalog`) and job `pipeline_report`.
2. `databricks bundle run nyc_taxi_etl --validate-only` builds the dataset graph and checks names/types without reading data.
3. `databricks bundle run nyc_taxi_etl` starts one triggered update:
   - **bronze.yellow_trips_raw** (streaming table): Auto Loader picks up the 3 Parquet files not seen before
     (checkpoint and schema location are managed by the pipeline). Columns as delivered (20) + `_rescued_data`
     (added by Auto Loader) + `_source_file` + `_ingested_at`. Fail rule `source_file_present`.
   - **yellow_trips_flagged** (private materialized view, not in Unity Catalog): `standardize` (snake_case, types,
     `TIMESTAMP_NTZ`, `source_month` from the file name, `request_source` null) then `flag_trips`
     (`quarantine_reasons`, duplicates, refund reversals (D-49), `is_quarantined`). `expect_all` records pass/fail counts per rule.
   - **silver.yellow_trips**: valid rows + `pickup_date`, `pickup_hour`, `trip_duration_min`; warn rules counted.
   - **silver.yellow_trips_quarantine**: rejected rows + `quarantine_reasons` + `primary_reason`.
   - **silver.taxi_zones**: 265 rows from `reference/taxi_zone_lookup.csv`.
   - **gold.zone_hour_demand**: one row per zone and local hour with ≥ 1 trip; **gold.daily_borough_summary**: one row per date and borough.
     Both read the zone lookup **straight from the CSV** (`_zones_from_file`), not from `silver.taxi_zones` (D-32).
4. `databricks bundle run pipeline_report` counts every table, splits quarantine by reason, reads the latest update's
   duration from `event_log('<pipeline id>')`, runs `check_run` (accounting, landed counts, hour pattern, every gold row has a
   borough, ≥ 4 boroughs per day, gold trip sum = silver rows), appends one row to `raw.pipeline_run_report`,
   prints JSON, and fails if any check fails.

## Single-run walkthrough: Phase 4 training job

`databricks bundle run train_model` runs two serverless Python tasks:
1. **build_features** (Standard env 6): reads `gold.zone_hour_demand` and the silver date range; builds the dense grid
   (every zone seen in gold × every local hour, zeros filled, DST gap hours removed); adds features (all ≥ 168 h old);
   writes `ml.zone_hour_features` with CTAS + `timestampNtz` feature; prints rows, zero rows, skipped hours, holidays.
2. **train_model** (Standard env 6 + `lightgbm==4.6.0` from PyPI): reads the feature table into pandas; `time_split`;
   volume buckets from train; fits 4 candidates on train with early stopping on validation (nested MLflow runs under
   `/Users/<you>/nyc_taxi_demand`); refits the best on train+val; predicts test with the model and both baselines;
   logs metrics per model × bucket; registers the LightGBM forecaster (pyfunc, returns trips) as a new version of
   `nyc_taxi.ml.zone_demand_lgbm`. Gate passed → alias `champion`. Gate failed → alias `challenger`, and if no champion exists
   the historical-mean forecaster is registered as another version with alias `champion` (D-40). Appends rows to
   `ml.model_evaluation`; prints JSON.

## Single-run walkthrough: Phase 5 replay run

`databricks bundle run replay_retrain` (state before run 1: landing = 2026-01..03, replay = 2026-04..06, champion = historical mean v4):
1. **land_next_month**: creates `ml.replay_log` if missing; `plan_landing` → `land 2026-04`; inserts (`2026-04`, `landing`);
   `move_file` replay → landing. If a month is still `landing` from a failed run, it resumes that month instead.
2. **landing_inventory**: re-checks every file (now 4 in landing, 2 in replay) → `raw.landing_inventory`.
3. **pipeline_update**: one triggered update; bronze ingests only the new file; silver/gold rebuilt. Retried once if it fails
   (expected at 2026-06 because of the new column).
4. **pipeline_report**: accounting + landed-count + hour + gold checks for all 4 months; stops the job on any problem.
5. **build_features**: rebuilds `ml.zone_hour_features` for 2026-01..04.
6. **retrain_evaluate**: backtest on 2026-04 (LightGBM + historical mean trained on 01..03; deployed champion scored as-is);
   decision (D-43 + D-46: promote LightGBM / keep the deployed champion / refreshed historical mean); LightGBM refit on 01..04 is
   always registered; aliases moved per the decision; rows `split = eval_2026-04` in `ml.model_evaluation`.
7. **batch_score**: champion forecasts 2026-05-01 00:00 … 05-07 23:00 for every zone → `gold.demand_predictions`
   (rows for that origin replaced); `replay_log` month set to `completed`.

## Function call graph

Generated: [`docs/callgraph.md`](callgraph.md). Main call chains today:

- `jobs.smoke_import.main` → `nyc_taxi.config.Names` → `Names.schema`, `Names.volume_root`
- `Names.table` → `Names.schema`; `Names.volume_path` → `Names.volume_root`
- `jobs.landing_inventory.main` → `landing.collect_file_facts` (→ `landing.sha256_of`) → `landing.build_report`
  (→ `landing.month_from_file_name`, `landing.schema_groups`); also `landing.parse_manifest_csv`, `Names.table`
- `pipeline.nyc_taxi_pipeline.yellow_trips_flagged` → `trips.standardize` (→ `_col_or_null`) → `trips.flag_trips` (→ `_failed_rules`);
  `yellow_trips` → `trips.valid_trips`; `yellow_trips_quarantine` → `trips.quarantined_trips`; `taxi_zones` → `trips.clean_zones`;
  `zone_hour_demand` / `daily_borough_summary` → `_zones_from_file` (→ `trips.clean_zones`) and `gold.*`
- `jobs.pipeline_report.main` → `pipeline_checks.check_run`; `Names.table`
- `jobs.build_features.main` → `calendar.nonexistent_local_hours`, `calendar.holidays_between`, `build.dense_demand` → `build.add_features`
- `jobs.train_model.main` → `splits.time_split`, `metrics.volume_buckets`, `model.fit` / `model.predict` (→ `model.to_xy`),
  `baselines.seasonal_naive`, `baselines.historical_mean`, `metrics.evaluate` (→ `mae`, `rmse`, `wape`),
  `forecasters.log_lgbm` / `forecasters.log_historical_mean` (→ `model_input`)
- `jobs.replay_land.main` → `replay.plan_landing`, `replay.move_file`, `landing.month_from_file_name`, `config.month_file_name`
- `jobs.retrain_evaluate.main` → `workflow.backtest_month` (→ `splits.fit_val_split`, `workflow.choose_candidate` → `model.fit`/`predict`,
  `baselines.*`, `metrics.volume_buckets`), `metrics.evaluate`, `gate.champion_decision` (→ `gate.promotion_decision`), `forecasters.log_lgbm` / `log_historical_mean`
- `jobs.batch_score.main` → `build.dense_demand` → `build.with_future_hours` → `build.add_features`; `forecasters.model_input`
- PowerShell scripts are not in the graph (pyan3 reads Python only).

## Key functions

| Name | File | What it does | Inputs | Output |
|---|---|---|---|---|
| `Names.schema` | `src/nyc_taxi/config.py` | Fully qualified schema name; rejects unknown schemas | schema name | `catalog.schema` |
| `Names.table` | `src/nyc_taxi/config.py` | Fully qualified table name | schema, bare table name | `catalog.schema.table` |
| `Names.volume_root` | `src/nyc_taxi/config.py` | Root path of the raw Volume | — | `/Volumes/<catalog>/raw/tlc` |
| `Names.volume_path` | `src/nyc_taxi/config.py` | Path of a folder in the Volume | folder | `/Volumes/<catalog>/raw/tlc/<folder>` |
| `month_file_name` | `src/nyc_taxi/config.py` | TLC file name for a month; validates month and year ≥ 2009 | year, month, service | `yellow_tripdata_YYYY-MM.parquet` |
| `main` | `src/jobs/smoke_import.py` | Smoke test: import package, check schemas and Volume exist | `--src-root`, `--catalog` | JSON on stdout; exit error on failure |
| `main` | `scripts/gen_callgraph.py` | Writes or checks `docs/callgraph.md` | `--check` | file / exit code |
| `parse_month`, `month_range` | `src/nyc_taxi/landing.py` | Validate `YYYY-MM`; list months between two (inclusive) | strings | tuple / list |
| `month_from_file_name` | `src/nyc_taxi/landing.py` | Month from a TLC file name, else `None` | file name | `YYYY-MM` / `None` |
| `collect_file_facts` | `src/nyc_taxi/landing.py` | Size, SHA-256, footer rows, columns of each file in given folders | root path, folders | `list[FileFacts]` |
| `build_report` | `src/nyc_taxi/landing.py` | Compare with manifest; detect month in two folders; totals; schema groups | facts, manifest rows | dict with `ok`, `problems`, `totals`, `schemas`, `files` |
| `schema_groups` | `src/nyc_taxi/landing.py` | Group months by identical columns; added/removed vs first | facts | list of dicts |
| `parse_manifest_csv` | `src/nyc_taxi/landing.py` | Read manifest written by PowerShell (handles BOM, quotes, extra columns) | CSV text | `list[ManifestRow]` |
| `main` | `src/jobs/landing_inventory.py` | Phase 2 inventory job | `--src-root`, `--catalog` | table `raw.landing_inventory`, JSON; error on failure |
| `main` | `scripts/inspect_tlc_source.py` | Footer facts of source files via HTTP range requests | start, end month | `reports/tlc_source_footers.csv` |
| `standardize` | `src/nyc_taxi/transforms/trips.py` | Raw → typed snake_case columns, NTZ timestamps, `source_month`, missing columns as typed nulls | bronze DataFrame | DataFrame |
| `flag_trips` | `src/nyc_taxi/transforms/trips.py` | Adds `quarantine_reasons` (failed `QUARANTINE_RULES` + `refund_reversal` + `duplicate`) and `is_quarantined`; a negative-fare row is a reversal if a positive-fare row has the same pickup/dropoff times, zones and \|fare\| (D-49) | standardized DataFrame | DataFrame |
| `valid_trips` | `src/nyc_taxi/transforms/trips.py` | Valid rows + `pickup_date`, `pickup_hour`, `trip_duration_min` | flagged | DataFrame |
| `quarantined_trips` | `src/nyc_taxi/transforms/trips.py` | Rejected rows + `primary_reason` | flagged | DataFrame |
| `clean_zones` | `src/nyc_taxi/transforms/trips.py` | Zone lookup CSV → `location_id, borough, zone, service_zone` | CSV DataFrame | DataFrame |
| `zone_hour_demand` | `src/nyc_taxi/transforms/gold.py` | Trips per zone × local hour (observed hours only) + averages + zone names | silver, zones | DataFrame |
| `daily_borough_summary` | `src/nyc_taxi/transforms/gold.py` | Trips and amounts per date × borough | silver, zones | DataFrame |
| `check_run` | `src/nyc_taxi/pipeline_checks.py` | Accounting, bronze vs landed per month, quiet/busy hour, gold borough coverage, gold trip sum = silver | counts | list of problems |
| `_zones_from_file` | `src/pipeline/nyc_taxi_pipeline.py` | Zone lookup from the Volume CSV for `taxi_zones` and both gold tables (D-32) | — | DataFrame |
| `main` | `src/jobs/pipeline_report.py` | Phase 3 report | `--src-root`, `--catalog`, `--pipeline-id` | row in `raw.pipeline_run_report`, JSON; error on failure |
| `dense_demand` | `src/nyc_taxi/features/build.py` | Zone × local-hour grid, zeros filled, gap hours skipped | gold, zone ids, start, end, skip hours | DataFrame |
| `add_features` | `src/nyc_taxi/features/build.py` | Lags, rolling, long-run means, `base_slot_mean`, calendar | dense grid, holidays | DataFrame |
| `nonexistent_local_hours` | `src/nyc_taxi/features/calendar.py` | Wall-clock hours that do not exist in a time zone | start, end, tz | list of datetimes |
| `us_federal_holidays`, `holidays_between` | `src/nyc_taxi/features/calendar.py` | Holiday dates by rule | year / date range | dates |
| `time_split` | `src/nyc_taxi/training/splits.py` | Warm-up / train / val / test dates | first, last day | `Split` |
| `volume_buckets`, `evaluate`, `mae`, `rmse`, `wape` | `src/nyc_taxi/training/metrics.py` | Buckets from train; metrics overall and per bucket | DataFrames / arrays | dict / list / float |
| `seasonal_naive`, `historical_mean` | `src/nyc_taxi/training/baselines.py` | Baseline forecasts | DataFrames | Series |
| `fit`, `predict`, `to_xy` | `src/nyc_taxi/training/model.py` | Train the correction model; forecast = max(0, base + output) | DataFrames, params | Booster / array |
| `log_lgbm`, `log_historical_mean`, `model_input` | `src/nyc_taxi/registry/forecasters.py` | Log a forecaster as an MLflow model-from-code (optionally registered) | booster or fit data, example | `ModelInfo` |
| `LgbmForecaster.predict`, `HistoricalMeanForecaster.predict` | `src/nyc_taxi/registry/*_forecaster.py` | Loaded model: forecast trips from `FEATURES` + `base_slot_mean` | DataFrame | array |
| `plan_landing` | `src/nyc_taxi/replay.py` | land / resume / done from replay files + log | months, log rows | dict |
| `move_file` | `src/nyc_taxi/replay.py` | Copy → size check → rename → delete source; repairs a half-done move | src, dst | outcome string |
| `promotion_decision` | `src/nyc_taxi/training/gate.py` | D-43 check against the refreshed historical mean | WAPE by bucket (challenger, reference), thresholds | dict with `promote` |
| `champion_decision` | `src/nyc_taxi/training/gate.py` | D-46 decision: promote / keep deployed / refreshed mean | WAPE by bucket (challenger, refreshed mean, deployed), thresholds | dict with `action` |
| `choose_candidate`, `backtest_month` | `src/nyc_taxi/training/workflow.py` | Candidate search; train on history, predict a month with LightGBM + baselines | DataFrames, dates | dict |
| `fit_val_split` | `src/nyc_taxi/training/splits.py` | Train/val on all history (last 14 days = val) | first, last day | `Split` |
| `with_future_hours` | `src/nyc_taxi/features/build.py` | Future grid rows with NULL trips for scoring | dense, zones, start, end, skip | DataFrame |
| `main` | `src/jobs/replay_land.py`, `retrain_evaluate.py`, `batch_score.py` | Phase 5 tasks 1, 6, 7 | `--src-root`, `--catalog` | see walkthrough |
| `main` | `src/jobs/build_features.py` | Phase 4 task 1 | `--src-root`, `--catalog` | `ml.zone_hour_features`, JSON |
| `main` | `src/jobs/train_model.py` | Phase 4 task 2 | `--src-root`, `--catalog`, `--alias` | MLflow runs, UC model version, `ml.model_evaluation`, JSON |
| `download_tlc.ps1` | `scripts/` | Download + verify + manifest | `-Months`, `-Service`, `-OutDir`, `-Force` | files, `manifest.csv` |
| `upload_to_volume.ps1` | `scripts/` | Upload to landing or replay; guards against a month in both | `-Months`, `-Target`, `-Catalog`, `-DbProfile`, `-LocalDir`, `-IncludeReference`, `-Force` | files in Volume |

## Data flow

| Layer | Object | Status |
|---|---|---|
| raw files | Volume `nyc_taxi.raw.tlc`: `landing/yellow/` (Auto Loader input), `replay/yellow/` (held back, D-17), `reference/` (zone lookup) | created by bundle (Phase 1); empty |
| raw table | `nyc_taxi.raw.landing_inventory`: one row per Parquet file (`inventory_run_utc, folder, file_name, month, bytes, rows, n_columns, columns, sha256, size_match, sha256_match`); overwritten each run | Phase 2 |
| raw table | `nyc_taxi.raw.pipeline_run_report`: one row appended per `pipeline_report` run (`ok`, bronze/silver/quarantine rows, full JSON) | Phase 3 |
| bronze | `bronze.yellow_trips_raw` — streaming table; key: none (raw rows); lineage `_source_file`, `_ingested_at`; fail rule `source_file_present`; Auto Loader checkpoint/schema managed by the pipeline | Phase 3 |
| silver (private) | `yellow_trips_flagged` — materialized view, not published; `expect_all(QUARANTINE_RULES)` (warn, metrics only) | Phase 3 |
| silver | `silver.yellow_trips` — valid trips; no natural key (TLC has no trip id), exact duplicates and refund reversals removed; warn rules `WARN_RULES` (incl. `non_negative_amounts` since D-49: negative-amount trips without a positive twin are kept) | Phase 3 |
| silver | `silver.yellow_trips_quarantine` — rejected rows, `quarantine_reasons`, `primary_reason` | Phase 3 |
| silver | `silver.taxi_zones` — key `location_id`; fail rule `location_id_present` | Phase 3 |
| gold | `gold.zone_hour_demand` — key (`pu_location_id`, `pickup_hour`); observed hours only (D-28); zones from the CSV (D-32) | Phase 3 |
| gold | `gold.daily_borough_summary` — key (`pickup_date`, `borough`); `avg_fare` (both gold tables) ignores negative fares, `total_amount_sum` does not (D-49) | Phase 3 |
| gold | `gold.demand_predictions` — key (`forecast_origin`, `pickup_hour`, `pu_location_id`); written by `batch_score`, not the pipeline (D-44) | Phase 5 |
| ml | `ml.replay_log` — one row per replayed month: `month, status (landing/completed), file_name, landed_at, completed_at` (D-41) | Phase 5 |

Invariants checked after every update: bronze rows = silver rows + quarantine rows; bronze rows per month = landed rows per month;
sum of gold `trip_count` = silver rows; every gold zone-hour row has a borough; ≥ 4 boroughs per day in `daily_borough_summary`.

Known input change from Phase 2: files from 2026-06 have a 21st column `request_source` (string). It arrives with the third replay month (D-24); the first update that sees it stops once and succeeds on rerun (D-29). Silver already has the column (null before 2026-06).

Timestamps: New York local wall-clock time as `TIMESTAMP_NTZ` (D-26). On 2026-03-08 local 02:00–02:59 does not exist (DST).

## ML flow

- **Target:** trips per pickup zone per local hour (D-07). **Horizon:** 7 days (D-33).
- **Feature table:** `nyc_taxi.ml.zone_hour_features`, key (`pu_location_id`, `pickup_hour`); `FEATURES` in `features/build.py` (15 columns; model input = `FEATURES` + `base_slot_mean`);
  `base_slot_mean` = leak-free long-run mean of the same zone × weekday × hour (D-34, D-37).
- **Split (D-35)** for 2026-01..03: train 01-08..03-03, validation 03-04..03-17, test 03-18..03-31.
- **Baselines (D-36):** seasonal naive (same hour last week), historical mean (zone × weekday × hour, fit period).
- **Model (D-37):** LightGBM learns `trip_count − base_slot_mean`; forecast = max(0, base + output); L1 objective; best of 4 candidates on validation.
- **Tracking:** MLflow experiment `/Users/<you>/nyc_taxi_demand`; parent run + one nested run per candidate.
- **Registry:** Unity Catalog `nyc_taxi.ml.zone_demand_lgbm`; aliases `champion` / `challenger` (no stages, D-04).
  Versions are pyfunc models with the same input (`FEATURES` + `base_slot_mean`) and output (trips): LightGBM or historical mean (D-40).
  First run: LightGBM → `challenger`, historical mean → `champion` unless LightGBM passes the D-38 gate. Promotion gate for retraining: D-43 + D-46.
  Load any version with `mlflow.pyfunc.load_model("models:/nyc_taxi.ml.zone_demand_lgbm@champion")` and pass `registry.forecasters.model_input(df)`.
- **Monthly retraining (Phase 5):** backtest on the new month with both methods trained on the same history (D-42). LightGBM becomes
  champion only if ≥ 2% better overall and ≤ 1% worse in busy zones than the refreshed historical mean (D-43) **and** at least as good
  as the deployed champion overall and in busy zones (D-46); otherwise the deployed champion stays if it beats the refreshed mean,
  else the refreshed mean becomes champion. Versions tagged `model_type`, `trained_through`, `eval_wape_<month>`.
- **Scoring:** champion forecasts the 168 hours after the last landed day → `gold.demand_predictions` (D-44).
- **Results table:** `nyc_taxi.ml.model_evaluation` (append; one row per model × bucket per run).
- **Environment:** Standard serverless env 6 + `lightgbm==4.6.0` from PyPI (D-39; replaces D-16).

## Failure paths

| What fails | How it shows up | What happens | How to recover |
|---|---|---|---|
| CLI login expired | `bundle` commands fail with an auth error | nothing deployed | `databricks auth login --host https://<workspace>.cloud.databricks.com --profile nyc-free` |
| Schema names renamed by development mode (**happened 2026-11-28, before deploy**) | `bundle summary` shows `dev_<user>_…` schema names | config and bundle disagree | do not deploy; `dev` target uses presets instead of `mode` (D-22); test `test_dev_target_does_not_rename_resources` guards it |
| Catalog creation through the bundle (**happened 2026-11-28**) | `bundle deploy`: `400 INVALID_STATE: Metastore storage root URL does not exist`; schemas/Volume fail with "dependency failed" | job still deploys | catalog removed from the bundle; create it once with `scripts/create_catalog.sql` (D-23) |
| Catalog `nyc_taxi` missing | `bundle deploy`: schema creation fails (catalog not found) | job still deploys | run `scripts/create_catalog.sql` in the SQL editor, deploy again |
| `nyc_taxi` cannot be imported in the job | smoke job fails with `ModuleNotFoundError` | job run fails | check `--src-root` path in the run's parameters; D-19 option (b) as fallback |
| Schema or Volume missing | smoke JSON shows `exists: false`; job fails | job run fails | re-run `bundle deploy`, check the error |
| `bundle destroy` run by mistake | jobs removed | catalog, schemas, Volume and data stay (`prevent_destroy`) | `bundle deploy` again |
| Scripts blocked by execution policy | "running scripts is disabled on this system" | script does not start | `Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass`, then run again |
| Download incomplete or corrupt | `size mismatch` or `PAR1 marker missing` error from `download_tlc.ps1` | the `.part` file is removed / script stops | run again (complete files are skipped) |
| Month already in the other folder | `upload_to_volume.ps1`: "A month must be in only one folder" | nothing uploaded (checks run before any upload) | remove it with `databricks fs rm dbfs:/Volumes/nyc_taxi/raw/tlc/<folder>/yellow/<file> -p nyc-free` |
| Upload interrupted | `upload failed` error | earlier files are uploaded; manifest not yet updated | run the same command again (uploaded months are skipped) |
| Manifest in the Volume lacks older files (**happened 2026-12-03**, step 2) | `landing_inventory`: older months `size_match`/`sha256_match` false ("not in manifest") | job stops before the pipeline; the month already moved stays `landing` | run `download_tlc.ps1` for those months locally (existing files are skipped, manifest rows rebuilt), re-upload the manifest (`upload_to_volume.ps1 -Months <a landed month> -Target landing`), run `replay_retrain` again (resumes) |
| Volume file differs from download | inventory JSON `problems`: size or SHA-256 differs; job fails | `raw.landing_inventory` still written with `size_match/sha256_match = false` | `upload_to_volume.ps1 … -Force` for that month, run inventory again |
| Manifest or zone lookup missing in Volume | inventory `problems`; job fails | table still written | re-run the upload (manifest is always uploaded; zone needs `-IncludeReference`) |
| Pipeline graph error (bad name, import error) | `--validate-only` or update fails at "initializing"/"setting up tables" | no data processed | read the error in the pipeline UI; fix code; validate again |
| New column in a landing file (expected at 2026-06) | update fails with `UnknownFieldException` on `bronze.yellow_trips_raw` | schema updated, update stops (development mode: no auto-retry, D-29) | run the update again; it continues with the new column |
| Table feature missing (**happened 2026-11-29**) | update fails at SETTING_UP_TABLES: `DELTA_FEATURES_REQUIRE_MANUAL_ENABLEMENT … timestampNtz` | no data processed | every dataset sets `config.NTZ_TABLE_PROPERTIES` (D-31); test `test_every_dataset_enables_timestamp_ntz_feature` |
| Fail rule broken (`source_file_present`, `location_id_present`) | update fails naming the expectation | nothing written for that dataset | inspect the source file / zone CSV; fix and rerun |
| Report run before the first real update | `pipeline_report`: "These tables do not exist yet … Run the pipeline update first" | job fails, nothing written | `databricks bundle run nyc_taxi_etl`, then the report |
| Gold built from an unfinished input (**happened 2026-11-29**, update 989067dc) | all boroughs null; daily_borough_summary one row per day; report said ok (checks missing then) | wrong gold, no error | gold reads zones from the CSV (D-32); report now fails on null boroughs, < 4 boroughs/day, or gold trips ≠ silver rows |
| Workspace file unreadable (**happened 2026-11-30**, run 659446000416340) | `OSError: [Errno 5] Input/output error` importing `.../files/src/nyc_taxi/features/__init__.py` | task fails at import | change the file's content so `bundle deploy` uploads it again; keep the repo outside OneDrive (likely, not proven, cause: file locked or half-synced during upload) |
| Spark Connect metadata in pandas (**happened 2026-11-30**, run 813100681746649) | `TypeError: Object of type PlanMetrics is not JSON serializable` in `to_parquet` while logging the historical mean | LightGBM already registered as `challenger`; no champion; no evaluation rows | `df.attrs` cleared after `toPandas()` and in `forecasters._plain`; test `test_historical_mean_ignores_non_json_attrs` |
| `lightgbm` install fails in `train_model` | task fails at environment setup | no training | check PyPI reachability; D-39 fallback options |
| Too few days for the split | `time_split`: "not enough days" | task fails | land more months (needs ≥ 7 + 14 + 14 + some train days) |
| Model registration refused | `train_model` fails at `log_model(registered_model_name=...)` | MLflow run exists, no model version | read the error; check UC privileges on schema `ml` |
| Gate fails (model not better than baselines) | JSON `gate.passed: false`; `registered.challenger` set | LightGBM = `challenger`; historical mean registered as `champion` if none exists (D-40) | expected with 3 months of data; Phase 5 retraining decides promotion |
| Nothing left to replay | `land_next_month`: "Nothing left in replay/" | job stops at task 1 | expected after 3 runs |
| Run failed after landing | later task fails; month stays `landing` in `ml.replay_log` | next run resumes the same month (lands nothing new) | fix the cause, run `replay_retrain` again |
| Serverless auto-retry of a task | task output appears twice; may add an extra registry version | tasks are safe to repeat (D-41); extra versions stay as history | none needed |
| Feature table older than the new month | `retrain_evaluate`: "feature table ends … before …" | job stops | check `pipeline_update` / `build_features` outputs |
| Champion replaced by a worse model (**happened 2026-12-01**, June run) | `champion_deployed` WAPE below the new LightGBM's on the same month | old gate promoted anyway | fixed by D-46; correct the alias with `databricks registered-models set-alias … champion <version>` and re-score with `databricks bundle run replay_retrain --only batch_score` |
| Wrong CLI command for aliases (**happened 2026-12-04**) | `unknown command "get-alias" for "databricks registered-models"` | nothing | use `databricks model-versions get-by-alias nyc_taxi.ml.zone_demand_lgbm champion -p nyc-free` (CLI reference checked 2026-12-04) |
| No `champion` alias | `retrain_evaluate` or `batch_score` fails getting the alias | job stops | run `train_model` (Phase 4) once |
| Warehouse name lookup fails at deploy | `bundle deploy`: no warehouse named "Serverless Starter Warehouse" | dashboard not deployed | `databricks warehouses list -p nyc-free`; put the real name in `databricks.yml` (`variables.warehouse_id.lookup`) |
| Tables show "Invalid widget definition is imported" (**happened 2026-12-02**) | every table widget empty with that message | charts still render | table spec needs `invisibleColumns`, `itemsPerPage`, `paginationSize`, `withRowNumber` (as in the Databricks example); test `test_table_widgets_carry_the_example_keys` |
| Dashboard widget shows old data (**happened 2026-12-04**, daily forecast chart) | a chart misses recent weeks while tables on the same data show them | nothing wrong in the tables | run the widget's query in the SQL editor to check the data, then refresh the widget (⋮ → Refresh) or reload the page |
| Dashboard widget empty or broken | widget shows an error / no data | dashboard still deploys | check the dataset query in `src/dashboards/sql`; rebuild with `scripts/build_dashboard.py`; tests check field names locally |
| D-49 rule change not picked up | after the update, `pipeline_report` `quarantine_by_primary_reason` still shows `non_negative_amounts` and no `refund_reversal` | old split stays | run `databricks bundle run nyc_taxi_etl --full-refresh-all` (re-reads all landed files; larger compute), then the report |
| Accounting or landed-count mismatch | `pipeline_report` JSON `problems`; job fails | report row still appended with `ok = false` | compare `bronze_by_month` with `landed_by_month`; `--full-refresh-all` if bronze double-read a file |
| Timestamp shift | `pipeline_report`: quietest/busiest hour outside 02–06 / 14–21 | job fails | check `silver_pickup_ts_type`; fix `standardize` cast (D-26) |
| Second pipeline started | Free Edition: one active pipeline per type | start refused | stop the other pipeline update first |
| Daily quota exceeded | runs fail to start / compute stopped | nothing runs until reset | wait for reset; data and settings are kept (docs) |
| Call graph stale | CI step "Call graph is up to date" fails | PR shows red | `python scripts/gen_callgraph.py`, commit the result |

## Configuration reference

| Setting | Default | Where set | Where read |
|---|---|---|---|
| bundle variable `catalog` | `nyc_taxi` | `databricks.yml` | `resources/uc.yml`, `resources/smoke_job.yml`; must match the name in `scripts/create_catalog.sql` (test checks) |
| bundle variable `warehouse_id` | lookup by name `Serverless Starter Warehouse` | `databricks.yml` | `resources/dashboard.yml` (D-47) |
| `workspace.profile` | `nyc-free` | `databricks.yml` | Databricks CLI |
| `targets.dev.presets.trigger_pause_status` | `PAUSED` | `databricks.yml` | applied by the CLI to all schedules/triggers at deploy (D-22) |
| `targets.dev.presets.pipelines_development` | `true` | `databricks.yml` | applied by the CLI to pipelines at deploy (Phase 3) |
| `DEFAULT_CATALOG` | `nyc_taxi` | `src/nyc_taxi/config.py` | `Names`; test checks it equals the bundle variable |
| `SCHEMA_RAW/BRONZE/SILVER/GOLD/ML` | `raw`, `bronze`, `silver`, `gold`, `ml` | `config.py` | `Names.schema`; test checks `uc.yml` matches |
| `RAW_VOLUME` | `tlc` | `config.py` | `Names.volume_root`; test checks `uc.yml` matches |
| `FOLDER_LANDING_YELLOW` | `landing/yellow` | `config.py` | `landing_inventory.py`, `replay_land.py`, `pipeline_report.py`, pipeline Auto Loader path; same path in `upload_to_volume.ps1` |
| `FOLDER_REPLAY_YELLOW` | `replay/yellow` | `config.py` | `landing_inventory.py`, `replay_land.py`; same path in `upload_to_volume.ps1` |
| `FOLDER_REFERENCE` | `reference` | `config.py` | `landing_inventory.py`, pipeline (`taxi_zones`, `_zones_from_file`) |
| `FOLDER_MANIFEST`, `MANIFEST_FILE` | `manifest`, `manifest.csv` | `config.py` | `landing_inventory.py`; written by `upload_to_volume.ps1` (path hard-coded there) |
| `ZONE_LOOKUP_FILE` | `taxi_zone_lookup.csv` | `config.py` | `landing_inventory.py`, pipeline `taxi_zones`; same name in both PowerShell scripts |
| `TABLE_*` (bronze/flagged/silver/quarantine/zones/gold/report) | see `config.py` | `config.py` | pipeline, `pipeline_report.py` |
| `NTZ_TABLE_PROPERTIES` | `{"delta.feature.timestampNtz": "supported"}` | `config.py` | `table_properties` of every pipeline dataset (D-31) |
| `PIPELINE_CONF_CATALOG` | `nyc_taxi.catalog` | `config.py` | pipeline reads it with `spark.conf.get`; value set in `resources/pipeline.yml` `configuration` |
| `QUARANTINE_RULES`, `WARN_RULES`, `BRONZE_FAIL_RULES` | 7 / 5 / 1 rules (D-27, D-49) | `transforms/trips.py` | pipeline expectations, `flag_trips`, `pipeline_report` |
| `REFUND_REASON`, `REFUND_MATCH_COLUMNS`, `DUPLICATE_REASON` | `refund_reversal`; pickup/dropoff times + zones (+ \|fare\|); `duplicate` | `transforms/trips.py` | `flag_trips` (D-49, D-27) |
| `LAG_HOURS`, `FEATURES`, `BASE` | 168/336/504/672; 15 columns; `base_slot_mean` | `features/build.py` | `add_features`, training, registry |
| `QUIET_HOURS_LOCAL`, `BUSY_HOURS_LOCAL`, `MIN_BOROUGHS_PER_DAY` | 02–06, 14–21, 4 | `pipeline_checks.py` | `check_run` (D-30, D-32) |
| pipeline `serverless`, `continuous`, `channel` | `true`, `false`, `CURRENT` | `resources/pipeline.yml` | Lakeflow |
| pipeline `development` | `true` (preset `pipelines_development`, D-22) | `databricks.yml` | Lakeflow: no automatic retries (D-29) |
| `HORIZON_HOURS` | `168` | `config.py` | `features/build.py` (rolling windows, min feature age), `train_model.py`, `batch_score.py` |
| `LOCAL_TZ` | `America/New_York` | `config.py` | `build_features.py`, `batch_score.py` (DST gap hours) |
| `TABLE_FEATURES`, `TABLE_MODEL_EVALUATION`, `REGISTERED_MODEL`, `ALIAS_*`, `EXPERIMENT_NAME` | see `config.py` | `config.py` | Phase 4 jobs |
| `CANDIDATES`, `BASE_PARAMS`, `MAX_ROUNDS`, `EARLY_STOP` | 4 candidates; lr 0.05; 2000; 50 | `training/model.py` | `training/workflow.py` (used by `train_model.py` and `retrain_evaluate.py`) |
| `BUSY_SHARE`, `MID_SHARE` | 0.20, 0.30 | `training/metrics.py` | `volume_buckets` |
| `time_split` warm-up / val / test days | 7 / 14 / 14 | `training/splits.py` | `train_model.py` |
| task dependency | `lightgbm==4.6.0` | `resources/training_job.yml`, `resources/replay_job.yml` | serverless env `ml` (D-39) |
| `MIN_WAPE_GAIN`, `MAX_BUSY_REGRESSION` | 0.02, 0.01 | `config.py` | `retrain_evaluate.py` gate (D-43) |
| `TABLE_REPLAY_LOG`, `TABLE_PREDICTIONS` | `replay_log` (ml), `demand_predictions` (gold) | `config.py` | Phase 5 jobs |
| replay schedule | `0 0 6 1 * ?`, America/New_York, **PAUSED** | `resources/replay_job.yml` | Lakeflow Jobs (D-45) |
| pipeline task retries | `max_retries: 1`, 60 s | `resources/replay_job.yml` | Lakeflow Jobs (D-29, D-45) |
| job parameter `--pipeline-id` | `${resources.pipelines.nyc_taxi_etl.id}` | `resources/pipeline_report_job.yml` | `pipeline_report.py` (event log) |
| `TABLE_LANDING_INVENTORY` | `landing_inventory` (schema `raw`) | `config.py` | `landing_inventory.py` |
| `download_tlc.ps1 -OutDir` | `<repo>\data\tlc` | script param | download target; use a folder outside OneDrive |
| `upload_to_volume.ps1 -Catalog`, `-DbProfile`, `-LocalDir` | `nyc_taxi`, `nyc-free`, `<repo>\data\tlc` | script params | must match `DEFAULT_CATALOG` and the CLI profile |
| job parameter `--src-root` | `${workspace.file_path}/src` | every job resource file | every entry point in `src/jobs/` |
| bundle variable `serverless_env_version` | `6` | `databricks.yml` | every job resource file (environment version) |

## How to add things

- **Replay the next held-back month:** `databricks bundle run replay_retrain` (one month per run).
- **A new month of data:** `.\scripts\download_tlc.ps1 -Months "YYYY-MM" -OutDir C:\tlc_data`, then
  `.\scripts\upload_to_volume.ps1 -Months "YYYY-MM" -Target landing -LocalDir C:\tlc_data` (or `-Target replay` to hold it back),
  then `databricks bundle run landing_inventory`. Check `python scripts/inspect_tlc_source.py` first for schema changes.
- **A new gold table:** write a pure function in `src/nyc_taxi/transforms/gold.py` with a test in `tests/test_transforms.py`;
  add a `TABLE_*` name in `config.py`; add a `@dp.materialized_view` in `src/pipeline/nyc_taxi_pipeline.py` that calls it;
  run `python scripts/gen_callgraph.py`; deploy; validate-only; run.
- **A new quality rule:** add it to `QUARANTINE_RULES` or `WARN_RULES` in `transforms/trips.py` with a test; log the choice in `docs/decisions.md`.
- **A new feature:** add the column in `features/build.py::add_features`, add its minimum age to `FEATURE_MIN_AGE_HOURS`
  (must be ≥ `HORIZON_HOURS`; a test enforces it) and its name to `FEATURES`; add a test in `tests/test_features.py`;
  run `python scripts/gen_callgraph.py`; deploy; `databricks bundle run train_model`.
- **A new schema or Volume:** add it to `resources/uc.yml` (with `prevent_destroy: true`) and to `config.py`; `tests/test_config.py` will fail until both match.

---

## Execution log

### Phase 0: feasibility gate (2026-11-28)

**Built:** setup guide, feasibility notebook, throwaway bundle, decision log (D-01 to D-16).
**Files:** `docs/decisions.md`, `docs/execution.md`, `docs/phase0_setup.md`, `phase0/feasibility_bundle/databricks.yml`, `phase0/feasibility_bundle/src/phase0_feasibility.ipynb`
**Commit:** see `git log` for the commit that adds this section.

**Feasibility table** (real run, 2026-11-28, job run on cluster id `1128-212602-jhtp1xxk-v2n`; raw JSON output kept in chat, summarised here)

| Check | Result | Evidence |
|---|---|---|
| CLI installed, version ≥ 1.20.0 | PASS | `databricks version` → 1.28.0 (winget), owner's output 2026-11-28 |
| Browser login (OAuth U2M) works | PASS | `databricks auth login` worked after trimming `--host` to the bare workspace URL; `current-user me` succeeded (owner report; output not pasted) |
| `bundle validate` / `deploy` on Free Edition | PASS (inferred) | job `[dev vt5285] phase0_feasibility` existed and ran, so deploy succeeded; validate/deploy console output not pasted |
| `bundle run`: job runs on serverless | PASS | RUNNING 16:25:52 → TERMINATED SUCCESS 16:26:42 local (≈50 s wall clock incl. startup) |
| Serverless Spark query | PASS | sum over 1M rows in 10.76 s; Spark 4.2.0; Python 3.12.3; session_tz=Etc/UTC; ansi=true |
| Workspace reaches TLC host (`d37ci6vzurychx.cloudfront.net`) | **FAIL** | `URLError: [Errno -3] Temporary failure in name resolution` for both the Parquet file and the zone CSV. DNS-level block: the host is not on Free Edition's trusted list |
| Workspace reaches PyPI | PASS | `pypi.org/simple/lightgbm/` HTTP 200, 80,215 bytes, 0.02 s |
| Create catalog / schema / Volume | PASS | `CREATE CATALOG` (default storage, no location), `CREATE SCHEMA`, `CREATE VOLUME` all succeeded |
| Write + read file in Volume | PASS | POSIX write/read of `/Volumes/nyc_taxi_phase0_check/check/landing/hello.txt`; `dbutils.fs.ls` listed it |
| Download to Volume, read with Spark | SKIP | TLC host blocked |
| `import lightgbm` on Standard env | FAIL (expected) | `ModuleNotFoundError`. `import mlflow` PASS, version 3.12.0 |
| `import lightgbm` on ML env | PASS | ML base environment selected in the notebook Environment pane; `lightgbm` 4.6.0, `mlflow` 3.12.0 (owner run 2026-11-28) |

**Ingestion path:** local download + CLI upload to a Volume. Measured: the workspace cannot resolve the TLC host, so direct download is not possible (D-06, D-17).

**Cleanup confirmed:** `databricks catalogs get nyc_taxi_phase0_check -p nyc-free` → `Catalog 'nyc_taxi_phase0_check' does not exist.`

**Docs findings that affect later phases** (from docs, not measured):
- Serverless sessions default to UTC and ANSI mode. TLC timestamps are local New York time with no zone, so Phase 3 must decide
  how to read them (likely as `TIMESTAMP_NTZ`) or hour-of-day features shift by 4–5 hours. ANSI mode turns bad casts into errors,
  not nulls, which matters for the quarantine design.
- Serverless streaming in notebooks/jobs supports only `availableNow`/`once` triggers. This does not limit Lakeflow pipelines.
- `df.checkpoint()` and `cacheTable` raise errors on serverless.
- Free Edition model serving: no batch inference on custom models, so batch scoring runs inside a job task (as planned).
- A CLI-run notebook job on serverless needs no cluster config; Python script tasks need `environment_key`.

**Problems and fixes:**
- `databricks` not found right after `winget install`: the open PowerShell window had the old PATH. Fixed by reloading PATH (or opening a new window).
- `auth login` failed with "failed to get OAuth endpoints": `--host` included the sign-up query string (`/?email=…&o=…`). Fixed by using only `https://<workspace>.cloud.databricks.com`.
- The hand-off note said the session could reach the Databricks docs. It could not (403 on all docs hosts).
  Fixed by adding the docs hosts to the session environment (approved by owner).
- The session first opened the wrong repo (toxic-comment classifier). Switched to this repo; nothing was written to the other one.

**Open items:** none (closed 2026-11-28).

**Next actions**
- [x] Owner: Steps 1–4 in `docs/phase0_setup.md` (2026-11-28)
- [x] Fill the feasibility table and measured effect of D-06, D-12, D-13, D-14, D-15
- [x] Owner: Step 5 (ML env LightGBM check); D-16 filled
- [x] Owner: catalog `nyc_taxi_phase0_check` confirmed dropped
- [x] Owner: `databricks bundle destroy` (owner report 2026-11-28)
- [x] Owner: approved D-06 to D-17 (2026-11-28)
- [x] Phase 1 started after "go"

### Phase 1: repo scaffold (2026-11-28)

**Built:** `CLAUDE.md` (working rules, git conventions, log rules, Phase 0 facts); package `src/nyc_taxi/` with
`config.py`; main bundle (`databricks.yml`, `resources/uc.yml`, `resources/smoke_job.yml`); smoke job
`src/jobs/smoke_import.py`; `scripts/gen_callgraph.py` → `docs/callgraph.md`; `tests/test_config.py`; CI workflow;
`pyproject.toml`; `.gitignore`; `reports/metrics.csv` (header only); README stub. Decisions D-18 to D-21 (Proposed);
D-06 to D-17 set to Decided per owner approval.
**Files:** `CLAUDE.md`, `README.md`, `.gitignore`, `pyproject.toml`, `databricks.yml`, `resources/uc.yml`,
`resources/smoke_job.yml`, `src/nyc_taxi/**`, `src/jobs/smoke_import.py`, `scripts/gen_callgraph.py`,
`tests/test_config.py`, `.github/workflows/ci.yml`, `reports/metrics.csv`, `docs/callgraph.md`, `docs/decisions.md`, `docs/execution.md`
**Commit:** see `git log` for the commit that adds this section.

**Key numbers (real runs):**
- Local check in the build container, Python 3.13 (not the CI runner): `ruff check .` passed; `pytest -q` 13 passed in 0.09 s (16 after the D-22 and D-23 tests); call graph up to date (7 functions/classes, 5 edges).
- CI on GitHub (Python 3.12), run 46197746907 on commit `c4b294a`: install, lint, unit tests and call-graph check all succeeded (job ≈ 9 s, 22:39:32–22:39:41 UTC).
- `bundle summary` (2nd): plain schema names, job `smoke_import`.
- Catalog created with `scripts/create_catalog.sql` in the SQL editor (owner report; output not pasted).
- `bundle deploy` (after D-23): succeeded (inferred from the smoke run; deploy output not pasted).
- Smoke run `smoke_import`: RUNNING 19:22:09 → TERMINATED SUCCESS 19:22:49 local (≈40 s wall clock). `import_nyc_taxi: PASS`; 5/5 schemas exist; Volume `/Volumes/nyc_taxi/raw/tlc` exists with 0 entries; `status: PASS`.

**Problems and fixes:**
- Ruff linted the Phase 0 notebook (undefined `spark`/`dbutils` are notebook globals). Excluded `phase0/` from ruff (D-20).
- Docs did not say whether development mode renames UC schemas. Owner's `bundle summary` showed it does (`dev_vt5285_raw`, …). Not deployed. Replaced `mode: development` with presets (D-22) and added a test.
- First real `bundle deploy`: catalog creation refused by the catalogs API (`400 INVALID_STATE`, no metastore storage root); schemas and Volume not created; job `smoke_import` created. Moved catalog creation to `scripts/create_catalog.sql` (D-23), which uses the SQL path that worked in Phase 0.
- Owner first ran `validate`/`deploy` inside `phase0/feasibility_bundle/`, which re-created the Phase 0 job; removed again with `bundle destroy`.

**Open items:** merge `phase-1-scaffold` into `main`.

**Next actions**
- [x] Owner: first `bundle summary` — showed `dev_vt5285_` schema prefix; fixed (D-22)
- [x] Owner: `databricks bundle summary` again — plain names `raw`, `bronze`, `silver`, `gold`, `ml`; job `smoke_import` (D-22 works)
- [x] Owner: first `bundle deploy` — catalog refused by API (D-23)
- [x] Owner: ran `scripts/create_catalog.sql` in the SQL editor
- [x] Owner: `databricks bundle deploy`, `databricks bundle run smoke_import` — PASS
- [x] D-21 measured (first CI run green)
- [x] Fill measured effect of D-18, D-19, D-22, D-23
- [x] Owner: merge `phase-1-scaffold` into `main` (done, PR #6)
- [x] Owner: approved D-18 to D-23 (2026-11-29)
- [x] Phase 2 after "go"

### Phase 2: landing data (2026-11-29)

**Built:** `scripts/download_tlc.ps1` (download, size + `PAR1` check, SHA-256 manifest); `scripts/upload_to_volume.ps1`
(landing/replay upload with the one-folder-per-month guard); `src/nyc_taxi/landing.py` + `tests/test_landing.py`;
`src/jobs/landing_inventory.py` + `resources/landing_inventory_job.yml` (table `raw.landing_inventory`);
`scripts/inspect_tlc_source.py` → `reports/tlc_source_footers.csv`. Decisions D-24 (months), D-25 (how counts are made).
**Files:** the above, plus `src/nyc_taxi/config.py`, `pyproject.toml` (pyarrow 21.0.0 dev dependency), `docs/callgraph.md`,
`docs/decisions.md`, `docs/execution.md`
**Commit:** see `git log` for the commit that adds this section.

**Key numbers (real measurements so far):**
- Source check from the build container, 2026-11-29 (`reports/tlc_source_footers.csv`): yellow files published up to 2026-09;
  2026-10 returns HTTP 403. 2025-01 to 2026-05: 20 columns. 2026-06 to 2026-09: 21 columns (`request_source` added).
- Proposed months at the source: history 2026-01..03 = 11,077,206 rows, 190,739,682 bytes; replay 2026-04..06 = 11,759,324 rows,
  199,982,926 bytes. These are source-file footers, **not** landed counts.
- Local checks (build container, Python 3.13): `ruff` passed; 25 tests passed; call graph up to date.
- Landing inventory run 2026-11-29 (RUNNING 14:20:39 → TERMINATED SUCCESS 14:21:29 local; in-script 10.1 s): `ok: true`.
  landing/yellow 3 files, 190,739,682 bytes, **11,077,206 rows**; replay/yellow 3 files, 199,982,926 bytes, **11,759,324 rows**;
  every file size + SHA-256 matches the manifest; 2026-06 has 21 columns; zone lookup 265 zones. Rows in `reports/metrics.csv`.
- Download and upload times: not measured (script output not pasted).

**Problems and fixes:**
- The PowerShell scripts could not be run in the build container (installing PowerShell there was blocked), so they are
  untested until the owner's first run. (2026-11-29) First run worked: the inventory found all 6 files intact in the right folders. Written for Windows PowerShell 5.1: no PowerShell 7-only syntax; CLI calls go
  through a helper so expected CLI errors (e.g. a folder that does not exist yet) do not stop the script.

**Open items:** merge `phase-2-landing` into `main`.

**Next actions**
- [x] Owner: pull `phase-2-landing`, `databricks bundle deploy`
- [x] Owner: download 6 months, upload 3 to landing (+ zone lookup) and 3 to replay
- [x] Owner: `databricks bundle run landing_inventory` — `ok: true`
- [x] Fill D-24/D-25 measured effect and `reports/metrics.csv` from the inventory run
- [x] Owner: merge `phase-2-landing` into `main` (done; `main` includes phases 2–4 via PR #7, checked 2026-12-01)
- [x] Owner: approved D-24, D-25 (2026-11-29)

### Phase 3: Lakeflow pipeline bronze → silver → gold (2026-11-29)

**Built:** `src/nyc_taxi/transforms/trips.py`, `src/nyc_taxi/transforms/gold.py`, `src/nyc_taxi/pipeline_checks.py`,
`src/pipeline/nyc_taxi_pipeline.py`, `src/jobs/pipeline_report.py`, `resources/pipeline.yml`,
`resources/pipeline_report_job.yml`; tests `tests/test_transforms.py` (local PySpark), `tests/test_pipeline_checks.py`,
`tests/conftest.py`; CI installs Java 17 + PySpark 4.2.1. Decisions D-26 to D-30 (Proposed).
**Files:** the above, plus `src/nyc_taxi/config.py`, `pyproject.toml`, `.github/workflows/ci.yml`, `docs/callgraph.md`,
`docs/decisions.md`, `docs/execution.md`
**Commit:** see `git log` for the commit that adds this section.

**Key numbers:**
- Local profiling of the real 2026-01 file in the build container (PySpark 4.2.1, **not Databricks**; used to set rules):
  3,724,889 rows; timestamps read as `timestamp_ntz`; passenger_count null 29.21%; zero duration 1.21%; negative fare 1.06%;
  zones 264/265 0.16%; > 24 h 35 rows; outside month 7 rows; exact duplicates 0.
- Local preview of the full transform chain on 2026-01 (**not Databricks**): 90,976 rows (2.44%) quarantined;
  zone_hour_demand 122,293 rows over 260 zones; quietest hour 4, busiest 18; 54 s on the build container.
- Local checks: `ruff` passed; 39 tests passed in ~17 s.
- `bundle deploy` 2026-11-29: created `pipelines.nyc_taxi_etl` and `jobs.pipeline_report`.
- `bundle run nyc_taxi_etl --validate-only` 2026-11-29: update `0b75761f` WAITING_FOR_RESOURCES 20:45:40Z → COMPLETED 20:46:13Z
  (≈33 s). The dataset graph is valid on Databricks.
- First real update `1b7b1a4f` 2026-11-29: WAITING_FOR_RESOURCES 21:25:26Z → failed at SETTING_UP_TABLES 21:25:58Z
  (`timestampNtz` table feature missing on `silver.yellow_trips_quarantine`); no data processed. Fixed by D-31.
- Real update `989067dc` 2026-11-29 21:51:37Z → 21:53:24Z: **107 s**, COMPLETED (from the event log via `pipeline_report`).
- `pipeline_report` 2026-11-30 03:35Z, `ok: true`: bronze **11,077,206** = silver **10,836,573** + quarantine **240,633** (2.17%);
  bronze per month = landed per month (3,724,889 / 3,399,866 / 3,952,451); zones 265; zone_hour_demand 355,392;
  quietest hour 4, busiest 18; `pickup_ts` type `timestamp_ntz`. Rows in `reports/metrics.csv` (run_id `pipeline_update_989067dc`).
- **Anomaly:** `gold.daily_borough_summary` = 90 rows (one per day). Expected about 5–6 per day (local 2026-01 preview: 186 rows
  for 31 days). Diagnosis (owner SQL, 2026-11-30): all 355,392 zone_hour rows had null borough; joining the stored tables later
  matched all 355,392 → data fine; event log: gold flows started 21:52:15.9, before `taxi_zones` finished 21:52:52.
  Fix D-32: gold reads the zone CSV directly; new report checks. Why the pipeline did not wait for `taxi_zones`: not explained.
- Update `06a356ce` 2026-11-30 03:55:28Z → 03:56:27Z: **58.8 s** (no new files for bronze; silver + gold rebuilt).
  `pipeline_report` 03:57Z `ok: true`: silver 10,836,573, quarantine 240,633 (unchanged); zone_hour_demand 355,392 rows, **all with
  borough**; gold trip sum 10,836,573 = silver; daily_borough_summary **540** rows (90 days × 6 boroughs). run_id `pipeline_update_06a356ce`.

**Problems and fixes:**
- First real update failed: Delta needs the `timestampNtz` table feature for TIMESTAMP_NTZ columns; local tests cannot see
  Delta table features. Added the property to all 7 datasets plus a static test (D-31).
- `pipeline_report` was run before any real update (only validate-only had run), so the tables did not exist and it failed
  with a long stack trace. It now checks the tables exist first and says to run the pipeline update.
- `pyspark.pipelines` in open-source PySpark has no `expect*` and no `private`, so the pipeline file cannot run locally.
  Logic moved into tested functions; the pipeline is checked with `--validate-only` and `pipeline_report` (D-30).

**Open items:** why gold did not wait for `taxi_zones` in update 989067dc is unexplained (mitigated by D-32 and the checks); D-26 to D-32 approved (2026-11-30). Branches `phase-2-landing` and `phase-3-pipeline` not yet merged into `main` on GitHub (checked 2026-11-30); Phase 4 is built on `phase-3-pipeline`.

**Next actions**
- [x] Owner: merge `phase-2-landing` into `main` (done; `main` includes phases 2–4 via PR #7, checked 2026-12-01)
- [x] Owner: `databricks bundle deploy`, `databricks bundle run nyc_taxi_etl --validate-only` — COMPLETED
- [x] Owner: `databricks bundle run nyc_taxi_etl`, then `databricks bundle run pipeline_report` — ok: true (with gold anomaly)
- [x] Owner: ran the diagnostic queries (null boroughs confirmed; stored join works)
- [x] Owner: deploy, run the update, run the report — `ok: true`, gold correct
- [x] Fill D-26 to D-32 measured effects and `reports/metrics.csv` from the reports
- [x] Owner: approved D-26, D-27, D-29, D-30, D-31 (2026-11-30)
- [x] Owner: approved D-28, D-32 (2026-11-30)
- [x] Owner: merge `phase-2-landing`, then `phase-3-pipeline`, into `main` on GitHub (done; `main` includes phases 2–4 via PR #7, checked 2026-12-01)

### Phase 4: features, baselines, model (2026-11-30)

**Built:** `src/nyc_taxi/features/{build,calendar}.py`, `src/nyc_taxi/training/{splits,metrics,baselines,model}.py`,
`src/jobs/{build_features,train_model}.py`, `resources/training_job.yml`; tests `test_features.py`, `test_calendar.py`,
`test_training.py`; dev deps lightgbm 4.6.0, pandas 2.3.3, mlflow-skinny 3.12.0. Decisions D-33 to D-39 (Proposed); D-16 superseded.
**Files:** the above, plus `src/nyc_taxi/config.py`, `pyproject.toml`, `docs/*`.
**Commit:** see `git log` for the commit that adds this section.

**Key numbers (local, build container, real 2026-01..03 files; NOT Databricks):**
- Feature table: 561,340 rows (260 zones × 2,159 local hours); 205,948 zero rows; skipped 2026-03-08 02:00.
- Experiments, validation WAPE (historical mean on validation = 0.1954): raw-count model 0.2075 → + long-run means 0.2019
  → L1 objective 0.1983 → 1-day horizon 0.1960 → **correction model, L1: 0.1885** (chosen).
- Test (03-18..03-31), final design: WAPE all **0.1949** (historical mean 0.1932, seasonal naive 0.2386); busy 0.1645 (0.1599 / 0.1975);
  mid 0.4052 (0.4188 / 0.5208); quiet 0.7394 (0.8173 / 0.9871). **Model beats seasonal naive everywhere; beats historical mean only in
  mid and quiet zones; loses overall (by 0.9%) and in busy zones.** The D-38 gate would fail.
- Test was looked at 3 times (after experiments 1 and 2, then the final design); method choices after that used validation only.
- Local checks: ruff passed; 58 tests passed.
- **Databricks run 2026-11-30** (MLflow run `92e534b2394044c29a018ed9a0e5d8f4`, train task 99 s): chosen regression_l1, 63 leaves,
  96 rounds, val WAPE 0.1887. Test WAPE (all / busy / mid / quiet): **model 0.1977 / 0.1678 / 0.4041 / 0.7396**; historical mean
  0.1932 / 0.1599 / 0.4188 / 0.8173; seasonal naive 0.2386 / 0.1975 / 0.5208 / 0.9871. Gate failed (D-38) → version 3 (LightGBM) =
  `challenger`, version 4 (historical mean) = `champion` (D-40). Rows in `reports/metrics.csv` (run_id `mlflow_92e534b2…`).
  Local preview differed slightly (model test WAPE 0.1949, 31 leaves); Databricks numbers are the reported ones.

**Problems and fixes:**
- Main merged only up to Phase 1 on GitHub (phases 2–3 unmerged); Phase 4 built on `phase-3-pipeline`.
- Pandas categorical zone column broke MLflow input schema (local test); zone kept as int with `categorical_feature`.
- Choosing the ML environment for a job task is not possible in bundle YAML (docs); LightGBM from PyPI instead (D-39).
- ANSI divide-by-zero risk in the 4-week mean when no lag exists; guarded with `when(size > 0)`.

- (2026-11-30) Owner chose option A (D-40): historical mean = first champion, LightGBM = challenger; both registered as pyfunc
  models-from-code with the same input and output; MLflow round-trip tests added (60 tests pass locally).

- First `train_model` run (2026-11-30, run 659446000416340) failed in `build_features` at import: `[Errno 5] Input/output error`
  reading the deployed `src/nyc_taxi/features/__init__.py`. Docs list no such limit and the file is normal, so the workspace copy is
  most likely damaged. Fix: rewrote all package `__init__.py` docstrings (they were out of date) so the next deploy uploads fresh copies.
  Root cause not proven; the repo sits in OneDrive, which can lock or half-sync files while the CLI reads them.

- Second run (2026-11-30, run 813100681746649): `build_features` succeeded; `train_model` trained, evaluated, and **registered the
  LightGBM version with alias `challenger`** (so UC registry + PyPI LightGBM work on Free Edition), then failed saving the
  historical-mean tables: Spark Connect's `toPandas()` puts a `PlanMetrics` object in `df.attrs`, which `pandas.to_parquet` cannot
  write. Local Spark does not do this, so tests missed it. Fix: clear `df.attrs`; new test fails on the old code and passes on the fix.
  Left behind: LightGBM version 1 (`challenger`) from this run; the next run registers new versions and moves the aliases.

**Open items:** merge `phase-2-landing`, `phase-3-pipeline`, `phase-4-model` into `main` (in that order); move the local repo out of OneDrive; registry versions 1–2 (failed run) left as history.

**Next actions**
- [x] Owner: decided option A (D-40); approved D-33 to D-39 (2026-11-30)
- [x] Owner: `databricks bundle run train_model` — succeeded (third attempt)
- [x] Fill D-33 to D-40 measured effects and `reports/metrics.csv`
- [x] Owner: merge branches; say "go" for Phase 5 (done; `main` includes phases 2–4 via PR #7, checked 2026-12-01)

### Phase 5: monthly replay + retraining job (2026-11-30)

**Built:** `src/nyc_taxi/replay.py`, `src/nyc_taxi/training/{workflow,gate}.py`, `fit_val_split`, `with_future_hours`;
jobs `replay_land.py`, `retrain_evaluate.py`, `batch_score.py`; `resources/replay_job.yml` (7 tasks, schedule PAUSED);
`train_model.py` now uses the shared `workflow.choose_candidate`. Tests: `test_replay.py`, plus new cases in `test_training.py`,
`test_features.py`, `test_config.py`. Decisions D-41 to D-45 (Proposed).
**Commit:** see `git log` for the commit that adds this section.

**Key numbers (local simulation, build container, real 2026-01..04 files; NOT Databricks):**
- Feature table 2026-01..04: 748,540 rows, 260 zones.
- Backtest on 2026-04 (trained on 01..03): LightGBM WAPE all 0.1849 / busy 0.1557 / mid 0.3987 / quiet 0.8420; historical mean
  0.1929 / 0.1614 / 0.4282 / 0.8766; seasonal naive 0.2133 / 0.1773 / 0.4857 / 0.9851. Gate: gain 4.1%, busy −3.5% → **promote**.
- Future scoring rows for 2026-05-01..07: 43,680 (260 × 168), no missing features.
- Gate thresholds (2% / 1%) were set in code before this simulation ran.
- Local checks: ruff passed; 72 tests passed.
- **Databricks run 1 (2026-04)**, completed: WAPE all / busy / mid / quiet — LightGBM **0.1850 / 0.1557 / 0.3995 / 0.8426**;
  historical mean (refit) 0.1929 / 0.1614 / 0.4282 / 0.8766; champion as deployed (HM v4) 0.1988 / 0.1667 / 0.4397 / 0.8892;
  seasonal naive 0.2133 / 0.1773 / 0.4857 / 0.9851. Gate: +4.1% overall, −3.5% busy → promote. replay_log 05:31:44Z → 05:37:00Z.
  Matches the local simulation to the third decimal. Scoring: 43,680 rows for 2026-05-01..07 from **v5 (LightGBM)** → promotion confirmed.
- **Databricks run 2 (2026-05)**, completed (05:10:14Z → 05:18:30Z, ≈8.3 min): LightGBM **0.1950 / 0.1681 / 0.3904 / 0.7625**;
  historical mean 0.2075 / 0.1779 / 0.4136 / 0.8780; champion as deployed (v5) 0.2011 / 0.1729 / 0.3971 / 0.8396; seasonal naive
  all 0.2581, busy 0.2220. Gate: +6.0% overall, −5.5% busy → promote → v6 champion; scored 2026-06-01..07 (43,680 rows).
- **Finding:** v5 and the run-2 backtest model were trained on the same months but differ by 3.1% WAPE (candidate choice / rounds).
  Run-to-run noise is larger than the 1.4% the 2% gate was based on; revisit D-43 after run 3.
- **Forward forecast check:** v5's forecast for 2026-05-01..07, made before May landed: WAPE **0.1671**; predicted 857,997 vs
  actual 892,351 trips (−3.9%).
- **Databricks run 3 (2026-06)**, completed (05:23:29Z → 05:30:10Z, ≈6.7 min) with the new `request_source` column: LightGBM
  0.2117 / 0.1727 / 0.5658 / 1.8789; historical mean 0.2181 / 0.1762 / 0.5922 / 2.0703; **champion as deployed (v6) 0.2028 /
  0.1683 / 0.5357 / 1.5056**; seasonal naive all 0.2468, busy 0.2118. Gate: +2.9% overall, −2.0% busy → promoted, though the
  deployed v6 was 4.4% better on the same month (proposal D-46). Silver: 22,381,388 rows, 1,012,907 with `request_source`.
  Whether the pipeline task needed its retry was not captured.
- **June drift (local analysis of the real files, zones bucketed by Jan–Mar volume):** quiet-zone trips May 61,920 → June
  27,531 (−56%); mid 323,677 → 256,113 (−21%); busy −4%; vendor 1 805,221 → 613,145 (−24%). 26% of June trips carry
  `request_source` (mostly `HV0003`), 67% of quiet-zone June trips. Cause not known from the data; reported as an unexplained shift.
  It explains quiet-bucket WAPE > 1 in June.

**Problems and fixes:**
- Serverless auto-retries tasks by default (docs) and this cannot be switched off in bundle YAML → every replay task made safe to repeat (D-41).
- The Phase 2 landing inventory would make the pipeline report fail after a new month lands → inventory re-runs in the job.

- (2026-12-02) D-41 to D-46 approved. D-46 implemented (`champion_decision`); test replays the 3 real months: promote, promote, keep.
  73 tests pass locally.

- (2026-12-02) Live state corrected: `champion` → v6, `challenger` → v7 (CLI `set-alias`); `databricks bundle run replay_retrain
  --only batch_score` re-scored 2026-07-01..07 with v6. Predictions now: v5 = May 1–7 (43,680), v6 = June 1–7 + July 1–7 (87,360).
  The alias listing (`registered-models get`) output was not pasted; the predictions table shows v6 was used.

**Phase 5 status:** done. All 3 held-back months replayed; D-41 to D-46 decided.

**Open items:** whether the June pipeline task needed its retry (D-29) was not captured; merge `phase-5-replay`.

**Next actions**
- [x] Owner: `databricks bundle validate`, `databricks bundle deploy`
- [x] Owner: run 1 (2026-04) — completed; LightGBM passed the gate
- [x] Runs 2 and 3 (2026-05, 2026-06) completed
- [x] Fill D-41 to D-45 measured effects and `reports/metrics.csv` (runs 1–3)
- [x] Owner: approved D-41 to D-46 (2026-12-02)
- [x] Owner: deploy; set `champion` → v6, `challenger` → v7; re-scored July with v6 (2026-12-02)
- [ ] Phase 6 after "go"
- [ ] Owner: merge `phase-5-replay` into `main`

#### Checkpoint 2026-11-30 (paused mid-Phase 5) — resume here

**Git:** `main` = phases 0–4 (PR #7 merged). `phase-5-replay` = Phase 5 code + run-1 results, **not merged**.
**Databricks state:**
- Volume: landing = 2026-01..04; replay = 2026-05, 2026-06.
- `ml.replay_log`: 2026-04 `completed`. No month in status `landing` (nothing half-done).
- Registry `nyc_taxi.ml.zone_demand_lgbm`: run 1 passed the gate, so `champion` should be the LightGBM version trained through
  2026-04-30 — **not yet confirmed** (predictions query below not yet run).
- `gold.demand_predictions`: forecasts for 2026-05-01..05-07 from run 1 (row count not yet confirmed).
- Replay schedule PAUSED; no compute runs while idle.

**Resume steps, in order:**
1. `git fetch origin` then `git checkout phase-5-replay` then `git pull` (repo folder; preferably moved out of OneDrive).
2. (done 2026-12-01) Confirm run 1 scoring in the SQL editor:
   `SELECT model_version, model_type, count(*) rows, round(sum(predicted_trips)) trips, min(pickup_hour), max(pickup_hour) FROM nyc_taxi.gold.demand_predictions GROUP BY 1, 2;`
   Expect 43,680 rows, `lightgbm_correction`, 2026-05-01 00:00 → 05-07 23:00.
3. (done 2026-12-01) Run 2 (2026-05): `databricks bundle run replay_retrain`; then
   `SELECT model, bucket, round(wape, 4) wape FROM nyc_taxi.ml.model_evaluation WHERE split = 'eval_2026-05' ORDER BY model, bucket;`
   and `SELECT * FROM nyc_taxi.ml.replay_log ORDER BY month;`
4. (done 2026-12-01) Run 3 (2026-06): same command; expect `pipeline_update` to fail once on the new `request_source` column and pass on its retry (D-29).
5. Record runs 2–3 in D-41..D-45, `reports/metrics.csv`, this log; owner approves D-41..D-45; merge `phase-5-replay`; Phase 6.

**Pending owner decisions:** approve or change D-41 to D-45.

### Phase 6: monitoring + scale-up (2026-12-02 to 2026-12-05)

**Built so far:** 6 monitoring queries (`src/dashboards/sql/`), `scripts/build_dashboard.py` → `src/dashboards/nyc_taxi_monitoring.lvdash.json`,
`resources/dashboard.yml`, `warehouse_id` lookup variable, CI check for the dashboard JSON; `tests/test_dashboard_sql.py` runs every
query on local Spark tables and checks every widget field. Test Spark now writes tables to a temp folder (a stray `spark-warehouse/`
in the repo broke a second test run). Decisions D-47 (dashboard), D-48 (scale-up plan, needs approval per step).
**Commit:** see `git log` for the commit that adds this section.

**Key numbers:** local checks — ruff passed, 80 tests passed. Dashboard on Databricks: not deployed yet.
- **Cost (real, `system.billing.usage`, 2026-11-28..12-01):** jobs serverless 12.91 DBU, SQL warehouse 5.42 DBU, storage 1.89 DSU,
  all-purpose 0.17 DBU, real-time inference 0.10 DBU (unexplained: no serving endpoint created). Per resource: pipeline 6.26,
  `replay_retrain` 3.21, `train_model` 1.33, `pipeline_report` 1.08, `phase0_feasibility` 0.22, `landing_inventory` 0.17,
  `smoke_import` 0.01 DBU. No quota stop so far. Rows in `reports/metrics.csv` (run_id `billing_to_2026-12-01`).

- First dashboard deploy (2026-12-02): charts OK; 4 tables invalid; WAPE bars stacked; daily line bridged a 3-week gap. Fixed in the
  generator (table keys from the example, line/scatter instead of bar/line, months as dates); 8 dashboard tests pass.

- **D-48 step 1 run (2026-12-02, owner):** landed 2025-10..12, replayed 2026-07. Backtest on July (trained 2025-10..2026-06):
  WAPE all / busy / mid / quiet — LightGBM **0.2335 / 0.2097 / 0.4548 / 0.9821**; deployed v6 0.2562 / 0.2243 / 0.5317 / 1.4382;
  historical mean 0.2652 / 0.2254 / 0.5850 / 1.9621; seasonal naive 0.2728 / 0.2390 / 0.5872 / 1.3386. D-46 decision
  `promote_challenger` (+12.0% vs mean, +8.9% vs deployed) → **v8 champion**; forecast 2026-08-01..07 (43,680 rows). Retrain 140 s,
  scoring 30 s, no memory failure. MLflow run `88c23921cc694c099b0eeea7b186da81`. Not captured: pipeline report counts, DST
  fall-back hour, step cost.

- Step 1 pipeline report (06:21Z): ok; bronze 39,281,788 (exact sum of landed months), silver 37,785,212, quarantine 1,496,576 (3.81%).
  New months' quarantine ≈ 6.3% vs 2.0% before — unexplained, investigating. DST fall-back hour confirmed: 2025-11-02 01:00 = 8,270
  trips vs 5,580 a week earlier. Billing for 2026-12-02 still incomplete (data arrives hours late).

- **Quarantine jump explained (local, real files, project rules):** quarantined share 2025-11 11.13%, 2025-12 2.66%, 2026-07 1.79%,
  2026-01 2.44% (2025-10 not printed; ≈9% by difference). Cause: `non_negative_amounts`. Negative fare/total rows (all vendor 2):
  2025-10 321,716 (7.3%), 2025-11 395,587 (9.5%) vs ~1.1% normally; extra rows are payment type 0 (253,276 / 346,979), mostly
  without a positive twin, concentrated 2025-10-23..11-15. Normal months: most negatives are reversals with a twin. Proposal D-49.
  TLC data dictionary (www.nyc.gov) refused the download (HTTP 403), so the meaning of payment type 0 is unverified.

- **Dashboard second deploy (2026-12-03, owner screenshots):** tables render; charts as intended. Forecast weeks table was unsorted (no `ORDER BY` in the table queries) — fixed in 3 SQL files + test `test_table_queries_come_back_sorted`; 82 tests pass.
- **Forward forecast weeks, all scored (from the dashboard):** 2026-05-01..07 v5 WAPE 0.1671 (bias −3.9%); 2026-06-01..07 v6 0.1844 (bias −7.0%); **2026-07-01..07 v6 0.4062, bias +28.9%** (860,481 predicted vs 667,435 actual). The July week holds the July 4 weekend (Saturday; the federal holiday is observed Friday July 3). Two likely causes, not yet tested: (1) v6 trained on 2026-01..06 only and never saw a summer holiday week; (2) `features/calendar.py` flags 2026-07-04 but not the observed day 2026-07-03. 2026-08-01..07 (v8) waits for actuals.

- **Step-1 cost (billing, queried 2026-12-03):** daily DBU totals 2026-12-01 5.64, 2026-12-02 6.28 (step-1 day; includes all other use that day, so an upper bound). No quota stop. Split of 2026-12-02: SQL warehouse 3.39, job 820602684737503 1.95 (name not confirmed), pipeline fca676af… 0.70, other 0.24 → step 1 job + pipeline ≈ 2.65 DBU; the warehouse is the largest cost.

- **2026-12-03: owner approved D-47, D-48 (steps 1 and 2) and D-49.** D-49 implemented: `refund_reversal` quarantine reason
  (window over pickup/dropoff times, zones, |fare|), `non_negative_amounts` moved to warn, gold `avg_fare` ignores negative fares.
  Local checks: ruff passed, 84 tests passed (new: `test_refund_reversal_needs_a_matching_positive_trip`,
  `test_gold_fare_averages_skip_negative_fares`). Databricks effect: not measured yet. D-50 (holiday feature) proposed after the
  July forward-week miss.

- **D-49 on Databricks (2026-12-03, update 5783e7cb, 159.5 s, no new files):** report ok. Silver 38,423,741 (+638,529),
  quarantine 858,047 (2.18%, was 3.81%). Primary reasons: positive_duration 516,607; refund_reversal 273,763; known_pickup_zone 66,073;
  distance 1,086; > 24 h 342; outside month 176. Warn: non_negative_amounts 638,529 (= rows returned), nonzero_distance 1,173,133,
  passenger_count_present 9,993,013. Gold trip sum = silver rows; every zone-hour has a borough; 304 days. Champion v8 was trained
  before this change; step 2 retrains on the corrected data.

- **D-48 step 2 (2026-12-03/04):** first `replay_retrain` run failed at `landing_inventory` (3 automatic retries): the uploaded
  manifest listed only the 5 new files, so every older month showed size/SHA-256 false. Fixed by re-running `download_tlc.ps1` for the
  older months (existing files skipped, manifest rows rebuilt) and re-uploading the manifest; the next run resumed 2026-08 (D-41).
  Pipeline report (update 319a9e5a, 202.8 s): ok; bronze 58,218,617 (15 months, exact), silver 56,841,028, quarantine 1,377,589
  (2.37%); refund_reversal 505,849, positive_duration 769,070; first exact duplicates (8). 2026-09 is already in bronze (planned for a
  second day; not yet confirmed how). Retrain results: not captured yet.

- **Step 2 replays:** both months `completed` in `ml.replay_log` (two runs, 10 h apart). WAPE all zones —
  2026-08: LightGBM 0.2124 / deployed v8 0.2229 / mean 0.2829 / naive 0.2333 → v9 champion (LightGBM promoted).
  2026-09: LightGBM 0.2653 / deployed v9 0.2632 / mean **0.2250** / naive 0.2592 → v11 champion = refreshed historical mean (D-46 rule 3;
  confirmed 2026-12-04: alias champion → 11, forecast 2026-10-01..07 by v11 historical_mean). Run times 35 min (with the 2025-07..09 pipeline pass) and 21 min.

- **Billing, UTC 2026-12-03:** 8.46 DBU (SQL warehouse 2.86, pipeline 2.67, job 820602684737503 2.19, job 766159197209305 0.53,
  other 0.21) — D-49 update, failed run, August run. Highest day so far, no quota stop. 2026-12-04 (September run) not billed yet.

- **Dashboard after redeploy (2026-12-04):** tables sorted. Forward weeks (actuals now include D-49 trips, so May–July moved slightly):
  May v5 0.1671 (−3.9%), Jun v6 0.1846 (−7.1%), Jul v6 0.4057 (+28.9%), **Aug v8 0.1917 (+0.5%)**, **Sep v9 0.2292 (−7.0%)**,
  Oct v11 (historical mean) waiting, 873,277 predicted. Quarantine by month: 2025-07..09 3.2–3.5%, higher than 2026 (1.9–2.3%); not
  investigated. Open: the daily forecast chart showed only May–July, not Aug/Sep. The chart's base query run in the SQL editor returns all
  4 versions and 35 days (v5 May 1–7, v6 Jun 1–Jul 7, v8 Aug 1–7, v9 Sep 1–7), so the data is right. (2026-12-05) After a widget refresh the chart shows all 5 weeks: confirmed stale widget result.

- **Billing, UTC 2026-12-04:** 4.70 DBU (job 820602684737503 1.76, SQL warehouse 1.44, pipeline 0.92, job 766159197209305 0.58).
  September replay ≈ 2.68 DBU (job + pipeline), same as July (2.65).

**Phase 6 summary.** Built: monitoring dashboard (D-47), scale-up to 15 months in two steps (D-48), quarantine fix for refund
reversals (D-49), sorted dashboard tables. Data now 2025-07..2026-09: bronze 58,218,617, silver 56,841,028, quarantine 2.37%.
Replays decided by D-46 on real months: 2026-07 and 2026-08 promote LightGBM (v8, v9); 2026-09 falls back to the historical mean (v11).
Forward weeks WAPE 0.167–0.229 except the July 4 week (0.406). Cost ≈2.7 DBU per replay month; highest day 8.46 DBU; no quota stop.
Commits on `phase-6-monitoring`: see `git log main..phase-6-monitoring`.

**Open items (carried to Phase 7):** D-50 stays Proposed (holiday feature; the Labor Day week was *over*-corrected, so more holiday
flags alone may not help; a same-week-last-year feature is the other candidate); the June 2026 quiet/mid-zone drop is unexplained;
2025-07..09 quarantine 3.2–3.5% vs ~2% in 2026, not investigated; job names for ids 820602684737503 / 766159197209305 not confirmed.

**Next actions**
- [x] Owner: deploy the dashboard and send screenshots (2026-12-03: tables render)
- [x] Owner: redeploy; tables sorted (2026-12-04); daily chart needed a widget refresh
- [x] Owner: billing queries — readable on Free Edition; numbers recorded
- [x] Owner: approve D-47, D-48, D-49 (2026-12-03)
- [x] Owner: D-49 pipeline update + report (2026-12-03: ok, +638,529 silver rows)
- [x] Owner: D-48 step 2 (2026-12-03/04): 15 months landed, 2026-08 and 2026-09 replayed
- [ ] Owner: D-50 — decide in Phase 7 (stays Proposed)
- [ ] Owner: merge `phase-6-monitoring` into `main`, then say "go" for Phase 7

### Phase 7: audit and README (2026-12-05)

**Built:** README (architecture diagram, results, known limits, how to run); audit of both log files; decision D-51 (proposed).

**Audit results:**
- `docs/decisions.md`: 51 entries, D-01..D-51 with no gaps; every entry has a status; the summary table matches every entry's
  status; no ID that ever existed in the file's 46 earlier versions is missing (script over `git log`). 8 entries (D-36, D-38, D-39,
  D-41..D-45) had no "Factors" line; a dated audit note was added instead of writing reasons after the fact.
- `docs/execution.md` checked against the code by script and by hand: every file path exists; all 32 functions in "Key functions"
  exist in the files named; every `databricks bundle run/open` key is a bundle resource; every table name is in `config.py`.
  Fixed: feature count (15, not 17); rule counts (7 / 5 / 1 after D-49); "planned" notes left from Phases 1–3; where settings are
  read; CI steps (Java 17, dashboard check); folder layout (tests, `.gitignore`, `gate.py`); flow diagram (no planned boxes left; gate
  D-43 + D-46). Added: `get-by-alias`, `bundle open`, `bundle deploy --force`.
- Marked `(unverified)`: `--full-refresh-all` (never run here) and `registered-models set-alias` (usage checked against the CLI
  reference, run not confirmed). `--only batch_score` and `--validate-only` were checked against the CLI reference.
- Call graph regenerated: up to date (no code changed in Phase 7). Local checks: ruff passed, 84 tests passed.
- README numbers checked by script against `reports/metrics.csv` (see D-51). Added the metric rows the README needed that were
  measured earlier but not yet in the CSV: June forward week (dashboard), May forward week after D-49, June drift (local analysis).

**Open items:** D-50 (future work); the June 2026 drop; 2025-07..09 quarantine 3.2–3.5%; job names for two billing ids.

**Next actions**
- [x] Owner: D-51 approved; D-50 kept Proposed as future work (2026-12-05)
- [x] Owner: merge `phase-7-audit` into `main` (PR #10)
- [ ] Owner: merge `phase-7-close` into `main`
- [ ] Optional: delete merged phase branches; move the repo out of OneDrive
