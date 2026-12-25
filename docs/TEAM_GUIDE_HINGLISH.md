# NIRMAANOPS — Complete Team Guide (Hinglish)

> **PS-03 | Round 2 – Grand Finale | Hackathon Edition**  
> **Core Loop:** `SENSE → CONNECT → ANALYZE → PREDICT → DECIDE → EXECUTE → MONITOR`

Yeh document **poori team ko aasaani se samjhane aur sikhane** ke liye banaya gaya hai — taaki har member ko 10 minute mein clear ho jaaye ki **NIRMAANOPS kya hai, andar kya-kya hai, kya nahi hai (honest scope), kaise kaam karta hai, aur judges ke saamne kaise present karna hai.**

*(Note: Is doc ka har number aur detail actual codebase aur live Render deployment se verify kiya gaya hai.)*

---

## 1. Ek Line Mein: NIRMAANOPS Hai Kya?

**NIRMAANOPS** ek **Enterprise Construction Operations & Intelligence Platform (ERP + AI Decision Engine)** hai jo construction company ke **multiple projects, sites, ~100 workers, attendance, material stock, machines, budgets/expenses, AI risk predictions, what-if simulations, aur approvals** ko **ek hi connected live system** mein jodta hai.

### Real-Life Problem Kya Thi?
Normally construction companies mein:
- Data Excel sheets, WhatsApp groups aur paper registers mein bikhra hota hai.
- Pata hi nahi chalta kis site par kaunse skilled workers free hain.
- Ek hi worker ko 2 sites par double-book kar diya jaata hai.
- Steel/cement khatam ho jaata hai ya stock negative dikhta hai.
- Budget overrun aur task delay tab pata chalte hain jab nuksaan ho chuka hota hai.
- Management ke paas real-time control, RBAC permissions aur audit trail nahi hota.

### NIRMAANOPS Kaise Solve Karta Hai?
- **Connected Live System:** Ek decision lo, uska asar poore platform par atomically reflect hota hai.
  - Example: Worker allocate hua → `workforce_assignments`, `worker_availability`, `workers` status/site, `workforce_requirements` filled count, `audit_logs`, `notifications`, aur live **Control Tower WebSocket** ek saath update hote hain.
- **No Fake Hardcoded Dashboards:** Saare KPIs, charts, risk scores aur AI assistant answers **live database** se calculate hote hain.
- **Fictional Demo Company:** `Bharat InfraBuild Pvt. Ltd.` — **5 projects** (e.g. `PRJ-001` Skyline Metro Commercial Tower, `PRJ-002` NH-48 Logistics Corridor Hub, `PRJ-003` Greenfield Tech Campus Phase II, `PRJ-004` Apex Multi-Specialty Hospital Wing, `PRJ-005` Riverfront Civic Bridge Rehab), **8 sites**, **~100 workers**, **12+ skills**, **30 din ka attendance history**.

---

## 2. Kya Hai vs Kya NAHI Hai (Honest Scope — Judges Ke Liye Important!)

Team ke har member ko yeh clear hona chahiye taaki koi galat ya fake claim na kare:

| ✅ Is Project Mein Kya **HAI** | ❌ Is Project Mein Kya **NAHI HAI** (Claim Mat Karna) |
|---|---|
| Real **PostgreSQL 18** database on Render (Docker mein Postgres 16; local zero-Docker dev ke liye SQLite 3 fallback) | Hardcoded JSON mockup ya static fake frontend data |
| **41 normalized relational tables** (Alembic migrations ke saath) | Unstructured ya ad-hoc DB tables |
| **78 REST API endpoints** + **1 live WebSocket** (`/ws/control-tower`) | Sirf UI pages bina backend ke |
| **7-role Backend RBAC** (`bcrypt`, JWT access + SHA-256 hashed rotating refresh tokens) | Sirf frontend pe button chhupana |
| **Real ML (`scikit-learn`)**: `Ridge` regression forecasting + `IsolationForest` & MAD z-score cost anomaly detection | Fake "ChatGPT-level magic AI" claim |
| **Explainable Weighted Smart Allocation Engine** (sliders + conflicts + budget + sender-site impact) | "Guaranteed mathematically optimal solver" ka false claim |
| **Manual supervisor-recorded & verified attendance** with approval + correction history | **Fake GPS tracking ya fake biometric/face verification** |
| **Optional Google Gemini (`gemini-2.5-flash`)** integration; bina API key ke 100% live DB deterministic fallback | Bina DB check ke hallucinated AI numbers |
| **Strict read-only What-If Simulation sandbox** (`Live Records Unchanged`) | Live database ko bina approval galti se corrupt karna |
| **CSV & ReportLab PDF exports** | Static screenshots |
| **Demo dataset** (`Bharat InfraBuild Pvt. Ltd.`) + one-click reset | Real company ya real customer ka live private data |

