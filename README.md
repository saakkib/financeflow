# FINANCEFLOW — Real-Time Financial Transaction Intelligence & Analytics Platform

> **Disclaimer:** FinanceFlow is an independent educational and portfolio project inspired by enterprise banking transaction monitoring workflows. All customers, accounts, merchants, and transactions are **100% synthetic**. It is not affiliated with, endorsed by, or connected to JPMorgan Chase or any other financial institution.

---

## 1. Project Overview

FinanceFlow simulates the end-to-end operations of a modern banking payment monitoring and risk intelligence platform. It continuously ingests, validates, stores, scores, analyzes, and visualizes Indian banking-style financial transactions (`INR`) across digital payment rails (`UPI`, `DEBIT_CARD`, `CREDIT_CARD`, `NET_BANKING`, `IMPS`, `NEFT`, `WALLET`).

### Business Problem
Payment operations and financial risk analysts must answer critical questions in real time without relying on static spreadsheets:
- What is current transaction throughput, gross value, and success vs. failure rate?
- Which payment rails or channels exhibit elevated failure rates or latency SLA breaches?
- Which merchants and categories drive transaction volume, value, and refunds?
- Which transactions exhibit anomalous amount spikes, velocity bursts, unfamiliar locations, or new devices?
- How do analysts triage, document, and audit flagged alerts?

### Core Objectives
1. Generate and validate a reproducible **100,000+ transaction** historical dataset in INR, plus continuous real-time simulated streaming.
2. Enforce strict data quality checks—quarantining invalid or duplicate records in `data_quality_logs` rather than silently discarding them.
3. Deliver **26 advanced PostgreSQL analytical queries** (CTEs, window functions, `RANK`, `DENSE_RANK`, `LAG`, `DATE_TRUNC`, `PERCENTILE_CONT`, `STDDEV_POP`) and Python/Pandas analytics modules.
4. Provide an **explainable 0–100 rule-based risk engine** that separates statistical anomalies/alerts from confirmed fraud.
5. Present an institutional dark-navy **React + TypeScript** terminal with live WebSocket updates and full investigation case management.
6. Support **Microsoft Power BI** executive reporting via PostgreSQL reporting views and documented DAX measures.

---

## 2. System Architecture

```
Synthetic Data Generator (Faker + NumPy, Seeded)
        |
        v
Data Validation & Cleaning (Pandas + Pydantic) ---> data_quality_logs (Quarantine)
        |
        v
Explainable Rule-Based Risk Engine (0–100 Score) ---> transaction_alerts & investigations
        |
        v
PostgreSQL 3NF Database (Primary) / SQLite Dev Fallback
        |
        +------------------------------+------------------------------+
        |                              |                              |
        v                              v                              v
SQL & Python Analytics          FastAPI Backend               Microsoft Power BI
(26 Queries + Insights)     (REST API + WebSockets)        (4-Page Executive Report)
                                       |
                                       v
                        React + TypeScript + Recharts UI
                             (8 Operational Views)
```

- **Lightweight v1 Decision:** Intentionally avoids Kafka, Spark, and Kubernetes in v1 so engineering effort stays focused on SQL accuracy, relational integrity, and explainable risk logic while maintaining a clean service boundary (`ingest_transaction` / `LiveStreamSimulator`) for future streaming brokers.

---

## 3. Technology Stack

| Layer | Technologies |
|---|---|
| **Data & Analytics** | Python 3.12, Pandas, NumPy, Faker, SQLAlchemy 2.0, PostgreSQL 16 (with documented SQLite fallback) |
| **Backend & Streaming** | FastAPI, Uvicorn, Pydantic v2, WebSockets |
| **Frontend** | React 18, TypeScript, Vite, Tailwind CSS, Recharts, Lucide Icons |
| **BI Reporting** | Microsoft Power BI Desktop, PostgreSQL views, DAX |
| **Testing & CI** | Pytest, FastAPI TestClient, GitHub Actions |

---

## 4. Database Schema (3NF)

