-- =============================================================================
-- FINANCEFLOW — PostgreSQL Performance Indexes
-- =============================================================================

-- Transactions: high-frequency operational & analytical access paths
CREATE INDEX IF NOT EXISTS idx_tx_timestamp
    ON transactions (tx_timestamp DESC);

CREATE INDEX IF NOT EXISTS idx_tx_customer_id
    ON transactions (customer_id);

CREATE INDEX IF NOT EXISTS idx_tx_customer_ts
    ON transactions (customer_id, tx_timestamp DESC);

CREATE INDEX IF NOT EXISTS idx_tx_account_id
    ON transactions (account_id);

CREATE INDEX IF NOT EXISTS idx_tx_merchant_id
    ON transactions (merchant_id);

CREATE INDEX IF NOT EXISTS idx_tx_status
    ON transactions (transaction_status);

CREATE INDEX IF NOT EXISTS idx_tx_payment_method
    ON transactions (payment_method);

CREATE INDEX IF NOT EXISTS idx_tx_channel
    ON transactions (channel);

CREATE INDEX IF NOT EXISTS idx_tx_location_city
    ON transactions (location_city);

-- Accounts & Merchants lookups
CREATE INDEX IF NOT EXISTS idx_accounts_customer_id
    ON accounts (customer_id);

CREATE INDEX IF NOT EXISTS idx_merchants_category
    ON merchants (merchant_category);

-- Risk & Alert Monitoring
CREATE INDEX IF NOT EXISTS idx_risk_score
    ON transaction_risk (risk_score DESC);

CREATE INDEX IF NOT EXISTS idx_risk_level
    ON transaction_risk (risk_level);

CREATE INDEX IF NOT EXISTS idx_alerts_status_triggered
    ON transaction_alerts (alert_status, triggered_at DESC);

CREATE INDEX IF NOT EXISTS idx_alerts_customer_id
    ON transaction_alerts (customer_id);

-- Investigations & Audit Trail
CREATE INDEX IF NOT EXISTS idx_inv_status
    ON transaction_investigations (status);

CREATE INDEX IF NOT EXISTS idx_inv_audit_investigation_id
    ON investigation_audit_logs (investigation_id, changed_at DESC);

-- Data Quality Monitoring
CREATE INDEX IF NOT EXISTS idx_dq_logged_at
    ON data_quality_logs (logged_at DESC);