---

## 3. Live Links & Demo Accounts (Team Testing Ke Liye)

| Cheez | Live Link |
|---|---|
| **Live Web App (Frontend)** | https://nirmaanops-web.onrender.com |
| **Live Backend API** | https://nirmaanops-api.onrender.com |
| **Swagger UI (Interactive API Docs)** | https://nirmaanops-api.onrender.com/docs |
| **OpenAPI JSON (`78` endpoints)** | https://nirmaanops-api.onrender.com/openapi.json |
| **Health Check (Live Status + DB)** | https://nirmaanops-api.onrender.com/api/v1/health |
| **WebSocket Control Tower** | `wss://nirmaanops-api.onrender.com/ws/control-tower` |
| **GitHub Repo (`main`, commit `c16d239`)** | https://github.com/arifshekh291172-web/NIRMAANOPS |

> **Render Free Tier Cold Start Tip:** Free web services 15 minute inactivity ke baad sleep ho jaati hain. Pehli request mein ~50 seconds lag sakte hain — **judges ke saamne demo se 2 minute pehle app open karke warm kar lena!**  
> **Database Note:** Render free PostgreSQL (`nirmaanops-db`, Oregon) 30 din baad expire hota hai.

### Saare 7 Primary Demo Accounts (Password sabka: `Nirmaan@2026`)

*(Password `DEMO_SEED_PASSWORD` env var se override ho sakta hai. 2 extra supporting accounts — `pm2@nirmaanops.demo` aur `sup2@nirmaanops.demo` — bhi seeded hain; total 9 users, quick login directory mein 7 main roles dikhte hain.)*

| Role | Email | Naam (Demo) | Simple Kaam |
|---|---|---|---|
| **Super Admin** | `admin@nirmaanops.demo` | Arjun Mehta | Full access, users manage, audit logs, **Reset Demo Dataset** |
| **Owner / Director** | `director@nirmaanops.demo` | Vikramaditya Rao | Executive overview, simulations, event injection, bade approvals |
| **Project Manager** | `pm@nirmaanops.demo` | Priya Kulkarni | Projects, tasks/Gantt, workforce requirements, allocations, POs, expenses submit |
| **Site Supervisor** | `supervisor@nirmaanops.demo` | Rohan Deshmukh | Daily attendance, site notes, safety alerts, material consumption |
| **HR / Workforce Manager** | `hr@nirmaanops.demo` | Kavita Nair | Workers profiles, skill verification, attendance approvals/corrections |
| **Finance Manager** | `finance@nirmaanops.demo` | Suresh Iyer | Budgets, expenses, payments, funding tranches, financial reports |
| **Inventory Manager** | `inventory@nirmaanops.demo` | Manoj Verma | Stock ledger, materials, suppliers, POs, equipment & maintenance |

---

## 4. Simple Architecture (Kaise Kaam Karta Hai?)

