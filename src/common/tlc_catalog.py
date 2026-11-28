"""Find official TLC parquet files and read their row counts from the footer only.

Why footers: a parquet file stores its row count and schema in a small footer at
the end of the file. Reading just that footer (a few KB through an HTTP range
request) gives exact row counts without downloading the multi-hundred-MB file.
"""

from __future__ import annotations

import re
import struct
from dataclasses import dataclass
from typing import Callable

import pyarrow as pa
import pyarrow.parquet as pq

TLC_PAGE_URL = "https://www.nyc.gov/site/tlc/about/tlc-trip-record-data.page"

# Matches links like .../trip-data/yellow_tripdata_2024-01.parquet
_LINK_RE = re.compile(
    r"https?://[^\s\"'<>]+/trip-data/"
    r"(?P<dataset>yellow|green|fhv|fhvhv)_tripdata_(?P<year>\d{4})-(?P<month>\d{2})\.parquet",
    re.IGNORECASE,
)

PARQUET_MAGIC = b"PAR1"


@dataclass(frozen=True)
class TlcFile:
    dataset: str
    year: int
    month: int
    url: str

    @property
    def year_month(self) -> str:
        return f"{self.year:04d}-{self.month:02d}"


def parse_parquet_links(html: str) -> list[TlcFile]:
    """Extract unique TLC trip parquet links from the TLC page HTML, sorted."""
    found: dict[str, TlcFile] = {}
    for m in _LINK_RE.finditer(html):
        url = m.group(0).strip()
        found[url] = TlcFile(
            dataset=m.group("dataset").lower(),
            year=int(m.group("year")),
            month=int(m.group("month")),
            url=url,
        )
    return sorted(found.values(), key=lambda f: (f.dataset, f.year, f.month))


# A range fetcher takes (url, byte_range_header_value) and returns bytes.
RangeFetcher = Callable[[str, str], bytes]


def read_footer_metadata(url: str, file_size: int, fetch_range: RangeFetcher) -> pq.FileMetaData:
    """Read parquet metadata using two small range requests.

    1. Last 8 bytes = 4-byte footer length + 'PAR1'.
    2. The footer itself. We wrap it as 'PAR1' + footer + length + 'PAR1' so
       pyarrow can parse it as if it were a full file.
    """
    tail = fetch_range(url, f"bytes={file_size - 8}-{file_size - 1}")
    if len(tail) != 8 or tail[4:] != PARQUET_MAGIC:
        raise ValueError(f"{url}: not a parquet file (bad trailing magic)")
    footer_len = struct.unpack("<I", tail[:4])[0]
    start = file_size - 8 - footer_len
    footer = fetch_range(url, f"bytes={start}-{file_size - 9}")
    if len(footer) != footer_len:
        raise ValueError(f"{url}: short footer read ({len(footer)} of {footer_len} bytes)")
    buf = PARQUET_MAGIC + footer + tail
    return pq.read_metadata(pa.BufferReader(buf))


def schema_signature(meta: pq.FileMetaData) -> list[tuple[str, str]]:
    """(column name, arrow type) pairs, used to detect schema drift across files."""
    arrow_schema = meta.schema.to_arrow_schema()
    return [(f.name, str(f.type)) for f in arrow_schema]


def http_range_fetcher(session=None) -> RangeFetcher:
    """Real fetcher using requests. Kept separate so tests can run offline."""
    import requests

    s = session or requests.Session()

    def fetch(url: str, byte_range: str) -> bytes:
        r = s.get(url, headers={"Range": byte_range}, timeout=60)
        if r.status_code != 206:
            raise RuntimeError(f"{url}: expected 206 Partial Content, got {r.status_code}")
        return r.content

    return fetch


def http_file_size(url: str, session=None) -> int:
    import requests

    s = session or requests.Session()
    r = s.head(url, timeout=60, allow_redirects=True)
    r.raise_for_status()
    return int(r.headers["Content-Length"])
