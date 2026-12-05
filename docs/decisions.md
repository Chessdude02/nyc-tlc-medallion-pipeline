# Decision log

Rules: see `CLAUDE.md`. Only the project owner can mark a decision `Decided`.
Old entries are never deleted; a changed decision gets a new entry and the old one is marked `Superseded by D-xx`.

## Summary

| ID | Date | Status | Decision | Related |
|---|---|---|---|---|
| D-01 | 2026-11-28 | Decided | Platform: Databricks Free Edition ($0, serverless only) | D-02, D-05 |
| D-02 | 2026-11-28 | Decided | Languages: Python + SQL only | D-01 |
| D-03 | 2026-11-28 | Decided | Lakeflow pipeline, Delta tables in Unity Catalog | D-11 |
| D-04 | 2026-11-28 | Decided | MLflow tracking + Unity Catalog model registry | D-11, D-16 |
| D-05 | 2026-11-28 | Decided | Start with ~3 months of data; report only rows actually processed | D-01 |
| D-06 | 2026-11-28 | Decided | Ingestion path: local download + CLI upload to a Volume (Phase 0: direct download blocked) | D-13, D-17 |
| D-07 | 2026-11-28 | Decided | ML target: hourly pickup demand per zone | D-09 |
| D-08 | 2026-11-28 | Decided | Monthly replay of held-back months | D-09 |
| D-09 | 2026-11-28 | Decided | Promotion gate: beat champion on WAPE without regressing busy zones | D-07, D-08 |
| D-10 | 2026-11-28 | Decided | Separate repo from the Azure Spark/Delta repo; READMEs link each other | — |
| D-11 | 2026-11-28 | Decided | Use current product names and APIs found in the docs (bundles, `pyspark.pipelines`, model aliases) | D-03, D-04 |
| D-12 | 2026-11-28 | Decided | CLI auth by browser login (OAuth U2M), not a personal access token | D-13 |
| D-13 | 2026-11-28 | Decided | Phase 0 test = a throwaway bundle that runs the feasibility notebook as a serverless job | D-06, D-12, D-14 |
| D-14 | 2026-11-28 | Decided | Phase 0 uses a throwaway catalog that the notebook drops; final names wait for Phase 1 | D-13 |
| D-15 | 2026-11-28 | Decided | Require Databricks CLI 1.20.0 or newer | D-12, D-13 |
| D-16 | 2026-11-28 | Superseded by D-39 | Train and score on the serverless ML base environment (has LightGBM; confirmed 4.6.0) | D-04, D-39 |
| D-17 | 2026-11-28 | Decided | Land data by local download + CLI upload; the replay job moves files already in the Volume, it does not download | D-06, D-08 |
| D-18 | 2026-11-28 | Decided (catalog-creation part superseded by D-23) | Unity Catalog names: catalog `nyc_taxi`; schemas raw, bronze, silver, gold, ml; one Volume `raw.tlc`; created by the bundle and protected from destroy | D-17, D-19 |
| D-19 | 2026-11-28 | Decided | Code layout: package `src/nyc_taxi/` for all logic; thin `src/pipeline/` and `src/jobs/`; jobs import via `--src-root` on `sys.path` | D-11, D-18, D-21 |
| D-20 | 2026-11-28 | Decided | Keep `phase0/` in git as frozen evidence; exclude it from the bundle sync and from lint | D-13 |
| D-21 | 2026-11-28 | Decided | CI = lint + unit tests + call-graph freshness on GitHub Actions (Python 3.12); no deploy from CI | D-12, D-19 |
| D-22 | 2026-11-28 | Decided | Bundle `dev` target uses presets (schedules paused) instead of `mode: development`, so UC names are not prefixed | D-18 |
| D-23 | 2026-11-28 | Decided | Create the catalog once with SQL (default storage); the bundle manages only schemas and the Volume | D-18, D-14 |
| D-24 | 2026-11-29 | Decided | Months: history 2026-01 to 2026-03 in landing; replay 2026-04 to 2026-06 held back; scale up backwards (6 → from 2025-10, 12 → from 2025-04) | D-05, D-08, D-17 |
| D-25 | 2026-11-29 | Decided | Landed row counts come from a Databricks inventory job (Parquet footer rows + SHA-256 vs local manifest), saved to `raw.landing_inventory` | D-05, D-17 |
| D-26 | 2026-11-29 | Decided | Timestamps are New York local wall-clock time stored as TIMESTAMP_NTZ; no time-zone conversion | D-27, D-30 |
| D-27 | 2026-11-29 | Decided (`non_negative_amounts` quarantine rule superseded by D-49) | Data quality: 8 quarantine rules + duplicates → quarantine table; 4 warn rules; 2 fail rules | D-26, D-28 |
| D-28 | 2026-11-29 | Decided | Silver and gold are materialized views; gold `zone_hour_demand` holds observed hours only (zeros filled in Phase 4) + `daily_borough_summary` | D-03, D-07, D-27 |
| D-29 | 2026-11-29 | Decided | Bronze = Auto Loader streaming table, inferred schema, default `addNewColumns`; pipeline stays in development mode (no auto-retry) | D-22, D-24 |
| D-30 | 2026-11-29 | Decided | Verification: PySpark 4.2.1 unit tests in CI (Java 17); validate-only pipeline update; `pipeline_report` job checks row accounting, landed counts and hour pattern | D-21, D-25, D-26 |
| D-31 | 2026-11-29 | Decided | Every pipeline table sets `delta.feature.timestampNtz = supported` (needed for TIMESTAMP_NTZ columns) | D-26, D-30 |
| D-32 | 2026-11-30 | Decided | Gold reads the zone lookup file directly (not `silver.taxi_zones`); report checks borough coverage and gold trips = silver rows | D-28, D-30 |
| D-33 | 2026-11-30 | Decided | Forecast horizon 7 days: every feature is at least 168 h older than the target hour | D-07, D-34 |
| D-34 | 2026-11-30 | Decided (holiday definition: D-50 proposed) | Feature table: dense zone × local-hour grid (zeros filled, DST gap hour removed), lags, rolling and long-run slot means, calendar + US holidays | D-26, D-28, D-33 |
| D-35 | 2026-11-30 | Decided | Time split: 7-day warm-up, train, then 14-day validation, then 14-day test (last days) | D-33 |
| D-36 | 2026-11-30 | Decided | Metrics MAE/RMSE/WAPE overall and by zone volume bucket (busy 20% / mid 30% / quiet 50% of zones, from train); baselines seasonal naive + historical mean | D-07, D-09 |
| D-37 | 2026-11-30 | Decided (registration part superseded by D-40) | LightGBM learns the correction to a leak-free long-run slot mean; L1 objective; 4 candidates chosen on validation; native Booster in MLflow | D-04, D-36 |
| D-38 | 2026-11-30 | Decided | First champion gate: set alias `champion` only if the model beats both baselines on test WAPE overall and in the busy bucket | D-09, D-36 |
| D-39 | 2026-11-30 | Decided | Training task installs `lightgbm==4.6.0` from PyPI on the Standard serverless environment (replaces D-16) | D-16, D-19 |
| D-40 | 2026-11-30 | Decided | Option A: historical mean is the first `champion`; LightGBM is `challenger`; both are pyfunc versions of one UC model that return trips | D-09, D-37, D-38 |
| D-41 | 2026-11-30 | Decided | Replay mechanics: `ml.replay_log`; land the earliest held-back month; log before moving; resume unfinished months; re-run the landing inventory every time | D-08, D-17, D-25 |
| D-42 | 2026-11-30 | Decided | Fair monthly comparison: LightGBM and the historical mean are both trained on all months before the new month and scored on the whole new month; the winner is refit on everything for scoring | D-40, D-43 |
| D-43 | 2026-11-30 | Decided (reference part superseded by D-46) | Promotion gate (sets X and Y of D-09): LightGBM becomes champion only if overall WAPE ≥ 2% better than the refreshed historical mean and busy-bucket WAPE ≤ 1% worse; otherwise the refreshed historical mean is champion | D-09, D-42 |
| D-44 | 2026-11-30 | Decided | Batch scoring: the champion forecasts the 168 hours after the last landed day into `gold.demand_predictions`; rows for the same forecast origin are replaced | D-33, D-40 |
| D-45 | 2026-11-30 | Decided | Job `replay_retrain`: 7 tasks in a chain, monthly schedule PAUSED, pipeline task retried once (schema change), one run at a time | D-22, D-29, D-41 |
| D-46 | 2026-12-02 | Decided | Gate also requires the challenger to beat the deployed champion on the new month (same history) — replaces the reference part of D-43 | D-42, D-43 |
| D-47 | 2026-12-02 | Decided | Monitoring = one AI/BI dashboard in the bundle, built from SQL files by a script; queries tested on local Spark | D-36, D-44, D-46 |
| D-48 | 2026-12-02 | Decided | Scale-up path: add older history in 3-month steps (9, then 12 months) and land 2026-07..09 as new replay months; owner approves each step | D-05, D-24, D-46 |
| D-49 | 2026-12-02 | Decided | Quarantine only negative-fare rows that reverse a matching positive trip (`refund_reversal`); keep other negative-amount rows as trips (warn) and exclude negative fares from fare averages — replaces `non_negative_amounts` as a quarantine rule (D-27) | D-27, D-48 |
| D-50 | 2026-12-03 | Proposed | Holiday feature: also flag the observed weekday off (Fri for a Saturday holiday, Mon for a Sunday one) and add a `days_to_holiday` style proximity feature — would replace the holiday definition in D-34 | D-34, D-36, D-46 |
| D-51 | 2026-12-05 | Decided | README claims: every number from a `reports/metrics.csv` row (derived sums named as such), a 'known limits' section, no resume-style claims in the README | D-05, D-47, D-48 |

---

## D-01: Platform is Databricks Free Edition
- **Date:** 2026-11-28 · **Status:** Decided (set by project owner in the master prompt)
- **Context:** Need a managed lakehouse + ML platform at $0 for a portfolio project.
- **Options considered:** (a) Free Edition — chosen. (b) 14-day paid trial — expires, so the project cannot be re-run later. (c) Self-managed Spark — already covered by the owner's separate Azure repo (D-10).
- **Decision:** Databricks Free Edition.
- **Factors:** No cost; includes Unity Catalog, Lakeflow pipelines, jobs, MLflow.
- **Trade-offs accepted:** Serverless only, daily compute quota, one pipeline per type, 5 concurrent job tasks, restricted internet, no commercial use, no SLA.
- **Expected effect:** Whole project runs at $0; scale limited by quota.
- **Actual measured effect:** not measured yet
- **Evidence:** https://docs.databricks.com/aws/en/getting-started/free-edition-limitations (fetched 2026-11-28)
- **Related:** D-02, D-05

## D-02: Python and SQL only
- **Date:** 2026-11-28 · **Status:** Decided
- **Context:** Free Edition does not support R or Scala; serverless supports only Spark Connect APIs (no RDDs).
- **Options considered:** (a) Python + SQL — chosen. (b) Scala — not supported on Free Edition.
- **Decision:** Python + SQL. No RDD APIs, no DBFS mounts.
- **Factors:** Platform limits (verified in docs 2026-11-28).
- **Trade-offs accepted:** None that matter for this project.
- **Expected effect:** All code runs on serverless.
- **Actual measured effect:** not measured yet
- **Evidence:** https://docs.databricks.com/aws/en/compute/serverless/limitations
- **Related:** D-01

## D-03: One Lakeflow pipeline, Delta tables in Unity Catalog
- **Date:** 2026-11-28 · **Status:** Decided
- **Context:** Need bronze → silver → gold with data quality checks. Free Edition allows one active pipeline per pipeline type.
- **Options considered:** (a) Lakeflow pipeline — chosen. (b) Plain notebooks in a job — loses built-in expectations, lineage and incremental processing.
- **Decision:** A single Lakeflow pipeline writing Delta tables to Unity Catalog.
- **Factors:** Built-in expectations and Auto Loader; matches what employers use.
- **Trade-offs accepted:** Only one pipeline, so all layers live in it.
- **Expected effect:** One pipeline update refreshes all layers.
- **Actual measured effect:** not measured yet
- **Evidence:** —
- **Related:** D-11

## D-04: MLflow tracking + Unity Catalog model registry
- **Date:** 2026-11-28 · **Status:** Decided
- **Context:** Need experiment tracking and versioned models with promotion.
- **Options considered:** (a) MLflow + UC registry — chosen. (b) Workspace model registry with stages — legacy; Free Edition does not support legacy features.
- **Decision:** MLflow tracking; models registered in Unity Catalog; promotion by aliases.
- **Factors:** Built into the platform; aliases are the documented approach.
- **Trade-offs accepted:** None known.
- **Expected effect:** Every training run is traceable to a model version.
- **Actual measured effect:** not measured yet
- **Evidence:** https://docs.databricks.com/aws/en/machine-learning/manage-model-lifecycle/
- **Related:** D-11, D-16

## D-05: Start with ~3 months of data
- **Date:** 2026-11-28 · **Status:** Decided
- **Context:** Daily compute quota; exceeding it stops compute for the day or longer.
- **Options considered:** (a) 3 months, scale with approval — chosen. (b) 12 months at once — risks hitting the quota before we know the cost.
- **Decision:** 3 months first; scale up one step at a time after approval. Report only rows actually processed.
- **Factors:** Unknown quota size (Databricks does not publish it).
- **Trade-offs accepted:** Smaller headline numbers early on.
- **Expected effect:** Pipeline and training fit in one day's quota.
- **Actual measured effect:** not measured yet
- **Evidence:** —
- **Related:** D-01

## D-06: Ingestion path: local download + CLI upload (pending check)
- **Date:** 2026-11-28 · **Status:** Decided (2026-11-28: owner approved D-06 to D-17 in chat)
- **Context:** Free Edition limits outbound internet to "a limited set of trusted domains". Databricks does not publish the list, so the TLC host may be blocked.
- **Options considered:** (a) Local download + CLI upload to a Volume — works whatever the network rules are; costs your bandwidth and a manual step. (b) Direct download from a notebook/job into the Volume — fully automated, but only if the TLC host is allowed.
- **Decision:** Keep (a) as the default until the Phase 0 notebook shows whether (b) works. If (b) works, propose switching (new entry), because it lets the replay job land months on its own.
- **Factors:** Unknown network rules.
- **Trade-offs accepted:** Manual step if (b) fails.
- **Expected effect:** Ingestion works either way.
- **Actual measured effect:** (filled 2026-11-28) Direct download is not possible: the workspace cannot resolve `d37ci6vzurychx.cloudfront.net` (DNS failure). Local download + CLI upload is the only path. See D-17.
- **Evidence:** pending Phase 0 notebook output (checks "reach … tlc" and "download to Volume, then read with Spark") — (added 2026-11-28) Phase 0 job run 2026-11-28, check "reach …cloudfront…" FAIL; `docs/execution.md` Phase 0 table
- **Related:** D-13

