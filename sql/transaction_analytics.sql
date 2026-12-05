-- =============================================================================
-- FINANCEFLOW — Transaction Analytics Queries (PostgreSQL)
-- Covers volume, gross value, daily/monthly trends, growth rates, and ticket tiers.
-- =============================================================================

-- -----------------------------------------------------------------------------
-- Q1. Executive Portfolio Summary: Volume, Total Value, Avg Ticket & Refunds
-- Business Question: What is the overall transaction throughput, gross value,
-- average ticket size, and refund ratio across the platform?
-- -----------------------------------------------------------------------------
SELECT
    COUNT(*)                                                                AS total_transactions,
    ROUND(COALESCE(SUM(amount), 0), 2)                                      AS gross_transaction_value_inr,
    ROUND(COALESCE(SUM(CASE WHEN transaction_status = 'SUCCESS' THEN amount ELSE 0 END), 0), 2)
                                                                            AS successful_value_inr,
    ROUND(COALESCE(AVG(amount), 0), 2)                                      AS avg_transaction_amount_inr,
    COUNT(*) FILTER (WHERE is_refund = TRUE)                                AS refund_count,
    ROUND(
        100.0 * COUNT(*) FILTER (WHERE is_refund = TRUE) / NULLIF(COUNT(*), 0),
        2
    )                                                                       AS refund_rate_pct
FROM transactions;


-- -----------------------------------------------------------------------------
-- Q2. Daily Transaction Trends with 7-Day Rolling Moving Average
-- Business Question: How are daily transaction volume and value trending, and
-- how does each day compare to the trailing 7-day baseline?
-- -----------------------------------------------------------------------------
WITH daily_stats AS (
    SELECT
        DATE_TRUNC('day', tx_timestamp)::DATE                               AS tx_date,
        COUNT(*)                                                            AS tx_count,
        ROUND(SUM(amount), 2)                                               AS total_value_inr,
        ROUND(AVG(amount), 2)                                               AS avg_ticket_inr,
        COUNT(*) FILTER (WHERE transaction_status = 'SUCCESS')              AS success_count,
        COUNT(*) FILTER (WHERE transaction_status = 'FAILED')               AS failed_count
    FROM transactions
    GROUP BY DATE_TRUNC('day', tx_timestamp)::DATE
)
SELECT
    tx_date,
    tx_count,
    total_value_inr,
    avg_ticket_inr,
    success_count,
    failed_count,
    ROUND(
        AVG(tx_count) OVER (ORDER BY tx_date ROWS BETWEEN 6 PRECEDING AND CURRENT ROW),
        1
    )                                                                       AS rolling_7d_avg_count,
    ROUND(
        AVG(total_value_inr) OVER (ORDER BY tx_date ROWS BETWEEN 6 PRECEDING AND CURRENT ROW),
        2
    )                                                                       AS rolling_7d_avg_value_inr
FROM daily_stats
ORDER BY tx_date;


-- -----------------------------------------------------------------------------
-- Q3. Monthly Transaction Trends & Month-over-Month (MoM) Growth Rate
-- Business Question: What is the month-over-month trajectory in transaction
-- volume and monetary value?
-- -----------------------------------------------------------------------------
WITH monthly_stats AS (
    SELECT
        DATE_TRUNC('month', tx_timestamp)::DATE                             AS tx_month,
        COUNT(*)                                                            AS tx_count,
        ROUND(SUM(amount), 2)                                               AS total_value_inr,
        ROUND(AVG(amount), 2)                                               AS avg_ticket_inr
    FROM transactions
    GROUP BY DATE_TRUNC('month', tx_timestamp)::DATE
)
SELECT
    tx_month,
    tx_count,
    total_value_inr,
    avg_ticket_inr,
    LAG(tx_count) OVER (ORDER BY tx_month)                                  AS prev_month_count,
    LAG(total_value_inr) OVER (ORDER BY tx_month)                           AS prev_month_value_inr,
    ROUND(
        100.0 * (tx_count - LAG(tx_count) OVER (ORDER BY tx_month))
        / NULLIF(LAG(tx_count) OVER (ORDER BY tx_month), 0),
        2
    )                                                                       AS mom_volume_growth_pct,
    ROUND(
        100.0 * (total_value_inr - LAG(total_value_inr) OVER (ORDER BY tx_month))
        / NULLIF(LAG(total_value_inr) OVER (ORDER BY tx_month), 0),
        2
    )                                                                       AS mom_value_growth_pct
