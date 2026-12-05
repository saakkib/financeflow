-- =============================================================================
-- FINANCEFLOW — Normalized PostgreSQL Schema (3NF)
-- Independent portfolio project; synthetic financial data only.
-- =============================================================================

-- Trigger function to automatically maintain updated_at timestamps
CREATE OR REPLACE FUNCTION set_updated_at()
RETURNS TRIGGER AS $$
BEGIN
    NEW.updated_at = NOW();
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

-- -----------------------------------------------------------------------------
-- 1. CUSTOMERS
-- -----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS customers (
    customer_id         VARCHAR(32) PRIMARY KEY,
    full_name           VARCHAR(120) NOT NULL,
    email               VARCHAR(160) NOT NULL UNIQUE,
    phone               VARCHAR(24) NOT NULL,
    city                VARCHAR(64) NOT NULL,
    state               VARCHAR(64) NOT NULL,
    customer_segment    VARCHAR(20) NOT NULL
                        CHECK (customer_segment IN ('RETAIL', 'AFFLUENT', 'HNI', 'SME')),
    avg_monthly_spend   NUMERIC(14, 2) NOT NULL DEFAULT 0.00
                        CHECK (avg_monthly_spend >= 0),
    is_active           BOOLEAN NOT NULL DEFAULT TRUE,
    created_at          TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at          TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

DROP TRIGGER IF EXISTS trg_customers_updated_at ON customers;
CREATE TRIGGER trg_customers_updated_at
    BEFORE UPDATE ON customers
    FOR EACH ROW EXECUTE FUNCTION set_updated_at();

-- -----------------------------------------------------------------------------
-- 2. ACCOUNTS
-- -----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS accounts (
    account_id              VARCHAR(32) PRIMARY KEY,
    customer_id             VARCHAR(32) NOT NULL REFERENCES customers(customer_id) ON DELETE RESTRICT,
    account_number_masked   VARCHAR(32) NOT NULL,
    account_type            VARCHAR(20) NOT NULL
                            CHECK (account_type IN ('SAVINGS', 'CURRENT', 'SALARY', 'CREDIT_LINE')),
    currency                CHAR(3) NOT NULL DEFAULT 'INR'
                            CHECK (currency IN ('INR')),
    current_balance         NUMERIC(14, 2) NOT NULL DEFAULT 0.00
                            CHECK (current_balance >= 0),
    account_status          VARCHAR(20) NOT NULL DEFAULT 'ACTIVE'
                            CHECK (account_status IN ('ACTIVE', 'FROZEN', 'DORMANT', 'CLOSED')),
    opened_at               TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    created_at              TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at              TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

DROP TRIGGER IF EXISTS trg_accounts_updated_at ON accounts;
CREATE TRIGGER trg_accounts_updated_at
    BEFORE UPDATE ON accounts
    FOR EACH ROW EXECUTE FUNCTION set_updated_at();

-- -----------------------------------------------------------------------------
-- 3. MERCHANTS
-- -----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS merchants (
    merchant_id         VARCHAR(32) PRIMARY KEY,
    merchant_name       VARCHAR(140) NOT NULL,
    merchant_category   VARCHAR(40) NOT NULL
                        CHECK (merchant_category IN (
                            'GROCERIES', 'ECOMMERCE', 'ELECTRONICS', 'TRAVEL',
                            'UTILITIES', 'FOOD_DINING', 'HEALTHCARE',
                            'LUXURY_JEWELRY', 'GAMING_DIGITAL', 'FUEL'
                        )),
    city                VARCHAR(64) NOT NULL,
    risk_tier           VARCHAR(16) NOT NULL DEFAULT 'LOW'
                        CHECK (risk_tier IN ('LOW', 'MEDIUM', 'HIGH')),
    is_active           BOOLEAN NOT NULL DEFAULT TRUE,
    created_at          TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at          TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

DROP TRIGGER IF EXISTS trg_merchants_updated_at ON merchants;
CREATE TRIGGER trg_merchants_updated_at
    BEFORE UPDATE ON merchants
    FOR EACH ROW EXECUTE FUNCTION set_updated_at();

-- -----------------------------------------------------------------------------
-- 4. TRANSACTIONS (Immutable Financial Event Ledger)
-- -----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS transactions (
    transaction_id      VARCHAR(40) PRIMARY KEY,
    customer_id         VARCHAR(32) NOT NULL REFERENCES customers(customer_id) ON DELETE RESTRICT,
    account_id          VARCHAR(32) NOT NULL REFERENCES accounts(account_id) ON DELETE RESTRICT,
    merchant_id         VARCHAR(32) NOT NULL REFERENCES merchants(merchant_id) ON DELETE RESTRICT,
    tx_timestamp        TIMESTAMPTZ NOT NULL,
    amount              NUMERIC(14, 2) NOT NULL CHECK (amount > 0),
    currency            CHAR(3) NOT NULL DEFAULT 'INR' CHECK (currency IN ('INR')),
    payment_method      VARCHAR(24) NOT NULL
                        CHECK (payment_method IN (
                            'UPI', 'DEBIT_CARD', 'CREDIT_CARD',
                            'NET_BANKING', 'IMPS', 'NEFT', 'WALLET'
                        )),
    transaction_type    VARCHAR(10) NOT NULL
                        CHECK (transaction_type IN ('DEBIT', 'CREDIT')),
    location_city       VARCHAR(64) NOT NULL,
    device_id           VARCHAR(64) NOT NULL,
    channel             VARCHAR(16) NOT NULL
                        CHECK (channel IN ('MOBILE', 'WEB', 'POS', 'ATM')),
    transaction_status  VARCHAR(16) NOT NULL
                        CHECK (transaction_status IN ('SUCCESS', 'FAILED', 'PENDING')),
    processing_time_ms  INTEGER NOT NULL CHECK (processing_time_ms >= 0),
    is_refund           BOOLEAN NOT NULL DEFAULT FALSE,
    is_simulated        BOOLEAN NOT NULL DEFAULT TRUE,
    created_at          TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at          TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

DROP TRIGGER IF EXISTS trg_transactions_updated_at ON transactions;
CREATE TRIGGER trg_transactions_updated_at
    BEFORE UPDATE ON transactions
    FOR EACH ROW EXECUTE FUNCTION set_updated_at();

-- -----------------------------------------------------------------------------
-- 5. TRANSACTION RISK (Explainable Rule-Based Risk Scoring)
-- -----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS transaction_risk (
    risk_id                 BIGSERIAL PRIMARY KEY,
    transaction_id          VARCHAR(40) NOT NULL UNIQUE
                            REFERENCES transactions(transaction_id) ON DELETE CASCADE,
    risk_score              INTEGER NOT NULL CHECK (risk_score BETWEEN 0 AND 100),
    risk_level              VARCHAR(16) NOT NULL
                            CHECK (risk_level IN ('LOW', 'MEDIUM', 'HIGH', 'CRITICAL')),
    amount_anomaly_score    NUMERIC(5, 2) NOT NULL DEFAULT 0.00,
    velocity_score          NUMERIC(5, 2) NOT NULL DEFAULT 0.00,
    location_anomaly_score  NUMERIC(5, 2) NOT NULL DEFAULT 0.00,
    new_device_score        NUMERIC(5, 2) NOT NULL DEFAULT 0.00,
    merchant_risk_score     NUMERIC(5, 2) NOT NULL DEFAULT 0.00,
    triggered_rules         JSONB NOT NULL DEFAULT '[]'::jsonb,
    explanation             TEXT NOT NULL,
    evaluated_at            TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    created_at              TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at              TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

DROP TRIGGER IF EXISTS trg_transaction_risk_updated_at ON transaction_risk;
CREATE TRIGGER trg_transaction_risk_updated_at
    BEFORE UPDATE ON transaction_risk
    FOR EACH ROW EXECUTE FUNCTION set_updated_at();

-- -----------------------------------------------------------------------------
-- 6. TRANSACTION ALERTS (Generated for High & Critical Risk Scores)
-- -----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS transaction_alerts (
    alert_id        VARCHAR(40) PRIMARY KEY,
    transaction_id  VARCHAR(40) NOT NULL UNIQUE
                    REFERENCES transactions(transaction_id) ON DELETE CASCADE,
    customer_id     VARCHAR(32) NOT NULL REFERENCES customers(customer_id) ON DELETE RESTRICT,
    risk_score      INTEGER NOT NULL CHECK (risk_score BETWEEN 0 AND 100),
    severity        VARCHAR(16) NOT NULL CHECK (severity IN ('HIGH', 'CRITICAL')),
    alert_reason    TEXT NOT NULL,
    alert_status    VARCHAR(24) NOT NULL DEFAULT 'OPEN'
                    CHECK (alert_status IN ('OPEN', 'UNDER_REVIEW', 'ESCALATED', 'RESOLVED', 'FALSE_POSITIVE')),
    triggered_at    TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    created_at      TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at      TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

DROP TRIGGER IF EXISTS trg_transaction_alerts_updated_at ON transaction_alerts;
CREATE TRIGGER trg_transaction_alerts_updated_at
    BEFORE UPDATE ON transaction_alerts
    FOR EACH ROW EXECUTE FUNCTION set_updated_at();

-- -----------------------------------------------------------------------------
-- 7. TRANSACTION INVESTIGATIONS (Analyst Case Workflow)
-- -----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS transaction_investigations (
    investigation_id    VARCHAR(40) PRIMARY KEY,
    alert_id            VARCHAR(40) NOT NULL UNIQUE
                        REFERENCES transaction_alerts(alert_id) ON DELETE CASCADE,
    transaction_id      VARCHAR(40) NOT NULL
                        REFERENCES transactions(transaction_id) ON DELETE CASCADE,
    assigned_analyst    VARCHAR(80) NOT NULL DEFAULT 'Unassigned',
    status              VARCHAR(24) NOT NULL DEFAULT 'OPEN'
                        CHECK (status IN ('OPEN', 'UNDER_REVIEW', 'ESCALATED', 'RESOLVED', 'FALSE_POSITIVE')),
    outcome             VARCHAR(64),
    analyst_notes       TEXT NOT NULL DEFAULT '',
    opened_at           TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    resolved_at         TIMESTAMPTZ,
    created_at          TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at          TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

DROP TRIGGER IF EXISTS trg_transaction_investigations_updated_at ON transaction_investigations;
CREATE TRIGGER trg_transaction_investigations_updated_at
    BEFORE UPDATE ON transaction_investigations
    FOR EACH ROW EXECUTE FUNCTION set_updated_at();

-- -----------------------------------------------------------------------------
-- 8. INVESTIGATION AUDIT LOGS (Immutable Analyst Action History)
-- -----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS investigation_audit_logs (
    audit_id            BIGSERIAL PRIMARY KEY,
    investigation_id    VARCHAR(40) NOT NULL
                        REFERENCES transaction_investigations(investigation_id) ON DELETE CASCADE,
    changed_by          VARCHAR(80) NOT NULL,
    previous_status     VARCHAR(24),
    new_status          VARCHAR(24) NOT NULL,
    action_type         VARCHAR(32) NOT NULL,
    note_snapshot       TEXT,
    changed_at          TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- -----------------------------------------------------------------------------
-- 9. DATA QUALITY LOGS (Quarantined Validation Failures)
-- -----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS data_quality_logs (
    quality_log_id      BIGSERIAL PRIMARY KEY,
    batch_id            VARCHAR(64) NOT NULL,
    raw_transaction_id  VARCHAR(64),
    failure_category    VARCHAR(48) NOT NULL,
    failure_reason      TEXT NOT NULL,
    raw_payload         JSONB,
    logged_at           TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
