# Execution guide

This file must match the code at all times. Phase 0 has no pipeline code yet, so most sections are placeholders
that Phase 1 fills in.

## Entry points

| What | Where | Command (PowerShell, from repo root) |
|---|---|---|
| Phase 0 feasibility job | `phase0/feasibility_bundle/` | `cd phase0\feasibility_bundle` then `databricks bundle deploy` and `databricks bundle run phase0_feasibility` |
| Remove Phase 0 job from workspace | same | `databricks bundle destroy` |

Full setup steps: `docs/phase0_setup.md`.

## Folder layout

```
.
├── README.md
├── docs/
│   ├── decisions.md          # decision log
│   ├── execution.md          # this file
│   └── phase0_setup.md       # Free Edition, CLI install, login, feasibility test steps
└── phase0/feasibility_bundle/   # throwaway bundle (D-13)
    ├── databricks.yml        # one serverless job, CLI profile "nyc-free"
    └── src/phase0_feasibility.ipynb
```

## Phase 0 notebook: what it does

`phase0/feasibility_bundle/src/phase0_feasibility.ipynb`, parameters `catalog`, `schema`, `volume`, `cleanup`.

1. Runs a Spark sum over 1M rows (proves serverless compute); records Spark version, session time zone, ANSI mode.
2. HTTP GET from the driver: 1 KB of `yellow_tripdata_2024-01.parquet`, the full zone lookup CSV (~12 KB), and `pypi.org/simple/lightgbm/`.
3. `CREATE CATALOG / SCHEMA / VOLUME`, then writes and reads a file at `/Volumes/<catalog>/<schema>/<volume>/`.
4. If 2 and 3 pass: saves the zone CSV into the Volume and reads it with Spark (proves direct ingestion end to end).
5. Tries `import lightgbm` and `import mlflow`.
6. Prints a `check | result | evidence` table, then drops the catalog if `cleanup=true`.

## Failure paths (Phase 0)

| What fails | How it shows up | What happens | How to recover |
|---|---|---|---|
| CLI login | `databricks current-user me` errors | nothing deployed | redo `databricks auth login`; token fallback in `phase0_setup.md` |
| Bundle deploy | error from `bundle deploy` | no job created | run notebook by hand (setup Step 5), send the error |
| TLC host blocked (**happened 2026-11-28**) | `FAIL` on "reach …cloudfront…" with `name resolution` error | check 4 is `SKIP` | use local download + upload (D-06 option a, D-17) |
| Catalog creation blocked | `FAIL` on "create catalog" | Volume checks `SKIP` | try schema in the workspace's default catalog (new decision) |
| Daily quota exceeded | compute stops / run fails to start | nothing runs until reset | wait for reset; data and settings are kept (per docs) |

## Sections filled in later

Flow diagram, single-run walkthrough, call graph, key functions, data flow, ML flow, configuration reference,
how-to guides: Phase 1 onward.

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

**Not yet confirmed:** that the notebook's cleanup dropped `nyc_taxi_phase0_check` (check Catalog Explorer).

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

**Open items:** confirm throwaway catalog was dropped; `bundle destroy`; owner approval of D-06 to D-17.

**Next actions**
- [x] Owner: Steps 1–4 in `docs/phase0_setup.md` (2026-11-28)
- [x] Fill the feasibility table and measured effect of D-06, D-12, D-13, D-14, D-15
- [x] Owner: Step 5 (ML env LightGBM check); D-16 filled
- [ ] Owner: confirm catalog `nyc_taxi_phase0_check` is gone, then `databricks bundle destroy`
- [ ] Owner: approve or change D-06 to D-17
- [ ] Phase 1 after "go"
