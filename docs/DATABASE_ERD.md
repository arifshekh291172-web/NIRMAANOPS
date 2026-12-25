# NIRMAANOPS — Database Schema & Relationships (ERD)

The normalized relational schema comprises **36 entities** spanning multi-tenant organization metadata, RBAC, projects/sites/WBS scheduling, workforce/attendance/smart allocation, materials/equipment, financials, approvals, AI simulations, dynamic operational events, notifications, and immutable audit logs.

```mermaid
erDiagram
    ORGANIZATIONS ||--o{ USERS : employs
    ORGANIZATIONS ||--o{ PROJECTS : owns
    ORGANIZATIONS ||--o{ WORKERS : manages
    ORGANIZATIONS ||--o{ MATERIALS : catalogs
    ORGANIZATIONS ||--o{ EQUIPMENT : owns
    ORGANIZATIONS ||--o{ SUPPLIERS : contracts

    ROLES ||--o{ ROLE_PERMISSIONS : grants
    PERMISSIONS ||--o{ ROLE_PERMISSIONS : assigned
    ROLES ||--o{ USERS : defines
    USERS ||--o{ REFRESH_TOKENS : holds

    PROJECTS ||--o{ SITES : contains
    PROJECTS ||--o{ PROJECT_PHASES : divides_into
    PROJECTS ||--o{ MILESTONES : tracks
    PROJECTS ||--o{ BUDGETS : allocates
    PROJECTS ||--o{ EXPENSES : incurs
    PROJECTS ||--o{ PAYMENTS : records
    PROJECTS ||--o{ FUNDING : receives
    PROJECT_PHASES ||--o{ TASKS : groups
    TASKS ||--o{ TASK_DEPENDENCIES : depends_on

    SKILLS ||--o{ WORKER_SKILLS : classifies
    WORKERS ||--o{ WORKER_SKILLS : possesses
    WORKERS ||--o{ WORKER_AVAILABILITY : logs
    WORKERS ||--o{ ATTENDANCE : records
    SHIFTS ||--o{ ATTENDANCE : scopes
    WORKERS ||--o{ WORKFORCE_ASSIGNMENTS : assigned_to
    SITES ||--o{ WORKFORCE_ASSIGNMENTS : hosts
    WORKFORCE_REQUIREMENTS ||--o{ WORKFORCE_ASSIGNMENTS : fulfills

    MATERIALS ||--o{ INVENTORY : stocked_in
    SITES ||--o{ INVENTORY : stores
    INVENTORY ||--o{ INVENTORY_TRANSACTIONS : tracks
    SUPPLIERS ||--o{ PURCHASE_ORDERS : supplies
    PURCHASE_ORDERS ||--o{ PURCHASE_ORDER_ITEMS : contains

    EQUIPMENT ||--o{ EQUIPMENT_ASSIGNMENTS : deployed_on
    EQUIPMENT ||--o{ EQUIPMENT_MAINTENANCE : serviced_by

    APPROVALS ||--o{ APPROVAL_HISTORY : audits
    SIMULATION_SCENARIOS ||--o{ SIMULATION_RESULTS : produces
    USERS ||--o{ AUDIT_LOGS : triggers
    USERS ||--o{ NOTIFICATIONS : receives
    OPERATIONAL_EVENTS }o--o| PROJECTS : impacts
```

## Entity Inventory (36 Tables)

