-- Value of an amount paid in each currency, in the local currency, on a given day,
-- with its 52-week range and recent volatility against that local currency.
-- NBP quotes every currency in złoty, so any pair is the ratio of two złoty rates.
-- PLN itself is not in the tables, so it gets a rate of 1 on every day.
WITH rates_in_pln AS (
    SELECT currency_code, effective_date, CAST(mid_rate AS DOUBLE) AS rate FROM fct_daily_rates
    UNION ALL
    SELECT DISTINCT 'PLN', effective_date, 1.0 FROM fct_daily_rates
),
rates_in_local AS (
    SELECT paid.currency_code, paid.effective_date, paid.rate / local.rate AS rate
    FROM rates_in_pln AS paid
    JOIN rates_in_pln AS local USING (effective_date)
    WHERE local.currency_code = $local_currency
      AND list_contains($paid_currencies, paid.currency_code)
      AND paid.effective_date <= $on_date
),
log_returns AS (
    SELECT
        *,
        ln(rate / lag(rate) OVER (PARTITION BY currency_code ORDER BY effective_date)) AS log_return
    FROM rates_in_local
),
summary AS (
    SELECT
        currency_code,
        max(effective_date) AS rate_date,
        arg_max(rate, effective_date) AS rate,
        min(rate) FILTER (WHERE effective_date > $on_date - INTERVAL 52 WEEK) AS low_52w,
        max(rate) FILTER (WHERE effective_date > $on_date - INTERVAL 52 WEEK) AS high_52w,
        100 * stddev_samp(log_return) FILTER (WHERE effective_date > $on_date - INTERVAL 90 DAY)
            AS daily_sigma_90d_pct
    FROM log_returns
    GROUP BY currency_code
)
SELECT
    *,
    $amount * rate AS value,
    -- 0% at the 52-week low, 100% at the 52-week high; NULL when the rate never moved (the local currency itself)
    100 * (rate - low_52w) / nullif(high_52w - low_52w, 0) AS range_position_pct
FROM summary
-- most favourable first: the currency that converts to the most local currency compared with its usual level
ORDER BY range_position_pct DESC NULLS LAST;
