.DEFAULT_GOAL := help
.PHONY: help all compare ingest backfill transform check test lint format clean

FROM ?= 2020-01-01
LOCAL ?= PLN
CURRENCIES ?= USD EUR
AMOUNT ?= 1000
DATE ?=
RUN := uv run nbp-pipeline

help: ## List the available commands
	@grep -E '^[a-zA-Z_-]+:.*?## ' $(MAKEFILE_LIST) | awk 'BEGIN {FS = ":.*?## "}; {printf " \033[36m%-10s\033[0m %s\n", $$1, $$2}'

all: ingest transform check ## Build or update the whole warehouse in one go

compare: ## Compare pay currencies, e.g. make compare LOCAL=EUR CURRENCIES="USD GBP" DATE=2026-10-26 AMOUNT=1000
	$(RUN) compare --local $(LOCAL) --currencies $(CURRENCIES) --amount $(AMOUNT) $(if $(DATE),--date $(DATE))

ingest: ## Fetch new rates since the last watermark
	$(RUN) ingest

backfill: ## Fetch history since FROM (default 2020-01-01)
	$(RUN) backfill --from $(FROM)

transform: ## Build the Parquet staging and the DuckDB warehouse
	$(RUN) transform

check: ## Run the data quality checks
	$(RUN) check

test: ## Run the unit tests
	uv run pytest -q

lint: ## Check linting and formatting
	uv run ruff check .
	uv run ruff format --check .

format: ## Fix lint and formatting issues
	uv run ruff check --fix .
	uv run ruff format .

clean: ## Delete staging and warehouse
	rm -rf data/staging data/warehouse.duckdb
