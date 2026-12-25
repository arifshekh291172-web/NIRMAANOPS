"use client";

import React, { useCallback, useEffect, useState } from "react";
import { Bar, BarChart, CartesianGrid, Legend, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { Check, Plus } from "lucide-react";
import { toast } from "sonner";
import { apiFetch } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { formatDate, formatINR } from "@/lib/utils";
import { Badge, Button, Card, CardHeader, Input, Modal, PageHeader, Select, StatCard } from "@/components/ui/primitives";

export default function AttendancePage() {
  const { hasPermission } = useAuth();
  const [records, setRecords] = useState<any[]>([]);
  const [analytics, setAnalytics] = useState<any | null>(null);
  const [workers, setWorkers] = useState<any[]>([]);
  const [sites, setSites] = useState<any[]>([]);
  const [shifts, setShifts] = useState<any[]>([]);
  const [openMark, setOpenMark] = useState(false);
  const [entry, setEntry] = useState({
    worker_id: "",
    site_id: "",
    shift_id: "",
    attendance_date: new Date().toISOString().slice(0, 10),
    status: "PRESENT",
    overtime_hours: "0",
  });

  const load = useCallback(() => {
    Promise.all([
      apiFetch<any[]>("/attendance?days=10"),
      apiFetch("/attendance/analytics?days=28"),
    ]).then(([r, a]) => {
      setRecords(r);
      setAnalytics(a);
    }).catch((e) => toast.error(e.message));
  }, []);

  useEffect(() => {
    load();
    Promise.all([
      apiFetch<any[]>("/workers"),
      apiFetch<any[]>("/sites"),
      apiFetch<{ shifts: any[] }>("/meta/skills-shifts"),
    ]).then(([w, s, m]) => {
      setWorkers(w);
      setSites(s);
      setShifts(m.shifts);
      if (w.length && s.length && m.shifts.length) {
        setEntry((e) => ({ ...e, worker_id: w[0].id, site_id: s[0].id, shift_id: m.shifts[0].id }));
      }
    }).catch(() => {});
  }, [load]);

  const markAttendance = async (e: React.FormEvent) => {
    e.preventDefault();
    const site = sites.find((s) => s.id === entry.site_id);
    if (!site) return;
    try {
      await apiFetch("/attendance", {
        method: "POST",
        body: JSON.stringify({
          ...entry,
          project_id: site.project_id,
          overtime_hours: Number(entry.overtime_hours),
        }),
      });
      toast.success("Attendance recorded (duplicate check passed)");
      setOpenMark(false);
      load();
    } catch (err: any) {
      toast.error(err.message);
    }
  };

  const approveRec = async (id: string) => {
    try {
      await apiFetch(`/attendance/${id}/approve`, { method: "POST" });
      toast.success("Attendance approved");
      load();
    } catch (e: any) {
      toast.error(e.message);
    }
  };

  return (
    <div>
      <PageHeader
        title="Attendance & Shift Management"
        subtitle="Unique worker/date/shift enforcement prevents duplicate entries. Manual supervisor verification (no false biometric claims)."
        actions={
          hasPermission("attendance:write") && (
            <Button size="sm" onClick={() => setOpenMark(true)}>
              <Plus className="h-3.5 w-3.5" /> Record Attendance
            </Button>
          )
        }
      />

      {analytics && (
        <>
          <div className="grid grid-cols-2 gap-3 lg:grid-cols-4">
            <StatCard label="Attendance Rate (28d)" value={`${analytics.attendance_rate_pct}%`} meta={`${analytics.total_records} shift logs`} accent="emerald" />
            <StatCard label="Absence Rate" value={`${analytics.absence_rate_pct}%`} meta={`${analytics.status_totals.ABSENT} absent`} accent="red" />
            <StatCard label="Overtime Shifts" value={analytics.status_totals.OVERTIME} meta="1.5x–1.75x multiplier" accent="sky" />
            <StatCard label="Accrued Wages (28d)" value={formatINR(analytics.total_wage_accrued, true)} meta="Calculated from verified shifts" accent="orange" />
          </div>

          <Card className="mt-4">
            <CardHeader title="Daily Attendance & Absence Analytics" subtitle="28-day rolling operational shift trend" />
            <div className="h-64 p-4">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={analytics.daily_trend.slice(-18)}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#E5E7EB" vertical={false} />
                  <XAxis dataKey="date" tickFormatter={(v) => v.slice(5)} tick={{ fill: "#4B5563", fontSize: 10 }} axisLine={false} />
                  <YAxis tick={{ fill: "#6B7280", fontSize: 10 }} axisLine={false} />
                  <Tooltip contentStyle={{ backgroundColor: "#FFFFFF", border: "1px solid #E2E5EB", color: "#111827", fontSize: 11, boxShadow: "0 4px 12px rgba(15,23,42,0.08)" }} />
                  <Legend wrapperStyle={{ fontSize: 11 }} />
                  <Bar dataKey="present" stackId="a" name="Present" fill="#059669" />
                  <Bar dataKey="overtime" stackId="a" name="Overtime" fill="#0284C7" />
                  <Bar dataKey="half_day" stackId="a" name="Half-Day" fill="#D97706" />
                  <Bar dataKey="absent" stackId="a" name="Absent" fill="#DC2626" />
                </BarChart>
              </ResponsiveContainer>
            </div>
          </Card>
        </>
      )}

      <Card className="mt-4 overflow-x-auto">
        <CardHeader title="Recent Shift Records" subtitle="Latest recorded daily attendance entries" />
        <table className="w-full text-left text-xs">
          <thead className="border-b border-border-subtle bg-bg-elevated/50 text-[10px] font-semibold uppercase tracking-wider text-text-muted">
            <tr>
              <th className="px-4 py-2.5">Date</th>
              <th className="px-4 py-2.5">Worker</th>
              <th className="px-4 py-2.5">Site / Shift</th>
              <th className="px-4 py-2.5">Status</th>
              <th className="px-4 py-2.5">OT Hrs</th>
              <th className="px-4 py-2.5">Wage Earned</th>
              <th className="px-4 py-2.5">Verification</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-border-subtle">
            {records.slice(0, 40).map((r) => (
              <tr key={r.id} className="hover:bg-bg-hover/60">
                <td className="px-4 py-2 font-mono">{formatDate(r.attendance_date)}</td>
                <td className="px-4 py-2">
                  <div className="font-medium text-text-primary">{r.worker_name}</div>
                  <div className="font-mono text-[10px] text-text-muted">{r.worker_code}</div>
                </td>
                <td className="px-4 py-2">
                  <div>{r.site_name}</div>
                  <div className="text-[10px] text-text-muted">{r.shift_name}</div>
                </td>
                <td className="px-4 py-2">
                  <Badge tone={r.status}>{r.status}</Badge>
                  {r.is_simulated && <Badge tone="WARNING" className="ml-1">SIM</Badge>}
                </td>
                <td className="px-4 py-2 font-mono">{r.overtime_hours}</td>
                <td className="px-4 py-2 font-mono">{formatINR(r.wage_earned)}</td>
                <td className="px-4 py-2">
                  {r.is_approved ? (
                    <Badge tone="ACTIVE">Approved</Badge>
                  ) : hasPermission("attendance:approve") ? (
                    <Button size="sm" variant="success" onClick={() => approveRec(r.id)}>
                      <Check className="h-3 w-3" /> Approve
                    </Button>
                  ) : (
                    <Badge tone="PENDING">Pending</Badge>
                  )}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </Card>

      <Modal open={openMark} onClose={() => setOpenMark(false)} title="Record Shift Attendance">
        <form onSubmit={markAttendance} className="space-y-3">
          <div>
            <label className="mb-1 block text-[11px] text-text-muted">Worker</label>
            <Select value={entry.worker_id} onChange={(e) => setEntry({ ...entry, worker_id: e.target.value })}>
              {workers.map((w) => (
                <option key={w.id} value={w.id}>{w.worker_code} · {w.full_name} ({w.primary_skill})</option>
              ))}
            </Select>
          </div>
          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="mb-1 block text-[11px] text-text-muted">Site</label>
              <Select value={entry.site_id} onChange={(e) => setEntry({ ...entry, site_id: e.target.value })}>
                {sites.map((s) => (
                  <option key={s.id} value={s.id}>{s.name}</option>
                ))}
              </Select>
            </div>
            <div>
              <label className="mb-1 block text-[11px] text-text-muted">Shift</label>
              <Select value={entry.shift_id} onChange={(e) => setEntry({ ...entry, shift_id: e.target.value })}>
                {shifts.map((s) => (
                  <option key={s.id} value={s.id}>{s.name}</option>
                ))}
              </Select>
            </div>
          </div>
          <div className="grid grid-cols-3 gap-3">
            <div>
              <label className="mb-1 block text-[11px] text-text-muted">Date</label>
              <Input type="date" value={entry.attendance_date} onChange={(e) => setEntry({ ...entry, attendance_date: e.target.value })} />
            </div>
            <div>
              <label className="mb-1 block text-[11px] text-text-muted">Status</label>
              <Select value={entry.status} onChange={(e) => setEntry({ ...entry, status: e.target.value })}>
                <option value="PRESENT">PRESENT</option>
                <option value="OVERTIME">OVERTIME</option>
                <option value="HALF_DAY">HALF_DAY</option>
                <option value="ABSENT">ABSENT</option>
                <option value="LEAVE">LEAVE</option>
              </Select>
            </div>
            <div>
              <label className="mb-1 block text-[11px] text-text-muted">OT Hours</label>
              <Input type="number" step="0.5" min="0" value={entry.overtime_hours} onChange={(e) => setEntry({ ...entry, overtime_hours: e.target.value })} />
            </div>
          </div>
          <div className="flex justify-end gap-2 pt-2">
            <Button type="button" variant="secondary" onClick={() => setOpenMark(false)}>Cancel</Button>
            <Button type="submit">Save Attendance</Button>
          </div>
        </form>
      </Modal>
    </div>
  );
}
