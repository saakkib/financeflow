-- =============================================================================
-- FINANCEFLOW — Merchant Analytics Queries (PostgreSQL)
-- Covers top merchants, failure rates, category wallet share, and refunds.
-- =============================================================================

-- -----------------------------------------------------------------------------
-- Q12. Top 20 Merchants by Settled Revenue & Transaction Volume
-- Business Question: Which merchants generate the highest successful payment
-- value and transaction volume?
-- -----------------------------------------------------------------------------
WITH merchant_perf AS (
    SELECT
        m.merchant_id,
        m.merchant_name,
        m.merchant_category,
        m.city,
        m.risk_tier,
        COUNT(t.transaction_id)                                             AS total_tx,
        COUNT(*) FILTER (WHERE t.transaction_status = 'SUCCESS')            AS success_tx,
        ROUND(SUM(CASE WHEN t.transaction_status = 'SUCCESS' THEN t.amount ELSE 0 END), 2)
                                                                            AS settled_revenue_inr,
        ROUND(AVG(t.amount), 2)                                             AS avg_ticket_inr
    FROM merchants m
    JOIN transactions t ON m.merchant_id = t.merchant_id
    GROUP BY m.merchant_id, m.merchant_name, m.merchant_category, m.city, m.risk_tier
)
SELECT
    DENSE_RANK() OVER (ORDER BY settled_revenue_inr DESC)                   AS revenue_rank,
    merchant_id,
    merchant_name,
    merchant_category,
    city,
    risk_tier,
    total_tx,
    success_tx,
    settled_revenue_inr,
    avg_ticket_inr
FROM merchant_perf
ORDER BY revenue_rank
LIMIT 20;


-- -----------------------------------------------------------------------------
-- Q13. Merchant Failure Rates & Reliability Ranking
-- Business Question: Which high-volume merchants experience the highest
-- transaction failure rates (minimum 100 transactions)?
-- -----------------------------------------------------------------------------
SELECT
    m.merchant_id,
    m.merchant_name,
    m.merchant_category,
    m.city,
    COUNT(t.transaction_id)                                                 AS total_tx,
    COUNT(*) FILTER (WHERE t.transaction_status = 'FAILED')                 AS failed_tx,
    COUNT(*) FILTER (WHERE t.transaction_status = 'PENDING')                AS pending_tx,
    ROUND(
        100.0 * COUNT(*) FILTER (WHERE t.transaction_status = 'FAILED') / NULLIF(COUNT(*), 0),
        2
    )                                                                       AS failure_rate_pct,
    ROUND(AVG(t.processing_time_ms), 1)                                     AS avg_processing_ms
FROM merchants m
JOIN transactions t ON m.merchant_id = t.merchant_id
GROUP BY m.merchant_id, m.merchant_name, m.merchant_category, m.city
HAVING COUNT(t.transaction_id) >= 100
ORDER BY failure_rate_pct DESC, total_tx DESC
LIMIT 20;


-- -----------------------------------------------------------------------------
-- Q14. Merchant Category Performance & Share of Total Wallet
-- Business Question: How do merchant categories rank by volume, settled
-- value, average ticket size, and share of total platform value?
-- -----------------------------------------------------------------------------
WITH cat_metrics AS (
    SELECT
        m.merchant_category,
        COUNT(t.transaction_id)                                             AS tx_count,
        ROUND(SUM(t.amount), 2)                                             AS gross_value_inr,
        ROUND(AVG(t.amount), 2)                                             AS avg_ticket_inr,
        ROUND(
            100.0 * COUNT(*) FILTER (WHERE t.transaction_status = 'SUCCESS') / NULLIF(COUNT(*), 0),
            2
        )                                                                   AS success_rate_pct,
        ROUND(
            100.0 * COUNT(*) FILTER (WHERE t.is_refund = TRUE) / NULLIF(COUNT(*), 0),
            2
        )                                                                   AS refund_rate_pct
    FROM merchants m
    JOIN transactions t ON m.merchant_id = t.merchant_id
    GROUP BY m.merchant_category
)
SELECT
    RANK() OVER (ORDER BY gross_value_inr DESC)                             AS value_rank,
    merchant_category,
    tx_count,
    gross_value_inr,
    ROUND(100.0 * gross_value_inr / NULLIF(SUM(gross_value_inr) OVER (), 0), 2)
                                                                            AS wallet_share_pct,
    avg_ticket_inr,
    success_rate_pct,
    refund_rate_pct
FROM cat_metrics
ORDER BY value_rank;


-- -----------------------------------------------------------------------------
-- Q15. Merchant Category Monthly Revenue Trends & MoM Change
-- Business Question: How is gross payment volume shifting month-over-month
-- within each merchant category?
-- -----------------------------------------------------------------------------
WITH cat_monthly AS (
    SELECT
        m.merchant_category,
        DATE_TRUNC('month', t.tx_timestamp)::DATE                           AS tx_month,
        COUNT(t.transaction_id)                                             AS tx_count,
        ROUND(SUM(t.amount), 2)                                             AS monthly_value_inr
    FROM merchants m
    JOIN transactions t ON m.merchant_id = t.merchant_id
    WHERE t.transaction_status = 'SUCCESS'
    GROUP BY m.merchant_category, DATE_TRUNC('month', t.tx_timestamp)::DATE
)
SELECT
    merchant_category,
    tx_month,
    tx_count,
    monthly_value_inr,
    LAG(monthly_value_inr) OVER (
        PARTITION BY merchant_category ORDER BY tx_month
    )                                                                       AS prev_month_value_inr,
    ROUND(
        100.0 * (
            monthly_value_inr - LAG(monthly_value_inr) OVER (
                PARTITION BY merchant_category ORDER BY tx_month
            )
        ) / NULLIF(
            LAG(monthly_value_inr) OVER (PARTITION BY merchant_category ORDER BY tx_month),
            0
        ),
        2
    )                                                                       AS mom_change_pct
FROM cat_monthly
ORDER BY merchant_category, tx_month;


-- -----------------------------------------------------------------------------
-- Q16. Refund Concentration by Merchant
-- Business Question: Which merchants have the highest refund counts and
-- refund-to-volume ratios?
-- -----------------------------------------------------------------------------
SELECT
    m.merchant_id,
    m.merchant_name,
    m.merchant_category,
    COUNT(t.transaction_id)                                                 AS total_tx,
    COUNT(*) FILTER (WHERE t.is_refund = TRUE)                              AS refund_tx,
    ROUND(COALESCE(SUM(t.amount) FILTER (WHERE t.is_refund = TRUE), 0), 2)  AS refund_value_inr,
    ROUND(
        100.0 * COUNT(*) FILTER (WHERE t.is_refund = TRUE) / NULLIF(COUNT(*), 0),
        2
    )                                                                       AS refund_rate_pct
FROM merchants m
JOIN transactions t ON m.merchant_id = t.merchant_id
GROUP BY m.merchant_id, m.merchant_name, m.merchant_category
HAVING COUNT(*) FILTER (WHERE t.is_refund = TRUE) > 0
ORDER BY refund_rate_pct DESC, refund_tx DESC
LIMIT 20;
