"""Summarize schema drift from docs/data/tlc_schemas.csv (output of tlc_inventory.py).

Writes:
- docs/data/schema_drift_columns.csv : one row per dataset x column x type, with the
  first/last month that type was seen and how many files had it.
- docs/data/schema_drift_periods.csv : one row per dataset x period where every file
  had the exact same (column, type) list.

Usage: python scripts/schema_drift.py
"""

from __future__ import annotations

import csv
from collections import defaultdict
from pathlib import Path

DATA = Path(__file__).resolve().parents[1] / "docs" / "data"


def summarize(rows: list[dict]) -> tuple[list[dict], list[dict]]:
    """rows: dicts with dataset, year_month, position, column, type.

    Returns (column/type rows, schema period rows).
    """
    # dataset -> year_month -> ordered list of (column, type)
    schemas: dict = defaultdict(lambda: defaultdict(list))
    for r in rows:
        schemas[r["dataset"]][r["year_month"]].append((int(r["position"]), r["column"], r["type"]))

    col_rows, period_rows = [], []
    for ds in sorted(schemas):
        by_month = {ym: tuple((c, t) for _, c, t in sorted(v)) for ym, v in schemas[ds].items()}
        months = sorted(by_month)

        # Per column x type: when seen.
        seen: dict[tuple[str, str], list[str]] = defaultdict(list)
        for ym in months:
            for col, typ in by_month[ym]:
                seen[(col, typ)].append(ym)
        for (col, typ), yms in sorted(seen.items()):
            col_rows.append({
                "dataset": ds, "column": col, "type": typ, "first": yms[0], "last": yms[-1],
                "files_with_this": len(yms), "files_in_dataset": len(months),
            })

        # Periods of identical schema.
        start = prev = months[0]
        for ym in months[1:] + [None]:
            if ym is None or by_month[ym] != by_month[start]:
                sig = by_month[start]
                period_rows.append({
                    "dataset": ds, "from": start, "to": prev, "num_columns": len(sig),
                    "schema": "; ".join(f"{c}:{t}" for c, t in sig),
                })
                start = ym
            prev = ym

    return col_rows, period_rows


def main() -> None:
    with open(DATA / "tlc_schemas.csv") as f:
        rows = list(csv.DictReader(f))
    col_rows, period_rows = summarize(rows)
    _write(DATA / "schema_drift_columns.csv", col_rows)
    _write(DATA / "schema_drift_periods.csv", period_rows)
    print(f"{len(col_rows)} column/type rows, {len(period_rows)} schema periods")


def _write(path: Path, rows: list[dict]) -> None:
    with open(path, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)


if __name__ == "__main__":
    main()
