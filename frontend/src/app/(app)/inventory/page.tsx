"use client";

import React, { useCallback, useEffect, useState } from "react";
import { ArrowDownUp, Plus } from "lucide-react";
import { toast } from "sonner";
import { apiFetch } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { formatDate, formatINR } from "@/lib/utils";
import { Badge, Button, Card, CardHeader, Input, Modal, PageHeader, Select } from "@/components/ui/primitives";

export default function InventoryPage() {
  const { hasPermission } = useAuth();
  const [inv, setInv] = useState<any[]>([]);
  const [pos, setPos] = useState<any[]>([]);
  const [txns, setTxns] = useState<any[]>([]);
  const [suppliers, setSuppliers] = useState<any[]>([]);
  const [materials, setMaterials] = useState<any[]>([]);
  const [sites, setSites] = useState<any[]>([]);
  const [lowOnly, setLowOnly] = useState(false);

  const [moveTarget, setMoveTarget] = useState<any | null>(null);
  const [moveType, setMoveType] = useState("OUT");
  const [moveQty, setMoveQty] = useState("10");
  const [openPO, setOpenPO] = useState(false);
  const [poForm, setPoForm] = useState({ supplier_id: "", site_id: "", material_id: "", quantity: "20", notes: "" });

  const load = useCallback(() => {
    Promise.all([
      apiFetch<any[]>(`/inventory${lowOnly ? "?low_stock_only=true" : ""}`),
      apiFetch<any[]>("/purchase-orders"),
      apiFetch<any[]>("/inventory/transactions"),
    ]).then(([i, p, t]) => {
      setInv(i);
      setPos(p);
      setTxns(t);
    }).catch((e) => toast.error(e.message));
  }, [lowOnly]);

  useEffect(() => {
    load();
    Promise.all([
      apiFetch<any[]>("/suppliers"),
      apiFetch<any[]>("/materials"),
      apiFetch<any[]>("/sites"),
    ]).then(([sup, mat, st]) => {
      setSuppliers(sup);
      setMaterials(mat);
      setSites(st);
      setPoForm((f) => ({
        ...f,
        supplier_id: sup[0]?.id || "",
        site_id: st[0]?.id || "",
        material_id: mat[0]?.id || "",
      }));
    }).catch(() => {});
  }, [load]);

  const submitMove = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!moveTarget) return;
    try {
      await apiFetch("/inventory/move", {
        method: "POST",
        body: JSON.stringify({ inventory_id: moveTarget.id, txn_type: moveType, quantity: Number(moveQty), notes: `Manual ${moveType}` }),
      });
      toast.success("Stock ledger updated");
      setMoveTarget(null);
      load();
    } catch (err: any) {
      toast.error(err.message);
    }
  };

  const createPO = async (e: React.FormEvent) => {
    e.preventDefault();
    const site = sites.find((s) => s.id === poForm.site_id);
    if (!site) return;
    try {
      const res = await apiFetch("/purchase-orders", {
        method: "POST",
        body: JSON.stringify({
          supplier_id: poForm.supplier_id,
          project_id: site.project_id,
          site_id: poForm.site_id,
          notes: poForm.notes,
          items: [{ material_id: poForm.material_id, quantity: Number(poForm.quantity) }],
        }),
      });
      toast.success(`PO ${res.po_number} routed to Approvals (${res.approval_code})`);
      setOpenPO(false);
      load();
    } catch (err: any) {
      toast.error(err.message);
    }
  };

  return (
    <div>
      <PageHeader
        title="Material Inventory & Procurement"
        subtitle="Site-wise stock ledger with strict non-negative inventory enforcement, low-stock alerts, and PO approvals."
        actions={
          <>
            <Button size="sm" variant={lowOnly ? "danger" : "secondary"} onClick={() => setLowOnly((v) => !v)}>
              {lowOnly ? "Showing Low Stock Only" : "Filter Low Stock"}
            </Button>
            {hasPermission("inventory:write") && (
              <Button size="sm" onClick={() => setOpenPO(true)}>
                <Plus className="h-3.5 w-3.5" /> Raise Purchase Order
              </Button>
            )}
          </>
        }
      />

      <Card className="overflow-x-auto">
        <table className="w-full text-left text-xs">
          <thead className="border-b border-border-subtle bg-bg-elevated/50 text-[10px] font-semibold uppercase tracking-wider text-text-muted">
            <tr>
              <th className="px-4 py-2.5">Material</th>
              <th className="px-4 py-2.5">Site / Project</th>
              <th className="px-4 py-2.5">Available</th>
              <th className="px-4 py-2.5">Reserved</th>
              <th className="px-4 py-2.5">Net Free</th>
              <th className="px-4 py-2.5">Min Level</th>
              <th className="px-4 py-2.5">Stock Value</th>
              <th className="px-4 py-2.5">Alert</th>
              <th className="px-4 py-2.5 text-right">Action</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-border-subtle">
            {inv.map((row) => (
              <tr key={row.id} className="hover:bg-bg-hover/60">
                <td className="px-4 py-2.5">
                  <div className="font-medium text-text-primary">{row.material_name}</div>
                  <div className="font-mono text-[10px] text-text-muted">{row.sku} · {row.category}</div>
                </td>
                <td className="px-4 py-2.5">
                  <div>{row.site_name}</div>
                  <div className="text-[10px] text-text-muted">{row.project_name}</div>
                </td>
                <td className="px-4 py-2.5 font-mono">{row.quantity_available} {row.unit}</td>
                <td className="px-4 py-2.5 font-mono text-text-secondary">{row.quantity_reserved}</td>
                <td className={`px-4 py-2.5 font-mono font-semibold ${row.low_stock ? "text-red-400" : "text-emerald-400"}`}>
                  {row.net_available}
                </td>
                <td className="px-4 py-2.5 font-mono text-text-muted">{row.min_stock_level}</td>
                <td className="px-4 py-2.5 font-mono">{formatINR(row.stock_value, true)}</td>
                <td className="px-4 py-2.5"><Badge tone={row.low_stock ? "CRITICAL" : "OK"}>{row.low_stock ? "LOW STOCK" : "OK"}</Badge></td>
                <td className="px-4 py-2.5 text-right">
                  {hasPermission("inventory:write") && (
                    <Button size="sm" variant="secondary" onClick={() => setMoveTarget(row)}>
                      <ArrowDownUp className="h-3 w-3" /> Move
                    </Button>
                  )}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </Card>

      <div className="mt-4 grid grid-cols-1 gap-4 lg:grid-cols-2">
        <Card>
          <CardHeader title="Purchase Orders" subtitle="Auto-routed into Approvals Center" />
          <div className="divide-y divide-border-subtle">
            {pos.map((po) => (
              <div key={po.id} className="px-4 py-3">
                <div className="flex items-center justify-between gap-2">
                  <span className="font-mono text-xs font-medium text-text-primary">{po.po_number}</span>
                  <Badge tone={po.status}>{po.status}</Badge>
                </div>
                <p className="mt-0.5 text-[11px] text-text-secondary">
                  {po.supplier_name} → {po.site_name} · <strong className="font-mono text-text-primary">{formatINR(po.total_amount, true)}</strong>
                </p>
                {po.expected_delivery_date && (
                  <p className="mt-0.5 font-mono text-[10px] text-text-muted">ETA: {formatDate(po.expected_delivery_date)}</p>
                )}
              </div>
            ))}
          </div>
        </Card>

        <Card>
          <CardHeader title="Stock Movement Ledger" subtitle="Immutable IN / OUT / RESERVE trail" />
          <div className="max-h-72 divide-y divide-border-subtle overflow-y-auto">
            {txns.slice(0, 15).map((t) => (
              <div key={t.id} className="flex items-center justify-between px-4 py-2.5 text-[11px]">
                <div>
                  <span className="font-medium text-text-primary">{t.material_name}</span>
                  <span className="ml-1.5 text-text-muted">· {t.site_name}</span>
                </div>
                <div className="flex items-center gap-2 font-mono">
                  <Badge tone={t.txn_type === "OUT" ? "WARNING" : "ACTIVE"}>{t.txn_type}</Badge>
                  <span>{t.quantity} {t.unit}</span>
                </div>
              </div>
            ))}
          </div>
        </Card>
      </div>

      <Modal open={!!moveTarget} onClose={() => setMoveTarget(null)} title={`Stock Movement — ${moveTarget?.material_name}`}>
        <form onSubmit={submitMove} className="space-y-3">
          <p className="text-xs text-text-secondary">
            Current: Available <strong className="font-mono text-text-primary">{moveTarget?.quantity_available}</strong> · Reserved <strong className="font-mono">{moveTarget?.quantity_reserved}</strong> · Net <strong className="font-mono text-accent">{moveTarget?.net_available}</strong>
          </p>
          <div className="grid grid-cols-2 gap-3">
            <Select value={moveType} onChange={(e) => setMoveType(e.target.value)}>
              <option value="IN">IN (Restock)</option>
              <option value="OUT">OUT (Consume)</option>
              <option value="RESERVE">RESERVE</option>
              <option value="RELEASE">RELEASE</option>
            </Select>
            <Input type="number" step="0.5" min="0.5" value={moveQty} onChange={(e) => setMoveQty(e.target.value)} />
          </div>
          <div className="flex justify-end gap-2">
            <Button type="button" variant="secondary" onClick={() => setMoveTarget(null)}>Cancel</Button>
            <Button type="submit">Commit Ledger Entry</Button>
          </div>
        </form>
      </Modal>

      <Modal open={openPO} onClose={() => setOpenPO(false)} title="Create Purchase Order">
        <form onSubmit={createPO} className="space-y-3">
          <div>
            <label className="mb-1 block text-[11px] text-text-muted">Supplier</label>
            <Select value={poForm.supplier_id} onChange={(e) => setPoForm({ ...poForm, supplier_id: e.target.value })}>
              {suppliers.map((s) => <option key={s.id} value={s.id}>{s.name} (Rating {s.rating})</option>)}
            </Select>
          </div>
          <div>
            <label className="mb-1 block text-[11px] text-text-muted">Receiving Site</label>
            <Select value={poForm.site_id} onChange={(e) => setPoForm({ ...poForm, site_id: e.target.value })}>
              {sites.map((s) => <option key={s.id} value={s.id}>{s.name}</option>)}
            </Select>
          </div>
          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="mb-1 block text-[11px] text-text-muted">Material</label>
              <Select value={poForm.material_id} onChange={(e) => setPoForm({ ...poForm, material_id: e.target.value })}>
                {materials.map((m) => <option key={m.id} value={m.id}>{m.name} ({formatINR(m.unit_cost)}/{m.unit})</option>)}
              </Select>
            </div>
            <div>
              <label className="mb-1 block text-[11px] text-text-muted">Quantity</label>
              <Input type="number" min="1" value={poForm.quantity} onChange={(e) => setPoForm({ ...poForm, quantity: e.target.value })} />
            </div>
          </div>
          <Input placeholder="Justification / notes" value={poForm.notes} onChange={(e) => setPoForm({ ...poForm, notes: e.target.value })} />
          <div className="flex justify-end gap-2">
            <Button type="button" variant="secondary" onClick={() => setOpenPO(false)}>Cancel</Button>
            <Button type="submit">Submit PO for Approval</Button>
          </div>
        </form>
      </Modal>
    </div>
  );
}
