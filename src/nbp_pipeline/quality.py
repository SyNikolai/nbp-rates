"""Data quality checks on the warehouse. Each check counts its violations."""

import logging
from datetime import date

import duckdb

from nbp_pipeline.transform import WAREHOUSE_PATH

log = logging.getLogger(__name__)

MAX_GAP_DAYS = 7  # longest normal break: Christmas holidays plus a weekend


def run_checks(warehouse_path=WAREHOUSE_PATH, today: date | None = None) -> dict[str, int]:
    """Run every check and return {check name: number of violations}. 0 means it passed."""
    today = today or date.today()
    checks = {
        "fact table is not empty": "SELECT (count(*) = 0)::INT FROM fct_daily_rates",
        "one row per currency per day": """
            SELECT count(*) - count(DISTINCT (currency_code, effective_date)) FROM fct_daily_rates""",
        "all rates are positive": "SELECT count(*) FROM fct_daily_rates WHERE mid_rate <= 0",
        f"latest table is at most {MAX_GAP_DAYS} days old": f"""
            SELECT count(*) FROM (SELECT max(effective_date) AS latest FROM fct_daily_rates)
            WHERE latest < DATE '{today}' - {MAX_GAP_DAYS}""",
        f"no gap longer than {MAX_GAP_DAYS} days between tables": f"""
            SELECT count(*) FROM (
                SELECT effective_date - lag(effective_date) OVER (ORDER BY effective_date) AS gap_days
                FROM (SELECT DISTINCT effective_date FROM fct_daily_rates)
            ) WHERE gap_days > {MAX_GAP_DAYS}""",
    }
    with duckdb.connect(str(warehouse_path), read_only=True) as connection:
        results = {name: connection.execute(sql).fetchone()[0] for name, sql in checks.items()}
    for name, violations in results.items():
        log.info("%-10s %s", "PASS" if violations == 0 else f"FAIL ({violations})", name)
    return results
