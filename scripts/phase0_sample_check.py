"""Phase 0 checks on the local Rung 1 sample with local Spark.

1. Row counts: Spark count of each raw file must equal the parquet footer count from
   docs/data/tlc_inventory.csv. The whole-sample count is timed 3 times and logged
   to benchmarks/results.csv.
2. Drift probe: read the 4 yellow files together (a) with mergeSchema and (b)
   without it, and record what Spark actually does. Output:
   docs/data/phase0_drift_probe.txt

Usage: python scripts/phase0_sample_check.py [--skip-timing]   (after download_sample.py)
"""

from __future__ import annotations

import csv
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.benchmarks.log_run import timed_runs  # noqa: E402
from src.common.config import Config  # noqa: E402
from src.common.spark import get_spark  # noqa: E402


def _cause(exc: Exception) -> str:
    """Most specific error lines: Py4J wraps the real JVM error a few lines down.

    Returns the error-class line plus up to 4 following lines (each cut to 400 chars),
    which for CANNOT_MERGE_SCHEMAS includes the two conflicting schemas.
    """
    lines = [ln.strip() for ln in str(exc).splitlines()]
    lines = [ln for ln in lines if ln and not ln.startswith("at ")]  # drop JVM stack frames
    for i, line in enumerate(lines):
        if any(k in line for k in ("CANNOT_MERGE", "SparkException:", "AnalysisException:",
                                   "Exception: [")):
            return "\n      ".join(ln[:400] for ln in lines[i:i + 5])
    return lines[0][:400]


def main() -> None:
    skip_timing = "--skip-timing" in sys.argv[1:]
    cfg = Config.from_env()
    raw = ROOT / cfg.raw_root
    files = sorted(raw.rglob("*.parquet"))
    if not files:
        raise SystemExit("no sample files; run scripts/download_sample.py first")
    with open(ROOT / "docs" / "data" / "tlc_inventory.csv") as f:
        footer = {Path(r["url"]).name: int(r["num_rows"]) for r in csv.DictReader(f)}

    spark = get_spark("phase0_sample_check", cfg)

    # 1. Per-file count vs footer.
    total_expected = 0
    for p in files:
        got = spark.read.parquet(str(p)).count()
        exp = footer[p.name]
        total_expected += exp
        status = "OK" if got == exp else "MISMATCH"
        print(f"{status} {p.name}: spark={got:,} footer={exp:,}")
        if got != exp:
            raise SystemExit("row count mismatch")

    # Timed: count every sample file (each read with its own schema).
    def count_all():
        n = sum(spark.read.parquet(str(p)).count() for p in files)
        return n, n

    if skip_timing:
        print("timing skipped (--skip-timing): nothing appended to results.csv")
    else:
        med = timed_runs(
            count_all, phase="p0", job_or_query="count_raw_sample_per_file", repeats=3,
            notes=f"{len(files)} raw parquet files, Rung 1 sample; sanity check", cfg=cfg,
        )
        print(f"median count time={med:.2f}s")
    print(f"sample rows={total_expected:,}")

    # 2. Drift probe on the yellow files.
    yellow = [str(p) for p in files if p.name.startswith("yellow_")]
    lines = [f"Drift probe on {len(yellow)} yellow files: {[Path(y).name for y in yellow]}", ""]
    try:
        df = spark.read.option("mergeSchema", "true").parquet(*yellow)
        lines.append(f"(a) mergeSchema=true: succeeded, {len(df.columns)} columns")
        lines.append("    schema: " + df.schema.simpleString())
        lines.append(f"    rows: {df.count():,}")
    except Exception as exc:  # recorded as evidence
        msg = _cause(exc)
        lines.append(f"(a) mergeSchema=true: FAILED with {type(exc).__name__}: {msg}")
    try:
        df = spark.read.parquet(*yellow)
        lines.append(f"(b) no mergeSchema: {len(df.columns)} columns: {df.columns}")
        try:
            lines.append(f"    rows: {df.count():,}")
            # count() reads only metadata; force real decoding of drifted columns.
            agg = df.selectExpr(
                "sum(VendorID) AS s_vendor", "sum(passenger_count) AS s_pax",
                "sum(PULocationID) AS s_pu",
            ).collect()[0]
            lines.append(f"    decode drifted columns: OK {agg.asDict()}")
        except Exception as exc:
            msg = _cause(exc)
            lines.append(f"    read FAILED with {type(exc).__name__}: {msg}")
    except Exception as exc:
        msg = _cause(exc)
        lines.append(f"(b) no mergeSchema: FAILED with {type(exc).__name__}: {msg}")

    out = ROOT / "docs" / "data" / "phase0_drift_probe.txt"
    out.write_text("\n".join(lines) + "\n")
    print("\n".join(lines))
    spark.stop()


if __name__ == "__main__":
    main()