## D-07: ML target is hourly pickup demand per zone
- **Date:** 2026-11-28 · **Status:** Decided (2026-11-28: owner approved D-06 to D-17 in chat)
- **Context:** Need a forecasting target that is useful and not trivial.
- **Options considered:** (a) Hourly pickups per zone — chosen. (b) Fare prediction — fare is mostly a function of distance, so it is a weak forecasting story.
- **Decision:** Forecast hourly pickup count per pickup zone.
- **Factors:** Real seasonality (hour, weekday), clear baselines, clear business meaning.
- **Trade-offs accepted:** Many quiet zones with near-zero counts; WAPE handles this better than MAPE.
- **Expected effect:** Model must beat seasonal-naive and historical-mean baselines.
- **Actual measured effect:** not measured yet
- **Evidence:** —
- **Related:** D-09

## D-08: Monthly replay of held-back months
- **Date:** 2026-11-28 · **Status:** Decided (2026-11-28: owner approved D-06 to D-17 in chat)
- **Context:** A scheduled retrain on static data proves nothing.
- **Options considered:** (a) Hold back months and land one per job run — chosen. (b) Retrain on the same data each run — shows the job runs, not that it adapts.
- **Decision:** Load the first N months as history; each job run lands one held-back month.
- **Factors:** Gives real numbers for drift and promotion.
- **Trade-offs accepted:** Time is simulated; README must say so.
- **Expected effect:** Each run sees new data and must earn promotion.
- **Actual measured effect:** not measured yet
- **Evidence:** —
- **Related:** D-06, D-09

## D-09: Promotion gate
- **Date:** 2026-11-28 · **Status:** Decided (2026-11-28: owner approved D-06 to D-17 in chat)
- **Context:** Need an objective rule for replacing the champion model.
- **Options considered:** (a) Beat champion on WAPE by ≥ X% with no busy-zone bucket worse by > Y% — chosen. (b) Always promote the newest model — can ship a worse model.
- **Decision:** As (a). X and Y to be set in Phase 5 from observed run-to-run noise.
- **Factors:** Protects the zones that matter most.
- **Trade-offs accepted:** May keep an older model longer than needed.
- **Expected effect:** Promotion only on real improvement.
- **Actual measured effect:** not measured yet
- **Evidence:** —
- **Related:** D-07, D-08

## D-10: Separate repo from the Azure Spark/Delta project
- **Date:** 2026-11-28 · **Status:** Decided (2026-11-28: owner approved D-06 to D-17 in chat)
- **Context:** The owner has a separate Azure Spark/Delta performance repo.
- **Options considered:** (a) Separate repos, READMEs link each other — chosen. (b) One combined repo — mixes two different stories and makes each harder to read.
- **Decision:** This repo is the managed-platform + ML project; the Azure repo is the raw Spark performance project.
- **Factors:** Clear story per repo.
- **Trade-offs accepted:** Some setup repeated.
- **Expected effect:** Each repo reads on its own.
- **Actual measured effect:** not measured yet
- **Evidence:** —
- **Related:** —

## D-11: Use current product names and APIs from the docs
- **Date:** 2026-11-28 · **Status:** Decided (2026-11-28: owner approved D-06 to D-17 in chat)
- **Context:** Databricks renames products often. The master prompt uses some older names. Checked the docs on 2026-11-28.
- **Findings:**
  - "Databricks Asset Bundles" are now **Declarative Automation Bundles**. Still a CLI feature, still configured in `databricks.yml`.
  - Pipelines are now called **Lakeflow pipelines** (built on Apache Spark Declarative Pipelines). The docs no longer use the name "Lakeflow Declarative Pipelines".
  - Python API: `from pyspark import pipelines as dp`. Streaming table = `@dp.table`, materialized view = `@dp.materialized_view`, view = `@dp.temporary_view`. `import dlt` is the old syntax.
  - Expectations (`dp.expect…`) are Databricks-only, not in open-source Spark. So pipeline code cannot be fully run locally; keep logic in pure functions (Phase 3).
  - Model registry: use aliases (`set_registered_model_alias`), not stages.
- **Options considered:** (a) Current APIs — chosen. (b) Old `import dlt` syntax — still documented as a mapping but not the current API; reads as dated to a reviewer.
- **Decision:** Use the current names in code and docs.
- **Factors:** Docs as of 2026-11-28.
- **Trade-offs accepted:** Fewer blog/Stack Overflow examples use the new syntax.
- **Expected effect:** Code matches current docs.
- **Actual measured effect:** not measured yet
- **Evidence:** https://docs.databricks.com/aws/en/dev-tools/bundles/ , https://docs.databricks.com/aws/en/ldp/developer/python-ref , https://docs.databricks.com/aws/en/machine-learning/manage-model-lifecycle/
- **Related:** D-03, D-04

## D-12: CLI auth by browser login, not a personal access token
- **Date:** 2026-11-28 · **Status:** Decided (2026-11-28: owner approved D-06 to D-17 in chat)
- **Context:** The master prompt asks for a personal access token. The docs now label tokens "legacy" and recommend OAuth user-to-machine login.
- **Options considered:** (a) Browser login, `databricks auth login --host … --profile nyc-free` — chosen. (b) Personal access token — long-lived secret in a file; kept only as a fallback if (a) fails.
- **Decision:** (a). Tokens expire after 1 hour and are stored in Windows Credential Manager (CLI 1.0.0+).
- **Factors:** Docs recommendation; no secret on disk.
- **Trade-offs accepted:** Re-login now and then. GitHub Actions cannot use this; CI will only lint and unit test, not deploy (revisit if CI deploy is wanted).
- **Expected effect:** Auth works with no stored secret.
- **Actual measured effect:** (filled 2026-11-28) Browser login works on Free Edition with CLI 1.28.0 once `--host` is the bare workspace URL. No token needed.
- **Evidence:** https://docs.databricks.com/aws/en/dev-tools/cli/authentication ; pending your Step 3 result — (added 2026-11-28) owner report 2026-11-28 (`current-user me` succeeded)
- **Related:** D-13

## D-13: Phase 0 test is a throwaway bundle running a serverless job
- **Date:** 2026-11-28 · **Status:** Decided (2026-11-28: owner approved D-06 to D-17 in chat)
- **Context:** Phase 0 must prove bundle deploy works on Free Edition with a real deploy. The docs do not mention Free Edition on the bundles pages, so it has to be tested.
- **Options considered:** (a) A bundle that deploys a job running the feasibility notebook — chosen; one run proves bundle deploy, serverless jobs, network and Unity Catalog. (b) Run the notebook by hand in the UI — proves nothing about bundles. (c) A bundle with a pipeline — uses the single pipeline slot and more quota for no extra information now.
- **Decision:** (a), in `phase0/feasibility_bundle/`, kept apart from the real bundle (Phase 1).
- **Factors:** Most proof for the least quota.
- **Trade-offs accepted:** The folder is throwaway; delete or archive it in Phase 1 (new entry).
- **Expected effect:** One `bundle run` answers all Phase 0 questions.
- **Actual measured effect:** (filled 2026-11-28) Worked as planned: one deploy + run answered the bundle, serverless, network and Unity Catalog questions in ≈50 s wall clock.
- **Evidence:** `phase0/feasibility_bundle/databricks.yml`, `phase0/feasibility_bundle/src/phase0_feasibility.ipynb`; pending run output — (added 2026-11-28) job `[dev vt5285] phase0_feasibility`, TERMINATED SUCCESS 2026-11-28 16:26:42 local
- **Related:** D-06, D-12, D-14

## D-14: Throwaway catalog for Phase 0
- **Date:** 2026-11-28 · **Status:** Decided (2026-11-28: owner approved D-06 to D-17 in chat)
- **Context:** The test must create a catalog, schema and Volume. Final names (`nyc_taxi`, …) are a Phase 1 proposal.
- **Options considered:** (a) `nyc_taxi_phase0_check`, dropped by the notebook at the end — chosen. (b) Create `nyc_taxi` now — fixes names before Phase 1 review.
- **Decision:** (a). On serverless workspaces, `CREATE CATALOG` with no location uses default storage (per docs).
- **Factors:** Keeps Phase 1 naming open; leaves nothing behind.
- **Trade-offs accepted:** Dropped data stays in a 7-day recovery window (docs); harmless at this size.
- **Expected effect:** Workspace left clean.
- **Actual measured effect:** (filled 2026-11-28) `CREATE CATALOG` with no location succeeded on Free Edition. The notebook's cleanup dropped it: `databricks catalogs get nyc_taxi_phase0_check` → "Catalog 'nyc_taxi_phase0_check' does not exist." (owner run 2026-11-28).
- **Evidence:** https://docs.databricks.com/aws/en/storage/default-storage — (added 2026-11-28) Phase 0 job run 2026-11-28
- **Related:** D-13

## D-15: Require Databricks CLI 1.20.0 or newer
- **Date:** 2026-11-28 · **Status:** Decided (2026-11-28: owner approved D-06 to D-17 in chat)
- **Context:** The bundle docs say CLI 0.218.0+, but the release notes show the Terraform deployment engine was removed in CLI 1.20.0 (2026-10-07); the direct engine has been the default since 1.3.0.
- **Options considered:** (a) 1.20.0+ — chosen; one deployment engine, matches current docs. (b) Pin 1.19 — only needed for old Terraform state, which this new repo does not have.
- **Decision:** (a). `winget install Databricks.DatabricksCLI` installs the latest.
- **Factors:** New repo, no old state.
- **Trade-offs accepted:** None known.
- **Expected effect:** No engine migration issues.
- **Actual measured effect:** (filled 2026-11-28) Installed version is 1.28.0.
- **Evidence:** https://docs.databricks.com/aws/en/release-notes/dev-tools/bundles ; pending your `databricks version` output — (added 2026-11-28) owner `databricks version` output 2026-11-28
- **Related:** D-12, D-13

## D-16: Train and score on the serverless ML base environment (pending check)
- **Date:** 2026-11-28 · **Status:** Superseded by D-39 (2026-11-30). Was: Decided (2026-11-28: owner approved D-06 to D-17 in chat)
- **Context:** Phase 4 needs LightGBM. Serverless environment version 6 lists `lightgbm 4.6.0` in the **ML** base environment, not in Standard. Installing from PyPI depends on Free Edition's unpublished trusted-domain list.
- **Options considered:** (a) ML base environment — chosen if selectable on Free Edition; no install step. (b) `%pip install lightgbm` on Standard — depends on PyPI being reachable and reinstalls every session. (c) scikit-learn `HistGradientBoostingRegressor` — in Standard (scikit-learn 1.7.2), no install, slightly weaker tooling; fallback if (a) and (b) fail.
- **Decision:** (a), confirmed by Phase 0 Step 6.
- **Factors:** Fewer moving parts. (added 2026-11-28) Phase 0 showed PyPI is reachable from the workspace (HTTP 200), so option (b) is a working fallback; LightGBM is not in Standard (confirmed).
- **Trade-offs accepted:** ML environment may start slower (not measured).
- **Expected effect:** `import lightgbm` works with no install.
- **Actual measured effect:** (filled 2026-11-28) On the ML base environment `import lightgbm` works (4.6.0) with no install; `mlflow` 3.12.0. On Standard it fails. ML environment is selectable on Free Edition.
- **Evidence:** https://docs.databricks.com/aws/en/release-notes/serverless/environment-version/six ; pending Step 6 output
- **Related:** D-04

## D-17: Land data by local download + upload; replay moves files inside the Volume
- **Date:** 2026-11-28 · **Status:** Decided (2026-11-28: owner approved D-06 to D-17 in chat)
- **Context:** Phase 0 measured that the workspace cannot resolve the TLC download host (DNS failure), so no notebook or job can download TLC files. The replay job (D-08, Phase 5) was meant to "land the next month" on its own.
- **Options considered:** (a) Download all months locally once, upload them to the Volume: history months to a landing folder, held-back months to a separate replay folder that Auto Loader does not read. Job task 1 copies one month from replay to landing — chosen. (b) Upload one month by hand before each job run — the job is no longer automatic, which weakens the retraining story. (c) Find another public mirror on the trusted list — unknown list, unreliable, and data provenance gets murky.
- **Decision:** (a). Same files, same row counts; only the "arrival" is simulated, which the README already has to say (D-08).
- **Factors:** Measured network block; keeps the job fully automatic.
- **Trade-offs accepted:** One-time local download and upload (size not measured yet; Phase 2 records it). Volume storage holds all months from the start.
- **Expected effect:** Each job run lands exactly one new month with no manual step.
- **Actual measured effect:** not measured yet
- **Evidence:** Phase 0 job run 2026-11-28, `docs/execution.md` Phase 0 table
- **Related:** D-06, D-08

## D-18: Unity Catalog names, created by the bundle
- **Date:** 2026-11-28 · **Status:** Decided (2026-11-29: owner approved D-18 to D-23 in chat) — (2026-11-28) the part "catalog created by the bundle" is superseded by D-23; names and Volume layout unchanged
- **Context:** The master prompt suggests catalog `nyc_taxi` with schemas `raw`, `bronze`, `silver`, `gold`, `ml`, and asks for a proposal, not an assumption. D-17 needs a place for history months, held-back replay months and the zone lookup.
- **Options considered:**
  - (a) Catalog `nyc_taxi`; schemas `raw`, `bronze`, `silver`, `gold`, `ml`; **one** managed Volume `nyc_taxi.raw.tlc` with folders `landing/yellow/` (Auto Loader reads only this), `replay/yellow/` (held back), `reference/` (zone lookup). Declared in `resources/uc.yml` with `prevent_destroy: true` — chosen.
  - (b) Separate Volumes for landing, replay and reference — more objects, and moving a month between Volumes is the same file copy anyway; no gain.
  - (c) Create objects with a one-off SQL script — works, but the setup is not in code and is easy to forget on a fresh workspace.
  - (d) Use the workspace's default catalog — avoids one object, but mixes this project with anything else in the workspace.