```mermaid
flowchart TB
    Browser["User Browser — Next.js 15 + React 19 + TypeScript\nTailwind CSS · Recharts · Framer Motion · RHF + Zod"]
    API["Python FastAPI Backend\n78 REST Endpoints (/api/v1/*) + WebSocket (/ws/control-tower)\nJWT + Rotating Refresh Tokens · 7-Role RBAC · Rate Limit · JSON Logs"]
    Services["Business Logic Services\nProgress · Finance · Audit · Reporting (CSV/PDF)"]
    Engines["Intelligence & Decision Engines\nSmart Allocation · AI/ML (Ridge, IsolationForest)\nWhat-If Sandbox · 10 Event Injectors · AI Assistant"]
    ORM["SQLAlchemy 2.0 ORM + Alembic Migrations"]
    DB[("PostgreSQL 18 (Render)\nPostgreSQL 16 (Docker)\nSQLite 3 WAL (Local Zero-Docker)")]

    Browser -- "REST API (HTTPS)" --> API
    Browser <-- "Live Updates (WSS)" --> API
    API --> Services --> ORM --> DB
    API --> Engines --> ORM
```

### Tech Stack Short Summary
- **Frontend (`frontend/`):** Next.js 15.1.6 (App Router), React 19, TypeScript, Tailwind CSS (dark-first UI with `#F97316` construction accent), Recharts, Framer Motion, React Hook Form, Zod, Lucide icons, Sonner toasts.
- **Backend (`backend/`):** Python 3.11, FastAPI, Uvicorn, Pydantic v2, SQLAlchemy 2.0, Alembic, `bcrypt`, `PyJWT`, `psycopg[binary]`, `websockets`, `reportlab` (PDF exports).
- **AI / ML:** `pandas`, `numpy`, `scikit-learn` (`Ridge`, `IsolationForest`), plus optional `google-genai` (`gemini-2.5-flash`).
- **Testing:** `pytest` (11 automated tests passing in `backend/tests/test_nirmaanops.py`), frontend `tsc --noEmit` + `next build` (20 routes passing).

---

## 5. App Ke Saare Pages (Kis Page Par Kya Hota Hai?)

Total **18 `page.tsx` route files** hain: `/` (redirect), `/login`, **14 main app modules**, + **`/projects/[id]`** detail page:

1. **`/login` — Enterprise Sign-In**
   - Email/password login + 7 role cards se quick fill (bina password expose kiye demo directory `/api/v1/auth/demo-directory` se load hota hai).
2. **`/dashboard` — Executive Command Center**
   - Director ka home screen: projects, sites, workers, attendance %, weighted completion vs budget utilization, monthly actual spend, risk pie chart, material shortage alerts, aur audit timeline.
3. **`/control-tower` — Live Operations Control Tower**
   - Real-time **WebSocket** feed (`/ws/control-tower`). Koi allocation, approval ya simulated event inject hote hi live update aur ping/pong heartbeat dikhta hai.
4. **`/projects` & `/projects/[id]` — Portfolio & Project Deep-Dive (Gantt)**
   - 5 projects, phases, tasks, dependencies, milestones, overdue critical-path tasks, CPI, aur task completion slider.
   - Slider move karte hi **weighted progress** (`SUM(completion_pct * weight) / SUM(weight)`) live recalculate hoti hai.
5. **`/sites` — Construction Sites**
   - 8 construction sites, assigned supervisor, location, target worker count, aur site-level tracking.
6. **`/workforce` — Workforce Intelligence**
   - ~100 workers database: skill filter (e.g., Electrician), availability (`AVAILABLE` / `ASSIGNED` / `UNAVAILABLE`), verified skills, experience, attendance %, daily wage, aur transfer history.
7. **`/attendance` — Daily Attendance & Corrections**
   - Shifts (Day / Night / General), single ya **bulk daily attendance**, overtime hours, supervisor approval, aur **correction workflow** (original entry preserved rehti hai).
8. **`/allocation` — Smart Workforce Allocation Engine *(Hero Feature!)***
   - Requirement choose/create karo (e.g. `5× Electrician · Site B — Skyline MEP Wing`).
   - Configurable weight sliders se ranked candidates, explainable score bars, conflict checks, sender-site impact, aur project budget check dekho.
   - **Approve & Allocate** ya **Submit to Approval Queue**.
