"use client";

import React, { useCallback, useEffect, useState } from "react";
import { Check, Eye, X } from "lucide-react";
import { toast } from "sonner";
import { apiFetch } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { formatDateTime, formatINR } from "@/lib/utils";
import { Badge, Button, Card, Input, PageHeader } from "@/components/ui/primitives";

export default function ApprovalsPage() {
  const { hasPermission } = useAuth();
  const [items, setItems] = useState<any[]>([]);
  const [filter, setFilter] = useState("");
  const [notesById, setNotesById] = useState<Record<string, string>>({});

  const load = useCallback(() => {
    apiFetch<any[]>(`/approvals${filter ? `?status=${filter}` : ""}`)
      .then(setItems)
      .catch((e) => toast.error(e.message));
  }, [filter]);

  useEffect(() => {
    load();
  }, [load]);

  const decide = async (id: string, status: "UNDER_REVIEW" | "APPROVED" | "REJECTED") => {
    try {
      const res = await apiFetch(`/approvals/${id}/decide`, {
        method: "POST",
        body: JSON.stringify({ status, decision_notes: notesById[id] || `Marked ${status} from Approvals Center` }),
      });
      toast.success(
        `Updated to ${res.status}` +
          (res.execution ? ` · linked records updated` : "")
      );
      load();
    } catch (err: any) {
      toast.error(err.message);
    }
  };

  return (
    <div>
      <PageHeader
        title="Approvals"
        subtitle="Review pending transfers, purchase orders, and expenses. Approving updates the linked records right away."
        actions={
          <div className="flex gap-1.5">
            {["", "REQUESTED", "UNDER_REVIEW", "APPROVED", "REJECTED"].map((st) => (
              <Button
                key={st || "all"}
                size="sm"
                variant={filter === st ? "primary" : "secondary"}
                onClick={() => setFilter(st)}
              >
                {st || "All"}
              </Button>
            ))}
          </div>
        }
      />

      <div className="space-y-3">
        {items.length === 0 && (
          <Card className="p-8 text-center text-xs text-text-muted">
            No requests matching this filter.
          </Card>
        )}
        {items.map((a) => (
          <Card key={a.id} className="p-4">
            <div className="flex flex-wrap items-start justify-between gap-3">
              <div>
                <div className="flex flex-wrap items-center gap-2">
                  <span className="font-mono text-[11px] text-accent">{a.request_code}</span>
                  <Badge tone="INFO">{a.request_type.replaceAll("_", " ")}</Badge>
                  <Badge tone={a.status}>{a.status}</Badge>
                </div>
                <h3 className="mt-1.5 text-sm font-semibold text-text-primary">{a.title}</h3>
                <p className="mt-0.5 text-xs text-text-secondary">{a.description}</p>
                <div className="mt-2 flex flex-wrap gap-4 text-[11px] text-text-muted">
                  <span>Requester: <strong className="text-text-primary">{a.requester_name}</strong></span>
                  {a.project_name && <span>Project: <strong className="text-text-primary">{a.project_name}</strong></span>}
                  <span>Submitted: <span className="font-mono">{formatDateTime(a.created_at)}</span></span>
                </div>
                {a.supporting_explanation && (
                  <p className="mt-2 rounded border border-border-subtle bg-bg-canvas px-2.5 py-1.5 text-[11px] text-text-secondary">
                    {a.supporting_explanation}
                  </p>
                )}
              </div>

              <div className="text-right font-mono">
                <div className="text-[10px] text-text-muted">Financial Impact</div>
                <div className="text-lg font-semibold text-text-primary">{formatINR(a.financial_impact, true)}</div>
              </div>
            </div>

            {/* Decision History Trail */}
            {a.history?.length > 0 && (
              <div className="mt-3 flex flex-wrap gap-2 border-t border-border-subtle pt-2.5 text-[10px] font-mono text-text-muted">
                {a.history.map((h: any, i: number) => (
                  <span key={i} className="rounded bg-bg-canvas border border-border-subtle px-2 py-0.5">
                    {h.from_status ? `${h.from_status} → ` : ""}{h.to_status} ({h.actor_name})
                  </span>
                ))}
              </div>
            )}

            {hasPermission("approvals:decide") && !["APPROVED", "REJECTED"].includes(a.status) && (
              <div className="mt-3 flex flex-wrap items-center gap-2 border-t border-border-subtle pt-3">
                <Input
                  placeholder="Add decision notes (optional)…"
                  value={notesById[a.id] || ""}
                  onChange={(e) => setNotesById({ ...notesById, [a.id]: e.target.value })}
                  className="max-w-sm h-8"
                />
                {a.status === "REQUESTED" && (
                  <Button size="sm" variant="secondary" onClick={() => decide(a.id, "UNDER_REVIEW")}>
                    <Eye className="h-3.5 w-3.5" /> Under Review
                  </Button>
                )}
                <Button size="sm" variant="success" onClick={() => decide(a.id, "APPROVED")}>
                  <Check className="h-3.5 w-3.5" /> Approve
                </Button>
                <Button size="sm" variant="danger" onClick={() => decide(a.id, "REJECTED")}>
                  <X className="h-3.5 w-3.5" /> Reject
                </Button>
              </div>
            )}
          </Card>
        ))}
      </div>
    </div>
  );
}