- **Decision:** (a). Names live in one place in Python (`src/nyc_taxi/config.py`) and as the `catalog` bundle variable; `tests/test_config.py` fails if they drift apart.
- **Factors:** Clear medallion layout a reviewer recognises; setup is reproducible from the repo; `bundle destroy` cannot wipe data.
- **Trade-offs accepted:** Catalogs in bundles need the direct deployment engine (fine on CLI 1.28). If development mode renames schemas (docs are unclear), names differ from config; checked with `bundle summary` before deploy.
- **Expected effect:** `bundle deploy` creates 1 catalog, 5 schemas, 1 Volume; the smoke job sees all of them.
- **Actual measured effect:** (filled 2026-11-28) First `bundle summary` with `mode: development` showed schemas as `dev_vt5285_raw`, `dev_vt5285_bronze`, … while the catalog and Volume kept plain names. Not deployed; fixed by D-22. (added 2026-11-28) Second attempt: `bundle deploy` failed to create the catalog (`400 INVALID_STATE: Metastore storage root URL does not exist`), so schemas and Volume were not created; job `smoke_import` was created. See D-23. (added 2026-11-28) After D-22 and D-23: deploy created schemas `nyc_taxi.raw/bronze/silver/gold/ml` and Volume `/Volumes/nyc_taxi/raw/tlc` (0 entries); the smoke job found all of them.
- **Evidence:** `resources/uc.yml`, `src/nyc_taxi/config.py`, `tests/test_config.py::test_bundle_schemas_and_volume_match_config`, `tests/test_config.py::test_uc_objects_cannot_be_destroyed_by_bundle`; docs https://docs.databricks.com/aws/en/dev-tools/bundles/resources (catalogs, schemas, volumes, lifecycle) — (added 2026-11-28) smoke job `smoke_import` run 2026-11-28 19:22:09–19:22:49 local, TERMINATED SUCCESS, JSON `status: PASS`
- **Related:** D-17, D-19

## D-19: Code layout and how Databricks code imports it
- **Date:** 2026-11-28 · **Status:** Decided (2026-11-29: owner approved D-18 to D-23 in chat)
- **Context:** The master prompt layout puts `transforms/`, `features/`, `training/`, `scoring/` directly under `src/`. Pipeline files and job tasks on serverless must import shared code. Docs: serverless has no fixed working directory ("use absolute paths"); a pipeline's `root_path` is added to `sys.path`; notebook tasks cannot take task libraries.
- **Options considered:**
  - (a) One package `src/nyc_taxi/` (with `transforms/`, `features/`, `training/`, `scoring/` inside) for all logic. Pipeline source in `src/pipeline/` with pipeline `root_path` = `src/`. Job entry points are Python files in `src/jobs/` that receive `--src-root ${workspace.file_path}/src` and put it on `sys.path` — chosen.
  - (b) Build a wheel with a bundle `artifacts` section and install it on every task — standard, but needs a local Python build step on Windows and the build tool from PyPI on each deploy; more to break for no gain at this size.
  - (c) Notebooks with `%run` — not unit-testable, and no clean imports.
  - (d) Keep the prompt's flat `src/transforms/...` layout — works with `sys.path`, but folder names like `features` or `training` are generic enough to clash with installed packages; one named package avoids that.
- **Decision:** (a). Python job tasks use serverless environment version `6` (Phase 0 ran Spark 4.2.0 / Python 3.12.3). Changes the prompt's layout: `src/transforms/` → `src/nyc_taxi/transforms/` (same for features, training, scoring).
- **Factors:** Same import path in tests, pipeline and jobs; no build step; both mechanisms are in the docs.
- **Trade-offs accepted:** Each job entry point has 3 lines of `sys.path` setup. Training tasks will need the ML environment (D-16); how a job task selects it is checked in Phase 4.
- **Expected effect:** The smoke job imports `nyc_taxi` on Databricks with no install step.
- **Actual measured effect:** (filled 2026-11-28) `import nyc_taxi` worked in a serverless Python task via `--src-root /Workspace/Users/<user>/.bundle/nyc_taxi/dev/files/src`; no install or wheel build. Run took ≈40 s wall clock including startup.
- **Evidence:** `src/jobs/smoke_import.py`, `resources/smoke_job.yml`; docs https://docs.databricks.com/aws/en/ldp/import-workspace-files , https://docs.databricks.com/aws/en/compute/serverless/limitations , https://docs.databricks.com/aws/en/dev-tools/bundles/examples — (added 2026-11-28) smoke job `smoke_import` run 2026-11-28 19:22:09–19:22:49 local, TERMINATED SUCCESS, JSON `status: PASS`
- **Related:** D-11, D-18, D-21

## D-20: Keep `phase0/` as frozen evidence
- **Date:** 2026-11-28 · **Status:** Decided (2026-11-29: owner approved D-18 to D-23 in chat)
- **Context:** D-13 marked the Phase 0 bundle as throwaway. D-06, D-12 to D-16 cite it as evidence.
- **Options considered:** (a) Keep it unchanged in git; exclude it from the main bundle's sync and from ruff — chosen. (b) Delete it — breaks the evidence links in decided entries. (c) Move it under `docs/` — changes paths that entries already cite.
- **Decision:** (a).
- **Factors:** Evidence stays checkable.
- **Trade-offs accepted:** One extra folder a reader has to skip; the README will say what it is.
- **Expected effect:** Main bundle never deploys the Phase 0 job.
- **Actual measured effect:** not measured yet
- **Evidence:** `databricks.yml` (`sync.exclude`), `pyproject.toml` (`extend-exclude`)
- **Related:** D-13

## D-21: CI scope
- **Date:** 2026-11-28 · **Status:** Decided (2026-11-29: owner approved D-18 to D-23 in chat)
- **Context:** The master prompt asks for lint + unit tests on a Linux runner. Login is browser-based (D-12), so CI has no Databricks credentials.
- **Options considered:** (a) GitHub Actions on Python 3.12: `ruff check`, `pytest`, and `gen_callgraph.py --check` (fails if `docs/callgraph.md` is stale) — chosen. (b) Also deploy the bundle from CI — needs a service principal secret in GitHub; not needed for a single-owner portfolio project. (c) Lint and tests only — the call graph would drift from the code.
- **Decision:** (a). PySpark-based tests are added in Phase 3 when there are transforms to test (pyspark is not installed in CI yet).
- **Factors:** Keeps `docs/callgraph.md` honest automatically; matches serverless Python version.
- **Trade-offs accepted:** Bundle config errors are only caught by `bundle validate` on the owner's machine.
- **Expected effect:** Every push shows a green or red check.
- **Actual measured effect:** (filled 2026-11-28) First run green on GitHub Actions, Python 3.12: install, ruff, 13 tests, call-graph check; job ≈ 9 s.
- **Evidence:** `.github/workflows/ci.yml`; local run 2026-11-28 (Python 3.13): ruff passed, 13 tests passed, call graph up to date — (added 2026-11-28) https://github.com/Chessdude02/nyc-tlc-medallion-pipeline/actions/runs/46197746907
- **Related:** D-12, D-19

## D-22: `dev` target uses presets, not development mode
- **Date:** 2026-11-28 · **Status:** Decided (2026-11-29: owner approved D-18 to D-23 in chat)
- **Context:** `databricks bundle summary` (owner run, 2026-11-28) showed that `mode: development` renames every schema to `dev_vt5285_<name>`. The catalog and Volume kept their names. `nyc_taxi/config.py` and every table name assume plain schema names, and schemas are `prevent_destroy`, so a wrong deploy would be hard to undo. The docs say modes are optional and presets override mode behavior.
- **Options considered:**
  - (a) Drop `mode: development`; set presets `trigger_pause_status: PAUSED` and `pipelines_development: true` — chosen. Keeps the two behaviors that matter (schedules paused for the quota; pipeline dev mode) and no renaming.
  - (b) Keep the mode and set `name_prefix: ""` — the docs do not say whether an empty prefix switches renaming off; untested.
  - (c) Keep the prefix and read schema names from the bundle at run time — every table name would carry the user name; worse for the README and dashboards.
- **Decision:** (a). Job names lose the `[dev vt5285]` prefix (only one user, so nothing to tell apart). `tests/test_config.py::test_dev_target_does_not_rename_resources` fails if `mode` or a `name_prefix` comes back.
- **Factors:** Names match config; the quota protection stays.
- **Trade-offs accepted:** Other development-mode extras are off (concurrent job runs; deployment lock disabled). Neither matters for one user. Schedules must still be set `PAUSED` on each job in Phase 5, since a resource's own setting overrides the preset.
- **Expected effect:** `bundle summary` shows schemas `raw`, `bronze`, `silver`, `gold`, `ml` and job `smoke_import`.
- **Actual measured effect:** (filled 2026-11-28) Owner's second `bundle summary`: schemas `raw`, `bronze`, `silver`, `gold`, `ml`; job `smoke_import`. No prefixes.
- **Evidence:** `databricks.yml` (`targets.dev.presets`); docs https://docs.databricks.com/aws/en/dev-tools/bundles/deployment-modes , https://docs.databricks.com/aws/en/dev-tools/bundles/reference (presets)
- **Related:** D-18

## D-23: Create the catalog once with SQL; the bundle manages schemas and the Volume
- **Date:** 2026-11-28 · **Status:** Decided (2026-11-29: owner approved D-18 to D-23 in chat) · **Replaces:** the "catalog created by the bundle" part of D-18
- **Context:** `databricks bundle deploy` (owner run, 2026-11-28) failed: `cannot create resources.catalogs.nyc_taxi: Metastore storage root URL does not exist. Default Storage is enabled in your account. You can use the UI to create a new catalog using Default Storage, or please provide a storage location for the catalog. (400 INVALID_STATE)` from `POST /api/2.1/unity-catalog/catalogs`. In Phase 0, SQL `CREATE CATALOG IF NOT EXISTS` with no location worked on the same workspace (D-14), matching the default-storage docs. Free Edition does not allow custom storage locations, so "provide a storage location" is not an option.
- **Options considered:**
  - (a) Create the catalog once with SQL (`scripts/create_catalog.sql`, run in the SQL editor); bundle keeps schemas and the Volume with `catalog_name: ${var.catalog}` — chosen.
  - (b) Create it in Catalog Explorer by hand — same result, but the exact statement is not in the repo.
  - (c) A job task that runs `CREATE CATALOG` — schemas are created at deploy time, before any job runs, so the first deploy would still fail.
  - (d) Use the workspace's default catalog — no setup step, but mixes this project with other objects (rejected in D-18).
- **Decision:** (a). The catalog is outside the bundle, so `bundle destroy` cannot touch it.
- **Factors:** Measured: the API fails, SQL works.
- **Trade-offs accepted:** One manual, one-time step before the first deploy on a fresh workspace (documented in `docs/execution.md`). The catalog comment is set by SQL, not the bundle.
- **Expected effect:** After the SQL step, `bundle deploy` creates 5 schemas and 1 Volume.
- **Actual measured effect:** (filled 2026-11-28) SQL `CREATE CATALOG IF NOT EXISTS nyc_taxi` in the SQL editor worked (owner report); the following `bundle deploy` created all 5 schemas and the Volume in it.
- **Evidence:** `scripts/create_catalog.sql`, `resources/uc.yml`, `tests/test_config.py::test_catalog_not_managed_by_bundle`, `tests/test_config.py::test_create_catalog_script_uses_config_name`; Phase 0 run (D-14); docs https://docs.databricks.com/aws/en/storage/default-storage — (added 2026-11-28) smoke job `smoke_import` run 2026-11-28 19:22:09–19:22:49 local, TERMINATED SUCCESS, JSON `status: PASS`
- **Related:** D-18, D-14

## D-24: Which months to use
- **Date:** 2026-11-29 · **Status:** Decided (2026-11-29: owner approved D-24 and D-25 in chat)
- **Context:** D-05 starts with ~3 months; D-08/D-17 hold back months for replay. Measured on 2026-11-29 by reading the Parquet footers of every yellow file from 2025-01 to 2026-09 (`scripts/inspect_tlc_source.py` → `reports/tlc_source_footers.csv`): 2026-10 onward is not published yet (HTTP 403); 2025-01 to 2026-05 share one 20-column schema; **from 2026-06 every file has a 21st column, `request_source` (string)**. Files from 2024 lack `cbd_congestion_fee` (congestion pricing started January 2025), so going before 2025-01 adds another schema.
- **Options considered:**
  - (a) History 2026-01, 02, 03 (landing); replay 2026-04, 05, 06 (held back) — chosen. Recent; history has one schema; the third replay month brings the real `request_source` column, so the replay tests how the pipeline handles a real schema change.
  - (b) History 2026-04 to 06, replay 2026-07 to 09 — newest data, but the schema change sits inside the first load, so there is no "before/after" to show; the replay months all share the new schema.
  - (c) History 2025-01 to 03, replay 2025-04 to 06 — one schema throughout, but older, and it hides a real-world problem the project should handle.
- **Decision:** (a). Scale-up (only after approval, D-05) extends history **backwards** and keeps the replay window fixed: 6 months = 2025-10 to 2026-03; 12 months = 2025-04 to 2026-03. Both stay on the single 20-column schema.
- **Factors:** Real schema drift during replay is a stronger story than avoiding it; backward scale-up never moves the replay months.
- **Trade-offs accepted:** Phase 3 must design bronze for a new column (decided there). Training on January–March and testing on April–June includes a seasonal shift (spring); that is intended — the gate (D-09) has to handle it. Source files contain some trips dated outside their month; Phase 3 decides what to do with them.
- **Expected effect (source footers, not yet landed):** history 3 files, 190,739,682 bytes, 11,077,206 rows; replay 3 files, 199,982,926 bytes, 11,759,324 rows. Scale-up sizes: 6 months 23,992,355 rows; 12 months 48,601,782 rows.
- **Actual measured effect:** (filled 2026-11-29) Landed exactly as planned: landing 2026-01..03 = 3 files, 190,739,682 bytes, 11,077,206 rows; replay 2026-04..06 = 3 files, 199,982,926 bytes, 11,759,324 rows. Equal to the source footers. Inventory confirms 2026-01..05 have 20 columns and 2026-06 has 21 (`request_source`).
- **Evidence:** `reports/tlc_source_footers.csv`, `scripts/inspect_tlc_source.py` — (added 2026-11-29) `reports/metrics.csv` run_id `landing_inventory_20261129T192047Z`; table `nyc_taxi.raw.landing_inventory`
- **Related:** D-05, D-08, D-17

## D-25: How landed files are checked and counted
- **Date:** 2026-11-29 · **Status:** Decided (2026-11-29: owner approved D-24 and D-25 in chat)
- **Context:** The master prompt asks for file sizes and row counts per month "from a real count". Files are downloaded on the owner's PC and uploaded with the CLI (D-17), so the count must describe what actually arrived in the Volume, not just what was downloaded.
- **Options considered:**
  - (a) A Databricks job (`landing_inventory`) that reads each file in the Volume: size, SHA-256, `num_rows` from the Parquet footer, columns; compares size and SHA-256 with `manifest.csv` from the download script; fails if a month is in both landing and replay; writes one row per file to `nyc_taxi.raw.landing_inventory` — chosen.
  - (b) Count on the PC with Python — does not prove the upload is complete or uncorrupted, and needs Python on Windows.
  - (c) Spark `count()` over the folder — same number (Spark also reads footer counts for a plain count), more compute, no per-file integrity check.
  - (d) Wait for bronze counts in Phase 3 — mixes "what landed" with "what the pipeline ingested", so a lost file would look like a pipeline problem.