9. **`/inventory` — Materials, Ledger & Procurement**
   - Materials catalog, site-wise stock (`IN`, `OUT`, `RESERVE`, `RELEASE`, `TRANSFER`, `ADJUSTMENT`), suppliers, aur Purchase Orders (POs).
   - **Negative stock database `CHECK` constraint + transaction check se blocked hai.**
10. **`/equipment` — Equipment Fleet**
    - Heavy machinery registry (`OWNED` / `RENTED`), daily rate, status (`AVAILABLE`, `IN_USE`, `MAINTENANCE`, `BREAKDOWN`, `IDLE`), health score, site assignment, aur maintenance scheduling.
11. **`/finance` — Financial Intelligence**
    - Budgets, expenses, payments (`CLIENT_INFLOW`, `VENDOR_OUTFLOW`, `PAYROLL_OUTFLOW`), aur funding tranches.
    - Estimated costs aur actual expenses strictly separate rakhe gaye hain.
12. **`/intelligence` — AI Operations Hub**
    - **4-week Workforce Demand Forecast** (`Ridge` regression)
    - **5-Factor Project Delay Risk Scores** (`CRITICAL` / `HIGH` / `MEDIUM` / `LOW`)
    - **Cost Anomaly Detection** (`IsolationForest` + MAD z-score)
    - **Resource Optimization** suggestions
    - **AI Operations Assistant** (RBAC-scoped live DB queries; optional Gemini `gemini-2.5-flash`)
13. **`/simulations` — What-If Sandbox & Dynamic Event Center *(Judge Favorite!)***
    - **10 Dynamic Event Injectors** (`[SIMULATED]` labels + Before → After telemetry snapshot).
    - **4 What-If Scenarios** (strict read-only sandbox — **`Live Records Unchanged`** badge!).
14. **`/approvals` — Centralized Approval Queue**
    - Workflow: `REQUESTED → UNDER_REVIEW → APPROVED / REJECTED`.
    - Approval execute hone par saare related tables + audit log + notification + WebSocket atomically update hote hain.
15. **`/reports` — Reports & Exports**
    - Report previews + **CSV** aur **ReportLab PDF** downloads.
16. **`/admin` — Administration**
    - Users active/inactive toggle, immutable audit logs, database dialect transparency (`postgresql` / `sqlite`), aur **one-click Reset Demo Dataset**.

---

## 6. Andar Ke Engines — Exact Math & Logic (Code Se Verified)

### A. Smart Workforce Allocation Scoring Weights
Default weights (`backend/app/services/allocation_engine.py`):
- **`skill_match`**: **35%**
- **`availability`**: **25%**
- **`experience`**: **15%**
- **`cost_efficiency`**: **15%**
- **`compatibility`**: **10%**
*(Sliders se weights adjust karoge to engine automatically normalize kar deta hai. Yeh explainable decision-support ranking hai — guaranteed optimum claim nahi karta.)*

### B. 5-Factor Explainable Delay Risk Score (0–100)
Exact weights (`backend/app/services/ai_engine.py`):
1. **Schedule variance** (planned vs actual curve gap): **30%**
2. **Overdue / critical-path incomplete tasks**: **25%**
3. **Workforce gap** (open slots + site headcount shortage): **20%**
4. **Material shortages** (net available `<` min stock level): **15%**
5. **Spending / budget burn variance**: **10%**

Risk Levels:
- **CRITICAL:** `>= 75`
- **HIGH:** `55 – 74.9`
- **MEDIUM:** `30 – 54.9`
- **LOW:** `< 30`
*(Completed projects score `5.0`; `ON_HOLD` projects minimum `62.0`.)*

