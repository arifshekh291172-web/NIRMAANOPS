from datetime import date, datetime, timezone
from decimal import Decimal
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.core.database import get_db
from app.core.permissions import AuthContext, require_permissions
from app.models.operations import Approval, ApprovalHistory
from app.models.projects import Project, Site
from app.models.resources import (
    Equipment,
    EquipmentAssignment,
    EquipmentMaintenance,
    Inventory,
    InventoryTransaction,
    Material,
    PurchaseOrder,
    PurchaseOrderItem,
    Supplier,
)
from app.services.audit import emit_notification, generate_code, log_audit

router = APIRouter(tags=["Inventory & Equipment"])


class StockMoveRequest(BaseModel):
    inventory_id: str
    txn_type: str  # IN, OUT, RESERVE, RELEASE
    quantity: Decimal = Field(gt=0)
    notes: Optional[str] = None


class MaterialRequestPayload(BaseModel):
    material_id: str
    site_id: str
    quantity: Decimal = Field(gt=0)
    notes: Optional[str] = None


class POItemInput(BaseModel):
    material_id: str
    quantity: Decimal = Field(gt=0)


class POCreateRequest(BaseModel):
    supplier_id: str
    project_id: str
    site_id: str
    expected_delivery_date: Optional[date] = None
    notes: Optional[str] = None
    items: List[POItemInput] = Field(min_length=1)


class EquipmentAssignRequest(BaseModel):
    equipment_id: str
    site_id: str
    start_date: date
    end_date: date
    notes: Optional[str] = None


class MaintenanceCreateRequest(BaseModel):
    equipment_id: str
    maintenance_type: str = "PREVENTIVE"
    issue_summary: str
    scheduled_date: date
    cost: Decimal = Field(default=Decimal("0.00"), ge=0)
    vendor: Optional[str] = None


@router.get("/inventory")
def list_inventory(
    site_id: Optional[str] = Query(None),
    low_stock_only: bool = Query(False),
    ctx: AuthContext = Depends(require_permissions("inventory:read")),
    db: Session = Depends(get_db),
):
    projs = {p.id: p for p in db.execute(select(Project).where(Project.organization_id == ctx.organization_id)).scalars().all()}
    sites = {s.id: s for s in db.execute(select(Site)).scalars().all()}
    q = select(Inventory).options(joinedload(Inventory.material))
    if site_id:
        q = q.where(Inventory.site_id == site_id)
    rows = db.execute(q).unique().scalars().all()

    items = []
    for inv in rows:
        site = sites.get(inv.site_id)
        if not site or site.project_id not in projs:
            continue
        net = inv.quantity_available - inv.quantity_reserved
        is_low = net < inv.min_stock_level
        if low_stock_only and not is_low:
            continue
        mat = inv.material
        items.append(
            {
                "id": inv.id,
                "material_id": inv.material_id,
                "sku": mat.sku if mat else "",
                "material_name": mat.name if mat else "",
                "category": mat.category if mat else "",
                "unit": mat.unit if mat else "",
                "unit_cost": float(mat.unit_cost) if mat else 0.0,
                "site_id": inv.site_id,
                "site_name": site.name,
                "project_id": site.project_id,
                "project_name": projs[site.project_id].name,
                "quantity_available": float(inv.quantity_available),
                "quantity_reserved": float(inv.quantity_reserved),
                "net_available": float(net),
                "min_stock_level": float(inv.min_stock_level),
                "stock_value": float((inv.quantity_available * (mat.unit_cost if mat else Decimal("0"))).quantize(Decimal("0.01"))),
                "low_stock": is_low,
            }
        )
    items.sort(key=lambda x: (not x["low_stock"], x["site_name"], x["material_name"]))
    return items


@router.get("/materials")
def list_materials(
    ctx: AuthContext = Depends(require_permissions("inventory:read")),
    db: Session = Depends(get_db),
):
    mats = db.execute(select(Material).where(Material.organization_id == ctx.organization_id).order_by(Material.name)).scalars().all()
    sups = {s.id: s.name for s in db.execute(select(Supplier).where(Supplier.organization_id == ctx.organization_id)).scalars().all()}
    return [
        {
            "id": m.id,
            "sku": m.sku,
            "name": m.name,
            "category": m.category,
            "unit": m.unit,
            "unit_cost": float(m.unit_cost),
            "default_min_stock": float(m.default_min_stock),
            "preferred_supplier": sups.get(m.preferred_supplier_id, ""),
        }
        for m in mats
    ]


