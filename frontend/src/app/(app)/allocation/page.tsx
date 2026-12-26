"use client";

import React, { useCallback, useEffect, useState } from "react";
import { AlertTriangle, CheckCircle2, Info, Plus, Sliders } from "lucide-react";
import { toast } from "sonner";
import { apiFetch } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { formatDate, formatINR } from "@/lib/utils";
import { Badge, Button, Card, CardHeader, Input, Modal, PageHeader, Select } from "@/components/ui/primitives";

export default function AllocationPage() {
  const { hasPermission } = useAuth();
  const [requirements, setRequirements] = useState<any[]>([]);
  const [selectedReqId, setSelectedReqId] = useState("");
  const [recData, setRecData] = useState<any | null>(null);
  const [selectedWorkers, setSelectedWorkers] = useState<string[]>([]);
  const [weights, setWeights] = useState({
    skill_match: 35,
    availability: 25,
    experience: 15,
    cost_efficiency: 15,
    compatibility: 10,
  });
  const [loadingRec, setLoadingRec] = useState(false);
  const [openCreate, setOpenCreate] = useState(false);

  const [sites, setSites] = useState<any[]>([]);
  const [skills, setSkills] = useState<any[]>([]);
  const [shifts, setShifts] = useState<any[]>([]);
  const [reqForm, setReqForm] = useState({
    site_id: "",
    skill_id: "",
    shift_id: "",
    required_count: "5",
    min_experience_years: "2",
    start_date: new Date().toISOString().slice(0, 10),
    end_date: new Date(Date.now() + 14 * 86400000).toISOString().slice(0, 10),
    priority: "CRITICAL",
    notes: "",
  });

  const loadReqs = useCallback(async () => {
    const list = await apiFetch<any[]>("/allocation/requirements");
    setRequirements(list);
    if (!selectedReqId && list.length) {
      const open = list.find((r) => r.status !== "FULFILLED") || list[0];
      setSelectedReqId(open.id);
    }
  }, [selectedReqId]);

  useEffect(() => {
    loadReqs().catch((e) => toast.error(e.message));
    Promise.all([
      apiFetch<any[]>("/sites"),
      apiFetch<{ skills: any[]; shifts: any[] }>("/meta/skills-shifts"),
    ]).then(([st, meta]) => {
      setSites(st);
      setSkills(meta.skills);
      setShifts(meta.shifts);
      setReqForm((f) => ({
        ...f,
        site_id: st.find((x) => x.code === "SITE-B")?.id || st[0]?.id || "",
        skill_id: meta.skills.find((x) => x.code === "ELEC")?.id || meta.skills[0]?.id || "",
        shift_id: meta.shifts[0]?.id || "",
      }));
    }).catch(() => {});
  }, [loadReqs]);

  const runEngine = useCallback(async (reqId: string) => {
    if (!reqId) return;
    setLoadingRec(true);
    setSelectedWorkers([]);
    try {
      const res = await apiFetch("/allocation/recommend", {
        method: "POST",
        body: JSON.stringify({
          requirement_id: reqId,
          weights: {
            skill_match: weights.skill_match / 100,
            availability: weights.availability / 100,
            experience: weights.experience / 100,
            cost_efficiency: weights.cost_efficiency / 100,
            compatibility: weights.compatibility / 100,
          },
          limit: 15,
          include_assigned: true,
        }),
      });
      setRecData(res);
      // Pre-select top non-blocked candidates up to open_count
      const pre = res.candidates.filter((c: any) => !c.blocked).slice(0, res.open_count).map((c: any) => c.worker_id);
      setSelectedWorkers(pre);
    } catch (e: any) {
      toast.error(e.message);
    } finally {
      setLoadingRec(false);
    }
  }, [weights]);

  useEffect(() => {
    if (selectedReqId) runEngine(selectedReqId);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [selectedReqId]);

  const createReq = async (e: React.FormEvent) => {
    e.preventDefault();
    const site = sites.find((s) => s.id === reqForm.site_id);
    if (!site) return;
    try {
      const created = await apiFetch<{ id: string }>("/allocation/requirements", {
        method: "POST",
        body: JSON.stringify({
          ...reqForm,
          project_id: site.project_id,
          required_count: Number(reqForm.required_count),
          min_experience_years: Number(reqForm.min_experience_years),
        }),
      });
      toast.success("Workforce requirement created");
      setOpenCreate(false);
      await loadReqs();
      setSelectedReqId(created.id);
    } catch (err: any) {
      toast.error(err.message);
    }
  };

  const approveSelection = async (submitOnly = false) => {
    if (!recData || !selectedWorkers.length) return;
    try {
      const res = await apiFetch("/allocation/approve", {
        method: "POST",
        body: JSON.stringify({
          requirement_id: recData.requirement_id,
          worker_ids: selectedWorkers,
          allow_transfer: true,
          submit_for_approval_only: submitOnly,
        }),
      });
      if (res.mode === "executed") {
        toast.success(`Allocated ${res.allocated.length} worker(s) · Est. labor cost ${formatINR(res.estimated_labor_cost)}`);
      } else {
        toast.success(`Submitted request ${res.request_code} to Approvals Center`);
      }
      await loadReqs();
      runEngine(recData.requirement_id);
    } catch (err: any) {
      toast.error(err.message);
    }
  };

  const toggleWorker = (id: string) => {
    setSelectedWorkers((prev) => (prev.includes(id) ? prev.filter((x) => x !== id) : [...prev, id]));
  };

  const selectedCost = recData
    ? recData.candidates
        .filter((c: any) => selectedWorkers.includes(c.worker_id))
        .reduce((acc: number, c: any) => acc + c.estimated_total_cost, 0)
    : 0;

  return (
    <div>
      <PageHeader
        title="Crew Allocation"
        subtitle="Match open site requests with available or reassignable workers, with shift conflict and budget checks."
        actions={
          hasPermission("allocation:write") && (
            <Button size="sm" onClick={() => setOpenCreate(true)}>
              <Plus className="h-3.5 w-3.5" /> New Request
            </Button>
          )
        }
      />

      <div className="grid grid-cols-1 gap-4 lg:grid-cols-12">
        {/* Left: Requirements + Weight Sliders */}
        <div className="space-y-4 lg:col-span-4">
          <Card>
            <CardHeader title="Workforce Requirements" subtitle="Select a requirement to rank candidates" />
            <div className="divide-y divide-border-subtle max-h-80 overflow-y-auto">
              {requirements.map((r) => (
                <button
                  key={r.id}
                  onClick={() => setSelectedReqId(r.id)}
                  className={`block w-full px-4 py-3 text-left transition-colors hover:bg-bg-hover ${
                    selectedReqId === r.id ? "bg-orange-50/80 dark:bg-orange-500/15 border-l-2 border-l-accent" : ""
                  }`}
                >
                  <div className="flex items-center justify-between gap-2">
                    <span className="text-xs font-semibold text-text-primary">
                      {r.required_count}× {r.skill_name}
                    </span>
                    <Badge tone={r.status}>{r.status}</Badge>
                  </div>
                  <div className="mt-0.5 text-[11px] text-text-secondary">{r.site_name}</div>
                  <div className="mt-1 flex justify-between font-mono text-[10px] text-text-muted">
                    <span>Filled {r.filled_count}/{r.required_count}</span>
                    <span>{formatDate(r.start_date)} → {formatDate(r.end_date)}</span>
                  </div>
                </button>
              ))}
            </div>
          </Card>

          <Card>
            <CardHeader
              title="Configurable Scoring Weights"
              subtitle="Normalized automatically on run"
              action={<Sliders className="h-3.5 w-3.5 text-accent" />}
            />
            <div className="space-y-2.5 p-4">
              {([
                ["skill_match", "Skill Match"],
                ["availability", "Availability"],
                ["experience", "Experience"],
                ["cost_efficiency", "Cost Efficiency"],
                ["compatibility", "Site Compatibility"],
              ] as const).map(([key, label]) => (
                <div key={key}>
                  <div className="flex justify-between text-[11px]">
                    <span className="text-text-secondary">{label}</span>
                    <span className="font-mono text-text-primary">{weights[key]}%</span>
                  </div>
                  <input
                    type="range"
                    min={0}
                    max={60}
                    value={weights[key]}
                    onChange={(e) => setWeights({ ...weights, [key]: Number(e.target.value) })}
                    className="w-full accent-accent"
                  />
                </div>
              ))}
              <Button
                className="mt-2 w-full"
                variant="secondary"
                size="sm"
                onClick={() => runEngine(selectedReqId)}
                disabled={!selectedReqId || loadingRec}
              >
                {loadingRec ? "Scoring…" : "Recalculate"}
              </Button>
            </div>
          </Card>
        </div>

        {/* Right: Ranked Explainable Recommendations */}
        <div className="lg:col-span-8 space-y-4">
          {recData && (
            <>
              <Card className="p-4">
                <div className="flex flex-wrap items-center justify-between gap-3">
                  <div>
                    <div className="text-sm font-semibold text-text-primary">
                      {recData.open_count} Open {recData.skill_name} Slot(s) · {recData.site_name}
                    </div>
                    <p className="text-[11px] text-text-secondary">
                      {recData.project_name} · {recData.shift_name} · {recData.duration_days} days
                    </p>
                  </div>
                  <div className="flex gap-4 text-right font-mono text-xs">
                    <div>
                      <div className="text-[10px] text-text-muted">Project Remaining Budget</div>
                      <div className="text-emerald-700">{formatINR(recData.project_remaining_budget, true)}</div>
                    </div>
                    <div>
                      <div className="text-[10px] text-text-muted">Selected ({selectedWorkers.length}) Est. Cost</div>
                      <div className={selectedCost > recData.project_remaining_budget ? "text-red-600" : "text-accent"}>
                        {formatINR(selectedCost, true)}
                      </div>
                    </div>
                  </div>
                </div>

                <div className="mt-3 flex items-start gap-2 rounded border border-border-strong bg-bg-canvas px-3 py-2 text-[11px] text-text-secondary">
                  <Info className="mt-0.5 h-3.5 w-3.5 shrink-0 text-accent" />
                  <span>{recData.disclaimer}</span>
                </div>

                {hasPermission("allocation:write") && recData.open_count > 0 && (
                  <div className="mt-3 flex flex-wrap items-center justify-end gap-2">
                    <Button variant="secondary" size="sm" onClick={() => approveSelection(true)} disabled={!selectedWorkers.length}>
                      Submit to Approval Queue
                    </Button>
                    {hasPermission("allocation:approve") && (
                      <Button size="sm" onClick={() => approveSelection(false)} disabled={!selectedWorkers.length}>
                        <CheckCircle2 className="h-3.5 w-3.5" /> Approve & Allocate ({selectedWorkers.length})
                      </Button>
                    )}
                  </div>
                )}
              </Card>

              <div className="space-y-2.5">
                {recData.candidates.map((c: any, idx: number) => {
                  const checked = selectedWorkers.includes(c.worker_id);
                  return (
                    <div
                      key={c.worker_id}
                      onClick={() => !c.blocked && toggleWorker(c.worker_id)}
                      className={`rounded-lg border p-3.5 transition-colors ${
                        c.blocked
                          ? "cursor-not-allowed border-border-subtle bg-slate-200/80 dark:bg-slate-700/60/60 opacity-60"
                          : checked
                          ? "cursor-pointer border-accent bg-orange-50/70 dark:bg-orange-500/15"
                          : "cursor-pointer border-border-subtle bg-white hover:border-border-strong dark:bg-bg-surface"
                      }`}
                    >
                      <div className="flex flex-wrap items-start justify-between gap-3">
                        <div className="flex items-start gap-3">
                          <input
                            type="checkbox"
                            checked={checked}
                            disabled={c.blocked}
                            onChange={() => {}}
                            className="mt-1 accent-accent"
                          />
                          <div>
                            <div className="flex flex-wrap items-center gap-2">
                              <span className="font-mono text-[10px] text-text-muted">#{idx + 1}</span>
                              <span className="text-sm font-semibold text-text-primary">{c.full_name}</span>
                              <span className="font-mono text-[10px] text-text-muted">{c.worker_code}</span>
                              <Badge tone={c.availability_status}>{c.availability_status}</Badge>
                              {c.requires_transfer && <Badge tone="WARNING">Transfer</Badge>}
                            </div>
                            <p className="mt-1 text-[11px] text-text-secondary">{c.explanation}</p>
                          </div>
                        </div>

                        <div className="text-right font-mono">
                          <div className="text-lg font-semibold text-accent">{c.total_score}</div>
                          <div className="text-[10px] text-text-muted">Match Score</div>
                        </div>
                      </div>

                      {/* Explainable Score Bars */}
                      <div className="mt-3 grid grid-cols-5 gap-2 text-[10px]">
                        {Object.entries(c.score_breakdown).map(([k, v]: [string, any]) => (
                          <div key={k}>
                            <div className="flex justify-between text-text-muted">
                              <span className="capitalize truncate">{k.replace("_", " ")}</span>
                              <span className="font-mono text-text-primary">{v}%</span>
                            </div>
                            <div className="mt-0.5 h-1 rounded-full bg-slate-200/80 dark:bg-slate-700/60 overflow-hidden">
                              <div className="h-full bg-emerald-500/80" style={{ width: `${v}%` }} />
                            </div>
                          </div>
                        ))}
                      </div>

                      {c.conflicts.length > 0 && (
                        <div className="mt-2.5 flex flex-wrap gap-1.5">
                          {c.conflicts.map((cf: any, ci: number) => (
                            <span key={ci} className="inline-flex items-center gap-1 rounded border border-amber-200 bg-amber-50 px-2 py-0.5 text-[10px] text-amber-800 dark:border-amber-500/30 dark:bg-amber-500/15 dark:text-amber-300">
                              <AlertTriangle className="h-3 w-3" /> {cf.message}
                            </span>
                          ))}
                        </div>
                      )}
                    </div>
                  );
                })}
              </div>
            </>
          )}
        </div>
      </div>

      <Modal open={openCreate} onClose={() => setOpenCreate(false)} title="Create Workforce Requirement">
        <form onSubmit={createReq} className="space-y-3">
          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="mb-1 block text-[11px] text-text-muted">Target Site</label>
              <Select value={reqForm.site_id} onChange={(e) => setReqForm({ ...reqForm, site_id: e.target.value })}>
                {sites.map((s) => (
                  <option key={s.id} value={s.id}>{s.name}</option>
                ))}
              </Select>
            </div>
            <div>
              <label className="mb-1 block text-[11px] text-text-muted">Required Skill</label>
              <Select value={reqForm.skill_id} onChange={(e) => setReqForm({ ...reqForm, skill_id: e.target.value })}>
                {skills.map((s) => (
                  <option key={s.id} value={s.id}>{s.name}</option>
                ))}
              </Select>
            </div>
          </div>
          <div className="grid grid-cols-3 gap-3">
            <div>
              <label className="mb-1 block text-[11px] text-text-muted">Headcount</label>
              <Input type="number" min={1} value={reqForm.required_count} onChange={(e) => setReqForm({ ...reqForm, required_count: e.target.value })} />
            </div>
            <div>
              <label className="mb-1 block text-[11px] text-text-muted">Min Exp (yrs)</label>
              <Input type="number" step="0.5" value={reqForm.min_experience_years} onChange={(e) => setReqForm({ ...reqForm, min_experience_years: e.target.value })} />
            </div>
            <div>
              <label className="mb-1 block text-[11px] text-text-muted">Shift</label>
              <Select value={reqForm.shift_id} onChange={(e) => setReqForm({ ...reqForm, shift_id: e.target.value })}>
                {shifts.map((s) => (
                  <option key={s.id} value={s.id}>{s.name}</option>
                ))}
              </Select>
            </div>
          </div>
          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="mb-1 block text-[11px] text-text-muted">Start Date</label>
              <Input type="date" value={reqForm.start_date} onChange={(e) => setReqForm({ ...reqForm, start_date: e.target.value })} />
            </div>
            <div>
              <label className="mb-1 block text-[11px] text-text-muted">End Date</label>
              <Input type="date" value={reqForm.end_date} onChange={(e) => setReqForm({ ...reqForm, end_date: e.target.value })} />
            </div>
          </div>
          <div>
            <label className="mb-1 block text-[11px] text-text-muted">Operational Notes</label>
            <Input placeholder="e.g., HT/LT panel wiring crew" value={reqForm.notes} onChange={(e) => setReqForm({ ...reqForm, notes: e.target.value })} />
          </div>
          <div className="flex justify-end gap-2 pt-2">
            <Button type="button" variant="secondary" onClick={() => setOpenCreate(false)}>Cancel</Button>
            <Button type="submit">Create & Rank Candidates</Button>
          </div>
        </form>
      </Modal>
    </div>
  );
}
