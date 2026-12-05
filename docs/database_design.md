# FINANCEFLOW — Database Design (PostgreSQL)

## 1. Normalization & Design Rationale

FinanceFlow uses a **Third Normal Form (3NF)** relational schema in PostgreSQL.
- **Why 3NF instead of one wide transactions table?**
  1. **Eliminates update anomalies:** Updating a customer's risk segment or city or a merchant's category happens in one row instead of 100,000 transaction rows.
  2. **Separates transactional facts from derived risk/investigation workflows:** `transactions` remains an immutable-style ledger of financial events, while `transaction_risk`, `transaction_alerts`, and `transaction_investigations` evolve as risk rules run and analysts review cases.
  3. **Accurate financial precision:** All monetary values use `NUMERIC(14, 2)` (never `FLOAT`/`DOUBLE PRECISION`, which introduce IEEE-754 rounding errors in financial sums).

---

## 2. Entity-Relationship Diagram

```mermaid
erDiagram
    customers ||--o{ accounts : owns
    customers ||--o{ transactions : initiates
    accounts ||--o{ transactions : debits_or_credits
    merchants ||--o{ transactions : receives
    transactions ||--|| transaction_risk : scored_by
    transactions ||--o| transaction_alerts : triggers
    transaction_alerts ||--o| transaction_investigations : assigned_to
    transaction_investigations ||--o{ investigation_audit_logs : tracks

    customers {
        varchar customer_id PK
        varchar full_name
        varchar email
        varchar phone
        varchar city
        varchar state
        varchar customer_segment
        numeric avg_monthly_spend
        timestamp created_at
        timestamp updated_at
    }

    accounts {
        varchar account_id PK
        varchar customer_id FK
        varchar account_number_masked
        varchar account_type
        varchar currency
        numeric current_balance
        varchar account_status
        timestamp opened_at
        timestamp created_at
        timestamp updated_at
    }

    merchants {
        varchar merchant_id PK
        varchar merchant_name
        varchar merchant_category
        varchar city
        varchar risk_tier
        boolean is_active
        timestamp created_at
        timestamp updated_at
    }

    transactions {
        varchar transaction_id PK
        varchar customer_id FK
        varchar account_id FK
        varchar merchant_id FK
        timestamp tx_timestamp
        numeric amount
        varchar currency
        varchar payment_method
        varchar transaction_type
        varchar location_city
        varchar device_id
        varchar channel
        varchar transaction_status
        integer processing_time_ms
        boolean is_refund
        boolean is_simulated
        timestamp created_at
        timestamp updated_at
    }

    transaction_risk {
        bigserial risk_id PK
        varchar transaction_id FK
        integer risk_score
        varchar risk_level
        numeric amount_anomaly_score
        numeric velocity_score
        numeric location_anomaly_score
        numeric new_device_score
        numeric merchant_risk_score
        jsonb triggered_rules
        text explanation
        timestamp evaluated_at
    }

    transaction_alerts {
        varchar alert_id PK
        varchar transaction_id FK
        varchar customer_id FK
        integer risk_score
        varchar severity
        varchar alert_reason
        varchar alert_status
        timestamp triggered_at
        timestamp updated_at
    }

    transaction_investigations {
        varchar investigation_id PK
        varchar alert_id FK
        varchar transaction_id FK
        varchar assigned_analyst
        varchar status
        varchar outcome
        text analyst_notes
        timestamp opened_at
        timestamp resolved_at
        timestamp updated_at
    }
```

---

## 3. Core Tables & Constraints

1. **`customers`**
   - `customer_id` (`VARCHAR(32)` PK, e.g., `CUST_000001`)
   - `customer_segment` (`CHECK IN ('RETAIL', 'AFFLUENT', 'HNI', 'SME')`)
   - `city` (Mumbai, Delhi, Bengaluru, Hyderabad, Pune, Chennai, Kolkata, Ahmedabad)
2. **`accounts`**
   - `account_id` (`VARCHAR(32)` PK, e.g., `ACC_000001`)
   - `customer_id` FK -> `customers(customer_id)`
   - `account_type` (`CHECK IN ('SAVINGS', 'CURRENT', 'SALARY', 'CREDIT_LINE')`)
   - `account_status` (`CHECK IN ('ACTIVE', 'FROZEN', 'DORMANT', 'CLOSED')`)
