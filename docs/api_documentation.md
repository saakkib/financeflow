# FINANCEFLOW — REST & WebSocket API Documentation

Interactive OpenAPI / Swagger UI is available at `http://localhost:8000/docs` when the backend server is running.

---

## 1. Overview & Insights
- **`GET /api/v1/overview?days=90`**
  Returns executive KPIs (`total_transactions`, `total_transaction_value`, `successful_transactions`, `failed_transactions`, `pending_transactions`, `success_rate_pct`, `average_transaction_value`, `average_processing_time_ms`, `open_high_risk_alerts`, `high_risk_transactions`) and chart series (`daily_series`, `status_distribution`, `by_payment_method`, `by_merchant_category`, `by_region`).
- **`GET /api/v1/insights`**
  Computes automated management observations directly from database metrics with correlation-vs-causation caveats.

## 2. Transactions
- **`GET /api/v1/transactions`**
  Query parameters: `search`, `status`, `payment_method`, `channel`, `city`, `min_risk`, `sort_by`, `sort_order`, `page`, `page_size`.
- **`GET /api/v1/transactions/{transaction_id}`**
  Returns full transaction, customer, merchant, 5-factor risk breakdown, and linked alert.
- **`POST /api/v1/transactions/ingest`**
  Validates a JSON transaction payload (`TransactionRecordSchema`), rejects & logs duplicates or referential errors (`HTTP 422`) to `data_quality_logs`, persists valid transactions, and scores risk.

## 3. Analytics & SQL Runner
- **`GET /api/v1/analytics/transactions`** — Daily trends, monthly rollups, 24-hour curve, channel & category comparisons.
- **`GET /api/v1/analytics/customers?search=&limit=50`** — Customer totals, segment breakdown, and top/searchable customers.
- **`GET /api/v1/analytics/customers/{customer_id}`** — Customer profile + recent transaction history.
- **`GET /api/v1/analytics/merchants?category=&limit=50`** — Category performance and merchant leaderboard (volume, value, avg ticket, success/failure/refund rates).
- **`GET /api/v1/analytics/sql-queries`** — Lists all 26 documented PostgreSQL queries (`Q1`–`Q26`).
- **`GET /api/v1/analytics/sql-queries/{query_id}`** — Executes a named PostgreSQL analytical query and returns rows + execution timing.

## 4. Risk Monitoring & Investigation Center
- **`GET /api/v1/risk/summary`** — Risk distribution, daily risk trend, high-risk categories, and customer segments.
- **`GET /api/v1/risk/alerts?severity=&status=&limit=50`** — Priority alert queue.
- **`GET /api/v1/investigations?status=&limit=50`** — Analyst investigation case list.
- **`GET /api/v1/investigations/{investigation_id}`** — Complete case workspace (transaction, risk explanation, customer recent history, immutable audit history).
- **`PATCH /api/v1/investigations/{investigation_id}`** — Updates `status` (`OPEN`, `UNDER_REVIEW`, `ESCALATED`, `RESOLVED`, `FALSE_POSITIVE`), `assigned_analyst`, `outcome`, `analyst_notes`, syncs linked alert, and appends an `investigation_audit_logs` record.

## 5. Simulation Controls & Health
- **`GET /api/v1/simulation/status`**
- **`POST /api/v1/simulation/start`**
- **`POST /api/v1/simulation/pause`**
- **`POST /api/v1/simulation/stop`**
- **`PATCH /api/v1/simulation/config`** (`{ "interval_ms": 1000, "batch_size": 3 }`)
- **`GET /api/v1/health`** — Reports API health, database dialect/connectivity, WebSocket clients, simulator state, processed counts, and recent `data_quality_logs`.

## 6. WebSocket Stream
- **`WS /ws/transactions`**
  Emits `connection_established` on connect and `transactions_batch` JSON payloads whenever the live simulator processes a batch. Supports `"ping"` -> `{"type": "pong"}` keepalive.
