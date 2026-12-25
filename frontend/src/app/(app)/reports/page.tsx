"use client";

import React, { useCallback, useEffect, useState } from "react";
import { Download, FileText, Printer } from "lucide-react";
import { toast } from "sonner";
import { apiFetch, downloadFile } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { useFilters } from "@/lib/filters";
import { Button, Card, CardHeader, PageHeader } from "@/components/ui/primitives";

const REPORT_TYPES = [
  { id: "projects", label: "Project Progress & Delay Risks" },
  { id: "workforce", label: "Workforce Utilization & Wages" },
  { id: "attendance", label: "30-Day Site Attendance" },
  { id: "inventory", label: "Material Inventory & Shortages" },
  { id: "equipment", label: "Equipment Fleet Status" },
  { id: "finance", label: "Budget vs Actual & Profitability", perm: "finance:read" },
];

export default function ReportsPage() {
  const { hasPermission } = useAuth();
  const { projectId } = useFilters();
  const [active, setActive] = useState("projects");
  const [report, setReport] = useState<any | null>(null);

  const load = useCallback(() => {
    const q = projectId ? `?project_id=${projectId}` : "";
    apiFetch(`/reports/${active}${q}`).then(setReport).catch((e) => toast.error(e.message));
  }, [active, projectId]);

  useEffect(() => {
    load();
  }, [load]);

  const doExport = async (format: "csv" | "pdf") => {
    try {
      const q = projectId ? `&project_id=${projectId}` : "";
      await downloadFile(`/reports/${active}/export?format=${format}${q}`, `nirmaanops-${active}.${format}`);
      toast.success(`Exported ${format.toUpperCase()} report`);
    } catch (e: any) {
      toast.error(e.message);
    }
  };

  return (
    <div>
      <PageHeader
        title="Advanced Analytics & Reporting Center"
        subtitle="Live database exports in CSV and formatted PDF, plus printable operational statements."
        actions={
          <div className="flex gap-2 no-print">
            <Button size="sm" variant="secondary" onClick={() => doExport("csv")}>
              <Download className="h-3.5 w-3.5" /> CSV
            </Button>
            <Button size="sm" variant="secondary" onClick={() => doExport("pdf")}>
              <FileText className="h-3.5 w-3.5" /> PDF
            </Button>
            <Button size="sm" onClick={() => window.print()}>
              <Printer className="h-3.5 w-3.5" /> Print
            </Button>
          </div>
        }
      />

      <div className="mb-4 flex flex-wrap gap-2 no-print">
        {REPORT_TYPES.filter((r) => !r.perm || hasPermission(r.perm)).map((rt) => (
          <Button
            key={rt.id}
            size="sm"
            variant={active === rt.id ? "primary" : "secondary"}
            onClick={() => setActive(rt.id)}
          >
            {rt.label}
          </Button>
        ))}
      </div>

      {report && (
        <Card className="overflow-x-auto">
          <CardHeader title={report.title} subtitle={`${report.row_count} live record(s)`} />
          <table className="w-full text-left text-xs">
            <thead className="border-b border-border-subtle bg-bg-elevated/50 text-[10px] font-semibold uppercase tracking-wider text-text-muted">
              <tr>
                {report.headers.map((h: string) => (
                  <th key={h} className="px-4 py-2.5 whitespace-nowrap">{h}</th>
                ))}
              </tr>
            </thead>
            <tbody className="divide-y divide-border-subtle">
              {report.rows.map((r: any[], ri: number) => (
                <tr key={ri} className="hover:bg-bg-hover/60">
                  {r.map((val: any, ci: number) => (
                    <td key={ci} className="px-4 py-2 font-mono text-[11px] whitespace-nowrap">
                      {String(val ?? "—")}
                    </td>
                  ))}
                </tr>
              ))}
            </tbody>
          </table>
        </Card>
      )}
    </div>
  );
}
