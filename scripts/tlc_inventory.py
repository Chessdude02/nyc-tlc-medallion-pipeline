"""Build the Phase 0 data inventory from the official TLC page.

Steps:
1. Download the TLC trip record page and extract every trip parquet link.
2. For each file in scope: HEAD for size, then read the parquet footer with two
   small range requests (no full download).
3. Write docs/data/tlc_inventory.csv (one row per file) and
   docs/data/tlc_schemas.csv (one row per file x column) for drift analysis.

Usage:
  python scripts/tlc_inventory.py --page-file docs/data/tlc_page_snapshot_2026-11-28.html \
      --datasets yellow fhvhv green fhv --from-year 2015
"""

from __future__ import annotations

import argparse
import csv
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import requests

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src.common.tlc_catalog import (  # noqa: E402
    TLC_PAGE_URL,
    TlcFile,
    http_file_size,
    http_range_fetcher,
    parse_parquet_links,
    read_footer_metadata,
    schema_signature,
)

OUT_DIR = Path(__file__).resolve().parents[1] / "docs" / "data"


def inspect(f: TlcFile, session: requests.Session) -> tuple[dict, list[dict]]:
    size = http_file_size(f.url, session)
    meta = read_footer_metadata(f.url, size, http_range_fetcher(session))
    row = {
        "dataset": f.dataset,
        "year_month": f.year_month,
        "url": f.url,
        "size_bytes": size,
        "num_rows": meta.num_rows,
        "num_row_groups": meta.num_row_groups,
        "num_columns": meta.num_columns,
        "created_by": meta.created_by,
    }
    cols = [
        {"dataset": f.dataset, "year_month": f.year_month, "position": i, "column": n, "type": t}
        for i, (n, t) in enumerate(schema_signature(meta))
    ]
    return row, cols


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--datasets", nargs="+", default=["yellow", "green", "fhv", "fhvhv"])
    ap.add_argument("--from-year", type=int, default=2015)
    ap.add_argument("--workers", type=int, default=2)  # gentle on the CDN (D-11)
    ap.add_argument(
        "--page-file",
        help="Saved copy of the TLC page (HTML). nyc.gov returns 403 to scripted "
        "clients, so the page is saved from a browser and the links are read from it.",
    )
    args = ap.parse_args()

    session = requests.Session()
    if args.page_file:
        html, source = Path(args.page_file).read_text(encoding="utf-8"), args.page_file
    else:
        page = session.get(TLC_PAGE_URL, timeout=60)
        page.raise_for_status()
        html, source = page.text, TLC_PAGE_URL
    files = [
        f for f in parse_parquet_links(html)
        if f.dataset in args.datasets and f.year >= args.from_year
    ]
    print(f"{len(files)} files in scope from {source}")

    rows, schema_rows, failures = [], [], []
    with ThreadPoolExecutor(max_workers=args.workers) as pool:
        futures = {pool.submit(inspect, f, session): f for f in files}
        for fut, f in futures.items():
            try:
                row, cols = fut.result()
                rows.append(row)
                schema_rows.extend(cols)
            except Exception as exc:  # recorded, never silently skipped
                failures.append({"dataset": f.dataset, "year_month": f.year_month,
                                 "url": f.url, "error": repr(exc)})

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    rows.sort(key=lambda r: (r["dataset"], r["year_month"]))
    _write(OUT_DIR / "tlc_inventory.csv", rows)
    _write(OUT_DIR / "tlc_schemas.csv", schema_rows)
    _write(OUT_DIR / "tlc_inventory_failures.csv", failures,
           ["dataset", "year_month", "url", "error"])
    total = sum(r["num_rows"] for r in rows)
    print(f"ok={len(rows)} failed={len(failures)} total_rows={total:,}")


def _write(path: Path, rows: list[dict], fieldnames: list[str] | None = None) -> None:
    fieldnames = fieldnames or (list(rows[0].keys()) if rows else ["empty"])
    with open(path, "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=fieldnames)
        w.writeheader()
        w.writerows(rows)


if __name__ == "__main__":
    main()
