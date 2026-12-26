import React from "react";
import Link from "next/link";
import { ArrowUpRight } from "lucide-react";
import { cn, statusTone } from "@/lib/utils";

export function Card({
  className,
  children,
}: {
  className?: string;
  children: React.ReactNode;
}) {
  return (
    <div
      className={cn(
        "rounded-lg border border-border-subtle bg-bg-surface shadow-[0_1px_2px_rgba(15,23,42,0.04)]",
        className
      )}
    >
      {children}
    </div>
  );
}

export function CardHeader({
  title,
  subtitle,
  action,
  className,
}: {
  title: string;
  subtitle?: string;
  action?: React.ReactNode;
  className?: string;
}) {
  return (
    <div
      className={cn(
        "flex items-start justify-between gap-4 border-b border-border-subtle px-4 py-3",
        className
      )}
    >
      <div>
        <h3 className="text-sm font-medium tracking-tight text-text-primary">{title}</h3>
        {subtitle && <p className="mt-0.5 text-xs text-text-muted">{subtitle}</p>}
      </div>
      {action && <div className="shrink-0">{action}</div>}
    </div>
  );
}

export function Badge({
  children,
  tone,
  className,
}: {
  children: React.ReactNode;
  tone?: string;
  className?: string;
}) {
  return (
    <span
      className={cn(
        "inline-flex items-center gap-1 rounded border px-1.5 py-0.5 text-[11px] font-medium uppercase tracking-wide whitespace-nowrap",
        tone ? statusTone(tone) : "bg-slate-100 text-slate-700 border-slate-200 dark:bg-slate-700/40 dark:text-slate-200 dark:border-slate-600/50",
        className
      )}
    >
      {children}
    </span>
  );
}

export function Button({
  variant = "primary",
  size = "md",
  className,
  ...props
}: React.ButtonHTMLAttributes<HTMLButtonElement> & {
  variant?: "primary" | "secondary" | "ghost" | "danger" | "success";
  size?: "sm" | "md" | "lg";
}) {
  const styles = {
    primary: "bg-accent text-white hover:bg-accent-hover border border-accent shadow-xs",
    secondary: "bg-bg-surface text-text-primary hover:bg-bg-hover border border-border-strong shadow-xs",
    ghost: "text-text-secondary hover:text-text-primary hover:bg-bg-hover border border-transparent",
    danger: "bg-red-50 text-red-700 hover:bg-red-100 border border-red-200 dark:bg-red-500/15 dark:text-red-400 dark:hover:bg-red-500/25 dark:border-red-500/30",
    success: "bg-emerald-50 text-emerald-700 hover:bg-emerald-100 border border-emerald-200 dark:bg-emerald-500/15 dark:text-emerald-400 dark:hover:bg-emerald-500/25 dark:border-emerald-500/30",
  };
  const sizes = {
    sm: "h-7 px-2.5 text-xs",
    md: "h-9 px-3.5 text-xs",
    lg: "h-10 px-4 text-sm",
  };
  return (
    <button
      {...props}
      className={cn(
        "inline-flex items-center justify-center gap-1.5 rounded-md font-medium transition-colors disabled:opacity-45 disabled:cursor-not-allowed",
        styles[variant],
        sizes[size],
        className
      )}
    />
  );
}

export function Input({
  className,
  ...props
}: React.InputHTMLAttributes<HTMLInputElement>) {
  return (
    <input
      {...props}
      className={cn(
        "h-9 w-full rounded-md border border-border-strong bg-bg-surface px-3 text-xs text-text-primary placeholder:text-text-muted focus:border-accent focus:outline-none focus:ring-2 focus:ring-accent/15",
        className
      )}
    />
  );
}

export function Select({
  className,
  children,
  ...props
}: React.SelectHTMLAttributes<HTMLSelectElement>) {
  return (
    <select
      {...props}
      className={cn(
        "h-9 w-full rounded-md border border-border-strong bg-bg-surface px-2.5 text-xs text-text-primary focus:border-accent focus:outline-none focus:ring-2 focus:ring-accent/15",
        className
      )}
    >
      {children}
    </select>
  );
}