- **Decision:** (a). Footer `num_rows` is the exact number of rows stored in each file. These are **landed** rows; the README will report rows **processed** by the pipeline (Phase 3), which may differ after cleaning.
- **Factors:** Proves integrity end to end (PC → Volume) at almost no compute cost; counts are saved in a table, not just printed.
- **Trade-offs accepted:** SHA-256 reads every byte (~390 MB) on serverless; runtime to be measured. The download script needs `Get-FileHash` (built into PowerShell).
- **Expected effect:** Counts equal the source footers in `reports/tlc_source_footers.csv`; every file `size_match` and `sha256_match` true.
- **Actual measured effect:** (filled 2026-11-29) First run `ok: true`, no problems: all 6 files `size_match` and `sha256_match` true; no month in two folders; zone lookup 12,331 bytes, 265 zones. In-script runtime 10.1 s (SHA-256 over ~390 MB included); job ≈50 s wall clock including startup.
- **Evidence:** `src/jobs/landing_inventory.py`, `src/nyc_taxi/landing.py`, `resources/landing_inventory_job.yml`, `tests/test_landing.py` — (added 2026-11-29) `reports/metrics.csv` run_id `landing_inventory_20261129T192047Z`; table `nyc_taxi.raw.landing_inventory`
- **Related:** D-05, D-17

## D-26: Timestamps are New York local time, stored as TIMESTAMP_NTZ
- **Date:** 2026-11-29 · **Status:** Decided (2026-11-30: owner approved D-26, D-27, D-29, D-30, D-31 in chat)
- **Context:** TLC pickup/dropoff times are New York wall-clock times with no time zone. The Parquet files store them as timestamps without a zone (`timestamp[us]`, Phase 2 footers). Serverless sessions run in UTC (Phase 0). Local PySpark 4.2.1 reads these columns as `timestamp_ntz` (measured on 2026-01). Demand depends on local hour (rush hours), so local time is what the model needs.
- **Options considered:**
  - (a) Keep wall-clock time as `TIMESTAMP_NTZ`; `standardize()` casts explicitly so the result does not depend on how the reader inferred the type — chosen.
  - (b) Convert to UTC instants (`TIMESTAMP`) — correct for cross-zone systems, but every hour-of-day feature would then need converting back, and the fall-back hour in November is ambiguous.
  - (c) Leave whatever type the reader infers — result would depend on reader settings and the session time zone.
- **Decision:** (a). Silver columns `pickup_ts`, `dropoff_ts`, `pickup_hour` are `TIMESTAMP_NTZ` in local time.
- **Factors:** Matches how riders and the target behave; one explicit cast; checked after every run (D-30: quietest hour must be 02–06, busiest 14–21).
- **Trade-offs accepted:** Daylight saving: on 2026-03-08 the local hour 02:00 does not exist (no trips can fall in it); Phase 4 must not treat that hour as zero demand. Durations across the DST switch can be off by one hour for the few trips spanning 02:00 that night.
- **Expected effect:** Local preview of 2026-01 (not Databricks): quietest hour 4, busiest 18.
- **Actual measured effect:** (filled 2026-11-30) Databricks: silver `pickup_ts` is `timestamp_ntz`; quietest hour 4, busiest 18 over 10,836,573 silver trips (2026-01..03). Matches local time.
- **Evidence:** `src/nyc_taxi/transforms/trips.py::standardize`, `tests/test_transforms.py::test_standardize_names_types_and_lineage`, `src/nyc_taxi/pipeline_checks.py` — (added 2026-11-30) `reports/metrics.csv` run_id `pipeline_update_989067dc`
- **Related:** D-27, D-30

## D-27: Data quality rules and what happens on failure
- **Date:** 2026-11-29 · **Status:** Decided (2026-11-30: owner approved D-26, D-27, D-29, D-30, D-31 in chat); the `non_negative_amounts` quarantine rule is **Superseded by D-49** (2026-12-03)
- **Context:** The master prompt asks for expectations with drop vs warn vs fail, each choice logged, and a quarantine table with a reason. Rules were set after profiling the real 2026-01 file locally (3,724,889 rows; see the Phase 3 log). The documented pattern: flag rows in a private table with `expect_all` (metrics), then split into valid and quarantined.
- **Rules and actions:**
  - **Quarantine** (row goes to `silver.yellow_trips_quarantine` with all failed rule names and `primary_reason`): `pickup_ts_present`, `dropoff_ts_present`, `positive_duration` (dropoff after pickup; 1.21% of 2026-01, zero-length records), `duration_at_most_24h`, `pickup_in_file_month` (7 rows in 2026-01), `known_pickup_zone` (IDs 1–263; 264 "Unknown" and 265 "Outside of NYC" cannot be used for zone demand; 0.16%), `distance_0_to_200_miles`, `non_negative_amounts` (fare and total ≥ 0; 1.07%, refunds/voids), plus `duplicate` (exact copy of all trip columns; later copy quarantined; 0 in 2026-01).
  - **Warn** (kept in silver, counted): `passenger_count_present` (29.2% missing in 2026-01 — dropping would remove real demand), `known_rate_code` (missing on the same rows), `known_vendor`, `nonzero_distance` (120,682 silver rows in the 2026-01 preview, 3.3%; can be GPS gaps on real trips).
  - **Fail** (stop the update): bronze `source_file_present` (lineage lost = ingest is broken); zones `location_id_present` (lookup file damaged).
- **Options considered:**
  - (a) Flag + split into silver/quarantine, warn for common-but-real gaps, fail only for broken ingest — chosen.
  - (b) `expect_or_drop` for all rules — rows disappear with no table to inspect or count by reason; the prompt requires a quarantine table.
  - (c) `expect_or_fail` on trip rules — about 2.4% of every month fails a rule, so every update would fail.
  - (d) Warn only — bad rows (negative fares, impossible durations) would reach gold and the model.
- **Decision:** (a). Every bronze row ends up in exactly one of silver or quarantine; `pipeline_report` checks bronze = silver + quarantine.
- **Factors:** Real failure rates from profiling; full accounting; per-rule metrics in the event log.
- **Trade-offs accepted:** Thresholds (24 h, 200 miles) are judgement calls, not TLC rules. Zero-duration records may include a few real trips with clock errors. Excluding zones 264/265 means demand for "unknown" pickups is not forecast.
- **Expected effect:** Local preview of 2026-01 (not Databricks): 90,976 rows quarantined (2.44%) — `positive_duration` 45,070, `non_negative_amounts` 39,869, `known_pickup_zone` 5,881, `distance_0_to_200_miles` 114, `duration_at_most_24h` 35, `pickup_in_file_month` 7 (primary reasons).
- **Actual measured effect:** (filled 2026-11-30) Databricks, 2026-01..03: 240,633 of 11,077,206 rows quarantined (2.17%). Primary reasons: positive_duration 134,801; non_negative_amounts 88,312; known_pickup_zone 17,047; distance_0_to_200_miles 332; duration_at_most_24h 100; pickup_in_file_month 41; duplicate 0. Warn counts in silver: passenger_count_present 3,056,059 (28.2%); known_rate_code 3,056,059; nonzero_distance 356,418; known_vendor 0.
- **Evidence:** `src/nyc_taxi/transforms/trips.py` (`QUARANTINE_RULES`, `WARN_RULES`, `BRONZE_FAIL_RULES`), `src/pipeline/nyc_taxi_pipeline.py`, `tests/test_transforms.py::test_each_quarantine_rule`, `::test_duplicates_keep_first_ingested_copy`, `::test_valid_plus_quarantine_equals_input`; docs https://docs.databricks.com/aws/en/ldp/expectations , https://docs.databricks.com/aws/en/ldp/expectation-patterns — (added 2026-11-30) `reports/metrics.csv` run_id `pipeline_update_989067dc`
- **Related:** D-26, D-28

## D-28: Silver and gold are materialized views; what gold contains
- **Date:** 2026-11-29 · **Status:** Decided (2026-11-30: owner approved D-28 and D-32 in chat)
- **Context:** Silver needs exact deduplication across all rows, and gold needs aggregates that stay correct when a new month arrives. The pipeline runs a few times in total (initial load + replay months), not continuously.
- **Options considered:**
  - (a) Bronze streaming table; private flagged materialized view; silver, quarantine, zones and gold as materialized views — chosen.
  - (b) Streaming tables all the way — cheaper per run, but streaming deduplication needs a watermark, and TLC files are not ordered by time, so late rows could be dropped or duplicates missed.
  - (c) Plain batch notebooks — loses expectations, lineage and the pipeline graph (D-03).
- **Gold contents:** `gold.zone_hour_demand` — one row per pickup zone and local hour **with at least one trip** (trip_count, avg_fare, avg_distance_mi, avg_duration_min, borough, zone, calendar columns). Hours with no trips are not rows: the Phase 4 feature step builds the full zone × hour grid and fills zeros, so "missing" and "zero" are never confused. Local preview: 37% of zone-hours in 2026-01 had no trips. `gold.daily_borough_summary` — trips, total amount, averages per date and pickup borough (analytics table).
- **Decision:** (a).
- **Factors:** Correct dedup and aggregates; small data (≈11–23M rows); refresh cost measured in this phase.
- **Trade-offs accepted:** Materialized views may recompute fully on each update (serverless can refresh some incrementally; not measured). If runtime grows too much at 12 months, revisit (new entry).
- **Expected effect:** One update builds all tables; runtime to be measured.
- **Actual measured effect:** (filled 2026-11-30) First full update 107 s (event log, update 989067dc). zone_hour_demand 355,392 rows. **daily_borough_summary has only 90 rows (one per day) — expected ≈ 5–6 per day; suspected failed zone join (null borough). Under investigation; this decision is not ready for approval.** (added 2026-11-30, after D-32) Update 06a356ce: 58.8 s with no new bronze files (silver + gold rebuilt); zone_hour_demand 355,392 rows, all with borough; daily_borough_summary 540 rows (90 days × 6 boroughs); silver and quarantine counts identical to update 989067dc.
- **Evidence:** `src/pipeline/nyc_taxi_pipeline.py`, `src/nyc_taxi/transforms/gold.py`, `tests/test_transforms.py::test_zone_hour_demand_and_daily_borough` — (added 2026-11-30) `reports/metrics.csv` run_id `pipeline_update_989067dc` — (added 2026-11-30) `reports/metrics.csv` run_id `pipeline_update_06a356ce`
- **Related:** D-03, D-07, D-27

## D-29: Bronze ingest and the 2026-06 schema change
- **Date:** 2026-11-29 · **Status:** Decided (2026-11-30: owner approved D-26, D-27, D-29, D-30, D-31 in chat)
- **Context:** Bronze reads `landing/yellow` with Auto Loader. The third replay month (2026-06, D-24) adds `request_source`. Docs: with an inferred schema, Auto Loader's default `addNewColumns` adds the column, stops the stream once (`UnknownFieldException`) and continues after a restart; `rescue` never evolves and puts unknown columns in `_rescued_data` as JSON; in a pipeline the schema location is managed automatically. D-22 keeps pipelines in development mode, which does not retry failed updates automatically.
- **Options considered:**
  - (a) Inferred schema, default `addNewColumns`, development mode; the one expected stop at 2026-06 is handled by re-running the update (Phase 5 job: one task retry) — chosen.
  - (b) `rescue` mode — never stops, but `request_source` would sit inside a JSON string column; silver would need extra parsing to use it.
  - (c) Fixed schema with mode `none` — the new column would be silently ignored.
  - (d) Production mode (automatic retries) — handles the restart, but also retries real failures and spends quota without asking.
- **Decision:** (a). `standardize()` already maps `request_source` and outputs a typed null for older files.
- **Factors:** Shows a real schema change handled in the open; no hidden data; quota protected.
- **Trade-offs accepted:** The update that first sees 2026-06 will fail once by design; it must be documented so it is not mistaken for a bug.
- **Expected effect:** Phase 3 (2026-01..03, one schema): no stop. Phase 5, third replay: one stop, success on rerun.
- **Actual measured effect:** not measured yet (added 2026-12-02, run 3) 2026-06 replayed: silver now has `request_source` on 1,012,907 of 22,381,388 rows (June only; earlier months null). Whether `pipeline_update` stopped once and passed on retry was not captured (run page not checked).
- **Evidence:** `src/pipeline/nyc_taxi_pipeline.py::yellow_trips_raw`, `tests/test_transforms.py::test_standardize_keeps_new_column_when_present`; docs https://docs.databricks.com/aws/en/ingestion/cloud-object-storage/auto-loader/schema — (added 2026-12-02) `reports/metrics.csv` run_id `replay_2026-06`
- **Related:** D-22, D-24

## D-30: How the pipeline is verified
- **Date:** 2026-11-29 · **Status:** Decided (2026-11-30: owner approved D-26, D-27, D-29, D-30, D-31 in chat)
- **Context:** Expectations, `private=True` and `cloudFiles` are Databricks-only (checked: `pyspark.pipelines` 4.2.1 has `table`/`materialized_view` but no `expect*`), so the pipeline file cannot run locally. The transforms can.
- **Options considered:**
  - (a) Unit-test all transforms with local PySpark 4.2.1 (closest PyPI release to serverless Spark 4.2.0) in CI with Java 17; validate the pipeline graph with a validate-only update before the first real update; after each update run `pipeline_report`, which checks bronze = silver + quarantine, bronze rows per month = landed rows (D-25), and the local-time hour pattern (D-26), and appends the result to `raw.pipeline_run_report` — chosen.
  - (b) Test only on Databricks — slow feedback, spends quota on every bug.
  - (c) Mock Spark in tests — would not catch real Spark behaviour (ANSI casts, NTZ handling, window dedup).
- **Decision:** (a).
- **Factors:** Most bugs caught for free; the expensive run is checked automatically, not by eye.
- **Trade-offs accepted:** CI is slower (PySpark install + JVM start; measured locally: 39 tests in ~17 s after install). Local Spark is not Databricks Runtime; small differences are possible.
- **Expected effect:** First Databricks update succeeds and `pipeline_report` returns `ok: true`.
- **Actual measured effect:** (filled 2026-11-29, partial) Validate-only update `0b75761f` COMPLETED in ≈33 s: the pipeline file, imports and graph are valid on Databricks. Real update not measured yet. (added 2026-11-30) Real update 989067dc COMPLETED (107 s); pipeline_report `ok: true`: bronze = silver + quarantine; bronze per month = landed per month (3/3); hour check passed. **Gap found:** the checks did not catch the 90-row daily_borough_summary; a borough-coverage check is needed.
- **Evidence:** `tests/test_transforms.py`, `tests/test_pipeline_checks.py`, `tests/conftest.py`, `.github/workflows/ci.yml`, `src/jobs/pipeline_report.py`, `resources/pipeline_report_job.yml` — (added 2026-11-30) `reports/metrics.csv` run_id `pipeline_update_989067dc`
- **Related:** D-21, D-25, D-26

