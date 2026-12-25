import json
import logging
import re
from typing import Any, Dict, List, Optional

from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.core.config import get_settings
from app.core.permissions import AuthContext
from app.models.operations import OperationalEvent
from app.models.projects import Site
from app.models.workforce import Skill, Worker, WorkforceRequirement
from app.services.ai_engine import (
    analyze_resource_optimization,
    compute_project_risk_scores,
    detect_cost_anomalies,
)
from app.services.finance import compute_portfolio_financials
from app.services.progress import get_project_schedule_health

logger = logging.getLogger("nirmaanops.ai_assistant")


def get_assistant_status() -> Dict[str, Any]:
    """Reports active AI assistant engine status without exposing any secret values."""
    settings = get_settings()
    gemini_key_set = bool(settings.GEMINI_API_KEY and settings.GEMINI_API_KEY.strip())
    sdk_installed = False
    try:
        from google import genai  # noqa: F401
        sdk_installed = True
    except Exception:
        sdk_installed = False

    active = gemini_key_set and sdk_installed
    return {
        "provider": "google-gemini",
        "gemini_configured": gemini_key_set,
        "gemini_sdk_installed": sdk_installed,
        "gemini_active": active,
        "model": settings.GEMINI_MODEL,
        "mode": "gemini_live_db_grounded" if active else "deterministic_live_db_fallback",
    }


def _build_rbac_live_context(db: Session, ctx: AuthContext) -> tuple[Dict[str, Any], List[str]]:
    """
    Collects a compact, factual, RBAC-scoped live DB snapshot to ground Gemini responses.
    Strictly omits financial data when caller lacks `finance:read`.
    """
    org_id = ctx.organization_id
    can_fin = ctx.has("finance:read")

    risks = compute_project_risk_scores(db, org_id)
    opt = analyze_resource_optimization(db, org_id)
    workers = db.execute(
        select(Worker)
        .options(joinedload(Worker.primary_skill))
        .where(Worker.organization_id == org_id, Worker.employment_status == "ACTIVE")
    ).unique().scalars().all()
    open_reqs = db.execute(
        select(WorkforceRequirement).where(
            WorkforceRequirement.organization_id == org_id,
            WorkforceRequirement.status.in_(("OPEN", "PARTIALLY_FILLED")),
        )
    ).scalars().all()
    events = db.execute(
        select(OperationalEvent)
        .where(OperationalEvent.organization_id == org_id)
        .order_by(OperationalEvent.created_at.desc())
        .limit(5)
    ).scalars().all()

    skills_summary: Dict[str, Dict[str, Any]] = {}
    for w in workers:
        sk_name = w.primary_skill.name if w.primary_skill else "Other"
        bucket = skills_summary.setdefault(
            sk_name,
            {"total": 0, "available": 0, "assigned": 0, "unavailable": 0, "available_names": []},
        )
        bucket["total"] += 1
        if w.availability_status == "AVAILABLE":
            bucket["available"] += 1
            if len(bucket["available_names"]) < 6:
                bucket["available_names"].append(f"{w.full_name} ({w.worker_code})")
        elif w.availability_status == "ASSIGNED":
            bucket["assigned"] += 1
        else:
            bucket["unavailable"] += 1

    sources = [
        "projects",
        "tasks",
        "sites",
        "workers",
        "skills",
        "workforce_requirements",
        "inventory",
        "operational_events",
    ]
    context: Dict[str, Any] = {
        "user_role": ctx.role_name,
        "finance_access_granted": can_fin,
        "projects_and_delay_risks": [
            {
                "code": r["project_code"],
                "name": r["project_name"],
                "status": r["status"],
                "completion_pct": r["completion_pct"],
                "schedule_variance_pct": r["schedule_variance_pct"],
                "risk_score": r["risk_score"],
                "risk_level": r["risk_level"],
                "delayed_tasks_count": r["delayed_tasks_count"],
                "open_workforce_slots": r["open_workforce_slots"],
                "low_stock_items": r["low_stock_items"],
                "drivers": r["drivers"],
            }
            for r in risks
        ],
        "workforce_totals": {
            "active_total": len(workers),
            "available_bench": opt["available_bench_count"],
            "assigned": sum(1 for w in workers if w.availability_status == "ASSIGNED"),
            "unavailable_or_leave": sum(1 for w in workers if w.availability_status not in ("AVAILABLE", "ASSIGNED")),
        },
        "workforce_by_skill": skills_summary,
        "site_workforce_balance": opt["site_workforce_balance"],
        "open_workforce_requirements_count": len(open_reqs),
        "material_shortages": opt["material_shortages"][:10],
        "idle_or_down_equipment": opt["idle_or_down_equipment"][:10],
        "recent_operational_events": [
            {
                "code": e.event_code,
                "title": e.title,
                "severity": e.severity,
                "is_simulated": e.is_simulated,
                "status": e.status,
                "impacted_projects": e.impacted_projects_json,
            }
            for e in events
        ],
    }

    if can_fin:
        fin = compute_portfolio_financials(db, org_id)
        anom = detect_cost_anomalies(db, org_id)
        sources.extend(["budgets", "expenses"])
        context["financial_summary_inr"] = {
            "approved_budget": fin["total_approved_budget"],
            "actual_approved_paid_expenses": fin["total_actual_expenses"],
            "budget_utilization_pct": fin["budget_utilization_pct"],
            "remaining_budget": fin["total_remaining_budget"],
            "pending_unapproved_expenses": fin["total_pending_expenses"],
            "estimated_commitments_separate": fin["total_estimated_commitments"],
            "cost_anomaly_count": anom["anomaly_count"],
            "top_anomalies": [
                {
                    "voucher": a["voucher_number"],
                    "project": a["project_name"],
                    "category": a["category"],
                    "actual_amount": a["actual_amount"],
                    "median_baseline": a["expected_category_baseline"],
                    "deviation_pct": a["deviation_pct"],
                }
                for a in anom["anomalies"][:5]
            ],
        }

    return context, sources


