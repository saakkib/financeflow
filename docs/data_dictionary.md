# FINANCEFLOW — Data Dictionary

> All records in FinanceFlow are **100% synthetic** and generated for analytical simulation.

## 1. `customers`
| Column | Type | Constraints | Description |
|---|---|---|---|
| `customer_id` | `VARCHAR(32)` | `PRIMARY KEY` | Synthetic customer identifier (`CUST_000001`). |
| `full_name` | `VARCHAR(120)` | `NOT NULL` | Synthetic Indian customer name (`Faker en_IN`). |
| `email` | `VARCHAR(160)` | `NOT NULL, UNIQUE` | Synthetic non-routable email (`@synthetic-bank.example`). |
| `phone` | `VARCHAR(24)` | `NOT NULL` | Synthetic Indian mobile format (`+91-9XXXXXXXXX`). |
| `city` | `VARCHAR(64)` | `NOT NULL` | Customer's primary/home city. |
| `state` | `VARCHAR(64)` | `NOT NULL` | Indian state corresponding to `city`. |
| `customer_segment` | `VARCHAR(20)` | `CHECK IN ('RETAIL','AFFLUENT','HNI','SME')` | Portfolio tier influencing baseline spending range. |
| `avg_monthly_spend` | `NUMERIC(14,2)` | `>= 0` | Baseline synthetic monthly spending profile (INR). |
| `is_active` | `BOOLEAN` | `NOT NULL` | Account holder active indicator. |
| `created_at` / `updated_at` | `TIMESTAMPTZ` | `NOT NULL` | Record audit timestamps. |

## 2. `accounts`
| Column | Type | Constraints | Description |
|---|---|---|---|
| `account_id` | `VARCHAR(32)` | `PRIMARY KEY` | Synthetic bank account identifier (`ACC_000001`). |
| `customer_id` | `VARCHAR(32)` | `FK -> customers` | Owning customer ID. |
| `account_number_masked` | `VARCHAR(32)` | `NOT NULL` | Masked synthetic account reference (`XXXX-XXXX-1234`). |
| `account_type` | `VARCHAR(20)` | `CHECK IN ('SAVINGS','CURRENT','SALARY','CREDIT_LINE')` | Account classification. |
| `currency` | `CHAR(3)` | `DEFAULT 'INR'` | Account currency code. |
| `current_balance` | `NUMERIC(14,2)` | `>= 0` | Simulated available balance in INR. |
| `account_status` | `VARCHAR(20)` | `CHECK IN ('ACTIVE','FROZEN','DORMANT','CLOSED')` | Operational status of the account. |

## 3. `merchants`
| Column | Type | Constraints | Description |
|---|---|---|---|
| `merchant_id` | `VARCHAR(32)` | `PRIMARY KEY` | Synthetic merchant identifier (`MER_00001`). |
| `merchant_name` | `VARCHAR(140)` | `NOT NULL` | Synthetic merchant display name. |
| `merchant_category` | `VARCHAR(40)` | `CHECK` (10 categories) | `GROCERIES`, `ECOMMERCE`, `ELECTRONICS`, `TRAVEL`, `UTILITIES`, `FOOD_DINING`, `HEALTHCARE`, `LUXURY_JEWELRY`, `GAMING_DIGITAL`, `FUEL`. |
| `city` | `VARCHAR(64)` | `NOT NULL` | Merchant city. |
| `risk_tier` | `VARCHAR(16)` | `CHECK IN ('LOW','MEDIUM','HIGH')` | Baseline category risk classification. |

## 4. `transactions`
| Column | Type | Constraints | Description |
|---|---|---|---|
| `transaction_id` | `VARCHAR(40)` | `PRIMARY KEY` | Unique transaction identifier (`TXN_...`). |
| `customer_id` | `VARCHAR(32)` | `FK -> customers` | Initiating customer. |
| `account_id` | `VARCHAR(32)` | `FK -> accounts` | Account owned by `customer_id`. |
| `merchant_id` | `VARCHAR(32)` | `FK -> merchants` | Counterparty merchant. |
| `tx_timestamp` | `TIMESTAMPTZ` | `NOT NULL, INDEXED` | UTC event timestamp of transaction. |
| `amount` | `NUMERIC(14,2)` | `CHECK (amount > 0)` | Transaction monetary value in INR. |
| `currency` | `CHAR(3)` | `CHECK IN ('INR')` | Currency code (`INR`). |
| `payment_method` | `VARCHAR(24)` | `CHECK` (7 methods) | `UPI`, `DEBIT_CARD`, `CREDIT_CARD`, `NET_BANKING`, `IMPS`, `NEFT`, `WALLET`. |
| `transaction_type` | `VARCHAR(10)` | `CHECK IN ('DEBIT','CREDIT')` | Debit spend or credit/refund flow. |
| `location_city` | `VARCHAR(64)` | `NOT NULL` | Originating city of the transaction. |
| `device_id` | `VARCHAR(64)` | `NOT NULL` | Synthetic device fingerprint identifier. |
| `channel` | `VARCHAR(16)` | `CHECK IN ('MOBILE','WEB','POS','ATM')` | Access channel. |
| `transaction_status` | `VARCHAR(16)` | `CHECK IN ('SUCCESS','FAILED','PENDING')` | Settlement outcome. |
| `processing_time_ms` | `INTEGER` | `CHECK (>= 0)` | End-to-end processing latency in milliseconds. |
| `is_refund` | `BOOLEAN` | `DEFAULT FALSE` | True if transaction represents a merchant refund. |
| `is_simulated` | `BOOLEAN` | `DEFAULT TRUE` | Explicitly flags synthetic/simulated origin. |

## 5. `transaction_risk`
| Column | Type | Description |
|---|---|---|
| `risk_id` | `BIGSERIAL PK` | Surrogate primary key. |
| `transaction_id` | `VARCHAR(40) UNIQUE FK` | Scored transaction reference. |
| `risk_score` | `INTEGER (0–100)` | Composite simulated analytical score. |
| `risk_level` | `VARCHAR(16)` | `LOW` (0–29), `MEDIUM` (30–59), `HIGH` (60–79), `CRITICAL` (80–100). |
| `*_score` | `NUMERIC(5,2)` | Individual contributions: `amount_anomaly_score`, `velocity_score`, `location_anomaly_score`, `new_device_score`, `merchant_risk_score`. |
| `triggered_rules` | `JSONB` | Array of activated rule codes. |
| `explanation` | `TEXT` | Human-readable rationale for analyst review. |

## 6. `transaction_alerts`, `transaction_investigations`, `investigation_audit_logs`, `data_quality_logs`
- **`transaction_alerts`**: Created automatically for `risk_score >= 60` with `severity` (`HIGH` / `CRITICAL`) and synced `alert_status`.
- **`transaction_investigations`**: Case record with `assigned_analyst`, `status` (`OPEN`, `UNDER_REVIEW`, `ESCALATED`, `RESOLVED`, `FALSE_POSITIVE`), `outcome`, `analyst_notes`, `opened_at`, `resolved_at`.
- **`investigation_audit_logs`**: Immutable append-only audit trail of every status change or analyst note update.
- **`data_quality_logs`**: Quarantined record log capturing validation failures (`MISSING_FIELD`, `DUPLICATE_TRANSACTION`, `INVALID_AMOUNT`, `INVALID_TIMESTAMP`, `REFERENTIAL_INTEGRITY`, `SCHEMA_VALIDATION`).