### C. AI / ML Algorithms
- **Workforce Demand Forecast (4 weeks):** `scikit-learn` **`Ridge(alpha=2.0)`** regression trailing 30-day attendance par + upcoming task skill requirements + open requirements. *(Agar sklearn binary kisi OS pe block ho to exact closed-form NumPy Ridge fallback chal jaata hai.)*
- **Cost Anomaly Detection:** Per-category `scikit-learn` **`IsolationForest(contamination=0.15, random_state=42)`** (when category rows `>= 6`) + **robust MAD z-score** (`0.6745 * (amount - median) / mad`). Sirf **actual non-estimated** expenses analyze hote hain!
- **AI Operations Assistant:**
  - `GEMINI_API_KEY` unset hone par (abhi Render par unset/optional hai): **100% deterministic live RBAC-scoped DB analytics** se accurate jawab deta hai — bina kisi hallucinated number ke.
  - `GEMINI_API_KEY` set karne par: `google-genai` SDK ke through **`gemini-2.5-flash`** live DB snapshot ko ground karke reply karta hai.
  - Financial data strictly sirf `finance:read` permission wale roles ko hi context mein diya jaata hai.

### D. 4 What-If Simulation Scenarios (Read-Only Sandbox!)
Code mein (`backend/app/services/simulation_engine.py`):
1. `WORKER_TRANSFER` — Site A se Site B worker transfer ka impact
2. `MATERIAL_PRICE_CHANGE` — Material prices +% badhne ka cost impact
3. `DEADLINE_ADVANCE` — Deadline N din pehle karne par surge labor & overtime impact
4. `BUDGET_CUT` — Budget cut ka solvency & risk impact

*(Sirf `SimulationScenario` / `SimulationResult` rows save hoti hain — live projects/workers/budgets bilkul touch nahi hote jab tak alag Approval approve na ho!)*

### E. 10 Dynamic Event Injectors (`[SIMULATED]`)
Code mein (`backend/app/services/event_engine.py`):
1. `SUDDEN_ABSENCE` — Sudden Absence of Workers (default: 10 workers unavailable)
2. `STEEL_SHORTAGE` — Steel Shortage at Active Site (-65% stock)
3. `MATERIAL_PRICE_INCREASE` — Material Price Surge (+15%)
4. `EQUIPMENT_BREAKDOWN` — Critical Equipment Breakdown
5. `DEADLINE_ADVANCEMENT` — Project Deadline Advanced (-7 Days)
6. `BUDGET_REDUCTION` — Unexpected Budget Reduction (-10%)
7. `NEW_URGENT_PROJECT` — New Urgent Project Demand (18 workers, ₹1.5 Cr)
8. `SKILL_SHORTAGE` — Specialized Skill Shortage (4 Electricians)
9. `FUNDING_DELAY` — Client Funding Tranche Delay (30 days, ₹85 L)
10. `DEMAND_SPIKE` — Sudden Increase in Project Demand (+20%)

---

## 7. 7 Engineering Rules & Security Features

1. **Exact Decimal Money Math:** Har paisa `Numeric(14, 2)` + Python `Decimal` (`ROUND_HALF_UP`). Floating-point rounding errors nahi, aur estimated vs actual expenses strictly separate.
2. **Non-Negative Stock:** `quantity_available >= 0`, `quantity_reserved >= 0` (DB `CHECK` constraints + transactional check).
3. **No Worker Double-Booking:** Same date + shift par overlapping multi-site assignments block hote hain (explicit atomic transfer ke bina).
4. **No Duplicate Attendance:** `UNIQUE(worker_id, attendance_date, shift_id)`.
5. **Weighted Project Progress:** `SUM(task.completion_pct * task.weight) / SUM(task.weight)`.
6. **Simulation Isolation:** What-If projections strictly read-only sandbox mein chalti hain.
7. **Atomic Execution + Immutable Audit Logs:** Ek allocation/decision approve hone par saare related tables + `audit_logs` + `notifications` + WebSocket frame ek transaction mein update hote hain.

