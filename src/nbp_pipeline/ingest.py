"""Fetch daily rate tables from the NBP API and land them as raw JSON."""

import json
import logging
import time
from datetime import date, timedelta
from pathlib import Path

import httpx

log = logging.getLogger(__name__)

BASE_URL = "https://api.nbp.pl/api/exchangerates/tables/A"
MAX_DAYS_PER_REQUEST = 93  # NBP rejects longer ranges
RAW_DIR = Path("data/raw")


def chunk_range(start: date, end: date, max_days: int = MAX_DAYS_PER_REQUEST):
    """Split the inclusive range [start, end] into chunks of at most max_days."""
    chunks = []
    while start <= end:
        chunk_end = min(start + timedelta(days=max_days - 1), end)
        chunks.append((start, chunk_end))
        start = chunk_end + timedelta(days=1)
    return chunks


def fetch_table(client: httpx.Client, start: date, end: date, attempts=3, sleep=time.sleep):
    """Fetch the tables published in [start, end]. A 404 means nothing was published.

    Timeouts and 5xx errors are retried with backoff (1s, 2s); any other error
    means our request is wrong, so it fails at once.
    """
    for attempt in range(1, attempts + 1):
        try:
            response = client.get(f"{BASE_URL}/{start}/{end}/", params={"format": "json"})
            if response.status_code == 404:
                return []
            response.raise_for_status()
            return response.json()
        except (httpx.TransportError, httpx.HTTPStatusError) as error:
            server_side = isinstance(error, httpx.TransportError) or error.response.status_code >= 500
            if not server_side or attempt == attempts:
                raise
            log.warning("Attempt %d failed (%s), retrying", attempt, error)
            sleep(2 ** (attempt - 1))
    return []


def ingest_range(client: httpx.Client, start: date, end: date, raw_dir=RAW_DIR, ingest_date=None):
    """Land every chunk of [start, end] as raw JSON and return the latest date landed.

    Chunks already on disk are skipped, so an interrupted backfill can simply be rerun.
    """
    folder = raw_dir / f"ingest_date={ingest_date or date.today()}"
    latest_date = None
    for chunk_start, chunk_end in chunk_range(start, end):
        raw_file = folder / f"{chunk_start}_{chunk_end}.json"
        if raw_file.exists():
            continue
        tables = fetch_table(client, chunk_start, chunk_end)
        if not tables:
            continue
        folder.mkdir(parents=True, exist_ok=True)
        with raw_file.open("x", encoding="utf-8") as output_file:  # "x" never overwrites
            json.dump(tables, output_file, ensure_ascii=False, indent=2)
        log.info("Landed %d tables to %s", len(tables), raw_file)
        latest_date = date.fromisoformat(max(table["effectiveDate"] for table in tables))
    return latest_date
