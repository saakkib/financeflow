-- =============================================================================
-- FINANCEFLOW — Database Bootstrap & Verification Queries
-- Run after schema.sql, indexes.sql, and Python ingestion_pipeline.py
-- =============================================================================

-- Verify table row counts
SELECT 'customers' AS table_name, COUNT(*) AS row_count FROM customers
UNION ALL
SELECT 'accounts', COUNT(*) FROM accounts
UNION ALL
SELECT 'merchants', COUNT(*) FROM merchants
UNION ALL
SELECT 'transactions', COUNT(*) FROM transactions
UNION ALL
SELECT 'transaction_risk', COUNT(*) FROM transaction_risk
UNION ALL
SELECT 'transaction_alerts', COUNT(*) FROM transaction_alerts
UNION ALL
SELECT 'transaction_investigations', COUNT(*) FROM transaction_investigations
UNION ALL
SELECT 'data_quality_logs', COUNT(*) FROM data_quality_logs;

-- Verify referential integrity (should all return 0 orphan rows)
SELECT COUNT(*) AS orphan_tx_customers
FROM transactions t
LEFT JOIN customers c ON t.customer_id = c.customer_id
WHERE c.customer_id IS NULL;

SELECT COUNT(*) AS orphan_tx_accounts
FROM transactions t
LEFT JOIN accounts a ON t.account_id = a.account_id
WHERE a.account_id IS NULL;

SELECT COUNT(*) AS orphan_tx_merchants
FROM transactions t
LEFT JOIN merchants m ON t.merchant_id = m.merchant_id
WHERE m.merchant_id IS NULL;