## D-31: Enable the Delta `timestampNtz` table feature on every pipeline table
- **Date:** 2026-11-29 · **Status:** Decided (2026-11-30: owner approved D-26, D-27, D-29, D-30, D-31 in chat)
- **Context:** First real update `1b7b1a4f` (2026-11-29) failed at SETTING_UP_TABLES on `nyc_taxi.silver.yellow_trips_quarantine`: `[DELTA_FEATURES_REQUIRE_MANUAL_ENABLEMENT] Your table schema requires manually enablement of the following table feature(s): timestampNtz.` Delta requires this feature before a table may hold `TIMESTAMP_NTZ` columns (D-26). Local Spark tests do not check Delta table features, so CI could not catch it. No data had been processed.
- **Options considered:**
  - (a) Set `table_properties={"delta.feature.timestampNtz": "supported"}` on all 7 pipeline datasets from one constant (`config.NTZ_TABLE_PROPERTIES`), and add a static test that fails if a dataset lacks it — chosen.
  - (b) Only on the tables named in errors — the next update would fail on the next table (bronze and gold also hold NTZ columns); one failed update per table wastes quota.
  - (c) Store timestamps as `TIMESTAMP` (UTC instants) — avoids the feature but reverses D-26 and reintroduces the time-zone problem.
- **Decision:** (a). The value follows the docs: `ALTER TABLE ... SET TBLPROPERTIES ('delta.feature.timestampNtz' = 'supported')`.
- **Factors:** One fix for all tables; a test prevents the same failure on future tables.
- **Trade-offs accepted:** Readers of these tables need a Delta client that supports the `timestampNtz` feature (Databricks does; very old external readers may not). Applied to `daily_borough_summary` too although it has no NTZ column today, so all tables are configured the same way.
- **Expected effect:** The next update passes SETTING_UP_TABLES.
- **Actual measured effect:** (filled 2026-11-30) Update 989067dc passed SETTING_UP_TABLES and completed after the property was added.
- **Evidence:** `src/pipeline/nyc_taxi_pipeline.py`, `src/nyc_taxi/config.py::NTZ_TABLE_PROPERTIES`, `tests/test_pipeline_definitions.py::test_every_dataset_enables_timestamp_ntz_feature`; docs https://docs.databricks.com/aws/en/sql/language-manual/data-types/timestamp-ntz-type — (added 2026-11-30) `reports/metrics.csv` run_id `pipeline_update_989067dc`
- **Related:** D-26, D-30

## D-32: Gold reads the zone file directly; gold is checked against silver
- **Date:** 2026-11-30 · **Status:** Decided (2026-11-30: owner approved D-28 and D-32 in chat)
- **Context:** Update `989067dc` (2026-11-29) completed, and `pipeline_report` said `ok: true`, but every row of `gold.zone_hour_demand` had a null borough (owner query: 355,392 rows, 0 with borough) and `gold.daily_borough_summary` had 90 rows for 90 days (one null-borough row per day). Joining the stored tables afterwards matched all 355,392 rows (owner query A), so the data is fine. The event log for that update shows the gold flows starting at 21:52:15.9, before `silver.taxi_zones` finished at 21:52:52 (owner query B). Most likely gold read `taxi_zones` while it was still empty. Why the pipeline did not wait for `taxi_zones` is **not explained** by the docs I read; I am not relying on a guess about it.
- **Options considered:**
  - (a) Gold builds its zone lookup from the 12 KB CSV in the Volume (same `clean_zones` function) instead of reading `silver.taxi_zones`, so gold cannot see an empty or half-built zone table; `silver.taxi_zones` stays as the published reference. Add report checks: every `zone_hour_demand` row has a borough; `daily_borough_summary` has at least 4 rows per day with trips; sum of `zone_hour_demand.trip_count` = silver rows — chosen.
  - (b) Just run the update again — gold would probably come out right now that `taxi_zones` exists, but the cause stays and a fresh workspace (or full refresh) would hit it again.
  - (c) Join zones in silver — silver then also depends on the zone table and the same ordering risk moves up a layer.
- **Decision:** (a). The trip-sum check also guards against gold reading an unfinished silver table, which uses the same by-name read.
- **Factors:** Removes the uncertain dependency instead of explaining it; the checks would have failed update `989067dc`.
- **Trade-offs accepted:** The CSV is parsed three times per update (zones + two gold tables); negligible at 12 KB. Root cause of the ordering stays unexplained (open item).
- **Expected effect:** Next update: 0 null boroughs; daily_borough_summary several hundred rows; gold trip sum = silver rows; report `ok: true`.
- **Actual measured effect:** (filled 2026-11-30) Update 06a356ce + pipeline_report 03:57Z: 355,392 of 355,392 zone-hour rows have a borough; daily_borough_summary 540 rows for 90 days; gold trip sum 10,836,573 = silver rows; `ok: true`.
- **Evidence:** `src/pipeline/nyc_taxi_pipeline.py::_zones_from_file`, `src/nyc_taxi/pipeline_checks.py`, `tests/test_pipeline_checks.py::test_gold_borough_checks`, `::test_gold_trip_sum_must_equal_silver`; owner queries A and B (2026-11-30, in chat) — (added 2026-11-30) `reports/metrics.csv` run_id `pipeline_update_06a356ce`
- **Related:** D-28, D-30

## D-33: Forecast horizon is 7 days
- **Date:** 2026-11-30 · **Status:** Decided (2026-11-30: owner approved D-33 to D-39 in chat)
- **Context:** D-07 sets the target (hourly pickups per zone) but not how far ahead. The horizon decides which features are allowed: a feature newer than the horizon would not exist at forecast time (leakage). Batch scoring (Phase 5) forecasts a future period in one go.
- **Options considered:** (a) 7 days ahead; all features ≥ 168 h old — chosen. (b) 1 day ahead with yesterday's values — tested locally on validation (2026-03-04..17): LightGBM WAPE 0.1960 vs historical mean 0.1954, i.e. no gain from recent lags at this data size, and daily scoring would need a daily job (quota). (c) 1 hour ahead — not a batch use case.
- **Decision:** (a). `config.HORIZON_HOURS = 168`; `tests/test_features.py::test_every_feature_is_at_least_horizon_old` enforces it.
- **Factors:** Weekly pattern dominates; one scoring run per week of future is enough.
- **Trade-offs accepted:** Cannot react to the last 7 days (weather, events).
- **Expected effect:** No look-ahead in any feature.
- **Actual measured effect:** (filled 2026-11-30, Databricks) Model trained and evaluated with 168 h-old features only; test results below (D-37).
- **Evidence:** `src/nyc_taxi/config.py`, `src/nyc_taxi/features/build.py::FEATURE_MIN_AGE_HOURS`, test above; local experiment script output in the Phase 4 log — (added 2026-11-30) `reports/metrics.csv` run_id `mlflow_92e534b2394044c29a018ed9a0e5d8f4`
- **Related:** D-07, D-34

## D-34: Feature table
- **Date:** 2026-11-30 · **Status:** Decided (2026-11-30: owner approved D-33 to D-39 in chat)
- **Context:** Gold holds only zone-hours with trips (D-28); 37% of zone-hours had none in 2026-01. DST removes local 02:00 on 2026-03-08 (D-26).
- **Options considered:** (a) Build a dense grid (every zone seen in gold × every local hour), fill zeros, drop hours that do not exist in America/New_York (computed with `zoneinfo`, not hard-coded), then features from an hour index so DST does not shift lags: lags 168/336/504/672 h, mean of those 4, rolling 24 h and 168 h means ending 168 h back, **long-run (expanding) same-slot mean and zone mean ending 168 h back**, number of weeks in the slot mean, calendar (hour, weekday, weekend) and US federal holidays computed by rule — chosen. (b) Train on gold rows only — the model would never see zero demand. (c) Row-offset lags (`lag(168)`) — shift by one hour after the DST gap.
- **Decision:** (a). Written to `nyc_taxi.ml.zone_hour_features` with CTAS + `delta.feature.timestampNtz`.
- **Factors:** Zeros are real demand; DST gap is not; the long-run slot mean was the single biggest improvement in local tests (validation WAPE 0.2075 → 0.2019 before the D-37 change).
- **Trade-offs accepted:** Zones never seen in gold get no rows (cannot be forecast). Fall-back hour in November (not in current data) would merge two local 01:00 hours.
- **Expected effect:** Local preview 2026-01..03: 561,340 rows (260 zones × 2,159 hours), 205,948 zero rows; one skipped hour (2026-03-08 02:00).
- **Actual measured effect:** (filled 2026-11-30, Databricks) Feature table built on Databricks (build_features succeeded); test rows 87,360 = 260 zones × 336 hours. Feature-table row count not pasted.
- **Evidence:** `src/nyc_taxi/features/build.py`, `src/nyc_taxi/features/calendar.py`, `src/jobs/build_features.py`, `tests/test_features.py`, `tests/test_calendar.py` — (added 2026-11-30) `reports/metrics.csv` run_id `mlflow_92e534b2394044c29a018ed9a0e5d8f4`
- **Related:** D-26, D-28, D-33

## D-35: Time split
- **Date:** 2026-11-30 · **Status:** Decided (2026-11-30: owner approved D-33 to D-39 in chat)
- **Context:** Strictly time-based split, no leakage (master prompt). 3 months = 90 days.
- **Options considered:** (a) 7-day warm-up (no lag_168 yet), train, 14-day validation, 14-day test = last days; for 2026-01..03: train 01-08..03-03, val 03-04..03-17, test 03-18..03-31 — chosen. (b) 28-day warm-up so all 4-week lags exist — tested: fewer train rows and worse validation WAPE (0.1898 vs 0.1885 for the chosen model). (c) Random split — leaks the future.
- **Decision:** (a). Candidate choice uses validation only; the chosen setup is refit on train+val and evaluated once on test.
- **Factors:** Two full weeks in val and test cover each weekday twice.
- **Trade-offs accepted:** Only 2 weeks of test; results are noisy (validation and test disagreed in this phase — see D-37).
- **Expected effect:** Same split logic reused by retraining (Phase 5) on whatever months are present.
- **Actual measured effect:** (filled 2026-11-30, Databricks) Split as planned: train 01-08..03-03 (343,200 rows), val 03-04..03-17 (87,100), test 03-18..03-31 (87,360).
- **Evidence:** `src/nyc_taxi/training/splits.py`, `tests/test_training.py::test_time_split_first_quarter_2026` — (added 2026-11-30) `reports/metrics.csv` run_id `mlflow_92e534b2394044c29a018ed9a0e5d8f4`
- **Related:** D-33

## D-36: Metrics, buckets and baselines
- **Date:** 2026-11-30 · **Status:** Decided (2026-11-30: owner approved D-33 to D-39 in chat)
- **Context:** Master prompt: MAE, RMSE, WAPE overall and by zone volume bucket; baselines seasonal naive and historical mean per zone-hour.
- **Options considered:** (a) WAPE as the main metric (robust to the many zero hours; MAPE is undefined at 0); buckets by mean hourly demand in **train only**: busy = top 20% of zones, mid = next 30%, quiet = rest; baselines: seasonal naive = same hour last week; historical mean = mean per zone × weekday × hour over the fit period — chosen. (b) Buckets by fixed trip thresholds — would not adapt when data grows. (c) MAPE — divide-by-zero on quiet hours.
- **Decision:** (a). Local 2026-01..03: 52 busy, 78 mid, 130 quiet zones; busy zones hold 90% of test trips.
- **Factors:** (added 2026-12-05, Phase 7 audit) not written as a separate line when this was decided; the reasons are in Context and Options considered.
- **Trade-offs accepted:** WAPE is dominated by busy zones; that is why buckets are reported too.
- **Expected effect:** Every run writes model and baseline metrics per bucket to `nyc_taxi.ml.model_evaluation` and MLflow.
- **Actual measured effect:** (filled 2026-11-30, Databricks) Test WAPE all/busy/mid/quiet — historical mean 0.1932/0.1599/0.4188/0.8173; seasonal naive 0.2386/0.1975/0.5208/0.9871.
- **Evidence:** `src/nyc_taxi/training/metrics.py`, `src/nyc_taxi/training/baselines.py`, `tests/test_training.py` — (added 2026-11-30) `reports/metrics.csv` run_id `mlflow_92e534b2394044c29a018ed9a0e5d8f4`
- **Related:** D-07, D-09

## D-37: Model design
- **Date:** 2026-11-30 · **Status:** Decided (2026-11-30: owner approved D-33 to D-39 in chat). (2026-11-30) The part "the registered model alone outputs the correction" is superseded by D-40: the registered model now returns trips.
- **Context:** Local experiments on real 2026-01..03 data (build container, not Databricks). Validation WAPE (03-04..03-17); historical-mean baseline on validation = 0.1954:
  1. LightGBM on raw counts, 4-week lags only: best 0.2075 (poisson).
  2. + long-run slot/zone means: 0.2019 (poisson); 0.1983 (L1 objective).
  3. + weeks-of-history feature: 0.1957; blends with the slot mean: 0.1929–0.1954.
  4. 1-day horizon (D-33 option b): 0.1960.
  5. **Predict the correction to the long-run slot mean, L1 objective: 0.1885** (huber 0.1892, squared 0.1940).
  The test period was also evaluated after steps 1 and 2 (before the switch to validation-only choices), then once for the final design. All three looks are reported here.
- **Options considered:** (a) Correction model (target = trips − `base_slot_mean`, forecast = max(0, base + output)), candidates L1×{31, 63 leaves}, huber, squared; chosen on validation WAPE; native LightGBM Booster logged with `mlflow.lightgbm` (no pickle) — chosen. (b) Raw-count LightGBM — lost to the historical mean on validation. (c) Keep tuning — risks fitting the small test set.
- **Decision:** (a). Prediction must go through `nyc_taxi.training.model.predict` (adds the base); the registered model alone outputs the correction.
- **Factors:** Best validation result; the base carries the stable weekly pattern, trees learn deviations.
- **Trade-offs accepted:** Consumers of the registered model must add `base_slot_mean` (documented, done in our code).
- **Expected effect / local test result (2026-03-18..31, final design, not Databricks):** WAPE all 0.1949 vs historical mean **0.1932** vs seasonal naive 0.2386; busy 0.1645 vs **0.1599**; mid **0.4052** vs 0.4188; quiet **0.7394** vs 0.8173. **The model does not beat the historical mean overall or in busy zones on test**, although it did on validation (0.1885 vs 0.1954). It beats seasonal naive in every bucket.
- **Actual measured effect:** (filled 2026-11-30, Databricks) Chosen regression_l1, 63 leaves, 96 rounds, val WAPE 0.1887 (local had chosen 31 leaves). Test WAPE all 0.1977, busy 0.1678, mid 0.4041, quiet 0.7396 — beats seasonal naive everywhere and historical mean in mid/quiet; loses overall (+2.3% relative) and busy. Train task 99 s. Databricks differs slightly from the local preview (0.1949); Databricks numbers are the reported ones. (Databricks)
- **Evidence:** `src/nyc_taxi/training/model.py`, `src/jobs/train_model.py`, `tests/test_training.py::test_model_corrects_base_and_never_negative`, `::test_model_target_is_correction_to_base` — (added 2026-11-30) `reports/metrics.csv` run_id `mlflow_92e534b2394044c29a018ed9a0e5d8f4`
- **Related:** D-04, D-36, D-38

