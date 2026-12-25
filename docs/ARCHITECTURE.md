# NIRMAANOPS — Enterprise Architecture & Implementation Plan

> **PS-03 | Round 2 – Grand Finale | Hackathon Edition**
> Unified Construction Operations & Intelligence Platform:
> `SENSE → CONNECT → ANALYZE → PREDICT → DECIDE → EXECUTE → MONITOR`

---

## 1. System Architecture

```mermaid
flowchart TB
    subgraph Client["Frontend — Next.js App Router (TypeScript)"]
        UI["Enterprise Dark-First UI\n(Tailwind CSS · shadcn/ui primitives · Lucide · Recharts · Framer Motion)"]
        Forms["React Hook Form + Zod Validation"]
        WSClient["Live Control Tower WebSocket Client"]
    end

    subgraph API["Backend — Python FastAPI (REST + WebSockets)"]
        MW["Middleware: Security Headers · CORS · Rate Limiting · Structured Logging"]
        Auth["Auth & RBAC Layer\n(JWT Access + Rotating Refresh Tokens · bcrypt · 7 Roles)"]
        Routers["Domain Routers (14 modules)\n/api/v1/* + /ws/control-tower"]
        Services["Business Logic & Transactional Services"]
    end

    subgraph Intelligence["AI / ML & Decision Engines (Python)"]
        Alloc["Smart Allocation Engine\n(Explainable Weighted Scoring + Conflict Detection)"]
        AI["AI Operations Engine\n(Pandas · NumPy · Scikit-learn Ridge & IsolationForest)"]
        Sim["What-If Simulation Engine\n(Isolated Read-Only Sandboxed Projections)"]
        Evt["Dynamic Event Engine\n(10 Scenario Injectors · Before/After Snapshots)"]
        Asst["Conversational Operations Assistant\n(RBAC-Scoped Deterministic Queries + Optional LLM)"]
    end

    subgraph Data["Persistence Layer"]
        ORM["SQLAlchemy 2.0 ORM + Alembic Migrations"]
        PG[("PostgreSQL 16 (Production / Docker)\nSQLite 3 WAL + FK enforcement (Zero-Docker Local Dev)")]
    end

    UI --> Forms --> MW
    WSClient <--> Routers
    MW --> Auth --> Routers --> Services
    Services --> Alloc
    Services --> AI
    Services --> Sim
    Services --> Evt
    Services --> Asst
    Services --> ORM --> PG
    Alloc --> ORM
    AI --> ORM
    Sim --> ORM
    Evt --> ORM
    Asst --> ORM
```

### Key Environment Note
The architecture targets **PostgreSQL 16** via Docker Compose (`docker-compose.yml` includes `postgres:16-alpine`, `backend`, and `frontend`). In local environments without Docker or a running PostgreSQL service, setting `DATABASE_URL=sqlite:///./nirmaanops.db` runs the **exact same** SQLAlchemy 2.0 ORM models and Alembic migrations with `PRAGMA foreign_keys=ON` and WAL journaling, using Python `Decimal` arithmetic (`Numeric(14, 2)`) for all monetary records. PostgreSQL-vs-SQLite mode is clearly surfaced in `/api/v1/health` and the Administration page so nothing is ever misrepresented.

---

## 2. Folder Structure

