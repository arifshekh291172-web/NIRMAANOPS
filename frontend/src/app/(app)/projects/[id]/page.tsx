"use client";

import React, { useCallback, useEffect, useState } from "react";
import { useParams } from "next/navigation";
import Link from "next/link";
import { ArrowLeft, AlertTriangle, CheckCircle2, Flag } from "lucide-react";
import { toast } from "sonner";
import { apiFetch } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { formatDate, formatINR } from "@/lib/utils";
import { Badge, Card, CardHeader, PageHeader, Skeleton, StatCard } from "@/components/ui/primitives";

export default function ProjectDetailPage() {
  const { id } = useParams<{ id: string }>();
  const { hasPermission } = useAuth();
  const [data, setData] = useState<any | null>(null);

  const load = useCallback(() => {
    if (!id) return;
    apiFetch(`/projects/${id}`).then(setData).catch((e) => toast.error(e.message));
  }, [id]);

  useEffect(() => {
    load();
  }, [load]);

  const updateTaskPct = async (taskId: string, pct: number) => {
    try {
      const res = await apiFetch(`/tasks/${taskId}`, {
        method: "PATCH",
        body: JSON.stringify({ completion_pct: pct }),
      });
      toast.success(`Task updated · Project weighted completion now ${res.project_completion_pct}%`);
      load();
    } catch (e: any) {
      toast.error(e.message);
    }
  };

  if (!data) {
    return (
      <div className="space-y-4">
        <Skeleton className="h-10 w-64" />
        <Skeleton className="h-32" />
        <Skeleton className="h-96" />
      </div>
    );
  }

  const { project: p, schedule_health: sh, financials: fin, risk, phases, milestones, sites, assigned_workforce } = data;

  // Compute Gantt bounds across all tasks
  const allTasks = phases.flatMap((ph: any) => ph.tasks);
  const starts = allTasks.map((t: any) => new Date(t.planned_start).getTime());
  const ends = allTasks.map((t: any) => new Date(t.planned_end).getTime());
  const minTs = starts.length ? Math.min(...starts) : Date.now();
  const maxTs = ends.length ? Math.max(...ends) : Date.now() + 86400000;
  const spanMs = Math.max(maxTs - minTs, 86400000);
  const todayPct = Math.min(100, Math.max(0, ((Date.now() - minTs) / spanMs) * 100));

  return (
    <div>
      <Link href="/projects" className="mb-3 inline-flex items-center gap-1 text-xs text-text-secondary hover:text-accent">
        <ArrowLeft className="h-3.5 w-3.5" /> Back to Projects
      </Link>

      <PageHeader
        title={`${p.code} · ${p.name}`}
        subtitle={`${p.client_name} · ${p.location} · ${formatDate(p.start_date)} → ${formatDate(p.expected_completion_date)}`}
        badge={
          <div className="flex gap-1.5">
            <Badge tone={p.status}>{p.status}</Badge>
            {risk && <Badge tone={risk.risk_level}>Risk {risk.risk_score}/100</Badge>}
          </div>
        }
      />

      <div className="grid grid-cols-2 gap-3 lg:grid-cols-5">
        <StatCard label="Weighted Progress" value={`${sh.weighted_completion_pct}%`} meta={`Planned curve: ${sh.planned_completion_pct}%`} accent="emerald" />
        <StatCard label="Schedule Variance" value={`${sh.schedule_variance_pct > 0 ? "+" : ""}${sh.schedule_variance_pct} pp`} meta={`${sh.delayed_tasks_count} delayed task(s)`} accent={sh.schedule_variance_pct < -5 ? "red" : "emerald"} />
        <StatCard label="Assigned Crew" value={assigned_workforce.length} meta={`Across ${sites.length} site(s)`} accent="sky" />
        {fin && (
          <>
            <StatCard label="Budget Utilization" value={`${fin.budget_utilization_pct}%`} meta={`${formatINR(fin.actual_expenses, true)} / ${formatINR(fin.approved_budget, true)}`} accent={fin.budget_utilization_pct > 85 ? "red" : "amber"} />
            <StatCard label="CPI (Earned Value)" value={fin.cost_performance_index} meta={`Remaining ${formatINR(fin.remaining_budget, true)}`} accent={fin.cost_performance_index < 0.9 ? "red" : "emerald"} />
          </>
        )}
      </div>

      {/* Risk Drivers Alert Strip */}
      {risk && risk.drivers.length > 0 && (
        <div className="mt-4 rounded-lg border border-border-subtle bg-bg-surface p-3.5">
          <div className="flex items-center gap-2 text-xs font-semibold text-text-primary">
            <AlertTriangle className="h-3.5 w-3.5 text-amber-600" /> Explainable Risk Drivers ({risk.risk_level})
          </div>
          <div className="mt-2 flex flex-wrap gap-2">
            {risk.drivers.map((d: string, i: number) => (
              <span key={i} className="rounded border border-border-strong bg-bg-canvas px-2 py-1 text-[11px] text-text-secondary">
                {d}
              </span>
            ))}
          </div>
        </div>
      )}

      {/* Construction Progress Tracker — Gantt Timeline */}
      <Card className="mt-4">
        <CardHeader
          title="Weighted WBS Schedule & Gantt Timeline"
          subtitle="Adjust task completion to recalculate weighted project progress live. Vertical orange marker indicates today."
        />
        <div className="overflow-x-auto p-4 space-y-4">
          {phases.map((ph: any) => (
            <div key={ph.id}>
              <div className="mb-2 flex items-center justify-between text-xs">
                <span className="font-semibold text-text-primary">
                  Phase {ph.sequence_order}: {ph.name}
                </span>
                <span className="font-mono text-[11px] text-text-muted">
                  Weight {ph.weight}% · {ph.status}
                </span>
              </div>
              <div className="space-y-2">
                {ph.tasks.map((t: any) => {
                  const left = ((new Date(t.planned_start).getTime() - minTs) / spanMs) * 100;
                  const width = Math.max(4, ((new Date(t.planned_end).getTime() - new Date(t.planned_start).getTime()) / spanMs) * 100);
                  const barColor =
                    t.status === "COMPLETED" ? "bg-emerald-500/80" : t.status === "DELAYED" ? "bg-red-500/85" : t.is_critical_path ? "bg-accent/85" : "bg-sky-500/75";
                  return (
                    <div key={t.id} className="grid grid-cols-12 items-center gap-3 rounded border border-border-subtle bg-bg-canvas px-3 py-2">
                      <div className="col-span-12 md:col-span-4 min-w-0">
                        <div className="flex items-center gap-1.5">
                          <span className="font-mono text-[10px] text-accent">{t.code}</span>
                          <span className="truncate text-xs font-medium text-text-primary">{t.title}</span>
                          {t.is_critical_path && (
                            <span className="rounded bg-red-50 px-1 text-[9px] font-mono text-red-700 border border-red-200 dark:bg-red-500/15 dark:text-red-400 dark:border-red-500/30">CP</span>
                          )}
                        </div>
                        <div className="mt-0.5 text-[10px] text-text-muted">
                          {t.required_skill} · Crew {t.assigned_workforce_count}/{t.required_workforce_count} · w={t.weight}
                        </div>
                      </div>

                      <div className="col-span-12 md:col-span-5">
                        <div className="relative h-5 rounded bg-slate-200/80 dark:bg-slate-700/60">
                          <div className="absolute inset-y-0 w-px bg-accent/70 z-10" style={{ left: `${todayPct}%` }} />
                          <div
                            className={`absolute top-1 h-3 rounded-xs ${barColor}`}
                            style={{ left: `${left}%`, width: `${width}%` }}
                            title={`${t.planned_start} → ${t.planned_end}`}
                          />
                        </div>
                        <div className="mt-0.5 flex justify-between font-mono text-[9px] text-text-muted">
                          <span>{formatDate(t.planned_start)}</span>
                          <span>{formatDate(t.planned_end)}</span>
                        </div>
                      </div>

                      <div className="col-span-12 md:col-span-3 flex items-center justify-end gap-2">
                        {hasPermission("sites:progress") ? (
                          <input
                            type="range"
                            min={0}
                            max={100}
                            step={5}
                            value={t.completion_pct}
                            onChange={(e) => updateTaskPct(t.id, Number(e.target.value))}
                            className="w-20 accent-accent"
                          />
                        ) : null}
                        <span className="w-10 text-right font-mono text-xs text-text-primary">{t.completion_pct}%</span>
                        <Badge tone={t.status}>{t.status}</Badge>
                      </div>
                    </div>
                  );
                })}
              </div>
            </div>
          ))}
        </div>
      </Card>

      {/* Milestones & Sites */}
      <div className="mt-4 grid grid-cols-1 gap-4 lg:grid-cols-2">
        <Card>
          <CardHeader title="Milestones" subtitle="Critical handover checkpoints" />
          <div className="divide-y divide-border-subtle">
            {milestones.map((m: any) => (
              <div key={m.id} className="flex items-center justify-between px-4 py-3">
                <div className="flex items-center gap-2.5">
                  {m.status === "COMPLETED" ? (
                    <CheckCircle2 className="h-4 w-4 text-emerald-600" />
                  ) : (
                    <Flag className={`h-4 w-4 ${m.status === "OVERDUE" ? "text-red-600" : "text-accent"}`} />
                  )}
                  <div>
                    <div className="text-xs font-medium text-text-primary">{m.title}</div>
                    <div className="font-mono text-[10px] text-text-muted">Target: {formatDate(m.target_date)}</div>
                  </div>
                </div>
                <Badge tone={m.status}>{m.status}</Badge>
              </div>
            ))}
          </div>
        </Card>

        <Card>
          <CardHeader title="Project Sites" subtitle="Assigned workforce & safety" />
          <div className="divide-y divide-border-subtle">
            {sites.map((s: any) => (
              <div key={s.id} className="flex items-center justify-between px-4 py-3">
                <div>
                  <div className="text-xs font-medium text-text-primary">{s.name}</div>
                  <div className="text-[11px] text-text-muted">{s.location} · Zone {s.zone}</div>
                </div>
                <div className="text-right">
                  <div className="font-mono text-xs text-text-primary">{s.assigned_workers}/{s.target_workforce} crew</div>
                  <div className="text-[10px] text-text-muted">Safety issues: {s.safety_issues_count}</div>
                </div>
              </div>
            ))}
          </div>
        </Card>
      </div>
    </div>
  );
}