1. `organizations` — tenant root, currency (`INR`), locale, settings JSON
2. `roles` — 7 system roles (`SUPER_ADMIN`, `OWNER_DIRECTOR`, `PROJECT_MANAGER`, `SITE_SUPERVISOR`, `HR_MANAGER`, `FINANCE_MANAGER`, `INVENTORY_MANAGER`)
3. `permissions` — fine-grained `<domain>:<action>` permission catalog
4. `role_permissions` — unique `(role_id, permission_id)` mapping
5. `users` — hashed passwords (`bcrypt`), role FK, active flag, last login
6. `refresh_tokens` — SHA-256 hashed refresh tokens, expiry, rotation/revocation chain
7. `projects` — code, name, client, location, dates, contract value, approved budget, status (`PLANNED`→`APPROVED`→`ACTIVE`→`ON_HOLD`→`COMPLETED`), weighted completion cache, manager FK
8. `sites` — code, name, project FK, supervisor FK, location, coordinates label, active workers target
9. `skills` — 12+ construction trades with benchmark wage range & demand tier
10. `workers` — code, full name, phone/email, designation, primary skill, experience years, daily wage (`Numeric(14,2)`), availability status, employment status, current project/site FKs
11. `worker_skills` — proficiency level (`BEGINNER`/`INTERMEDIATE`/`EXPERT`/`MASTER`), verified flag, verifier FK
12. `worker_availability` — dated availability blocks (`AVAILABLE`/`ASSIGNED`/`ON_LEAVE`/`UNAVAILABLE`/`SICK`)
13. `shifts` — Day / Night / General shifts with start/end times & overtime multiplier
14. `attendance` — unique `(worker_id, attendance_date, shift_id)`, status (`PRESENT`/`ABSENT`/`HALF_DAY`/`LEAVE`/`OVERTIME`), overtime hours, supervisor approval
15. `attendance_corrections` — correction request workflow preserving original record
16. `workforce_requirements` — site/skill/headcount/date-range/shift/budget cap/priority/status
17. `workforce_assignments` — worker/project/site/shift/date-range/agreed daily wage/status/requirement FK/approval FK
18. `project_phases` — sequence order, dates, weight, status
19. `tasks` — phase FK, site FK, weight, planned/actual dates, completion %, estimated/actual cost, assigned headcount, required skill, status
20. `task_dependencies` — unique `(task_id, depends_on_task_id)` DAG link with dependency type (`FS`/`SS`)
21. `milestones` — target/actual dates, criticality, completion status
22. `materials` — SKU, category, unit, unit cost (`Numeric(14,2)`), reorder min level
23. `inventory` — unique `(material_id, site_id)`, `quantity_available >= 0`, `quantity_reserved >= 0`, min stock override
24. `inventory_transactions` — immutable ledger (`IN`/`OUT`/`RESERVE`/`RELEASE`/`TRANSFER`/`ADJUSTMENT`), quantity, unit cost, ref link, actor FK
25. `suppliers` — vendor master, rating, lead time days, contact
26. `purchase_orders` — PO number, supplier/project/site FKs, total amount (`Numeric(14,2)`), status, approval FK
27. `purchase_order_items` — material FK, quantity, unit price, line total
28. `equipment` — asset code, name, category, ownership (`OWNED`/`RENTED`), daily rate, status (`AVAILABLE`/`IN_USE`/`MAINTENANCE`/`BREAKDOWN`/`IDLE`), health score
29. `equipment_assignments` — equipment/project/site/date range/operator FK/status
30. `equipment_maintenance` — maintenance type, issue summary, scheduled/completed date, cost, vendor
31. `budgets` — project FK, category (`LABOR`/`MATERIAL`/`EQUIPMENT`/`TRANSPORT`/`OPERATIONAL`/`CONTINGENCY`), approved amount (`Numeric(14,2)`), fiscal period
32. `expenses` — voucher no, project/site FKs, category, vendor, description, amount (`Numeric(14,2)`), status (`DRAFT`/`PENDING`/`APPROVED`/`REJECTED`/`PAID`), expense date, is_estimated flag (strictly separated)
33. `payments` — payment ref, direction (`CLIENT_INFLOW`/`VENDOR_OUTFLOW`/`PAYROLL_OUTFLOW`), project FK, counterparty, amount, status, paid date
34. `funding` — tranche name, source, project FK, committed/received amounts, expected/received dates, status
35. `approvals` — request code, type (`WORKFORCE_TRANSFER`/`WORKFORCE_ALLOCATION`/`BUDGET_INCREASE`/`PURCHASE_REQUEST`/`EXPENSE_APPROVAL`/`SCHEDULE_CHANGE`/`MATERIAL_ALLOCATION`), requester, financial/operational impact JSON, explanation, status (`REQUESTED`/`UNDER_REVIEW`/`APPROVED`/`REJECTED`), payload JSON for atomic execution on approve
36. `approval_history` — immutable state transition trail
37. `notifications` — targeted user/role alerts with severity & read flag
38. `operational_events` — injected or live incidents (`event_type`, severity, `is_simulated`, `before_snapshot`, `after_snapshot`, `impacted_entities`, `recommendations`)
39. `simulation_scenarios` — scenario type, parameters JSON, creator FK
40. `simulation_results` — original vs proposed JSON, deltas, assumptions, uncertainty range, recommendation
41. `audit_logs` — immutable who/what/when/entity/diff JSON record

> Note: Count is **41 normalized tables** (covering every entity requested plus junction and history tables for full auditability).
