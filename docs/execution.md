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
| TLC host blocked | `FAIL` on "reach …cloudfront…" | check 4 is `SKIP` | use local download + upload (D-06 option a) |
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

**Feasibility table** (filled in from your run; nothing here is measured yet)

| Check | Result | Evidence |
|---|---|---|
| CLI installed, version ≥ 1.20.0 | not measured | |
| Browser login (OAuth U2M) works | not measured | |
| `bundle validate` / `deploy` on Free Edition | not measured | |
| `bundle run`: job runs on serverless | not measured | |
| Serverless Spark query | not measured | |
| Workspace reaches TLC host (`d37ci6vzurychx.cloudfront.net`) | not measured | |
| Workspace reaches PyPI | not measured | |
| Create catalog / schema / Volume | not measured | |
| Write + read file in Volume | not measured | |
| Download to Volume, read with Spark | not measured | |
| `import lightgbm` on Standard env | not measured | |
| `import lightgbm` on ML env | not measured | |

**Ingestion path:** undecided until the table above is filled in (D-06).

**Docs findings that affect later phases** (from docs, not measured):
- Serverless sessions default to UTC and ANSI mode. TLC timestamps are local New York time with no zone, so Phase 3 must decide
  how to read them (likely as `TIMESTAMP_NTZ`) or hour-of-day features shift by 4–5 hours. ANSI mode turns bad casts into errors,
  not nulls, which matters for the quarantine design.
- Serverless streaming in notebooks/jobs supports only `availableNow`/`once` triggers. This does not limit Lakeflow pipelines.
- `df.checkpoint()` and `cacheTable` raise errors on serverless.
- Free Edition model serving: no batch inference on custom models, so batch scoring runs inside a job task (as planned).
- A CLI-run notebook job on serverless needs no cluster config; Python script tasks need `environment_key`.

**Problems and fixes:**
- The hand-off note said the session could reach the Databricks docs. It could not (403 on all docs hosts).
  Fixed by adding the docs hosts to the session environment (approved by owner).
- The session first opened the wrong repo (toxic-comment classifier). Switched to this repo; nothing was written to the other one.

**Open items:** your Phase 0 run results; owner approval of D-06 to D-16.

**Next actions**
- [ ] Owner: Steps 1–6 in `docs/phase0_setup.md`, send outputs
- [ ] Fill the feasibility table and the "actual measured effect" of D-06, D-12, D-13, D-15, D-16
- [ ] Owner: approve or change D-06 to D-16
- [ ] Phase 1 after "go"