3. **`merchants`**
   - `merchant_id` (`VARCHAR(32)` PK, e.g., `MER_00001`)
   - `merchant_category` (e.g., `GROCERIES`, `ECOMMERCE`, `ELECTRONICS`, `TRAVEL`, `UTILITIES`, `FOOD_DINING`, `HEALTHCARE`, `LUXURY_JEWELRY`, `GAMING_DIGITAL`, `FUEL`)
   - `risk_tier` (`CHECK IN ('LOW', 'MEDIUM', 'HIGH')`)
4. **`transactions`**
   - `transaction_id` (`VARCHAR(40)` PK, UUID or deterministic `TXN_...`)
   - `customer_id`, `account_id`, `merchant_id` FKs
   - `tx_timestamp` (`TIMESTAMPTZ`, indexed)
   - `amount` (`NUMERIC(14, 2) CHECK (amount > 0)`)
   - `currency` (`CHAR(3) DEFAULT 'INR'`)
   - `payment_method` (`CHECK IN ('UPI', 'DEBIT_CARD', 'CREDIT_CARD', 'NET_BANKING', 'IMPS', 'NEFT', 'WALLET')`)
   - `transaction_type` (`CHECK IN ('DEBIT', 'CREDIT')`)
   - `channel` (`CHECK IN ('MOBILE', 'WEB', 'POS', 'ATM')`)
   - `transaction_status` (`CHECK IN ('SUCCESS', 'FAILED', 'PENDING')`)
   - `processing_time_ms` (`INTEGER CHECK (processing_time_ms >= 0)`)
   - Note: `risk_score` is normalized into `transaction_risk(risk_score)` and also exposed in reporting views / API DTOs so there is a single source of truth without duplicate mutable state.
5. **`transaction_risk`**
   - 1-to-1 with `transactions(transaction_id)` (`UNIQUE`)
   - `risk_score` (`INTEGER CHECK (risk_score BETWEEN 0 AND 100)`)
   - `risk_level` (`CHECK IN ('LOW', 'MEDIUM', 'HIGH', 'CRITICAL')`)
   - Component scores + `triggered_rules` (`JSONB`) + `explanation` (`TEXT`)
6. **`transaction_alerts`**
   - Created when `risk_score >= 60` (`HIGH` or `CRITICAL`) or severe multi-rule triggers.
   - `severity` (`CHECK IN ('HIGH', 'CRITICAL')`)
   - `alert_status` (`CHECK IN ('OPEN', 'UNDER_REVIEW', 'ESCALATED', 'RESOLVED', 'FALSE_POSITIVE')`)
7. **`transaction_investigations`**
   - Analyst case management tied to `transaction_alerts(alert_id)`.
   - `status` (`CHECK IN ('OPEN', 'UNDER_REVIEW', 'ESCALATED', 'RESOLVED', 'FALSE_POSITIVE')`)
8. **Operational Support Tables**
   - `investigation_audit_logs`: Immutable log of every status transition, note addition, and outcome update (`changed_by`, `previous_status`, `new_status`, `note_snapshot`, `changed_at`).
   - `data_quality_logs`: Records rejected/invalid records during ingestion (`batch_id`, `raw_transaction_id`, `failure_reason`, `raw_payload`, `logged_at`) so bad data is never silently dropped.

---

## 4. Indexing Strategy (`database/indexes.sql`)

High-frequency query paths require targeted indexes:
- `idx_tx_timestamp` on `transactions(tx_timestamp DESC)` — time-series & live feed sorting
- `idx_tx_customer_ts` on `transactions(customer_id, tx_timestamp DESC)` — customer history & velocity window checks
- `idx_tx_account_id` on `transactions(account_id)` — account drill-downs
- `idx_tx_merchant_id` on `transactions(merchant_id)` — merchant analytics
- `idx_tx_status` on `transactions(transaction_status)` — operational failure/pending filtering
- `idx_tx_payment_method` on `transactions(payment_method)` — channel/method aggregation
- `idx_tx_location_city` on `transactions(location_city)` — regional aggregation
- `idx_risk_score` on `transaction_risk(risk_score DESC)` — high-risk filtering
- `idx_alerts_status_triggered` on `transaction_alerts(alert_status, triggered_at DESC)` — alert queue