**Security Stack:**
- `bcrypt` (12 rounds) password hashing.
- JWT access tokens + **SHA-256 hashed rotating refresh tokens**.
- **7-role RBAC** backend FastAPI guards par enforced.
- In-memory sliding-window **rate limiter** login/refresh/reset/event-inject endpoints par.
- Hardened HTTP headers (`X-Content-Type-Options`, `X-Frame-Options: DENY`, `Referrer-Policy`, `Permissions-Policy`, `X-Request-ID`).
- Strict CORS origin locked to `https://nirmaanops-web.onrender.com` (trailing slashes auto-stripped).
- `ENVIRONMENT=production` par non-empty `JWT_SECRET` mandatory + `Secure; HttpOnly; SameSite=Lax` cookie flags.
- Secrets hygiene: zero hardcoded API keys in GitHub (`c16d239` clean single commit).

---

## 8. Database Schema (41 Exact Tables)

*(Note: Purane `ARCHITECTURE.md` aur `DATABASE_ERD.md` ke ek-do heading lines mein galti se `36` likha tha, lekin actual Alembic migration **`backend/alembic/versions/3c8e45dfae06_initial_nirmaanops_schema.py`** aur `DATABASE_ERD.md` ki list mein **41 exact normalized tables** hain!)*

- **Org & Auth (6):** `organizations`, `roles`, `permissions`, `role_permissions`, `users`, `refresh_tokens`
- **Projects & WBS (6):** `projects`, `sites`, `project_phases`, `tasks`, `task_dependencies`, `milestones`
- **Workforce & Attendance (9):** `skills`, `workers`, `worker_skills`, `worker_availability`, `shifts`, `attendance`, `attendance_corrections`, `workforce_requirements`, `workforce_assignments`
- **Inventory & Procurement (6):** `materials`, `inventory`, `inventory_transactions`, `suppliers`, `purchase_orders`, `purchase_order_items`
- **Equipment (3):** `equipment`, `equipment_assignments`, `equipment_maintenance`
- **Finance (4):** `budgets`, `expenses`, `payments`, `funding`
- **Governance, AI & Observability (7):** `approvals`, `approval_history`, `notifications`, `operational_events`, `simulation_scenarios`, `simulation_results`, `audit_logs`

Total: `6 + 6 + 9 + 6 + 3 + 4 + 7 = 41` tables.

---

## 9. Backend REST API Summary (`78` Endpoints + `1` WebSocket)

Exact live Swagger UI: **https://nirmaanops-api.onrender.com/docs**  
Raw OpenAPI Spec: **https://nirmaanops-api.onrender.com/openapi.json**

| Module File | Endpoints | Main Purpose |
|---|---:|---|
| `auth.py` | 5 | Login, refresh, logout, `/me`, demo directory |
| `dashboard.py` | 3 | Overview KPIs, Control Tower snapshot, global search |
| `projects.py` | 9 | Projects, status, tasks, sites CRUD |
| `workforce.py` | 15 | Skills/shifts meta, workers, verify skill, transfer, attendance, bulk, approve, corrections |
| `allocation.py` | 6 | Requirements, default weights, recommend, approve & execute, active assignments |
| `resources.py` | 10 | Inventory, materials, suppliers, stock move, ledger, POs, equipment assign/maintenance |
| `finance.py` | 8 | Summary, expenses, approve expense, budgets, payments, funding |
| `intelligence.py` | 11 | Risk scores, forecast, anomalies, optimization, AI assistant status/query, simulations run/history, events catalog/list/inject |
| `approvals.py` | 3 | List, create, decide (`REQUESTED → APPROVED/REJECTED`) |
| `reports_admin.py` | 7 | Preview report, CSV/PDF export, notifications, admin overview, toggle user, reset demo |
| `main.py` | 1 REST + 1 WS | `GET /api/v1/health` + `WS /ws/control-tower` |
| **TOTAL** | **78 REST + 1 WS** | Complete backend surface |

---

## 10. Team Teaching & Grand Finale Presentation Kit

