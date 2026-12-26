from datetime import date, datetime, time, timedelta, timezone
from decimal import Decimal
import os
import random
import sys

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.database import Base, SessionLocal, engine
from app.core.permissions import ALL_PERMISSIONS, ROLE_DEFINITIONS
from app.core.security import hash_password
from app.models import (
    Approval,
    ApprovalHistory,
    Attendance,
    AuditLog,
    Budget,
    Equipment,
    EquipmentAssignment,
    EquipmentMaintenance,
    Expense,
    Funding,
    Inventory,
    InventoryTransaction,
    Material,
    Milestone,
    Notification,
    OperationalEvent,
    Organization,
    Payment,
    Permission,
    Project,
    ProjectPhase,
    PurchaseOrder,
    PurchaseOrderItem,
    Role,
    RolePermission,
    Shift,
    Site,
    Skill,
    Supplier,
    Task,
    TaskDependency,
    User,
    Worker,
    WorkerAvailability,
    WorkerSkill,
    WorkforceAssignment,
    WorkforceRequirement,
)
from app.services.progress import recalculate_project_completion

DEMO_PASSWORD = os.getenv("DEMO_SEED_PASSWORD", "Nirmaan@2026")

FIRST_NAMES = [
    "Aarav", "Rohan", "Vikram", "Suresh", "Rajesh", "Manoj", "Deepak", "Karan",
    "Arjun", "Santosh", "Prakash", "Nitin", "Sanjay", "Anil", "Ramesh", "Dinesh",
    "Vivek", "Harish", "Ganesh", "Mahesh", "Sunil", "Pankaj", "Ashok", "Vinod",
    "Ravi", "Ajay", "Vijay", "Mohan", "Naveen", "Imran", "Farhan", "Sameer",
    "Kavita", "Priya", "Meera", "Anita", "Sunita", "Rekha", "Pooja", "Neha",
    "Shubham", "Tushar", "Omkar", "Nikhil", "Sachin", "Pradeep", "Hemant", "Gaurav",
    "Devendra", "Brijesh",
]
LAST_NAMES = [
    "Sharma", "Patel", "Verma", "Yadav", "Nair", "Deshmukh", "Kulkarni", "Reddy",
    "Iyer", "Singh", "Kumar", "Gupta", "Joshi", "Rao", "Chauhan", "More",
    "Shinde", "Pawar", "Khan", "Ansari", "Naik", "Tiwari", "Mishra", "Thakur",
    "Bhat", "Mehta", "Das", "Mondal", "Sahu", "Biswas",
]

DEMO_ACCOUNTS = [
    ("SUPER_ADMIN", "Arjun Mehta", "admin@nirmaanops.demo", "Chief Platform Administrator"),
    ("OWNER_DIRECTOR", "Vikramaditya Rao", "director@nirmaanops.demo", "Managing Director"),
    ("PROJECT_MANAGER", "Priya Kulkarni", "pm@nirmaanops.demo", "Senior Project Manager"),
    ("SITE_SUPERVISOR", "Rohan Deshmukh", "supervisor@nirmaanops.demo", "Lead Site Supervisor"),
    ("HR_MANAGER", "Kavita Nair", "hr@nirmaanops.demo", "Head of Workforce & HR"),
    ("FINANCE_MANAGER", "Suresh Iyer", "finance@nirmaanops.demo", "VP Finance & Controls"),
    ("INVENTORY_MANAGER", "Manoj Verma", "inventory@nirmaanops.demo", "Materials & Fleet Lead"),
]


def _d(days_offset: int) -> date:
    return date.today() + timedelta(days=days_offset)


