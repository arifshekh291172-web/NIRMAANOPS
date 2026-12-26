"use client";

import React, { useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import { useForm } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import { z } from "zod";
import { ArrowRight, ExternalLink, HardHat, Shield, Users } from "lucide-react";
import { toast } from "sonner";
import { API_BASE, apiFetch } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { ThemeToggle } from "@/lib/theme";
import { Button, Input } from "@/components/ui/primitives";

const loginSchema = z.object({
  email: z.string().email("Enter a valid work email"),
  password: z.string().min(4, "Password required"),
});

type LoginValues = z.infer<typeof loginSchema>;

export default function LoginPage() {
  const { login, user } = useAuth();
  const router = useRouter();
  const [directory, setDirectory] = useState<any[]>([]);
  const [submitting, setSubmitting] = useState(false);

  const {
    register,
    handleSubmit,
    setValue,
    formState: { errors },
  } = useForm<LoginValues>({
    resolver: zodResolver(loginSchema),
    defaultValues: { email: "director@nirmaanops.demo", password: "" },
  });

  useEffect(() => {
    if (user) router.replace("/dashboard");
  }, [user, router]);

  useEffect(() => {
    apiFetch<any[]>("/auth/demo-directory", {}, false)
      .then(setDirectory)
      .catch(() => {});
  }, []);

  const onSubmit = async (values: LoginValues) => {
    setSubmitting(true);
    try {
      await login(values.email, values.password);
      toast.success("Authenticated to NIRMAANOPS");
      router.replace("/dashboard");
    } catch (err: any) {
      toast.error(err.message || "Sign in failed");
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="grid min-h-screen grid-cols-1 bg-bg-canvas lg:grid-cols-12">
      {/* Left Brand Panel — crisp surface adapts to Light/Dark */}
      <div className="relative hidden flex-col justify-between border-r border-border-subtle bg-bg-surface p-10 lg:col-span-6 lg:flex">
        <div>
          <div className="flex items-center gap-3">
            <div className="flex h-10 w-10 items-center justify-center rounded-lg border border-orange-200 bg-orange-50 text-accent dark:border-orange-500/30 dark:bg-orange-500/15">
              <HardHat className="h-5 w-5" />
            </div>
            <div>
              <div className="text-lg font-bold tracking-tight">
                NIRMAAN<span className="text-accent">OPS</span>
              </div>
              <div className="font-mono text-[10px] uppercase tracking-wider text-text-muted">
                Construction Operations Suite
              </div>
            </div>
          </div>

          <h1 className="mt-14 max-w-lg text-4xl font-semibold tracking-tight text-text-primary leading-tight">
            One workspace for crews, sites, stock, and project budgets.
          </h1>
          <p className="mt-4 max-w-md text-sm leading-relaxed text-text-secondary">
            Track daily attendance, prevent double-booked shifts, keep material stocks from running
            dry, and review cost impacts before signing off on site transfers or purchase orders.
          </p>

          <div className="mt-10 grid max-w-lg grid-cols-2 gap-3">
            {[
              { label: "Active Dataset", value: "5 Projects · 8 Sites" },
              { label: "Workforce Roster", value: "100 Workers · 12 Trades" },
              { label: "Cost Controls", value: "Actual vs Estimate Ledger" },
              { label: "Access Control", value: "7 Roles · Audit Logged" },
            ].map((stat) => (
              <div
                key={stat.label}
                className="rounded-md border border-border-subtle bg-bg-canvas px-3.5 py-3"
              >
                <div className="text-[10px] font-mono uppercase tracking-wider text-text-muted">
                  {stat.label}
                </div>
                <div className="mt-1 text-xs font-medium text-text-primary">{stat.value}</div>
              </div>
            ))}
          </div>
        </div>

        <div className="flex flex-wrap items-center justify-between gap-3 border-t border-border-subtle pt-5 text-[11px] font-mono text-text-muted">
          <div className="flex items-center gap-4">
            <a
              href="https://github.com/arifshekh291172-web/NIRMAANOPS"
              target="_blank"
              rel="noopener noreferrer"
              className="inline-flex items-center gap-1 hover:text-text-primary"
            >
              GitHub <ExternalLink className="h-3 w-3" />
            </a>
            <a
              href={`${API_BASE.replace(/\/api\/v1\/?$/, "")}/docs`}
              target="_blank"
              rel="noopener noreferrer"
              className="inline-flex items-center gap-1 hover:text-text-primary"
            >
              API Docs <ExternalLink className="h-3 w-3" />
            </a>
            <a
              href="https://render.com/deploy?repo=https://github.com/arifshekh291172-web/NIRMAANOPS"
              target="_blank"
              rel="noopener noreferrer"
              className="inline-flex items-center gap-1 hover:text-accent"
            >
              Deploy on Render <ExternalLink className="h-3 w-3" />
            </a>
          </div>
          <span className="flex items-center gap-1.5 text-emerald-700">
            <Shield className="h-3.5 w-3.5" /> Role-protected session
          </span>
        </div>
      </div>

      {/* Right Sign-in Panel */}
      <div className="relative flex flex-col items-center justify-center px-6 py-12 lg:col-span-6">
        <div className="absolute right-5 top-5">
          <ThemeToggle />
        </div>
        <div className="w-full max-w-md rounded-xl border border-border-subtle bg-bg-surface p-8 shadow-[0_2px_12px_rgba(15,23,42,0.06)]">
          <div className="mb-8">
            <h2 className="text-xl font-semibold tracking-tight text-text-primary">
              Sign in
            </h2>
            <p className="mt-1 text-xs text-text-secondary">
              Use your work email and password, or select a sample role below (default password:{" "}
              <code className="font-mono text-accent">Nirmaan@2026</code>).
            </p>
          </div>

          <form onSubmit={handleSubmit(onSubmit)} className="space-y-4">
            <div>
              <label className="mb-1.5 block text-[11px] font-medium uppercase tracking-wider text-text-muted">
                Work Email
              </label>
              <Input type="email" placeholder="director@nirmaanops.demo" {...register("email")} />
              {errors.email && (
                <p className="mt-1 text-[11px] text-red-400">{errors.email.message}</p>
              )}
            </div>
            <div>
              <label className="mb-1.5 block text-[11px] font-medium uppercase tracking-wider text-text-muted">
                Password
              </label>
              <Input type="password" placeholder="Enter your password" {...register("password")} />
              {errors.password && (
                <p className="mt-1 text-[11px] text-red-400">{errors.password.message}</p>
              )}
            </div>

            <Button type="submit" size="lg" className="w-full" disabled={submitting}>
              {submitting ? "Signing in…" : "Enter Platform"}
              <ArrowRight className="h-4 w-4" />
            </Button>
          </form>

          {directory.length > 0 && (
            <div className="mt-8 border-t border-border-subtle pt-6">
              <div className="mb-3 flex items-center gap-1.5 text-[11px] font-semibold uppercase tracking-wider text-text-muted">
                <Users className="h-3.5 w-3.5" /> Role Accounts (click to populate email)
              </div>
              <div className="grid grid-cols-1 gap-1.5 sm:grid-cols-2">
                {directory.map((acct) => (
                  <button
                    key={acct.email}
                    type="button"
                    onClick={() => setValue("email", acct.email, { shouldValidate: true })}
                    className="rounded-md border border-border-subtle bg-bg-elevated px-2.5 py-2 text-left transition-colors hover:border-orange-300 hover:bg-orange-50/50 dark:hover:border-orange-500/40 dark:hover:bg-orange-500/10"
                  >
                    <div className="text-[11px] font-medium text-text-primary">
                      {acct.role_display}
                    </div>
                    <div className="truncate font-mono text-[10px] text-text-muted">
                      {acct.email}
                    </div>
                  </button>
                ))}
              </div>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
