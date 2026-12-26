"use client";

import React, { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import { ArrowUpRight, MapPin, ShieldAlert } from "lucide-react";
import { toast } from "sonner";
import { apiFetch } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { Badge, Button, Card, Input, Modal, PageHeader } from "@/components/ui/primitives";

export default function SitesPage() {
  const { hasPermission } = useAuth();
  const [sites, setSites] = useState<any[]>([]);
  const [editing, setEditing] = useState<any | null>(null);
  const [notes, setNotes] = useState("");
  const [safety, setSafety] = useState("0");

  const load = useCallback(() => {
    apiFetch<any[]>("/sites").then(setSites).catch((e) => toast.error(e.message));
  }, []);

  useEffect(() => {
    load();
  }, [load]);

  const save = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!editing) return;
    try {
      await apiFetch(`/sites/${editing.id}`, {
        method: "PATCH",
        body: JSON.stringify({ daily_notes: notes, safety_issues_count: Number(safety) }),
      });
      toast.success("Site daily update recorded");
      setEditing(null);
      load();
    } catch (err: any) {
      toast.error(err.message);
    }
  };

  return (
    <div>
      <PageHeader
        title="Construction Sites"
        subtitle="Active site supervision, workforce staffing ratios, daily log notes, and safety issue counts."
      />
      <div className="grid grid-cols-1 gap-4 md:grid-cols-2 xl:grid-cols-3">
        {sites.map((s) => {
          const pct = Math.min(100, Math.round((s.assigned_workers / Math.max(s.target_workforce, 1)) * 100));
          return (
            <Card key={s.id} className="flex flex-col justify-between p-4">
              <div>
                <div className="flex items-start justify-between gap-2">
                  <div>
                    <span className="font-mono text-[10px] text-accent">{s.code}</span>
                    <h3 className="text-sm font-semibold text-text-primary">{s.name}</h3>
                    <Link
                      href={`/projects/${s.project_id}`}
                      className="inline-flex items-center gap-0.5 text-[11px] text-text-secondary hover:text-accent"
                    >
                      {s.project_name} <ArrowUpRight className="h-3 w-3" />
                    </Link>
                  </div>
                  <Badge tone={s.status}>{s.status}</Badge>
                </div>
                <p className="mt-2 flex items-center gap-1 text-[11px] text-text-muted">
                  <MapPin className="h-3 w-3" /> {s.location} · Supervisor: {s.supervisor_name}
                </p>

                <div className="mt-4">
                  <div className="flex justify-between text-[11px]">
                    <span className="text-text-secondary">Staffing Coverage</span>
                    <span className="font-mono text-text-primary">{s.assigned_workers}/{s.target_workforce} ({pct}%)</span>
                  </div>
                  <div className="mt-1 h-1.5 rounded-full bg-slate-200/80 dark:bg-slate-700/60 overflow-hidden">
                    <div className={`h-full rounded-full ${pct < 75 ? "bg-red-500" : "bg-emerald-500"}`} style={{ width: `${pct}%` }} />
                  </div>
                </div>

                <div className="mt-3 rounded border border-border-subtle bg-bg-canvas p-2.5 text-[11px] text-text-secondary">
                  {s.daily_notes || "No daily supervisor note logged."}
                </div>
              </div>

              <div className="mt-4 flex items-center justify-between gap-2 border-t border-border-subtle pt-3">
                <span className={`flex items-center gap-1 text-[11px] ${s.safety_issues_count ? "text-red-600" : "text-emerald-700"}`}>
                  <ShieldAlert className="h-3.5 w-3.5" /> {s.safety_issues_count} safety alert(s)
                </span>
                <div className="flex items-center gap-2">
                  <Link
                    href={`/workforce?site_id=${s.id}`}
                    className="rounded border border-border-subtle px-2 py-1 text-[11px] text-text-secondary hover:border-border-strong hover:text-text-primary"
                  >
                    Crew ({s.assigned_workers})
                  </Link>
                  {hasPermission("sites:progress") && (
                    <Button
                      size="sm"
                      variant="secondary"
                      onClick={() => {
                        setEditing(s);
                        setNotes(s.daily_notes || "");
                        setSafety(String(s.safety_issues_count));
                      }}
                    >
                      Log Update
                    </Button>
                  )}
                </div>
              </div>
            </Card>
          );
        })}
      </div>

      <Modal open={!!editing} onClose={() => setEditing(null)} title={`Site Daily Update — ${editing?.name}`}>
        <form onSubmit={save} className="space-y-3">
          <div>
            <label className="mb-1 block text-[11px] text-text-muted">Open Safety Issues</label>
            <Input type="number" min={0} value={safety} onChange={(e) => setSafety(e.target.value)} />
          </div>
          <div>
            <label className="mb-1 block text-[11px] text-text-muted">Daily Activity Log / Notes</label>
            <textarea
              rows={4}
              value={notes}
              onChange={(e) => setNotes(e.target.value)}
              className="w-full rounded-md border border-border-subtle bg-bg-canvas p-2.5 text-xs text-text-primary focus:border-accent focus:outline-none"
            />
          </div>
          <div className="flex justify-end gap-2">
            <Button type="button" variant="secondary" onClick={() => setEditing(null)}>Cancel</Button>
            <Button type="submit">Save Update</Button>
          </div>
        </form>
      </Modal>
    </div>
  );
}