FROM monthly_stats
ORDER BY tx_month;


-- -----------------------------------------------------------------------------
-- Q4. Week-over-Week (WoW) Growth Rate & Cumulative Running Value
-- Business Question: How fast is weekly transaction activity expanding or
-- contracting, and what is the cumulative gross value over time?
-- -----------------------------------------------------------------------------
WITH weekly_stats AS (
    SELECT
        DATE_TRUNC('week', tx_timestamp)::DATE                              AS tx_week,
        COUNT(*)                                                            AS tx_count,
        ROUND(SUM(amount), 2)                                               AS weekly_value_inr
    FROM transactions
    GROUP BY DATE_TRUNC('week', tx_timestamp)::DATE
)
SELECT
    tx_week,
    tx_count,
    weekly_value_inr,
    ROUND(
        100.0 * (tx_count - LAG(tx_count) OVER (ORDER BY tx_week))
        / NULLIF(LAG(tx_count) OVER (ORDER BY tx_week), 0),
        2
    )                                                                       AS wow_volume_growth_pct,
    ROUND(SUM(weekly_value_inr) OVER (ORDER BY tx_week), 2)                 AS cumulative_value_inr
FROM weekly_stats
ORDER BY tx_week;


-- -----------------------------------------------------------------------------
-- Q5. Weekday vs. Weekend Activity Pattern Analysis
-- Business Question: How do transaction counts, ticket sizes, and failure
-- rates differ between business weekdays and weekends?
-- -----------------------------------------------------------------------------
SELECT
    CASE
        WHEN EXTRACT(ISODOW FROM tx_timestamp) IN (6, 7) THEN 'WEEKEND'
        ELSE 'WEEKDAY'
    END                                                                     AS day_type,
    COUNT(*)                                                                AS tx_count,
    ROUND(SUM(amount), 2)                                                   AS total_value_inr,
    ROUND(AVG(amount), 2)                                                   AS avg_ticket_inr,
    ROUND(
        100.0 * COUNT(*) FILTER (WHERE transaction_status = 'FAILED') / NULLIF(COUNT(*), 0),
        2
    )                                                                       AS failure_rate_pct,
    ROUND(AVG(processing_time_ms), 1)                                       AS avg_processing_ms
FROM transactions
GROUP BY 1
ORDER BY day_type;


-- -----------------------------------------------------------------------------
-- Q6. Transaction Ticket-Size Tier Distribution
-- Business Question: How is transaction volume and total value distributed
-- across micro, retail, mid-value, and high-value payment bands?
-- -----------------------------------------------------------------------------
WITH tiered AS (
    SELECT
        CASE
            WHEN amount < 500 THEN '1. Micro (< INR 500)'
            WHEN amount < 2500 THEN '2. Small (INR 500 - 2,499)'
            WHEN amount < 15000 THEN '3. Medium (INR 2,500 - 14,999)'
            WHEN amount < 50000 THEN '4. High (INR 15,000 - 49,999)'
            ELSE '5. Large (>= INR 50,000)'
        END                                                                 AS amount_tier,
        amount
    FROM transactions
)
SELECT
    amount_tier,
    COUNT(*)                                                                AS tx_count,
    ROUND(100.0 * COUNT(*) / NULLIF(SUM(COUNT(*)) OVER (), 0), 2)           AS volume_share_pct,
    ROUND(SUM(amount), 2)                                                   AS total_value_inr,
    ROUND(100.0 * SUM(amount) / NULLIF(SUM(SUM(amount)) OVER (), 0), 2)     AS value_share_pct
FROM tiered
GROUP BY amount_tier
ORDER BY amount_tier;
