# Phase 0: Data feasibility

## What we did
- Took the list of trip files from the official TLC page, saved from a browser on 2026-11-28
  (nyc.gov blocks scripts). The 603 parquet links, all on `d37ci6vzurychx.cloudfront.net`,
  are in `docs/data/tlc_page_links_2026-11-28.txt` with the saved page's sha256. The HTML
  itself is not committed because it embeds the site's public monitoring key.
- For the 514 files from 2015 onward, read **only the parquet footer** (2 small HTTP range
  requests per file; no full download) to get exact row counts and column types.
- Downloaded a 6-file local sample and checked it with local Spark.

All numbers below come from `docs/data/tlc_inventory.csv` (one row per file), produced by
`python scripts/tlc_inventory.py --page-file data/tlc_page_snapshot_2026-11-28.html` (the same
514 files come out of `docs/data/tlc_page_links_2026-11-28.txt`).
514 files read, 0 failures (`docs/data/tlc_inventory_failures.csv` is empty).

## 1. Rows and size by dataset and year (footer counts, exact)

Sizes are the compressed parquet files as served by TLC (1 GB = 10^9 bytes).

| year | yellow rows (files) | green rows (files) | fhv rows (files) | fhvhv rows (files) | year total rows | year GB |
|---|---|---|---|---|---|---|
| 2015 | 146,039,231 (12) | 19,233,765 (12) | 63,388,532 (12) | - | 228,661,528 | 2.56 |
| 2016 | 131,131,805 (12) | 16,385,541 (12) | 132,114,083 (12) | - | 279,631,429 | 2.62 |
| 2017 | 113,500,327 (12) | 11,737,059 (12) | 192,309,558 (12) | - | 317,546,944 | 3.18 |
| 2018 | 102,871,387 (12) | 8,899,718 (12) | 260,874,753 (12) | - | 372,645,858 | 3.98 |
| 2019 | 84,598,444 (12) | 6,300,985 (12) | 43,261,276 (12) | 234,630,264 (11) | 368,790,969 | 7.76 |
| 2020 | 24,649,092 (12) | 1,734,176 (12) | 14,945,465 (12) | 143,309,871 (12) | 184,638,604 | 4.28 |
| 2021 | 30,904,308 (12) | 1,068,755 (12) | 14,805,265 (12) | 174,596,652 (12) | 221,374,980 | 5.20 |
| 2022 | 39,656,098 (12) | 840,402 (12) | 14,511,664 (12) | 212,416,083 (12) | 267,424,247 | 6.22 |
| 2023 | 38,310,226 (12) | 787,060 (12) | 15,858,639 (12) | 232,490,020 (12) | 287,445,945 | 6.66 |
| 2024 | 41,169,720 (12) | 660,218 (12) | 17,630,326 (12) | 239,470,448 (12) | 298,930,712 | 6.69 |
| 2025 | 48,722,602 (12) | 591,375 (12) | 25,047,544 (12) | 243,589,684 (12) | 317,951,205 | 7.08 |
| 2026 | 33,579,399 (9) | 383,790 (9) | 17,216,921 (8) | 189,174,392 (9) | 240,354,502 | 5.37 |
| **total** | 835,132,639 (141) | 68,622,844 (141) | 811,964,026 (140) | 1,669,677,414 (92) | **3,385,396,923** | **61.58** |

Per dataset size: yellow 12.37 GB, green 1.10 GB, fhv 6.24 GB, fhvhv 41.88 GB.
Coverage: yellow/green 2015-01 to 2026-09, fhv 2015-01 to 2026-08, fhvhv 2019-02 to 2026-09.

### Does it pass 500M and 1B?
- **Yes, both, on data alone.** All four datasets: 3.39B rows. Yellow + FHVHV only: 2.50B rows (54.25 GB).
- Data is not the limit. **Compute and budget are**: Phase 1 decides how much of this we can afford to process.

### Things the numbers show (read before trusting the totals)
- **FHVHV is most of the volume.** It is 84-85% of rows in Rungs 2-4 below (67% in the
  all-months yellow+fhvhv scope). A "1B row" claim is mostly Uber/Lyft-style trips, and the
  README must say so.
- **FHV 2015-2018 is large, then drops.** FHV goes from 260.9M rows (2018) to 43.3M (2019),
  the same year FHVHV starts at 234.6M. This fits high-volume app trips moving from FHV into
  the new FHVHV files in Feb 2019 (cause **(unverified)**; the row counts are measured).
