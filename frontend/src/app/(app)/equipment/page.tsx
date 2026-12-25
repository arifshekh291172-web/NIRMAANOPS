"use client";

import React, { useCallback, useEffect, useState } from "react";
import { Truck, Wrench } from "lucide-react";
import { toast } from "sonner";
import { apiFetch } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { formatDate, formatINR } from "@/lib/utils";
import { Badge, Button, Card, Input, Modal, PageHeader, Select } from "@/components/ui/primitives";

export default function EquipmentPage() {
  const { hasPermission } = useAuth();
  const [items, setItems] = useState<any[]>([]);
  const [sites, setSites] = useState<any[]>([]);
  const [maintTarget, setMaintTarget] = useState<any | null>(null);
  const [assignTarget, setAssignTarget] = useState<any | null>(null);
  const [mForm, setMForm] = useState({ maintenance_type: "PREVENTIVE", issue_summary: "", scheduled_date: new Date().toISOString().slice(0, 10), cost: "25000" });
  const [aSiteId, setASiteId] = useState("");

  const load = useCallback(() => {
    apiFetch<any[]>("/equipment").then(setItems).catch((e) => toast.error(e.message));
  }, []);

  useEffect(() => {
    load();
    apiFetch<any[]>("/sites").then((s) => { setSites(s); if (s.length) setASiteId(s[0].id); }).catch(() => {});
  }, [load]);

  const scheduleMaint = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!maintTarget) return;
    try {
      await apiFetch("/equipment/maintenance", {
        method: "POST",
        body: JSON.stringify({ ...mForm, equipment_id: maintTarget.id, cost: Number(mForm.cost) }),
      });
      toast.success("Maintenance scheduled");
      setMaintTarget(null);
      load();
    } catch (err: any) {
      toast.error(err.message);
    }
  };

  const assignEq = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!assignTarget) return;
    try {
      await apiFetch("/equipment/assign", {
        method: "POST",
        body: JSON.stringify({
          equipment_id: assignTarget.id,
          site_id: aSiteId,
          start_date: new Date().toISOString().slice(0, 10),
          end_date: new Date(Date.now() + 30 * 86400000).toISOString().slice(0, 10),
        }),
      });
      toast.success("Equipment deployed");
      setAssignTarget(null);
      load();
    } catch (err: any) {
      toast.error(err.message);
    }
  };

  return (
    <div>
      <PageHeader
        title="Equipment Fleet Management"
        subtitle="Heavy machinery health telemetry, deployment status, ownership costs, and maintenance scheduling."
      />
      <div className="grid grid-cols-1 gap-4 md:grid-cols-2 xl:grid-cols-3">
        {items.map((eq) => (
          <Card key={eq.id} className="p-4 flex flex-col justify-between">
            <div>
              <div className="flex items-start justify-between gap-2">
                <div>
                  <span className="font-mono text-[10px] text-accent">{eq.asset_code} · {eq.ownership_type}</span>
                  <h3 className="text-sm font-semibold text-text-primary">{eq.name}</h3>
                  <p className="text-[11px] text-text-muted">{eq.manufacturer} · {eq.category}</p>
                </div>
                <Badge tone={eq.status}>{eq.status}</Badge>
              </div>
              <div className="mt-3 grid grid-cols-2 gap-2 text-[11px]">
                <div className="rounded border border-border-subtle bg-bg-canvas p-2">
                  <div className="text-text-muted">Location</div>
                  <div className="truncate font-medium text-text-primary">{eq.current_site_name}</div>
                </div>
                <div className="rounded border border-border-subtle bg-bg-canvas p-2">
                  <div className="text-text-muted">Daily Op Cost</div>
                  <div className="font-mono text-text-primary">{formatINR(eq.daily_operating_cost)}</div>
                </div>
              </div>
              <div className="mt-3">
                <div className="flex justify-between text-[11px]">
                  <span className="text-text-secondary">Asset Health Score</span>
                  <span className="font-mono text-text-primary">{eq.health_score}%</span>
                </div>
                <div className="mt-1 h-1.5 rounded-full bg-slate-200/80 overflow-hidden">
                  <div
                    className={`h-full rounded-full ${eq.health_score < 50 ? "bg-red-500" : eq.health_score < 75 ? "bg-amber-500" : "bg-emerald-500"}`}
                    style={{ width: `${eq.health_score}%` }}
                  />
                </div>
                <p className="mt-1.5 font-mono text-[10px] text-text-muted">
                  Next PM: {formatDate(eq.next_maintenance_date)}
                </p>
              </div>
            </div>

            {hasPermission("equipment:write") && (
              <div className="mt-4 flex gap-2 border-t border-border-subtle pt-3">
                <Button size="sm" variant="secondary" className="flex-1" onClick={() => setAssignTarget(eq)} disabled={eq.status === "BREAKDOWN"}>
                  <Truck className="h-3 w-3" /> Deploy
                </Button>
                <Button size="sm" variant="secondary" className="flex-1" onClick={() => setMaintTarget(eq)}>
                  <Wrench className="h-3 w-3" /> Service
                </Button>
              </div>
            )}
          </Card>
        ))}
      </div>

      <Modal open={!!maintTarget} onClose={() => setMaintTarget(null)} title={`Schedule Service — ${maintTarget?.name}`}>
        <form onSubmit={scheduleMaint} className="space-y-3">
          <Select value={mForm.maintenance_type} onChange={(e) => setMForm({ ...mForm, maintenance_type: e.target.value })}>
            <option value="PREVENTIVE">PREVENTIVE</option>
            <option value="REPAIR">REPAIR</option>
            <option value="BREAKDOWN">BREAKDOWN</option>
          </Select>
          <Input required placeholder="Issue / service scope" value={mForm.issue_summary} onChange={(e) => setMForm({ ...mForm, issue_summary: e.target.value })} />
          <div className="grid grid-cols-2 gap-3">
            <Input type="date" value={mForm.scheduled_date} onChange={(e) => setMForm({ ...mForm, scheduled_date: e.target.value })} />
            <Input type="number" min="0" placeholder="Est. cost" value={mForm.cost} onChange={(e) => setMForm({ ...mForm, cost: e.target.value })} />
          </div>
          <div className="flex justify-end gap-2">
            <Button type="button" variant="secondary" onClick={() => setMaintTarget(null)}>Cancel</Button>
            <Button type="submit">Log Service</Button>
          </div>
        </form>
      </Modal>

      <Modal open={!!assignTarget} onClose={() => setAssignTarget(null)} title={`Deploy Equipment — ${assignTarget?.name}`}>
        <form onSubmit={assignEq} className="space-y-3">
          <Select value={aSiteId} onChange={(e) => setASiteId(e.target.value)}>
            {sites.map((s) => <option key={s.id} value={s.id}>{s.name} ({s.project_name})</option>)}
          </Select>
          <div className="flex justify-end gap-2">
            <Button type="button" variant="secondary" onClick={() => setAssignTarget(null)}>Cancel</Button>
            <Button type="submit">Confirm Deployment</Button>
          </div>
        </form>
      </Modal>
    </div>
  );
}