@router.get("/suppliers")
def list_suppliers(
    ctx: AuthContext = Depends(require_permissions("inventory:read")),
    db: Session = Depends(get_db),
):
    rows = db.execute(select(Supplier).where(Supplier.organization_id == ctx.organization_id).order_by(Supplier.name)).scalars().all()
    return [
        {
            "id": s.id,
            "name": s.name,
            "contact_person": s.contact_person,
            "phone": s.phone,
            "email": s.email,
            "category": s.category,
            "rating": float(s.rating),
            "lead_time_days": s.lead_time_days,
        }
        for s in rows
    ]


@router.post("/inventory/move")
def record_stock_movement(
    payload: StockMoveRequest,
    ctx: AuthContext = Depends(require_permissions("inventory:write")),
    db: Session = Depends(get_db),
):
    inv = db.execute(select(Inventory).options(joinedload(Inventory.material)).where(Inventory.id == payload.inventory_id)).unique().scalar_one_or_none()
    if not inv:
        raise HTTPException(404, "Inventory record not found")

    t = payload.txn_type.upper()
    qty = payload.quantity
    if t == "IN":
        inv.quantity_available += qty
        inv.last_restocked_at = datetime.now(timezone.utc)
    elif t == "OUT":
        if inv.quantity_available < qty:
            raise HTTPException(400, f"Insufficient inventory: available {inv.quantity_available}, requested {qty}. Negative stock prevented.")
        inv.quantity_available -= qty
    elif t == "RESERVE":
        net = inv.quantity_available - inv.quantity_reserved
        if net < qty:
            raise HTTPException(400, f"Insufficient unreserved stock: net available {net}, requested {qty}.")
        inv.quantity_reserved += qty
    elif t == "RELEASE":
        if inv.quantity_reserved < qty:
            raise HTTPException(400, f"Cannot release {qty}: only {inv.quantity_reserved} reserved.")
        inv.quantity_reserved -= qty
    else:
        raise HTTPException(400, "txn_type must be IN, OUT, RESERVE, or RELEASE")

    unit_cost = inv.material.unit_cost if inv.material else Decimal("0.00")
    txn = InventoryTransaction(
        inventory_id=inv.id,
        material_id=inv.material_id,
        site_id=inv.site_id,
        txn_type=t,
        quantity=qty,
        unit_cost=unit_cost,
        total_value=(qty * unit_cost).quantize(Decimal("0.01")),
        notes=payload.notes,
        created_by_id=ctx.user.id,
    )
    db.add(txn)

    net_after = inv.quantity_available - inv.quantity_reserved
    if net_after < inv.min_stock_level:
        site = db.get(Site, inv.site_id)
        emit_notification(
            db,
            organization_id=ctx.organization_id,
            title=f"Low Stock Alert: {inv.material.name if inv.material else ''}",
            message=f"{site.name if site else 'Site'} dropped to {net_after} (min {inv.min_stock_level}).",
            severity="WARNING",
            category="INVENTORY",
            link_url="/inventory",
        )

    log_audit(db, f"INVENTORY_{t}", "inventory", inv.id, {"quantity": float(qty), "net_after": float(net_after)}, ctx=ctx)
    db.commit()
    return {
        "inventory_id": inv.id,
        "quantity_available": float(inv.quantity_available),
        "quantity_reserved": float(inv.quantity_reserved),
        "net_available": float(net_after),
        "low_stock": net_after < inv.min_stock_level,
    }


