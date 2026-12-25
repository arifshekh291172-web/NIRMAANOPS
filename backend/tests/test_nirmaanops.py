from datetime import date, timedelta
from decimal import Decimal
import os
import tempfile

import pytest
from fastapi.testclient import TestClient

# Isolate tests in a fresh temporary SQLite database
_tmp_db = tempfile.NamedTemporaryFile(suffix=".db", delete=False)
_tmp_db.close()
os.environ["DATABASE_URL"] = f"sqlite:///{_tmp_db.name}"
os.environ["ENVIRONMENT"] = "development"
os.environ["JWT_SECRET"] = "test-secret-key-for-nirmaanops-pytest-suite-2026"
os.environ["RATE_LIMIT_REQUESTS_PER_MINUTE"] = "500"

from app.core.database import Base, SessionLocal, engine
from app.main import app
from app.seed.demo_data import DEMO_PASSWORD, seed_database


@pytest.fixture(scope="module")
def client():
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        seed_database(db, reset=False)
    finally:
        db.close()
    with TestClient(app) as c:
        yield c


def _login(client: TestClient, email: str) -> dict:
    r = client.post("/api/v1/auth/login", json={"email": email, "password": DEMO_PASSWORD})
    assert r.status_code == 200, r.text
    token = r.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


def test_health_and_demo_directory(client):
    h = client.get("/api/v1/health")
    assert h.status_code == 200
    assert h.json()["status"] == "healthy"

    d = client.get("/api/v1/auth/demo-directory")
    assert d.status_code == 200
    emails = [u["email"] for u in d.json()]
    assert "director@nirmaanops.demo" in emails
    assert "password" not in str(d.json()).lower()


def test_rbac_enforcement_on_backend(client):
    sup_headers = _login(client, "supervisor@nirmaanops.demo")
    # Supervisor cannot access finance summary or admin overview or inject events
    assert client.get("/api/v1/finance/summary", headers=sup_headers).status_code == 403
    assert client.get("/api/v1/admin/overview", headers=sup_headers).status_code == 403
    assert client.post("/api/v1/admin/reset-demo", headers=sup_headers).status_code == 403
    assert client.post("/api/v1/events/inject", json={"event_type": "SUDDEN_ABSENCE"}, headers=sup_headers).status_code == 403

    # AI Assistant also redacts finance data for unauthorized role
    q = client.post("/api/v1/ai/assistant", json={"question": "What is our remaining budget?"}, headers=sup_headers)
    assert q.status_code == 200
    assert q.json()["intent"] == "PERMISSION_DENIED"


def test_token_rotation_and_revocation(client):
    r1 = client.post("/api/v1/auth/login", json={"email": "director@nirmaanops.demo", "password": DEMO_PASSWORD})
    assert r1.status_code == 200
    ref1 = r1.json()["refresh_token"]

    r2 = client.post("/api/v1/auth/refresh", json={"refresh_token": ref1})
    assert r2.status_code == 200
    assert r2.json()["refresh_token"] != ref1

    # Old refresh token must be revoked!
    r3 = client.post("/api/v1/auth/refresh", json={"refresh_token": ref1})
    assert r3.status_code == 401


def test_financial_consistency_actual_vs_estimated(client):
    fin_h = _login(client, "finance@nirmaanops.demo")
    summary = client.get("/api/v1/finance/summary", headers=fin_h).json()
    assert summary["total_approved_budget"] > 0
    expected_rem = round(summary["total_approved_budget"] - summary["total_actual_expenses"], 2)
    assert abs(summary["total_remaining_budget"] - expected_rem) < 0.02
    assert summary["total_estimated_commitments"] > 0

    # Submitting an ESTIMATE must NOT change actual_expenses
    proj_id = summary["projects"][0]["project_id"]
    before_actual = summary["total_actual_expenses"]
    r_est = client.post(
        "/api/v1/finance/expenses",
        headers=fin_h,
        json={
            "project_id": proj_id,
            "category": "MATERIAL",
            "description": "Test future quote (estimated only)",
            "amount": 500000,
            "expense_date": date.today().isoformat(),
            "is_estimated": True,
        },
    )
    assert r_est.status_code == 201
    after = client.get("/api/v1/finance/summary", headers=fin_h).json()
    assert after["total_actual_expenses"] == before_actual
    assert after["total_estimated_commitments"] == summary["total_estimated_commitments"] + 500000