```text
NIRMAANOPS/
├── docker-compose.yml
├── .env.example
├── README.md
├── docs/
│   ├── ARCHITECTURE.md
│   ├── DATABASE_ERD.md
│   ├── DEMO_GUIDE.md
│   └── DEPLOYMENT.md
├── backend/
│   ├── Dockerfile
│   ├── requirements.txt
│   ├── alembic.ini
│   ├── alembic/
│   │   ├── env.py
│   │   └── versions/
│   │       └── 0001_initial_schema.py
│   ├── app/
│   │   ├── main.py                 # FastAPI app, lifespan, middleware, WS, routers
│   │   ├── core/
│   │   │   ├── config.py           # Env-based Pydantic settings (zero hardcoded secrets)
│   │   │   ├── database.py         # SQLAlchemy 2.0 engine, session, FK pragma
│   │   │   ├── security.py         # bcrypt hashing, JWT access/refresh, token rotation
│   │   │   ├── permissions.py      # 7-role RBAC permission catalog & FastAPI guards
│   │   │   ├── logging.py          # Structured JSON logging
│   │   │   ├── middleware.py       # Rate limiting, request ID, security headers
│   │   │   └── ws_manager.py       # WebSocket connection hub for Control Tower
│   │   ├── models/                 # Normalized SQLAlchemy entities (36 tables)
│   │   ├── schemas/                # Pydantic v2 request/response schemas
│   │   ├── services/
│   │   │   ├── audit.py            # Immutable AuditLog & Notification helpers
│   │   │   ├── progress.py         # Weighted task completion & schedule variance
│   │   │   ├── finance.py          # Decimal-exact budgets, expenses, EV metrics
│   │   │   ├── allocation_engine.py# Weighted scoring, conflict check, atomic commit
│   │   │   ├── ai_engine.py        # Forecasting, risk scoring, IsolationForest anomalies
│   │   │   ├── simulation_engine.py# Isolated What-If engine (never mutates live data)
│   │   │   ├── event_engine.py     # 10 dynamic hackathon event injectors
│   │   │   ├── assistant_engine.py # RBAC-aware live DB tool-routed ops assistant
│   │   │   └── reporting.py        # CSV & ReportLab PDF exports
│   │   ├── api/v1/                 # REST routers by domain
│   │   └── seed/
│   │       └── demo_data.py        # Internally consistent 100-worker dataset + reset
│   └── tests/                      # Automated pytest business logic & API suite
└── frontend/
    ├── Dockerfile
    ├── package.json
    ├── next.config.ts
    ├── tailwind.config.ts
    └── src/
        ├── app/
        │   ├── login/              # Enterprise sign-in + quick demo role selector
        │   └── (app)/              # Authenticated app shell
        │       ├── dashboard/      # Executive Command Center
        │       ├── control-tower/  # Live Operations Control Tower (WebSocket)
        │       ├── projects/       # Portfolio + [id] deep-dive + Gantt tracker
        │       ├── sites/          # Construction sites & site ops
        │       ├── workforce/      # ~100 workers, profiles, skills, transfers
        │       ├── attendance/     # Daily shifts, batch marking, corrections, analytics
        │       ├── allocation/     # Smart Workforce Allocation Engine
        │       ├── inventory/      # Materials, stock movements, POs, suppliers
        │       ├── equipment/      # Machinery, assignments, maintenance
        │       ├── finance/        # Budgets, expenses, payments, funding, EV
        │       ├── intelligence/   # Forecasting, Delay Risk, Anomalies, AI Assistant
        │       ├── simulations/    # What-If Simulation & Dynamic Event Center
        │       ├── approvals/      # Centralized Decision & Approval Workflow
        │       ├── reports/        # Analytics, CSV & PDF exports, Print view
        │       └── admin/          # Users, roles, audit logs, system & demo reset
        ├── components/
        │   ├── ui/                 # Accessible design-system primitives
        │   ├── layout/             # Sidebar, Topbar, Org/Project selectors, Notifications
        │   └── charts/             # Recharts wrappers with crisp dark theme styling
        ├── lib/
        │   ├── api.ts              # Typed fetch client with silent refresh rotation
        │   ├── auth.tsx            # Auth context & permission helpers
        │   ├── types.ts            # Shared TypeScript interfaces matching API
        │   └── utils.ts            # Formatting (INR/currency, dates, cn)
        └── hooks/                  # WebSocket hook, filter context
```

---

## 3. RBAC Permission Matrix (Enforced on Backend)

