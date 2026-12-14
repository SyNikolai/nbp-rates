from datetime import date

import duckdb
import pytest

from nbp_pipeline.compare import compare_currencies
from nbp_pipeline.quality import run_checks
from nbp_pipeline.transform import run_transform
from tests.helpers import write_raw

INGEST_DAY = date(2026, 10, 20)


@pytest.fixture
def paths(tmp_path):
    return {
        "raw_dir": tmp_path / "raw",
        "staging_dir": tmp_path / "staging",
        "warehouse_path": tmp_path / "warehouse.duckdb",
    }


def test_transform_is_idempotent(paths):
    write_raw(paths["raw_dir"], INGEST_DAY, date(2026, 1, 1), date(2026, 3, 31))
    first_counts = run_transform(**paths)
    assert run_transform(**paths) == first_counts
    assert first_counts["fct_daily_rates"] == first_counts["stg_rates"]  # no duplicates in the input


def test_rebuild_from_raw_gives_same_result(paths):
    write_raw(paths["raw_dir"], INGEST_DAY, date(2026, 1, 1), date(2026, 3, 31))
    counts_before = run_transform(**paths)
    paths["warehouse_path"].unlink()
    assert run_transform(**paths) == counts_before


def test_latest_ingest_wins_for_republished_rates(paths):
    write_raw(paths["raw_dir"], INGEST_DAY, date(2026, 3, 2), date(2026, 3, 6), eur=4.25)
    write_raw(paths["raw_dir"], date(2026, 10, 21), date(2026, 3, 2), date(2026, 3, 3), eur=4.30)
    counts = run_transform(**paths)
    assert counts["stg_rates"] == 14  # 5 days + 2 refetched days, 2 currencies
    assert counts["fct_daily_rates"] == 10  # duplicates collapsed
    with duckdb.connect(str(paths["warehouse_path"]), read_only=True) as connection:
        eur_rates = connection.execute(
            "SELECT mid_rate FROM fct_daily_rates WHERE currency_code = 'EUR' AND effective_date = '2026-03-02'"
        ).fetchall()
    assert [float(rate) for (rate,) in eur_rates] == [4.30]


def test_checks_pass_on_good_data(paths):
    write_raw(paths["raw_dir"], INGEST_DAY, date(2026, 9, 1), date(2026, 10, 20))
    run_transform(**paths)
    assert not any(run_checks(paths["warehouse_path"], today=date(2026, 10, 21)).values())


def test_checks_catch_stale_data_and_gaps(paths):
    write_raw(paths["raw_dir"], INGEST_DAY, date(2026, 1, 1), date(2026, 1, 9))
    write_raw(paths["raw_dir"], INGEST_DAY, date(2026, 2, 2), date(2026, 2, 6))
    run_transform(**paths)
    results = run_checks(paths["warehouse_path"], today=date(2026, 10, 21))
    assert {name for name, violations in results.items() if violations} == {
        "latest table is at most 7 days old",
        "no gap longer than 7 days between tables",
    }


def test_checks_catch_non_positive_rates(paths):
    write_raw(paths["raw_dir"], INGEST_DAY, date(2026, 10, 12), date(2026, 10, 16), eur=0)
    run_transform(**paths)
    assert run_checks(paths["warehouse_path"], today=date(2026, 10, 19))["all rates are positive"] == 5


def test_compare_values_pay_in_the_local_currency(paths):
    write_raw(paths["raw_dir"], INGEST_DAY, date(2026, 10, 12), date(2026, 10, 16))  # EUR 4.25, USD 3.90 + day/100
    run_transform(**paths)
    rows = compare_currencies("EUR", ["USD", "PLN"], date(2026, 10, 16), 1000, paths["warehouse_path"])
    value_in_eur = {row["currency_code"]: row["value"] for row in rows}
    assert value_in_eur == pytest.approx({"USD": 1000 * 4.06 / 4.25, "PLN": 1000 / 4.25})
