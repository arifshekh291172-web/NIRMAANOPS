# NIRMAANOPS

Construction operations management platform built for contractors juggling multiple projects, active sites, skilled crews, material inventories, equipment, and budgets in one place.

**Repository:** [github.com/arifshekh291172-web/NIRMAANOPS](https://github.com/arifshekh291172-web/NIRMAANOPS) · **Issues:** [Report a bug](https://github.com/arifshekh291172-web/NIRMAANOPS/issues)

[![Deploy to Render](https://render.com/images/deploy-to-render-button.svg)](https://render.com/deploy?repo=https://github.com/arifshekh291172-web/NIRMAANOPS)

---

## What It Does

- **Portfolio & WBS Scheduling** — Projects (`PLANNED → APPROVED → ACTIVE → ON HOLD → COMPLETED`), sites, phases, milestones, weighted completion percentages, and Gantt timelines.
- **Workforce & Attendance** — Roster of 100 sample workers across 12 trades, skill verification, shift attendance (duplicate-entry blocked), overtime tracking, and transfer history.
- **Conflict-Checked Allocation** — Ranks candidates using configurable weights (skill match, availability, experience, daily wage, site zone), flags overlapping shifts, estimates labor cost against remaining project budget, and logs approvals atomically.
- **Materials, Equipment & Finance** — Site stock ledger (negative quantities rejected at both ORM and API layers), purchase orders, machinery maintenance, Decimal-exact budgets/expenses/payments/funding with actual spend strictly separated from estimates.
- **Planning, Risk & Scenarios** — 4-week trade demand forecast (Ridge regression), 5-factor delay risk breakdown, expense outlier detection (IsolationForest with NumPy IQR/MAD fallback), read-only What-If simulator, scenario event injector, and a live WebSocket operations feed.
- **Operations Assistant** — Optional [Google Gemini](https://ai.google.dev/) (`gemini-2.5-flash`) integration via `google-genai`, grounded on RBAC-scoped live database queries. Falls back cleanly to deterministic SQL analytics when no API key is set or offline.
- **Role-Based Access & Reporting** — 7 roles enforced on FastAPI routes (bcrypt passwords, JWT access + rotating SHA-256 refresh tokens), approval workflows, audit logs, and CSV / PDF exports.

---

## Tech Stack

| Layer | Technologies |
|---|---|
| Frontend | [Next.js 15](https://nextjs.org/) (App Router), React 19, TypeScript, Tailwind CSS, Recharts, Framer Motion, React Hook Form, Zod, Lucide |
| Backend | [FastAPI](https://fastapi.tiangolo.com/), SQLAlchemy 2.0, Pydantic v2, Alembic, WebSockets, ReportLab |
| Database | [PostgreSQL 16](https://www.postgresql.org/) in Docker / Render (`41` tables); SQLite 3 (WAL + FK enforcement) for zero-Docker local runs |
| Analytics / LLM | Pandas, NumPy, scikit-learn (optional fallback), [`google-genai`](https://ai.google.dev/gemini-api/docs) |

---

## Quick Start

### Clone
```bash
git clone https://github.com/arifshekh291172-web/NIRMAANOPS.git
cd NIRMAANOPS
```

### Windows One-Click Scripts
- Start backend + frontend and open browser: `start_nirmaanops.bat` (pass `--dev` for hot reload)
- Stop both servers cleanly: `stop_nirmaanops.bat`

### Manual Local Run
**Backend (`http://127.0.0.1:8000`)**
```powershell
cd backend
pip install -r requirements.txt
alembic upgrade head
python -m app.seed.demo_data --if-empty
uvicorn app.main:app --reload --port 8000
```
- Swagger UI (local): `http://127.0.0.1:8000/docs`
- ReDoc (local): `http://127.0.0.1:8000/redoc`
- Health check (local): `http://127.0.0.1:8000/api/v1/health`

**Frontend (local: `http://127.0.0.1:3000`)**
```powershell
cd frontend
npm install
npm run dev
```

### Docker Compose (PostgreSQL 16)
```bash
cp .env.example .env
docker compose up --build
```

### Deploy to Render
Click [Deploy to Render](https://render.com/deploy?repo=https://github.com/arifshekh291172-web/NIRMAANOPS) (configured via [`render.yaml`](render.yaml)), or follow the full steps in [docs/DEPLOYMENT.md](docs/DEPLOYMENT.md).

---

## Environment Variables

Copy [`.env.example`](.env.example) to `.env` (never commit `.env`). Key variables:

| Variable | Description |
|---|---|
| `DATABASE_URL` | PostgreSQL connection string (`postgres://` auto-normalized to `postgresql+psycopg://`), or `sqlite:///./nirmaanops.db` |
| `JWT_SECRET` | Random secret required when `ENVIRONMENT=production` |
| `CORS_ORIGINS` | Comma-separated allowed frontend origins |
| `GEMINI_API_KEY` | Optional key from [Google AI Studio](https://aistudio.google.com/app/apikey) |
| `GEMINI_MODEL` | Default `gemini-2.5-flash` |
| `NEXT_PUBLIC_API_URL` | Backend base URL ending in `/api/v1` |
| `NEXT_PUBLIC_WS_URL` | WebSocket URL ending in `/ws/control-tower` |

---

## Sample Accounts (Default Password: `Nirmaan@2026`)

| Role | Email |
|---|---|
| Owner / Director | `director@nirmaanops.demo` |
| Super Admin | `admin@nirmaanops.demo` |
| Project Manager | `pm@nirmaanops.demo` |
| Site Supervisor | `supervisor@nirmaanops.demo` |
| HR Manager | `hr@nirmaanops.demo` |
| Finance Manager | `finance@nirmaanops.demo` |
| Inventory Manager | `inventory@nirmaanops.demo` |

Seeded organization (`Bharat InfraBuild Pvt. Ltd.`) uses fictional data. Change the seed password via `DEMO_SEED_PASSWORD`.

---

## Testing

```powershell
cd backend
python -m pytest tests/test_nirmaanops.py -v
```

---

## Documentation

- [System Architecture](docs/ARCHITECTURE.md)
- [Database Schema & ERD](docs/DATABASE_ERD.md)
- [Deployment Guide (Docker & Render)](docs/DEPLOYMENT.md)
- [Walkthrough Guide](docs/DEMO_GUIDE.md)

## Known Notes

- Local Windows environments with Application Control blocking `scikit-learn`'s `splitting` binary automatically fall back to exact closed-form NumPy Ridge regression and Tukey IQR / MAD outlier detection; Linux/Docker runs `scikit-learn` directly.
- Attendance is manual supervisor entry and approval (no biometric/GPS hardware claims).
- `next@15.1.6` had an upstream security advisory reported by `npm`; upgrade to a patched 15.x release before public production use.
