"use client";

import React, { useCallback, useEffect, useState } from "react";
import { Bar, BarChart, CartesianGrid, Legend, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { AlertTriangle, Bot, Brain, Send, Sparkles } from "lucide-react";
import { toast } from "sonner";
import { apiFetch } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { formatINR } from "@/lib/utils";
import { Badge, Button, Card, CardHeader, Input, PageHeader } from "@/components/ui/primitives";

const QUICK_PROMPTS = [
  "Which project has the highest delay risk?",
  "How many electricians are available?",
  "What is our remaining budget?",
  "Which materials are running low?",
  "Suggest a recovery strategy for the current workforce shortage",
  "What happens if we transfer 5 workers from Site A to Site B?",
];

export default function IntelligencePage() {
  const { hasPermission } = useAuth();
  const [risks, setRisks] = useState<any[]>([]);
  const [forecast, setForecast] = useState<any | null>(null);
  const [anomalies, setAnomalies] = useState<any | null>(null);
  const [opt, setOpt] = useState<any | null>(null);
  const [aiStatus, setAiStatus] = useState<any | null>(null);

  const [messages, setMessages] = useState<{ role: "user" | "assistant"; text: string; meta?: any }[]>([
    {
      role: "assistant",
      text: "I am the NIRMAANOPS Operations Assistant. Every response is grounded in live database queries with your role's RBAC permissions enforced. Ask about delay risks, trade availability, budgets, shortages, transfers, or recovery strategies.",
    },
  ]);
  const [question, setQuestion] = useState("");
  const [asking, setAsking] = useState(false);

  const loadAll = useCallback(() => {
    Promise.all([
      apiFetch<any[]>("/ai/risk-scores"),
      apiFetch("/ai/workforce-forecast?weeks=4"),
      apiFetch("/ai/resource-optimization"),
      hasPermission("finance:read") ? apiFetch("/ai/cost-anomalies") : Promise.resolve(null),
      apiFetch("/ai/assistant/status").catch(() => null),
    ]).then(([r, f, o, a, st]) => {
      setRisks(r);
      setForecast(f);
      setOpt(o);
      setAnomalies(a);
      setAiStatus(st);
    }).catch((e) => toast.error(e.message));
  }, [hasPermission]);

  useEffect(() => {
    loadAll();
  }, [loadAll]);

  const sendQuestion = async (qText?: string) => {
    const q = (qText ?? question).trim();
    if (!q) return;
    setQuestion("");
    setMessages((m) => [...m, { role: "user", text: q }]);
    setAsking(true);
    try {
      const res = await apiFetch("/ai/assistant", { method: "POST", body: JSON.stringify({ question: q }) });
      setMessages((m) => [
        ...m,
        {
          role: "assistant",
          text: res.answer,
          meta: {
            intent: res.intent,
            engine: res.engine,
            model: res.model,
            gemini_active: res.gemini_active,
            fallback_reason: res.fallback_reason,
            sources: res.sources,
          },
        },
      ]);
    } catch (err: any) {
      toast.error(err.message);
    } finally {
      setAsking(false);
    }
  };

  return (
    <div>
      <PageHeader
        title="AI Operations Intelligence"
        subtitle="Real data-driven forecasting (Ridge), 5-factor delay risk scoring, cost anomaly detection (IsolationForest), and RBAC-scoped decision assistant."
        badge={
          <Badge tone={aiStatus?.gemini_active ? "ACTIVE" : "WARNING"}>
            <Brain className="h-3 w-3" />{" "}
            {aiStatus?.gemini_active
              ? `Gemini Active · ${aiStatus.model}`
              : "Gemini Ready · Set API Key"}
          </Badge>
        }
      />

      {/* Row 1: Conversational Assistant + Delay Risk Breakdown */}
      <div className="grid grid-cols-1 gap-4 lg:grid-cols-12">
        <Card className="flex flex-col lg:col-span-6 h-[480px]">
          <CardHeader
            title="AI Operations Assistant"
            subtitle="Queries live SQL records · zero fabricated stats"
            action={<Bot className="h-4 w-4 text-accent" />}
          />
          <div className="flex-1 overflow-y-auto p-4 space-y-3">
            {messages.map((m, idx) => (
              <div key={idx} className={`flex ${m.role === "user" ? "justify-end" : "justify-start"}`}>
                <div
                  className={`max-w-[90%] rounded-lg px-3.5 py-2.5 text-xs leading-relaxed whitespace-pre-wrap ${
                    m.role === "user"
                      ? "bg-accent text-white"
                      : "border border-border-subtle bg-bg-canvas text-text-primary"
                  }`}
                >
                  {m.text.replaceAll("**", "")}
                  {m.meta && (
                    <div className="mt-2 border-t border-border-subtle pt-1.5 font-mono text-[10px] text-text-muted">
                      {m.meta.gemini_active ? `gemini: ${m.meta.model}` : `engine: ${m.meta.engine}`} · tables: {m.meta.sources?.join(", ") || "none"}
                      {m.meta.fallback_reason ? ` · ${m.meta.fallback_reason}` : ""}
                    </div>
                  )}
                </div>
              </div>
            ))}
            {asking && <div className="text-xs font-mono text-text-muted">Querying live database…</div>}
          </div>
          <div className="border-t border-border-subtle p-3 space-y-2">
            <div className="flex flex-wrap gap-1.5">
              {QUICK_PROMPTS.slice(0, 4).map((p) => (
                <button
                  key={p}
                  onClick={() => sendQuestion(p)}
                  className="rounded border border-border-subtle bg-bg-canvas px-2 py-1 text-[10px] text-text-secondary hover:border-accent hover:text-accent"
                >
                  {p}
                </button>
              ))}
            </div>
            <form
              onSubmit={(e) => {
                e.preventDefault();
                sendQuestion();
              }}
              className="flex gap-2"
            >
              <Input
                value={question}
                onChange={(e) => setQuestion(e.target.value)}
                placeholder="Ask about risks, electricians, budget, transfers, or shortage recovery…"
              />
              <Button type="submit" disabled={asking || !question.trim()}>
                <Send className="h-3.5 w-3.5" />
              </Button>
            </form>
          </div>
        </Card>

        <Card className="lg:col-span-6 h-[480px] flex flex-col">
          <CardHeader
            title="Project Delay Risk Scoring"
            subtitle="Schedule (30%) · Tasks (25%) · Workforce (20%) · Materials (15%) · Spend (10%)"
          />
          <div className="flex-1 overflow-y-auto divide-y divide-border-subtle">
            {risks.map((r) => (
              <div key={r.project_id} className="p-4">
                <div className="flex items-center justify-between gap-2">
                  <div>
                    <span className="font-mono text-[10px] text-accent">{r.project_code}</span>
                    <div className="text-xs font-semibold text-text-primary">{r.project_name}</div>
                  </div>
                  <div className="text-right">
                    <div className="font-mono text-lg font-semibold text-text-primary">{r.risk_score}</div>
                    <Badge tone={r.risk_level}>{r.risk_level}</Badge>
                  </div>
                </div>
                <div className="mt-2 grid grid-cols-5 gap-1.5 text-[10px]">
                  {Object.entries(r.factor_breakdown).map(([k, v]: [string, any]) => (
                    <div key={k} className="rounded bg-bg-canvas px-1.5 py-1 border border-border-subtle">
                      <div className="truncate text-text-muted capitalize">{k.split("_")[0]}</div>
                      <div className="font-mono text-text-primary">{v}</div>
                    </div>
                  ))}
                </div>
                <ul className="mt-2 space-y-0.5 text-[11px] text-text-secondary">
                  {r.drivers.map((d: string, i: number) => (
                    <li key={i}>• {d}</li>
                  ))}
                </ul>
              </div>
            ))}
          </div>
        </Card>
      </div>

      {/* Row 2: Workforce Demand Forecast (Ridge Regression) */}
      {forecast && (
        <Card className="mt-4">
          <CardHeader
            title="Workforce Demand Forecasting (4-Week Horizon)"
            subtitle={`${forecast.model} (${forecast.data_points_used} attendance rows analyzed)`}
          />
          <div className="grid grid-cols-1 gap-4 p-4 lg:grid-cols-12">
            <div className="h-64 lg:col-span-6">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={forecast.weekly_portfolio_totals}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#22222A" vertical={false} />
                  <XAxis dataKey="week" tick={{ fill: "#A1A1AA", fontSize: 11 }} axisLine={false} />
                  <YAxis tick={{ fill: "#71717A", fontSize: 11 }} axisLine={false} />
                  <Tooltip contentStyle={{ backgroundColor: "#17171C", border: "1px solid #32323D", fontSize: 11 }} />
                  <Legend wrapperStyle={{ fontSize: 11 }} />
                  <Bar dataKey="demand" name="Forecast Demand" fill="#F97316" radius={[3, 3, 0, 0]} />
                  <Bar dataKey="supply" name="Active Supply" fill="#10B981" radius={[3, 3, 0, 0]} />
                </BarChart>
              </ResponsiveContainer>
            </div>
            <div className="max-h-64 overflow-y-auto rounded border border-border-subtle lg:col-span-6">
              <table className="w-full text-left text-[11px]">
                <thead className="sticky top-0 bg-bg-elevated text-[10px] uppercase text-text-muted">
                  <tr>
                    <th className="px-3 py-2">Skill</th>
                    <th className="px-3 py-2">Supply</th>
                    <th className="px-3 py-2">Free Now</th>
                    <th className="px-3 py-2">Peak Gap</th>
                    <th className="px-3 py-2">Status</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-border-subtle">
                  {forecast.by_skill.map((s: any) => (
                    <tr key={s.skill_id}>
                      <td className="px-3 py-1.5 font-medium text-text-primary">{s.skill_name}</td>
                      <td className="px-3 py-1.5 font-mono">{s.total_supply}</td>
                      <td className="px-3 py-1.5 font-mono text-emerald-400">{s.available_now}</td>
                      <td className={`px-3 py-1.5 font-mono ${s.peak_gap > 0 ? "text-red-400" : "text-text-secondary"}`}>
                        {s.peak_gap > 0 ? `+${s.peak_gap}` : s.peak_gap}
                      </td>
                      <td className="px-3 py-1.5"><Badge tone={s.status}>{s.status}</Badge></td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        </Card>
      )}

      {/* Row 3: Cost Overrun Anomalies + Resource Optimization */}
      <div className="mt-4 grid grid-cols-1 gap-4 lg:grid-cols-2">
        {anomalies && (
          <Card>
            <CardHeader
              title={`Cost Overrun & Anomaly Detection (${anomalies.anomaly_count})`}
              subtitle={anomalies.method}
              action={<AlertTriangle className="h-4 w-4 text-red-400" />}
            />
            <div className="divide-y divide-border-subtle max-h-80 overflow-y-auto">
              {anomalies.anomalies.length === 0 ? (
                <p className="p-4 text-xs text-text-muted">No statistical expense outliers detected.</p>
              ) : (
                anomalies.anomalies.map((a: any) => (
                  <div key={a.expense_id} className="px-4 py-3">
                    <div className="flex items-center justify-between gap-2">
                      <span className="font-mono text-xs text-text-primary">{a.voucher_number} · {a.category}</span>
                      <Badge tone={a.severity}>+{a.deviation_pct}% outlier</Badge>
                    </div>
                    <p className="mt-0.5 text-[11px] text-text-secondary">{a.description} ({a.project_name})</p>
                    <p className="mt-1 font-mono text-[11px]">
                      Actual <strong className="text-red-400">{formatINR(a.actual_amount, true)}</strong> vs Median{" "}
                      <span className="text-text-muted">{formatINR(a.expected_category_baseline, true)}</span> · z={a.robust_z_score}
                    </p>
                  </div>
                ))
              )}
            </div>
          </Card>
        )}

        {opt && (
          <Card>
            <CardHeader
              title="Resource Optimization Radar"
              subtitle="Site imbalance, idle machinery, and bench capacity"
              action={<Sparkles className="h-4 w-4 text-accent" />}
            />
            <div className="p-4 space-y-3">
              <div className="grid grid-cols-3 gap-2 text-center">
                <div className="rounded border border-border-subtle bg-bg-canvas p-2.5">
                  <div className="font-mono text-lg text-emerald-400">{opt.available_bench_count}</div>
                  <div className="text-[10px] text-text-muted">Bench Workers</div>
                </div>
                <div className="rounded border border-border-subtle bg-bg-canvas p-2.5">
                  <div className="font-mono text-lg text-amber-400">{opt.idle_or_down_equipment_count}</div>
                  <div className="text-[10px] text-text-muted">Idle / Down Fleet</div>
                </div>
                <div className="rounded border border-border-subtle bg-bg-canvas p-2.5">
                  <div className="font-mono text-lg text-red-400">{opt.material_shortage_count}</div>
                  <div className="text-[10px] text-text-muted">Stock Shortages</div>
                </div>
              </div>
              <div className="space-y-1.5 max-h-52 overflow-y-auto">
                {opt.site_workforce_balance.map((s: any) => (
                  <div key={s.site_id} className="flex items-center justify-between rounded border border-border-subtle bg-bg-canvas px-3 py-2 text-[11px]">
                    <span className="text-text-primary">{s.site_name}</span>
                    <div className="flex items-center gap-2 font-mono">
                      <span>{s.assigned}/{s.target}</span>
                      <Badge tone={s.status === "UNDERSTAFFED" ? "CRITICAL" : s.status === "SURPLUS" ? "INFO" : "OK"}>
                        {s.status}
                      </Badge>
                    </div>
                  </div>
                ))}
              </div>
            </div>
          </Card>
        )}
      </div>
    </div>
  );
}