def _call_gemini(
    question: str,
    context: Dict[str, Any],
    api_key: str,
    model_name: str,
) -> Optional[str]:
    """Invokes Google Gemini via the official google-genai SDK grounded on live DB JSON."""
    from google import genai
    from google.genai import types

    system_instruction = (
        "You are the NIRMAANOPS Enterprise Construction Operations Assistant. "
        "Answer in the same language style as the user (English, Hindi, or Hinglish) clearly and concisely. "
        "CRITICAL GROUNDING RULES:\n"
        "1. Use ONLY facts, project names, worker counts, stock figures, and ₹ monetary values present in LIVE_DATABASE_CONTEXT_JSON.\n"
        "2. NEVER invent, guess, or fabricate missing records or metrics.\n"
        "3. If finance_access_granted is false and the user asks about budgets, expenses, costs, or money, politely deny access citing missing `finance:read` permission.\n"
        "4. Always label simulated operational events clearly as [SIMULATED].\n"
        "5. Keep actual approved/paid expenses strictly distinct from pending or estimated commitments.\n"
        "6. Recommend actionable next steps inside NIRMAANOPS (Smart Allocation, What-If Simulator, Approvals) when appropriate.\n"
        "7. Respond in clean plain-text bullets (no raw JSON dumps)."
    )

    prompt = (
        f"LIVE_DATABASE_CONTEXT_JSON:\n{json.dumps(context, default=str)}\n\n"
        f"USER_QUESTION:\n{question}"
    )

    client = genai.Client(api_key=api_key)
    response = client.models.generate_content(
        model=model_name,
        contents=prompt,
        config=types.GenerateContentConfig(
            system_instruction=system_instruction,
            temperature=0.2,
            max_output_tokens=700,
        ),
    )
    text = getattr(response, "text", None)
    return text.strip() if text else None


