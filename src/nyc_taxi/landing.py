"""Pure logic for landing TLC files and checking what is in the Volume (Phase 2, D-24, D-25).

No Spark or Databricks imports here, so everything is unit-testable. The job
`src/jobs/landing_inventory.py` gathers file facts and calls `build_report`.
"""

from __future__ import annotations

import hashlib
import os
import re
from dataclasses import asdict, dataclass

_MONTH_RE = re.compile(r"^(\d{4})-(\d{2})$")
_FILE_RE = re.compile(r"^(?P<service>[a-z]+)_tripdata_(?P<month>\d{4}-\d{2})\.parquet$")


def parse_month(text: str) -> tuple[int, int]:
    """'2026-01' -> (2026, 1). Raises ValueError on anything else."""
    m = _MONTH_RE.match(text.strip())
    if not m:
        raise ValueError(f"month must look like YYYY-MM, got {text!r}")
    year, month = int(m.group(1)), int(m.group(2))
    if not 1 <= month <= 12:
        raise ValueError(f"month must be 01..12, got {text!r}")
    return year, month


def month_from_file_name(name: str) -> str | None:
    """'yellow_tripdata_2026-01.parquet' -> '2026-01'; None if the name is not a TLC trip file."""
    m = _FILE_RE.match(name)
    return m.group("month") if m else None


def month_range(start: str, end: str) -> list[str]:
    """Inclusive list of months, e.g. month_range('2025-11', '2026-02') -> 4 months."""
    y, m = parse_month(start)
    ey, em = parse_month(end)
    if (y, m) > (ey, em):
        raise ValueError(f"start {start} is after end {end}")
    out = []
    while (y, m) <= (ey, em):
        out.append(f"{y:04d}-{m:02d}")
        y, m = (y + 1, 1) if m == 12 else (y, m + 1)
    return out


@dataclass(frozen=True)
class FileFacts:
    """What the inventory job measured for one Parquet file in the Volume."""

    folder: str  # e.g. "landing/yellow"
    file_name: str
    bytes: int
    rows: int  # num_rows from the Parquet footer
    columns: tuple[str, ...]  # "name:type", in file order
    sha256: str


@dataclass(frozen=True)
class ManifestRow:
    """One row of manifest.csv written by scripts/download_tlc.ps1."""

    file_name: str
    bytes: int
    sha256: str


def build_report(files: list[FileFacts], manifest: list[ManifestRow]) -> dict:
    """Compare Volume files with the local manifest and summarise rows, sizes and schemas.

    Problems (any of them makes `ok` False):
    - a month present in more than one folder (it would be counted twice, D-17)
    - a file missing from the manifest, or with a different size or SHA-256
    - a file name that is not a TLC trip file
    """
    by_name = {m.file_name: m for m in manifest}
    problems: list[str] = []
    rows_out = []

    seen_month: dict[str, str] = {}
    for f in sorted(files, key=lambda x: (x.folder, x.file_name)):
        month = month_from_file_name(f.file_name)
        if month is None:
            problems.append(f"{f.folder}/{f.file_name}: not a TLC trip file name")
        elif month in seen_month and seen_month[month] != f.folder:
            problems.append(f"month {month} is in both {seen_month[month]} and {f.folder}")
        elif month is not None:
            seen_month[month] = f.folder

        m = by_name.get(f.file_name)
        size_match = m is not None and m.bytes == f.bytes
        sha_match = m is not None and m.sha256.lower() == f.sha256.lower()
        if m is None:
            problems.append(f"{f.folder}/{f.file_name}: not in manifest")
        else:
            if not size_match:
                problems.append(f"{f.folder}/{f.file_name}: size {f.bytes} != manifest {m.bytes}")
            if not sha_match:
                problems.append(f"{f.folder}/{f.file_name}: SHA-256 differs from manifest")
        row = asdict(f)
        row.update(month=month, n_columns=len(f.columns), size_match=size_match, sha256_match=sha_match)
        rows_out.append(row)

    totals: dict[str, dict[str, int]] = {}
    for f in files:
        t = totals.setdefault(f.folder, {"files": 0, "bytes": 0, "rows": 0})
        t["files"] += 1
        t["bytes"] += f.bytes
        t["rows"] += f.rows

    schemas = schema_groups(files)
    return {
        "ok": not problems,
        "problems": problems,
        "totals": dict(sorted(totals.items())),
        "schemas": schemas,
        "files": rows_out,
    }


def schema_groups(files: list[FileFacts]) -> list[dict]:
    """Group months by identical column list; report columns added/removed vs the first group."""
    groups: dict[tuple[str, ...], list[str]] = {}
    for f in sorted(files, key=lambda x: x.file_name):
        groups.setdefault(f.columns, []).append(month_from_file_name(f.file_name) or f.file_name)
    ordered = sorted(groups.items(), key=lambda kv: min(kv[1]))
    if not ordered:
        return []
    base = set(ordered[0][0])
    out = []
    for cols, months in ordered:
        out.append(
            {
                "months": sorted(months),
                "n_columns": len(cols),
                "added_vs_first": sorted(set(cols) - base),
                "removed_vs_first": sorted(base - set(cols)),
            }
        )
    return out


def parse_manifest_csv(text: str) -> list[ManifestRow]:
    """Parse manifest.csv (header: file_name,bytes,sha256,...). Extra columns are ignored."""
    import csv
    import io

    reader = csv.DictReader(io.StringIO(text.lstrip("﻿")))
    rows = []
    for r in reader:
        rows.append(ManifestRow(file_name=r["file_name"], bytes=int(r["bytes"]), sha256=r["sha256"]))
    return rows


def sha256_of(path: str, chunk: int = 8 * 1024 * 1024) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        while block := f.read(chunk):
            h.update(block)
    return h.hexdigest()


def collect_file_facts(volume_root: str, folders: tuple[str, ...]) -> list[FileFacts]:
    """Read size, SHA-256, footer row count and columns of every file in the given folders.

    Works on any POSIX path: a Unity Catalog Volume on Databricks, or a temp folder in tests.
    Non-Parquet files are listed with rows=0 and no columns, so build_report flags their names.
    """
    import pyarrow.parquet as pq  # available on serverless; dev dependency locally

    facts = []
    for folder in folders:
        path = os.path.join(volume_root, folder)
        if not os.path.isdir(path):
            continue
        for name in sorted(os.listdir(path)):
            full = os.path.join(path, name)
            if os.path.isdir(full):
                continue
            size = os.path.getsize(full)
            if not name.endswith(".parquet"):
                facts.append(FileFacts(folder, name, size, 0, (), ""))
                continue
            pf = pq.ParquetFile(full)
            cols = tuple(f"{fld.name}:{fld.type}" for fld in pf.schema_arrow)
            facts.append(FileFacts(folder, name, size, pf.metadata.num_rows, cols, sha256_of(full)))
    return facts