def seed_database(db: Session, reset: bool = False) -> dict:
    """Seeds an internally consistent 100-worker enterprise construction dataset."""
    if reset:
        # Release any open ORM transaction before dropping tables (critical on PostgreSQL & SQLite)
        db.rollback()
        db.expunge_all()
        Base.metadata.drop_all(bind=engine)
        Base.metadata.create_all(bind=engine)

    existing_org = db.execute(select(Organization).where(Organization.code == "BHARAT-INFRA")).scalar_one_or_none()
    if existing_org and not reset:
        return {"status": "already_seeded", "organization_id": existing_org.id}

    rng = random.Random(20260303)
    today = date.today()

    # 1. Organization
    org = Organization(
        name="Bharat InfraBuild Pvt. Ltd.",
        code="BHARAT-INFRA",
        currency="INR",
        timezone="Asia/Kolkata",
        headquarters="Baner Tech Park, Pune, Maharashtra",
        settings_json={
            "allocation_default_weights": {
                "skill_match": 0.35,
                "availability": 0.25,
                "experience": 0.15,
                "cost_efficiency": 0.15,
                "compatibility": 0.10,
            },
            "financial_year": "FY2026-27",
            "demo_mode": True,
        },
    )
    db.add(org)
    db.flush()

    # 2. Permissions & Roles
    perm_map = {}
    for code, (mod, desc) in ALL_PERMISSIONS.items():
        p = Permission(code=code, module=mod, description=desc)
        db.add(p)
        perm_map[code] = p
    db.flush()

    role_map = {}
    for rname, (display, desc, perm_codes) in ROLE_DEFINITIONS.items():
        r = Role(name=rname, display_name=display, description=desc, is_system=True)
        db.add(r)
        db.flush()
        for pc in perm_codes:
            db.add(RolePermission(role_id=r.id, permission_id=perm_map[pc].id))
        role_map[rname] = r
    db.flush()

    # 3. Users (hashed with bcrypt)
    pw_hash = hash_password(DEMO_PASSWORD)
    users = {}
    for role_name, full_name, email, title in DEMO_ACCOUNTS:
        u = User(
            organization_id=org.id,
            role_id=role_map[role_name].id,
            full_name=full_name,
            email=email,
            phone=f"+91 98200 {rng.randint(10000, 99999)}",
            title=title,
            password_hash=pw_hash,
            is_active=True,
        )
        db.add(u)
        users[role_name] = u

    # Extra PM and Supervisor
    pm2 = User(
        organization_id=org.id,
        role_id=role_map["PROJECT_MANAGER"].id,
        full_name="Deepak Joshi",
        email="pm2@nirmaanops.demo",
        phone="+91 98201 44512",
        title="Infrastructure Project Manager",
        password_hash=pw_hash,
        is_active=True,
    )
    sup2 = User(
        organization_id=org.id,
        role_id=role_map["SITE_SUPERVISOR"].id,
        full_name="Santosh Pawar",
        email="sup2@nirmaanops.demo",
        phone="+91 98201 55821",
        title="Senior Site Supervisor",
        password_hash=pw_hash,
        is_active=True,
    )
    db.add_all([pm2, sup2])
    db.flush()

    # 4. Shifts
    shift_day = Shift(
        organization_id=org.id, code="DAY", name="Day Shift",
        start_time=time(8, 0), end_time=time(16, 30), overtime_multiplier=Decimal("1.50"),
    )
    shift_eve = Shift(
        organization_id=org.id, code="EVE", name="Evening Shift",
        start_time=time(16, 0), end_time=time(0, 30), overtime_multiplier=Decimal("1.75"),
    )
    shift_gen = Shift(
        organization_id=org.id, code="GEN", name="General Shift",
        start_time=time(9, 0), end_time=time(17, 30), overtime_multiplier=Decimal("1.50"),
    )
    db.add_all([shift_day, shift_eve, shift_gen])
    db.flush()

    # 5. Skills (12 categories)
    skill_specs = [
        ("ELEC", "Electrician", "MEP", Decimal("1150.00"), "HT/LT wiring, switchgear, panel commissioning"),
        ("MASN", "Mason", "Civil", Decimal("900.00"), "Brickwork, block masonry, plastering & finishing"),
        ("CARP", "Carpenter", "Civil", Decimal("980.00"), "Shuttering, formwork, timber joinery"),
        ("PLMB", "Plumber", "MEP", Decimal("1050.00"), "Sanitary piping, drainage, hydro-testing"),
        ("WELD", "Welder", "Fabrication", Decimal("1120.00"), "Structural steel welding, arc & MIG"),
        ("PNTR", "Painter", "Finishing", Decimal("820.00"), "Interior/exterior coatings & waterproofing"),
        ("HEOP", "Heavy Equipment Operator", "Machinery", Decimal("1350.00"), "Tower crane, excavator & boom pump"),
        ("GLAB", "General Laborer", "Support", Decimal("650.00"), "Material handling, site clearing, curing"),
        ("SENG", "Site Engineer", "Engineering", Decimal("1950.00"), "QA/QC, surveying, BBS & layout"),
        ("SAFE", "Safety Officer", "HSE", Decimal("1650.00"), "Toolbox talks, PPE audits, hazard control"),
        ("BARB", "Bar Bender", "Civil", Decimal("940.00"), "Rebar cutting, bending & structural tying"),
        ("HVAC", "HVAC Technician", "MEP", Decimal("1200.00"), "Ducting, chillers, AHU & ventilation"),
    ]
    skills = {}
    for code, name, cat, wage, desc in skill_specs:
        s = Skill(code=code, name=name, category=cat, benchmark_daily_wage=wage, description=desc)
        db.add(s)
        skills[code] = s
    db.flush()

    # 6. Projects (5) & Sites (8)
    p1 = Project(
        organization_id=org.id, code="PRJ-001", name="Skyline Metro Commercial Tower",
        client_name="Skyline Properties LLP", location="Baner, Pune",
        description="22-storey Grade-A commercial tower with 3-level basement and smart MEP core.",
        start_date=_d(-140), expected_completion_date=_d(95),
        contract_value=Decimal("185000000.00"), approved_budget=Decimal("142000000.00"),
        manager_id=users["PROJECT_MANAGER"].id, status="ACTIVE", priority="HIGH",
    )
    p2 = Project(
        organization_id=org.id, code="PRJ-002", name="NH-48 Logistics Corridor Hub",
        client_name="Western Freight Infra Corp", location="Navi Mumbai",
        description="Pre-engineered warehousing hub, heavy pavement, and steel gantry corridor.",
        start_date=_d(-165), expected_completion_date=_d(48),
        contract_value=Decimal("240000000.00"), approved_budget=Decimal("188000000.00"),
        manager_id=pm2.id, status="ACTIVE", priority="CRITICAL",
    )
    p3 = Project(
        organization_id=org.id, code="PRJ-003", name="Greenfield Tech Campus Phase II",
        client_name="Greenfield Workspaces", location="Whitefield, Bengaluru",
        description="LEED-Gold IT campus block with atrium glazing and central chiller plant.",
        start_date=_d(-95), expected_completion_date=_d(130),
        contract_value=Decimal("152000000.00"), approved_budget=Decimal("115000000.00"),
        manager_id=users["PROJECT_MANAGER"].id, status="ACTIVE", priority="MEDIUM",
    )
    p4 = Project(
        organization_id=org.id, code="PRJ-004", name="Apex Multi-Specialty Hospital Wing",
        client_name="Apex Care Trust", location="Gachibowli, Hyderabad",
        description="180-bed surgical extension with clean-room HVAC and backup power bay.",
        start_date=_d(10), expected_completion_date=_d(240),
        contract_value=Decimal("128000000.00"), approved_budget=Decimal("98000000.00"),
        manager_id=pm2.id, status="APPROVED", priority="HIGH",
    )
    p5 = Project(
        organization_id=org.id, code="PRJ-005", name="Riverfront Civic Bridge Rehab",
        client_name="Surat Municipal Authority", location="Surat, Gujarat",
        description="Structural retrofitting, expansion joints, and LED deck lighting.",
        start_date=_d(-280), expected_completion_date=_d(-20), actual_completion_date=_d(-18),
        contract_value=Decimal("65000000.00"), approved_budget=Decimal("51000000.00"),
        manager_id=pm2.id, status="COMPLETED", priority="MEDIUM",
    )
    db.add_all([p1, p2, p3, p4, p5])
    db.flush()

    site_specs = [
        (p1, "SITE-A", "Site A — Skyline Core Tower", "Baner West, Pune", "Pune-West", users["SITE_SUPERVISOR"].id, 14, "ACTIVE", 1),
        (p1, "SITE-B", "Site B — Skyline MEP Wing", "Baner West, Pune", "Pune-West", users["SITE_SUPERVISOR"].id, 14, "ACTIVE", 0),
        (p2, "SITE-C", "Site C — NH-48 Steel Bay", "Panvel, Navi Mumbai", "Mumbai-South", sup2.id, 16, "ACTIVE", 2),
        (p2, "SITE-D", "Site D — NH-48 Freight Yard", "Panvel, Navi Mumbai", "Mumbai-South", sup2.id, 12, "ACTIVE", 1),
        (p3, "SITE-E", "Site E — Greenfield Block B", "Whitefield, Bengaluru", "Bengaluru-East", users["SITE_SUPERVISOR"].id, 14, "ACTIVE", 0),
        (p3, "SITE-F", "Site F — Greenfield Utility Plant", "Whitefield, Bengaluru", "Bengaluru-East", sup2.id, 10, "ACTIVE", 0),
        (p4, "SITE-G", "Site G — Apex Surgical Annex", "Gachibowli, Hyderabad", "Hyderabad-West", users["SITE_SUPERVISOR"].id, 8, "PLANNED", 0),
        (p5, "SITE-H", "Site H — Riverfront Bridge Span", "Surat Central", "Surat-Central", sup2.id, 4, "COMPLETED", 0),
    ]
    sites = {}
    for proj, code, name, loc, zone, sup_id, target, st, saf in site_specs:
        site = Site(
            project_id=proj.id, code=code, name=name, location=loc, zone=zone,
            supervisor_id=sup_id, target_workforce=target, status=st, safety_issues_count=saf,
            daily_notes=f"Active supervision under Bharat InfraBuild QA protocol ({st}).",
        )
        db.add(site)
        sites[code] = site
    db.flush()

    # 7. Phases, Tasks, Dependencies & Milestones
    def add_wbs(proj: Project, phase_defs: list, milestone_defs: list):
        created_tasks = []
        for idx, (pname, ps, pe, pweight, pstatus, task_defs) in enumerate(phase_defs, start=1):
            ph = ProjectPhase(
                project_id=proj.id, name=pname, sequence_order=idx,
                planned_start=_d(ps), planned_end=_d(pe), weight=Decimal(str(pweight)), status=pstatus,
            )
            db.add(ph)
            db.flush()
            for tcode, ttitle, site_code, skill_name, req_wf, ts, te, tweight, est_c, act_c, comp, tstatus, crit in task_defs:
                t = Task(
                    project_id=proj.id, phase_id=ph.id, site_id=sites[site_code].id,
                    code=tcode, title=ttitle, required_skill=skill_name,
                    required_workforce_count=req_wf, assigned_workforce_count=max(0, req_wf - (1 if tstatus == "DELAYED" else 0)),
                    planned_start=_d(ts), actual_start=_d(ts) if comp > 0 else None,
                    planned_end=_d(te), actual_end=_d(te) if tstatus == "COMPLETED" else None,
                    weight=Decimal(str(tweight)),
                    estimated_cost=Decimal(str(est_c)), actual_cost=Decimal(str(act_c)),
                    completion_pct=Decimal(str(comp)), status=tstatus, is_critical_path=crit,
                )
                db.add(t)
                created_tasks.append(t)
        db.flush()
        if len(created_tasks) >= 3:
            db.add(TaskDependency(task_id=created_tasks[1].id, depends_on_task_id=created_tasks[0].id, dependency_type="FS"))
            db.add(TaskDependency(task_id=created_tasks[2].id, depends_on_task_id=created_tasks[1].id, dependency_type="FS"))
        for mtitle, mday, mstatus, mcrit in milestone_defs:
            db.add(Milestone(
                project_id=proj.id, title=mtitle, target_date=_d(mday),
                actual_date=_d(mday - 1) if mstatus == "COMPLETED" else None,
                status=mstatus, is_critical=mcrit,
            ))

    add_wbs(
        p1,
        [
            ("Substructure & Foundation", -140, -75, 25, "COMPLETED", [
                ("T-101", "Piling & Basement Excavation", "SITE-A", "Heavy Equipment Operator", 6, -140, -105, 15, 18000000, 17400000, 100, "COMPLETED", True),
                ("T-102", "Mat Foundation Concreting", "SITE-A", "Mason", 10, -104, -75, 15, 16500000, 16900000, 100, "COMPLETED", True),
            ]),
            ("Superstructure Core", -74, 20, 40, "IN_PROGRESS", [
                ("T-103", "RCC Floors 1–14 Columns & Slabs", "SITE-A", "Bar Bender", 12, -74, -5, 25, 28000000, 26800000, 92, "IN_PROGRESS", True),
                ("T-104", "Floors 15–22 Core Shuttering", "SITE-A", "Carpenter", 10, -25, 22, 20, 21000000, 11800000, 56, "IN_PROGRESS", True),
            ]),
            ("MEP & Electrical Wing", -15, 85, 35, "IN_PROGRESS", [
                ("T-105", "HT/LT Panel Room & Risers", "SITE-B", "Electrician", 8, -15, 35, 15, 19500000, 5200000, 28, "IN_PROGRESS", True),
                ("T-106", "HVAC Ducting & Fire Piping", "SITE-B", "HVAC Technician", 6, 5, 78, 10, 15000000, 1800000, 12, "NOT_STARTED", False),
            ]),
        ],
        [
            ("Basement Handover", -75, "COMPLETED", True),
            ("Tower Topping-Out", 25, "UPCOMING", True),
            ("Electrical Energization", 65, "UPCOMING", True),
        ],
    )
    add_wbs(
        p2,
        [
            ("Site Grading & Heavy Pavement", -165, -90, 25, "COMPLETED", [
                ("T-201", "Earthwork & Sub-base Compaction", "SITE-D", "Heavy Equipment Operator", 8, -165, -110, 15, 24000000, 25100000, 100, "COMPLETED", True),
                ("T-202", "Container Yard PQC Pouring", "SITE-D", "Mason", 10, -108, -72, 15, 26000000, 27800000, 100, "COMPLETED", True),
            ]),
            ("Structural Steel Gantry Bay", -75, -2, 45, "IN_PROGRESS", [
                ("T-203", "Steel Truss Fabrication & Welding", "SITE-C", "Welder", 10, -75, -14, 25, 42000000, 44900000, 62, "DELAYED", True),
                ("T-204", "Crane Runway Beam Erection", "SITE-C", "Heavy Equipment Operator", 6, -35, -3, 20, 31000000, 24200000, 45, "DELAYED", True),
            ]),
            ("Roofing & Electrification", -10, 48, 30, "IN_PROGRESS", [
                ("T-205", "Warehouse Cladding & Drainage", "SITE-C", "Plumber", 6, -12, 32, 15, 22000000, 8100000, 22, "DELAYED", False),
                ("T-206", "Yard Floodlight & Substation", "SITE-D", "Electrician", 6, 4, 46, 10, 18000000, 2200000, 10, "NOT_STARTED", True),
            ]),
        ],
        [
            ("Yard Pavement Complete", -72, "COMPLETED", True),
            ("Steel Bay Erection", -2, "OVERDUE", True),
            ("Freight Hub Trial Run", 45, "UPCOMING", True),
        ],
    )
    add_wbs(
        p3,
        [
            ("Structural Shell", -95, -5, 40, "COMPLETED", [
                ("T-301", "Block B Foundation & Plinth", "SITE-E", "Mason", 10, -95, -50, 20, 22000000, 21200000, 100, "COMPLETED", True),
                ("T-302", "Post-Tensioned Slabs L1–L6", "SITE-E", "Bar Bender", 10, -49, -5, 25, 26000000, 25400000, 96, "IN_PROGRESS", True),
            ]),
            ("Facade & Central Plant", -10, 110, 60, "IN_PROGRESS", [
                ("T-303", "Unitized Curtain Wall Prep", "SITE-E", "Carpenter", 8, -10, 50, 25, 21000000, 8400000, 42, "IN_PROGRESS", False),
                ("T-304", "Chiller Plant & Cooling Towers", "SITE-F", "HVAC Technician", 6, -5, 72, 20, 19500000, 5600000, 30, "IN_PROGRESS", True),
                ("T-305", "Interior Painting & Finishing", "SITE-E", "Painter", 8, 45, 115, 10, 12000000, 0, 0, "NOT_STARTED", False),
            ]),
        ],
        [
            ("Structure Complete", -4, "UPCOMING", True),
            ("Chiller Commissioning", 75, "UPCOMING", True),
        ],
    )
    add_wbs(
        p4,
        [
            ("Pre-Construction Mobilization", 10, 60, 100, "PLANNED", [
                ("T-401", "Site Hoarding & Soil Verification", "SITE-G", "Site Engineer", 3, 10, 30, 40, 8500000, 0, 0, "NOT_STARTED", True),
                ("T-402", "Clean-Room Structural Layout", "SITE-G", "Mason", 6, 31, 80, 60, 19000000, 0, 0, "NOT_STARTED", True),
            ]),
        ],
        [("Groundbreaking Ceremony", 12, "UPCOMING", True)],
    )
    add_wbs(
        p5,
        [
            ("Rehabilitation Execution", -280, -20, 100, "COMPLETED", [
                ("T-501", "Deck Strengthening & Bearings", "SITE-H", "Welder", 6, -280, -140, 55, 28000000, 27200000, 100, "COMPLETED", True),
                ("T-502", "Asphalt Overlay & Civic Lighting", "SITE-H", "Electrician", 4, -139, -20, 45, 23000000, 22400000, 100, "COMPLETED", True),
            ]),
        ],
        [("Municipal Handover", -18, "COMPLETED", True)],
    )
    db.flush()
    for p in (p1, p2, p3, p4, p5):
        recalculate_project_completion(db, p.id)

    # 8. 100 Realistic Fictional Workers with verified skills & consistent assignments
    # Distribution totals exactly 100 workers
    worker_plan = [
        ("ELEC", 15, "Electrician"),
        ("MASN", 16, "Mason"),
        ("CARP", 10, "Carpenter"),
        ("PLMB", 8, "Plumber"),
        ("WELD", 9, "Welder"),
        ("PNTR", 6, "Painter"),
        ("HEOP", 7, "Heavy Equipment Operator"),
        ("GLAB", 12, "General Laborer"),
        ("SENG", 5, "Site Engineer"),
        ("SAFE", 4, "Safety Officer"),
        ("BARB", 4, "Bar Bender"),
        ("HVAC", 4, "HVAC Technician"),
    ]
    active_sites_list = [sites["SITE-A"], sites["SITE-B"], sites["SITE-C"], sites["SITE-D"], sites["SITE-E"], sites["SITE-F"]]
    zones = ["Pune-West", "Mumbai-South", "Bengaluru-East", "Hyderabad-West"]
    workers: list[Worker] = []
    idx_num = 1
    for code, count, desig in worker_plan:
        sk = skills[code]
        for j in range(count):
            fname = FIRST_NAMES[(idx_num * 7 + j) % len(FIRST_NAMES)]
            lname = LAST_NAMES[(idx_num * 3 + j * 2) % len(LAST_NAMES)]
            exp = Decimal(str(round(1.5 + ((idx_num * 13) % 130) / 10.0, 1)))
            wage_delta = Decimal(str(((idx_num * 37) % 240) - 90))
            wage = max(Decimal("580.00"), sk.benchmark_daily_wage + wage_delta)

            # Guarantee strong AVAILABLE pool including 6 electricians for demo Step 3-6!
            if code == "ELEC" and j < 6:
                avail_status = "AVAILABLE"
                assigned_site = None
                zone = "Pune-West" if j < 4 else "Mumbai-South"
            elif code == "ELEC" and j == 6:
                avail_status = "ON_LEAVE"
                assigned_site = None
                zone = "Pune-West"
            elif idx_num % 6 == 0:
                avail_status = "AVAILABLE"
                assigned_site = None
                zone = zones[idx_num % len(zones)]
            elif idx_num % 29 == 0:
                avail_status = "ON_LEAVE"
                assigned_site = None
                zone = zones[idx_num % len(zones)]
            else:
                avail_status = "ASSIGNED"
                # Intentionally keep SITE-B & SITE-C slightly under target so alerts show up
                assigned_site = active_sites_list[(idx_num + j) % len(active_sites_list)]
                if assigned_site.code == "SITE-B" and code == "ELEC":
                    assigned_site = sites["SITE-E"]
                zone = assigned_site.zone or "Pune-West"

            w = Worker(
                organization_id=org.id,
                worker_code=f"WRK-{idx_num:03d}",
                full_name=f"{fname} {lname}",
                phone=f"+91 98{rng.randint(10000000, 99999999)}",
                email=f"{fname.lower()}.{lname.lower()}.{idx_num}@workforce.demo",
                designation=f"Senior {desig}" if exp >= 7 else desig,
                primary_skill_id=sk.id,
                experience_years=exp,
                daily_wage=wage.quantize(Decimal("0.01")),
                location_zone=zone,
                availability_status=avail_status,
                employment_status="ACTIVE",
                current_project_id=assigned_site.project_id if assigned_site else None,
                current_site_id=assigned_site.id if assigned_site else None,
                joined_date=_d(-rng.randint(60, 750)),
            )
            db.add(w)
            db.flush()

            prof_lvl = "MASTER" if exp >= 9 else ("EXPERT" if exp >= 5 else ("INTERMEDIATE" if exp >= 2.5 else "BEGINNER"))
            prof_score = 95 if prof_lvl == "MASTER" else (88 if prof_lvl == "EXPERT" else (76 if prof_lvl == "INTERMEDIATE" else 62))
            db.add(WorkerSkill(
                worker_id=w.id, skill_id=sk.id, proficiency_level=prof_lvl,
                proficiency_score=prof_score, verified=(j % 5 != 4),
                verified_by_id=users["HR_MANAGER"].id if j % 5 != 4 else None,
                verified_at=datetime.now(timezone.utc) if j % 5 != 4 else None,
            ))

            # Add secondary skill for cross-trained workers
            if j % 3 == 0:
                sec_code = "HVAC" if code == "ELEC" else ("BARB" if code == "MASN" else "GLAB")
                if sec_code != code:
                    db.add(WorkerSkill(
                        worker_id=w.id, skill_id=skills[sec_code].id,
                        proficiency_level="INTERMEDIATE", proficiency_score=70, verified=True,
                        verified_by_id=users["HR_MANAGER"].id, verified_at=datetime.now(timezone.utc),
                    ))

            if avail_status == "ASSIGNED" and assigned_site:
                db.add(WorkforceAssignment(
                    worker_id=w.id, project_id=assigned_site.project_id, site_id=assigned_site.id,
                    shift_id=shift_day.id, start_date=_d(-30), end_date=_d(45),
                    daily_wage_agreed=w.daily_wage, status="ACTIVE",
                    assigned_by_id=users["HR_MANAGER"].id,
                    notes="Baseline operational site deployment",
                ))
            elif avail_status == "ON_LEAVE":
                db.add(WorkerAvailability(
                    worker_id=w.id, start_date=_d(-1), end_date=_d(4),
                    status="ON_LEAVE", reason="Approved family leave",
                ))

            workers.append(w)
            idx_num += 1
    db.flush()

    # 9. Historical Attendance (trailing 28 days for assigned workers)
    att_rows = []
    assigned_workers = [w for w in workers if w.availability_status == "ASSIGNED" and w.current_site_id and w.current_project_id]
    for offset in range(28, 0, -1):
        att_date = _d(-offset)
        if att_date.weekday() == 6:  # Sunday rest
            continue
        for w in assigned_workers:
            roll = rng.random()
            if roll < 0.80:
                st, ot = "PRESENT", Decimal("0.00")
                earned = w.daily_wage
            elif roll < 0.90:
                st, ot = "OVERTIME", Decimal("2.00")
                earned = (w.daily_wage * Decimal("1.375")).quantize(Decimal("0.01"))
            elif roll < 0.94:
                st, ot = "HALF_DAY", Decimal("0.00")
                earned = (w.daily_wage * Decimal("0.5")).quantize(Decimal("0.01"))
            elif roll < 0.98:
                st, ot = "ABSENT", Decimal("0.00")
                earned = Decimal("0.00")
            else:
                st, ot = "LEAVE", Decimal("0.00")
                earned = Decimal("0.00")

            att_rows.append(Attendance(
                worker_id=w.id, project_id=w.current_project_id, site_id=w.current_site_id,
                shift_id=shift_day.id, attendance_date=att_date, status=st,
                overtime_hours=ot, wage_earned=earned,
                recorded_by_id=users["SITE_SUPERVISOR"].id,
                approved_by_id=users["HR_MANAGER"].id if offset > 2 else None,
                is_approved=(offset > 2),
                is_simulated=False,
            ))
    db.bulk_save_objects(att_rows)
    db.flush()

    # 10. Open Workforce Requirements (ready for demo Step 4-6!)
    req_site_b = WorkforceRequirement(
        organization_id=org.id, project_id=p1.id, site_id=sites["SITE-B"].id,
        skill_id=skills["ELEC"].id, shift_id=shift_day.id,
        requested_by_id=users["PROJECT_MANAGER"].id,
        required_count=5, filled_count=0, min_experience_years=Decimal("2.0"),
        max_daily_wage=Decimal("1250.00"), start_date=_d(0), end_date=_d(21),
        priority="CRITICAL", status="OPEN",
        notes="Urgent HT/LT panel wiring & riser commissioning crew for Site B MEP Wing.",
    )
    req_site_c = WorkforceRequirement(
        organization_id=org.id, project_id=p2.id, site_id=sites["SITE-C"].id,
        skill_id=skills["WELD"].id, shift_id=shift_day.id,
        requested_by_id=pm2.id,
        required_count=3, filled_count=0, min_experience_years=Decimal("3.0"),
        max_daily_wage=Decimal("1250.00"), start_date=_d(1), end_date=_d(25),
        priority="HIGH", status="OPEN",
        notes="Recovery welders for overdue steel gantry truss fabrication.",
    )
    db.add_all([req_site_b, req_site_c])
    db.flush()

    # 11. Suppliers, Materials, Inventory, POs
    suppliers = [
        Supplier(organization_id=org.id, name="Tata BuildSteel Distributors", contact_person="Rakesh Gupta", phone="+91 98220 11223", email="orders@tatabuild.demo", category="Steel", rating=Decimal("4.80"), lead_time_days=4),
        Supplier(organization_id=org.id, name="UltraMix Cement & Concrete", contact_person="Harsha Rao", phone="+91 98220 33445", email="sales@ultramix.demo", category="Cement", rating=Decimal("4.60"), lead_time_days=2),
        Supplier(organization_id=org.id, name="Deccan Aggregates & Sand", contact_person="Sameer Khan", phone="+91 98220 55667", email="supply@deccanagg.demo", category="Aggregates", rating=Decimal("4.30"), lead_time_days=3),
        Supplier(organization_id=org.id, name="VoltGrid Electricals", contact_person="Neha Sharma", phone="+91 98220 77889", email="b2b@voltgrid.demo", category="Electrical", rating=Decimal("4.70"), lead_time_days=5),
    ]
    db.add_all(suppliers)
    db.flush()

    mat_specs = [
        ("MAT-CEM", "OPC 53 Grade Cement", "Cement", "Bags", Decimal("410.00"), Decimal("300.00"), suppliers[1].id),
        ("MAT-STL", "TMT Fe-550D Steel Rebar", "Steel", "Tons", Decimal("64500.00"), Decimal("25.00"), suppliers[0].id),
        ("MAT-SND", "River / M-Sand", "Aggregates", "Tons", Decimal("1450.00"), Decimal("80.00"), suppliers[2].id),
        ("MAT-AGG", "20mm Crushed Aggregate", "Aggregates", "Tons", Decimal("1150.00"), Decimal("90.00"), suppliers[2].id),
        ("MAT-BRK", "AAC Fly-Ash Blocks", "Masonry", "Units", Decimal("62.00"), Decimal("1500.00"), suppliers[2].id),
        ("MAT-PNT", "WeatherShield Exterior Paint", "Finishing", "Liters", Decimal("295.00"), Decimal("200.00"), suppliers[1].id),
        ("MAT-ELC", "Armored 3C Copper Cable", "Electrical", "Meters", Decimal("540.00"), Decimal("250.00"), suppliers[3].id),
        ("MAT-PLM", "CPVC Pressure Pipe 50mm", "Plumbing", "Meters", Decimal("210.00"), Decimal("180.00"), suppliers[3].id),
        ("MAT-SWG", "HT Switchgear Panel Modules", "Electrical", "Units", Decimal("48000.00"), Decimal("4.00"), suppliers[3].id),
        ("MAT-BIT", "Elastomeric Waterproofing", "Finishing", "Drums", Decimal("6800.00"), Decimal("15.00"), suppliers[1].id),
    ]
    materials = {}
    for sku, name, cat, unit, cost, min_s, sup_id in mat_specs:
        m = Material(
            organization_id=org.id, sku=sku, name=name, category=cat,
            unit=unit, unit_cost=cost, default_min_stock=min_s, preferred_supplier_id=sup_id,
        )
        db.add(m)
        materials[sku] = m
    db.flush()

    inv_seed = [
        ("SITE-A", "MAT-CEM", 620, 120, 300),
        ("SITE-A", "MAT-STL", 38, 8, 20),
        ("SITE-A", "MAT-SND", 140, 20, 80),
        ("SITE-A", "MAT-AGG", 180, 30, 90),
        ("SITE-B", "MAT-ELC", 180, 60, 250),   # Low stock alert!
        ("SITE-B", "MAT-SWG", 2, 0, 4),        # Low stock alert!
        ("SITE-B", "MAT-PLM", 320, 40, 180),
        ("SITE-C", "MAT-STL", 14, 6, 25),      # Critical Steel shortage alert!
        ("SITE-C", "MAT-CEM", 240, 80, 300),   # Low stock alert!
        ("SITE-C", "MAT-BIT", 28, 4, 15),
        ("SITE-D", "MAT-AGG", 220, 20, 90),
        ("SITE-D", "MAT-BRK", 3100, 400, 1500),
        ("SITE-E", "MAT-CEM", 540, 90, 280),
        ("SITE-E", "MAT-BRK", 4200, 600, 1500),
        ("SITE-E", "MAT-PNT", 450, 50, 200),
        ("SITE-F", "MAT-PLM", 260, 30, 150),
    ]
    for scode, msku, avail, resv, minl in inv_seed:
        mat = materials[msku]
        inv = Inventory(
            material_id=mat.id, site_id=sites[scode].id,
            quantity_available=Decimal(str(avail)), quantity_reserved=Decimal(str(resv)),
            min_stock_level=Decimal(str(minl)), last_restocked_at=datetime.now(timezone.utc) - timedelta(days=rng.randint(3, 18)),
        )
        db.add(inv)
        db.flush()
        db.add(InventoryTransaction(
            inventory_id=inv.id, material_id=mat.id, site_id=sites[scode].id,
            txn_type="IN", quantity=Decimal(str(avail)), unit_cost=mat.unit_cost,
            total_value=(Decimal(str(avail)) * mat.unit_cost).quantize(Decimal("0.01")),
            reference_type="OPENING_STOCK", notes="Verified opening site stock ledger",
            created_by_id=users["INVENTORY_MANAGER"].id,
        ))

    po1 = PurchaseOrder(
        organization_id=org.id, po_number="PO-2026-1041", supplier_id=suppliers[0].id,
        project_id=p2.id, site_id=sites["SITE-C"].id, total_amount=Decimal("1935000.00"),
        status="PENDING", expected_delivery_date=_d(6), created_by_id=users["INVENTORY_MANAGER"].id,
        notes="Urgent 30-ton TMT Steel replenishment for NH-48 gantry bay.",
    )
    db.add(po1)
    db.flush()
    db.add(PurchaseOrderItem(
        purchase_order_id=po1.id, material_id=materials["MAT-STL"].id,
        quantity=Decimal("30.00"), unit_price=Decimal("64500.00"), line_total=Decimal("1935000.00"),
    ))

    # 12. Equipment (12 assets)
    eq_specs = [
        ("EQ-TC01", "Potain Tower Crane MC-85", "Crane", "Potain", "OWNED", 14500, "IN_USE", 88, "SITE-A", 22),
        ("EQ-TC02", "Liebherr Tower Crane 132", "Crane", "Liebherr", "RENTED", 18500, "IN_USE", 76, "SITE-C", 8),
        ("EQ-EX01", "CAT 320D Hydraulic Excavator", "Excavator", "Caterpillar", "OWNED", 9800, "IN_USE", 84, "SITE-D", 35),
        ("EQ-EX02", "Komatsu PC210 Excavator", "Excavator", "Komatsu", "RENTED", 10200, "IDLE", 91, "SITE-E", 42),
        ("EQ-CM01", "Schwing Concrete Pump 36m", "Concrete Pump", "Schwing Stetter", "OWNED", 12000, "IN_USE", 81, "SITE-A", 18),
        ("EQ-CM02", "Ajax Fiori Self-Loading Mixer", "Mixer", "Ajax", "OWNED", 5500, "IN_USE", 86, "SITE-E", 27),
        ("EQ-CM03", "Transit Mixer 6 Cum TM-04", "Mixer", "Tata", "OWNED", 4800, "MAINTENANCE", 59, "SITE-C", 2),
        ("EQ-DG01", "Kirloskar 250kVA DG Set", "Generator", "Kirloskar", "OWNED", 3400, "IN_USE", 92, "SITE-B", 50),
        ("EQ-DG02", "Cummins 500kVA DG Set", "Generator", "Cummins", "RENTED", 6200, "IDLE", 95, "SITE-F", 60),
        ("EQ-BL01", "JCB 3DX Backhoe Loader", "Loader", "JCB", "OWNED", 4900, "IN_USE", 79, "SITE-D", 14),
        ("EQ-SC01", "Genie Scissor Lift GS-3246", "Aerial Lift", "Genie", "RENTED", 3800, "AVAILABLE", 93, None, 40),
        ("EQ-RL01", "Volvo Soil Compactor SD110", "Compactor", "Volvo", "OWNED", 6100, "AVAILABLE", 89, None, 31),
    ]
    for code, name, cat, mfg, own, cost, st, health, scode, m_days in eq_specs:
        eq = Equipment(
            organization_id=org.id, asset_code=code, name=name, category=cat,
            manufacturer=mfg, ownership_type=own, daily_operating_cost=Decimal(str(cost)),
            status=st, health_score=health,
            current_site_id=sites[scode].id if scode else None,
            next_maintenance_date=_d(m_days),
        )
        db.add(eq)
        db.flush()
        if st == "IN_USE" and scode:
            db.add(EquipmentAssignment(
                equipment_id=eq.id, project_id=sites[scode].project_id, site_id=sites[scode].id,
                start_date=_d(-45), end_date=_d(60), status="ACTIVE",
            ))
        if st == "MAINTENANCE":
            db.add(EquipmentMaintenance(
                equipment_id=eq.id, maintenance_type="REPAIR",
                issue_summary="Hydraulic drum seal replacement and calibration",
                scheduled_date=_d(-1), cost=Decimal("68000.00"), vendor="Ajax Authorized Service",
                status="IN_PROGRESS",
            ))

    # 13. Financials: Budgets, Expenses (actual + estimated + 2 anomalies), Payments, Funding
    budget_splits = [
        (p1, [("LABOR", 38000000, 22000000), ("MATERIAL", 62000000, 35500000), ("EQUIPMENT", 19000000, 10500000), ("TRANSPORT", 9000000, 5000000), ("OPERATIONAL", 8000000, 4200000), ("CONTINGENCY", 6000000, 0)]),
        (p2, [("LABOR", 48000000, 31000000), ("MATERIAL", 84000000, 59000000), ("EQUIPMENT", 28000000, 19500000), ("TRANSPORT", 12000000, 8200000), ("OPERATIONAL", 10000000, 6200000), ("CONTINGENCY", 6000000, 0)]),
        (p3, [("LABOR", 31000000, 14500000), ("MATERIAL", 51000000, 24000000), ("EQUIPMENT", 15000000, 7200000), ("TRANSPORT", 7000000, 3100000), ("OPERATIONAL", 6000000, 2800000), ("CONTINGENCY", 5000000, 0)]),
        (p4, [("LABOR", 28000000, 0), ("MATERIAL", 44000000, 0), ("EQUIPMENT", 12000000, 0), ("TRANSPORT", 5000000, 0), ("OPERATIONAL", 5000000, 0), ("CONTINGENCY", 4000000, 0)]),
        (p5, [("LABOR", 15000000, 15000000), ("MATERIAL", 22000000, 22000000), ("EQUIPMENT", 8000000, 8000000), ("TRANSPORT", 3000000, 3000000), ("OPERATIONAL", 2000000, 2000000), ("CONTINGENCY", 1000000, 0)]),
    ]
    for proj, cats in budget_splits:
        for cat, appr, plan in cats:
            db.add(Budget(
                project_id=proj.id, category=cat, fiscal_period="FY2026-27",
                approved_amount=Decimal(str(appr)), planned_to_date=Decimal(str(plan)),
            ))

    exp_v = 1
    monthly_expense_templates = [
        (p1, "SITE-A", "LABOR", "Direct Payroll", "Substructure & core mason payroll", 10800000, -110, "PAID"),
        (p1, "SITE-A", "LABOR", "Direct Payroll", "RCC crew & bar bender wages", 10400000, -52, "PAID"),
        (p1, "SITE-A", "MATERIAL", "UltraMix Cement", "Ready-mix concrete & OPC 53 batches", 17200000, -95, "PAID"),
        (p1, "SITE-A", "MATERIAL", "Tata BuildSteel", "Fe-550D rebar lot #114", 16800000, -40, "PAID"),
        (p1, "SITE-A", "EQUIPMENT", "Schwing Fleet", "Crane & concrete pump operating charges", 5600000, -60, "PAID"),
        (p1, "SITE-B", "EQUIPMENT", "Kirloskar Power", "Site DG fuel & tower hoist lease", 4900000, -25, "APPROVED"),
        (p1, "SITE-A", "TRANSPORT", "Western Haulage", "Aggregate tipper & crane mobilization", 4600000, -35, "PAID"),
        (p1, "SITE-A", "OPERATIONAL", "Site Admin", "Safety PPE, power & testing lab", 3800000, -20, "PAID"),
        # P2 has actual overrun + cost anomalies for IsolationForest!
        (p2, "SITE-D", "LABOR", "Direct Payroll", "Yard grading & PQC shift wages", 16200000, -125, "PAID"),
        (p2, "SITE-C", "LABOR", "Direct Payroll", "Steel gantry welding & overtime surge", 17800000, -32, "PAID"),
        (p2, "SITE-C", "MATERIAL", "Tata BuildSteel", "Structural truss plate delivery", 28500000, -82, "PAID"),
        (p2, "SITE-C", "MATERIAL", "Tata BuildSteel", "Spot-rate emergency steel buy (anomaly)", 42900000, -14, "APPROVED"),
        (p2, "SITE-C", "EQUIPMENT", "Liebherr Rentals", "Heavy crane rental & surge shift fee", 19800000, -44, "PAID"),
        (p2, "SITE-C", "TRANSPORT", "Express Freight", "Expedited steel trailer convoy (anomaly)", 13900000, -12, "PAID"),
        (p2, "SITE-D", "OPERATIONAL", "Site Admin", "Night-shift diesel & permit compliance", 6900000, -22, "PAID"),
        # P3
        (p3, "SITE-E", "LABOR", "Direct Payroll", "PT slab crew & masonry wages", 14200000, -58, "PAID"),
        (p3, "SITE-E", "MATERIAL", "UltraMix Cement", "Foundation & slab RMC pours", 14600000, -68, "PAID"),
        (p3, "SITE-F", "MATERIAL", "VoltGrid Electricals", "Chiller piping & risers advance", 9200000, -18, "APPROVED"),
        (p3, "SITE-E", "EQUIPMENT", "Ajax Fleet", "Mixer & excavator monthly lease", 6900000, -30, "PAID"),
        (p3, "SITE-E", "TRANSPORT", "Metro Logistics", "Site material haulage", 2900000, -28, "PAID"),
        (p3, "SITE-E", "OPERATIONAL", "Site Admin", "LEED testing & safety audits", 2600000, -15, "PAID"),
        # P5 completed
        (p5, "SITE-H", "LABOR", "Direct Payroll", "Bridge retrofit full payroll", 14800000, -160, "PAID"),
        (p5, "SITE-H", "MATERIAL", "Tata BuildSteel", "Structural bearing & steel retrofit", 21600000, -140, "PAID"),
        (p5, "SITE-H", "EQUIPMENT", "Owned Fleet", "Gantry & asphalt paver charges", 7900000, -120, "PAID"),
        (p5, "SITE-H", "TRANSPORT", "Surat Haul", "Debris & overlay logistics", 2900000, -90, "PAID"),
        (p5, "SITE-H", "OPERATIONAL", "Site Admin", "Traffic diversion & municipal QA", 1900000, -60, "PAID"),
    ]
    for proj, scode, cat, vendor, desc, amt, off, st in monthly_expense_templates:
        db.add(Expense(
            organization_id=org.id, voucher_number=f"EXP-26-{exp_v:04d}",
            project_id=proj.id, site_id=sites[scode].id, category=cat, vendor=vendor,
            description=desc, amount=Decimal(str(amt)), expense_date=_d(off), status=st,
            is_estimated=False, submitted_by_id=users["PROJECT_MANAGER"].id,
            approved_by_id=users["FINANCE_MANAGER"].id if st in ("APPROVED", "PAID") else None,
        ))
        exp_v += 1

    # Add 6 smaller normal expenses for strong statistical baseline in IsolationForest
    for k in range(6):
        db.add(Expense(
            organization_id=org.id, voucher_number=f"EXP-26-{exp_v:04d}",
            project_id=p1.id if k % 2 == 0 else p3.id,
            site_id=sites["SITE-A"].id if k % 2 == 0 else sites["SITE-E"].id,
            category="MATERIAL" if k < 3 else "TRANSPORT",
            vendor="Deccan Aggregates" if k < 3 else "Metro Logistics",
            description="Routine site replenishment batch",
            amount=Decimal(str(11500000 if k < 3 else 3200000)),
            expense_date=_d(-16 - k * 9), status="PAID", is_estimated=False,
            submitted_by_id=users["SITE_SUPERVISOR"].id,
            approved_by_id=users["FINANCE_MANAGER"].id,
        ))
        exp_v += 1

    # Add separate PENDING expense & ESTIMATED commitment (never mixed with actuals!)
    pending_exp = Expense(
        organization_id=org.id, voucher_number=f"EXP-26-{exp_v:04d}",
        project_id=p2.id, site_id=sites["SITE-C"].id, category="EQUIPMENT",
        vendor="Liebherr India", description="Auxiliary 100T mobile crane 10-day surge hire",
        amount=Decimal("1850000.00"), expense_date=_d(-1), status="PENDING",
        is_estimated=False, submitted_by_id=pm2.id,
    )
    est_exp = Expense(
        organization_id=org.id, voucher_number=f"EST-26-{exp_v + 1:04d}",
        project_id=p1.id, site_id=sites["SITE-B"].id, category="MATERIAL",
        vendor="VoltGrid Electricals", description="Estimated Q2 switchgear package (not yet invoiced)",
        amount=Decimal("6400000.00"), expense_date=_d(15), status="APPROVED",
        is_estimated=True, submitted_by_id=users["PROJECT_MANAGER"].id,
    )
    db.add_all([pending_exp, est_exp])
    db.flush()

    payments_seed = [
        ("PAY-26-001", p1, "CLIENT_INFLOW", "Skyline Properties LLP", 78000000, -45, -50, "PAID"),
        ("PAY-26-002", p2, "CLIENT_INFLOW", "Western Freight Infra Corp", 96000000, -30, -35, "PAID"),
        ("PAY-26-003", p3, "CLIENT_INFLOW", "Greenfield Workspaces", 54000000, -20, -25, "PAID"),
        ("PAY-26-004", p5, "CLIENT_INFLOW", "Surat Municipal Authority", 65000000, -15, -18, "PAID"),
        ("PAY-26-005", p2, "VENDOR_OUTFLOW", "Tata BuildSteel Distributors", 8200000, None, 7, "SCHEDULED"),
        ("PAY-26-006", p1, "PAYROLL_OUTFLOW", "Monthly Site Payroll Batch", 4800000, None, 5, "SCHEDULED"),
        ("PAY-26-007", p2, "VENDOR_OUTFLOW", "Liebherr Rentals", 2400000, None, -4, "OVERDUE"),
    ]
    for pref, proj, direc, cp, amt, pday, dday, st in payments_seed:
        db.add(Payment(
            organization_id=org.id, payment_ref=pref, project_id=proj.id,
            direction=direc, counterparty=cp, amount=Decimal(str(amt)),
            payment_date=_d(pday) if pday is not None else None,
            due_date=_d(dday), status=st, method="RTGS",
        ))

    funding_seed = [
        (p1, "Tranche 1 — Mobilization Advance", "Skyline Properties", 60000000, 60000000, -135, -136, "RECEIVED"),
        (p1, "Tranche 2 — Superstructure Milestone", "Skyline Properties", 55000000, 38000000, -25, -20, "PARTIAL"),
        (p2, "Tranche 1 — Infrastructure Line", "HDFC Infra Credit", 120000000, 96000000, -150, -148, "PARTIAL"),
        (p2, "Tranche 2 — Steel Completion Release", "Western Freight", 68000000, 0, 12, None, "COMMITTED"),
        (p3, "Tranche 1 — Campus Seed Funding", "Greenfield Treasury", 80000000, 54000000, -85, -80, "PARTIAL"),
        (p4, "Sanction Letter — Medical Expansion", "Apex Care Trust", 50000000, 0, 20, None, "COMMITTED"),
    ]
    for proj, tname, src, comm, rec, eday, rday, st in funding_seed:
        db.add(Funding(
            project_id=proj.id, tranche_name=tname, source=src,
            committed_amount=Decimal(str(comm)), received_amount=Decimal(str(rec)),
            expected_date=_d(eday), received_date=_d(rday) if rday is not None else None, status=st,
        ))

    # 14. Approvals Queue
    appr_seed = [
        ("APR-26-101", "PURCHASE_REQUEST", "Emergency 30T TMT Steel PO — Site C", "Replenish critical rebar below minimum stock at NH-48 Steel Bay.", p2.id, sites["SITE-C"].id, users["INVENTORY_MANAGER"].id, 1935000, {"impact": "Prevents 4-day gantry delay", "stock_gap": "17 tons"}, {"purchase_order_id": po1.id}, "REQUESTED"),
        ("APR-26-102", "EXPENSE_APPROVAL", "Auxiliary 100T Mobile Crane Hire", "Short-term crane mobilization to clear overdue truss erection.", p2.id, sites["SITE-C"].id, pm2.id, 1850000, {"impact": "Recovers ~5 critical-path days"}, {"expense_id": pending_exp.id}, "UNDER_REVIEW"),
        ("APR-26-103", "BUDGET_INCREASE", "NH-48 Steel Escalation Contingency", "Release ₹45L contingency buffer for elevated Fe-550D steel spot pricing.", p2.id, sites["SITE-C"].id, pm2.id, 4500000, {"utilization_before": "68.5%", "impact": "Covers Q2 price volatility"}, {"project_id": p2.id, "amount": 4500000}, "REQUESTED"),
    ]
    for acode, atype, title, desc, pid, sid, req_id, fimp, oimp, epayload, st in appr_seed:
        ap = Approval(
            organization_id=org.id, request_code=acode, request_type=atype,
            title=title, description=desc, project_id=pid, site_id=sid,
            requester_id=req_id, financial_impact=Decimal(str(fimp)),
            operational_impact_json=oimp, supporting_explanation="Auto-linked operational telemetry verifies priority.",
            execution_payload_json=epayload, status=st,
        )
        db.add(ap)
        db.flush()
        db.add(ApprovalHistory(approval_id=ap.id, from_status=None, to_status=st, actor_id=req_id, notes="Submitted into centralized governance queue."))

    # 15. Initial Notifications, Event & Audit Logs
    db.add_all([
        Notification(organization_id=org.id, target_role="OWNER_DIRECTOR", title="Critical Steel Stock — Site C", message="TMT Fe-550D Steel dropped to 8 tons net available vs 25 ton minimum threshold.", severity="CRITICAL", category="INVENTORY", link_url="/inventory"),
        Notification(organization_id=org.id, target_role="PROJECT_MANAGER", title="Open Requirement: 5 Electricians", message="Site B MEP Wing requires 5 verified electricians for HT/LT commissioning.", severity="WARNING", category="ALLOCATION", link_url="/allocation"),
        Notification(organization_id=org.id, target_role="FINANCE_MANAGER", title="Expense Outlier Detected", message="IsolationForest flagged 2 NH-48 expense vouchers above expected category baseline.", severity="WARNING", category="FINANCE", link_url="/intelligence"),
    ])
    db.add(OperationalEvent(
        organization_id=org.id, event_code="EVT-INIT-001", event_type="STEEL_SHORTAGE",
        title="Baseline Alert: NH-48 Steel Rebar Tightness",
        description="Initial baseline telemetry captured low net steel stock on Site C prior to PO-2026-1041 approval.",
        severity="HIGH", project_id=p2.id, site_id=sites["SITE-C"].id, is_simulated=False,
        parameters_json={"source": "inventory_monitor"},
        before_snapshot_json={}, after_snapshot_json={},
        impacted_projects_json=[{"project_id": p2.id, "project_name": p2.name, "impact": "8t net steel available vs 25t min"}],
        recommendations_json=[{"action": "Approve PO-2026-1041 in Approvals Center", "priority": "CRITICAL", "link": "/approvals"}],
        status="ACTIVE",
    ))
    db.add(AuditLog(
        organization_id=org.id, actor_email="system", actor_role="SYSTEM",
        action="DEMO_DATABASE_SEEDED", entity_type="organization", entity_id=org.id,
        details_json={"workers": len(workers), "projects": 5, "sites": 8, "skills": 12},
    ))

    db.commit()
    return {
        "status": "seeded",
        "organization_id": org.id,
        "workers": len(workers),
        "projects": 5,
        "sites": 8,
        "demo_password": DEMO_PASSWORD,
        "accounts": [a[2] for a in DEMO_ACCOUNTS],
    }


if __name__ == "__main__":
    reset_flag = "--reset" in sys.argv
    if_empty = "--if-empty" in sys.argv
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        if if_empty:
            has_org = db.execute(select(Organization)).scalars().first()
            has_proj = db.execute(select(Project)).scalars().first()
            if has_org and has_proj:
                print("Database already populated; skipping seed.")
                sys.exit(0)
            if has_org and not has_proj:
                print("Partial/empty organization detected; resetting and re-seeding full demo dataset...")
                reset_flag = True
        res = seed_database(db, reset=reset_flag)
        print(f"NIRMAANOPS seed complete: {res}")
    finally:
        db.close()
