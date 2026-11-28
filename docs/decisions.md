# Decision log

Rules: see `CLAUDE.md`. `Decided` = approved by the owner in chat. `Proposed` = waiting
for approval. Old entries are never deleted; replaced ones are marked `Superseded by D-xx`.

| ID | date | status | decision | related decisions |
|----|------|--------|----------|-------------------|
| D-01 | 2026-11-28 | Decided | Use real NYC TLC trip data, not simulated data | D-02 |
| D-02 | 2026-11-28 | Decided | Medallion architecture on Delta Lake with Spark SQL | D-01, D-06 |
| D-03 | 2026-11-28 | Decided | Azure for Students ($100 credit, no card) as the cloud | D-04, D-05 |
| D-04 | 2026-11-28 | Decided | $100 credit is a hard wall; plan for at most $60 | D-03, D-05 |
| D-05 | 2026-11-28 | Proposed | Develop/test locally, then scale on cloud with a scale ladder | D-03, D-04 |
| D-06 | 2026-11-28 | Proposed | Open-source Delta Lake + Spark, portable across Azure services | D-02, D-09 |
| D-07 | 2026-11-28 | Proposed | Partition by `year_month`, not by day | D-02 |
| D-08 | 2026-11-28 | Proposed | Structured Streaming with `trigger(availableNow=True)` for incremental runs | D-02 |
| D-09 | 2026-11-28 | Proposed | Pin Spark 4.0.1 + Delta 4.0.0 for local development | D-06 |
| D-10 | 2026-11-28 | Proposed | Scope = Yellow + FHVHV; nested scale ladder ending at 2026-09 (Rung 4 = 1.07B rows) | D-01, D-04, D-05 |
| D-11 | 2026-11-28 | Proposed | File list from a browser-saved TLC page snapshot; polite, sequential curl downloads | D-01 |

---

## D-01: Real NYC TLC data, not simulated
- **Date / status:** 2026-11-28 / Decided
- **Context:** A portfolio project is only credible if it handles real-world mess (schema
  drift, bad rows, volume).
- **Options considered:**
  - Simulated data (e.g. generated with a faker library): rejected, no real data-quality problems to solve and easy to dismiss in interviews.
  - Other public datasets (e.g. GitHub Archive, Wikipedia dumps): rejected, the owner chose TLC; it has well-known scale and drift.
- **Decision:** Use official TLC parquet files only.
- **Factors:** Real schema drift across years; volume well above 500M rows (to be confirmed in Phase 0); public and free to download.
- **Trade-offs accepted:** Download time and storage cost; we depend on TLC's hosting.
- **Expected effect:** Realistic bronze/silver problems with honest numbers.
- **Actual measured effect:** not measured yet.
  - 2026-11-28 (evidence filled in): 514 official files since 2015 hold 3,385,396,923 rows (footer counts); real schema drift confirmed (4 kinds of type drift, a case-only rename, 2 new columns).
- **Evidence:** not measured yet (Phase 0 inventory, `docs/00_data_feasibility.md`).
  - 2026-11-28: `docs/data/tlc_inventory.csv`, `docs/data/schema_drift_columns.csv`, `docs/data/phase0_drift_probe.txt`.
- **Related decisions:** D-02.

## D-02: Medallion architecture on Delta Lake with Spark SQL
- **Date / status:** 2026-11-28 / Decided
- **Context:** Need a layered design that supports incremental loads, data quality and replay.
- **Options considered:**
  - Plain parquet folders + Spark: rejected, no ACID, no MERGE, no time travel.
  - Apache Iceberg / Hudi: rejected, the owner chose Delta; Delta has the simplest local setup through `delta-spark` on pip.
- **Decision:** Bronze (raw), silver (clean), gold (aggregates) as Delta tables.
- **Factors:** ACID, schema enforcement, MERGE, time travel, OPTIMIZE/ZORDER in open source.
- **Trade-offs accepted:** Delta JAR version must match the Spark version (see D-09).
- **Expected effect:** Re-runnable, auditable pipeline.
- **Actual measured effect:** not measured yet.
- **Evidence:** `tests/test_smoke_delta.py` (Delta write, read, time travel, history and schema enforcement work locally).
- **Related decisions:** D-01, D-06.

## D-03: Azure for Students as the cloud
- **Date / status:** 2026-11-28 / Decided
- **Context:** Need real cluster compute for 500M+ rows without paying out of pocket.
- **Options considered:**
  - Databricks on paid Azure/GCP: rejected, costs money the owner will not spend.
  - GCP free trial: rejected, not viable for the owner.
  - Fully local: rejected, cannot show 500M+ rows at real cluster scale.
- **Decision:** Azure for Students subscription ($100 credit, no card).
- **Factors:** No card needed; credit covers a short, planned cloud phase.
- **Trade-offs accepted:** Low vCPU quotas and restricted services (unverified until Phase 1 checks `az vm list-usage`).
- **Expected effect:** Enough compute for at least Rung 2-3 of the scale ladder.
- **Actual measured effect:** not measured yet.
- **Evidence:** not measured yet (Phase 1 feasibility gate).
- **Related decisions:** D-04, D-05.