- **FHV has only 7 columns**: no fare, distance or tip. It cannot feed fare/tip gold tables.
- **Green is small**: 68.6M rows total (2% of all rows), shrinking to under 1M/year since 2021.
- **2026 is partial**: up to 2026-09 (fhv 2026-08). TLC publishes with a delay.

## 2. Proposed scope and scale ladder (D-10, Proposed)

Yellow + FHVHV, nested time windows that all end at the newest month, so each rung contains
the one before it:

| Rung | Where | Window | Files | Rows (footer) | Raw GB | Yellow rows | FHVHV rows |
|------|-------|--------|-------|---------------|--------|-------------|------------|
| 1 | local | 6-file drift sample (below) | 6 | 38,271,350 | 0.77 | 17,923,046 | 19,663,930 |
| 2 | cloud | 2026-01 .. 2026-04 | 8 | 98,778,816 | 2.28 | 14,908,446 | 83,870,370 |
| 3 | cloud | 2025-01 .. 2026-09 | 42 | 515,066,077 | 11.96 | 82,302,001 | 432,764,076 |
| 4 | cloud | 2023-01 .. 2026-09 | 90 | 1,066,506,491 | 24.89 | 161,781,947 | 904,724,544 |
| (max) | cloud | yellow+fhvhv, all months | 233 | 2,504,810,053 | 54.25 | 835,132,639 | 1,669,677,414 |

- Rung 1 also has 684,374 green rows (one file, used only to test double-typed ID columns).
- "max" is listed only for reference. Going past Rung 4 is a decision for after Rung 3 cost data exists.

## 3. Schema drift (evidence, not assumptions)

Source: `docs/data/tlc_schemas.csv` (one row per file x column, from footers), summarised by
`python scripts/schema_drift.py` into `docs/data/schema_drift_columns.csv` and
`docs/data/schema_drift_periods.csv`. Number of distinct schemas (exact column+type list)
since 2015: yellow 16, green 21, fhvhv 9, fhv 8.

| Kind of drift | Where (dataset: column) | Evidence (first..last month seen) |
|---|---|---|
| int64 -> int32 | yellow/green: `VendorID`, `PULocationID`, `DOLocationID`; fhvhv: `PULocationID`, `DOLocationID` | int64 2015-01..2023-01, int32 2023-02..2026-09 |
| int64 <-> double (same column, file to file) | yellow/green: `passenger_count`, `RatecodeID`; green: `payment_type`, `trip_type` | yellow `passenger_count` double in 55 files (2018-07..2023-01), int64 in 86 files |
| double -> int64 | fhv: `PUlocationID`, `DOlocationID`, `SR_Flag` | location IDs double 2015-01..2023-01, int64 from 2019-05 |
| string -> large_string | all string columns in all datasets | string until 2023-01, large_string from 2023-02 |
| all-null column (type `null`) | yellow `airport_fee`, `congestion_surcharge`; green `congestion_surcharge`, `ehail_fee`; fhvhv `airport_fee`, `wav_match_flag`; fhv `SR_Flag` | e.g. yellow `congestion_surcharge` null in 44 files (2015-01..2018-12) |
| rename (case only) | yellow `airport_fee` -> `Airport_fee` | `airport_fee` until 2023-01, `Airport_fee` from 2023-02 |
| new column | yellow/green/fhvhv `cbd_congestion_fee` | from 2025-01 |
| new column | yellow/green `request_source` | from 2026-06 |
| different names across datasets | `PULocationID` (yellow/green/fhvhv) vs `PUlocationID` (fhv); `trip_distance` (yellow) vs `trip_miles` (fhvhv); `tpep_`/`lpep_` timestamp prefixes; fhv `dropOff_datetime` | column lists in `schema_drift_columns.csv` |

Timestamps: every file uses `timestamp[us]`; Spark reads them as `TIMESTAMP_NTZ` (no time zone).

### What Spark actually does with this (real run, `docs/data/phase0_drift_probe.txt`)
Reading the 4 sample yellow files (2019-01, 2023-02, 2025-01, 2026-06) together:
- **With `mergeSchema=true`: fails** with `CANNOT_MERGE_SCHEMAS` (`VendorID BIGINT` vs `INT`,
  `passenger_count DOUBLE` vs `BIGINT`).