@router.get("/inventory/transactions")
def list_inventory_transactions(
    site_id: Optional[str] = Query(None),
    ctx: AuthContext = Depends(require_permissions("inventory:read")),
    db: Session = Depends(get_db),
):
    q = select(InventoryTransaction).order_by(InventoryTransaction.created_at.desc()).limit(100)
    if site_id:
        q = q.where(InventoryTransaction.site_id == site_id)
    rows = db.execute(q).scalars().all()
    mats = {m.id: m for m in db.execute(select(Material).where(Material.organization_id == ctx.organization_id)).scalars().all()}
    sites = {s.id: s.name for s in db.execute(select(Site)).scalars().all()}
    return [
        {
            "id": r.id,
            "material_name": mats[r.material_id].name if r.material_id in mats else "",
            "unit": mats[r.material_id].unit if r.material_id in mats else "",
            "site_name": sites.get(r.site_id, ""),
            "txn_type": r.txn_type,
            "quantity": float(r.quantity),
            "total_value": float(r.total_value),
            "notes": r.notes,
            "created_at": r.created_at.isoformat(),
        }
        for r in rows
        if r.material_id in mats
    ]


@router.get("/purchase-orders")
def list_purchase_orders(
    ctx: AuthContext = Depends(require_permissions("inventory:read")),
    db: Session = Depends(get_db),
):
    pos = db.execute(
        select(PurchaseOrder).options(joinedload(PurchaseOrder.items)).where(PurchaseOrder.organization_id == ctx.organization_id).order_by(PurchaseOrder.created_at.desc())
    ).unique().scalars().all()
    sups = {s.id: s.name for s in db.execute(select(Supplier)).scalars().all()}
    projs = {p.id: p.name for p in db.execute(select(Project)).scalars().all()}
    sites = {s.id: s.name for s in db.execute(select(Site)).scalars().all()}
    mats = {m.id: m.name for m in db.execute(select(Material)).scalars().all()}
    return [
        {
            "id": po.id,
            "po_number": po.po_number,
            "supplier_name": sups.get(po.supplier_id, ""),
            "project_name": projs.get(po.project_id, ""),
            "site_name": sites.get(po.site_id, ""),
            "total_amount": float(po.total_amount),
            "status": po.status,
            "expected_delivery_date": po.expected_delivery_date.isoformat() if po.expected_delivery_date else None,
            "notes": po.notes,
            "items": [
                {
                    "material_name": mats.get(i.material_id, ""),
                    "quantity": float(i.quantity),
                    "unit_price": float(i.unit_price),
                    "line_total": float(i.line_total),
                }
                for i in po.items
            ],
        }
        for po in pos
    ]


@router.post("/purchase-orders", status_code=201)
def create_purchase_order(
    payload: POCreateRequest,
    ctx: AuthContext = Depends(require_permissions("inventory:write")),
    db: Session = Depends(get_db),
):
    total = Decimal("0.00")
    po = PurchaseOrder(
        organization_id=ctx.organization_id,
        po_number=generate_code("PO"),
        supplier_id=payload.supplier_id,
        project_id=payload.project_id,
        site_id=payload.site_id,
        expected_delivery_date=payload.expected_delivery_date,
        created_by_id=ctx.user.id,
        status="PENDING",
        notes=payload.notes,
    )
    db.add(po)
    db.flush()
    for item in payload.items:
        mat = db.get(Material, item.material_id)
        if not mat:
            raise HTTPException(404, f"Material {item.material_id} not found")
        line_total = (item.quantity * mat.unit_cost).quantize(Decimal("0.01"))
        total += line_total
        db.add(
            PurchaseOrderItem(
                purchase_order_id=po.id,
                material_id=mat.id,
                quantity=item.quantity,
                unit_price=mat.unit_cost,
                line_total=line_total,
            )
        )
    po.total_amount = total

    appr = Approval(
        organization_id=ctx.organization_id,
        request_code=generate_code("APR"),
        request_type="PURCHASE_REQUEST",
        title=f"Approve Purchase Order {po.po_number}",
        description=payload.notes or f"Material procurement totaling ₹{total:,.0f}",
        project_id=po.project_id,
        site_id=po.site_id,
        requester_id=ctx.user.id,
        financial_impact=total,
        execution_payload_json={"purchase_order_id": po.id},
        status="REQUESTED",
    )
    db.add(appr)
    db.flush()
    po.approval_id = appr.id
    db.add(ApprovalHistory(approval_id=appr.id, from_status=None, to_status="REQUESTED", actor_id=ctx.user.id, notes="Auto-routed on PO creation."))
    log_audit(db, "PURCHASE_ORDER_CREATED", "purchase_order", po.id, {"po_number": po.po_number, "total": float(total)}, ctx=ctx)
    db.commit()
    return {"id": po.id, "po_number": po.po_number, "total_amount": float(total), "approval_code": appr.request_code}


