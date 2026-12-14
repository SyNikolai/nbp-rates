"""The watermark: the last effective date that was loaded."""

import json
from datetime import date
from pathlib import Path

STATE_PATH = Path("data/state.json")


def read_watermark(path: Path = STATE_PATH) -> date | None:
    """Return the last loaded date, or None before the first load."""
    if not path.exists():
        return None
    return date.fromisoformat(json.loads(path.read_text())["last_loaded_date"])


def advance_watermark(candidate: date, path: Path = STATE_PATH) -> date:
    """Move the watermark forward, never backwards, writing it atomically via a temp file."""
    current = read_watermark(path)
    if current and candidate <= current:
        return current
    path.parent.mkdir(parents=True, exist_ok=True)
    temp_path = path.with_suffix(".tmp")
    temp_path.write_text(json.dumps({"last_loaded_date": candidate.isoformat()}))
    temp_path.replace(path)
    return candidate
