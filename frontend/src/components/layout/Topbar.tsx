"use client";

import React, { useEffect, useRef, useState } from "react";
import { useRouter } from "next/navigation";
import { Bell, Calendar, LogOut, Menu, Search } from "lucide-react";
import { apiFetch } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { useFilters } from "@/lib/filters";
import { ThemeToggle } from "@/lib/theme";
import { formatDateTime } from "@/lib/utils";

export function Topbar({ onOpenMobileMenu }: { onOpenMobileMenu: () => void }) {
  const { user, logout, hasPermission } = useAuth();
  const { projectId, setProjectId } = useFilters();
  const router = useRouter();

  const [projects, setProjects] = useState<{ id: string; code: string; name: string }[]>([]);
  const [notifs, setNotifs] = useState<any[]>([]);
  const [notifOpen, setNotifOpen] = useState(false);
  const [searchQ, setSearchQ] = useState("");
  const [searchRes, setSearchRes] = useState<any | null>(null);
  const searchBoxRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (!user) return;
    if (hasPermission("projects:read")) {
      apiFetch<any[]>("/projects").then(setProjects).catch(() => {});
    }
    apiFetch<any[]>("/notifications").then(setNotifs).catch(() => {});
  }, [user, hasPermission]);

  useEffect(() => {
    const handler = (e: MouseEvent) => {
      if (searchBoxRef.current && !searchBoxRef.current.contains(e.target as Node)) {
        setSearchRes(null);
      }
    };
    document.addEventListener("mousedown", handler);
    return () => document.removeEventListener("mousedown", handler);
  }, []);

  useEffect(() => {
    const q = searchQ.trim();
    if (!q) {
      setSearchRes(null);
      return;
    }
    const timer = setTimeout(() => {
      apiFetch(`/search?q=${encodeURIComponent(q)}`).then(setSearchRes).catch(() => {});
    }, 220);
    return () => clearTimeout(timer);
  }, [searchQ]);

  const unreadCount = notifs.filter((n) => !n.is_read).length;

  const markRead = async (n: any) => {
    await apiFetch(`/notifications/${n.id}/read`, { method: "POST" }).catch(() => {});
    setNotifs((prev) => prev.map((x) => (x.id === n.id ? { ...x, is_read: true } : x)));
    if (n.link_url) {
      setNotifOpen(false);
      router.push(n.link_url);
    }
  };

  const todayLabel = new Date().toLocaleDateString("en-IN", {
    weekday: "short",
    day: "2-digit",
    month: "short",
    year: "numeric",
  });

  return (
    <header className="flex h-14 shrink-0 items-center justify-between gap-3 border-b border-border-subtle bg-bg-surface px-4">
      <div className="flex items-center gap-3 min-w-0 flex-1">
        <button
          onClick={onOpenMobileMenu}
          className="rounded-md p-1.5 text-text-secondary hover:bg-bg-hover lg:hidden"
        >
          <Menu className="h-4 w-4" />
        </button>

        {/* Global Search */}
        <div ref={searchBoxRef} className="relative w-full max-w-xs hidden sm:block">
          <Search className="pointer-events-none absolute left-2.5 top-2.5 h-3.5 w-3.5 text-text-muted" />
          <input
            value={searchQ}
            onChange={(e) => setSearchQ(e.target.value)}
            placeholder="Search projects, sites, workers, SKU…"
            className="h-8 w-full rounded-md border border-border-subtle bg-bg-canvas pl-8 pr-3 text-xs text-text-primary placeholder:text-text-muted focus:border-accent focus:outline-none"
          />
          {searchRes && (
            <div className="absolute left-0 top-10 z-50 w-80 rounded-lg border border-border-strong bg-bg-surface p-2 shadow-lg">
              {["projects", "sites", "workers", "materials"].map((group) => {
                const list = searchRes[group] || [];
                if (!list.length) return null;
                return (
                  <div key={group} className="mb-2 last:mb-0">
                    <div className="px-2 py-1 text-[10px] font-semibold uppercase tracking-wider text-text-muted">
                      {group}
                    </div>
                    {list.map((hit: any) => (
                      <button
                        key={hit.id}
                        onClick={() => {
                          setSearchQ("");
                          setSearchRes(null);
                          router.push(hit.href);
                        }}
                        className="block w-full rounded px-2 py-1.5 text-left text-xs text-text-primary hover:bg-bg-hover"
                      >
                        {hit.label}
                      </button>
                    ))}
                  </div>
                );
              })}
              {!["projects", "sites", "workers", "materials"].some(
                (g) => (searchRes[g] || []).length > 0
              ) && (
                <div className="px-2 py-3 text-center text-xs text-text-muted">
                  No matches found.
                </div>
              )}
            </div>
          )}
        </div>

        {/* Project Filter Selector */}
        {projects.length > 0 && (
          <select
            value={projectId}
            onChange={(e) => setProjectId(e.target.value)}
            className="h-8 max-w-[200px] rounded-md border border-border-subtle bg-bg-canvas px-2 text-xs text-text-primary focus:border-accent focus:outline-none"
            title="Global Project Filter"
          >
            <option value="">All Projects</option>
            {projects.map((p) => (
              <option key={p.id} value={p.id}>
                {p.code} · {p.name}
              </option>
            ))}
          </select>
        )}
      </div>

      <div className="flex items-center gap-2.5">
        <div className="hidden items-center gap-1.5 text-[11px] font-mono text-text-muted md:flex">
          <Calendar className="h-3.5 w-3.5" />
          {todayLabel}
        </div>

        {/* Light / Dark Mode Toggle (available to all users) */}
        <ThemeToggle />

        {/* Notification Center */}
        <div className="relative">
          <button
            onClick={() => setNotifOpen((v) => !v)}
            className="relative flex h-8 w-8 items-center justify-center rounded-md border border-border-subtle bg-bg-canvas text-text-secondary hover:bg-bg-hover hover:text-text-primary"
            title="Notifications"
          >
            <Bell className="h-3.5 w-3.5" />
            {unreadCount > 0 && (
              <span className="absolute -right-1 -top-1 flex h-4 min-w-4 items-center justify-center rounded-full bg-accent px-1 text-[9px] font-bold text-white">
                {unreadCount}
              </span>
            )}
          </button>

          {notifOpen && (
            <div className="absolute right-0 top-10 z-50 w-80 rounded-lg border border-border-strong bg-bg-surface shadow-lg">
              <div className="flex items-center justify-between border-b border-border-subtle px-3 py-2">
                <span className="text-xs font-semibold text-text-primary">Operational Alerts</span>
                <span className="text-[10px] font-mono text-text-muted">{unreadCount} unread</span>
              </div>
              <div className="max-h-80 overflow-y-auto divide-y divide-border-subtle">
                {notifs.length === 0 ? (
                  <p className="p-4 text-center text-xs text-text-muted">No alerts right now.</p>
                ) : (
                  notifs.map((n) => (
                    <button
                      key={n.id}
                      onClick={() => markRead(n)}
                      className={`block w-full px-3 py-2.5 text-left transition-colors hover:bg-bg-hover ${
                        n.is_read ? "opacity-65" : ""
                      }`}
                    >
                      <div className="flex items-center justify-between gap-2">
                        <span className="text-xs font-medium text-text-primary truncate">
                          {n.title}
                        </span>
                        {n.is_simulated && (
                          <span className="rounded bg-amber-500/15 px-1 text-[9px] font-mono text-amber-400">
                            SIM
                          </span>
                        )}
                      </div>
                      <p className="mt-0.5 text-[11px] text-text-secondary line-clamp-2">
                        {n.message}
                      </p>
                      <p className="mt-1 text-[10px] font-mono text-text-muted">
                        {formatDateTime(n.created_at)}
                      </p>
                    </button>
                  ))
                )}
              </div>
            </div>
          )}
        </div>

        {/* User profile & Logout */}
        <div className="flex items-center gap-2 border-l border-border-subtle pl-2.5">
          <div className="hidden text-right sm:block">
            <div className="text-xs font-medium text-text-primary leading-none">
              {user?.full_name}
            </div>
            <div className="mt-0.5 text-[10px] font-mono text-accent">
              {user?.role_display}
            </div>
          </div>
          <button
            onClick={logout}
            title="Sign out"
            className="flex h-8 w-8 items-center justify-center rounded-md border border-border-subtle bg-bg-elevated text-text-secondary hover:border-red-200 hover:bg-red-50 hover:text-red-600"
          >
            <LogOut className="h-3.5 w-3.5" />
          </button>
        </div>
      </div>
    </header>
  );
}
