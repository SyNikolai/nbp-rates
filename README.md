# NBP exchange-rate warehouse

[![CI](https://github.com/SyNikolai/nbp-rates/actions/workflows/ci.yml/badge.svg)](https://github.com/SyNikolai/nbp-rates/actions/workflows/ci.yml)
![Python 3.12](https://img.shields.io/badge/python-3.12-3776AB?logo=python&logoColor=white)
![DuckDB](https://img.shields.io/badge/warehouse-DuckDB-FFF000?logo=duckdb&logoColor=black)
![License: MIT](https://img.shields.io/badge/license-MIT-green)

## Overview

This project pulls the official daily exchange rates published by the National Bank of Poland (NBP) for about 30 currencies, keeps every API response untouched as raw JSON, and turns it into a clean, tested DuckDB warehouse with one row per currency per day since January 2020.

Each run only fetches the days it does not have yet, data quality checks run after every load, and on top of the warehouse sits a monthly analysis of month-end rates, monthly returns and 30-day volatility.

## How to run

You need [Git](https://git-scm.com/) and [uv](https://docs.astral.sh/uv/getting-started/installation/) (uv installs the right Python version for you). On **Linux or macOS**, open a terminal and run:
```
git clone https://github.com/SyNikolai/nbp-rates.git
cd nbp-rates
uv sync
```

Then load the data, build the warehouse and run the checks:
```
make backfill
make transform
make check
```

To update it later, run `make ingest transform check`.

On **Windows**, open PowerShell and run:
```
git clone https://github.com/SyNikolai/nbp-rates.git
cd nbp-rates
uv sync
uv run python -m nbp_pipeline.cli backfill --from 2020-01-01
uv run python -m nbp_pipeline.cli transform
uv run python -m nbp_pipeline.cli check
```

To update it later, run the same commands with `ingest` instead of `backfill --from 2020-01-01`.

With **Docker** (any system), build the image and run it:
```
docker build -t nbp-rates .
docker run --rm -v "${PWD}/data:/app/data" nbp-rates
```

Each run fetches the new rates, rebuilds the warehouse and runs the checks. The data is saved in the `data` folder, so the next run only adds what is missing.

## Is today a good day to change money?

![Month-end EUR and USD rates in PLN, and their 30-day volatility](docs/rates-and-volatility.svg)

That is the question this project answers. The chart tells the story at a glance: the dollar shot to nearly 5 PLN in 2022 and came back to the 3.5–3.9 range, while the euro barely left 4.2–4.7.

The lower panel shows how calm or volatile each currency is. For a closer look, open the warehouse with the [DuckDB CLI](https://duckdb.org/docs/installation/) (`duckdb data/warehouse.duckdb`) and ask it directly with your sql queries.

For example to check where today's rate sits in its range over the last year:

```sql
SELECT currency_code,
       min(mid_rate) AS lowest,
       max(mid_rate) AS highest,
       arg_max(mid_rate, effective_date) AS latest
FROM fct_daily_rates
WHERE currency_code IN ('EUR', 'USD', 'GBP', 'CHF')
  AND effective_date >= current_date - INTERVAL 1 YEAR
GROUP BY currency_code;
```

If `latest` is close to `highest`, you get a lot of złoty for your foreign currency right now, and buying it is expensive.

An even more practical case would be the following: Assume this is a situation before you agree to be paid, or keep savings, in a foreign currency, and you would like to see which ones swing the most:

```sql
SELECT currency_code, volatility_30d_pct
FROM mart_monthly_volatility
WHERE month = (SELECT max(month) FROM mart_monthly_volatility)
ORDER BY volatility_30d_pct DESC;
```
The higher the number, the bigger the surprise your next payment can bring. Here are the last six months for the euro:

<!-- RESULTS:START -->
| Month | EUR month-end | EUR monthly return | EUR 30-day volatility |
|---|---:|---:|---:|
| 2026-10 | 4.3641 | -0.07% | 0.238% |
| 2026-09 | 4.3672 | +0.94% | 0.249% |
| 2026-08 | 4.3264 | +0.32% | 0.201% |
| 2026-07 | 4.3128 | +0.38% | 0.264% |
| 2026-06 | 4.2963 | +1.51% | 0.182% |
| 2026-05 | 4.2322 | -0.63% | 0.183% |
<!-- RESULTS:END -->
