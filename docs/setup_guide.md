# FINANCEFLOW — Windows 11 Setup & Execution Guide

## 1. Prerequisites
- **Python 3.11+** (tested with 3.12)
- **Node.js 18+ LTS**
- **PostgreSQL 16+** (primary database)
- **Git**

## 2. Environment Configuration
```powershell
cd "c:\Users\ADMIN\OneDrive\Desktop\real time project"
Copy-Item .env.example .env
```
Update `.env` with your PostgreSQL credentials (`DATABASE_URL=postgresql+psycopg://postgres:<your_password>@localhost:5432/financeflow`).

Create the database in PostgreSQL:
```powershell
psql -U postgres -c "CREATE DATABASE financeflow;"
```

## 3. Backend Setup & Historical Data Ingestion (100,000+ Transactions)
```powershell
python -m venv .venv
.\.venv\Scripts\pip.exe install -r backend\requirements.txt

cd backend
..\.venv\Scripts\python.exe -m app.services.ingestion_pipeline --count 100000
```
*(Optional: apply Power BI reporting views to PostgreSQL:)*
```powershell
psql -U postgres -d financeflow -f ..\database\views.sql
```

## 4. Run Automated Tests
```powershell
cd "c:\Users\ADMIN\OneDrive\Desktop\real time project"
.\.venv\Scripts\pytest.exe backend\tests -v
```

## 5. Start Backend & Frontend Locally
Terminal 1 (FastAPI + WebSocket server on `http://localhost:8000`):
```powershell
cd "c:\Users\ADMIN\OneDrive\Desktop\real time project\backend"
..\.venv\Scripts\uvicorn.exe app.main:app --host 127.0.0.1 --port 8000 --reload
```

Terminal 2 (React + Vite dashboard on `http://localhost:5173`):
```powershell
cd "c:\Users\ADMIN\OneDrive\Desktop\real time project\frontend"
npm install
npm run dev
```

Open **http://localhost:5173** in your browser.