# ---------- Equipment ----------

@router.get("/equipment")
def list_equipment(
    status: Optional[str] = Query(None),
    ctx: AuthContext = Depends(require_permissions("equipment:read")),
    db: Session = Depends(get_db),
):
    q = select(Equipment).where(Equipment.organization_id == ctx.organization_id)
    if status:
        q = q.where(Equipment.status == status.upper())
    rows = db.execute(q.order_by(Equipment.asset_code)).scalars().all()
    sites = {s.id: s.name for s in db.execute(select(Site)).scalars().all()}
    maint = db.execute(select(EquipmentMaintenance).order_by(EquipmentMaintenance.scheduled_date.desc())).scalars().all()
    return [
        {
            "id": e.id,
            "asset_code": e.asset_code,
            "name": e.name,
            "category": e.category,
            "manufacturer": e.manufacturer,
            "ownership_type": e.ownership_type,
            "daily_operating_cost": float(e.daily_operating_cost),
            "status": e.status,
            "health_score": e.health_score,
            "current_site_id": e.current_site_id,
            "current_site_name": sites.get(e.current_site_id) if e.current_site_id else "Central Depot",
            "next_maintenance_date": e.next_maintenance_date.isoformat() if e.next_maintenance_date else None,
            "recent_maintenance": [
                {
                    "id": m.id,
                    "type": m.maintenance_type,
                    "issue_summary": m.issue_summary,
                    "scheduled_date": m.scheduled_date.isoformat(),
                    "cost": float(m.cost),
                    "status": m.status,
                }
                for m in maint
                if m.equipment_id == e.id
            ][:3],
        }
        for e in rows
    ]


@router.post("/equipment/assign")
def assign_equipment(
    payload: EquipmentAssignRequest,
    ctx: AuthContext = Depends(require_permissions("equipment:write")),
    db: Session = Depends(get_db),
):
    eq = db.get(Equipment, payload.equipment_id)
    site = db.get(Site, payload.site_id)
    if not eq or not site:
        raise HTTPException(404, "Equipment or site not found")
    if eq.status == "BREAKDOWN":
        raise HTTPException(409, "Cannot deploy equipment currently flagged as BREAKDOWN.")
    db.add(
        EquipmentAssignment(
            equipment_id=eq.id,
            project_id=site.project_id,
            site_id=site.id,
            start_date=payload.start_date,
            end_date=payload.end_date,
            status="ACTIVE",
            notes=payload.notes,
        )
    )
    eq.current_site_id = site.id
    eq.status = "IN_USE"
    log_audit(db, "EQUIPMENT_ASSIGNED", "equipment", eq.id, {"site": site.name}, ctx=ctx)
    db.commit()
    return {"id": eq.id, "status": eq.status, "site_name": site.name}


@router.post("/equipment/maintenance", status_code=201)
def schedule_maintenance(
    payload: MaintenanceCreateRequest,
    ctx: AuthContext = Depends(require_permissions("equipment:write")),
    db: Session = Depends(get_db),
):
    eq = db.get(Equipment, payload.equipment_id)
    if not eq:
        raise HTTPException(404, "Equipment not found")
    m = EquipmentMaintenance(
        equipment_id=eq.id,
        maintenance_type=payload.maintenance_type.upper(),
        issue_summary=payload.issue_summary,
        scheduled_date=payload.scheduled_date,
        cost=payload.cost,
        vendor=payload.vendor,
        status="SCHEDULED",
    )
    db.add(m)
    if payload.maintenance_type.upper() == "BREAKDOWN":
        eq.status = "MAINTENANCE"
    log_audit(db, "MAINTENANCE_SCHEDULED", "equipment", eq.id, {"type": m.maintenance_type, "cost": float(m.cost)}, ctx=ctx)
    db.commit()
    return {"id": m.id, "status": m.status}
