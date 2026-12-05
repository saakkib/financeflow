-- =============================================================================
-- FINANCEFLOW — PostgreSQL Analytical Views for Microsoft Power BI
-- Provides denormalized, BI-friendly reporting views over the 3NF schema.
-- =============================================================================

-- 1. Main Power BI Fact View (Transactions + Risk + Merchant + Customer)
CREATE OR REPLACE VIEW vw_powerbi_transactions AS
SELECT
    t.transaction_id,
    t.tx_timestamp,
    DATE_TRUNC('day', t.tx_timestamp)::DATE          AS tx_date,
    EXTRACT(HOUR FROM t.tx_timestamp)::INTEGER       AS tx_hour,
    TO_CHAR(t.tx_timestamp, 'YYYY-MM')               AS tx_month,
    CASE WHEN EXTRACT(ISODOW FROM t.tx_timestamp) IN (6, 7) THEN 'Weekend' ELSE 'Weekday' END
                                                     AS day_type,
    t.amount,
    t.currency,
    t.payment_method,
    t.transaction_type,
    t.channel,
    t.location_city,
    t.transaction_status,
    t.processing_time_ms,
    t.is_refund,
    t.is_simulated,
    t.customer_id,
    c.full_name                                      AS customer_name,
    c.city                                           AS customer_home_city,
    c.customer_segment,
    t.account_id,
    t.merchant_id,
    m.merchant_name,
    m.merchant_category,
    m.risk_tier                                      AS merchant_risk_tier,
    COALESCE(r.risk_score, 0)                        AS risk_score,
    COALESCE(r.risk_level, 'LOW')                    AS risk_level,
    COALESCE(a.alert_status, 'NONE')                 AS alert_status,
    a.severity                                       AS alert_severity
FROM transactions t
JOIN customers c ON t.customer_id = c.customer_id
JOIN merchants m ON t.merchant_id = m.merchant_id
LEFT JOIN transaction_risk r ON t.transaction_id = r.transaction_id
LEFT JOIN transaction_alerts a ON t.transaction_id = a.transaction_id;

-- 2. Daily Executive KPI Summary View
CREATE OR REPLACE VIEW vw_powerbi_daily_kpis AS
SELECT
    DATE_TRUNC('day', t.tx_timestamp)::DATE          AS tx_date,
    COUNT(*)                                         AS total_transactions,
    ROUND(SUM(t.amount), 2)                          AS total_value_inr,
    ROUND(AVG(t.amount), 2)                          AS avg_ticket_inr,
    COUNT(*) FILTER (WHERE t.transaction_status = 'SUCCESS') AS success_count,
    COUNT(*) FILTER (WHERE t.transaction_status = 'FAILED')  AS failed_count,
    COUNT(*) FILTER (WHERE t.transaction_status = 'PENDING') AS pending_count,
    ROUND(AVG(t.processing_time_ms), 1)              AS avg_processing_ms,
    COUNT(*) FILTER (WHERE COALESCE(r.risk_score, 0) >= 60)  AS high_risk_count
FROM transactions t
LEFT JOIN transaction_risk r ON t.transaction_id = r.transaction_id
GROUP BY DATE_TRUNC('day', t.tx_timestamp)::DATE;