### A. 4-Member Presentation Split (Kaun Kya Bole?)
- **Member 1 (Problem + Login + Command Center + Workforce):** Steps 1–3. Problem samjhaye, live Postgres KPIs dikhaye, Electrician filter dikhaye.
- **Member 2 (Smart Allocation + Projects/Gantt — Core Ops):** Steps 4–7. 5 Electricians allocation sliders, conflicts/budget check, Approve & atomic updates, aur task slider se weighted progress recalc.
- **Member 3 (Events + AI/ML + What-If + Approvals):** Steps 8–12. Sudden Absence inject karo → Before/After + Control Tower WS tab → AI Assistant & PRJ-002 anomalies → What-If `Live Records Unchanged` → Approval Queue.
- **Member 4 (Finance + Reports + Engineering/Tech + Wrap-Up):** Step 13. CSV/PDF export, Admin audit logs & DB transparency (`postgresql`), 41 tables, 78 APIs, 7 rules, tests, aur Reset Demo.

### B. 2-Minute Verbal Pitch Script (Hinglish)
> "Hello judges! Construction companies mein ek sabse badi problem hai — Excel sheets, WhatsApp groups, aur paper registers ki wajah se projects, workforce, materials, aur budgets alag-alag jagah bikhre rehte hain. Worker double-book ho jaata hai, material khatam ho jaata hai, aur delay ya budget overrun tab pata chalta hai jab nuksaan ho chuka hota hai.
>
> Isi problem ka solution hai **NIRMAANOPS** — ek unified, production-ready Enterprise Construction Operations & Intelligence Platform, built on **SENSE → CONNECT → ANALYZE → PREDICT → DECIDE → EXECUTE → MONITOR**.
>
> Yeh live **Render + PostgreSQL 18** pe deploy hai, jisme **41 normalized tables**, **78 REST APIs**, real-time **WebSocket Control Tower**, aur **7-role backend RBAC** hai. Koi bhi decision ek silo mein nahi hota — jab hum Site B ke liye **Smart Allocation Engine** se 5 Electricians approve karte hain, to worker status, site requirement count, availability, audit log, notifications, aur live Control Tower sab ek atomic transaction mein update hote hain.
>
> Intelligence side pe zero fake hype hai: **Ridge regression** se 4-week workforce forecasting, **IsolationForest + MAD z-score** se actual cost anomaly detection, **5-factor explainable delay risk scoring**, aur ek strict **read-only What-If Simulation sandbox** — jahan hum transfer ya material price spike simulate kar sakte hain bina live records chhede!
>
> Chaliye, aapko ek 13-step live flow mein **Sudden Worker Absence** inject karke dikhate hain ki NIRMAANOPS detect, predict, simulate, aur recover kaise karta hai."

### C. 13-Step Live Demo Checklist
1. `/login` → **Owner / Director** (`director@nirmaanops.demo` / `Nirmaan@2026`).
2. `/dashboard` → Live DB metrics (5 projects, 8 sites, 100 workers, attendance %, spend, risk pie, audit log).
3. `/workforce` → Filter **Electrician** + **AVAILABLE**.
4. `/allocation` → Select **`5× Electrician · Site B — Skyline MEP Wing`**.
5. Sliders (`35 / 25 / 15 / 15 / 10`) adjust karke ranked scores, conflicts, sender-site impact, budget check dikhao.
6. **Approve & Allocate** → atomic updates + WebSocket alert dikhao.
7. `/projects` → **PRJ-001** & **PRJ-002** kholke Gantt + task slider move karke live weighted progress recalc dikhao.
8. `/simulations` → **Sudden Absence of Workers** inject karo (10 workers `[SIMULATED]` unavailable).
9. **Before → After** telemetry snapshot + doosre tab mein `/control-tower` live WebSocket alert.
10. `/intelligence` → Pucho: *"Suggest a recovery strategy for the current workforce shortage"* + Ridge forecast + PRJ-002 `IsolationForest` cost anomalies.
11. `/simulations` → Run **Worker Transfer / Material +10% / Deadline -7 days** → **`Live Records Unchanged`** badge highlight karo.
12. **Submit for Approval** → `/approvals` par `REQUESTED → UNDER_REVIEW → APPROVED / REJECTED`.
13. `/finance` & `/reports` → CSV / ReportLab PDF export; next judge round se pehle **Admin (`admin@nirmaanops.demo`) → Reset Demo Dataset**.

