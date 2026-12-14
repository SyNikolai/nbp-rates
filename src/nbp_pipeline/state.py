from __future__ import annotations

import json
from datetime import date
from pathlib import Path

STATE_PATH = Path("data/state.json")


def read_watermark(path: Path = STATE_PATH) -> date | None:
    """Return the last loaded effective date, or None before the first load."""
    if not path.exists():
        return None
    return date.fromisoformat(json.loads(path.read_text())["last_loaded_date"])


def advance_watermark(candidate: date, path: Path = STATE_PATH) -> date:
    """Move the watermark forward to candidate, never backwards, so backfills cannot rewind it."""
    current = read_watermark(path)
    if current is not None and candidate <= current:
        return current
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps({"last_loaded_date": candidate.isoformat()}) + "\n")
    tmp.replace(path)
    return candidate