## D-38: Gate for the first champion
- **Date:** 2026-11-30 · **Status:** Decided (2026-11-30: owner approved D-33 to D-39 in chat)
- **Context:** Master prompt: the model must beat both baselines "or I want to know"; registry uses aliases.
- **Options considered:** (a) Register every trained version; set alias `champion` only if test WAPE beats both baselines overall **and** in the busy bucket — chosen. (b) Always set champion — would ship a model that loses to a lookup table. (c) Gate on overall WAPE only — would ignore busy zones, which hold 90% of trips.
- **Decision:** (a). With the local results in D-37, this gate would **fail**: the model would be registered without the champion alias. How to proceed is an open question for the owner (Phase 4 log).
- **Factors:** (added 2026-12-05, Phase 7 audit) not written as a separate line when this was decided; the reasons are in Context and Options considered.
- **Trade-offs accepted:** Phase 5 needs a champion; if the gate fails, a decision is needed first.
- **Expected effect:** Alias set only on a real win.
- **Actual measured effect:** (filled 2026-11-30, Databricks) Gate failed: beats_naive_all true, beats_mean_all false, beats_naive_busy true, beats_mean_busy false.
- **Evidence:** `src/jobs/train_model.py` (gate block) — (added 2026-11-30) `reports/metrics.csv` run_id `mlflow_92e534b2394044c29a018ed9a0e5d8f4`
- **Related:** D-09, D-36, D-37

## D-39: Install LightGBM from PyPI in the training task (replaces D-16)
- **Date:** 2026-11-30 · **Status:** Decided (2026-11-30: owner approved D-33 to D-39 in chat) · **Replaces:** D-16
- **Context:** D-16 chose the serverless ML base environment. Docs (2026-11-30): choosing a managed base environment for job tasks is Beta and done in the UI; the bundle job environment spec has only `environment_version` and `dependencies`. Phase 0 measured that PyPI is reachable from the workspace.
- **Options considered:** (a) Standard environment version 6 + `dependencies: [lightgbm==4.6.0]` in the bundle — chosen; all in code. (b) ML environment via the UI — not reproducible from the repo. (c) scikit-learn `HistGradientBoostingRegressor` — no install, but D-37 results were obtained with LightGBM.
- **Decision:** (a). mlflow-skinny 3.12.0 (in environment 6) logged and reloaded a LightGBM model locally (build container test).
- **Factors:** (added 2026-12-05, Phase 7 audit) not written as a separate line when this was decided; the reasons are in Context and Options considered.
- **Trade-offs accepted:** Install time on each run (not measured); depends on PyPI staying reachable.
- **Expected effect:** `import lightgbm` works in the `train_model` task.
- **Actual measured effect:** (filled 2026-11-30, Databricks) `lightgbm==4.6.0` installed from PyPI in the `ml` environment and trained successfully.
- **Evidence:** `resources/training_job.yml`; docs https://docs.databricks.com/aws/en/compute/serverless/dependencies , https://docs.databricks.com/aws/en/dev-tools/bundles/resources (job.environments.spec) — (added 2026-11-30) `reports/metrics.csv` run_id `mlflow_92e534b2394044c29a018ed9a0e5d8f4`
- **Related:** D-16, D-19

## D-40: Historical mean is the first champion; LightGBM is the challenger (option A)
- **Date:** 2026-11-30 · **Status:** Decided (2026-11-30: owner chose option A in chat) · **Replaces:** the registration part of D-37
- **Context:** Local test results (D-37): LightGBM beats seasonal naive everywhere and the historical mean in mid and quiet zones, but loses to the historical mean overall (0.1949 vs 0.1932 WAPE) and in busy zones (0.1645 vs 0.1599). The D-38 gate would fail, and Phase 5 needs a champion. Options put to the owner: (A) baseline champion, model challenger; (B) model champion anyway; (C) relax the gate to seasonal naive; (D) scale to 6 months first.
- **Options considered:** (A) — chosen by the owner. (B) worse where 90% of trips are. (C) lowers the bar after seeing the result. (D) kept as a later step (Phase 6 scale-up), not a way to make this gate pass.
- **Decision:** One registered model `nyc_taxi.ml.zone_demand_lgbm` holds both kinds of versions. Both are MLflow pyfunc "models from code" with the **same input** (`FEATURES` + `base_slot_mean`) and the **same output** (forecast trips), so aliases can move between them:
  - LightGBM version: native Booster file + code that adds `base_slot_mean` (`registry/lgbm_forecaster.py`).
  - Historical-mean version: zone × weekday × hour and zone means as Parquet (`registry/historical_mean_forecaster.py`), fitted on train+val, same fallback as the baseline.
  - Alias rule in `train_model`: gate passed → LightGBM `champion`; gate failed → LightGBM `challenger`, and if no `champion` exists, the historical mean is registered and becomes `champion`. Versions are tagged `model_type` and `test_wape_all`.
- **Factors:** Honest; makes Phase 5 meaningful (the challenger must beat a real incumbent on new data); one scoring code path for any champion.
- **Trade-offs accepted:** Two model code files must stay self-contained (no `nyc_taxi` import at load time); tests check both reproduce the in-code predictions after an MLflow round trip. The champion baseline is fixed at registration (fit on train+val); Phase 5 decides whether retraining refreshes it.
- **Expected effect:** First run: LightGBM version 1 = `challenger`, historical-mean version 2 = `champion`.
- **Actual measured effect:** (filled 2026-11-30, Databricks) Model `nyc_taxi.ml.zone_demand_lgbm`: version 3 (LightGBM) = `challenger`, version 4 (historical mean) = `champion`. Versions 1–2 come from the failed run 813100681746649 (its task output appeared twice, so most likely two attempts each registered a LightGBM version before failing; not verified).
- **Evidence:** `src/nyc_taxi/registry/`, `src/jobs/train_model.py` (step 4), `tests/test_registry.py::test_lgbm_roundtrip`, `::test_historical_mean_roundtrip` — (added 2026-11-30) `reports/metrics.csv` run_id `mlflow_92e534b2394044c29a018ed9a0e5d8f4`
- **Related:** D-09, D-37, D-38

## D-41: Replay mechanics
- **Date:** 2026-11-30 · **Status:** Decided (2026-12-02: owner approved D-41 to D-46 in chat)
- **Context:** D-17 holds 2026-04..06 in `replay/yellow`; each run must land exactly one month. Docs (2026-11-30): serverless jobs retry failed tasks automatically by default ("auto-optimization"); turning it off is shown only in the UI, and no bundle setting for it is documented. Phase 4 saw this: one failed run left two registry versions. A naive "move the next file" task could land two months if retried.
- **Options considered:** (a) A small Delta table `nyc_taxi.ml.replay_log` (month, status, file, timestamps). The land task: if a month is in status `landing` → resume it (land nothing new); else land the earliest month in `replay/`. It writes the log row **before** moving the file; the move copies to a temp name, checks size, renames, then deletes the source, and finishes a half-done move on retry. The last task sets `completed` — chosen. (b) Rely on job task values to pass the month — `dbutils.jobs.taskValues` internals are listed as unsupported on serverless environment 6, and state would not survive a re-run. (c) Disable retries — only possible in the UI, not in code.
- **Decision:** (a). Every downstream task reads state from tables, not from the previous task. `landing_inventory` runs again after landing, so the pipeline report's "bronze rows = landed rows" check includes the new month.
- **Factors:** (added 2026-12-05, Phase 7 audit) not written as a separate line when this was decided; the reasons are in Context and Options considered.
- **Trade-offs accepted:** One more table. If the land task is retried after the log insert but before the move, it resumes correctly; a crash between `completed` and the job end is harmless.
- **Expected effect:** 3 runs land 2026-04, -05, -06 once each; a 4th run stops with "Nothing left in replay/".
- **Actual measured effect:** (filled 2026-11-30, Databricks, run 1) Run 1 landed 2026-04 once; replay_log: landed 05:31:44Z, completed 05:37:00Z (≈5.3 min land→complete). (added 2026-12-01, run 2) Run 2 landed 2026-05 once (landed 05:10:14Z, completed 05:18:30Z, ≈8.3 min). (added 2026-12-02, run 3) Run 3 landed 2026-06 once (05:23:29Z → 05:30:10Z, ≈6.7 min). All 3 held-back months replayed exactly once; replay/ is now empty.
- **Evidence:** `src/nyc_taxi/replay.py`, `src/jobs/replay_land.py`, `tests/test_replay.py`; docs https://docs.databricks.com/aws/en/jobs/run-serverless-jobs (retry section) — (added 2026-11-30) `reports/metrics.csv` run_id `replay_2026-04` — (added 2026-12-01) `reports/metrics.csv` run_id `replay_2026-05` — (added 2026-12-02) `reports/metrics.csv` run_id `replay_2026-06`
- **Related:** D-08, D-17, D-25

## D-42: Fair monthly comparison (answers the open question from Phase 4)
- **Date:** 2026-11-30 · **Status:** Decided (2026-12-02: owner approved D-41 to D-46 in chat)
- **Context:** If the champion stays frozen while the challenger retrains on newer data, every comparison favours the challenger.
- **Options considered:** (a) Each run trains **both** methods on all months before the new month (LightGBM: candidate choice on the last 14 days of history, refit on all history; historical mean: refit on the same history), forecasts the whole new month, and also scores the deployed champion as-is for information. The method that wins under D-43 is then refit on all months including the new one and registered for scoring — chosen. (b) Frozen champion vs fresh challenger — biased toward the challenger. (c) Compare on validation days only — 14 days, noisier than a full month.
- **Decision:** (a). Evaluation rows go to `ml.model_evaluation` with `split = eval_<month>` for `lightgbm`, `historical_mean`, `seasonal_naive`, `champion_deployed`.
- **Factors:** (added 2026-12-05, Phase 7 audit) not written as a separate line when this was decided; the reasons are in Context and Options considered.
- **Trade-offs accepted:** Two fits per run (cost measured per run). The registered model is trained on one more month than the one evaluated.
- **Expected effect:** Local simulation of 2026-04 (build container, not Databricks): LightGBM (huber, 31 leaves, 201 rounds) WAPE all 0.1849 / busy 0.1557 / mid 0.3987 / quiet 0.8420; historical mean 0.1929 / 0.1614 / 0.4282 / 0.8766; seasonal naive 0.2133 / 0.1773 / 0.4857 / 0.9851.
- **Actual measured effect:** (filled 2026-11-30, Databricks, run 1) On 2026-04 the frozen champion (historical mean v4) scored WAPE 0.1988; the same method refit on the same history as LightGBM scored 0.1929 — a frozen champion would have made the comparison 3.0% easier for the challenger. (added 2026-12-01, run 2) 2026-05: deployed champion v5 (LightGBM, trained through 2026-04-30) WAPE 0.2011 vs the run-2 backtest LightGBM trained on the same months 0.1950 — a 3.1% gap from candidate choice / rounds alone. (added 2026-12-02, run 3) 2026-06: deployed champion v6 (LightGBM, trained through 2026-05-31, i.e. the same history) WAPE 0.2028 vs the run-3 backtest LightGBM 0.2117: same data, 4.4% apart. Since run 1, the deployed champion is always trained on exactly the months before the evaluated month, so it is a fair comparator — see D-46.
- **Evidence:** `src/nyc_taxi/training/workflow.py::backtest_month`, `src/jobs/retrain_evaluate.py`, `tests/test_training.py::test_backtest_month_trains_only_on_history` — (added 2026-11-30) `reports/metrics.csv` run_id `replay_2026-04` — (added 2026-12-01) `reports/metrics.csv` run_id `replay_2026-05` — (added 2026-12-02) `reports/metrics.csv` run_id `replay_2026-06`
- **Related:** D-40, D-43

## D-43: Promotion gate (sets X and Y of D-09)
- **Date:** 2026-11-30 · **Status:** Decided (2026-12-02: owner approved D-41 to D-46 in chat). (2026-12-02) The rule "reference = refreshed historical mean only" is superseded by D-46; the 2% / 1% thresholds stay.
- **Context:** D-09 left X and Y "to be set from observed run-to-run noise". Observed: the same Phase 4 setup gave test WAPE 0.1949 locally and 0.1977 on Databricks (1.4% relative). The reference is the historical mean refit on the same history (D-42), so the gate measures the model, not data freshness. X and Y were set in code before the April simulation was run.
- **Options considered:** (a) Promote LightGBM to `champion` only if overall WAPE gain ≥ 2% relative (above the 1.4% noise) **and** busy-bucket WAPE is at most 1% relative worse; otherwise register the refreshed historical mean as `champion` and LightGBM as `challenger` — chosen. (b) Any improvement — noise alone could flip the champion. (c) 5% gain — would likely never promote at this data size.
- **Decision:** (a). `config.MIN_WAPE_GAIN = 0.02`, `config.MAX_BUSY_REGRESSION = 0.01`. The historical mean is the reference every month, so a LightGBM champion that stops beating it is replaced.
- **Factors:** (added 2026-12-05, Phase 7 audit) not written as a separate line when this was decided; the reasons are in Context and Options considered.
- **Trade-offs accepted:** Thresholds come from one noise observation; revisit after the 3 replay runs (new entry if changed).
- **Expected effect:** Local April simulation: gain 4.1%, busy −3.5% → promote. Not yet on Databricks.
- **Actual measured effect:** (filled 2026-11-30, Databricks, run 1) 2026-04: LightGBM 0.1850 vs refreshed historical mean 0.1929 → gain 4.1%; busy 0.1557 vs 0.1614 → −3.5% (computed from 4-dp values). Gate passes → LightGBM promoted (alias not yet confirmed from the registry). (added 2026-12-01, run 2) Run 1 promotion confirmed: `gold.demand_predictions` for 2026-05-01..07 came from version 5 (`lightgbm_correction`). 2026-05: LightGBM 0.1950 vs refreshed historical mean 0.2075 → gain 6.0%; busy 0.1681 vs 0.1779 → −5.5% → promoted again (version 6 scored 2026-06-01..07). **Noise finding:** two LightGBM models trained on the same months differed by 3.1% (D-42), above the 1.4% used to set the 2% threshold; both promotions so far were ≥ 4.1%, so no wrong decision yet. Threshold to be revisited after run 3. (added 2026-12-02, run 3) 2026-06: LightGBM 0.2117 vs refreshed historical mean 0.2181 → gain 2.9% (≥ 2%); busy 0.1727 vs 0.1762 → −2.0% → **promoted**, although the deployed champion it replaced scored better on the same month (0.2028). The gate as written can promote a worse model; proposal D-46.
- **Evidence:** `src/nyc_taxi/training/gate.py`, `tests/test_replay.py::test_gate_promotes_only_clear_wins` — (added 2026-11-30) `reports/metrics.csv` run_id `replay_2026-04` — (added 2026-12-01) `reports/metrics.csv` run_id `replay_2026-05` — (added 2026-12-02) `reports/metrics.csv` run_id `replay_2026-06`
- **Related:** D-09, D-42