Defined in [database/schema.sql](database/schema.sql) and [database/indexes.sql](database/indexes.sql):
1. `customers` — Synthetic customer profiles, segments (`RETAIL`, `AFFLUENT`, `HNI`, `SME`), and cities.
2. `accounts` — Logically owned synthetic bank accounts (`SAVINGS`, `CURRENT`, `SALARY`, `CREDIT_LINE`).
3. `merchants` — Synthetic Indian merchants across 10 categories and risk tiers.
4. `transactions` — Immutable-style financial ledger (`NUMERIC(14,2)` INR precision, `TIMESTAMPTZ`, status, latency, `is_simulated`).
5. `transaction_risk` — 1-to-1 explainable risk score, sub-scores, `triggered_rules` (`JSONB`), and narrative explanation.
6. `transaction_alerts` — High/Critical alerts (`score >= 60`) queued for analyst review.
7. `transaction_investigations` & `investigation_audit_logs` — Analyst case statuses (`OPEN`, `UNDER_REVIEW`, `ESCALATED`, `RESOLVED`, `FALSE_POSITIVE`), notes, outcomes, and immutable action history.
8. `data_quality_logs` — Quarantined validation/duplicate failures.

See [docs/database_design.md](docs/database_design.md) and [docs/data_dictionary.md](docs/data_dictionary.md).

---

## 5. SQL Analytics Highlights (`sql/`)

26 documented PostgreSQL queries across 5 files:
- [sql/transaction_analytics.sql](sql/transaction_analytics.sql) — 7-day moving averages, MoM & WoW growth (`LAG`), weekday vs. weekend splits, ticket-size tiers.
- [sql/customer_analytics.sql](sql/customer_analytics.sql) — Top 10 customers (`DENSE_RANK`), segment median (`PERCENTILE_CONT`), high-activity cohorts, 30d vs. prior spend shift.
- [sql/merchant_analytics.sql](sql/merchant_analytics.sql) — Settled revenue ranking, failure rates, category wallet share (`SUM OVER ()`), refund rates.
- [sql/operational_analytics.sql](sql/operational_analytics.sql) — Status breakdown, payment method failure concentration, P50/P95 channel latency, peak-hour load vs. failures, SLA breaches.
- [sql/risk_analytics.sql](sql/risk_analytics.sql) — High-risk drill-down, regional concentration, Z-score amount outliers (`STDDEV_POP`), 5-minute velocity bursts (`LAG`).

---

## 6. Explainable Risk Scoring Methodology

Each transaction receives a **0–100 simulated score** across five weighted indicators:
1. **Amount Anomaly (0–30 pts):** Deviation from the customer's historical mean.
2. **Transaction Velocity (0–25 pts):** Burst count within a 15-minute sliding window.
3. **Location Anomaly (0–20 pts):** Activity outside the customer's established cities.
4. **New Device (0–15 pts):** Previously unseen `device_id` for the customer.
5. **Merchant Risk (0–10 pts):** Baseline merchant category risk tier.

Thresholds: `0–29 LOW` · `30–59 MEDIUM` · `60–79 HIGH` · `80–100 CRITICAL`.  
Alerts trigger human review in the Investigation Center and are **never** automatically labeled as confirmed fraud.

---

## 7. Dashboard Pages & Real-Time Functionality

The React + TypeScript terminal provides 8 database-backed pages:
1. **Executive Overview** — 8 live KPIs, 6 Recharts visualizations, and automated business insights.
2. **Live Transactions** — WebSocket-pushed stream table with Start/Pause/Stop/Speed controls, search, sorting, filtering, pagination, and detail modal.
3. **Transaction Analytics** — Daily/monthly/hourly trends, channel/category tables, and interactive SQL Catalog Runner (`Q1`–`Q26`).
4. **Risk Monitoring** — Risk distribution, trends, category/segment concentration, and alert queue.
5. **Customer Analytics** — Segment benchmarks, searchable leaderboard, and customer history drill-down.
6. **Merchant Analytics** — Category & merchant scorecards (volume, value, avg ticket, success/failure/refund rates).
7. **Investigation Center** — Persistent case workflow (`OPEN` -> `UNDER_REVIEW` -> `ESCALATED` / `RESOLVED` / `FALSE_POSITIVE`) with immutable audit logs.
8. **System Health** — API, DB dialect/connectivity, WebSocket clients, simulator throughput, and `data_quality_logs` monitor.

