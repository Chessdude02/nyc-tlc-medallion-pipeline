# Project rules for every session

NYC TLC Yellow Taxi lakehouse + hourly demand forecasting on **Databricks Free Edition**.
Portfolio project for ML Engineer / AI Engineer / Data Scientist roles. Read `docs/decisions.md`
and the latest "Execution log" section of `docs/execution.md` before doing anything.

## Working rules

- **One phase at a time.** At the end of each phase: commit, show the owner the new/changed entries in
  `docs/decisions.md` and `docs/execution.md`, list what the owner must do by hand, then stop and wait for "go".
- **No fake numbers.** Row counts, runtimes, metrics and costs come only from real runs. Otherwise write `not measured`.
- **Verify before you use.** Check the current Databricks docs (docs.databricks.com, `.md` versions of pages work)
  before writing code against any API. Record the chosen API/version in `docs/decisions.md`.
- **Plain English** in all docs and the README. No hype words.
- The owner runs **Windows PowerShell**. Give PowerShell commands for anything run locally.
- If something cannot be done on Free Edition, say so plainly and propose an alternative. Do not fake it or silently downgrade.
- Ask before every data scale-up (3 → 6 → 12 months). The daily compute quota shuts compute off when exceeded.

## Git conventions (owner's instruction)

- Never commit to `main` directly. Work on a branch named after the phase, e.g. `phase-2-landing`. The owner merges.
- **No mention of "claude" in branch names or commit messages.** No `Co-Authored-By` or session lines.
- Commit author: `Vedant Manish Tolia <89892754+Chessdude02@users.noreply.github.com>`.

## Facts measured in Phase 0 (2026-11-28)

- CLI 1.28.0, profile `nyc-free`, browser login (OAuth U2M). Host must be the bare workspace URL.
- Bundles deploy and run on Free Edition. Serverless: Spark 4.2.0, Python 3.12.3, session time zone UTC, ANSI mode on.
- **The workspace cannot reach the TLC download host** (DNS failure). Data is downloaded locally and uploaded (D-06, D-17).
- PyPI is reachable from the workspace. LightGBM 4.6.0 is in the serverless **ML** base environment, not Standard (D-16).
- `CREATE CATALOG` with no location works (default storage).

## Platform constraints (Free Edition)

- Serverless only. Python and SQL only. No RDD APIs, no DBFS mounts, no Scala/R.
- One SQL warehouse (2X-Small). One active pipeline per pipeline type. Max 5 concurrent job tasks.
- No batch inference on serving endpoints: batch scoring runs inside a job task.
- Daily compute quota; exceeding it stops compute for the day (sometimes the month).
- Non-commercial use only.

## Code layout (D-19)

- `src/nyc_taxi/`: importable package, pure Python, unit-tested locally and in CI. All names come from `nyc_taxi/config.py`.
- `src/pipeline/`: Lakeflow pipeline source (`from pyspark import pipelines as dp`). Pipeline `root_path` is `src/`.
- `src/jobs/`: thin Python job entry points. They take `--src-root` and add it to `sys.path`.
- Keep logic out of `src/pipeline/` and `src/jobs/`; put it in `src/nyc_taxi/` with tests.
- After changing code under `src/`, run `python scripts/gen_callgraph.py`. CI fails if `docs/callgraph.md` is stale.

## Project log files (mandatory, maintained in every phase)

### `docs/decisions.md`: the decision log
- **Summary table at the top:** `ID | date | status | decision | related decisions`. Keep it in sync with the entries below.
- **One entry per decision.** Each entry has: ID (D-01, D-02, ...), date, status; Context; Options considered
  (**at least 2**, each with a one-line reason it was not chosen); Decision; Factors that led to it; Trade-offs accepted;
  Expected effect; **Actual measured effect** (fill in later from real runs; "not measured yet" until then);
  Evidence (file path, test name, MLflow run_id, or `reports/metrics.csv` run_id); Related decisions (IDs).
- **Status rules:** `Decided` only after the owner approves it in chat. Otherwise `Proposed`. Never mark something `Decided` yourself.
- **Never delete or rewrite old entries.** To change a decision, add a new entry that says what it replaces, and mark the
  old one `Superseded by D-xx`. Filling in "actual measured effect" and "evidence" on an existing entry is allowed; mark it with a dated line.
- If the owner asks for something that conflicts with a `Decided` entry, stop and say which one before writing code.
- Add an entry for any choice that affects architecture, data, schema, partitioning, compute, quota/cost, model choice,
  promotion gate, or what the README claims.

### `docs/execution.md`: how the code actually runs
It must **match the actual code at all times**. If code changes, update this file in the same commit. Contents:
- Entry points, with the **exact commands** to run each one (local PowerShell and Databricks CLI/bundle)
- Folder layout (annotated)
- End-to-end flow diagram (Mermaid): Volume → bronze → silver → gold → features → training → registry → scoring
- Single-run walkthrough (one run, step by step, with what each table looks like after each step)
- **Auto-generated function call graph** (`scripts/gen_callgraph.py` → `docs/callgraph.md`) plus a hand-written summary of the main call chains
- Key functions reference (name, file, what it does, inputs, outputs)
- Data flow (bronze → silver → gold, with table names, keys, expectations, and checkpoints)
- ML flow (feature table, split dates, model, registry aliases, promotion gate)
- **Failure paths table:** `what fails | how it shows up | what the pipeline/job does | how to recover` (include "daily quota exceeded")
- Configuration reference (every setting, default, where it is read)
- How to add a new month of data, a new gold table, or a new feature
- A short "Execution log" at the bottom: one section per phase with date, what was built, files changed, commit hash,
  key numbers (real runs only), problems and fixes, open items, plus a **Next actions** checklist.

### Rules for both files
- Update both in the **same commit** as the phase/step they describe.
- At the end of every phase, **show the owner the new or changed entries**.
- Numbers only from real runs. If it was not measured, write "not measured".
- Phase 7 audit: regenerate the call graph, verify every claim in `docs/execution.md` against the code (commands actually run,
  paths exist, config names match), confirm every `docs/decisions.md` entry has a status and none were deleted.
  Mark anything unverifiable as `(unverified)`.

### `reports/metrics.csv`
One row per real run. Columns: `run_id,date,phase,step,months,rows_in,rows_out,runtime_s,metric_name,metric_value,evidence`.
Never add a row that did not come from a run.