## D-44: Batch scoring
- **Date:** 2026-11-30 · **Status:** Decided (2026-12-02: owner approved D-41 to D-46 in chat)
- **Context:** Master prompt: batch-score the next period with the champion into `gold.demand_predictions`; no serving endpoints on Free Edition for this (D-01).
- **Options considered:** (a) Forecast the 168 hours after the last landed day (the 7-day horizon, D-33) for every zone, by adding future rows with `trip_count` NULL to the grid so window features use only real history; load `models:/nyc_taxi.ml.zone_demand_lgbm@champion` as pyfunc; write `forecast_origin, pickup_hour, pu_location_id, predicted_trips, model_version, model_type, scored_at`; delete rows with the same `forecast_origin` first (safe retry); then mark the month `completed` — chosen. (b) Score the whole next month — would need features newer than 7 days (leakage). (c) Serving endpoint — not needed for batch, limited on Free Edition.
- **Decision:** (a). Each forecast week is the first week of the next replay month, so the next run brings its actuals (monitoring, Phase 6).
- **Factors:** (added 2026-12-05, Phase 7 audit) not written as a separate line when this was decided; the reasons are in Context and Options considered.
- **Trade-offs accepted:** The table is written by a job, not the pipeline; a pipeline full refresh does not touch it.
- **Expected effect:** 260 zones × 168 h = 43,680 rows per run (local check: 43,680 rows, no missing base or lag).
- **Actual measured effect:** not measured yet (added 2026-12-01, run 2) Run 1: 43,680 rows, 2026-05-01 00:00–05-07 23:00, model v5, Σ predicted 857,997 trips. Run 2: 43,680 rows, 2026-06-01–06-07, model v6, Σ 869,918. (added 2026-12-02, run 3) Forward check: v5's forecast for 2026-05-01..07 (made before May was landed) vs actuals: WAPE 0.1671; predicted 857,997 vs actual 892,351 trips (−3.9%).
- **Evidence:** `src/jobs/batch_score.py`, `src/nyc_taxi/features/build.py::with_future_hours`, `tests/test_features.py::test_future_rows_are_null_and_get_week_old_lags` — (added 2026-12-01) `reports/metrics.csv` run_id `replay_2026-05` — (added 2026-12-02) `reports/metrics.csv` run_id `forward_forecast_v5`
- **Related:** D-33, D-40

## D-45: The replay job
- **Date:** 2026-11-30 · **Status:** Decided (2026-12-02: owner approved D-41 to D-46 in chat)
- **Context:** Master prompt: land → pipeline → retrain → evaluate/promote → score, schedule paused by default. Free Edition: max 5 concurrent tasks, one pipeline.
- **Options considered:** (a) One job `replay_retrain` with 7 tasks in a strict chain: `land_next_month` → `landing_inventory` → `pipeline_update` (pipeline task, `max_retries: 1`, 60 s apart, for the 2026-06 schema change, D-29) → `pipeline_report` (stops the job if checks fail) → `build_features` → `retrain_evaluate` → `batch_score`; quartz schedule 06:00 on the 1st (America/New_York), `pause_status: PAUSED`; `max_concurrent_runs: 1` — chosen. (b) Separate jobs per step — more to trigger by hand; no single run to show. (c) Unpaused schedule — would spend quota without asking.
- **Decision:** (a). Demo runs: `databricks bundle run replay_retrain`, one month per run, owner decides each run.
- **Factors:** (added 2026-12-05, Phase 7 audit) not written as a separate line when this was decided; the reasons are in Context and Options considered.
- **Trade-offs accepted:** A failed task stops the chain; re-running is safe (D-41). `max_retries` on the pipeline task is a Jobs API field not listed in the bundle docs page I read; `bundle validate` will reject it if unsupported.
- **Expected effect:** Each run takes the next month from replay to scored forecasts.
- **Actual measured effect:** (filled 2026-11-30, Databricks, run 1) Run 1 completed all 7 tasks (validate accepted `max_retries` on the pipeline task). (added 2026-12-01, run 2) Run 2 completed all 7 tasks. (added 2026-12-02, run 3) Run 3 completed all 7 tasks with the schema change in the input.
- **Evidence:** `resources/replay_job.yml`, `tests/test_config.py::test_replay_job_is_paused_and_ordered` — (added 2026-11-30) `reports/metrics.csv` run_id `replay_2026-04` — (added 2026-12-01) `reports/metrics.csv` run_id `replay_2026-05` — (added 2026-12-02) `reports/metrics.csv` run_id `replay_2026-06`
- **Related:** D-22, D-29, D-41

## D-46: Challenger must also beat the deployed champion
- **Date:** 2026-12-02 · **Status:** Decided (2026-12-02: owner approved D-41 to D-46 in chat) · **Would replace:** the "reference = refreshed historical mean only" part of D-43
- **Context:** Replay runs 1–3 (Databricks). After run 1, the deployed champion is always refit on all months up to the previous one, i.e. on exactly the same history as the new challenger, so comparing them on the new month is fair. Two LightGBM fits on the same months differed by 3.1% (May) and 4.4% (June) — candidate choice and rounds alone. In June the challenger (0.2117) beat the refreshed historical mean by 2.9% and was promoted, while the deployed champion it replaced scored 0.2028 on the same month.
- **Options considered:**
  - (a) Promote only if the challenger passes D-43 against the refreshed historical mean **and** is at least as good as the deployed champion overall and in the busy bucket on the new month — proposed. Applied to runs 1–3: April promote (same), May promote (same: +3.0% vs deployed), June **keep v6** (−4.4% vs deployed).
  - (b) Raise X from 2% to ~5% — still compares against the wrong opponent; would also have blocked May (+6.0% passes, but borderline months would flip on noise).
  - (c) Reduce noise first (fixed hyperparameters or averaging several seeds) — worth doing too, but it does not stop a downgrade by itself.
- **Decision:** (a), approved 2026-12-02. Implemented as `gate.champion_decision`: promote the challenger if it passes D-43 vs the refreshed mean **and** is at least as good as the deployed champion (overall and busy); else keep the deployed champion if it is at least as good as the refreshed mean; else the refreshed mean becomes champion. Correction of the live state: `champion` alias back to version 6 and the 2026-07-01..07 forecasts re-scored with it (owner steps).
- **Factors:** Never replace a model with one that did worse on the same month; uses data the job already computes (`champion_deployed`).
- **Trade-offs accepted:** Champion changes less often; when the deployed champion is a stale historical mean (first run only), the comparison favours the challenger — acceptable once.
- **Expected effect:** June decision flips to "keep"; April and May unchanged.
- **Actual measured effect:** (filled 2026-12-02) Rule applied to the 3 real months: promote, promote, keep (test). Live state corrected by the owner: `champion` → v6, `challenger` → v7; `--only batch_score` re-scored 2026-07-01..07 with v6. `gold.demand_predictions` now: v5 = 2026-05-01..07 (43,680 rows), v6 = 2026-06-01..07 + 2026-07-01..07 (87,360 rows); no v7 rows. The new rule has not yet decided a fresh month on Databricks (no held-back months left). (added 2026-12-02, live) **First live decision (2026-07, D-48 step 1):** LightGBM 0.2335 vs refreshed historical mean 0.2652 (+12.0%; busy −7.0%) and vs deployed v6 0.2562 (+8.9%; busy +6.5% better) → `promote_challenger`; v8 = champion; scored 2026-08-01..07 (43,680 rows, Σ 805,784).
- **Evidence:** `src/nyc_taxi/training/gate.py::champion_decision`, `src/jobs/retrain_evaluate.py`, `tests/test_replay.py::test_champion_decision_on_the_real_replay_months`; `ml.model_evaluation` splits `eval_2026-04/05/06` (`reports/metrics.csv` run_ids `replay_2026-04/05/06`) — (added 2026-12-02) `reports/metrics.csv` run_id `replay_2026-07`, `pipeline_update_319a9e5a`, `replay_2026-08`, `replay_2026-09`, `billing_by_resource_2026-12-03`, `billing_by_resource_2026-12-04`, `billing_day_2026-12-02`, `billing_by_resource_2026-12-02`
- **Related:** D-42, D-43

## D-47: Monitoring dashboard
- **Date:** 2026-12-02 · **Status:** Decided (2026-12-03: owner approved D-47, D-48, D-49 in chat)
- **Context:** Master prompt: an AI/BI dashboard (or SQL queries) on predictions vs actuals and error by month, so drift after each replayed month is visible. Bundles deploy dashboards from a `.lvdash.json` file plus a `warehouse_id` (docs, dashboards resource); the JSON format is not documented on that page, so it is copied from Databricks' bundle example (`databricks/bundle-examples`, `knowledge_base/dashboard_nyc_taxi`).
- **Options considered:**
  - (a) Six SQL files in `src/dashboards/sql/` (eval by month, champion history, forecast weeks, forecast vs actual per day, demand by zone tier indexed to the first month, quarantine rate by month); `scripts/build_dashboard.py` assembles them into `src/dashboards/nyc_taxi_monitoring.lvdash.json` (1 page: intro note, 5 tables, 3 charts); bundle resource `resources/dashboard.yml`; warehouse found by name with a `lookup` variable; CI fails if the JSON is out of date; every query is run in tests on local Spark tables with the same names and columns, and every widget field is checked against the query's real output columns — chosen.
  - (b) Build the dashboard by hand in the UI and export it with `bundle generate` — works, but the SQL would live only inside a large JSON blob, untested.
  - (c) SQL queries only, no dashboard — meets the minimum of the prompt but nothing visual for a reviewer.
- **Decision:** (a). The intro text states the June champion correction (D-46) and the unexplained June drop.
- **Factors:** Readable, tested SQL; the dashboard is part of `bundle deploy`.
- **Trade-offs accepted:** Hand-written dashboard JSON can be rejected or render differently than intended on Databricks (not testable locally); the warehouse name "Serverless Starter Warehouse" is assumed from the UI. Tier boundaries use the first 3 landed months, so they move if older months are added (D-48).
- **Expected effect:** `bundle deploy` creates the dashboard; all widgets show data.
- **Actual measured effect:** (filled 2026-12-02, first deploy) Dashboard deployed with the warehouse lookup. The 3 charts rendered with real data (tier chart shows June: quiet ≈ 45, mid ≈ 80, busy ≈ 107 vs first month = 100). All 4 tables showed "Invalid widget definition is imported" (missing `invisibleColumns`, `itemsPerPage`, `paginationSize`, `withRowNumber` vs the example). The WAPE bar chart stacked the models (meaningless sums) and the daily line connected May 7 to Jun 1 across weeks with no forecast. Fixed: table keys added, WAPE → line chart, daily → scatter, months as dates; test added. (added 2026-12-03, second deploy, owner screenshots) All tables now render with data; WAPE chart is a line per model; daily chart shows separate forecast weeks with no bridging line. Found: the forecast weeks table came back unsorted (07, 05, 06, 08) because the table queries had no `ORDER BY`; fixed in `forecast_weeks.sql`, `champion_history.sql`, `quality_by_month.sql` plus a test; redeploy not checked. The dashboard also surfaced a real result: v6's forward forecast for 2026-07-01..07 was 860,481 trips vs 667,435 actual (WAPE 0.4062, bias +28.9%), the worst forecast week so far (see execution log, Phase 6).
- **Evidence:** `src/dashboards/sql/*.sql`, `scripts/build_dashboard.py`, `resources/dashboard.yml`, `tests/test_dashboard_sql.py` (7 tests) — (added 2026-12-03) `test_table_queries_come_back_sorted`; `reports/metrics.csv` run_id `forward_forecast_v6_2026-07`, CI step "Dashboard JSON is up to date"; docs https://docs.databricks.com/aws/en/dev-tools/bundles/resources (dashboards), https://docs.databricks.com/aws/en/dev-tools/bundles/variables (lookup)
- **Related:** D-36, D-44, D-46