- **Without `mergeSchema`: worse.** Spark takes one file's 19 columns and silently drops
  `Airport_fee`, `cbd_congestion_fee` and `request_source`. `count()` succeeds (17,923,046
  rows), because it only reads footers. The first query that reads values fails with
  `PARQUET_COLUMN_DATA_TYPE_MISMATCH` (`passenger_count`: expected double, file has INT64).
- **Lesson for Phase 2:** a row-count check alone would have said "all good". Bronze has to
  read each file with its own schema and cast to one target schema; the case-only rename
  (`airport_fee`/`Airport_fee`) needs explicit handling because Spark column names are
  case-insensitive by default. Strategy to be chosen and logged in Phase 2.

## 4. Local sample (Rung 1)

`python scripts/download_sample.py` then `python scripts/phase0_sample_check.py`.

| File | Why it is in the sample | Rows (Spark = footer) |
|---|---|---|
| yellow 2019-01 | old layout: int64 IDs, `passenger_count` double, `airport_fee` null | 7,696,617 |
| green 2018-07 | ID/count columns stored as double | 684,374 |
| yellow 2023-02 | `Airport_fee` rename, int32 IDs, large_string | 2,913,955 |
| yellow 2025-01 | new `cbd_congestion_fee` | 3,475,226 |
| yellow 2026-06 | new `request_source` | 3,837,248 |
| fhvhv 2024-01 | high-volume for-hire layout | 19,663,930 |
| **total** | | **38,271,350** |

- Every Spark count equals the footer count (all 6 files).
- Each downloaded file's byte size equals the size in the inventory.
- `benchmarks/results.csv` run_ids `a28995f336b9`, `a2ceb33dd9b9`, `14dc40e003f3` (first run)
  and 3 more from a second run: counting the sample takes about 1 s locally. **This is not a
  scan benchmark:** Spark answers `count()` from parquet footers without reading the data.

## 5. Storage cost estimate (all inputs below are estimates, not measured)

- **Measured:** raw parquet size per scope (table in section 2).
- **Assumed (unverified):** bronze and silver Delta tables are each about the size of the raw
  parquet (same columns, same snappy compression); gold is small. So stored data is about
  3x raw if we keep a raw copy in ADLS, 2x if bronze reads straight from the downloaded files.
- **Price (unverified):** ADLS Gen2 hot tier, LRS, around $0.02 per GB per month for the first
  50 TB (from memory, not checked; the pricing page is not reachable from this environment.
  Phase 1 will check the real price for the chosen region and date). Read/write operation
  charges are extra and not estimated here.

| Scope | Raw GB (measured) | Stored GB at 3x (assumed) | $/month at $0.02/GB (unverified) |
|---|---|---|---|
| Rung 2 | 2.28 | ~7 | ~$0.14 |
| Rung 3 | 11.96 | ~36 | ~$0.72 |
| Rung 4 | 24.89 | ~75 | ~$1.49 |
| all 4 datasets | 61.58 | ~185 | ~$3.69 |

Takeaway: **storage is cheap; compute will be the budget problem** (Phase 1).

## 6. Risks found in Phase 0
- **TLC hosts block scripted clients.** nyc.gov returns 403 to scripts, so the page was saved
  from a browser. The file CDN has a bot filter: Python `requests` full downloads got an empty
  `202` "challenge" page; curl got the file. After about 1,500 fast requests the CDN started
  returning intermittent 403s, so downloads are now one at a time with pauses. **Risk for
  Phase 2:** bulk download from an Azure VM may be slowed or blocked; test it at Rung 2 before
  relying on it.
- **Yellow and FHVHV have different schemas** (fare columns, distance names, extra
  timestamps). Silver needs a unified trip schema or separate tables (Phase 3 decision).

## Interview bullets
- **Decision:** Measured volume and schema drift from parquet footers (514 files, 2 range
  requests each) before writing any pipeline code, and picked a nested scale ladder from it.
- **Trade-off:** Limited the scale run to Yellow + FHVHV (2.50B rows available) and dropped
  FHV (no fares) and Green (2% of rows), accepting a narrower dataset for a cleaner schema.
- **Result:** 3,385,396,923 rows confirmed available; found 4 kinds of type drift plus a
  case-only rename, and showed that Spark either fails or silently drops columns on them.
