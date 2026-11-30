import pytest

from nyc_taxi.landing import (
    FileFacts,
    ManifestRow,
    build_report,
    month_from_file_name,
    month_range,
    parse_manifest_csv,
    parse_month,
    schema_groups,
)

COLS20 = tuple(f"c{i}:int" for i in range(20))
COLS21 = COLS20 + ("request_source:large_string",)


def facts(folder, month, rows=10, size=100, sha="AA", cols=COLS20):
    return FileFacts(folder, f"yellow_tripdata_{month}.parquet", size, rows, cols, sha)


def man(month, size=100, sha="aa"):
    return ManifestRow(f"yellow_tripdata_{month}.parquet", size, sha)


def test_parse_month():
    assert parse_month("2026-01") == (2026, 1)
    for bad in ["2026-1", "2026-13", "26-01", "2026/01", ""]:
        with pytest.raises(ValueError):
            parse_month(bad)


def test_month_from_file_name():
    assert month_from_file_name("yellow_tripdata_2026-03.parquet") == "2026-03"
    assert month_from_file_name("taxi_zone_lookup.csv") is None
    assert month_from_file_name("yellow_tripdata_2026-03.parquet.tmp") is None


def test_month_range_crosses_year():
    assert month_range("2025-11", "2026-02") == ["2025-11", "2025-12", "2026-01", "2026-02"]
    with pytest.raises(ValueError):
        month_range("2026-02", "2026-01")


def test_report_ok_and_totals():
    files = [facts("landing/yellow", "2026-01", rows=5), facts("landing/yellow", "2026-02", rows=7),
             facts("replay/yellow", "2026-04", rows=11)]
    r = build_report(files, [man("2026-01"), man("2026-02"), man("2026-04")])
    assert r["ok"], r["problems"]
    assert r["totals"]["landing/yellow"] == {"files": 2, "bytes": 200, "rows": 12}
    assert r["totals"]["replay/yellow"]["rows"] == 11
    assert all(f["sha256_match"] for f in r["files"])  # case-insensitive compare


def test_same_month_in_two_folders_is_a_problem():
    files = [facts("landing/yellow", "2026-01"), facts("replay/yellow", "2026-01")]
    r = build_report(files, [man("2026-01")])
    assert not r["ok"]
    assert any("both" in p for p in r["problems"])


def test_size_sha_and_missing_manifest_are_problems():
    files = [facts("landing/yellow", "2026-01", size=99), facts("landing/yellow", "2026-02", sha="BB"),
             facts("landing/yellow", "2026-03")]
    r = build_report(files, [man("2026-01"), man("2026-02")])
    text = " ".join(r["problems"])
    assert "size 99 != manifest 100" in text
    assert "SHA-256 differs" in text
    assert "2026-03.parquet: not in manifest" in text


def test_schema_groups_report_added_column():
    files = [facts("landing/yellow", "2026-05"), facts("replay/yellow", "2026-06", cols=COLS21)]
    groups = schema_groups(files)
    assert [g["months"] for g in groups] == [["2026-05"], ["2026-06"]]
    assert groups[1]["added_vs_first"] == ["request_source:large_string"]
    assert groups[1]["removed_vs_first"] == []


def test_parse_manifest_csv_handles_bom_and_extra_columns():
    text = "﻿file_name,bytes,sha256,source_url\nyellow_tripdata_2026-01.parquet,64165080,ABC,http://x\n"
    rows = parse_manifest_csv(text)
    assert rows == [ManifestRow("yellow_tripdata_2026-01.parquet", 64165080, "ABC")]


def test_collect_file_facts_reads_real_parquet(tmp_path):
    import hashlib

    import pyarrow as pa
    import pyarrow.parquet as pq

    from nyc_taxi.landing import collect_file_facts

    landing = tmp_path / "landing" / "yellow"
    landing.mkdir(parents=True)
    table = pa.table({"VendorID": pa.array([1, 2, 2], pa.int32()), "trip_distance": [1.0, 2.5, 0.3]})
    f = landing / "yellow_tripdata_2026-01.parquet"
    pq.write_table(table, f)
    (landing / "notes.txt").write_text("x")
    (tmp_path / "replay").mkdir()  # replay/yellow missing: skipped, not an error

    facts = collect_file_facts(str(tmp_path), ("landing/yellow", "replay/yellow"))
    by_name = {x.file_name: x for x in facts}
    pf = by_name["yellow_tripdata_2026-01.parquet"]
    assert pf.rows == 3
    assert pf.columns == ("VendorID:int32", "trip_distance:double")
    assert pf.bytes == f.stat().st_size
    assert pf.sha256 == hashlib.sha256(f.read_bytes()).hexdigest()
    assert by_name["notes.txt"].rows == 0  # listed so build_report flags it