## D-48: Scale-up path
- **Date:** 2026-12-02 · **Status:** Decided (2026-12-03: owner approved D-47, D-48, D-49 in chat); this covers step 1 (already run) and step 2 · **Replaces:** the scale-up part of D-24 ("extend history backwards, replay window fixed")
- **Context:** D-05: start small, scale one step at a time with approval, report only rows processed. Now landed: 2026-01..06 (6 months, 22,381,388 silver rows); the replay folder is empty, so D-46 has not yet decided a fresh month on Databricks. Measured cost so far (no quota stop seen): first full pipeline update 107 s; training job task 99 s; replay runs 5.3–8.3 min land→complete. (added 2026-12-01) `system.billing.usage` **is readable on Free Edition**. Use 2026-11-28..12-01: jobs serverless 12.91 DBU, serverless SQL 5.42 DBU, storage 1.89 DSU, all-purpose 0.17 DBU, real-time inference 0.10 DBU (no serving endpoint was created by this project; unexplained). By resource: pipeline 6.26 DBU (all updates), `replay_retrain` 3.21 (3 runs + 1 re-score), `train_model` 1.33 (3 attempts), `pipeline_report` 1.08, others 0.40. Estimate (derived, not measured per run): ≈2 DBU per replay month including its pipeline update. No quota stop seen at ~20 DBU over 4 days; the daily limit is not published. Source footers (`reports/tlc_source_footers.csv`): 2025-10..12 = 12,915,149 rows; 2025-07..09 = 11,724,069 rows; 2026-07..09 = 10,742,869 rows.
- **Options considered:**
  - (a) Two approved steps. **Step 1:** land 2025-10..12 (history becomes 9 months) and put 2026-07 into `replay/`; one replay run (D-46 decides a fresh month with 9 months of history). **Step 2 (only if step 1's runtime and quota are fine):** land 2025-07..09 (12 months) and put 2026-08..09 into `replay/`; two replay runs — proposed.
  - (b) Jump straight to 12 months — larger single quota risk; the master prompt asks for one step at a time.
  - (c) Only add older history (D-24's original plan) — no fresh month for D-46 to decide.
- **Decision:** (a). (2026-12-03) Owner approved; step 2 runs after the D-49 pipeline update.
- **Factors:** Each step measures cost before the next; new replay months test D-46 for real.
- **Trade-offs accepted:** The feature table loaded into pandas grows from ~1.13M rows (6 months: 181 days × 24 h × 260 zones) to ~2.85M (15 months, 2025-07..2026-09); serverless driver memory is not documented, so step 1 is also a memory check. 2025-11-02 has the DST fall-back hour: two local 01:00 hours merge into one (D-34), so that hour's demand doubles — one hour, documented, not fixed. Dashboard tiers move to the new first 3 months.
- **Expected effect:** step 1 adds ~12.9M source rows; step 2 ~11.7M more.
- **Actual measured effect:** (filled 2026-12-02) **Step 1 run by the owner** (Oct–Dec 2025 landed, 2026-07 replayed; explicit approval in chat still pending). Training history 2025-10-01..2026-06-30; eval rows 193,440 (260 zones × 744 h); retrain task 140 s, scoring 30 s; no memory failure with ≈1.9M feature rows. LightGBM WAPE all 0.2335 / busy 0.2097 / mid 0.4548 / quiet 0.9821 — its lead over the refreshed mean (+12.0%) is the largest of the 4 replayed months. Pipeline row counts for the new months and the DBU cost of this step: not yet captured. (added 2026-12-02) Pipeline report after step 1: ok; bronze 39,281,788 = 22,836,530 previous + 12,915,149 (2025-10..12) + 3,530,109 (2026-07), exact; silver 37,785,212; quarantine 1,496,576 (3.81%). The 4 new months quarantined ≈1,041,434 of 16,445,258 rows (6.3%) vs 2.0% for 2026-01..06 — **unexplained, under investigation**. DST fall-back: 2025-11-02 01:00 has 8,270 trips vs 5,580 on 2025-10-26 01:00 (+48%), consistent with two real hours merged into one row. Step cost: billing rows for 2026-12-02 not complete yet (0.38 DBU shown hours after the run). (added 2026-12-03) Daily DBU totals (all SKUs, queried 2026-12-03): 2026-12-01 5.64, 2026-12-02 **6.28** (the step-1 day). This is a whole-day total: it also includes dashboard queries on the SQL warehouse and any other runs that day, so it is an upper bound for step 1, not its exact cost. No quota stop at 6.28 DBU in one day. (added 2026-12-03) Split of 2026-12-02: SQL warehouse 3.39, one job (id 820602684737503, name not confirmed, likely `replay_retrain`) 1.95, pipeline (id fca676af…) 0.70, other jobs-serverless rows with no id 0.24. So step 1's job + pipeline compute ≈ **2.65 DBU**; the SQL warehouse (dashboard and manual queries) cost more than the step itself.
(added 2026-12-04) **Step 2, pipeline report ok** (update 319a9e5a, 202.8 s): bronze 58,218,617 = previous 39,281,788 + 2025-07..09 11,724,069 + 2026-08 3,336,716 + 2026-09 3,876,044 (exact; both 3-month sums equal the source footers); silver 56,841,028; quarantine 1,377,589 (2.37%); 457 days, every zone-hour has a borough. First duplicates seen: 8 rows with the reason (1 as primary). **2026-09 is already in bronze**, so it was landed before this report, although step 2 planned it for a second run on a separate day; how it got there is not confirmed yet. Inventory failure before this (2026-12-03): the local manifest no longer listed the older months, so all of them showed size/SHA-256 mismatch; fixed by re-downloading (skips existing) and re-uploading the manifest. Retrain results for 2026-08/09 and step-2 cost: not captured yet.
(added 2026-12-04) **Step 2 replay results** (WAPE, all zones; history grows from 13 to 14 months). **2026-08:** LightGBM 0.2124, deployed v8 0.2229, refreshed mean 0.2829, seasonal naive 0.2333 → champion recorded v9 (the new LightGBM promoted; busy-bucket values not captured). **2026-09:** LightGBM 0.2653, deployed v9 0.2632, refreshed mean **0.2250**, seasonal naive 0.2592 → champion recorded v11: LightGBM failed the check against the mean, and the deployed model was worse than the mean, so the refreshed historical mean became champion (D-46 rule 3). Version mapping v10 = LightGBM challenger, v11 = historical mean is inferred from the numbering, not confirmed. (confirmed 2026-12-04: alias `champion` → version 11 via `databricks model-versions get-by-alias`; `gold.demand_predictions` forecast 2026-10-01..07 written by v11 `historical_mean`, 43,680 rows.) First month since Phase 4 where the simple mean wins; cause not tested (one guess: the lag features carry August's summer low into September). Runs: 2026-12-03 17:34–18:09Z (35 min, includes the first pipeline pass over 2025-07..09) and 2026-12-04 03:46–04:07Z (21 min): two runs about 10 hours apart, which answers the 2026-09 question above. No memory failure with ≈2.6M feature rows. Step-2 cost: not captured yet.
(added 2026-12-04) Billing for UTC day 2026-12-03: SQL warehouse 2.86, pipeline 2.67, job 820602684737503 2.19, job 766159197209305 0.53, other 0.21 = 8.46 DBU, highest day so far, no quota stop. That UTC day holds the D-49 pipeline update and report, the failed step-2 run (3 inventory retries) and the August run with its pipeline pass over 2025-07..09; the September run is on 2026-12-04 and not billed yet. So the step-2 total is not known yet.
(added 2026-12-05) Billing UTC 2026-12-04: job 820602684737503 1.76, SQL warehouse 1.44, pipeline 0.92, job 766159197209305 0.58 = 4.70 DBU. The September replay alone (job + pipeline) ≈ **2.68 DBU**, about the same as July in step 1 (2.65), so one replay month costs ≈2.7 DBU with 13–15 months of history. Step 2's August part cannot be separated from the D-49 work on 2026-12-03. Highest day 8.46 DBU, no quota stop in 8 days of use. The report job (if 766159197209305 is `pipeline_report`) costs ≈0.55 DBU per run, about as much as the pipeline update itself.
- **Evidence:** `reports/tlc_source_footers.csv`, `reports/metrics.csv` runtimes — (added 2026-12-02) `reports/metrics.csv` run_id `replay_2026-07`
- **Related:** D-05, D-24, D-46

## D-49: Negative amounts — quarantine reversals, keep trips
- **Date:** 2026-12-02 · **Status:** Decided (2026-12-03: owner approved D-47, D-48, D-49 in chat) · **Replaces:** the `non_negative_amounts` quarantine rule of D-27
- **Context:** After D-48 step 1, the new months quarantined ~6.3% of rows vs ~2.0% before. Local check of the real files with the project's own rules (build container): 2025-11 quarantined 11.1%, almost all from `non_negative_amounts` (395,587 rows). Negative fare or total rows per month: 2025-10 321,716 (7.3%), 2025-11 395,587 (9.5%), 2025-12 48,887 (1.1%), 2026-01 40,002 (1.1%) — all vendor 2. In 2025-12 and 2026-01 most negative rows have an exact positive "twin" (same pickup/dropoff time, zones, |fare|): 43,230 of 48,887 and 35,171 of 40,002, i.e. reversals. In 2025-10/11 the extra rows are payment type 0 (253,276 and 346,979; ~35 in other months), mostly without a twin (61,076 and 43,118 twins only), concentrated 2025-10-23..11-15, and mostly with negative fare but positive total. They behave like real trips with an odd fare record. The official meaning of payment type 0 could not be checked: the TLC data dictionary on www.nyc.gov returned HTTP 403 to an automated request.
- **Options considered:**
  - (a) Quarantine a negative-fare row only when a positive twin exists (`refund_reversal`); keep other negative-amount rows in silver with a warn rule; compute gold fare averages over non-negative fares only — proposed.
  - (b) Keep D-27 as is and document the gap — silver/gold undercount Oct–Nov 2025 trips by ~7–9% and the model trains on that.
  - (c) Keep all negative rows — reversals would double-count cancelled trips.
- **Decision:** (a). (2026-12-03) Owner approved.
- **Factors:** demand counts should not depend on how a fare was recorded; reversals are still removed.
- **Trade-offs accepted:** the twin match needs a self-join in `flag_trips` (more compute on each update; to be measured). The positive original of a reversal stays in silver (D-27 limitation unchanged). Meaning of payment type 0 unverified.
- **Expected effect (local estimate):** trips returned to silver ≈ 260,600 (2025-10), 352,500 (2025-11), 5,700 (2025-12), 4,800 (2026-01); quarantine rate in Oct–Nov drops from ~7–11% to ~2–3%.
- **Actual measured effect:** not measured yet. (added 2026-12-03) Implemented: `refund_reversal` = negative fare and a row with a positive fare in the same window (pickup_ts, dropoff_ts, pu_location_id, do_location_id, |fare_amount|); a window over the flagged rows, not a self-join. `non_negative_amounts` is now a warn rule. Gold `avg_fare` ignores negative fares; `total_amount_sum` still includes negative totals. Databricks rows returned and extra runtime: not measured yet (needs a pipeline update). (added 2026-12-03, pipeline update 5783e7cb, report ok) bronze 39,281,788 = silver **38,423,741** + quarantine **858,047** (2.18%, was 1,496,576 / 3.81%). Silver gained **638,529** rows, exactly the number of silver rows now failing the `non_negative_amounts` warn rule (local estimate for 2025-10..2026-01 alone: ≈623,600). `refund_reversal` is the primary reason for 273,763 rows (any reason: 274,756). Quarantine rate is back to the level of the first 3 months (2.17%, D-27). Update took 159.5 s with no new files (all materialized views recomputed); the window's own extra cost cannot be separated from that and is not measured.
- **Evidence:** (added 2026-12-03) `src/nyc_taxi/transforms/trips.py` (`REFUND_REASON`, `flag_trips`), `src/nyc_taxi/transforms/gold.py` (`_avg_fare`), `tests/test_transforms.py::test_refund_reversal_needs_a_matching_positive_trip`, `::test_gold_fare_averages_skip_negative_fares`; `reports/metrics.csv` run_id `pipeline_update_5783e7cb`; local analysis scripts on the real TLC files (results in `docs/execution.md` Phase 6 log); pipeline report after D-48 step 1
- **Related:** D-27, D-48

## D-50: Holiday feature — observed day off and holiday proximity
- **Date:** 2026-12-03 · **Status:** Proposed · **Would replace:** the holiday definition in D-34 (`is_holiday` = federal holiday on its calendar date only)
- **Context:** v6's forward forecast for 2026-07-01..07 was 860,481 trips vs 667,435 actual (WAPE 0.4062, bias +28.9%), the worst forecast week so far (`reports/metrics.csv` run_id `forward_forecast_v6_2026-07`). July 4, 2026 is a Saturday; the federal day off is Friday July 3. `features/calendar.py` flags only the calendar date (its docstring says "no observed-day shifts"), so July 3 looks like a normal Friday to the model. Checked in the code: in the 15 months this project can hold (2025-07..2026-09) only **one** day changes under an observed-day rule (2026-07-03; 2025-07-04 is a Friday, the other fixed-date holidays fall on weekdays). The daily chart also shows over-forecasts on Jul 1–2, before the holiday, which a holiday flag alone cannot explain.
- **Options considered:**
  - (a) Observed-day rule only: also set `is_holiday = 1` on the Friday before a Saturday holiday and the Monday after a Sunday one — correct but changes one day in our data, so its effect on the July miss is small.
  - (b) (a) plus a proximity feature `days_to_holiday` (signed days to the nearest holiday, capped at ±7, 0 on the day) so the model can learn the days around a holiday (pre-July-4 week, Christmas to New Year) — proposed.
  - (c) Leave D-34 as is and document the July miss — no work, but the known gap stays in a stated feature.
- **Decision:** pending owner approval. (2026-12-05) Owner kept this Proposed: not built in this project; listed as future work. The Labor Day week (over-corrected) suggests more holiday flags alone may not help; a same-week-last-year feature needs more history.
- **Factors:** fixes a known gap in a stated feature; (b) addresses the days around a holiday, where most of the July error sits; both are leak-free (the calendar is known in advance).
- **Trade-offs accepted:** few examples to learn from — 9–12 months of history hold 9–11 holidays, each once; the proximity feature may add noise. Feature list grows from 15 to 16 columns, so the feature table and every model version after it change (older versions stay as history). Summer seasonality (July is lower than June) is not addressed; with only one July in history it cannot be learned from the data yet.
- **Expected effect:** smaller over-forecast on the days around holidays. Not measurable on the next replay months: Aug 1–7 has no holiday and Sep 1–7 has Labor Day (a Monday, no observed shift). A fair test is a re-run of the July backtest with the new features vs the recorded LightGBM July WAPE 0.2335 (one extra retrain, ≈2 DBU, estimate).
- **Actual measured effect:** not measured yet
- **Evidence:** `src/nyc_taxi/features/calendar.py` (`us_federal_holidays`), dashboard Forecast weeks table (2026-12-03), `reports/metrics.csv` run_id `forward_forecast_v6_2026-07`
- **Related:** D-34, D-36, D-46

## D-51: What the README claims
- **Date:** 2026-12-05 · **Status:** Decided (2026-12-05: owner approved D-51 in chat)
- **Context:** Phase 7 writes the README for reviewers (ML/AI engineer and data scientist roles). The project rule is "no fake numbers"; several useful figures are sums of measured rows (cost per replay month, highest day) or come from the dashboard.
- **Options considered:**
  - (a) Every number in the README has a row in `reports/metrics.csv`; numbers that are sums or rounding of rows say so; a "What does not work well" section lists the July 4 miss, the September loss, the unexplained June drop, quiet-zone error and unverified items — proposed.
  - (b) Results only, no limits section — reads better but hides the September loss and the June drop, which a reviewer would find in the dashboard anyway.
  - (c) No numbers, link to the docs only — safe but gives a reviewer nothing to check quickly.
- **Decision:** (a). (2026-12-05) Owner approved.
- **Factors:** the README is the first thing a reviewer reads; checkable numbers and stated limits make the project credible.
- **Trade-offs accepted:** the README shows weaknesses up front; numbers will go stale if more months are replayed (update with each new run).
- **Expected effect:** a script check finds no README number without a metrics row except the named sums and roundings.
- **Actual measured effect:** (2026-12-05) check run in Phase 7: all README numbers found in `reports/metrics.csv` except 2.7 / 8.46 (sums, named in the text), 0.16 / 0.76 / 2.07 (rounded range ends) and 0.5% / 7.1% / 28.9% (biases rounded from 0.0046 / −0.0706 / 0.2885).
- **Evidence:** `README.md`, `reports/metrics.csv`
- **Related:** D-05, D-47, D-48
