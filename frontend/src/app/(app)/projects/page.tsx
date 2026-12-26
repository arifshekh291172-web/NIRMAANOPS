"use client";

import React, { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import { Plus, ArrowRight } from "lucide-react";
import { toast } from "sonner";
import { apiFetch } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { formatDate, formatINR } from "@/lib/utils";
import { Badge, Button, Card, Input, Modal, PageHeader, Select } from "@/components/ui/primitives";

const STATUSES = ["PLANNED", "APPROVED", "ACTIVE", "ON_HOLD", "COMPLETED"];

export default function ProjectsPage() {
  const { hasPermission } = useAuth();
  const [projects, setProjects] = useState<any[]>([]);
  const [statusFilter, setStatusFilter] = useState("");
  const [openCreate, setOpenCreate] = useState(false);
  const [form, setForm] = useState({
    code: "",
    name: "",
    client_name: "",
    location: "",
    start_date: new Date().toISOString().slice(0, 10),
    expected_completion_date: "",
    contract_value: "100000000",
    approved_budget: "80000000",
    priority: "HIGH",
  });

  const load = useCallback(() => {
    apiFetch<any[]>(`/projects${statusFilter ? `?status=${statusFilter}` : ""}`)
      .then(setProjects)
      .catch((e) => toast.error(e.message));
  }, [statusFilter]);

  useEffect(() => {
    load();
  }, [load]);

  const handleCreate = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      await apiFetch("/projects", {
        method: "POST",
        body: JSON.stringify({
          ...form,
          contract_value: Number(form.contract_value),
          approved_budget: Number(form.approved_budget),
        }),
      });
      toast.success("Project created");
      setOpenCreate(false);
      load();
    } catch (err: any) {
      toast.error(err.message);
    }
  };

  const changeStatus = async (id: string, status: string) => {
    try {
      await apiFetch(`/projects/${id}/status`, { method: "PATCH", body: JSON.stringify({ status }) });
      toast.success(`Status updated to ${status}`);
      load();
    } catch (err: any) {
      toast.error(err.message);
    }
  };

  return (
    <div>
      <PageHeader
        title="Projects"
        subtitle="Track progress, budgets, sites, and schedules across all contracts."
        actions={
          <>
            <Select value={statusFilter} onChange={(e) => setStatusFilter(e.target.value)} className="w-36 h-8">
              <option value="">All Statuses</option>
              {STATUSES.map((s) => (
                <option key={s} value={s}>{s}</option>
              ))}
            </Select>
            {hasPermission("projects:write") && (
              <Button size="sm" onClick={() => setOpenCreate(true)}>
                <Plus className="h-3.5 w-3.5" /> New Project
              </Button>
            )}
          </>
        }
      />

      <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
        {projects.map((p) => (
          <Card key={p.id} className="p-4 transition-colors hover:border-border-strong">
            <div className="flex items-start justify-between gap-3">
              <div>
                <div className="flex items-center gap-2">
                  <span className="font-mono text-[11px] text-accent">{p.code}</span>
                  <Badge tone={p.status}>{p.status}</Badge>
                  <Badge tone={p.risk_level}>Risk {p.risk_score}</Badge>
                </div>
                <h3 className="mt-1.5 text-sm font-semibold text-text-primary">{p.name}</h3>
                <p className="text-[11px] text-text-muted">
                  {p.client_name} · {p.location} · PM: {p.manager_name}
                </p>
              </div>
              <Link
                href={`/projects/${p.id}`}
                className="flex shrink-0 items-center gap-1 rounded border border-border-strong bg-bg-surface px-2.5 py-1 text-[11px] font-medium text-text-primary hover:border-orange-300 hover:bg-orange-50 hover:text-orange-700 dark:hover:border-orange-500/40 dark:hover:bg-orange-500/15 dark:hover:text-orange-300"
              >
                Open <ArrowRight className="h-3 w-3" />
              </Link>
            </div>

            <div className="mt-4">
              <div className="flex justify-between text-[11px]">
                <span className="text-text-secondary">Weighted Completion</span>
                <span className="font-mono font-medium text-text-primary">{p.completion_pct}%</span>
              </div>
              <div className="mt-1 h-1.5 w-full overflow-hidden rounded-full bg-slate-200/80 dark:bg-slate-700/60">
                <div className="h-full rounded-full bg-emerald-500" style={{ width: `${p.completion_pct}%` }} />
              </div>
            </div>

            <div className="mt-4 grid grid-cols-2 gap-3 border-t border-border-subtle pt-3 text-[11px] sm:grid-cols-4">
              <div>
                <div className="text-text-muted">Sites / Crew</div>
                <div className="font-mono text-text-primary">{p.site_count} sites · {p.assigned_workers} wkr</div>
              </div>
              <div>
                <div className="text-text-muted">Target Date</div>
                <div className="font-mono text-text-primary">{formatDate(p.expected_completion_date)}</div>
              </div>
              {p.approved_budget !== null && (
                <>
                  <div>
                    <div className="text-text-muted">Approved Budget</div>
                    <div className="font-mono text-text-primary">{formatINR(p.approved_budget, true)}</div>
                  </div>
                  <div>
                    <div className="text-text-muted">Budget Used</div>
                    <div className={`font-mono ${p.budget_utilization_pct > 85 ? "text-red-600" : "text-amber-700"}`}>
                      {p.budget_utilization_pct}%
                    </div>
                  </div>
                </>
              )}
            </div>

            {hasPermission("projects:write") && (
              <div className="mt-3 flex items-center justify-end gap-2 border-t border-border-subtle pt-2.5">
                <span className="text-[10px] uppercase tracking-wider text-text-muted">Workflow:</span>
                <Select
                  value={p.status}
                  onChange={(e) => changeStatus(p.id, e.target.value)}
                  className="h-7 w-32 text-[11px]"
                >
                  {STATUSES.map((s) => (
                    <option key={s} value={s}>{s}</option>
                  ))}
                </Select>
              </div>
            )}
          </Card>
        ))}
      </div>

      <Modal open={openCreate} onClose={() => setOpenCreate(false)} title="Create Construction Project">
        <form onSubmit={handleCreate} className="space-y-3">
          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="mb-1 block text-[11px] text-text-muted">Project Code</label>
              <Input required placeholder="PRJ-006" value={form.code} onChange={(e) => setForm({ ...form, code: e.target.value })} />
            </div>
            <div>
              <label className="mb-1 block text-[11px] text-text-muted">Priority</label>
              <Select value={form.priority} onChange={(e) => setForm({ ...form, priority: e.target.value })}>
                <option value="LOW">LOW</option>
                <option value="MEDIUM">MEDIUM</option>
                <option value="HIGH">HIGH</option>
                <option value="CRITICAL">CRITICAL</option>
              </Select>
            </div>
          </div>
          <div>
            <label className="mb-1 block text-[11px] text-text-muted">Project Name</label>
            <Input required value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })} />
          </div>
          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="mb-1 block text-[11px] text-text-muted">Client</label>
              <Input required value={form.client_name} onChange={(e) => setForm({ ...form, client_name: e.target.value })} />
            </div>
            <div>
              <label className="mb-1 block text-[11px] text-text-muted">Location</label>
              <Input required value={form.location} onChange={(e) => setForm({ ...form, location: e.target.value })} />
            </div>
          </div>
          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="mb-1 block text-[11px] text-text-muted">Start Date</label>
              <Input type="date" required value={form.start_date} onChange={(e) => setForm({ ...form, start_date: e.target.value })} />
            </div>
            <div>
              <label className="mb-1 block text-[11px] text-text-muted">Expected Completion</label>
              <Input type="date" required value={form.expected_completion_date} onChange={(e) => setForm({ ...form, expected_completion_date: e.target.value })} />
            </div>
          </div>
          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="mb-1 block text-[11px] text-text-muted">Contract Value (INR)</label>
              <Input type="number" required value={form.contract_value} onChange={(e) => setForm({ ...form, contract_value: e.target.value })} />
            </div>
            <div>
              <label className="mb-1 block text-[11px] text-text-muted">Approved Budget (INR)</label>
              <Input type="number" required value={form.approved_budget} onChange={(e) => setForm({ ...form, approved_budget: e.target.value })} />
            </div>
          </div>
          <div className="flex justify-end gap-2 pt-2">
            <Button type="button" variant="secondary" onClick={() => setOpenCreate(false)}>Cancel</Button>
            <Button type="submit">Create Project</Button>
          </div>
        </form>
      </Modal>
    </div>
  );
}