### D. Common Judge Questions & Honest Ready Answers
- **Q: Kya attendance GPS ya face scan se verify hoti hai?**  
  **A:** Nahi — hum fake claims nahi karte. Abhi manual supervisor-recorded & approved attendance hai with immutable correction history. Production roadmap mein hardware biometric integration plug ho sakta hai.
- **Q: Database PostgreSQL hai ya SQLite?**  
  **A:** Production (Render) aur Docker Compose dono mein **native PostgreSQL** hai (aap `/api/v1/health` mein `"database_dialect": "postgresql"` live dekh sakte hain). SQLite sirf zero-Docker local dev fallback ke liye hai.
- **Q: Smart Allocation optimal hai kya?**  
  **A:** Yeh **explainable weighted decision-support ranking** hai (`35/25/15/15/10` sliders), guaranteed global mathematical optimum ka claim nahi karte. Final decision hamesha human approval se hota hai.
- **Q: Bina Gemini API key ke AI Assistant kaise chal raha hai?**  
  **A:** Live RBAC-scoped deterministic SQL analytics se! Isliye bina LLM key ke bhi zero hallucination ke saath exact DB numbers milte hain. `GEMINI_API_KEY` env var daalte hi `gemini-2.5-flash` layer active ho jaata hai.
- **Q: Simulation se live data kharab to nahi hoga?**  
  **A:** Bilkul nahi — What-If engine strictly read-only sandbox hai aur sirf `simulation_scenarios` / `simulation_results` likhta hai. Live data sirf alag Approval approve hone par badalta hai.
- **Q: Security kaise handle ki hai?**  
  **A:** `bcrypt` hashing, JWT + SHA-256 hashed rotating refresh tokens, backend-enforced 7-role RBAC, CORS lock, rate limiting, security headers, non-negative DB check constraints, exact `Decimal` math, aur zero hardcoded secrets in GitHub.

---

## 11. Local / Docker / Render Setup Commands

### Local Zero-Docker Dev (Windows PowerShell)
```powershell
# Backend (Port 8000)
cd backend
pip install -r requirements.txt
alembic upgrade head
python -m app.seed.demo_data --if-empty
uvicorn app.main:app --reload --port 8000

# Frontend (Port 3000)
cd frontend
npm.cmd install
npm.cmd run dev

# Tests & Typecheck
cd backend
python -m pytest -q
cd ..\frontend
npm.cmd run typecheck
npm.cmd run build
```

### Docker Compose (PostgreSQL 16)
```bash
cp .env.example .env
# Set POSTGRES_PASSWORD, JWT_SECRET, CORS_ORIGINS, ENVIRONMENT=production
docker compose up -d --build
```

### Render Deployment (`render.yaml` Blueprint)
- **`nirmaanops-db`:** PostgreSQL Free (`nirmaanops`)
- **`nirmaanops-api`:** `rootDir: backend`, `PYTHON_VERSION=3.11.9`, `ENVIRONMENT=production`, `DATABASE_URL` (from DB), `JWT_SECRET` (auto-generated), `CORS_ORIGINS=https://nirmaanops-web.onrender.com`, `GEMINI_API_KEY` (optional), `GEMINI_MODEL=gemini-2.5-flash`
- **`nirmaanops-web`:** `rootDir: frontend`, `NODE_VERSION=20.18.1`, `NEXT_PUBLIC_API_URL=https://nirmaanops-api.onrender.com/api/v1`, `NEXT_PUBLIC_WS_URL=wss://nirmaanops-api.onrender.com/ws/control-tower`

### Security Hygiene Reminder
- Kabhi bhi `.env`, `*.db`, ya real API keys (`GEMINI_API_KEY`, `OPENAI_API_KEY`) Git mein commit na karein.
- Render par `GEMINI_API_KEY` enable karna ho to Render Dashboard → `nirmaanops-api` → Environment mein jaake **nayi** key add karein.
