"""Turn raw JSON into typed Parquet, then load the DuckDB warehouse."""

import logging
import shutil
from pathlib import Path
from string import Template

import duckdb

from nbp_pipeline.ingest import RAW_DIR

log = logging.getLogger(__name__)

SQL_DIR = Path("sql")
STAGING_DIR = Path("data/staging")
WAREHOUSE_PATH = Path("data/warehouse.duckdb")
TABLES = ("stg_rates", "fct_daily_rates", "mart_monthly_volatility")


def read_sql(name: str, **placeholders: str) -> str:
    """Read sql/<name> and fill in its ${placeholders}."""
    return Template((SQL_DIR / name).read_text()).substitute(placeholders)


def run_transform(raw_dir=RAW_DIR, staging_dir=STAGING_DIR, warehouse_path=WAREHOUSE_PATH):
    """Rebuild staging from raw, load the warehouse and return the row count of each table."""
    if not any(raw_dir.glob("*/*.json")):
        raise FileNotFoundError(f"No raw files in {raw_dir}. Run ingest first.")
    shutil.rmtree(staging_dir, ignore_errors=True)  # staging is derived, raw is the truth
    warehouse_path.parent.mkdir(parents=True, exist_ok=True)
    with duckdb.connect(str(warehouse_path)) as connection:
        connection.execute(read_sql("staging.sql", raw_glob=f"{raw_dir}/*/*.json", staging_dir=str(staging_dir)))
        connection.begin()  # the warehouse and the marts load together or not at all
        try:
            connection.execute(read_sql("warehouse.sql", staging_glob=f"{staging_dir}/**/*.parquet"))
            connection.execute(read_sql("marts.sql"))
            connection.commit()
        except Exception:
            connection.rollback()
            raise
        row_counts = {table: connection.execute(f"SELECT count(*) FROM {table}").fetchone()[0] for table in TABLES}
    log.info("Row counts: %s", row_counts)
    return row_counts
