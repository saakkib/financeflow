-- =============================================================================
-- FINANCEFLOW — Risk & Anomaly Analytics Queries (PostgreSQL)
-- Covers high-risk identification, regional risk, amount outliers, velocity
-- bursts, and merchant category risk concentration.
-- =============================================================================

-- -----------------------------------------------------------------------------
-- Q22. High & Critical Risk Transactions Requiring Investigation
-- Business Question: Which transactions scored >= 60 (HIGH or CRITICAL) and
-- what risk indicators triggered their alert?
-- -----------------------------------------------------------------------------
SELECT
    t.transaction_id,
    t.tx_timestamp,
    t.customer_id,
    c.full_name,
    t.amount,
    t.payment_method,
    t.location_city,
    m.merchant_name,
    m.merchant_category,
    r.risk_score,
    r.risk_level,
    r.triggered_rules,
    r.explanation,
    COALESCE(a.alert_status, 'NO_ALERT')                                    AS alert_status
FROM transactions t
JOIN transaction_risk r ON t.transaction_id = r.transaction_id
JOIN customers c ON t.customer_id = c.customer_id
JOIN merchants m ON t.merchant_id = m.merchant_id
LEFT JOIN transaction_alerts a ON t.transaction_id = a.transaction_id
WHERE r.risk_score >= 60
ORDER BY r.risk_score DESC, t.tx_timestamp DESC
LIMIT 100;


-- -----------------------------------------------------------------------------
-- Q23. Risk Distribution & High-Risk Concentration by City/Region
-- Business Question: Which cities exhibit elevated average risk scores or
-- disproportionate shares of HIGH/CRITICAL risk transactions?
-- -----------------------------------------------------------------------------
SELECT
    t.location_city,
    COUNT(*)                                                                AS total_tx,
    ROUND(AVG(r.risk_score), 2)                                             AS avg_risk_score,
    COUNT(*) FILTER (WHERE r.risk_level = 'LOW')                            AS low_risk_count,
    COUNT(*) FILTER (WHERE r.risk_level = 'MEDIUM')                         AS medium_risk_count,
    COUNT(*) FILTER (WHERE r.risk_level = 'HIGH')                           AS high_risk_count,
    COUNT(*) FILTER (WHERE r.risk_level = 'CRITICAL')                       AS critical_risk_count,
    ROUND(
        100.0 * COUNT(*) FILTER (WHERE r.risk_score >= 60) / NULLIF(COUNT(*), 0),
        2
    )                                                                       AS high_risk_rate_pct
FROM transactions t
JOIN transaction_risk r ON t.transaction_id = r.transaction_id
GROUP BY t.location_city
ORDER BY high_risk_rate_pct DESC, avg_risk_score DESC;


-- -----------------------------------------------------------------------------
-- Q24. Statistical Amount Outliers Relative to Customer Historical Baseline
-- Business Question: Which transactions exceed a customer's historical mean
-- by more than 3 standard deviations (Z-score > 3.0)?
-- -----------------------------------------------------------------------------
WITH customer_baseline AS (
    SELECT
        customer_id,
        AVG(amount)                                                         AS cust_mean_amt,
        STDDEV_POP(amount)                                                  AS cust_std_amt,
        COUNT(*)                                                            AS cust_tx_count
    FROM transactions
    GROUP BY customer_id
    HAVING COUNT(*) >= 10
       AND STDDEV_POP(amount) > 0
)
SELECT
    t.transaction_id,
    t.customer_id,
    t.tx_timestamp,
    t.amount,
    ROUND(cb.cust_mean_amt, 2)                                              AS customer_mean_inr,
    ROUND(cb.cust_std_amt, 2)                                               AS customer_stddev_inr,
    ROUND(((t.amount - cb.cust_mean_amt) / cb.cust_std_amt)::NUMERIC, 2)    AS amount_z_score,
    t.location_city,
    t.payment_method
FROM transactions t
JOIN customer_baseline cb ON t.customer_id = cb.customer_id
WHERE (t.amount - cb.cust_mean_amt) / cb.cust_std_amt > 3.0
ORDER BY amount_z_score DESC
LIMIT 50;


-- -----------------------------------------------------------------------------
-- Q25. Customer Rapid Velocity Burst Detection (<= 5 Minutes Between Txs)
-- Business Question: Which customers executed rapid consecutive transactions
-- within 5 minutes, indicating potential automated or burst activity?
-- -----------------------------------------------------------------------------
WITH tx_gaps AS (
    SELECT
        transaction_id,
        customer_id,
        tx_timestamp,
        amount,
        location_city,
        LAG(tx_timestamp) OVER (PARTITION BY customer_id ORDER BY tx_timestamp) AS prev_tx_ts,
        LAG(location_city) OVER (PARTITION BY customer_id ORDER BY tx_timestamp) AS prev_city
    FROM transactions
)
SELECT
    transaction_id,
    customer_id,
    prev_tx_ts,
    tx_timestamp,
    ROUND(EXTRACT(EPOCH FROM (tx_timestamp - prev_tx_ts))::NUMERIC, 1)      AS gap_seconds,
    amount,
    prev_city,
    location_city,
    CASE WHEN prev_city <> location_city THEN TRUE ELSE FALSE END           AS city_changed
FROM tx_gaps
WHERE prev_tx_ts IS NOT NULL
  AND EXTRACT(EPOCH FROM (tx_timestamp - prev_tx_ts)) <= 300
ORDER BY gap_seconds ASC, amount DESC
LIMIT 50;


-- -----------------------------------------------------------------------------
-- Q26. Risk Concentration by Merchant Category
-- Business Question: Which merchant categories produce the highest volume
-- and percentage of high/critical risk transactions?
-- -----------------------------------------------------------------------------
SELECT
    m.merchant_category,
    m.risk_tier                                                             AS baseline_tier,
    COUNT(t.transaction_id)                                                 AS total_tx,
    ROUND(AVG(r.risk_score), 2)                                             AS avg_risk_score,
    COUNT(*) FILTER (WHERE r.risk_score >= 60)                              AS high_critical_count,
    ROUND(
        100.0 * COUNT(*) FILTER (WHERE r.risk_score >= 60) / NULLIF(COUNT(*), 0),
        2
    )                                                                       AS high_critical_rate_pct,
    ROUND(SUM(CASE WHEN r.risk_score >= 60 THEN t.amount ELSE 0 END), 2)    AS flagged_value_inr,
    RANK() OVER (ORDER BY AVG(r.risk_score) DESC)                           AS risk_rank
FROM merchants m
JOIN transactions t ON m.merchant_id = t.merchant_id
JOIN transaction_risk r ON t.transaction_id = r.transaction_id
GROUP BY m.merchant_category, m.risk_tier
ORDER BY risk_rank;
