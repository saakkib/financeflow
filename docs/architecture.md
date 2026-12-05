# FINANCEFLOW — System Architecture

> **Disclaimer:** FinanceFlow is an independent educational and portfolio project inspired by enterprise banking transaction monitoring workflows. All customers, accounts, merchants, and transactions are 100% synthetic. It is not affiliated with, endorsed by, or connected to any bank or financial institution.

---

## 1. Architectural Philosophy

In production banking environments, transaction monitoring platforms separate **ingestion**, **validation**, **storage**, **risk scoring**, **analytical querying**, and **operations UI** so that failures or schema changes in one layer do not corrupt financial state in another.

For v1 of FinanceFlow, we deliberately adopt a **lightweight modular monolith** backed by **PostgreSQL** and **FastAPI**:
- **No Kafka / Spark / Kubernetes / Redis overhead in v1:** Focuses engineering effort on data accuracy, SQL analytical depth, explainable risk logic, and clean service boundaries.
- **Pluggable Ingestion Boundary:** The Python Transaction Streaming Engine talks to the validation & processing layer through clean service interfaces (`ingest_transaction_batch()` / REST ingestion endpoint). Replacing the synthetic generator with a Kafka consumer or webhook receiver later requires changing only the producer adapter.

---

## 2. High-Level System Architecture

```
+-------------------------------------------------------------------+
|                     SYNTHETIC DATA LAYER                          |
|  Transaction Generator (Faker + NumPy, Seeded Reproducibility)    |
|   - Historical Bulk Generator (100,000+ INR transactions)         |
|   - Configurable Live Stream Simulator (Start / Pause / Stop)     |
+---------------------------------+---------------------------------+
                                  |
                                  v
+-------------------------------------------------------------------+
|                   PYTHON DATA PROCESSING LAYER                    |
|  1. Data Validation & Cleaning (Pandas / Pydantic)                |
|     - Schema checks, amount > 0, valid timestamps, FK integrity   |
|     - Quarantine & log invalid records (never silently drop)      |
|  2. Explainable Rule-Based Risk Engine                            |
|     - Amount Anomaly, Velocity, Location, New Device, Merchant    |
|     - Produces 0-100 score + human-readable factor breakdown      |
+---------------------------------+---------------------------------+
                                  |
                                  v
+-------------------------------------------------------------------+
|                     POSTGRESQL DATABASE (3NF)                     |
|  Core Tables: customers, accounts, merchants, transactions        |
|  Risk & Ops:  transaction_risk, transaction_alerts,               |
|               transaction_investigations, data_quality_logs       |
|  Reporting Views: vw_powerbi_transactions, vw_daily_kpis, etc.    |
+----------------+---------------------------------+----------------+
                 |                                 |
                 v                                 v
+---------------------------------+   +-----------------------------+
|        FASTAPI BACKEND          |   |   MICROSOFT POWER BI        |
|  - REST API (/api/v1/...)       |   |  - PostgreSQL Connector     |
|  - SQL Analytics Runner         |   |  - Scheduled Refresh /      |
|  - Business Insights Generator  |   |    DirectQuery Views        |
|  - WebSocket Hub (/ws/tx)       |   |  - 4-Page Executive Report  |
+----------------+----------------+   +-----------------------------+
                 |
        +--------+--------+
        |                 |
        v                 v
   REST JSON          WebSocket Push
        |                 |
        +--------+--------+
                 |
                 v
+-------------------------------------------------------------------+
|             REACT + TYPESCRIPT ANALYST TERMINAL                   |
|  Dark Navy Institutional UI (Tailwind CSS + Recharts + Lucide)    |
|  8 Operational Views: Overview, Live Feed, Analytics, Risk,       |
|  Customers, Merchants, Investigation Center, System Health        |
+-------------------------------------------------------------------+
```

---

## 3. Component Responsibilities

| Layer | Responsibility | Key Technologies |
|---|---|---|
| **Data Generation** | Generates seeded historical data (100k+ rows) and live simulated Indian banking transactions (INR, UPI/Card/IMPS/NEFT/RTGS, Tier-1 cities). | Python 3.11+, Faker, NumPy |
| **Validation & Cleaning** | Enforces strict domain rules (positive amounts, valid timestamps, currency checks, deduplication, referential integrity). Logs failures into `data_quality_logs`. | Pandas, Pydantic |
| **Database Layer** | Normalized relational store with foreign keys, check constraints, B-tree indexes, and parameterized SQLAlchemy queries. | PostgreSQL 16+, SQLAlchemy 2.x, psycopg |
| **SQL Analytics Layer** | Standalone `.sql` analytical modules (20+ queries using CTEs, window functions, `DATE_TRUNC`, `LAG`/`LEAD`, `RANK`) + Power BI views. | PostgreSQL SQL |
| **Python Analytics & Insights** | Computes period-over-period growth, channel failure concentration, regional spikes, and baseline latency shifts directly from DB metrics. | Pandas, NumPy, SQLAlchemy |
| **Risk Engine** | Evaluates 5 transparent behavioral/transactional indicators into a 0–100 score (`Low`, `Medium`, `High`, `Critical`) and triggers analyst alerts. | Python |
| **Backend API & WS** | Exposes aggregated KPIs, drill-downs, investigation CRUD with audit trail, simulation controls, and live WebSocket broadcasting. | FastAPI, Uvicorn, WebSockets |
| **Frontend Terminal** | Institutional dark-navy dashboard with zero hardcoded KPIs, live streaming table, interactive filtering, and alert case management. | React, TypeScript, Vite, Tailwind, Recharts |
| **BI Reporting** | Executive 4-page Power BI design with documented DAX measures and PostgreSQL views. | Power BI Desktop, DAX |

---

## 4. Database Fallback Strategy

- **Primary Database:** PostgreSQL (`DATABASE_URL=postgresql+psycopg://...`).
- **Local Development Fallback:** If PostgreSQL is temporarily unavailable during local unit testing or offline review, setting `ALLOW_SQLITE_FALLBACK=true` switches SQLAlchemy to a local SQLite database (`./data/processed/financeflow_dev.db`) using compatible ORM types, while keeping the canonical PostgreSQL DDL (`database/schema.sql`, `database/indexes.sql`) and PostgreSQL analytical SQL (`sql/*.sql`) intact. Production and Power BI integration require PostgreSQL.

---

## 5. Security & Data Governance Principles

1. **Zero Real PII / Card Data:** Synthetic customer names, masked synthetic account numbers, synthetic device IDs.
2. **SQL Injection Prevention:** All dynamic queries use SQLAlchemy bound parameters (`:param`); analytical SQL files run read-only without string interpolation.
3. **Configuration Hygiene:** All database credentials and thresholds live in `.env` (excluded via `.gitignore`).
4. **Auditability:** Every investigation status change or analyst note writes an immutable audit record (`investigation_audit_logs` / JSON history).
5. **Simulated vs. Production Boundary:** UI banners and API payloads explicitly tag stream data as `is_simulated = true`.
