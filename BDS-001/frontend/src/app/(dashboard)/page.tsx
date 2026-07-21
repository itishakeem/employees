"use client";
import { useQuery } from "@tanstack/react-query";
import {
  FileText, Building2, TrendingUp, AlertTriangle,
  Users, Activity, Clock, Briefcase,
} from "lucide-react";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { KPICard } from "@/components/shared/KPICard";
import { ActivityFeed } from "@/components/shared/ActivityFeed";
import { api } from "@/lib/api";
import { formatConfidence } from "@/lib/utils";
import type { KPIs, Assignment } from "@/types";

export default function DashboardPage() {
  const { data: kpis } = useQuery({
    queryKey: ["kpis"],
    queryFn: () => api.get<KPIs>("/api/analytics/kpis"),
    refetchInterval: 30_000,
  });

  const { data: assignmentsRes } = useQuery({
    queryKey: ["recent-assignments"],
    queryFn: () => api.get<Assignment[]>("/api/assignments?limit=10"),
    refetchInterval: 30_000,
  });

  const k = kpis?.data;
  const assignments = assignmentsRes?.data ?? [];

  return (
    <div className="space-y-6">
      <div>
        <h2 className="text-2xl font-bold">Dashboard</h2>
        <p className="text-muted-foreground text-sm mt-1">TechNova OS — Digital Workforce Overview</p>
      </div>

      {/* KPI grid */}
      <div className="grid grid-cols-2 gap-4 sm:grid-cols-3 xl:grid-cols-4">
        <KPICard label="Active Employees" value={k?.active_employees} icon={Users} />
        <KPICard label="Active Assignments" value={k?.active_assignments} icon={Briefcase} />
        <KPICard label="Companies Discovered" value={k?.companies_discovered} icon={Building2} />
        <KPICard label="Reports Generated" value={k?.reports_generated} icon={FileText} />
        <KPICard label="Opportunities Found" value={k?.opportunities_found} icon={TrendingUp} />
        <KPICard label="Open Escalations" value={k?.open_escalations} icon={AlertTriangle} />
        <KPICard
          label="Avg Confidence"
          value={formatConfidence(k?.avg_confidence)}
          icon={Activity}
        />
        <KPICard
          label="Avg Completion"
          value={k?.avg_completion_time_minutes ? `${k.avg_completion_time_minutes}m` : "—"}
          icon={Clock}
        />
      </div>

      {/* Recent Activity */}
      <Card>
        <CardHeader>
          <CardTitle className="text-base">Recent Activity</CardTitle>
        </CardHeader>
        <CardContent>
          <ActivityFeed assignments={assignments} />
        </CardContent>
      </Card>
    </div>
  );
}
