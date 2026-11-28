"""Footer reading and link parsing, tested offline against a local parquet file."""

import pyarrow as pa
import pyarrow.parquet as pq
import pytest

from src.common.tlc_catalog import parse_parquet_links, read_footer_metadata, schema_signature


def _local_fetcher(data: bytes):
    calls = []

    def fetch(url, byte_range):
        start, end = byte_range.removeprefix("bytes=").split("-")
        calls.append(byte_range)
        return data[int(start): int(end) + 1]

    return fetch, calls


def test_footer_gives_exact_rows_and_schema(tmp_path):
    table = pa.table({"VendorID": pa.array(range(1000), pa.int32()),
                      "fare_amount": pa.array([1.5] * 1000, pa.float64())})
    path = tmp_path / "t.parquet"
    pq.write_table(table, path, row_group_size=300)
    data = path.read_bytes()
    fetch, calls = _local_fetcher(data)

    meta = read_footer_metadata("file://t", len(data), fetch)

    assert meta.num_rows == 1000
    assert meta.num_row_groups == 4
    assert schema_signature(meta) == [("VendorID", "int32"), ("fare_amount", "double")]
    assert len(calls) == 2  # only two small range reads, never the whole file


def test_non_parquet_is_rejected():
    data = b"x" * 100
    fetch, _ = _local_fetcher(data)
    with pytest.raises(ValueError):
        read_footer_metadata("file://bad", len(data), fetch)


def test_parse_links_dedupes_and_sorts():
    html = """
    <a href="https://d37ci6vzurychx.cloudfront.net/trip-data/yellow_tripdata_2024-02.parquet ">x</a>
    <a href="https://d37ci6vzurychx.cloudfront.net/trip-data/yellow_tripdata_2024-01.parquet">x</a>
    <a href="https://d37ci6vzurychx.cloudfront.net/trip-data/yellow_tripdata_2024-01.parquet">dup</a>
    <a href="https://d37ci6vzurychx.cloudfront.net/trip-data/fhvhv_tripdata_2019-02.parquet">x</a>
    <a href="https://d37ci6vzurychx.cloudfront.net/misc/taxi_zone_lookup.csv">zones</a>
    """
    files = parse_parquet_links(html)
    assert [(f.dataset, f.year_month) for f in files] == [
        ("fhvhv", "2019-02"), ("yellow", "2024-01"), ("yellow", "2024-02")]
