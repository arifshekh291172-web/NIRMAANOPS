"use client";

import React, { useCallback, useEffect, useState } from "react";
import { ExternalLink, RotateCcw, ShieldCheck } from "lucide-react";
import { toast } from "sonner";
import { API_BASE, apiFetch } from "@/lib/api";
import { formatDateTime } from "@/lib/utils";
import { Badge, Button, Card, CardHeader, PageHeader, StatCard } from "@/components/ui/primitives";

export default function AdminPage() {
  const [data, setData] = useState<any | null>(null);
  const [resetting, setResetting] = useState(false);

  const load = useCallback(() => {
    apiFetch("/admin/overview").then(setData).catch((e) => toast.error(e.message));
  }, []);

  useEffect(() => {
    load();
  }, [load]);

  const toggleUser = async (id: string, is_active: boolean) => {
    try {
      await apiFetch(`/admin/users/${id}`, { method: "PATCH", body: JSON.stringify({ is_active }) });
      toast.success("User status updated");
      load();
    } catch (e: any) {
      toast.error(e.message);
    }
  };

  const resetDemo = async () => {
    if (!window.confirm("Reset the entire demo database back to clean baseline seed state? You will need to sign in again.")) return;
    setResetting(true);
    try {
      await apiFetch("/admin/reset-demo", { method: "POST" });
      toast.success("Demo environment reset complete. Please refresh / sign in again.");
      window.location.href = "/login";
    } catch (e: any) {
      toast.error(e.message);
    } finally {
      setResetting(false);
    }
  };

  if (!data) return <div className="p-8 text-xs text-text-muted">Loading administration telemetry…</div>;

  return (
    <div>
      <PageHeader
        title="Settings & Audit Log"
        subtitle="System runtime status, user accounts, role permissions, activity log, and sample dataset reset."
        badge={<Badge tone="ACTIVE"><ShieldCheck className="h-3 w-3" /> Super Admin</Badge>}
        actions={
          <Button variant="danger" size="sm" onClick={resetDemo} disabled={resetting}>
            <RotateCcw className="h-3.5 w-3.5" /> {resetting ? "Resetting…" : "Reset Sample Data"}
          </Button>
        }
      />

      <div className="grid grid-cols-2 gap-3 lg:grid-cols-4">
        <StatCard label="Organization" value={data.organization.code} meta={data.organization.name} />
        <StatCard label="Roles Configured" value={data.roles.length} meta="Enforced on FastAPI backend" accent="sky" />
        <StatCard label="Users" value={data.users.length} meta="bcrypt hashed credentials" accent="emerald" />
        <StatCard
          label="Gemini AI API"
          value={data.system.gemini_configured ? "SET" : "OFF"}
          meta={data.system.gemini_configured ? `Model: ${data.system.gemini_model}` : "Fallback live-DB AI active"}
          accent={data.system.gemini_configured ? "emerald" : "amber"}
        />
      </div>

      <Card className="mt-4 flex flex-wrap items-center justify-between gap-3 p-3.5 text-xs text-text-secondary">
        <div>
          <strong className="text-text-primary">Runtime: </strong>
          <span className="font-mono">{data.system.database_dialect}</span> · Environment:{" "}
          <span className="font-mono">{data.system.environment}</span> · WS clients:{" "}
          <span className="font-mono">{data.system.ws_connections}</span>
        </div>
        <div className="flex flex-wrap items-center gap-3 text-[11px]">
          <a
            href={`${API_BASE}/health`}
            target="_blank"
            rel="noopener noreferrer"
            className="inline-flex items-center gap-1 text-emerald-400 hover:underline"
          >
            Health JSON <ExternalLink className="h-3 w-3" />
          </a>
          <a
            href={`${API_BASE.replace(/\/api\/v1\/?$/, "")}/docs`}
            target="_blank"
            rel="noopener noreferrer"
            className="inline-flex items-center gap-1 text-text-primary hover:text-accent"
          >
            Swagger API <ExternalLink className="h-3 w-3" />
          </a>
          <a
            href="https://github.com/arifshekh291172-web/NIRMAANOPS"
            target="_blank"
            rel="noopener noreferrer"
            className="inline-flex items-center gap-1 text-text-primary hover:text-accent"
          >
            GitHub <ExternalLink className="h-3 w-3" />
          </a>
        </div>
      </Card>

      <div className="mt-4 grid grid-cols-1 gap-4 lg:grid-cols-2">
        <Card className="overflow-x-auto">
          <CardHeader title="User Accounts" subtitle="Active status & role assignments" />
          <table className="w-full text-left text-xs">
            <thead className="border-b border-border-subtle bg-bg-elevated/50 text-[10px] uppercase text-text-muted">
              <tr>
                <th className="px-4 py-2">User</th>
                <th className="px-4 py-2">Role</th>
                <th className="px-4 py-2">Status</th>
                <th className="px-4 py-2 text-right">Control</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-border-subtle">
              {data.users.map((u: any) => (
                <tr key={u.id}>
                  <td className="px-4 py-2">
                    <div className="font-medium text-text-primary">{u.full_name}</div>
                    <div className="font-mono text-[10px] text-text-muted">{u.email}</div>
                  </td>
                  <td className="px-4 py-2 text-[11px]">{u.role_display}</td>
                  <td className="px-4 py-2"><Badge tone={u.is_active ? "ACTIVE" : "ABSENT"}>{u.is_active ? "Active" : "Disabled"}</Badge></td>
                  <td className="px-4 py-2 text-right">
                    <Button size="sm" variant="ghost" onClick={() => toggleUser(u.id, !u.is_active)}>
                      {u.is_active ? "Disable" : "Enable"}
                    </Button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </Card>

        <Card>
          <CardHeader title="RBAC Roles & Permission Counts" subtitle="Backend dependency guards enforce every route" />
          <div className="divide-y divide-border-subtle">
            {data.roles.map((r: any) => (
              <div key={r.name} className="flex items-center justify-between px-4 py-2.5">
                <div>
                  <div className="text-xs font-medium text-text-primary">{r.display_name}</div>
                  <div className="text-[11px] text-text-muted">{r.description}</div>
                </div>
                <Badge tone="INFO">{r.permission_count} perms</Badge>
              </div>
            ))}
          </div>
        </Card>
      </div>

      <Card className="mt-4 overflow-x-auto">
        <CardHeader title="Immutable Audit Logs" subtitle="Latest 60 platform mutations & security events" />
        <table className="w-full text-left text-[11px]">
          <thead className="border-b border-border-subtle bg-bg-elevated/50 text-[10px] uppercase text-text-muted">
            <tr>
              <th className="px-4 py-2">Time</th>
              <th className="px-4 py-2">Actor</th>
              <th className="px-4 py-2">Role</th>
              <th className="px-4 py-2">Action</th>
              <th className="px-4 py-2">Entity</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-border-subtle">
            {data.audit_logs.map((a: any) => (
              <tr key={a.id}>
                <td className="px-4 py-1.5 font-mono text-text-muted whitespace-nowrap">{formatDateTime(a.created_at)}</td>
                <td className="px-4 py-1.5 font-mono text-text-primary">{a.actor_email}</td>
                <td className="px-4 py-1.5 font-mono text-accent">{a.actor_role}</td>
                <td className="px-4 py-1.5 font-medium text-text-primary">{a.action}</td>
                <td className="px-4 py-1.5 text-text-secondary">{a.entity_type}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </Card>
    </div>
  );
}
