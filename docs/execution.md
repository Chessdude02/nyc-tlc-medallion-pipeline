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

### Databricks (CLI profile `nyc-free`, from the repo root)

| What | Command |
|---|---|
| **One-time, fresh workspace only:** create the catalog | open **SQL Editor** in the workspace, paste `scripts/create_catalog.sql`, Run (D-23) |
| Check the bundle config | `databricks bundle validate` |
| Show resolved resource names (no compute) | `databricks bundle summary` |
| Create/update schemas, Volume, jobs | `databricks bundle deploy` |
| Run the Phase 1 smoke test | `databricks bundle run smoke_import` |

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
│   └── smoke_job.yml             # Phase 1 smoke test job (D-19)
├── src/
│   ├── nyc_taxi/                 # importable package, pure Python, unit-tested (D-19)
│   │   ├── config.py             # every UC name and Volume path
│   │   ├── transforms/           # (planned, Phase 3) pure transform functions
│   │   ├── features/             # (planned, Phase 4)
│   │   ├── training/             # (planned, Phase 4)
│   │   └── scoring/              # (planned, Phase 5)
│   ├── pipeline/                 # (planned, Phase 3) Lakeflow pipeline source, root_path = src/
│   └── jobs/
│       └── smoke_import.py       # Phase 1 smoke test entry point
├── scripts/
│   ├── create_catalog.sql        # one-time catalog creation, run in SQL editor (D-23)
│   ├── gen_callgraph.py          # writes docs/callgraph.md (pyan3)
│   ├── download_tlc.ps1          # (planned, Phase 2)
│   └── upload_to_volume.ps1      # (planned, Phase 2)
├── tests/test_config.py          # config + bundle YAML consistency tests
├── reports/metrics.csv           # one row per real run (header only so far)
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
    PC["Owner PC: download TLC files (Phase 2)"]:::planned --> UP["CLI upload (Phase 2)"]:::planned
    UP --> VOL["Volume nyc_taxi.raw.tlc<br/>landing/yellow · replay/yellow · reference"]
    VOL --> BR["bronze (Phase 3)"]:::planned --> SI["silver + quarantine (Phase 3)"]:::planned
    SI --> GO["gold.zone_hour_demand (Phase 3)"]:::planned
    GO --> FE["ml features (Phase 4)"]:::planned --> TR["training + MLflow (Phase 4)"]:::planned
    TR --> RG["UC registry: champion / challenger (Phase 4-5)"]:::planned --> SC["batch scoring (Phase 5)"]:::planned
    REPLAY["replay job: move 1 month replay → landing (Phase 5)"]:::planned --> VOL
    classDef planned stroke-dasharray: 5 5
```

## Single-run walkthrough (Phase 1: smoke test)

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

## Function call graph

Generated: [`docs/callgraph.md`](callgraph.md). Main call chains today:

- `jobs.smoke_import.main` → `nyc_taxi.config.Names` → `Names.schema`, `Names.volume_root`
- `Names.table` → `Names.schema`; `Names.volume_path` → `Names.volume_root`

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

## Data flow

| Layer | Object | Status |
|---|---|---|
| raw files | Volume `nyc_taxi.raw.tlc`: `landing/yellow/` (Auto Loader input), `replay/yellow/` (held back, D-17), `reference/` (zone lookup) | created by bundle (Phase 1); empty |
| bronze | schema `nyc_taxi.bronze` | schema only; tables (planned, Phase 3) |
| silver | schema `nyc_taxi.silver` | schema only; tables, expectations, quarantine (planned, Phase 3) |
| gold | schema `nyc_taxi.gold` | schema only; `zone_hour_demand` etc. (planned, Phase 3) |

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
| `FOLDER_LANDING_YELLOW` | `landing/yellow` | `config.py` | (planned, Phase 3) Auto Loader path |
| `FOLDER_REPLAY_YELLOW` | `replay/yellow` | `config.py` | (planned, Phase 5) replay job |
| `FOLDER_REFERENCE` | `reference` | `config.py` | (planned, Phase 3) zone lookup |
| job parameter `--src-root` | `${workspace.file_path}/src` | `resources/smoke_job.yml` | `src/jobs/smoke_import.py` |

## How to add things

- **A new month of data:** (planned, Phase 2) download with `scripts/download_tlc.ps1`, upload with `scripts/upload_to_volume.ps1`.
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

**Open items:** owner approval of D-18 to D-23; merge `phase-1-scaffold` into `main`.

**Next actions**
- [x] Owner: first `bundle summary` — showed `dev_vt5285_` schema prefix; fixed (D-22)
- [x] Owner: `databricks bundle summary` again — plain names `raw`, `bronze`, `silver`, `gold`, `ml`; job `smoke_import` (D-22 works)
- [x] Owner: first `bundle deploy` — catalog refused by API (D-23)
- [x] Owner: ran `scripts/create_catalog.sql` in the SQL editor
- [x] Owner: `databricks bundle deploy`, `databricks bundle run smoke_import` — PASS
- [x] D-21 measured (first CI run green)
- [x] Fill measured effect of D-18, D-19, D-22, D-23
- [ ] Owner: merge `phase-1-scaffold` into `main`
- [ ] Owner: approve or change D-18 to D-23
- [ ] Phase 2 after "go"
