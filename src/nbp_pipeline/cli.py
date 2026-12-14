"""Command line entry point: nbp-pipeline ingest | backfill | transform | check."""

import argparse
import logging
from datetime import date, timedelta

import httpx

from nbp_pipeline.compare import compare_currencies, print_comparison
from nbp_pipeline.ingest import ingest_range
from nbp_pipeline.quality import run_checks
from nbp_pipeline.state import advance_watermark, read_watermark
from nbp_pipeline.transform import run_transform

log = logging.getLogger("nbp_pipeline")

DEFAULT_START = date(2020, 1, 1)


def fetch_and_advance(start: date, end: date) -> int:
    """Ingest [start, end] and move the watermark to the latest date landed."""
    with httpx.Client(timeout=10) as client:
        latest_date = ingest_range(client, start, end)
    if latest_date:
        log.info("Watermark is now %s", advance_watermark(latest_date))
    else:
        log.info("No new tables published")
    return 0


def main(argv: list[str] | None = None) -> int:
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    parser = argparse.ArgumentParser(prog="nbp-pipeline")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("ingest", help="fetch everything after the watermark")
    backfill = commands.add_parser("backfill", help="fetch an explicit date range")
    backfill.add_argument("--from", dest="from_date", type=date.fromisoformat, required=True)
    backfill.add_argument("--to", dest="to_date", type=date.fromisoformat, default=date.today())
    commands.add_parser("transform", help="build staging and the warehouse")
    commands.add_parser("check", help="run the data quality checks")
    compare = commands.add_parser("compare", help="compare pay currencies in your local currency on a date")
    compare.add_argument("--local", dest="local_currency", type=str.upper, default="PLN")
    compare.add_argument("--currencies", dest="paid_currencies", type=str.upper, nargs="+", required=True)
    compare.add_argument("--date", dest="on_date", type=date.fromisoformat, default=date.today())
    compare.add_argument("--amount", type=float, default=1000)
    args = parser.parse_args(argv)

    if args.command == "ingest":
        watermark = read_watermark()
        return fetch_and_advance(watermark + timedelta(days=1) if watermark else DEFAULT_START, date.today())
    if args.command == "backfill":
        return fetch_and_advance(args.from_date, args.to_date)
    if args.command == "transform":
        run_transform()
        return 0
    if args.command == "compare":
        rows = compare_currencies(args.local_currency, args.paid_currencies, args.on_date, args.amount)
        missing_currencies = set(args.paid_currencies) - {row["currency_code"] for row in rows}
        if not rows or missing_currencies:
            log.error(
                "No rates for %s in %s",
                ", ".join(sorted(missing_currencies)) or "these currencies",
                args.local_currency,
            )
            return 1
        print_comparison(rows, args.local_currency, args.amount)
        return 0
    failed_checks = [name for name, violations in run_checks().items() if violations]
    log.info("Failed checks: %d", len(failed_checks))
    return 1 if failed_checks else 0  # a non-zero exit lets CI or a scheduler see the failure


if __name__ == "__main__":
    raise SystemExit(main())
