"use client";

import React, { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import { motion } from "framer-motion";
import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Legend,
  Line,
  LineChart,
  Pie,
  PieChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import {
  AlertTriangle,
  ArrowUpRight,
  Building2,
  CalendarCheck,
  CheckSquare,
  IndianRupee,
  MapPin,
  PackageX,
  RefreshCw,
  TrendingUp,
  Users,
} from "lucide-react";
import { apiFetch } from "@/lib/api";
import { useFilters } from "@/lib/filters";
import { formatDateTime, formatINR } from "@/lib/utils";
import {
  Badge,
  Button,
  Card,
  CardHeader,
  Input,
  PageHeader,
  Skeleton,
  StatCard,
} from "@/components/ui/primitives";

const RISK_COLORS: Record<string, string> = {
  LOW: "#059669",
  MEDIUM: "#D97706",
  HIGH: "#EA580C",
  CRITICAL: "#DC2626",
};

const tooltipStyle = {
  backgroundColor: "#FFFFFF",
  border: "1px solid #E2E5EB",
  borderRadius: "6px",
  fontSize: "11px",
  color: "#111827",
  boxShadow: "0 4px 12px rgba(15, 23, 42, 0.08)",
};

export default function DashboardPage() {
  const { projectId } = useFilters();
  const [data, setData] = useState<any | null>(null);
  const [sites, setSites] = useState<any[]>([]);
  const [siteFilter, setSiteFilter] = useState("");
  const [dateFrom, setDateFrom] = useState("");
  const [dateTo, setDateTo] = useState("");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  const load = useCallback(async () => {
    setLoading(true);
    setError("");
    const params = new URLSearchParams();
    if (projectId) params.set("project_id", projectId);
    if (siteFilter) params.set("site_id", siteFilter);
    if (dateFrom) params.set("date_from", dateFrom);
    if (dateTo) params.set("date_to", dateTo);
    try {
      const [ov, st] = await Promise.all([
        apiFetch(`/dashboard/overview?${params.toString()}`),
        apiFetch<any[]>(`/sites${projectId ? `?project_id=${projectId}` : ""}`),
      ]);
      setData(ov);
      setSites(st);
    } catch (e: any) {
      setError(e.message || "Failed to load dashboard metrics");
    } finally {
      setLoading(false);
    }
  }, [projectId, siteFilter, dateFrom, dateTo]);

  useEffect(() => {
    load();
  }, [load]);

  if (loading && !data) {
    return (
      <div className="space-y-4">
        <Skeleton className="h-12 w-72" />
        <div className="grid grid-cols-2 gap-3 lg:grid-cols-4">
          {Array.from({ length: 8 }).map((_, i) => (
            <Skeleton key={i} className="h-24" />
          ))}
        </div>
        <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
          <Skeleton className="h-72" />
          <Skeleton className="h-72" />
        </div>
      </div>
    );
  }

  if (error) {
    return (
      <Card className="p-6 text-center">
        <p className="text-sm text-red-600">{error}</p>
        <Button className="mt-3" onClick={load}>
          Retry
        </Button>
      </Card>
    );
  }

  const k = data.kpis;

  return (
    <motion.div initial={{ opacity: 0, y: 6 }} animate={{ opacity: 1, y: 0 }} transition={{ duration: 0.2 }}>
      <PageHeader
        title="Overview"
        subtitle="Portfolio status across active projects, site crews, inventory alerts, and spending."
        actions={
          <div className="flex flex-wrap items-center gap-2">
            <select
              value={siteFilter}
              onChange={(e) => setSiteFilter(e.target.value)}
              className="h-8 rounded-md border border-border-subtle bg-bg-surface px-2 text-xs text-text-primary focus:border-accent focus:outline-none"
            >
              <option value="">All Sites</option>
              {sites.map((s) => (
                <option key={s.id} value={s.id}>
                  {s.code} · {s.name}
                </option>
              ))}
            </select>
            <Input
              type="date"
              value={dateFrom}
              onChange={(e) => setDateFrom(e.target.value)}
              className="h-8 w-36 bg-bg-surface"
            />
            <Input
              type="date"
              value={dateTo}
              onChange={(e) => setDateTo(e.target.value)}
              className="h-8 w-36 bg-bg-surface"
            />
            <Button variant="secondary" size="sm" onClick={load}>
              <RefreshCw className="h-3.5 w-3.5" /> Refresh
            </Button>
          </div>
        }
      />

      {/* Primary KPI Grid */}
      <div className="grid grid-cols-2 gap-3 lg:grid-cols-4 xl:grid-cols-6">
        <StatCard
          label="Active Projects"
          value={k.active_projects}
          meta={`${k.total_projects} total · ${k.total_sites} sites`}
          icon={Building2}
          accent="orange"
          href="/projects"
        />
        <StatCard
          label="Total Workforce"
          value={k.total_workforce}
          meta={`${k.assigned_workers} assigned · ${k.available_workers} free`}
          icon={Users}
          accent="sky"
          href="/workforce"
        />
        <StatCard
          label="Attendance"
          value={`${k.attendance_pct}%`}
          meta={`${k.attendance_present}/${k.attendance_total_marked} (${k.attendance_reference_date})`}
          icon={CalendarCheck}
          accent="emerald"
          href="/attendance"
        />
        <StatCard
          label="Avg Completion"
          value={`${k.overall_completion_pct}%`}
          meta={`${k.delayed_projects} delayed / high risk`}
          icon={TrendingUp}
          accent={k.delayed_projects > 0 ? "amber" : "emerald"}
          href="/projects"
        />
        <StatCard
          label="Material Alerts"
          value={k.material_shortage_alerts}
          meta="Below min safety stock"
          icon={PackageX}
          accent={k.material_shortage_alerts > 0 ? "red" : "emerald"}
          href="/inventory"
        />
        <StatCard
          label="Pending Approvals"
          value={k.pending_approvals}
          meta="Awaiting review"
          icon={CheckSquare}
          accent={k.pending_approvals > 0 ? "amber" : "emerald"}
          href="/approvals"
        />
      </div>

      {/* Financial Strip (RBAC-aware) */}
      {data.finance_visible && (
        <div className="mt-3 grid grid-cols-1 gap-3 md:grid-cols-4">
          <StatCard
            label="Approved Budgets"
            value={formatINR(k.total_budget, true)}
            meta="Across filtered projects"
            icon={IndianRupee}
            href="/finance"
          />
          <StatCard
            label="Actual Spend"
            value={formatINR(k.total_expenses, true)}
            meta="Approved & paid vouchers"
            icon={IndianRupee}
            accent="amber"
            href="/finance"
          />
          <StatCard
            label="Remaining Budget"
            value={formatINR(k.remaining_budget, true)}
            meta={`${k.budget_utilization_pct}% utilized`}
            icon={IndianRupee}
            accent={k.budget_utilization_pct > 85 ? "red" : "emerald"}
            href="/finance"
          />
          <div className="flex flex-col justify-between rounded-lg border border-border-subtle bg-bg-surface px-4 py-3.5">
            <span className="text-[11px] font-medium uppercase tracking-wider text-text-muted">
              Quick Actions
            </span>
            <div className="mt-2 flex flex-wrap gap-1.5">
              <Link
                href="/allocation"
                className="rounded border border-orange-200 bg-orange-50 px-2 py-1 text-[11px] font-medium text-orange-700 hover:bg-orange-100 dark:border-orange-500/30 dark:bg-orange-500/15 dark:text-orange-300 dark:hover:bg-orange-500/25"
              >
                Allocate Crew
              </Link>
              <Link
                href="/simulations"
                className="rounded border border-border-strong bg-bg-elevated px-2 py-1 text-[11px] font-medium text-text-primary hover:bg-bg-hover"
              >
                Inject Event / Sim
              </Link>
              <Link
                href="/approvals"
                className="rounded border border-border-strong bg-bg-elevated px-2 py-1 text-[11px] font-medium text-text-primary hover:bg-bg-hover"
              >
                Approvals ({k.pending_approvals})
              </Link>
            </div>
          </div>
        </div>
      )}

      {/* Charts Row 1 */}
      <div className="mt-5 grid grid-cols-1 gap-4 lg:grid-cols-12">
        <Card className="lg:col-span-7">
          <CardHeader
            title="Project Completion vs Budget Utilization"
            subtitle="Weighted task completion % compared against actual expense burn %"
            action={
              <Link href="/projects" className="flex items-center gap-1 text-[11px] text-accent hover:underline">
                View Projects <ArrowUpRight className="h-3 w-3" />
              </Link>
            }
          />
          <div className="h-72 p-4">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={data.project_comparison}>
                <CartesianGrid strokeDasharray="3 3" stroke="#E5E7EB" vertical={false} />
                <XAxis dataKey="code" tick={{ fill: "#4B5563", fontSize: 11 }} axisLine={false} tickLine={false} />
                <YAxis unit="%" tick={{ fill: "#6B7280", fontSize: 11 }} axisLine={false} tickLine={false} />
                <Tooltip contentStyle={tooltipStyle} />
                <Legend wrapperStyle={{ fontSize: 11 }} />
                <Bar dataKey="completion_pct" name="Weighted Progress %" fill="#059669" radius={[3, 3, 0, 0]} />
                {data.finance_visible && (
                  <Bar dataKey="budget_utilization_pct" name="Budget Used %" fill="#EA580C" radius={[3, 3, 0, 0]} />
                )}
              </BarChart>
            </ResponsiveContainer>
          </div>
        </Card>

        <Card className="lg:col-span-5">
          <CardHeader
            title="Project Risk Breakdown"
            subtitle="Delay risk bands by schedule, crew, stock & spend"
            action={
              <Link href="/intelligence" className="flex items-center gap-1 text-[11px] text-accent hover:underline">
                Details <ArrowUpRight className="h-3 w-3" />
              </Link>
            }
          />
          <div className="h-72 p-4 flex flex-col">
            <ResponsiveContainer width="100%" height="80%">
              <PieChart>
                <Pie
                  data={data.risk_distribution}
                  dataKey="count"
                  nameKey="level"
                  cx="50%"
                  cy="50%"
                  innerRadius={52}
                  outerRadius={80}
                  paddingAngle={3}
                >
                  {data.risk_distribution.map((entry: any) => (
                    <Cell key={entry.level} fill={RISK_COLORS[entry.level] || "#71717A"} />
                  ))}
                </Pie>
                <Tooltip contentStyle={tooltipStyle} />
              </PieChart>
            </ResponsiveContainer>
            <div className="flex flex-wrap justify-center gap-3 text-[11px]">
              {data.risk_distribution.map((r: any) => (
                <div key={r.level} className="flex items-center gap-1.5">
                  <span className="h-2 w-2 rounded-full" style={{ backgroundColor: RISK_COLORS[r.level] }} />
                  <span className="text-text-secondary">
                    {r.level}: <strong className="font-mono text-text-primary">{r.count}</strong>
                  </span>
                </div>
              ))}
            </div>
          </div>
        </Card>
      </div>

      {/* Charts Row 2 */}
      <div className="mt-4 grid grid-cols-1 gap-4 lg:grid-cols-12">
        {data.finance_visible && (
          <Card className="lg:col-span-6">
            <CardHeader
              title="Monthly Spending Trend"
              subtitle="Approved & paid expenses by category"
              action={
                <Link href="/finance" className="flex items-center gap-1 text-[11px] text-accent hover:underline">
                  Ledger <ArrowUpRight className="h-3 w-3" />
                </Link>
              }
            />
            <div className="h-64 p-4">
              <ResponsiveContainer width="100%" height="100%">
                <LineChart data={data.monthly_spend_trends}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#E5E7EB" vertical={false} />
                  <XAxis dataKey="month" tick={{ fill: "#4B5563", fontSize: 11 }} axisLine={false} tickLine={false} />
                  <YAxis tickFormatter={(v) => `${(v / 1e7).toFixed(1)}Cr`} tick={{ fill: "#6B7280", fontSize: 11 }} axisLine={false} tickLine={false} />
                  <Tooltip contentStyle={tooltipStyle} formatter={(v: any) => formatINR(Number(v), true)} />
                  <Legend wrapperStyle={{ fontSize: 11 }} />
                  <Line type="monotone" dataKey="actual" name="Total Actual" stroke="#EA580C" strokeWidth={2} dot={{ r: 3 }} />
                  <Line type="monotone" dataKey="material" name="Material" stroke="#0284C7" strokeWidth={1.5} dot={false} />
                  <Line type="monotone" dataKey="labor" name="Labor" stroke="#059669" strokeWidth={1.5} dot={false} />
                </LineChart>
              </ResponsiveContainer>
            </div>
          </Card>
        )}

        <Card className={data.finance_visible ? "lg:col-span-6" : "lg:col-span-12"}>
          <CardHeader
            title="Site Crew Coverage"
            subtitle="Assigned headcount vs target staffing"
            action={
              <Link href="/sites" className="flex items-center gap-1 text-[11px] text-accent hover:underline">
                Sites <ArrowUpRight className="h-3 w-3" />
              </Link>
            }
          />
          <div className="h-64 p-4">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={data.site_performance}>
                <CartesianGrid strokeDasharray="3 3" stroke="#E5E7EB" vertical={false} />
                <XAxis dataKey="site_code" tick={{ fill: "#4B5563", fontSize: 11 }} axisLine={false} tickLine={false} />
                <YAxis tick={{ fill: "#6B7280", fontSize: 11 }} axisLine={false} tickLine={false} />
                <Tooltip contentStyle={tooltipStyle} />
                <Legend wrapperStyle={{ fontSize: 11 }} />
                <Bar dataKey="assigned" name="Assigned" fill="#EA580C" radius={[3, 3, 0, 0]} />
                <Bar dataKey="target" name="Target" fill="#CBD5E1" radius={[3, 3, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </Card>
      </div>

      {/* Workforce Utilization + Alerts & Timeline */}
      <div className="mt-4 grid grid-cols-1 gap-4 lg:grid-cols-12">
        <Card className="lg:col-span-6">
          <CardHeader
            title="Workforce by Trade"
            subtitle="Assigned vs available bench vs leave"
            action={
              <Link href="/workforce?availability=AVAILABLE" className="flex items-center gap-1 text-[11px] text-accent hover:underline">
                View Bench <ArrowUpRight className="h-3 w-3" />
              </Link>
            }
          />
          <div className="h-64 p-4">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={data.workforce_utilization} layout="vertical" margin={{ left: 28 }}>
                <CartesianGrid strokeDasharray="3 3" stroke="#E5E7EB" horizontal={false} />
                <XAxis type="number" tick={{ fill: "#6B7280", fontSize: 10 }} axisLine={false} tickLine={false} />
                <YAxis dataKey="skill" type="category" width={115} tick={{ fill: "#4B5563", fontSize: 10 }} axisLine={false} tickLine={false} />
                <Tooltip contentStyle={tooltipStyle} />
                <Bar dataKey="assigned" stackId="a" name="Assigned" fill="#0284C7" />
                <Bar dataKey="available" stackId="a" name="Available" fill="#059669" />
                <Bar dataKey="unavailable" stackId="a" name="Leave/Unavail" fill="#DC2626" radius={[0, 3, 3, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </Card>

        <Card className="lg:col-span-3">
          <CardHeader
            title="Material Shortage Alerts"
            subtitle="Net available below minimum"
            action={<AlertTriangle className="h-4 w-4 text-red-600" />}
          />
          <div className="divide-y divide-border-subtle max-h-64 overflow-y-auto">
            {data.shortage_alerts.length === 0 ? (
              <p className="p-4 text-xs text-text-muted">All inventories above safety stock.</p>
            ) : (
              data.shortage_alerts.map((s: any) => (
                <Link
                  key={s.inventory_id}
                  href="/inventory"
                  className="block px-4 py-2.5 transition-colors hover:bg-bg-hover/60"
                >
                  <div className="flex items-center justify-between gap-2">
                    <span className="text-xs font-medium text-text-primary truncate">{s.material_name}</span>
                    <Badge tone="CRITICAL">LOW</Badge>
                  </div>
                  <p className="mt-0.5 flex items-center gap-1 text-[11px] text-text-muted">
                    <MapPin className="h-3 w-3" /> {s.site_name}
                  </p>
                  <p className="mt-0.5 font-mono text-[11px] text-red-600">
                    {s.net_available} {s.unit} net / {s.min_stock_level} min
                  </p>
                </Link>
              ))
            )}
          </div>
        </Card>

        <Card className="lg:col-span-3">
          <CardHeader title="Recent Activity" subtitle="Latest logged changes" />
          <div className="divide-y divide-border-subtle max-h-64 overflow-y-auto">
            {data.activity_timeline.map((ev: any) => {
              const targetHref =
                ev.entity_type === "project" ? "/projects" :
                ev.entity_type === "site" ? "/sites" :
                ev.entity_type === "worker" ? "/workforce" :
                ev.entity_type === "workforce_requirement" ? "/allocation" :
                ev.entity_type === "attendance" ? "/attendance" :
                ev.entity_type === "inventory" || ev.entity_type === "purchase_order" ? "/inventory" :
                ev.entity_type === "equipment" ? "/equipment" :
                ev.entity_type === "expense" || ev.entity_type === "budget" ? "/finance" :
                ev.entity_type === "approval" ? "/approvals" :
                ev.entity_type === "operational_event" || ev.entity_type === "simulation_scenario" ? "/simulations" :
                "/control-tower";
              return (
                <Link
                  key={ev.id}
                  href={targetHref}
                  className="block px-4 py-2.5 transition-colors hover:bg-bg-hover/60"
                >
                  <div className="text-[11px] font-medium text-text-primary leading-snug">
                    {ev.action.replaceAll("_", " ")}
                  </div>
                  <div className="mt-0.5 text-[10px] text-text-muted">
                    {ev.actor_email} · <span className="font-mono">{ev.actor_role}</span>
                  </div>
                  <div className="mt-0.5 font-mono text-[10px] text-text-muted">
                    {formatDateTime(ev.created_at)}
                  </div>
                </Link>
              );
            })}
          </div>
        </Card>
      </div>
    </motion.div>
  );
}
