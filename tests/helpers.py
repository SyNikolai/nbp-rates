"""Shared helpers: fake raw NBP files that look like the real API output."""

import json
from datetime import date, timedelta
from pathlib import Path


def make_tables(start: date, end: date, eur: float = 4.25) -> list[dict]:
    """NBP-shaped tables for every business day in [start, end]."""
    days = [start + timedelta(offset) for offset in range((end - start).days + 1)]
    return [
        {
            "table": "A",
            "no": f"{day:%j}/A/NBP/{day.year}",
            "effectiveDate": day.isoformat(),
            "rates": [
                {"currency": "euro", "code": "EUR", "mid": eur},
                {"currency": "dolar amerykański", "code": "USD", "mid": 3.9 + day.day / 100},
            ],
        }
        for day in days
        if day.weekday() < 5
    ]


def write_raw(raw_dir: Path, ingest_date: date, start: date, end: date, eur: float = 4.25) -> None:
    """Write one raw file, as ingest would, for the business days in [start, end]."""
    folder = raw_dir / f"ingest_date={ingest_date}"
    folder.mkdir(parents=True, exist_ok=True)
    (folder / f"{start}_{end}.json").write_text(json.dumps(make_tables(start, end, eur)))
