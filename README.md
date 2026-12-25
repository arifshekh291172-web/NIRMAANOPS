# NIRMAANOPS — Enterprise Construction Operations & Intelligence Platform

> **PS-03 | Round 2 – Grand Finale | Hackathon Edition**
> `SENSE → CONNECT → ANALYZE → PREDICT → DECIDE → EXECUTE → MONITOR`

NIRMAANOPS is a unified, production-grade construction operations ERP and decision-intelligence platform connecting multi-project schedules, sites, ~100 workers, attendance, smart allocation, material inventory, equipment fleet, Decimal-exact financials, AI/ML forecasting & anomaly detection, isolated what-if simulations, dynamic hackathon event injection, live WebSocket monitoring, and centralized approval governance.

---

## Architecture Overview

- **Frontend (`frontend/`)**: Next.js 15 (App Router), React 19, TypeScript, Tailwind CSS (dark-first enterprise palette with controlled `#F97316` construction accent), Recharts, Framer Motion, React Hook Form, Zod, Lucide icons, Sonner toasts.
- **Backend (`backend/`)**: Python FastAPI, REST API (`/api/v1/*`), WebSocket Control Tower (`/ws/control-tower`), Pydantic v2, SQLAlchemy 2.0 ORM, Alembic migrations, bcrypt password hashing, JWT access + rotating SHA-256 hashed refresh tokens, 7-role backend RBAC, rate limiting, structured JSON logging, ReportLab PDF & CSV exports.
- **Database**: **41 normalized relational entities** targeting **PostgreSQL 16** (via `docker-compose.yml`). For zero-Docker local evaluation, the exact same ORM models and Alembic migrations run on SQLite 3 (`PRAGMA foreign_keys=ON` + WAL mode). Database dialect is reported transparently in `/api/v1/health` and Administration.
- **AI/ML Services**: Python, Pandas, NumPy, Scikit-learn (`Ridge` regression workforce demand forecasting, `IsolationForest` + MAD z-score cost anomaly detection), 5-factor explainable delay risk scoring, configurable weighted Smart Workforce Allocation Engine, isolated read-only What-If Simulation Engine, and RBAC-scoped live-database Operations Assistant.

See [ARCHITECTURE.md](docs/ARCHITECTURE.md), [DATABASE_ERD.md](docs/DATABASE_ERD.md), [DEMO_GUIDE.md](docs/DEMO_GUIDE.md), and [DEPLOYMENT.md](docs/DEPLOYMENT.md).

---

## Quick Start (Local Zero-Docker Development)

### 1. Backend (Port `8000`)
```powershell
cd backend
pip install -r requirements.txt
alembic upgrade head
python -m app.seed.demo_data --if-empty
uvicorn app.main:app --reload --port 8000
```
- Interactive OpenAPI docs: http://localhost:8000/docs
- Health & DB dialect: http://localhost:8000/api/v1/health

### 2. Frontend (Port `3000`)
```powershell
cd frontend
npm.cmd install
npm.cmd run dev
```
Open http://localhost:3000

### 3. Docker Compose (PostgreSQL 16 Production Stack)
```bash
cp .env.example .env
docker compose up --build
```

---

## Seeded Demo Accounts (Password: `Nirmaan@2026`)

| Role | Email | Key Capabilities |
|------|-------|------------------|
| Owner / Director | `director@nirmaanops.demo` | Executive overview, simulations, event injection, approvals |
| Super Admin | `admin@nirmaanops.demo` | Full access, audit logs, users, one-click demo reset |
| Project Manager | `pm@nirmaanops.demo` | Projects, Gantt schedules, allocations, POs, expenses |
| Site Supervisor | `supervisor@nirmaanops.demo` | Daily attendance, site notes, safety alerts, consumption |
| HR / Workforce Manager | `hr@nirmaanops.demo` | Workers, skill verification, attendance approvals |
| Finance Manager | `finance@nirmaanops.demo` | Budgets, expenses, payments, funding, financial reports |
| Inventory Manager | `inventory@nirmaanops.demo` | Stock ledger, POs, suppliers, equipment & maintenance |

> All names, contacts, budgets, and organizations are fictional demo records (`Bharat InfraBuild Pvt. Ltd.`). Override the seed password with `DEMO_SEED_PASSWORD` in your environment.

---

## Running Automated Tests

```powershell
cd backend
pytest -v
```
Tests run against an isolated temporary database and verify RBAC enforcement, refresh token rotation/revocation, actual-vs-estimated financial invariants, expense approvals, negative-stock prevention, duplicate attendance blocking, double-booking conflict checks, simulation isolation, event injection, ML forecasting/risk/anomalies, AI assistant queries, and CSV/PDF exports.

---

## Transparent Scope Notes

- **PostgreSQL vs Local SQLite**: Local machines without Docker/PostgreSQL automatically run SQLite 3 (WAL + FK enforcement) using the exact same SQLAlchemy 2.0 + Alembic schema; `docker-compose.yml` deploys native PostgreSQL 16.
- **External LLM Key Optional**: When `OPENAI_API_KEY` / `GEMINI_API_KEY` is unset, the AI Operations Assistant runs 100% deterministically over live RBAC-scoped database queries with zero fabricated figures.
- **Attendance Verification**: Attendance is manual supervisor-recorded and verified (no false biometric or GPS verification claims).