### Dashboard Screenshots
*(Capture screenshots of your running local instance at `http://localhost:5173` and place them under `docs/screenshots/` for GitHub portfolio presentation.)*

---

## 8. Power BI Integration

- Reporting views: [database/views.sql](database/views.sql)
- DAX measures: [powerbi/dax_measures.md](powerbi/dax_measures.md)
- 4-page dashboard & PostgreSQL connection guide: [powerbi/dashboard_guide.md](powerbi/dashboard_guide.md)

Power BI connects directly to PostgreSQL using Import Mode (with Scheduled Refresh) or DirectQuery—it does not falsely claim WebSocket real-time streaming.

---

## 9. Setup, Running & Testing (Windows 11 PowerShell)

Full instructions in [docs/setup_guide.md](docs/setup_guide.md) and [docs/api_documentation.md](docs/api_documentation.md).

```powershell
# 1. Configure environment
Copy-Item .env.example .env

# 2. Create venv & install backend dependencies
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r backend\requirements.txt

# 3. Generate & load 100,000+ historical transactions + compute risk scores
cd backend
..\.venv\Scripts\python.exe -m app.services.ingestion_pipeline --count 100000

# 4. Run automated tests
cd ..
.\.venv\Scripts\python.exe -m pytest backend\tests -v

# 5. Start FastAPI backend (localhost:8000) & React frontend (localhost:5173)
```

---

## 10. Verified Measurements & Test Results

- **Historical Dataset Loaded:** `100,000` transactions, `2,500` customers, `2,994` accounts, `250` merchants (`0` validation failures).
- **Portfolio Snapshot (SQLite Fallback Run):** Total Value `INR 378,289,054.74`, Success `92,330` (`92.33%`), Failed `5,120`, Pending `2,550`, Avg Ticket `INR 3,782.89`, Avg Latency `451.1 ms`, Open High/Critical Alerts `274`.
- **Pipeline Performance:** Full generation + validation + insertion + chronological risk scoring of 100,000 transactions completed in `143.05s` (`35.04s` for 100k risk scoring).
- **Automated Tests:** `13 passed, 0 failed` (`pytest backend/tests -v`, 15.90s) covering data generation reproducibility, validation/quarantine, SQL query catalog (26 queries), Pandas/NumPy calculations, insights engine, risk scoring, REST endpoints, duplicate rejection, investigation audit trail, and WebSockets.
- **Frontend Production Build:** `tsc -b && vite build` passed cleanly.

---

## 11. GitHub CI & Cloud Deployment

- **GitHub Actions CI Template:** [docs/ci_workflow.yml](docs/ci_workflow.yml) (copy to `.github/workflows/ci.yml` in GitHub UI or after `gh auth refresh -s workflow`) runs `pytest` and `npm run build` automatically on pushes to `main`.
- **Render Blueprint Deployment:** [render.yaml](render.yaml) defines `financeflow-api` (FastAPI + WebSockets), `financeflow-web` (React static site), and `financeflow-db` (PostgreSQL). Connect your GitHub repository in [Render](https://render.com) -> **New Blueprint** to deploy both backend and frontend live.

---

## 12. Known Limitations & Future Improvements

- **Known Limitations:** Synthetic dataset & simulated stream; rule-based risk weights are heuristic rather than calibrated on real chargeback labels; Power BI requires scheduled/on-demand refresh rather than sub-second push; local runs without PostgreSQL installed use the documented SQLite fallback (`ALLOW_SQLITE_FALLBACK=true`), where PostgreSQL-only syntax in `sql/*.sql` requires a PostgreSQL instance.
- **Future Improvements:** Plug Kafka/Redpanda in front of `ingest_transaction`; add Alembic schema migrations; train a calibrated gradient-boosted/isolation-forest anomaly model alongside explainable SHAP factors; add role-based analyst authentication.
