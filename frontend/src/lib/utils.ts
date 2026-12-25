import { type ClassValue, clsx } from "clsx";
import { twMerge } from "tailwind-merge";

export function cn(...inputs: ClassValue[]) {
  return twMerge(clsx(inputs));
}

export function formatINR(value: number | null | undefined, compact = false): string {
  if (value === null || value === undefined || Number.isNaN(value)) return "—";
  if (compact) {
    const abs = Math.abs(value);
    const sign = value < 0 ? "-" : "";
    if (abs >= 1e7) return `${sign}₹${(abs / 1e7).toFixed(2)} Cr`;
    if (abs >= 1e5) return `${sign}₹${(abs / 1e5).toFixed(2)} L`;
    if (abs >= 1e3) return `${sign}₹${(abs / 1e3).toFixed(1)} K`;
    return `${sign}₹${abs.toFixed(0)}`;
  }
  return new Intl.NumberFormat("en-IN", {
    style: "currency",
    currency: "INR",
    maximumFractionDigits: 0,
  }).format(value);
}

export function formatDate(iso: string | null | undefined): string {
  if (!iso) return "—";
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return iso;
  return d.toLocaleDateString("en-IN", { day: "2-digit", month: "short", year: "numeric" });
}

export function formatDateTime(iso: string | null | undefined): string {
  if (!iso) return "—";
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return iso;
  return d.toLocaleString("en-IN", {
    day: "2-digit",
    month: "short",
    hour: "2-digit",
    minute: "2-digit",
  });
}

export function statusTone(status: string): string {
  const s = status?.toUpperCase() || "";
  if (["ACTIVE", "APPROVED", "COMPLETED", "PAID", "AVAILABLE", "PRESENT", "FULFILLED", "LOW", "RECEIVED", "SUCCESS", "IN_USE", "OK"].includes(s)) {
    return "bg-emerald-50 text-emerald-700 border-emerald-200";
  }
  if (["HIGH", "CRITICAL", "DELAYED", "BREAKDOWN", "REJECTED", "OVERDUE", "ABSENT", "SICK", "UNAVAILABLE", "SHORTAGE"].includes(s)) {
    return "bg-red-50 text-red-700 border-red-200";
  }
  if (["MEDIUM", "PENDING", "UNDER_REVIEW", "REQUESTED", "ON_HOLD", "MAINTENANCE", "HALF_DAY", "PARTIAL", "PARTIALLY_FILLED", "WARNING", "IDLE", "TIGHT", "OPEN", "SCHEDULED", "COMMITTED"].includes(s)) {
    return "bg-amber-50 text-amber-800 border-amber-200";
  }
  if (["ASSIGNED", "IN_PROGRESS", "OVERTIME", "PLANNED", "UPCOMING", "INFO"].includes(s)) {
    return "bg-sky-50 text-sky-700 border-sky-200";
  }
  return "bg-slate-100 text-slate-700 border-slate-200";
}
