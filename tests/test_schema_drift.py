import importlib.util
from pathlib import Path

_spec = importlib.util.spec_from_file_location(
    "schema_drift", Path(__file__).resolve().parents[1] / "scripts" / "schema_drift.py"
)
schema_drift = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(schema_drift)


def _r(ym, pos, col, typ, ds="yellow"):
    return {"dataset": ds, "year_month": ym, "position": str(pos), "column": col, "type": typ}


def test_periods_split_on_type_change_and_merge_identical_months():
    rows = [
        _r("2022-12", 0, "VendorID", "int64"),
        _r("2023-01", 0, "VendorID", "int64"),
        _r("2023-02", 0, "VendorID", "int32"),
    ]
    cols, periods = schema_drift.summarize(rows)
    spans = [(p["from"], p["to"]) for p in periods]
    assert spans == [("2022-12", "2023-01"), ("2023-02", "2023-02")]
    by_type = {c["type"]: c for c in cols}
    assert by_type["int64"]["files_with_this"] == 2 and by_type["int32"]["first"] == "2023-02"


def test_new_column_starts_new_period():
    rows = [
        _r("2024-12", 0, "fare_amount", "double"),
        _r("2025-01", 0, "fare_amount", "double"),
        _r("2025-01", 1, "cbd_congestion_fee", "double"),
    ]
    _, periods = schema_drift.summarize(rows)
    assert [p["num_columns"] for p in periods] == [1, 2]
