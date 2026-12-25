"use client";

import React, { useCallback, useEffect, useState } from "react";
import { Bar, BarChart, CartesianGrid, Legend, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { Plus } from "lucide-react";
import { toast } from "sonner";
import { apiFetch } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { useFilters } from "@/lib/filters";
import { formatDate, formatINR } from "@/lib/utils";
import { Badge, Button, Card, CardHeader, Input, Modal, PageHeader, Select, StatCard } from "@/components/ui/primitives";

export default function FinancePage() {
  const { hasPermission } = useAuth();
  const { projectId } = useFilters();
  const [summary, setSummary] = useState<any | null>(null);
  const [expenses, setExpenses] = useState<any[]>([]);
  const [payments, setPayments] = useState<any[]>([]);
  const [funding, setFunding] = useState<any[]>([]);
  const [projects, setProjects] = useState<any[]>([]);
  const [openExp, setOpenExp] = useState(false);
  const [expForm, setExpForm] = useState({
    project_id: "",
    category: "MATERIAL",
    vendor: "",
    description: "",
    amount: "",
    expense_date: new Date().toISOString().slice(0, 10),
    is_estimated: false,
  });

  const load = useCallback(() => {
    const q = projectId ? `?project_id=${projectId}` : "";
    Promise.all([
      apiFetch(`/finance/summary${q}`),
      apiFetch<any[]>(`/finance/expenses${q}`),
      apiFetch<any[]>("/finance/payments"),
      apiFetch<any[]>("/finance/funding"),
    ]).then(([s, e, p, f]) => {
      setSummary(s);
      setExpenses(e);
      setPayments(p);
      setFunding(f);
    }).catch((err) => toast.error(err.message));
  }, [projectId]);

  useEffect(() => {
    load();
    apiFetch<any[]>("/projects").then((ps) => {
      setProjects(ps);
      if (ps.length) setExpForm((f) => ({ ...f, project_id: ps[0].id }));
    }).catch(() => {});
  }, [load]);

  const submitExpense = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      const res = await apiFetch("/finance/expenses", {
        method: "POST",
        body: JSON.stringify({ ...expForm, amount: Number(expForm.amount) }),
      });
      toast.success(`Voucher ${res.voucher_number} submitted`);
      setOpenExp(false);
      load();
    } catch (err: any) {
      toast.error(err.message);
    }
  };

  if (!summary) return <div className="p-8 text-xs text-text-muted">Loading financial ledger…</div>;

  return (
    <div>
      <PageHeader
        title="Financial Intelligence"
        subtitle="Decimal-exact monetary ledger. Actual approved/paid expenses are strictly separated from estimated commitments."
        actions={
          hasPermission("finance:write") && (
            <Button size="sm" onClick={() => setOpenExp(true)}>
              <Plus className="h-3.5 w-3.5" /> Record Expense / Estimate
            </Button>
          )
        }
      />

      <div className="grid grid-cols-2 gap-3 lg:grid-cols-5">
        <StatCard label="Approved Budgets" value={formatINR(summary.total_approved_budget, true)} meta={`Contract ${formatINR(summary.total_contract_value, true)}`} />
        <StatCard label="Actual Expenses" value={formatINR(summary.total_actual_expenses, true)} meta={`${summary.budget_utilization_pct}% utilized`} accent="amber" />
        <StatCard label="Remaining Budget" value={formatINR(summary.total_remaining_budget, true)} meta={`Var: ${formatINR(summary.total_variance, true)}`} accent={summary.total_remaining_budget < 0 ? "red" : "emerald"} />
        <StatCard label="Pending / Estimated" value={formatINR(summary.total_estimated_commitments, true)} meta={`Pending vouchers: ${formatINR(summary.total_pending_expenses, true)}`} accent="sky" />
        <StatCard label="Funding Received" value={formatINR(summary.total_funding_received, true)} meta={`of ${formatINR(summary.total_funding_committed, true)} committed`} accent="emerald" />
      </div>

      <Card className="mt-4">
        <CardHeader title="Project Budget vs Actual Expenses" subtitle="Utilization % = Actual Expenses / Approved Budget × 100" />
        <div className="h-72 p-4">
          <ResponsiveContainer width="100%" height="100%">
            <BarChart data={summary.projects}>
              <CartesianGrid strokeDasharray="3 3" stroke="#E5E7EB" vertical={false} />
              <XAxis dataKey="project_code" tick={{ fill: "#4B5563", fontSize: 11 }} axisLine={false} />
              <YAxis tickFormatter={(v) => `${(v / 1e7).toFixed(1)}Cr`} tick={{ fill: "#6B7280", fontSize: 11 }} axisLine={false} />
              <Tooltip contentStyle={{ backgroundColor: "#FFFFFF", border: "1px solid #E2E5EB", color: "#111827", fontSize: 11, boxShadow: "0 4px 12px rgba(15,23,42,0.08)" }} formatter={(v: any) => formatINR(Number(v), true)} />
              <Legend wrapperStyle={{ fontSize: 11 }} />
              <Bar dataKey="approved_budget" name="Approved Budget" fill="#CBD5E1" radius={[3, 3, 0, 0]} />
              <Bar dataKey="actual_expenses" name="Actual Expenses" fill="#EA580C" radius={[3, 3, 0, 0]} />
              <Bar dataKey="estimated_commitments" name="Estimated Commitments" fill="#0284C7" radius={[3, 3, 0, 0]} />
            </BarChart>
          </ResponsiveContainer>
        </div>
      </Card>

      <div className="mt-4 grid grid-cols-1 gap-4 lg:grid-cols-12">
        <Card className="lg:col-span-7 overflow-x-auto">
          <CardHeader title="Expense & Commitment Ledger" subtitle="EST vouchers are flagged separately from actual spend" />
          <table className="w-full text-left text-xs">
            <thead className="border-b border-border-subtle bg-bg-elevated/50 text-[10px] font-semibold uppercase tracking-wider text-text-muted">
              <tr>
                <th className="px-4 py-2">Voucher</th>
                <th className="px-4 py-2">Category</th>
                <th className="px-4 py-2">Project</th>
                <th className="px-4 py-2">Type</th>
                <th className="px-4 py-2 text-right">Amount</th>
                <th className="px-4 py-2">Status</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-border-subtle">
              {expenses.slice(0, 20).map((e) => (
                <tr key={e.id} className="hover:bg-bg-hover/60">
                  <td className="px-4 py-2">
                    <div className="font-mono text-[11px] text-text-primary">{e.voucher_number}</div>
                    <div className="text-[10px] text-text-muted truncate max-w-[160px]">{e.description}</div>
                  </td>
                  <td className="px-4 py-2">{e.category}</td>
                  <td className="px-4 py-2 text-text-secondary truncate max-w-[140px]">{e.project_name}</td>
                  <td className="px-4 py-2">
                    <Badge tone={e.is_estimated ? "INFO" : "ACTIVE"}>{e.is_estimated ? "ESTIMATE" : "ACTUAL"}</Badge>
                  </td>
                  <td className="px-4 py-2 text-right font-mono">{formatINR(e.amount, true)}</td>
                  <td className="px-4 py-2"><Badge tone={e.status}>{e.status}</Badge></td>
                </tr>
              ))}
            </tbody>
          </table>
        </Card>

        <div className="space-y-4 lg:col-span-5">
          <Card>
            <CardHeader title="Payments Tracking" subtitle="Client inflows & vendor/payroll outflows" />
            <div className="divide-y divide-border-subtle max-h-60 overflow-y-auto">
              {payments.map((p) => (
                <div key={p.id} className="flex items-center justify-between px-4 py-2.5 text-xs">
                  <div>
                    <div className="font-medium text-text-primary">{p.counterparty}</div>
                    <div className="font-mono text-[10px] text-text-muted">{p.payment_ref} · Due {formatDate(p.due_date)}</div>
                  </div>
                  <div className="text-right">
                    <div className={`font-mono ${p.direction === "CLIENT_INFLOW" ? "text-emerald-700" : "text-text-primary"}`}>
                      {p.direction === "CLIENT_INFLOW" ? "+" : "-"}{formatINR(p.amount, true)}
                    </div>
                    <Badge tone={p.status}>{p.status}</Badge>
                  </div>
                </div>
              ))}
            </div>
          </Card>

          <Card>
            <CardHeader title="Funding Tranches" subtitle="Committed vs received capital" />
            <div className="divide-y divide-border-subtle max-h-56 overflow-y-auto">
              {funding.map((f) => (
                <div key={f.id} className="px-4 py-2.5 text-xs">
                  <div className="flex justify-between">
                    <span className="font-medium text-text-primary">{f.tranche_name}</span>
                    <Badge tone={f.status}>{f.status}</Badge>
                  </div>
                  <div className="mt-0.5 flex justify-between font-mono text-[10px] text-text-muted">
                    <span>{f.source}</span>
                    <span>{formatINR(f.received_amount, true)} / {formatINR(f.committed_amount, true)}</span>
                  </div>
                </div>
              ))}
            </div>
          </Card>
        </div>
      </div>

      <Modal open={openExp} onClose={() => setOpenExp(false)} title="Submit Expense or Estimated Commitment">
        <form onSubmit={submitExpense} className="space-y-3">
          <div className="grid grid-cols-2 gap-3">
            <Select value={expForm.project_id} onChange={(e) => setExpForm({ ...expForm, project_id: e.target.value })}>
              {projects.map((p) => <option key={p.id} value={p.id}>{p.code} · {p.name}</option>)}
            </Select>
            <Select value={expForm.category} onChange={(e) => setExpForm({ ...expForm, category: e.target.value })}>
              {["LABOR", "MATERIAL", "EQUIPMENT", "TRANSPORT", "OPERATIONAL", "CONTINGENCY"].map((c) => <option key={c} value={c}>{c}</option>)}
            </Select>
          </div>
          <Input placeholder="Vendor / Payee" value={expForm.vendor} onChange={(e) => setExpForm({ ...expForm, vendor: e.target.value })} />
          <Input required placeholder="Description" value={expForm.description} onChange={(e) => setExpForm({ ...expForm, description: e.target.value })} />
          <div className="grid grid-cols-2 gap-3">
            <Input type="number" required min="1" placeholder="Amount (INR)" value={expForm.amount} onChange={(e) => setExpForm({ ...expForm, amount: e.target.value })} />
            <Input type="date" value={expForm.expense_date} onChange={(e) => setExpForm({ ...expForm, expense_date: e.target.value })} />
          </div>
          <label className="flex items-center gap-2 text-xs text-text-secondary">
            <input type="checkbox" checked={expForm.is_estimated} onChange={(e) => setExpForm({ ...expForm, is_estimated: e.target.checked })} className="accent-accent" />
            Mark as Estimated Commitment (kept separate from actual paid/approved spend)
          </label>
          <div className="flex justify-end gap-2">
            <Button type="button" variant="secondary" onClick={() => setOpenExp(false)}>Cancel</Button>
            <Button type="submit">Submit</Button>
          </div>
        </form>
      </Modal>
    </div>
  );
}
