"use client";

import React, { useCallback, useEffect, useState } from "react";
import { FlaskConical, Play, Send, ShieldCheck, Zap } from "lucide-react";
import { toast } from "sonner";
import { apiFetch } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { formatDateTime, formatINR } from "@/lib/utils";
import { Badge, Button, Card, CardHeader, Input, PageHeader, Select } from "@/components/ui/primitives";

export default function SimulationsPage() {
  const { hasPermission } = useAuth();
  const [sites, setSites] = useState<any[]>([]);
  const [projects, setProjects] = useState<any[]>([]);
  const [skills, setSkills] = useState<any[]>([]);
  const [history, setHistory] = useState<any[]>([]);
  const [catalog, setCatalog] = useState<any[]>([]);
  const [events, setEvents] = useState<any[]>([]);

  const [scenarioType, setScenarioType] = useState("WORKER_TRANSFER");
  const [simName, setSimName] = useState("Transfer 5 workers from Site A to Site B");
  const [fromSite, setFromSite] = useState("");
  const [toSite, setToSite] = useState("");
  const [skillId, setSkillId] = useState("");
  const [workerCount, setWorkerCount] = useState("5");
  const [durationDays, setDurationDays] = useState("14");
  const [projectId, setProjectId] = useState("");
  const [pricePct, setPricePct] = useState("10");
  const [daysEarlier, setDaysEarlier] = useState("7");
  const [cutPct, setCutPct] = useState("10");
  const [latestSim, setLatestSim] = useState<any | null>(null);
  const [runningSim, setRunningSim] = useState(false);

  const [latestEvent, setLatestEvent] = useState<any | null>(null);
  const [injecting, setInjecting] = useState<string | null>(null);

  const load = useCallback(() => {
    Promise.all([
      apiFetch<any[]>("/sites"),
      apiFetch<any[]>("/projects"),
      apiFetch<{ skills: any[] }>("/meta/skills-shifts"),
      apiFetch<any[]>("/simulations/history"),
      apiFetch<any[]>("/events/catalog"),
      apiFetch<any[]>("/events"),
    ]).then(([st, pr, meta, hist, cat, evts]) => {
      setSites(st);
      setProjects(pr);
      setSkills(meta.skills);
      setHistory(hist);
      setCatalog(cat);
      setEvents(evts);
      setFromSite((v) => v || st.find((x) => x.code === "SITE-A")?.id || st[0]?.id || "");
      setToSite((v) => v || st.find((x) => x.code === "SITE-B")?.id || st[1]?.id || "");
      setProjectId((v) => v || pr[0]?.id || "");
      if (hist.length && !latestSim) setLatestSim(hist[0]);
    }).catch((e) => toast.error(e.message));
  }, [latestSim]);

  useEffect(() => {
    load();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const runSim = async (e: React.FormEvent) => {
    e.preventDefault();
    setRunningSim(true);
    let parameters: any = {};
    if (scenarioType === "WORKER_TRANSFER") {
      parameters = {
        from_site_id: fromSite,
        to_site_id: toSite,
        skill_id: skillId || undefined,
        worker_count: Number(workerCount),
        duration_days: Number(durationDays),
      };
    } else if (scenarioType === "MATERIAL_PRICE_CHANGE") {
      parameters = { project_id: projectId || undefined, price_change_pct: Number(pricePct) };
    } else if (scenarioType === "DEADLINE_ADVANCE") {
      parameters = { project_id: projectId, days_earlier: Number(daysEarlier) };
    } else if (scenarioType === "BUDGET_CUT") {
      parameters = { project_id: projectId, budget_cut_pct: Number(cutPct) };
    }
    try {
      const res = await apiFetch("/simulations/run", {
        method: "POST",
        body: JSON.stringify({ name: simName, scenario_type: scenarioType, parameters }),
      });
      setLatestSim(res);
      toast.success("Isolated What-If simulation complete (live data untouched)");
      load();
    } catch (err: any) {
      toast.error(err.message);
    } finally {
      setRunningSim(false);
    }
  };

  const submitSimForApproval = async (sim: any) => {
    try {
      const res = await apiFetch("/approvals", {
        method: "POST",
        body: JSON.stringify({
          request_type: sim.scenario_type === "WORKER_TRANSFER" ? "WORKFORCE_TRANSFER" : sim.scenario_type === "DEADLINE_ADVANCE" ? "SCHEDULE_CHANGE" : "BUDGET_INCREASE",
          title: `Execute Simulated Plan: ${sim.name}`,
          description: sim.recommendation,
          financial_impact: Math.abs(sim.financial_impact || 0),
          operational_impact: sim.deltas || {},
          supporting_explanation: `Validated via isolated What-If Simulation (${sim.confidence_level} confidence).`,
          execution_payload: sim.parameters || {},
        }),
      });
      toast.success(`Submitted ${res.request_code} for management approval`);
    } catch (err: any) {
      toast.error(err.message);
    }
  };

  const injectScenario = async (eventType: string) => {
    setInjecting(eventType);
    try {
      const res = await apiFetch("/events/inject", {
        method: "POST",
        body: JSON.stringify({
          event_type: eventType,
          project_id: projectId || undefined,
          site_id: toSite || undefined,
          parameters: {},
        }),
      });
      setLatestEvent(res);
      toast.warning(`Injected [SIMULATED] event: ${res.title}`);
      load();
    } catch (err: any) {
      toast.error(err.message);
    } finally {
      setInjecting(null);
    }
  };

  return (
    <div>
      <PageHeader
        title="What-If Simulations & Dynamic Event Engine"
        subtitle="Sandboxed decision testing (never modifies live tables) + 10 judge-ready operational event injectors with before/after telemetry."
        badge={<Badge tone="ACTIVE"><ShieldCheck className="h-3 w-3" /> Isolated Sandbox</Badge>}
      />

      {/* Section 1: What-If Simulation Engine */}
      <div className="grid grid-cols-1 gap-4 lg:grid-cols-12">
        <Card className="lg:col-span-5">
          <CardHeader title="What-If Scenario Builder" subtitle="Compare Original vs Proposed before acting" action={<FlaskConical className="h-4 w-4 text-accent" />} />
          <form onSubmit={runSim} className="space-y-3 p-4">
            <div>
              <label className="mb-1 block text-[11px] text-text-muted">Scenario Type</label>
              <Select
                value={scenarioType}
                onChange={(e) => {
                  const v = e.target.value;
                  setScenarioType(v);
                  if (v === "WORKER_TRANSFER") setSimName("Transfer 5 workers from Site A to Site B");
                  if (v === "MATERIAL_PRICE_CHANGE") setSimName("Material price increase +10%");
                  if (v === "DEADLINE_ADVANCE") setSimName("Advance project deadline by 7 days");
                  if (v === "BUDGET_CUT") setSimName("Unexpected 10% budget reduction");
                }}
              >
                <option value="WORKER_TRANSFER">Scenario A: Transfer Workers Between Sites</option>
                <option value="MATERIAL_PRICE_CHANGE">Scenario B: Material Price Change (+X%)</option>
                <option value="DEADLINE_ADVANCE">Scenario C: Advance Project Deadline</option>
                <option value="BUDGET_CUT">Scenario D: Budget Reduction Shock</option>
              </Select>
            </div>
            <div>
              <label className="mb-1 block text-[11px] text-text-muted">Scenario Label</label>
              <Input required value={simName} onChange={(e) => setSimName(e.target.value)} />
            </div>

            {scenarioType === "WORKER_TRANSFER" && (
              <>
                <div className="grid grid-cols-2 gap-3">
                  <div>
                    <label className="mb-1 block text-[11px] text-text-muted">From Site</label>
                    <Select value={fromSite} onChange={(e) => setFromSite(e.target.value)}>
                      {sites.map((s) => <option key={s.id} value={s.id}>{s.name}</option>)}
                    </Select>
                  </div>
                  <div>
                    <label className="mb-1 block text-[11px] text-text-muted">To Site</label>
                    <Select value={toSite} onChange={(e) => setToSite(e.target.value)}>
                      {sites.map((s) => <option key={s.id} value={s.id}>{s.name}</option>)}
                    </Select>
                  </div>
                </div>
                <div className="grid grid-cols-3 gap-2">
                  <div>
                    <label className="mb-1 block text-[11px] text-text-muted">Skill (opt)</label>
                    <Select value={skillId} onChange={(e) => setSkillId(e.target.value)}>
                      <option value="">Any</option>
                      {skills.map((s) => <option key={s.id} value={s.id}>{s.name}</option>)}
                    </Select>
                  </div>
                  <div>
                    <label className="mb-1 block text-[11px] text-text-muted">Count</label>
                    <Input type="number" min={1} max={30} value={workerCount} onChange={(e) => setWorkerCount(e.target.value)} />
                  </div>
                  <div>
                    <label className="mb-1 block text-[11px] text-text-muted">Days</label>
                    <Input type="number" min={1} max={90} value={durationDays} onChange={(e) => setDurationDays(e.target.value)} />
                  </div>
                </div>
              </>
            )}

            {scenarioType === "MATERIAL_PRICE_CHANGE" && (
              <div className="grid grid-cols-2 gap-3">
                <div>
                  <label className="mb-1 block text-[11px] text-text-muted">Project Scope</label>
                  <Select value={projectId} onChange={(e) => setProjectId(e.target.value)}>
                    <option value="">Entire Active Portfolio</option>
                    {projects.map((p) => <option key={p.id} value={p.id}>{p.code} · {p.name}</option>)}
                  </Select>
                </div>
                <div>
                  <label className="mb-1 block text-[11px] text-text-muted">Price Change (%)</label>
                  <Input type="number" value={pricePct} onChange={(e) => setPricePct(e.target.value)} />
                </div>
              </div>
            )}

            {scenarioType === "DEADLINE_ADVANCE" && (
              <div className="grid grid-cols-2 gap-3">
                <Select value={projectId} onChange={(e) => setProjectId(e.target.value)}>
                  {projects.map((p) => <option key={p.id} value={p.id}>{p.code} · {p.name}</option>)}
                </Select>
                <Input type="number" min={1} max={60} placeholder="Days earlier" value={daysEarlier} onChange={(e) => setDaysEarlier(e.target.value)} />
              </div>
            )}

            {scenarioType === "BUDGET_CUT" && (
              <div className="grid grid-cols-2 gap-3">
                <Select value={projectId} onChange={(e) => setProjectId(e.target.value)}>
                  {projects.map((p) => <option key={p.id} value={p.id}>{p.code} · {p.name}</option>)}
                </Select>
                <Input type="number" min={1} max={50} placeholder="Cut %" value={cutPct} onChange={(e) => setCutPct(e.target.value)} />
              </div>
            )}

            {hasPermission("simulations:run") && (
              <Button type="submit" className="w-full" disabled={runningSim}>
                <Play className="h-3.5 w-3.5" /> {runningSim ? "Simulating…" : "Run Isolated Simulation"}
              </Button>
            )}
          </form>
        </Card>

        <Card className="lg:col-span-7">
          <CardHeader
            title={latestSim ? `Result: ${latestSim.name}` : "Simulation Output"}
            subtitle="Read-only projection — live records remain unchanged until approved"
            action={
              latestSim && hasPermission("approvals:create") && (
                <Button size="sm" variant="secondary" onClick={() => submitSimForApproval(latestSim)}>
                  <Send className="h-3 w-3" /> Submit for Approval
                </Button>
              )
            }
          />
          {!latestSim ? (
            <div className="p-8 text-center text-xs text-text-muted">Run a scenario on the left to inspect Original vs Proposed impacts.</div>
          ) : (
            <div className="p-4 space-y-4">
              <div className="flex flex-wrap gap-2">
                <Badge tone="ACTIVE">Live Records Unchanged</Badge>
                <Badge tone="INFO">Confidence: {latestSim.confidence_level}</Badge>
                <Badge tone={latestSim.risk_delta > 0 ? "WARNING" : "ACTIVE"}>Risk Δ: {latestSim.risk_delta > 0 ? "+" : ""}{latestSim.risk_delta}</Badge>
                <Badge tone="PENDING">Financial Impact: {formatINR(latestSim.financial_impact, true)}</Badge>
              </div>

              <div className="grid grid-cols-1 gap-3 md:grid-cols-2">
                <div className="rounded border border-border-subtle bg-bg-canvas p-3">
                  <div className="mb-2 text-[10px] font-semibold uppercase tracking-wider text-text-muted">Original Baseline</div>
                  <dl className="space-y-1 text-[11px]">
                    {Object.entries(latestSim.original || {}).map(([k, v]: [string, any]) => (
                      <div key={k} className="flex justify-between gap-2">
                        <dt className="text-text-secondary capitalize">{k.replaceAll("_", " ")}</dt>
                        <dd className="font-mono text-text-primary">{String(v)}</dd>
                      </div>
                    ))}
                  </dl>
                </div>
                <div className="rounded border border-accent/35 bg-accent/6 p-3">
                  <div className="mb-2 text-[10px] font-semibold uppercase tracking-wider text-accent">Proposed Scenario</div>
                  <dl className="space-y-1 text-[11px]">
                    {Object.entries(latestSim.proposed || {}).map(([k, v]: [string, any]) => (
                      <div key={k} className="flex justify-between gap-2">
                        <dt className="text-text-secondary capitalize">{k.replaceAll("_", " ")}</dt>
                        <dd className="font-mono text-text-primary truncate max-w-[180px]">
                          {Array.isArray(v) ? v.join(", ") : String(v)}
                        </dd>
                      </div>
                    ))}
                  </dl>
                </div>
              </div>

              <div className="rounded border border-border-strong bg-bg-canvas p-3 text-xs text-text-primary">
                <strong className="text-accent">Recommendation: </strong>
                {latestSim.recommendation}
              </div>

              <div className="text-[11px] text-text-muted">
                <div className="font-semibold text-text-secondary mb-1">Assumptions & Uncertainty:</div>
                <ul className="list-disc pl-4 space-y-0.5">
                  {(latestSim.assumptions || []).map((a: string, i: number) => <li key={i}>{a}</li>)}
                  <li>{latestSim.uncertainty_note}</li>
                </ul>
              </div>
            </div>
          )}
        </Card>
      </div>

      {/* Section 2: Dynamic Hackathon Event Injection Center */}
      <Card className="mt-6">
        <CardHeader
          title="Dynamic Hackathon Event Injection Center"
          subtitle="Trigger unexpected real-world disruptions during live demonstrations. Recalculates metrics & broadcasts to Control Tower (marked SIMULATED)."
          action={<Zap className="h-4 w-4 text-amber-400" />}
        />
        <div className="grid grid-cols-1 gap-3 p-4 sm:grid-cols-2 lg:grid-cols-5">
          {catalog.map((evt) => (
            <div key={evt.event_type} className="flex flex-col justify-between rounded-md border border-border-subtle bg-bg-canvas p-3">
              <div>
                <Badge tone={evt.default_severity}>{evt.default_severity}</Badge>
                <div className="mt-2 text-xs font-semibold text-text-primary">{evt.title}</div>
                <p className="mt-1 text-[10px] text-text-muted leading-relaxed">{evt.description}</p>
              </div>
              {hasPermission("events:inject") && (
                <Button
                  size="sm"
                  variant="danger"
                  className="mt-3 w-full"
                  disabled={injecting === evt.event_type}
                  onClick={() => injectScenario(evt.event_type)}
                >
                  {injecting === evt.event_type ? "Injecting…" : "Inject Event"}
                </Button>
              )}
            </div>
          ))}
        </div>

        {/* Before & After comparison of latest injected event */}
        {latestEvent && (
          <div className="border-t border-border-subtle p-4 bg-bg-elevated/30">
            <div className="flex flex-wrap items-center justify-between gap-2 mb-3">
              <div>
                <Badge tone="WARNING">SIMULATED EVENT</Badge>
                <span className="ml-2 text-sm font-semibold text-text-primary">{latestEvent.title}</span>
              </div>
              <span className="font-mono text-[11px] text-text-muted">{latestEvent.event_code}</span>
            </div>
            <p className="text-xs text-text-secondary mb-3">{latestEvent.description}</p>
            <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
              {["available_workers", "assigned_workers", "low_stock_alerts", "avg_risk_score"].map((metric) => (
                <div key={metric} className="rounded border border-border-subtle bg-bg-canvas p-2.5 text-center">
                  <div className="text-[10px] uppercase text-text-muted">{metric.replaceAll("_", " ")}</div>
                  <div className="mt-1 font-mono text-sm">
                    <span className="text-text-secondary">{latestEvent.before_snapshot?.[metric]}</span>
                    <span className="mx-1.5 text-accent">→</span>
                    <strong className="text-text-primary">{latestEvent.after_snapshot?.[metric]}</strong>
                  </div>
                </div>
              ))}
            </div>
          </div>
        )}
      </Card>

      {/* Recent Event History */}
      <Card className="mt-4">
        <CardHeader title="Recent Operational Events & Scenarios" subtitle={`Showing ${events.length} event(s) and ${history.length} saved simulation(s)`} />
        <div className="divide-y divide-border-subtle max-h-72 overflow-y-auto">
          {events.map((e) => (
            <div key={e.id} className="flex flex-wrap items-center justify-between gap-2 px-4 py-2.5 text-xs">
              <div>
                <span className="font-medium text-text-primary">{e.title}</span>
                <span className="ml-2 font-mono text-[10px] text-text-muted">{e.event_code}</span>
              </div>
              <div className="flex items-center gap-2">
                <Badge tone={e.is_simulated ? "WARNING" : "ACTIVE"}>{e.is_simulated ? "SIMULATED" : "LIVE"}</Badge>
                <span className="font-mono text-[10px] text-text-muted">{formatDateTime(e.created_at)}</span>
              </div>
            </div>
          ))}
        </div>
      </Card>
    </div>
  );
}
