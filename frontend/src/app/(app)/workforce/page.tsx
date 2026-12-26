"use client";

import React, { useCallback, useEffect, useState } from "react";
import { CheckCircle2, Plus, Search, UserCheck } from "lucide-react";
import { toast } from "sonner";
import { apiFetch } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { formatDate, formatINR } from "@/lib/utils";
import { Badge, Button, Card, Input, Modal, PageHeader, Select } from "@/components/ui/primitives";

export default function WorkforcePage() {
  const { hasPermission } = useAuth();
  const [workers, setWorkers] = useState<any[]>([]);
  const [meta, setMeta] = useState<{ skills: any[]; shifts: any[] }>({ skills: [], shifts: [] });
  const [search, setSearch] = useState("");
  const [skillFilter, setSkillFilter] = useState("");
  const [availFilter, setAvailFilter] = useState("");
  const [siteFilter, setSiteFilter] = useState("");
  const [selected, setSelected] = useState<any | null>(null);
  const [openAdd, setOpenAdd] = useState(false);
  const [form, setForm] = useState({
    worker_code: "",
    full_name: "",
    phone: "",
    designation: "Electrician",
    primary_skill_id: "",
    experience_years: "4.0",
    daily_wage: "1150",
    location_zone: "Pune-West",
  });

  const load = useCallback(() => {
    const p = new URLSearchParams();
    if (search) p.set("q", search);
    if (skillFilter) p.set("skill_id", skillFilter);
    if (availFilter) p.set("availability", availFilter);
    if (siteFilter) p.set("site_id", siteFilter);
    apiFetch<any[]>(`/workers?${p.toString()}`).then(setWorkers).catch((e) => toast.error(e.message));
  }, [search, skillFilter, availFilter, siteFilter]);

  useEffect(() => {
    if (typeof window === "undefined") return;
    const params = new URLSearchParams(window.location.search);
    const av = params.get("availability");
    const st = params.get("site_id");
    const qParam = params.get("q");
    if (av) setAvailFilter(av.toUpperCase());
    if (st) setSiteFilter(st);
    if (qParam) setSearch(qParam);
  }, []);

  useEffect(() => {
    apiFetch<{ skills: any[]; shifts: any[] }>("/meta/skills-shifts").then((m) => {
      setMeta(m);
      if (m.skills.length) setForm((f) => ({ ...f, primary_skill_id: m.skills[0].id }));
    }).catch(() => {});
  }, []);

  useEffect(() => {
    const t = setTimeout(load, 180);
    return () => clearTimeout(t);
  }, [load]);

  const openProfile = async (id: string) => {
    try {
      const detail = await apiFetch(`/workers/${id}`);
      setSelected(detail);
    } catch (e: any) {
      toast.error(e.message);
    }
  };

  const handleRegister = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      await apiFetch("/workers", {
        method: "POST",
        body: JSON.stringify({
          ...form,
          experience_years: Number(form.experience_years),
          daily_wage: Number(form.daily_wage),
        }),
      });
      toast.success("Worker registered");
      setOpenAdd(false);
      load();
    } catch (err: any) {
      toast.error(err.message);
    }
  };

  const verifySkill = async (workerId: string, skillId: string) => {
    try {
      await apiFetch(`/workers/${workerId}/verify-skill`, {
        method: "POST",
        body: JSON.stringify({ skill_id: skillId, proficiency_level: "EXPERT", proficiency_score: 90 }),
      });
      toast.success("Skill verified");
      openProfile(workerId);
      load();
    } catch (e: any) {
      toast.error(e.message);
    }
  };

  const availCount = workers.filter((w) => w.availability_status === "AVAILABLE").length;
  const assignedCount = workers.filter((w) => w.availability_status === "ASSIGNED").length;

  return (
    <div>
      <PageHeader
        title="Workforce"
        subtitle={`${workers.length} workers · ${availCount} free · ${assignedCount} on site`}
        actions={
          <>
            {siteFilter && (
              <Button size="sm" variant="secondary" onClick={() => setSiteFilter("")}>
                Clear Site Filter ✕
              </Button>
            )}
            {hasPermission("workforce:write") && (
              <Button size="sm" onClick={() => setOpenAdd(true)}>
                <Plus className="h-3.5 w-3.5" /> Add Worker
              </Button>
            )}
          </>
        }
      />

      <Card className="mb-4 p-3">
        <div className="grid grid-cols-1 gap-2.5 sm:grid-cols-4">
          <div className="relative sm:col-span-2">
            <Search className="pointer-events-none absolute left-2.5 top-2.5 h-3.5 w-3.5 text-text-muted" />
            <Input
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              placeholder="Search name, worker ID (WRK-001), or designation…"
              className="pl-8"
            />
          </div>
          <Select value={skillFilter} onChange={(e) => setSkillFilter(e.target.value)}>
            <option value="">All Skills (12 trades)</option>
            {meta.skills.map((s) => (
              <option key={s.id} value={s.id}>{s.name}</option>
            ))}
          </Select>
          <Select value={availFilter} onChange={(e) => setAvailFilter(e.target.value)}>
            <option value="">All Availability</option>
            <option value="AVAILABLE">AVAILABLE</option>
            <option value="ASSIGNED">ASSIGNED</option>
            <option value="ON_LEAVE">ON LEAVE</option>
            <option value="SICK">SICK</option>
            <option value="UNAVAILABLE">UNAVAILABLE</option>
          </Select>
        </div>
      </Card>

      <Card className="overflow-x-auto">
        <table className="w-full text-left text-xs">
          <thead className="border-b border-border-subtle bg-bg-elevated/50 text-[10px] font-semibold uppercase tracking-wider text-text-muted">
            <tr>
              <th className="px-4 py-2.5">Worker</th>
              <th className="px-4 py-2.5">Primary Skill</th>
              <th className="px-4 py-2.5">Exp</th>
              <th className="px-4 py-2.5">Daily Wage</th>
              <th className="px-4 py-2.5">Zone</th>
              <th className="px-4 py-2.5">Current Assignment</th>
              <th className="px-4 py-2.5">Status</th>
              <th className="px-4 py-2.5 text-right">Action</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-border-subtle">
            {workers.map((w) => {
              const isVerified = w.skills?.some((s: any) => s.verified);
              return (
                <tr key={w.id} className="hover:bg-bg-hover/60 transition-colors">
                  <td className="px-4 py-2.5">
                    <div className="font-medium text-text-primary">{w.full_name}</div>
                    <div className="font-mono text-[10px] text-text-muted">{w.worker_code} · {w.designation}</div>
                  </td>
                  <td className="px-4 py-2.5">
                    <div className="flex items-center gap-1.5">
                      <span className="text-text-primary">{w.primary_skill}</span>
                      {isVerified && <CheckCircle2 className="h-3 w-3 text-emerald-700" />}
                    </div>
                  </td>
                  <td className="px-4 py-2.5 font-mono text-text-secondary">{w.experience_years}y</td>
                  <td className="px-4 py-2.5 font-mono text-text-primary">{formatINR(w.daily_wage)}</td>
                  <td className="px-4 py-2.5 text-text-secondary">{w.location_zone}</td>
                  <td className="px-4 py-2.5">
                    {w.current_site_name ? (
                      <div>
                        <div className="text-text-primary truncate max-w-[180px]">{w.current_site_name}</div>
                        <div className="text-[10px] text-text-muted truncate max-w-[180px]">{w.current_project_name}</div>
                      </div>
                    ) : (
                      <span className="text-emerald-700 text-[11px]">Unassigned (Bench)</span>
                    )}
                  </td>
                  <td className="px-4 py-2.5"><Badge tone={w.availability_status}>{w.availability_status}</Badge></td>
                  <td className="px-4 py-2.5 text-right">
                    <Button size="sm" variant="ghost" onClick={() => openProfile(w.id)}>
                      Profile
                    </Button>
                  </td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </Card>

      {/* Worker Profile Modal */}
      <Modal
        open={!!selected}
        onClose={() => setSelected(null)}
        title={selected ? `${selected.worker.worker_code} — ${selected.worker.full_name}` : ""}
        maxWidth="max-w-2xl"
      >
        {selected && (
          <div className="space-y-4">
            <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
              <div className="rounded border border-border-subtle bg-bg-canvas p-2.5">
                <div className="text-[10px] text-text-muted">Status</div>
                <Badge tone={selected.worker.availability_status} className="mt-1">{selected.worker.availability_status}</Badge>
              </div>
              <div className="rounded border border-border-subtle bg-bg-canvas p-2.5">
                <div className="text-[10px] text-text-muted">Daily Wage</div>
                <div className="mt-1 font-mono text-xs text-text-primary">{formatINR(selected.worker.daily_wage)}</div>
              </div>
              <div className="rounded border border-border-subtle bg-bg-canvas p-2.5">
                <div className="text-[10px] text-text-muted">Attendance %</div>
                <div className="mt-1 font-mono text-xs text-emerald-700">{selected.attendance_summary.attendance_pct}%</div>
              </div>
              <div className="rounded border border-border-subtle bg-bg-canvas p-2.5">
                <div className="text-[10px] text-text-muted">Recent Wages</div>
                <div className="mt-1 font-mono text-xs text-text-primary">{formatINR(selected.attendance_summary.recent_wages_earned)}</div>
              </div>
            </div>

            <div>
              <h4 className="mb-2 text-xs font-semibold text-text-primary">Skills & Verification</h4>
              <div className="flex flex-wrap gap-2">
                {selected.worker.skills.map((sk: any) => (
                  <div key={sk.skill_id} className="flex items-center gap-2 rounded border border-border-subtle bg-bg-canvas px-2.5 py-1.5 text-xs">
                    <span className="font-medium text-text-primary">{sk.skill_name}</span>
                    <span className="font-mono text-[10px] text-text-muted">{sk.proficiency_level} ({sk.proficiency_score})</span>
                    {sk.verified ? (
                      <Badge tone="ACTIVE">Verified</Badge>
                    ) : hasPermission("workforce:write") ? (
                      <button
                        onClick={() => verifySkill(selected.worker.id, sk.skill_id)}
                        className="inline-flex items-center gap-1 rounded bg-orange-50 px-1.5 py-0.5 text-[10px] text-orange-700 border border-orange-200 hover:bg-orange-100 dark:bg-orange-500/15 dark:text-orange-300 dark:border-orange-500/30"
                      >
                        <UserCheck className="h-3 w-3" /> Verify
                      </button>
                    ) : (
                      <Badge tone="PENDING">Unverified</Badge>
                    )}
                  </div>
                ))}
              </div>
            </div>

            <div>
              <h4 className="mb-2 text-xs font-semibold text-text-primary">Recent Attendance History</h4>
              <div className="max-h-48 overflow-y-auto rounded border border-border-subtle">
                <table className="w-full text-left text-[11px]">
                  <thead className="bg-bg-elevated text-[10px] text-text-muted">
                    <tr>
                      <th className="px-3 py-1.5">Date</th>
                      <th className="px-3 py-1.5">Site</th>
                      <th className="px-3 py-1.5">Status</th>
                      <th className="px-3 py-1.5 text-right">Wage Earned</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-border-subtle">
                    {selected.attendance_history.map((a: any) => (
                      <tr key={a.id}>
                        <td className="px-3 py-1.5 font-mono">{formatDate(a.date)}</td>
                        <td className="px-3 py-1.5">{a.site_name}</td>
                        <td className="px-3 py-1.5"><Badge tone={a.status}>{a.status}</Badge></td>
                        <td className="px-3 py-1.5 text-right font-mono">{formatINR(a.wage_earned)}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
          </div>
        )}
      </Modal>

      {/* Register Worker Modal */}
      <Modal open={openAdd} onClose={() => setOpenAdd(false)} title="Register New Worker">
        <form onSubmit={handleRegister} className="space-y-3">
          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="mb-1 block text-[11px] text-text-muted">Worker Code</label>
              <Input required placeholder="WRK-101" value={form.worker_code} onChange={(e) => setForm({ ...form, worker_code: e.target.value })} />
            </div>
            <div>
              <label className="mb-1 block text-[11px] text-text-muted">Full Name</label>
              <Input required value={form.full_name} onChange={(e) => setForm({ ...form, full_name: e.target.value })} />
            </div>
          </div>
          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="mb-1 block text-[11px] text-text-muted">Phone</label>
              <Input required placeholder="+91 98..." value={form.phone} onChange={(e) => setForm({ ...form, phone: e.target.value })} />
            </div>
            <div>
              <label className="mb-1 block text-[11px] text-text-muted">Primary Skill</label>
              <Select value={form.primary_skill_id} onChange={(e) => setForm({ ...form, primary_skill_id: e.target.value })}>
                {meta.skills.map((s) => (
                  <option key={s.id} value={s.id}>{s.name}</option>
                ))}
              </Select>
            </div>
          </div>
          <div className="grid grid-cols-3 gap-3">
            <div>
              <label className="mb-1 block text-[11px] text-text-muted">Designation</label>
              <Input required value={form.designation} onChange={(e) => setForm({ ...form, designation: e.target.value })} />
            </div>
            <div>
              <label className="mb-1 block text-[11px] text-text-muted">Experience (yrs)</label>
              <Input type="number" step="0.5" value={form.experience_years} onChange={(e) => setForm({ ...form, experience_years: e.target.value })} />
            </div>
            <div>
              <label className="mb-1 block text-[11px] text-text-muted">Daily Wage (INR)</label>
              <Input type="number" value={form.daily_wage} onChange={(e) => setForm({ ...form, daily_wage: e.target.value })} />
            </div>
          </div>
          <div className="flex justify-end gap-2 pt-2">
            <Button type="button" variant="secondary" onClick={() => setOpenAdd(false)}>Cancel</Button>
            <Button type="submit">Register Worker</Button>
          </div>
        </form>
      </Modal>
    </div>
  );
}
