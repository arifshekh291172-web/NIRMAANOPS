"use client";

import React, { useCallback, useEffect, useRef, useState } from "react";
import Link from "next/link";
import { Activity, AlertTriangle, Radio, ShieldAlert, Wrench } from "lucide-react";
import { apiFetch, WS_URL } from "@/lib/api";
import { formatDateTime, formatINR } from "@/lib/utils";
import { Badge, Card, CardHeader, PageHeader, StatCard } from "@/components/ui/primitives";

interface LiveFrame {
  channel: string;
  event_type: string;
  timestamp: string;
  is_simulated: boolean;
  payload: any;
}

export default function ControlTowerPage() {
  const [snap, setSnap] = useState<any | null>(null);
  const [wsStatus, setWsStatus] = useState<"connecting" | "connected" | "disconnected">("connecting");
  const [stream, setStream] = useState<LiveFrame[]>([]);
  const wsRef = useRef<WebSocket | null>(null);

  const loadSnapshot = useCallback(() => {
    apiFetch("/control-tower/live").then(setSnap).catch(() => {});
  }, []);

  useEffect(() => {
    loadSnapshot();
    const ws = new WebSocket(WS_URL);
    wsRef.current = ws;

    ws.onopen = () => setWsStatus("connected");
    ws.onclose = () => setWsStatus("disconnected");
    ws.onerror = () => setWsStatus("disconnected");
    ws.onmessage = (evt) => {
      try {
        const frame: LiveFrame = JSON.parse(evt.data);
        setStream((prev) => [frame, ...prev].slice(0, 25));
        if (frame.event_type !== "CONNECTED" && frame.event_type !== "PONG") {
          loadSnapshot();
        }
      } catch {
        /* ignore malformed frame */
      }
    };

    const pingTimer = setInterval(() => {
      if (ws.readyState === WebSocket.OPEN) ws.send("ping");
    }, 25000);

    return () => {
      clearInterval(pingTimer);
      ws.close();
    };
  }, [loadSnapshot]);

  return (
    <div>
      <PageHeader
        title="Control Tower"
        subtitle="Live WebSocket feed of site coverage, equipment faults, approvals, and simulated disruptions."
        badge={
          <Badge tone={wsStatus === "connected" ? "ACTIVE" : "WARNING"}>
            <Radio className="h-3 w-3" /> {wsStatus === "connected" ? "Connected" : wsStatus}
          </Badge>
        }
        actions={
          <Link
            href="/simulations"
            className="rounded-md border border-accent/40 bg-orange-50 px-3 py-1.5 text-xs font-medium text-orange-700 hover:bg-orange-100 border border-orange-200 dark:bg-orange-500/15 dark:text-orange-300 dark:hover:bg-orange-500/25 dark:border-orange-500/30"
          >
            Simulate Scenario →
          </Link>
        }
      />

      {snap && (
        <>
          <div className="grid grid-cols-2 gap-3 lg:grid-cols-4">
            <StatCard label="Active Sites" value={snap.sites.length} icon={Activity} accent="emerald" />
            <StatCard label="Open WS Clients" value={snap.ws_connections} icon={Radio} accent="sky" />
            <StatCard label="Equipment Alerts" value={snap.equipment_alerts.length} icon={Wrench} accent={snap.equipment_alerts.length ? "red" : "emerald"} />
            <StatCard label="Pending Approvals" value={snap.pending_approvals.length} icon={ShieldAlert} accent="amber" />
          </div>

          <div className="mt-4 grid grid-cols-1 gap-4 lg:grid-cols-12">
            {/* Site Status Grid */}
            <Card className="lg:col-span-7">
              <CardHeader title="Site Telemetry Matrix" subtitle="Live staffing coverage & safety indicators" />
              <div className="grid grid-cols-1 gap-3 p-4 sm:grid-cols-2">
                {snap.sites.map((s: any) => {
                  const pct = Math.min(100, Math.round((s.active_workers / Math.max(s.target_workforce, 1)) * 100));
                  return (
                    <Link
                      key={s.site_id}
                      href={`/workforce?site_id=${s.site_id}`}
                      className="block rounded-md border border-border-subtle bg-bg-canvas p-3 transition-colors hover:border-accent/40"
                    >
                      <div className="flex items-start justify-between gap-2">
                        <div>
                          <div className="text-xs font-semibold text-text-primary">{s.name}</div>
                          <div className="text-[11px] text-text-muted">{s.project_name}</div>
                        </div>
                        <Badge tone={s.status}>{s.status}</Badge>
                      </div>
                      <div className="mt-3 flex items-center justify-between text-[11px]">
                        <span className="text-text-secondary">
                          Workers: <strong className="font-mono text-text-primary">{s.active_workers}/{s.target_workforce}</strong>
                        </span>
                        <span className={`font-mono ${pct < 75 ? "text-red-600" : "text-emerald-700"}`}>{pct}%</span>
                      </div>
                      <div className="mt-1 h-1.5 w-full overflow-hidden rounded-full bg-slate-200/80 dark:bg-slate-700/60">
                        <div className={`h-full rounded-full ${pct < 75 ? "bg-red-500" : pct < 95 ? "bg-amber-400" : "bg-emerald-500"}`} style={{ width: `${pct}%` }} />
                      </div>
                      <div className="mt-2 flex items-center justify-between text-[10px] text-text-muted">
                        <span>Open slots: <strong className="text-accent">{s.open_requirements}</strong></span>
                        <span>Safety issues: <strong className={s.safety_issues_count ? "text-red-600" : "text-emerald-700"}>{s.safety_issues_count}</strong></span>
                      </div>
                    </Link>
                  );
                })}
              </div>
            </Card>

            {/* Real-Time WebSocket Event Feed */}
            <Card className="lg:col-span-5">
              <CardHeader
                title="Live WebSocket Stream"
                subtitle="Simulated events clearly marked SIMULATED"
              />
              <div className="max-h-[420px] divide-y divide-border-subtle overflow-y-auto">
                {stream.length === 0 ? (
                  <p className="p-4 text-xs text-text-muted">Waiting for live operational frames…</p>
                ) : (
                  stream.map((f, idx) => (
                    <div key={idx} className="px-4 py-2.5">
                      <div className="flex items-center justify-between gap-2">
                        <span className="font-mono text-[11px] font-medium text-text-primary">{f.event_type}</span>
                        <div className="flex items-center gap-1.5">
                          <Badge tone={f.is_simulated ? "WARNING" : "ACTIVE"}>
                            {f.is_simulated ? "SIMULATED" : "LIVE"}
                          </Badge>
                        </div>
                      </div>
                      <p className="mt-1 text-[11px] text-text-secondary">
                        {f.payload?.title || f.payload?.message || f.payload?.site_name || JSON.stringify(f.payload)}
                      </p>
                      <p className="mt-0.5 font-mono text-[10px] text-text-muted">{formatDateTime(f.timestamp)}</p>
                    </div>
                  ))
                )}
              </div>
            </Card>
          </div>

          <div className="mt-4 grid grid-cols-1 gap-4 lg:grid-cols-2">
            <Card>
              <CardHeader title="Recent Operational Events" subtitle="Live monitors vs injected demo scenarios" />
              <div className="divide-y divide-border-subtle">
                {snap.recent_events.map((e: any) => (
                  <div key={e.id} className="px-4 py-3">
                    <div className="flex items-center justify-between gap-2">
                      <span className="text-xs font-medium text-text-primary">{e.title}</span>
                      <div className="flex items-center gap-1.5">
                        <Badge tone={e.is_simulated ? "WARNING" : "INFO"}>
                          {e.is_simulated ? "SIMULATED" : "LIVE"}
                        </Badge>
                        <Badge tone={e.severity}>{e.severity}</Badge>
                      </div>
                    </div>
                    <p className="mt-1 text-[11px] text-text-secondary">{e.description}</p>
                    <p className="mt-1 font-mono text-[10px] text-text-muted">{e.event_code} · {formatDateTime(e.created_at)}</p>
                  </div>
                ))}
              </div>
            </Card>

            <Card>
              <CardHeader title="Equipment & Approval Alerts" subtitle="Immediate action queue" />
              <div className="divide-y divide-border-subtle">
                {snap.equipment_alerts.map((eq: any) => (
                  <div key={eq.id} className="flex items-center justify-between px-4 py-3">
                    <div className="flex items-center gap-2.5">
                      <AlertTriangle className="h-4 w-4 text-red-600" />
                      <div>
                        <div className="text-xs font-medium text-text-primary">{eq.name}</div>
                        <div className="font-mono text-[10px] text-text-muted">{eq.asset_code} · Health {eq.health_score}%</div>
                      </div>
                    </div>
                    <Badge tone={eq.status}>{eq.status}</Badge>
                  </div>
                ))}
                {snap.pending_approvals.map((a: any) => (
                  <div key={a.id} className="flex items-center justify-between px-4 py-3">
                    <div>
                      <div className="text-xs font-medium text-text-primary">{a.title}</div>
                      <div className="font-mono text-[10px] text-text-muted">{a.request_code} · {formatINR(a.financial_impact, true)}</div>
                    </div>
                    <Link href="/approvals" className="text-[11px] text-accent hover:underline">Review →</Link>
                  </div>
                ))}
              </div>
            </Card>
          </div>
        </>
      )}
    </div>
  );
}