def test_expense_submission_and_approval_execution(client):
    pm_h = _login(client, "pm@nirmaanops.demo")
    dir_h = _login(client, "director@nirmaanops.demo")
    before = client.get("/api/v1/finance/summary", headers=dir_h).json()
    proj_id = before["projects"][0]["project_id"]

    exp = client.post(
        "/api/v1/finance/expenses",
        headers=pm_h,
        json={
            "project_id": proj_id,
            "category": "OPERATIONAL",
            "description": "Site safety harness replenishment",
            "amount": 125000,
            "expense_date": date.today().isoformat(),
            "is_estimated": False,
        },
    )
    assert exp.status_code == 201
    voucher = exp.json()["voucher_number"]

    # Pending expense must NOT yet count in actual_expenses
    mid = client.get("/api/v1/finance/summary", headers=dir_h).json()
    assert mid["total_actual_expenses"] == before["total_actual_expenses"]

    # Approve via centralized Approvals queue
    apprs = client.get("/api/v1/approvals?status=REQUESTED", headers=dir_h).json()
    target = next(a for a in apprs if voucher in a["title"])
    dec = client.post(
        f"/api/v1/approvals/{target['id']}/decide",
        headers=dir_h,
        json={"status": "APPROVED", "decision_notes": "Approved for safety compliance"},
    )
    assert dec.status_code == 200
    assert dec.json()["execution"]["status"] == "APPROVED"

    after = client.get("/api/v1/finance/summary", headers=dir_h).json()
    assert after["total_actual_expenses"] == before["total_actual_expenses"] + 125000


def test_inventory_deduction_and_negative_stock_prevention(client):
    inv_h = _login(client, "inventory@nirmaanops.demo")
    items = client.get("/api/v1/inventory", headers=inv_h).json()
    target = items[0]

    # Attempting to consume more than available MUST fail with 400
    bad = client.post(
        "/api/v1/inventory/move",
        headers=inv_h,
        json={"inventory_id": target["id"], "txn_type": "OUT", "quantity": target["quantity_available"] + 999},
    )
    assert bad.status_code == 400
    assert "Negative stock prevented" in bad.json()["detail"]

    # Valid deduction works and updates ledger
    ok = client.post(
        "/api/v1/inventory/move",
        headers=inv_h,
        json={"inventory_id": target["id"], "txn_type": "OUT", "quantity": 1},
    )
    assert ok.status_code == 200
    assert ok.json()["quantity_available"] == target["quantity_available"] - 1


def test_attendance_duplication_prevention(client):
    sup_h = _login(client, "supervisor@nirmaanops.demo")
    workers = client.get("/api/v1/workers", headers=sup_h).json()
    sites = client.get("/api/v1/sites", headers=sup_h).json()
    shifts = client.get("/api/v1/meta/skills-shifts", headers=sup_h).json()["shifts"]

    payload = {
        "worker_id": workers[0]["id"],
        "project_id": sites[0]["project_id"],
        "site_id": sites[0]["id"],
        "shift_id": shifts[0]["id"],
        "attendance_date": date.today().isoformat(),
        "status": "PRESENT",
        "overtime_hours": 0,
    }
    first = client.post("/api/v1/attendance", headers=sup_h, json=payload)
    assert first.status_code == 201
    dup = client.post("/api/v1/attendance", headers=sup_h, json=payload)
    assert dup.status_code == 409


def test_smart_allocation_and_double_booking_prevention(client):
    dir_h = _login(client, "director@nirmaanops.demo")
    reqs = client.get("/api/v1/allocation/requirements", headers=dir_h).json()
    elec_req = next(r for r in reqs if r["skill_name"] == "Electrician")

    rec = client.post(
        "/api/v1/allocation/recommend",
        headers=dir_h,
        json={"requirement_id": elec_req["id"], "limit": 10},
    )
    assert rec.status_code == 200
    body = rec.json()
    assert len(body["candidates"]) >= 5
    # Top candidate must have explainable score breakdown & disclaimer
    assert "skill_match" in body["candidates"][0]["score_breakdown"]
    assert "not a guaranteed mathematical optimum" in body["disclaimer"]

    # Pick an available electrician and allocate
    free_elec = next(c for c in body["candidates"] if not c["blocked"] and not c["requires_transfer"])
    alloc = client.post(
        "/api/v1/allocation/approve",
        headers=dir_h,
        json={"requirement_id": elec_req["id"], "worker_ids": [free_elec["worker_id"]], "allow_transfer": False},
    )
    assert alloc.status_code == 200
    assert alloc.json()["mode"] == "executed"

    # Re-allocating the same worker to the exact same site/shift must fail with conflict (409)
    dup_alloc = client.post(
        "/api/v1/allocation/approve",
        headers=dir_h,
        json={"requirement_id": elec_req["id"], "worker_ids": [free_elec["worker_id"]], "allow_transfer": False},
    )
    assert dup_alloc.status_code == 409


