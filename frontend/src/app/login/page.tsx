"use client";

import React, { useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import { useForm } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import { z } from "zod";
import { ArrowRight, HardHat, Shield, Users } from "lucide-react";
import { toast } from "sonner";
import { apiFetch } from "@/lib/api";
import { useAuth } from "@/lib/auth";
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
      {/* Left Enterprise Brand Panel */}
      <div className="relative hidden flex-col justify-between border-r border-border-subtle bg-bg-surface p-10 lg:col-span-6 lg:flex">
        <div>
          <div className="flex items-center gap-3">
            <div className="flex h-10 w-10 items-center justify-center rounded-lg border border-accent/35 bg-accent/15 text-accent">
              <HardHat className="h-5 w-5" />
            </div>
            <div>
              <div className="text-lg font-bold tracking-tight">
                NIRMAAN<span className="text-accent">OPS</span>
              </div>
              <div className="font-mono text-[10px] uppercase tracking-widest text-text-muted">
                PS-03 · Enterprise Construction Intelligence
              </div>
            </div>
          </div>

          <h1 className="mt-14 max-w-lg text-4xl font-semibold tracking-tight text-text-primary leading-tight">
            Connected operations intelligence for multi-site construction.
          </h1>
          <p className="mt-4 max-w-md text-sm leading-relaxed text-text-secondary">
            Unifies workforce scheduling, smart allocation, inventory ledgers, financial controls,
            delay-risk ML, isolated what-if simulations, and executive approval governance in a
            single operational core.
          </p>

          <div className="mt-10 grid max-w-lg grid-cols-2 gap-3">
            {[
              { label: "Decision Loop", value: "SENSE → ACT → MONITOR" },
              { label: "Initial Fleet", value: "100 Workers · 8 Sites" },
              { label: "AI Stack", value: "Ridge · IsolationForest" },
              { label: "Governance", value: "7-Role Backend RBAC" },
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

        <div className="flex items-center justify-between border-t border-border-subtle pt-5 text-[11px] font-mono text-text-muted">
          <span>Bharat InfraBuild Pvt. Ltd. (Demo Org)</span>
          <span className="flex items-center gap-1.5 text-emerald-400">
            <Shield className="h-3.5 w-3.5" /> JWT + Rotating Refresh + RBAC
          </span>
        </div>
      </div>

      {/* Right Sign-in Panel */}
      <div className="flex flex-col items-center justify-center px-6 py-12 lg:col-span-6">
        <div className="w-full max-w-md">
          <div className="mb-8">
            <h2 className="text-xl font-semibold tracking-tight text-text-primary">
              Sign in to Command Center
            </h2>
            <p className="mt-1 text-xs text-text-secondary">
              Enter credentials or pick a seeded role account below (demo password documented in
              README / DEMO_GUIDE: <code className="font-mono text-accent">Nirmaan@2026</code>).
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
                    className="rounded-md border border-border-subtle bg-bg-surface px-2.5 py-2 text-left transition-colors hover:border-accent/50 hover:bg-bg-elevated"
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
