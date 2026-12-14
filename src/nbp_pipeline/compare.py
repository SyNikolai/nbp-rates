"""Compare what an amount paid in different currencies is worth in your local currency on a given day."""

from datetime import date

import duckdb

from nbp_pipeline.transform import SQL_DIR, WAREHOUSE_PATH

HEADERS_AND_WIDTHS = [
    ("Currency", 9),
    ("Value ({local})", 15),
    ("Rate ({local}/unit)", 18),
    ("52-week low", 14),
    ("52-week high", 14),
    ("Range position", 17),
    ("Daily σ (90d)", 16),
]


def compare_currencies(
    local_currency: str, paid_currencies: list[str], on_date: date, amount: float, warehouse_path=WAREHOUSE_PATH
) -> list[dict]:
    """Run sql/compare.sql and return one row per paid currency, most favourable first."""
    parameters = {
        "local_currency": local_currency,
        "paid_currencies": paid_currencies,
        "on_date": on_date,
        "amount": amount,
    }
    with duckdb.connect(str(warehouse_path), read_only=True) as connection:
        result = connection.execute((SQL_DIR / "compare.sql").read_text(), parameters)
        column_names = [column[0] for column in result.description]
        return [dict(zip(column_names, values)) for values in result.fetchall()]


def format_percent(value: float | None, decimals: int) -> str:
    return f"{value:.{decimals}f}%" if value is not None else "-"


def format_row(cells: list[str]) -> str:
    """Left-align the first cell and right-align the rest, using the column widths."""
    widths = [width for _, width in HEADERS_AND_WIDTHS]
    return cells[0].ljust(widths[0]) + "".join(cell.rjust(width) for cell, width in zip(cells[1:], widths[1:]))


def print_comparison(rows: list[dict], local_currency: str, amount: float) -> None:
    """Print the comparison table and mark the most favourable currency with *."""
    best_currency = rows[0]["currency_code"] if rows[0]["range_position_pct"] is not None else None
    print(f"\n{amount:,.0f} of each currency, valued in {local_currency} on {rows[0]['rate_date']}:\n")
    print(format_row([header.format(local=local_currency) for header, _ in HEADERS_AND_WIDTHS]))
    for row in rows:
        label = f"{row['currency_code']} *" if row["currency_code"] == best_currency else row["currency_code"]
        print(
            format_row(
                [
                    label,
                    f"{row['value']:,.2f}",
                    f"{row['rate']:.4f}",
                    f"{row['low_52w']:.4f}",
                    f"{row['high_52w']:.4f}",
                    format_percent(row["range_position_pct"], 0),
                    format_percent(row["daily_sigma_90d_pct"], 2),
                ]
            )
        )
    if best_currency:
        print(f"\n* Most favourable to be paid in now: {best_currency} (converts to more {local_currency} than usual).")
    print("Range position = (rate - 52-week low) / (52-week high - 52-week low).")
    print("Daily σ (90d) = standard deviation of daily log returns over the last 90 days (lower = more predictable).")
