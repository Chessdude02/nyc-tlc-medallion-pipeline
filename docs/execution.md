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

`databricks bundle destroy` removes jobs but **cannot** remove the schemas or Volume (`prevent_destroy`, D-18), and the catalog is not managed by the bundle at all (D-23).

### CI

`.github/workflows/ci.yml` runs on every push and pull request (Ubuntu, Python 3.12):
`pip install -e ".[dev]"`, `ruff check .`, `pytest -q`, `python scripts/gen_callgraph.py --check`.

## Folder layout

```
.
├── CLAUDE.md                     # rules for every working session
├── README.md                     # project summary (results added only from real runs)
├── databricks.yml                # main bundle: variables, profile, sync excludes, dev target (presets, D-22)
├── resources/
│   ├── uc.yml                    # 5 schemas + Volume (D-18), prevent_destroy; catalog is NOT here (D-23)
│   ├── smoke_job.yml             # Phase 1 smoke test job (D-19)
│   └── landing_inventory_job.yml # Phase 2 landing inventory job (D-25)
├── src/
│   ├── nyc_taxi/                 # importable package, pure Python, unit-tested (D-19)
│   │   ├── config.py             # every UC name, Volume folder and file name
│   │   ├── landing.py            # month parsing, file facts, landing report (Phase 2)
│   │   ├── transforms/           # (planned, Phase 3) pure transform functions
│   │   ├── features/             # (planned, Phase 4)
│   │   ├── training/             # (planned, Phase 4)
│   │   └── scoring/              # (planned, Phase 5)
│   ├── pipeline/                 # (planned, Phase 3) Lakeflow pipeline source, root_path = src/
│   └── jobs/
│       ├── smoke_import.py       # Phase 1 smoke test entry point
│       └── landing_inventory.py  # Phase 2 landing inventory entry point
├── scripts/
│   ├── create_catalog.sql        # one-time catalog creation, run in SQL editor (D-23)
│   ├── gen_callgraph.py          # writes docs/callgraph.md (pyan3)
│   ├── inspect_tlc_source.py     # source file footers via HTTP range requests (D-24)
│   ├── download_tlc.ps1          # download months + zone lookup, write manifest.csv (D-25)
│   └── upload_to_volume.ps1      # upload to landing/ or replay/ with the CLI (D-17)
├── tests/                        # test_config.py (names + bundle YAML), test_landing.py (landing logic)
├── reports/
│   ├── metrics.csv               # one row per real run
│   └── tlc_source_footers.csv    # measured source rows/bytes/columns per month (D-24)
├── data/                         # local downloads (git-ignored; default location only)
├── docs/
│   ├── decisions.md, execution.md, callgraph.md (generated), phase0_setup.md
├── phase0/feasibility_bundle/    # frozen Phase 0 evidence, not deployed (D-20)
├── pyproject.toml                # package metadata, dev deps (pinned), ruff + pytest config
└── .github/workflows/ci.yml
```

## End-to-end flow

Solid boxes exist; dashed boxes are planned.

