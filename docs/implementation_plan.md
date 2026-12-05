# FINANCEFLOW — Phased Implementation & Verification Plan

## Phase Status Tracker

- [x] **Phase 1 — Planning and Architecture** (In progress: awaiting user review & toolchain setup)
- [ ] **Phase 2 — Data Engineering**
- [ ] **Phase 3 — SQL and Python Analytics**
- [ ] **Phase 4 — Backend (FastAPI + WebSocket + Risk Engine)**
- [ ] **Phase 5 — Frontend (React + TypeScript + Tailwind + Recharts)**
- [ ] **Phase 6 — Power BI Integration & Reporting Layer**
- [ ] **Phase 7 — Testing, Documentation & Finalization**

---

## Detailed Phase Breakdown

### Phase 1 — Planning and Architecture
- Inspect OS, Python, Node.js, Git, and PostgreSQL availability.
- Establish project directory layout, `.env.example`, `.gitignore`.
- Document system architecture, 3NF database design, business requirements, and build plan.
- **Gate:** Confirm Python 3.11+, Node.js 18+, PostgreSQL, and Git are installed before executing Phase 2.

### Phase 2 — Data Engineering
- Create `database/schema.sql`, `database/indexes.sql`, and SQLAlchemy ORM models.
- Build reproducible synthetic data generator (`Faker` + `NumPy`, seeded) generating:
  - ~2,500 synthetic Indian banking customers across Mumbai, Delhi, Bengaluru, Hyderabad, Pune, Chennai, Kolkata, Ahmedabad.
  - ~3,500 bank accounts linked logically to customers.
  - ~250 merchants across 10 realistic categories.
  - **100,000+ historical transactions** spanning 90 days with realistic hourly peaks, weekend patterns, failure/pending rates, refunds, and injected anomalies.
- Build data validation & cleaning pipeline (Pandas + Pydantic) that records invalid rows to `data_quality_logs` and emits a structured quality report.
- Load historical dataset into PostgreSQL and verify row counts and constraints.

### Phase 3 — SQL and Python Analytics
- Author 25+ analytical SQL queries across 5 files:
  - `sql/transaction_analytics.sql`
  - `sql/customer_analytics.sql`
  - `sql/merchant_analytics.sql`
  - `sql/operational_analytics.sql`
  - `sql/risk_analytics.sql`
- Build Python analytics & business insights engine (`backend/app/analytics/`) using Pandas/NumPy + PostgreSQL query execution.
- Validate query outputs and reconciliation against database totals.

### Phase 4 — Backend (FastAPI + Risk Engine + WebSockets)
- Implement FastAPI application with modular routers:
  - `/api/v1/overview`
  - `/api/v1/transactions` (live list, search, filter, sort, pagination, detail)
  - `/api/v1/analytics/transactions`, `/customers`, `/merchants`
  - `/api/v1/risk/summary`, `/alerts`
  - `/api/v1/investigations` (open, update status, notes, outcome, audit history)
  - `/api/v1/insights`
  - `/api/v1/simulation` (start, pause, stop, speed config)
  - `/api/v1/health` (DB, API, WS, stream status, data quality metrics)
- Implement `/ws/transactions` WebSocket broadcaster and background stream loop.
- Run risk scoring engine on historical data and on every incoming live transaction.

### Phase 5 — Frontend (React + Vite + TypeScript + Tailwind + Recharts)
- Build dark-navy institutional financial terminal UI with persistent sidebar & live simulation controls.
- Implement all 8 pages backed 100% by real API/WebSocket data:
  1. Executive Overview
  2. Live Transactions
  3. Transaction Analytics
  4. Risk Monitoring
  5. Customer Analytics
  6. Merchant Analytics
  7. Investigation Center
  8. System Health

### Phase 6 — Microsoft Power BI Integration
- Create PostgreSQL analytical reporting views (`database/views.sql`) tailored for Power BI star-schema consumption.
- Write `powerbi/dax_measures.md` and `powerbi/dashboard_guide.md` covering all 4 executive report pages, DAX formulas, PostgreSQL connection steps, and accurate refresh documentation.

### Phase 7 — Testing & Finalization
- Write and execute `pytest` suite covering generator reproducibility, validator error capture, risk score rules, SQL accuracy, REST endpoints, WebSocket streaming, duplicate handling, and investigation audit logs.
- Finalize `README.md`, `docs/data_dictionary.md`, `docs/api_documentation.md`, `docs/setup_guide.md`, and final project report.