| Role | Scope & Permissions |
|------|---------------------|
| `SUPER_ADMIN` | `*` — full access, org/user/role management, system settings, demo reset, audit logs |
| `OWNER_DIRECTOR` | Read all modules, approve major decisions (budget, transfer, PO, schedule, allocation), run simulations/events, export reports |
| `PROJECT_MANAGER` | Manage assigned/all projects, tasks, milestones, workforce requirements, allocations, site ops, submit expenses/POs, run simulations |
| `SITE_SUPERVISOR` | Manage daily attendance, site progress updates, material consumption requests, equipment checks, submit site issues |
| `HR_MANAGER` | Manage workers, skills verification, availability, shifts, attendance approvals/corrections, wage history |
| `FINANCE_MANAGER` | Manage budgets, expenses, payments, funding tranches, approve expenses/POs, financial reports |
| `INVENTORY_MANAGER` | Manage materials, inventory stock movements, suppliers, purchase orders, equipment registry & maintenance |

---

## 4. Monetary & Operational Consistency Invariants

1. **Exact Decimal Arithmetic**: Every currency column is `Numeric(14, 2)` and every calculation uses Python `Decimal` rounded `ROUND_HALF_UP`. Estimated costs (`estimated_labor_cost`, PO estimates, simulation deltas) are strictly separated from actual paid/approved expenses (`expenses.amount`).
2. **Non-Negative Stock**: `CheckConstraint("quantity_available >= 0")` and `CheckConstraint("quantity_reserved >= 0")` plus row-level transactional validation before confirming material deductions or reservations.
3. **No Double-Booking**: Active `WorkforceAssignment` conflict check rejects overlapping `(start_date, end_date, shift_id)` at different sites unless an explicit transfer closes the prior assignment atomically.
4. **No Duplicate Attendance**: `UniqueConstraint("worker_id", "attendance_date", "shift_id")` prevents duplicate entries.
5. **Weighted Project Progress**: Computed as `SUM(task.completion_pct * task.weight) / SUM(task.weight)` (not a naive average).
6. **Simulation Isolation**: `SimulationEngine` runs strictly read-only queries and stores only `SimulationScenario` / `SimulationResult` rows. Live operational records change **only** after a separate `Approval` is approved.
7. **Connected Execution**: Approving a workforce allocation atomically updates `workforce_assignments`, `worker_availability`, `workers.current_site_id` / `status`, `workforce_requirements.filled_count`, `audit_logs`, `notifications`, and broadcasts a `control-tower` WebSocket frame.

---

## 5. Phased Execution Plan

- **Phase 1**: Architecture, ERD, Docker & env templates (complete)
- **Phase 2**: Backend core — SQLAlchemy models (36 tables), Alembic migration, auth/RBAC, rate limiting, logging, WebSocket hub
- **Phase 3**: Core operations — projects, sites, phases/tasks/milestones (weighted progress & Gantt), workers, skills, shifts, attendance, inventory, equipment, finance, approvals, reports (CSV/PDF)
- **Phase 4**: Intelligence engines — Smart Allocation (weighted scoring + conflict checks), AI Operations (Ridge forecasting, delay risk, IsolationForest anomaly detection, resource optimization, conversational assistant), What-If Simulator, 10-scenario Event Injection Engine
- **Phase 5**: Realistic internally consistent seed dataset (~100 workers, 5 projects, 8 sites, 12 skills, 30 days attendance history, tasks, milestones, materials, POs, equipment, budgets, expenses, payments, funding, approvals, audit logs) + one-click reset
- **Phase 6**: Enterprise dark-first Next.js App Router frontend implementing all 14+ views with Recharts, Framer Motion, React Hook Form + Zod, live WebSocket Control Tower, and full end-to-end flows
- **Phase 7**: Automated backend pytest suite, frontend build & typecheck, live end-to-end API + browser walkthrough verifying Steps 1–13 of the hackathon demonstration, plus complete documentation.
