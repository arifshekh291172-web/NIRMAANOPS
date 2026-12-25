"use client";

import { useEffect } from "react";
import { useRouter } from "next/navigation";
import { useAuth } from "@/lib/auth";

export default function HomePage() {
  const { user, loading } = useAuth();
  const router = useRouter();

  useEffect(() => {
    if (!loading) {
      router.replace(user ? "/dashboard" : "/login");
    }
  }, [loading, user, router]);

  return (
    <div className="flex h-screen items-center justify-center bg-bg-canvas">
      <div className="h-7 w-7 animate-spin rounded-full border-2 border-border-strong border-t-accent" />
    </div>
  );
}
