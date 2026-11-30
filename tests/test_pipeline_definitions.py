"""Static checks on the pipeline file (it cannot run locally: Databricks-only decorators, D-30)."""

import ast
from pathlib import Path

PIPELINE = Path(__file__).resolve().parents[1] / "src" / "pipeline" / "nyc_taxi_pipeline.py"


def dataset_decorators():
    tree = ast.parse(PIPELINE.read_text(encoding="utf-8"))
    for fn in (n for n in tree.body if isinstance(n, ast.FunctionDef)):
        for dec in fn.decorator_list:
            if (
                isinstance(dec, ast.Call)
                and isinstance(dec.func, ast.Attribute)
                and dec.func.attr in ("table", "materialized_view")
            ):
                yield fn.name, dec


def test_every_dataset_enables_timestamp_ntz_feature():
    # D-31: without delta.feature.timestampNtz the update fails with DELTA_FEATURES_REQUIRE_MANUAL_ENABLEMENT.
    found = list(dataset_decorators())
    assert len(found) == 7
    for name, dec in found:
        props = [kw for kw in dec.keywords if kw.arg == "table_properties"]
        assert props, f"{name} has no table_properties"
        assert ast.unparse(props[0].value) == "config.NTZ_TABLE_PROPERTIES", name


def test_ntz_property_value():
    from nyc_taxi.config import NTZ_TABLE_PROPERTIES

    assert NTZ_TABLE_PROPERTIES == {"delta.feature.timestampNtz": "supported"}