def _answer_deterministic(
    db: Session,
    ctx: AuthContext,
    question: str,
    engine_mode: str,
    model_name: str,
    fallback_reason: Optional[str] = None,
) -> Dict[str, Any]:
    """Deterministic RBAC-scoped live-DB query engine (always available offline or without API key)."""
    org_id = ctx.organization_id
    q = question.strip().lower()

    sources: List[str] = []
    structured_data: Dict[str, Any] = {}
    suggestions: List[str] = [
        "Which project has the highest delay risk?",
        "How many electricians are available?",
        "What is our remaining budget?",
        "Which materials are running low?",
        "Suggest a recovery strategy for the current workforce shortage",
    ]

    def _wrap(answer: str, intent: str, srcs: List[str], data: Dict[str, Any]) -> Dict[str, Any]:
        payload: Dict[str, Any] = {
            "answer": answer,
            "intent": intent,
            "engine": engine_mode,
            "model": model_name,
            "gemini_active": False,
            "sources": srcs,
            "data": data,
            "follow_ups": suggestions,
        }
        if fallback_reason:
            payload["fallback_reason"] = fallback_reason
        return payload

    # 1. Transfer scenario check
    if "transfer" in q and ("worker" in q or "electrician" in q or "mason" in q):
        match = re.search(r"(\d+)", q)
        count = int(match.group(1)) if match else 5
        opt = analyze_resource_optimization(db, org_id)
        surplus = [s for s in opt["site_workforce_balance"] if s["variance"] > 0]
        deficit = [s for s in opt["site_workforce_balance"] if s["variance"] < 0]
        sources = ["sites", "workers", "workforce_assignments"]
        answer = (
            f"If you transfer **{count} workers**, pulling from surplus sites minimizes delay risk. "
            + (
                f"Currently **{surplus[-1]['site_name']}** has the largest surplus ({surplus[-1]['assigned']}/{surplus[-1]['target']}), "
                if surplus
                else "No site currently shows a large headcount surplus — consider bench workers first. "
            )
            + (
                f"while **{deficit[0]['site_name']}** has the largest gap ({deficit[0]['assigned']}/{deficit[0]['target']}). "
                if deficit
                else ""
            )
            + f"There are also **{opt['available_bench_count']} available bench workers** ready without pulling anyone off active shifts. "
            "Run an isolated **What-If Transfer Simulation** to see exact ₹ mobilization cost, coverage %, and sender delay delta before requesting approval."
        )
        structured_data = {"bench_available": opt["available_bench_count"], "surplus_sites": surplus[-2:], "understaffed_sites": deficit[:2]}
        return _wrap(answer, "TRANSFER_IMPACT", sources, structured_data)

    # 2. Recovery strategy after event/shortage
    if "recovery" in q or ("shortage" in q and ("worker" in q or "workforce" in q or "absent" in q)):
        risks = compute_project_risk_scores(db, org_id)
        opt = analyze_resource_optimization(db, org_id)
        events = db.execute(
            select(OperationalEvent).where(OperationalEvent.organization_id == org_id).order_by(OperationalEvent.created_at.desc()).limit(3)
        ).scalars().all()
        top_risk = risks[0] if risks else None
        sources = ["operational_events", "workers", "projects", "workforce_requirements"]
        lines = ["**Live Recovery Strategy (grounded in current DB state):**"]
        if events:
            lines.append(f"- Latest incident: **{events[0].title}** (`{events[0].event_code}` — {'SIMULATED' if events[0].is_simulated else 'LIVE'}).")
        lines.append(f"- **Step 1 — Mobilize Bench:** Deploy up to **{opt['available_bench_count']} unassigned workers** immediately via Smart Allocation (zero sender-site disruption).")
        if top_risk:
            lines.append(
                f"- **Step 2 — Protect Highest-Risk Project:** **{top_risk['project_name']}** is at **{top_risk['risk_score']}/100 ({top_risk['risk_level']})** "
                f"with {top_risk['open_workforce_slots']} open slot(s) and {top_risk['delayed_tasks_count']} overdue task(s)."
            )
        if opt["site_workforce_balance"]:
            under = [s for s in opt["site_workforce_balance"] if s["variance"] < 0][:2]
            if under:
                lines.append("- **Step 3 — Rebalance Understaffed Sites:** " + ", ".join(f"{u['site_name']} ({u['assigned']}/{u['target']})" for u in under) + ".")
        lines.append("- **Step 4 — Governance:** Validate cost/risk impact in the What-If Simulator, then submit transfers through Approvals before mutating live assignments.")
        structured_data = {"bench_count": opt["available_bench_count"], "top_risk_project": top_risk, "recent_events": [e.title for e in events]}
        return _wrap("\n".join(lines), "RECOVERY_STRATEGY", sources, structured_data)

    # 3. Highest delay risk / why project delayed
    if "risk" in q or "delay" in q or "behind" in q:
        risks = compute_project_risk_scores(db, org_id)
        sources = ["projects", "tasks", "workforce_requirements", "inventory", "expenses"]
        if not risks:
            return _wrap("No projects found in the database.", "DELAY_RISK", sources, {})

        specific = next((r for r in risks if r["project_name"].lower().split()[0] in q or r["project_code"].lower() in q), None)
        target = specific or risks[0]
        sched = get_project_schedule_health(db, target["project_id"])
        driver_lines = "\n".join(f"- {d}" for d in target["drivers"])
        answer = (
            f"**{target['project_name']}** ({target['project_code']}) has a delay risk score of "
            f"**{target['risk_score']}/100 ({target['risk_level']})**.\n"
            f"- Weighted completion: **{target['completion_pct']}%** vs planned **{sched['planned_completion_pct']}%** "
            f"(variance: **{sched['schedule_variance_pct']:+.1f} pp**).\n"
            f"- Contributing factors:\n{driver_lines}"
        )
        if not specific and len(risks) > 1:
            answer += f"\n- Next highest: **{risks[1]['project_name']}** ({risks[1]['risk_score']}/100 — {risks[1]['risk_level']})."
        return _wrap(answer, "DELAY_RISK", sources, {"top_projects": risks[:3]})

    # 4. Budget / spend / finance / overrun (RBAC checked!)
    if any(k in q for k in ("budget", "spend", "expense", "remaining", "cost", "overrun", "money", "finance")):
        if not ctx.has("finance:read"):
            return _wrap(
                "Access restricted: your current role does not have `finance:read` permission to view live budget and expense figures.",
                "PERMISSION_DENIED",
                [],
                {},
            )
        fin = compute_portfolio_financials(db, org_id)
        anom = detect_cost_anomalies(db, org_id)
        sources = ["projects", "budgets", "expenses"]
        answer = (
            f"Across **{len(fin['projects'])} projects**:\n"
            f"- Approved Budget: **₹{fin['total_approved_budget']:,.0f}**\n"
            f"- Actual Approved/Paid Expenses: **₹{fin['total_actual_expenses']:,.0f}** (**{fin['budget_utilization_pct']:.1f}%** utilized)\n"
            f"- Remaining Budget: **₹{fin['total_remaining_budget']:,.0f}**\n"
            f"- Pending (unapproved) Expenses: **₹{fin['total_pending_expenses']:,.0f}** · Estimated Commitments: **₹{fin['total_estimated_commitments']:,.0f}** (tracked separately from actual spend)\n"
            f"- Cost anomalies flagged: **{anom['anomaly_count']}** transaction(s)."
        )
        return _wrap(answer, "FINANCIAL_STATUS", sources, {"summary": fin, "anomaly_count": anom["anomaly_count"]})

    # 5. Material shortage / inventory / steel / cement
    if any(k in q for k in ("material", "stock", "inventory", "low", "steel", "cement", "sand")):
        opt = analyze_resource_optimization(db, org_id)
        sources = ["inventory", "materials", "sites"]
        items = opt["material_shortages"]
        if not items:
            answer = "All tracked site inventories are currently at or above their minimum reorder thresholds."
        else:
            lines = [f"**{len(items)} material shortage alert(s)** currently detected:"]
            for it in items[:6]:
                lines.append(
                    f"- **{it['material_name']}** at {it['site_name']} ({it['project_name']}): "
                    f"**{it['available_net']} {it['unit']}** net vs min **{it['min_stock_level']}** (est. restock ₹{it['estimated_restock_cost']:,.0f})"
                )
            answer = "\n".join(lines)
        return _wrap(answer, "INVENTORY_ALERTS", sources, {"shortages": items[:8]})

    # 6. Skill availability
    skills = db.execute(select(Skill)).scalars().all()
    matched_skill = next((s for s in skills if s.name.lower().rstrip("s") in q), None)
    if matched_skill or any(k in q for k in ("available", "worker", "workforce", "need", "site")):
        workers = db.execute(
            select(Worker).options(joinedload(Worker.primary_skill)).where(
                Worker.organization_id == org_id, Worker.employment_status == "ACTIVE"
            )
        ).unique().scalars().all()
        sources = ["workers", "skills", "sites", "workforce_requirements"]
        if matched_skill:
            sw = [w for w in workers if w.primary_skill_id == matched_skill.id]
            avail = [w for w in sw if w.availability_status == "AVAILABLE"]
            assigned = [w for w in sw if w.availability_status == "ASSIGNED"]
            unavail = [w for w in sw if w.availability_status not in ("AVAILABLE", "ASSIGNED")]
            names = ", ".join(f"{w.full_name} ({w.worker_code})" for w in avail[:6]) or "None currently unassigned"
            answer = (
                f"**{matched_skill.name}** workforce snapshot: **{len(sw)} total** active — "
                f"**{len(avail)} available**, **{len(assigned)} assigned**, **{len(unavail)} unavailable/leave**.\n"
                f"- Available immediately: {names}."
            )
            structured_data = {"skill": matched_skill.name, "total": len(sw), "available": len(avail), "assigned": len(assigned)}
        else:
            opt = analyze_resource_optimization(db, org_id)
            under = [s for s in opt["site_workforce_balance"] if s["variance"] < 0]
            avail_total = sum(1 for w in workers if w.availability_status == "AVAILABLE")
            answer = (
                f"Active workforce: **{len(workers)} total** — **{avail_total} available**, "
                f"**{sum(1 for w in workers if w.availability_status == 'ASSIGNED')} assigned**.\n"
                + (
                    "Sites currently below target headcount:\n"
                    + "\n".join(f"- **{s['site_name']}** ({s['project_name']}): {s['assigned']}/{s['target']} (gap {abs(s['variance'])})" for s in under[:5])
                    if under
                    else "All active sites meet or exceed target headcount."
                )
            )
            structured_data = {"total_workers": len(workers), "available": avail_total, "understaffed_sites": under[:5]}
        return _wrap(answer, "WORKFORCE_AVAILABILITY", sources, structured_data)

    # Default executive brief
    risks = compute_project_risk_scores(db, org_id)
    opt = analyze_resource_optimization(db, org_id)
    open_reqs = db.execute(select(WorkforceRequirement).where(WorkforceRequirement.organization_id == org_id, WorkforceRequirement.status.in_(("OPEN", "PARTIALLY_FILLED")))).scalars().all()
    answer = (
        f"**NIRMAANOPS Live Operations Briefing:**\n"
        f"- Tracking **{len(risks)} projects**; highest risk is **{risks[0]['project_name']}** ({risks[0]['risk_score']}/100) if active.\n"
        f"- **{opt['available_bench_count']} available workers**, **{len(open_reqs)} open workforce requirement(s)**, **{opt['material_shortage_count']} low-stock alert(s)**, and **{opt['idle_or_down_equipment_count']} idle/breakdown asset(s)**.\n"
        "Ask about a specific trade (e.g., electricians), delay risks, low stock, remaining budget, worker transfers, or shortage recovery."
    ) if risks else "No operational records found yet."
    return _wrap(answer, "EXECUTIVE_BRIEF", ["projects", "workers", "inventory"], {})