def test_what_if_simulation_isolation(client):
    dir_h = _login(client, "director@nirmaanops.demo")
    sites = client.get("/api/v1/sites", headers=dir_h).json()
    before_workers = client.get("/api/v1/workers", headers=dir_h).json()
    before_assignments = {w["id"]: w["current_site_id"] for w in before_workers}

    sim = client.post(
        "/api/v1/simulations/run",
        headers=dir_h,
        json={
            "name": "Test Transfer Isolation",
            "scenario_type": "WORKER_TRANSFER",
            "parameters": {
                "from_site_id": sites[0]["id"],
                "to_site_id": sites[1]["id"],
                "worker_count": 5,
                "duration_days": 14,
            },
        },
    )
    assert sim.status_code == 200
    assert sim.json()["isolated_sandbox"] is True
    assert sim.json()["live_records_modified"] is False

    # Confirm ZERO live worker records changed!
    after_workers = client.get("/api/v1/workers", headers=dir_h).json()
    after_assignments = {w["id"]: w["current_site_id"] for w in after_workers}
    assert before_assignments == after_assignments


def test_event_injection_ai_assistant_and_reports(client):
    dir_h = _login(client, "director@nirmaanops.demo")
    # Inject sudden shortage of 10 workers
    evt = client.post(
        "/api/v1/events/inject",
        headers=dir_h,
        json={"event_type": "SUDDEN_ABSENCE", "parameters": {"absent_count": 10}},
    )
    assert evt.status_code == 200
    e_body = evt.json()
    assert e_body["is_simulated"] is True
    assert e_body["after_snapshot"]["unavailable_workers"] >= e_body["before_snapshot"]["unavailable_workers"] + 1

    # Query AI Assistant for recovery strategy
    ans = client.post(
        "/api/v1/ai/assistant",
        headers=dir_h,
        json={"question": "Suggest a recovery strategy for the current workforce shortage"},
    )
    assert ans.status_code == 200
    assert "Recovery Strategy" in ans.json()["answer"]

    # ML endpoints respond cleanly
    assert len(client.get("/api/v1/ai/risk-scores", headers=dir_h).json()) == 5
    fc = client.get("/api/v1/ai/workforce-forecast?weeks=4", headers=dir_h)
    assert fc.status_code == 200
    assert len(fc.json()["by_skill"]) == 12
    an = client.get("/api/v1/ai/cost-anomalies", headers=dir_h)
    assert an.status_code == 200
    assert an.json()["anomaly_count"] >= 1

    # CSV and PDF exports work
    csv_r = client.get("/api/v1/reports/finance/export?format=csv", headers=dir_h)
    assert csv_r.status_code == 200
    assert "PRJ-001" in csv_r.text

    pdf_r = client.get("/api/v1/reports/projects/export?format=pdf", headers=dir_h)
    assert pdf_r.status_code == 200
    assert pdf_r.content.startswith(b"%PDF")


def test_gemini_assistant_status_grounding_and_fallback(client, monkeypatch):
    from app.core.config import get_settings
    from app.services import assistant_engine

    dir_h = _login(client, "director@nirmaanops.demo")
    sup_h = _login(client, "supervisor@nirmaanops.demo")

    # 1. Status endpoint reports Gemini provider honestly without exposing secrets
    st = client.get("/api/v1/ai/assistant/status", headers=dir_h)
    assert st.status_code == 200
    assert st.json()["provider"] == "google-gemini"
    assert "api_key" not in str(st.json()).lower()

    # 2. Mock Gemini active call and verify live DB context grounding & RBAC redaction
    captured = {}

    def fake_call_gemini(question, context, api_key, model_name):
        captured["question"] = question
        captured["context"] = context
        captured["model"] = model_name
        return "Mocked Gemini reply grounded in live DB."

    monkeypatch.setenv("GEMINI_API_KEY", "fake-unit-test-key")
    monkeypatch.setenv("GEMINI_MODEL", "gemini-2.5-flash")
    get_settings.cache_clear()
    monkeypatch.setattr(assistant_engine, "_call_gemini", fake_call_gemini)

    ok = client.post("/api/v1/ai/assistant", headers=dir_h, json={"question": "Summarize top project risks"})
    assert ok.status_code == 200
    assert ok.json()["gemini_active"] is True
    assert ok.json()["engine"] == "gemini_live_db_grounded"
    assert captured["context"]["finance_access_granted"] is True
    assert "financial_summary_inr" in captured["context"]

    # Supervisor must NOT receive financial context even when Gemini is enabled
    sup_ok = client.post("/api/v1/ai/assistant", headers=sup_h, json={"question": "Which materials are low?"})
    assert sup_ok.status_code == 200
    assert captured["context"]["finance_access_granted"] is False
    assert "financial_summary_inr" not in captured["context"]

    # 3. Gemini failure gracefully falls back to deterministic live DB response
    def fail_gemini(*_args, **_kwargs):
        raise RuntimeError("Simulated upstream outage")

    monkeypatch.setattr(assistant_engine, "_call_gemini", fail_gemini)
    fb = client.post("/api/v1/ai/assistant", headers=dir_h, json={"question": "Which project has the highest delay risk?"})
    assert fb.status_code == 200
    assert fb.json()["gemini_active"] is False
    assert fb.json()["engine"] == "deterministic_live_db_fallback"
    assert "RuntimeError" in fb.json()["fallback_reason"]

    # Reset settings cache cleanly
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    get_settings.cache_clear()
