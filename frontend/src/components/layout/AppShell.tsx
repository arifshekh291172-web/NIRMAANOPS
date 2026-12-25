"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import {
  Activity,
  BarChart3,
  Bot,
  Boxes,
  Building2,
  CalendarCheck,
  CheckSquare,
  Cpu,
  FlaskConical,
  HardHat,
  IndianRupee,
  LayoutDashboard,
  MapPin,
  Menu,
  ShieldCheck,
  Truck,
  Users,
  X,
} from "lucide-react";
import { useAuth } from "@/lib/auth";
import { cn } from "@/lib/utils";
import { Topbar } from "./Topbar";

const NAV_ITEMS = [
  { group: "Command", label: "Overview", href: "/dashboard", icon: LayoutDashboard, perm: "dashboard:read" },
  { group: "Command", label: "Control Tower", href: "/control-tower", icon: Activity, perm: "dashboard:read" },
  { group: "Operations", label: "Projects", href: "/projects", icon: Building2, perm: "projects:read" },
  { group: "Operations", label: "Sites", href: "/sites", icon: MapPin, perm: "projects:read" },
  { group: "Operations", label: "Workforce", href: "/workforce", icon: Users, perm: "workforce:read" },
  { group: "Operations", label: "Attendance", href: "/attendance", icon: CalendarCheck, perm: "attendance:read" },
  { group: "Operations", label: "Allocation Intel", href: "/allocation", icon: Cpu, perm: "allocation:read" },
  { group: "Resources", label: "Inventory", href: "/inventory", icon: Boxes, perm: "inventory:read" },
  { group: "Resources", label: "Equipment", href: "/equipment", icon: Truck, perm: "equipment:read" },
  { group: "Resources", label: "Finance", href: "/finance", icon: IndianRupee, perm: "finance:read" },
  { group: "Intelligence", label: "AI Intelligence", href: "/intelligence", icon: Bot, perm: "ai:read" },
  { group: "Intelligence", label: "Simulations", href: "/simulations", icon: FlaskConical, perm: "ai:read" },
  { group: "Governance", label: "Approvals", href: "/approvals", icon: CheckSquare, perm: "approvals:read" },
  { group: "Governance", label: "Reports", href: "/reports", icon: BarChart3, perm: "reports:read" },
  { group: "Governance", label: "Administration", href: "/admin", icon: ShieldCheck, perm: "admin:manage" },
];

export function AppShell({ children }: { children: React.ReactNode }) {
  const { user, loading, hasPermission } = useAuth();
  const pathname = usePathname();
  const router = useRouter();
  const [mobileOpen, setMobileOpen] = useState(false);

  useEffect(() => {
    if (!loading && !user) {
      router.replace("/login");
    }
  }, [loading, user, router]);

  useEffect(() => {
    setMobileOpen(false);
  }, [pathname]);

  if (loading || !user) {
    return (
      <div className="flex h-screen items-center justify-center bg-bg-canvas">
        <div className="flex flex-col items-center gap-3">
          <div className="h-8 w-8 animate-spin rounded-full border-2 border-border-strong border-t-accent" />
          <p className="font-mono text-xs text-text-muted">Loading NIRMAANOPS workspace…</p>
        </div>
      </div>
    );
  }

  const visible = NAV_ITEMS.filter((it) => hasPermission(it.perm));
  const groups = Array.from(new Set(visible.map((i) => i.group)));

  const sidebarContent = (
    <div className="flex h-full flex-col bg-bg-surface">
      <div className="flex h-14 items-center gap-2.5 border-b border-border-subtle px-4">
        <div className="flex h-7 w-7 items-center justify-center rounded-md bg-accent/15 border border-accent/30 text-accent">
          <HardHat className="h-4 w-4" />
        </div>
        <div className="min-w-0 flex-1">
          <div className="text-sm font-semibold tracking-tight text-text-primary leading-none">
            NIRMAAN<span className="text-accent">OPS</span>
          </div>
          <div className="mt-0.5 text-[10px] font-mono uppercase tracking-widest text-text-muted">
            Enterprise ERP
          </div>
        </div>
        <button className="lg:hidden text-text-muted" onClick={() => setMobileOpen(false)}>
          <X className="h-4 w-4" />
        </button>
      </div>

      <nav className="flex-1 overflow-y-auto px-2.5 py-3 space-y-4">
        {groups.map((grp) => (
          <div key={grp}>
            <div className="mb-1 px-2.5 text-[10px] font-semibold uppercase tracking-wider text-text-muted">
              {grp}
            </div>
            <div className="space-y-0.5">
              {visible
                .filter((i) => i.group === grp)
                .map((item) => {
                  const Icon = item.icon;
                  const active = pathname === item.href || pathname.startsWith(item.href + "/");
                  return (
                    <Link
                      key={item.href}
                      href={item.href}
                      className={cn(
                        "flex items-center gap-2.5 rounded-md px-2.5 py-1.5 text-xs font-medium transition-colors",
                        active
                          ? "bg-accent/14 text-accent border border-accent/20"
                          : "text-text-secondary hover:bg-bg-hover hover:text-text-primary border border-transparent"
                      )}
                    >
                      <Icon className="h-3.5 w-3.5 shrink-0" />
                      <span className="truncate">{item.label}</span>
                    </Link>
                  );
                })}
            </div>
          </div>
        ))}
      </nav>

      <div className="border-t border-border-subtle p-3">
        <div className="rounded-md border border-border-subtle bg-bg-canvas px-2.5 py-2">
          <div className="flex items-center gap-2">
            <span className="h-1.5 w-1.5 rounded-full bg-emerald-400" />
            <span className="text-[10px] font-mono uppercase tracking-wider text-text-muted">
              SENSE → ACT → MONITOR
            </span>
          </div>
          <p className="mt-1 truncate text-[11px] font-medium text-text-primary">
            {user.organization_name}
          </p>
        </div>
      </div>
    </div>
  );

  return (
    <div className="flex h-screen w-full overflow-hidden bg-bg-canvas">
      {/* Desktop sidebar */}
      <aside className="hidden w-56 shrink-0 border-r border-border-subtle lg:block">
        {sidebarContent}
      </aside>

      {/* Mobile drawer */}
      {mobileOpen && (
        <div className="fixed inset-0 z-50 flex lg:hidden">
          <div className="w-60 border-r border-border-subtle">{sidebarContent}</div>
          <div className="flex-1 bg-black/60" onClick={() => setMobileOpen(false)} />
        </div>
      )}

      {/* Main area */}
      <div className="flex min-w-0 flex-1 flex-col overflow-hidden">
        <Topbar onOpenMobileMenu={() => setMobileOpen(true)} />
        <main className="flex-1 overflow-y-auto px-4 py-5 lg:px-6">
          <div className="mx-auto max-w-[1440px]">{children}</div>
        </main>
      </div>
    </div>
  );
}
