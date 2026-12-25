# NIRMAANOPS — Grand Finale 13-Step Live Demonstration Guide

Demo password for all seeded role accounts: **`Nirmaan@2026`** (configurable via `DEMO_SEED_PASSWORD`).

## Step-by-Step Walkthrough

1. **Log in as Director** — Open `/login`, select **Owner / Director** (`director@nirmaanops.demo`), enter `Nirmaan@2026`, and sign in.
2. **Executive Command Center (`/dashboard`)** — Show real-time DB metrics: 5 projects (3 active), 8 sites, 100 workers, attendance %, weighted completion vs budget utilization, monthly actual spend trends, risk distribution pie, material shortage alerts, and immutable audit timeline.
3. **Workforce Intelligence (`/workforce`)** — Filter skill = **Electrician** and availability = **AVAILABLE**. Inspect worker profiles, verified skills, attendance %, and wage history.
4. **Open/Create Requirement for 5 Electricians at Site B (`/allocation`)** — Select the pre-seeded `5× Electrician · Site B — Skyline MEP Wing` requirement (or click **New Requirement** to create a fresh one).
5. **Run Smart Allocation Engine (`/allocation`)** — Adjust the configurable scoring weight sliders (default `35 / 25 / 15 / 15 / 10`), review ranked candidates, score bars, conflict warnings, sender-site coverage impact, and remaining project budget check. Notice the transparent disclaimer that rankings are explainable decision support, not guaranteed optimal.
6. **Approve & Allocate** — Click **Approve & Allocate** (or **Submit to Approval Queue**). Verify worker assignments, remaining requirement count, `AuditLog`, and live WebSocket frame update atomically.
7. **Project Dashboard & Gantt Tracker (`/projects`)** — Open **PRJ-001 (Skyline Metro Commercial Tower)** and **PRJ-002 (NH-48 Logistics Corridor Hub)** to inspect weighted task progress vs planned curve, critical-path overdue tasks, milestones, and CPI. Drag a task completion slider to show live weighted recalculation.
8. **Dynamic Event Simulation Center (`/simulations`)** — Click **Inject Event** on **Sudden Absence of Workers** (marks 10 active workers unavailable with `[SIMULATED]` labels).
9. **Observe Cascading Impact** — Inspect the **Before → After** telemetry snapshot right below the catalog (`available_workers`, `assigned_workers`, `avg_risk_score`), and optionally open `/control-tower` in a second tab to see the real-time WebSocket `SIMULATED` event alert.
10. **AI Operations Assistant (`/intelligence`)** — Click or type: *"Suggest a recovery strategy for the current workforce shortage"*. Also explore 4-week Ridge demand forecast, 5-factor delay risk breakdown, and `IsolationForest` cost anomaly alerts on PRJ-002.
11. **What-If Simulation (`/simulations`)** — Run **Scenario A: Transfer 5 workers from Site A to Site B** (and try **Scenario B: Material Price +10%** or **Scenario C: Deadline -7 days**). Point out the `Live Records Unchanged` badge confirming strict sandbox isolation.
12. **Submit Recommended Decision for Approval** — Click **Submit for Approval** on the simulation card, then visit `/approvals` to walk through `REQUESTED → UNDER REVIEW → APPROVED / REJECTED`.
13. **Final Operational & Financial Impact (`/dashboard`, `/finance`, `/reports`)** — Export CSV or ReportLab PDF reports showing updated workforce and financial figures, then optionally use **Administration → Reset Demo Dataset** (`admin@nirmaanops.demo`) to restore the clean starting state between judge rounds!
