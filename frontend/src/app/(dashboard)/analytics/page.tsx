"use client";
import { useQuery } from "@tanstack/react-query";
import {
  FileText, Building2, TrendingUp, AlertTriangle,
  Users, Activity, Clock, Percent,
} from "lucide-react";
import { KPICard } from "@/components/shared/KPICard";
import { api } from "@/lib/api";
import { formatConfidence } from "@/lib/utils";
import type { KPIs } from "@/types";

export default function AnalyticsPage() {
  const { data, isLoading } = useQuery({
    queryKey: ["analytics-kpis"],
    queryFn: () => api.get<KPIs>("/api/analytics/kpis"),
    refetchInterval: 60_000,
  });

  const k = data?.data;

  return (
    <div className="space-y-6">
      <div>
        <h2 className="text-2xl font-bold">Analytics</h2>
        <p className="text-muted-foreground text-sm mt-1">
          BDS-001 operational KPIs — refreshes every 60 seconds
        </p>
      </div>

      {isLoading ? (
        <div className="grid grid-cols-2 gap-4 sm:grid-cols-3 xl:grid-cols-4">
          {Array.from({ length: 8 }).map((_, i) => (
            <div key={i} className="h-28 rounded-lg border border-border bg-card animate-pulse" />
          ))}
        </div>
      ) : (
        <div className="grid grid-cols-2 gap-4 sm:grid-cols-3 xl:grid-cols-4">
          <KPICard
            label="Reports Generated"
            value={k?.reports_generated}
            icon={FileText}
            description="Total completed Business Discovery Reports"
          />
          <KPICard
            label="Average Confidence"
            value={formatConfidence(k?.avg_confidence)}
            icon={Activity}
            description="Mean confidence score across all reports"
          />
          <KPICard
            label="Avg Completion Time"
            value={k?.avg_completion_time_minutes ? `${k.avg_completion_time_minutes}m` : "—"}
            icon={Clock}
            description="Mean wall-clock time per report"
          />
          <KPICard
            label="Escalation Rate"
            value={k?.escalation_rate != null ? `${(k.escalation_rate * 100).toFixed(1)}%` : "—"}
            icon={Percent}
            description="Assignments that triggered an escalation"
          />
          <KPICard
            label="Industries Processed"
            value={k?.industries_processed}
            icon={Building2}
            description="Distinct industries researched"
          />
          <KPICard
            label="Opportunities Found"
            value={k?.opportunities_found}
            icon={TrendingUp}
            description="Total Digital Employee opportunities identified"
          />
          <KPICard
            label="Active Employees"
            value={k?.active_employees}
            icon={Users}
            description="Currently registered and active"
          />
          <KPICard
            label="Open Escalations"
            value={k?.open_escalations}
            icon={AlertTriangle}
            description="Escalations awaiting human resolution"
          />
        </div>
      )}
    </div>
  );
}
