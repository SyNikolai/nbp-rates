# NBP exchange-rate warehouse

[![CI](https://github.com/SyNikolai/nbp-rates/actions/workflows/ci.yml/badge.svg)](https://github.com/SyNikolai/nbp-rates/actions/workflows/ci.yml)
![Python 3.12](https://img.shields.io/badge/python-3.12-3776AB?logo=python&logoColor=white)
![DuckDB](https://img.shields.io/badge/warehouse-DuckDB-FFF000?logo=duckdb&logoColor=black)
![License: MIT](https://img.shields.io/badge/license-MIT-green)

## Overview

This project pulls the official daily exchange rates published by the National Bank of Poland (NBP) for about 30 currencies, keeps every API response untouched as raw JSON, and turns it into a clean, tested DuckDB warehouse with one row per currency per day since January 2020.

On every push and pull request, GitHub Actions checks the code style, runs the tests and makes sure the Docker image still builds.

## How to run

You need [Git](https://git-scm.com/) and [uv](https://docs.astral.sh/uv/getting-started/installation/) (uv installs the right Python version for you). On **Linux or macOS**, open a terminal and run:
```
git clone https://github.com/SyNikolai/nbp-rates.git
cd nbp-rates
uv sync
```

Then build the warehouse (download, transform and quality checks) with one command:
```
make all
```

Run `make all` again at any time to add the newest rates.

On **Windows**, open PowerShell and run:
```
git clone https://github.com/SyNikolai/nbp-rates.git
cd nbp-rates
uv sync
uv run nbp-pipeline backfill --from 2020-01-01
uv run nbp-pipeline transform
uv run nbp-pipeline check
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

The lower panel shows how calm or volatile each currency is.

### Compare currencies for your own pay

Say you live in the eurozone and are offered 1,000 a month in dollars or in pounds. On **Linux or macOS** run:
```
make compare LOCAL=EUR CURRENCIES="USD GBP" DATE=2026-10-26 AMOUNT=1000
```

On **Windows** run:
```
uv run nbp-pipeline compare --local EUR --currencies USD GBP --date 2026-10-26 --amount 1000
```

Output:
```
Currency     Value (EUR)   Rate (EUR/unit)   52-week low  52-week high   Range position   Daily σ (90d)
USD *             892.50            0.8925        0.8342        0.8943              97%           0.28%
GBP             1,190.84            1.1908        1.1320        1.1954              93%           0.19%

* Most favourable to be paid in now: USD (converts to more EUR than usual).
```

**Range position** shows where the rate sits between its 52-week low (0%) and high (100%), and **Daily σ (90d)** is the standard deviation of daily log returns over the last 90 days, a measure of volatility. Currencies are listed from most to least favourable, and the best one is marked with `*`: here the dollar, at 97% of its range, converts to more euros than usual, while the pound has the lower volatility.

Leave out `DATE` to use the latest rates. `LOCAL` and `CURRENCIES` accept any of these codes: AUD, BRL, CAD, CHF, CLP, CNY, CZK, DKK, EUR, GBP, HKD, HUF, IDR, ILS, INR, ISK, JPY, KRW, MXN, MYR, NOK, NZD, PHP, PLN, RON, SEK, SGD, THB, TRY, UAH, USD, ZAR.
