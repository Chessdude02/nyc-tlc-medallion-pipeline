"""Download TLC parquet files listed in docs/data/tlc_inventory.csv to RAW_ROOT.

Each file is checked against the size recorded by the inventory; files already
present with the right size are skipped, so re-running is safe.

Usage:
  python scripts/download_sample.py                 # the Rung 1 local sample below
  python scripts/download_sample.py yellow:2024-01  # specific files
"""

from __future__ import annotations

import csv
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.common.config import Config  # noqa: E402

PAUSE_SECONDS = 5
RETRY_WAIT_SECONDS = 60

# Rung 1 sample: chosen to cover every schema change found in Phase 0
# (see docs/00_data_feasibility.md, D-10).
RUNG1_SAMPLE = [
    "yellow:2019-01",  # old layout: int64 IDs, airport_fee all-null
    "green:2018-07",  # ID/count columns stored as double
    "yellow:2023-02",  # Airport_fee rename, int32 IDs, large_string
    "yellow:2025-01",  # new cbd_congestion_fee
    "yellow:2026-06",  # new request_source
    "fhvhv:2024-01",  # high-volume for-hire (Uber/Lyft) layout
]


def load_inventory() -> dict[str, dict]:
    with open(ROOT / "docs" / "data" / "tlc_inventory.csv") as f:
        return {f"{r['dataset']}:{r['year_month']}": r for r in csv.DictReader(f)}


def download(entry: dict, raw_root: Path) -> Path:
    expected = int(entry["size_bytes"])
    dest = raw_root / entry["dataset"] / Path(entry["url"]).name
    if dest.exists() and dest.stat().st_size == expected:
        print(f"skip (present) {dest}")
        return dest
    dest.parent.mkdir(parents=True, exist_ok=True)
    tmp = dest.with_suffix(".part")
    # Full downloads use curl with its own default User-Agent. The CDN's bot filter
    # answers python-requests full GETs with "202 + x-amzn-waf-action: challenge"
    # and an empty body (observed 2026-11-28); curl gets the file. --fail turns
    # HTTP errors into a non-zero exit; the size check below catches anything else.
    result = subprocess.run(
        ["curl", "--fail", "--silent", "--show-error", "--location",
         "--output", str(tmp), "--write-out", "%{http_code}", entry["url"]],
        capture_output=True, text=True,
    )
    if result.returncode != 0 or result.stdout.strip() != "200":
        tmp.unlink(missing_ok=True)
        raise RuntimeError(
            f"{entry['url']}: curl exit {result.returncode}, HTTP {result.stdout.strip()}, "
            f"{result.stderr.strip()}"
        )
    got = tmp.stat().st_size
    if got != expected:
        tmp.unlink()
        raise RuntimeError(f"{entry['url']}: got {got} bytes, inventory says {expected}")
    tmp.rename(dest)
    print(f"downloaded {dest} ({got:,} bytes)")
    return dest


def main() -> None:
    keys = sys.argv[1:] or RUNG1_SAMPLE
    inv = load_inventory()
    missing = [k for k in keys if k not in inv]
    if missing:
        raise SystemExit(f"not in inventory: {missing}")
    raw_root = ROOT / Config.from_env().raw_root
    # One file at a time, with a pause between files. The CDN rate-limits bursts
    # (intermittent 403s observed 2026-11-28); on failure, wait once and retry once.
    for i, k in enumerate(keys):
        if i:
            time.sleep(PAUSE_SECONDS)
        try:
            download(inv[k], raw_root)
        except RuntimeError as exc:
            print(f"failed once, retrying in {RETRY_WAIT_SECONDS}s: {exc}")
            time.sleep(RETRY_WAIT_SECONDS)
            download(inv[k], raw_root)


if __name__ == "__main__":
    main()