## D-04: Hard budget, plan for at most $60
- **Date / status:** 2026-11-28 / Decided
- **Context:** Credit is the scarce resource; no overdraft protection from the owner.
- **Options considered:**
  - Plan to use the full $100: rejected, leaves no margin for Cost Management lag or mistakes.
  - Plan for under $20: rejected, likely too little to reach 500M rows on a cluster.
- **Decision:** Plan at most $60; stop and ask at $40 cumulative spend.
- **Factors:** Cost Management lags by hours, so real spend can overshoot what we see.
- **Trade-offs accepted:** May have to stop at Rung 3 instead of 1B+ rows.
- **Expected effect:** Never exceed the credit.
- **Actual measured effect:** not measured yet.
- **Evidence:** not measured yet (cost report in Phase 8).
- **Related decisions:** D-03, D-05.

## D-05: Develop locally, then scale on cloud with a scale ladder
- **Date / status:** 2026-11-28 / Proposed
- **Context:** Every cloud hour costs credit; debugging on the cloud wastes it.
- **Options considered:**
  - Develop directly on the cloud cluster: rejected, burns credit on debugging.
  - One big cloud run at full size: rejected, a single failure costs the most money, and there is no data on how cost grows with size.
- **Decision:** Build and test on ~10M-40M rows locally (Rung 1), then run on cloud at ~100M (Rung 2), ~500M (Rung 3), full (Rung 4, if budget allows), asking before each rung.
- **Factors:** Zero-cost local loop; each rung predicts the cost of the next.
- **Trade-offs accepted:** Local machine differs from the cluster; some problems only show at scale.
- **Expected effect:** Most bugs found at $0; cloud spend goes to measured runs.
- **Actual measured effect:** not measured yet.
- **Evidence:** not measured yet.
- **Related decisions:** D-03, D-04.

## D-06: Open-source Delta Lake and Spark, portable across Azure services
- **Date / status:** 2026-11-28 / Proposed
- **Context:** The Azure compute option is not chosen yet (Phase 1). Code must not lock into one service.
- **Options considered:**
  - Databricks-only features (Auto Loader, Unity Catalog, Photon): rejected, may be unavailable on a student subscription and not reproducible locally.
  - Service-specific SDKs in pipeline code: rejected, ties the code to one platform.
- **Decision:** Only open-source Spark + `delta-spark` APIs in `src/`. Platform-specific bits live in `infra/` and config.
- **Factors:** Same code runs in local tests and on the cloud.
- **Trade-offs accepted:** We give up Auto Loader and must build our own file manifest for incremental ingest.
- **Expected effect:** Phase 1 platform choice does not force a rewrite.
- **Actual measured effect:** not measured yet.
- **Evidence:** not measured yet.
- **Related decisions:** D-02, D-09.

## D-07: Partition by `year_month`, not by day
- **Date / status:** 2026-11-28 / Proposed
- **Context:** Partitioning affects file counts and query speed. Partitioning by day across ~10 years gives ~3,650+ partitions per table, each split again into files: the small-files problem.
- **Options considered:**
  - Partition by `pickup_date` (day): rejected for now, too many small files at this volume (to be measured in Phase 6).
  - No partitioning: rejected for now, every query scans everything and incremental `replaceWhere` has no boundary to work on.
- **Decision:** Partition bronze/silver by `year_month` (matches the monthly TLC files).
- **Factors:** One TLC file = one month, so a new file maps to one partition; ~120 partitions in total.
- **Trade-offs accepted:** Day-level filters scan a whole month (mitigated later with ZORDER/clustering).
- **Expected effect:** Fewer, larger files; simple incremental boundaries.
- **Actual measured effect:** not measured yet (Phase 6 compares no partition vs `year_month` vs `pickup_date`).
- **Evidence:** not measured yet.
- **Related decisions:** D-02.

## D-08: Structured Streaming with `trigger(availableNow=True)`
- **Date / status:** 2026-11-28 / Proposed
- **Context:** Each run must process only new data.
- **Options considered:**
  - Batch jobs with hand-written "last processed" bookkeeping: rejected, more custom code that is easy to get wrong.
  - Always-on streaming: rejected, keeps compute running and burns credit.
- **Decision:** Streaming reads from Delta with checkpoints, run as `availableNow` (process what is new, then stop).
- **Factors:** Checkpoints track progress for us; the job stops by itself, so no idle compute.
- **Trade-offs accepted:** Streaming semantics (watermarks, foreachBatch) are harder to explain and test than batch.
- **Expected effect:** Incremental run cost scales with new data, not total data.
- **Actual measured effect:** not measured yet (Phase 5 incremental vs full benchmark).
- **Evidence:** not measured yet.
- **Related decisions:** D-02.