```mermaid
flowchart LR
    PC["Owner PC: download_tlc.ps1<br/>files + manifest.csv"] --> UP["upload_to_volume.ps1<br/>databricks fs cp"]
    UP --> VOL["Volume nyc_taxi.raw.tlc<br/>landing/yellow · replay/yellow · reference · manifest"]
    VOL --> INV["landing_inventory job → raw.landing_inventory"]
    VOL --> BR["bronze (Phase 3)"]:::planned --> SI["silver + quarantine (Phase 3)"]:::planned
    SI --> GO["gold.zone_hour_demand (Phase 3)"]:::planned
    GO --> FE["ml features (Phase 4)"]:::planned --> TR["training + MLflow (Phase 4)"]:::planned
    TR --> RG["UC registry: champion / challenger (Phase 4-5)"]:::planned --> SC["batch scoring (Phase 5)"]:::planned
    REPLAY["replay job: move 1 month replay → landing (Phase 5)"]:::planned --> VOL
    classDef planned stroke-dasharray: 5 5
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

## Function call graph

Generated: [`docs/callgraph.md`](callgraph.md). Main call chains today:

- `jobs.smoke_import.main` → `nyc_taxi.config.Names` → `Names.schema`, `Names.volume_root`
- `Names.table` → `Names.schema`; `Names.volume_path` → `Names.volume_root`
- `jobs.landing_inventory.main` → `landing.collect_file_facts` (→ `landing.sha256_of`) → `landing.build_report`
  (→ `landing.month_from_file_name`, `landing.schema_groups`); also `landing.parse_manifest_csv`, `Names.table`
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
| `download_tlc.ps1` | `scripts/` | Download + verify + manifest | `-Months`, `-Service`, `-OutDir`, `-Force` | files, `manifest.csv` |
| `upload_to_volume.ps1` | `scripts/` | Upload to landing or replay; guards against a month in both | `-Months`, `-Target`, `-Catalog`, `-DbProfile`, `-LocalDir`, `-IncludeReference`, `-Force` | files in Volume |

## Data flow

| Layer | Object | Status |
|---|---|---|
| raw files | Volume `nyc_taxi.raw.tlc`: `landing/yellow/` (Auto Loader input), `replay/yellow/` (held back, D-17), `reference/` (zone lookup) | created by bundle (Phase 1); empty |
| raw table | `nyc_taxi.raw.landing_inventory`: one row per Parquet file (`inventory_run_utc, folder, file_name, month, bytes, rows, n_columns, columns, sha256, size_match, sha256_match`); overwritten each run | Phase 2 |
| bronze | schema `nyc_taxi.bronze` | schema only; tables (planned, Phase 3) |
| silver | schema `nyc_taxi.silver` | schema only; tables, expectations, quarantine (planned, Phase 3) |
| gold | schema `nyc_taxi.gold` | schema only; `zone_hour_demand` etc. (planned, Phase 3) |

Known input change from Phase 2: files from 2026-06 have a 21st column `request_source` (string). It arrives with the third replay month (D-24); bronze must handle it (Phase 3).

Known input risk from Phase 0: serverless runs in UTC with ANSI mode on; TLC timestamps are New York local time without a zone. Phase 3 decides how to read them.

## ML flow

(planned, Phase 4–5) Schema `nyc_taxi.ml` exists. Features, split dates, model, aliases `champion`/`challenger`
and the promotion gate (D-09) are not built yet. Training runs on the serverless ML environment (D-16).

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
| Volume file differs from download | inventory JSON `problems`: size or SHA-256 differs; job fails | `raw.landing_inventory` still written with `size_match/sha256_match = false` | `upload_to_volume.ps1 … -Force` for that month, run inventory again |
| Manifest or zone lookup missing in Volume | inventory `problems`; job fails | table still written | re-run the upload (manifest is always uploaded; zone needs `-IncludeReference`) |
| Daily quota exceeded | runs fail to start / compute stopped | nothing runs until reset | wait for reset; data and settings are kept (docs) |
| Call graph stale | CI step "Call graph is up to date" fails | PR shows red | `python scripts/gen_callgraph.py`, commit the result |

## Configuration reference

| Setting | Default | Where set | Where read |
|---|---|---|---|
| bundle variable `catalog` | `nyc_taxi` | `databricks.yml` | `resources/uc.yml`, `resources/smoke_job.yml`; must match the name in `scripts/create_catalog.sql` (test checks) |
| bundle variable `serverless_env_version` | `6` | `databricks.yml` | `resources/smoke_job.yml` |
| `workspace.profile` | `nyc-free` | `databricks.yml` | Databricks CLI |
| `targets.dev.presets.trigger_pause_status` | `PAUSED` | `databricks.yml` | applied by the CLI to all schedules/triggers at deploy (D-22) |
| `targets.dev.presets.pipelines_development` | `true` | `databricks.yml` | applied by the CLI to pipelines at deploy (Phase 3) |
| `DEFAULT_CATALOG` | `nyc_taxi` | `src/nyc_taxi/config.py` | `Names`; test checks it equals the bundle variable |
| `SCHEMA_RAW/BRONZE/SILVER/GOLD/ML` | `raw`, `bronze`, `silver`, `gold`, `ml` | `config.py` | `Names.schema`; test checks `uc.yml` matches |
| `RAW_VOLUME` | `tlc` | `config.py` | `Names.volume_root`; test checks `uc.yml` matches |
| `FOLDER_LANDING_YELLOW` | `landing/yellow` | `config.py` | `landing_inventory.py`; (planned, Phase 3) Auto Loader path; same path in `upload_to_volume.ps1` |
| `FOLDER_REPLAY_YELLOW` | `replay/yellow` | `config.py` | `landing_inventory.py`; (planned, Phase 5) replay job; same path in `upload_to_volume.ps1` |
| `FOLDER_REFERENCE` | `reference` | `config.py` | `landing_inventory.py`; (planned, Phase 3) zone lookup |
| `FOLDER_MANIFEST`, `MANIFEST_FILE` | `manifest`, `manifest.csv` | `config.py` | `landing_inventory.py`; written by `upload_to_volume.ps1` (path hard-coded there) |
| `ZONE_LOOKUP_FILE` | `taxi_zone_lookup.csv` | `config.py` | `landing_inventory.py`; same name in both PowerShell scripts |
| `TABLE_LANDING_INVENTORY` | `landing_inventory` (schema `raw`) | `config.py` | `landing_inventory.py` |
| `download_tlc.ps1 -OutDir` | `<repo>\data\tlc` | script param | download target; use a folder outside OneDrive |
| `upload_to_volume.ps1 -Catalog`, `-DbProfile`, `-LocalDir` | `nyc_taxi`, `nyc-free`, `<repo>\data\tlc` | script params | must match `DEFAULT_CATALOG` and the CLI profile |
| job parameter `--src-root` | `${workspace.file_path}/src` | `resources/smoke_job.yml`, `resources/landing_inventory_job.yml` | job entry points |
| bundle variable `serverless_env_version` | `6` | `databricks.yml` | also `resources/landing_inventory_job.yml` |

## How to add things

- **A new month of data:** `.\scripts\download_tlc.ps1 -Months "YYYY-MM" -OutDir C:\tlc_data`, then
  `.\scripts\upload_to_volume.ps1 -Months "YYYY-MM" -Target landing -LocalDir C:\tlc_data` (or `-Target replay` to hold it back),
  then `databricks bundle run landing_inventory`. Check `python scripts/inspect_tlc_source.py` first for schema changes.
- **A new gold table:** (planned, Phase 3)
- **A new feature:** (planned, Phase 4)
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
- [ ] Owner: merge `phase-1-scaffold` into `main`
- [x] Owner: approved D-18 to D-23 (2026-11-29)
- [ ] Phase 2 after "go"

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
- [ ] Owner: merge `phase-2-landing` into `main`
- [x] Owner: approved D-24, D-25 (2026-11-29)
