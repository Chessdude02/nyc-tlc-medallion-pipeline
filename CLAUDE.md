# Project rules for Claude Code sessions

NYC TLC trip data -> Medallion (bronze/silver/gold) on open-source Delta Lake, developed
locally, scaled on Azure for Students. Read `docs/decisions.md` and `docs/execution.md`
before changing anything.

## Hard constraints
- Budget: $100 Azure credit is a wall. Plan for at most $60. Stop and ask the owner at
  $40 cumulative spend.
- Never provision, resize or delete a cloud resource without first showing the exact
  command, the expected $/hour, and getting the owner's "yes".
- Never commit secrets, keys or tokens. Use environment variables; `.gitignore` covers
  `.env*`, keys and credentials files.
- Every number in docs/README must come from a real logged run. No invented numbers. No
  estimate presented as a measurement. If something was scaled down, say so.
- One phase at a time. End of phase: tests, docs, commit, push, then STOP for approval.

## Benchmark logging
- Every timed job/query appends one row to `benchmarks/results.csv` via
  `src/benchmarks/log_run.py`. Never edit that CSV by hand.
- Run each benchmark at least 3 times, report the median. If the first run is a
  cold-cache outlier, drop it and say so.
- `cost_source` is one of `azure_cost_mgmt` (real Cost Management number, may lag hours),
  `computed` (runtime_hours x (VM $/hr + DBU $/hr); write price source + date in the
  doc) or `local_free`. Never mix them without the label.

## Log files (mandatory, every phase)

### docs/decisions.md - the decision log
- Summary table at the top: `ID | date | status | decision | related decisions`, kept in
  sync with the entries.
- One entry per decision with: ID (D-01...), date, status, Context, Options considered
  (at least 2, each with a one-line reason it was not chosen), Decision, Factors,
  Trade-offs accepted, Expected effect, Actual measured effect ("not measured yet" until
  a real run), Evidence (file, test name, or results.csv run_id), Related decisions.
- Status: `Decided` only after the owner approves it in chat. Otherwise `Proposed`.
  Claude may never mark something `Decided` on its own.
- Never delete or rewrite old entries. To change a decision, add a new entry saying what
  it replaces and mark the old one `Superseded by D-xx`. Filling in "Actual measured
  effect" and "Evidence" later is allowed, with a dated line.
- If a request conflicts with a `Decided` entry, stop and name the entry before coding.
- Add an entry for any choice affecting architecture, data, schema, partitioning,
  cluster size, cost, or README claims.

### docs/execution.md - how the code actually runs
- Must match the code at all times. Code change => update it in the same commit.
- Sections: entry points + exact commands (local and cloud), annotated folder layout,
  Mermaid flow diagram, single-run walkthrough, auto-generated call graph
  (`python scripts/gen_callgraph.py`) + hand-written summary of main call chains, key
  functions reference, data flow (tables, keys, partitioning, checkpoints), failure
  paths table, configuration reference, how to add a dataset / gold table, and an
  Execution log (per step: date, what was built, files, commit, real numbers, problems
  and fixes, open items, Next actions checklist).

### Rules for both
- Update both in the same commit as the step they describe; show the owner the new or
  changed entries at the end of every step.
- Numbers only from real runs; otherwise write "not measured".
- Anything not verifiable from the repo or a real run is marked `(unverified)`.
- Before closing a phase: run `scripts/gen_callgraph.py` and re-check
  `docs/execution.md` against the code.

## Code style
- Prefer Spark SQL / DataFrame APIs over Python UDFs. Simple over clever.
- Docs in plain English, bullets and tables, short. Each phase doc ends with 3 interview
  bullets: decision, trade-off, result.

## Local dev
- `python3 -m venv .venv && . .venv/bin/activate && pip install -r requirements.txt`
- Tests: `python -m pytest -q` (local Spark, no cloud). Lint: `ruff check src scripts tests`.
- First Spark start downloads the Delta JARs from Maven Central (needs network once).