def answer_operations_query(db: Session, ctx: AuthContext, question: str) -> Dict[str, Any]:
    """
    Google Gemini-powered, RBAC-scoped live-database operations assistant.
    Falls back cleanly to deterministic SQL analytics if GEMINI_API_KEY is unset or Gemini fails.
    """
    settings = get_settings()
    api_key = (settings.GEMINI_API_KEY or "").strip()
    model_name = (settings.GEMINI_MODEL or "gemini-2.5-flash").strip()

    q_lower = question.strip().lower()
    is_finance_query = any(k in q_lower for k in ("budget", "spend", "expense", "remaining", "cost", "overrun", "money", "finance"))
    if is_finance_query and not ctx.has("finance:read"):
        return {
            "answer": "Access restricted: your current role does not have `finance:read` permission to view live budget and expense figures.",
            "intent": "PERMISSION_DENIED",
            "engine": "rbac_guard",
            "model": model_name,
            "gemini_active": False,
            "sources": [],
            "data": {},
            "follow_ups": ["Which project has the highest delay risk?", "Which materials are running low?"],
        }

    if api_key:
        context, sources = _build_rbac_live_context(db, ctx)
        try:
            answer_text = _call_gemini(question, context, api_key, model_name)
            if answer_text:
                return {
                    "answer": answer_text,
                    "intent": "GEMINI_LIVE_DB",
                    "engine": "gemini_live_db_grounded",
                    "model": model_name,
                    "gemini_active": True,
                    "sources": sources,
                    "data": {"finance_access_granted": context["finance_access_granted"]},
                    "follow_ups": [
                        "Which project has the highest delay risk?",
                        "How many electricians are available?",
                        "What is our remaining budget?",
                        "Which materials are running low?",
                        "Suggest a recovery strategy for the current workforce shortage",
                    ],
                }
            fallback_reason = "Empty response returned from Gemini API"
        except Exception as exc:
            logger.warning("Gemini API call failed; falling back to deterministic live DB engine: %s", type(exc).__name__)
            fallback_reason = f"Gemini unavailable ({type(exc).__name__}); used live DB fallback"

        return _answer_deterministic(
            db,
            ctx,
            question,
            engine_mode="deterministic_live_db_fallback",
            model_name=model_name,
            fallback_reason=fallback_reason,
        )

    return _answer_deterministic(
        db,
        ctx,
        question,
        engine_mode="deterministic_live_db (set GEMINI_API_KEY in .env to enable Gemini)",
        model_name=model_name,
    )