## D-09: Pin Spark 4.0.1 + Delta 4.0.0 for local development
- **Date / status:** 2026-11-28 / Proposed
- **Context:** Delta JARs must match the Spark version. The dev container runs Python 3.13 and Java 21.
- **Options considered:**
  - Spark 3.5.x + Delta 3.x: not chosen for now. Many managed Spark services ran 3.x (unverified for what the student subscription offers). But Python 3.13 support on PySpark 3.5 is doubtful (unverified), so local dev would need an older Python.
  - Spark 4.0.1 + Delta 4.0.0: chosen, installs and runs on this container's Python 3.13 + Java 21.
- **Decision:** Pin `pyspark==4.0.1`, `delta-spark==4.0.0` in `requirements.txt`.
- **Factors:** Works locally today (smoke test passes); newest open-source Delta features.
- **Trade-offs accepted:** **Risk:** if the Phase 1 cloud option only offers Spark 3.x, this must be superseded and re-tested on 3.5 + Delta 3.x. The code uses only stable DataFrame/Delta APIs to keep that cheap.
- **Expected effect:** Stable local dev; version may change after Phase 1.
- **Actual measured effect:** Local Spark 4.0.1 + Delta 4.0.0 session starts and passes Delta tests (2026-11-28).
- **Evidence:** `tests/test_smoke_delta.py`, `requirements.txt`.
- **Related decisions:** D-06.

## D-10: Scope = Yellow + FHVHV, nested scale ladder ending at 2026-09
- **Date / status:** 2026-11-28 / Proposed
- **Context:** Phase 0 measured 3.39B rows across 4 datasets. The scale run needs a fixed, comparable set of data per rung, inside the budget (D-04).
- **Options considered:**
  - All 4 datasets: not chosen. FHV has only 7 columns (no fare, distance or tip), so it cannot feed fare/tip gold tables; Green is 2% of rows but adds 21 schema variants.
  - Yellow only: not chosen. 835M rows in total, and only 161.8M in 2023-01..2026-09, so reaching 1B would need data back to 2015 with the most drift.
  - Non-nested rungs (different months per rung): not chosen. Rung results would not be comparable, and later rungs could not reuse earlier loads.
- **Decision:** Yellow + FHVHV. Rung 1 = 6-file local drift sample (38.3M rows). Rung 2 = 2026-01..2026-04 (98.8M). Rung 3 = 2025-01..2026-09 (515.1M). Rung 4 = 2023-01..2026-09 (1,066.5M). Past Rung 4 (up to 2.50B rows) only if Rung 3 cost data shows it fits.
- **Factors:** Both datasets have fares, so gold tables work for both; nested windows ending at the newest month mean each rung is an incremental load on top of the last one.
- **Trade-offs accepted:** 84-85% of Rung 2-4 rows are FHVHV, so "1B rows" is mostly app-based trips (must be stated in the README). Yellow and FHVHV schemas differ, so silver needs a mapping (Phase 3). Rung 1 is not inside Rung 2's window (it is picked for drift coverage, not volume).
- **Expected effect:** 500M+ (Rung 3) and 1B+ (Rung 4) are reachable on data; whether they are affordable is decided in Phase 1/6.
- **Actual measured effect:** not measured yet (row counts per rung are from footers; processing not run).
- **Evidence:** `docs/00_data_feasibility.md` section 2; `docs/data/tlc_inventory.csv`.
- **Related decisions:** D-01, D-04, D-05.

## D-11: File list from a browser-saved TLC page; polite, sequential curl downloads
- **Date / status:** 2026-11-28 / Proposed
- **Context:** nyc.gov returns 403 to scripted clients. The TLC file CDN answers Python `requests` full downloads with an empty `202` bot challenge, and started returning intermittent 403s after about 1,500 fast requests. Footer range requests with `requests` did work.
- **Options considered:**
  - Pretend to be a browser (fake User-Agent): rejected. It deliberately gets around the site's bot blocking.
  - Guess URLs from the pattern and probe the CDN: not chosen. It proves a file exists, not that TLC lists it.
  - Third-party mirrors of the data: rejected. They break D-01 (official files only).
- **Decision:** The owner saves the TLC page from a browser and the inventory reads links from it. The extracted links plus the page's sha256 are committed (`docs/data/tlc_page_links_2026-11-28.txt`); the HTML is not, because it embeds the site's public monitoring key. Footers are read with 2 range requests per file. Full downloads use curl with its own honest User-Agent, one file at a time, a 5 s pause between files, one retry after 60 s, and a byte-size check against the inventory.
- **Factors:** Official source, a dated record of what TLC listed, and no attempt to get around bot protection.
- **Trade-offs accepted:** The page snapshot must be refreshed by hand to pick up new months. Downloads are slower. The CDN may still throttle bulk downloads from Azure (to be tested at Rung 2).
- **Expected effect:** Repeatable, honest data access at Rung 1-2 sizes.
- **Actual measured effect:** 514 footers read with 0 failures in 15.6 s (8 parallel workers, before the throttling was seen). 6 sample files (766.8 MB) downloaded in 56 s, sizes matching the inventory exactly (2026-11-28; timings from the terminal, not results.csv).
- **Evidence:** `scripts/tlc_inventory.py`, `scripts/download_sample.py`, `docs/data/tlc_inventory_failures.csv` (empty).
- **Related decisions:** D-01.