export function StatCard({
  label,
  value,
  meta,
  icon: Icon,
  accent,
  href,
}: {
  label: string;
  value: string | number;
  meta?: string;
  icon?: React.ComponentType<{ className?: string }>;
  accent?: "orange" | "emerald" | "red" | "amber" | "sky";
  href?: string;
}) {
  const accentColor = {
    orange: "text-accent",
    emerald: "text-emerald-600",
    red: "text-red-600",
    amber: "text-amber-600",
    sky: "text-sky-600",
  }[accent || "orange"];

  const inner = (
    <>
      <div className="flex items-center justify-between gap-2">
        <span className="text-[11px] font-medium uppercase tracking-wider text-text-muted">
          {label}
        </span>
        <div className="flex items-center gap-1">
          {Icon && <Icon className={cn("h-3.5 w-3.5", accentColor)} />}
          {href && (
            <ArrowUpRight className="h-3 w-3 text-text-muted opacity-0 transition-opacity group-hover:opacity-100" />
          )}
        </div>
      </div>
      <div className="mt-2 font-mono text-2xl font-semibold tracking-tight text-text-primary tabular-nums">
        {value}
      </div>
      {meta && <p className="mt-1 text-[11px] text-text-secondary truncate">{meta}</p>}
    </>
  );

  if (href) {
    return (
      <Link
        href={href}
        className="group block rounded-lg border border-border-subtle bg-bg-surface px-4 py-3.5 shadow-[0_1px_2px_rgba(15,23,42,0.04)] transition-all hover:border-accent/50 hover:shadow-[0_4px_10px_rgba(15,23,42,0.06)]"
      >
        {inner}
      </Link>
    );
  }

  return (
    <div className="rounded-lg border border-border-subtle bg-bg-surface px-4 py-3.5 shadow-[0_1px_2px_rgba(15,23,42,0.04)] transition-colors hover:border-border-strong">
      {inner}
    </div>
  );
}

export function Skeleton({ className }: { className?: string }) {
  return <div className={cn("animate-pulse rounded-md bg-bg-elevated", className)} />;
}

export function EmptyState({
  title,
  description,
  icon: Icon,
  action,
}: {
  title: string;
  description: string;
  icon?: React.ComponentType<{ className?: string }>;
  action?: React.ReactNode;
}) {
  return (
    <div className="flex flex-col items-center justify-center rounded-lg border border-dashed border-border-strong bg-bg-canvas/50 px-6 py-12 text-center">
      {Icon && <Icon className="mb-3 h-7 w-7 text-text-muted" />}
      <p className="text-sm font-medium text-text-primary">{title}</p>
      <p className="mt-1 max-w-md text-xs text-text-muted">{description}</p>
      {action && <div className="mt-4">{action}</div>}
    </div>
  );
}

export function PageHeader({
  title,
  subtitle,
  badge,
  actions,
}: {
  title: string;
  subtitle: string;
  badge?: React.ReactNode;
  actions?: React.ReactNode;
}) {
  return (
    <div className="mb-5 flex flex-wrap items-end justify-between gap-3">
      <div>
        <div className="flex items-center gap-2.5">
          <h1 className="text-xl font-semibold tracking-tight text-text-primary">{title}</h1>
          {badge}
        </div>
        <p className="mt-0.5 text-xs text-text-secondary">{subtitle}</p>
      </div>
      {actions && <div className="flex flex-wrap items-center gap-2">{actions}</div>}
    </div>
  );
}

export function Modal({
  open,
  onClose,
  title,
  children,
  maxWidth = "max-w-lg",
}: {
  open: boolean;
  onClose: () => void;
  title: string;
  children: React.ReactNode;
  maxWidth?: string;
}) {
  if (!open) return null;
  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/45 p-4 backdrop-blur-[2px]">
      <div
        className={cn(
          "w-full rounded-lg border border-border-strong bg-bg-surface shadow-xl",
          maxWidth
        )}
      >
        <div className="flex items-center justify-between border-b border-border-subtle px-4 py-3">
          <h3 className="text-sm font-semibold text-text-primary">{title}</h3>
          <button
            onClick={onClose}
            className="rounded px-2 py-0.5 text-xs text-text-muted hover:bg-bg-hover hover:text-text-primary"
          >
            ✕
          </button>
        </div>
        <div className="max-h-[80vh] overflow-y-auto p-4">{children}</div>
      </div>
    </div>
  );
}
