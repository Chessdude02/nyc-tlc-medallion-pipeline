"""Read row count and columns of TLC monthly files from their Parquet footers, without downloading them.

Uses HTTP range requests (only the footer bytes are fetched). Used in Phase 2 to choose months (D-24).
Writes reports/tlc_source_footers.csv.

Run:  python scripts/inspect_tlc_source.py 2025-01 2026-09
"""

from __future__ import annotations

import csv
import io
import sys
import urllib.request
from datetime import UTC, datetime
from pathlib import Path

import pyarrow.parquet as pq

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from nyc_taxi.config import month_file_name  # noqa: E402
from nyc_taxi.landing import month_range  # noqa: E402

BASE = "https://d37ci6vzurychx.cloudfront.net/trip-data/"
OUT = Path(__file__).resolve().parents[1] / "reports" / "tlc_source_footers.csv"


class RangeFile(io.RawIOBase):
    """Read-only, seekable file over HTTP range requests."""

    def __init__(self, url: str):
        self.url, self.pos = url, 0
        head = urllib.request.urlopen(urllib.request.Request(url, method="HEAD"))
        self.size = int(head.headers["Content-Length"])

    def readable(self):
        return True

    def seekable(self):
        return True

    def tell(self):
        return self.pos

    def seek(self, offset, whence=0):
        self.pos = {0: offset, 1: self.pos + offset, 2: self.size + offset}[whence]
        return self.pos

    def readinto(self, buf):
        if self.pos >= self.size or len(buf) == 0:
            return 0
        end = min(self.size, self.pos + len(buf)) - 1
        req = urllib.request.Request(self.url, headers={"Range": f"bytes={self.pos}-{end}"})
        data = urllib.request.urlopen(req).read()
        buf[: len(data)] = data
        self.pos += len(data)
        return len(data)


def main() -> int:
    start, end = sys.argv[1], sys.argv[2]
    rows, base_cols = [], None
    for month in month_range(start, end):
        y, m = (int(x) for x in month.split("-"))
        url = BASE + month_file_name(y, m)
        try:
            f = RangeFile(url)
        except Exception as e:  # not published yet (403) or network error
            print(f"{month}: not available ({type(e).__name__}: {e})")
            continue
        pf = pq.ParquetFile(io.BufferedReader(f, buffer_size=1 << 20))
        cols = [f"{fld.name}:{fld.type}" for fld in pf.schema_arrow]
        base_cols = base_cols or cols
        added = sorted(set(cols) - set(base_cols))
        removed = sorted(set(base_cols) - set(cols))
        rows.append([month, f.size, pf.metadata.num_rows, pf.metadata.num_row_groups, len(cols),
                     ";".join(added), ";".join(removed)])
        print(month, f.size, pf.metadata.num_rows, len(cols), added or "")
    with OUT.open("w", newline="", encoding="utf-8") as fh:
        fh.write(f"# measured {datetime.now(UTC):%Y-%m-%d} from {BASE} via Parquet footers; "
                 f"added/removed columns are relative to {start}\n")
        w = csv.writer(fh)
        w.writerow(["month", "bytes", "rows", "row_groups", "n_columns", "added_columns", "removed_columns"])
        w.writerows(rows)
    print(f"wrote {OUT}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
