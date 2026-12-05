-- =============================================================================
-- FINANCEFLOW — Operational Analytics Queries (PostgreSQL)
-- Covers success/failure/pending splits, channel SLAs, latency, and peak hours.
-- =============================================================================

-- -----------------------------------------------------------------------------
-- Q17. Overall Transaction Status Breakdown (Success, Failed, Pending)
-- Business Question: What percentage of transactions succeed, fail, or
-- remain pending, and how much monetary value sits in each state?
-- -----------------------------------------------------------------------------
SELECT
    transaction_status,
    COUNT(*)                                                                AS tx_count,
    ROUND(100.0 * COUNT(*) / NULLIF(SUM(COUNT(*)) OVER (), 0), 2)           AS count_pct,
    ROUND(SUM(amount), 2)                                                   AS total_value_inr,
    ROUND(100.0 * SUM(amount) / NULLIF(SUM(SUM(amount)) OVER (), 0), 2)     AS value_pct,
    ROUND(AVG(processing_time_ms), 1)                                       AS avg_processing_ms
FROM transactions
GROUP BY transaction_status
ORDER BY tx_count DESC;


-- -----------------------------------------------------------------------------
-- Q18. Payment Method Performance & Failure Concentration
-- Business Question: Which payment methods handle the largest volume, and
-- which exhibit the highest failure and pending rates?
-- -----------------------------------------------------------------------------
SELECT
    payment_method,
    COUNT(*)                                                                AS total_tx,
    ROUND(SUM(amount), 2)                                                   AS total_value_inr,
    ROUND(
        100.0 * COUNT(*) FILTER (WHERE transaction_status = 'SUCCESS') / NULLIF(COUNT(*), 0),
        2
    )                                                                       AS success_rate_pct,
    ROUND(
        100.0 * COUNT(*) FILTER (WHERE transaction_status = 'FAILED') / NULLIF(COUNT(*), 0),
        2
    )                                                                       AS failure_rate_pct,
    ROUND(
        100.0 * COUNT(*) FILTER (WHERE transaction_status = 'PENDING') / NULLIF(COUNT(*), 0),
        2
    )                                                                       AS pending_rate_pct,
    ROUND(AVG(processing_time_ms), 1)                                       AS avg_latency_ms
FROM transactions
GROUP BY payment_method
ORDER BY failure_rate_pct DESC, total_tx DESC;


-- -----------------------------------------------------------------------------
-- Q19. Channel Latency & P95 Processing Performance
-- Business Question: How do MOBILE, WEB, POS, and ATM compare on median and
-- 95th-percentile (P95) processing duration?
-- -----------------------------------------------------------------------------
SELECT
    channel,
    COUNT(*)                                                                AS total_tx,
    ROUND(AVG(processing_time_ms), 1)                                       AS avg_ms,
    ROUND(
        PERCENTILE_CONT(0.50) WITHIN GROUP (ORDER BY processing_time_ms)::NUMERIC,
        1
    )                                                                       AS p50_ms,
    ROUND(
        PERCENTILE_CONT(0.95) WITHIN GROUP (ORDER BY processing_time_ms)::NUMERIC,
        1
    )                                                                       AS p95_ms,
    ROUND(
        100.0 * COUNT(*) FILTER (WHERE transaction_status = 'FAILED') / NULLIF(COUNT(*), 0),
        2
    )                                                                       AS failure_rate_pct
FROM transactions
GROUP BY channel
ORDER BY total_tx DESC;


-- -----------------------------------------------------------------------------
-- Q20. Hourly Activity Curve & Peak-Hour Failure Analysis
-- Business Question: Which hours of the day carry peak transaction load,
-- and do failure rates or latencies rise during peak hours?
-- -----------------------------------------------------------------------------
SELECT
    EXTRACT(HOUR FROM tx_timestamp)::INTEGER                                AS hour_of_day,
    COUNT(*)                                                                AS tx_count,
    ROUND(100.0 * COUNT(*) / NULLIF(SUM(COUNT(*)) OVER (), 0), 2)           AS volume_share_pct,
    ROUND(SUM(amount), 2)                                                   AS total_value_inr,
    ROUND(
        100.0 * COUNT(*) FILTER (WHERE transaction_status = 'FAILED') / NULLIF(COUNT(*), 0),
        2
    )                                                                       AS failure_rate_pct,
    ROUND(AVG(processing_time_ms), 1)                                       AS avg_latency_ms,
    RANK() OVER (ORDER BY COUNT(*) DESC)                                    AS busy_hour_rank
FROM transactions
GROUP BY EXTRACT(HOUR FROM tx_timestamp)::INTEGER
ORDER BY hour_of_day;


-- -----------------------------------------------------------------------------
-- Q21. Pending Transactions & Latency SLA Breach (> 2,000 ms) Analysis
-- Business Question: How many transactions breach the 2-second latency SLA,
-- and which payment methods account for most pending/slow transactions?
-- -----------------------------------------------------------------------------
SELECT
    payment_method,
    channel,
    COUNT(*)                                                                AS total_tx,
    COUNT(*) FILTER (WHERE processing_time_ms > 2000)                       AS sla_breach_count,
    ROUND(
        100.0 * COUNT(*) FILTER (WHERE processing_time_ms > 2000) / NULLIF(COUNT(*), 0),
        2
    )                                                                       AS sla_breach_pct,
    COUNT(*) FILTER (WHERE transaction_status = 'PENDING')                  AS pending_count
FROM transactions
GROUP BY payment_method, channel
HAVING COUNT(*) >= 50
ORDER BY sla_breach_pct DESC, sla_breach_count DESC;
