"use client";
import { useQuery } from "@tanstack/react-query";
import Link from "next/link";
import {
  FileText, Building2, TrendingUp, AlertTriangle,
  Users, Activity, Clock, Briefcase,
  Mail, CheckCircle2, Send, ChevronRight,
} from "lucide-react";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { KPICard } from "@/components/shared/KPICard";
import { ActivityFeed } from "@/components/shared/ActivityFeed";
import { api } from "@/lib/api";
import { formatConfidence } from "@/lib/utils";
import type { KPIs, Assignment, OutreachCampaign } from "@/types";

const CAMPAIGN_STATUS_BADGE: Record<string, { variant: "warning" | "success" | "destructive" | "info" | "muted" | "default"; label: string }> = {
  draft:            { variant: "muted",       label: "Draft"           },
  generating:       { variant: "info",        label: "Generating"      },
  pending_approval: { variant: "warning",     label: "Pending Review"  },
  ready_to_send:    { variant: "success",     label: "Ready to Send"   },
  escalated:        { variant: "destructive", label: "Escalated"       },
  rejected:         { variant: "muted",       label: "Rejected"        },
};

export default function DashboardPage() {
  const { data: kpis } = useQuery({
    queryKey: ["kpis"],
    queryFn: () => api.get<KPIs>("/api/analytics/kpis"),
    refetchInterval: 10_000,
  });

  const { data: assignmentsRes } = useQuery({
    queryKey: ["recent-assignments"],
    queryFn: () => api.get<Assignment[]>("/api/assignments?limit=10"),
    refetchInterval: 10_000,
  });

  const { data: campaignsRes } = useQuery({
    queryKey: ["campaigns-dashboard"],
    queryFn: () => api.get<OutreachCampaign[]>("/api/outreach"),
    refetchInterval: 15_000,
  });

  const k = kpis?.data;
  const assignments = assignmentsRes?.data ?? [];
  const campaigns = campaignsRes?.data ?? [];

  const pendingApproval  = campaigns.filter((c) => c.status === "pending_approval").length;
  const readyToSend      = campaigns.filter((c) => c.status === "ready_to_send").length;
  const escalatedCampaigns = campaigns.filter((c) => c.status === "escalated").length;
  const recentCampaigns  = campaigns.slice(0, 3);

  return (
    <div className="space-y-6">
      <div>
        <h2 className="text-2xl font-bold">Dashboard</h2>
        <p className="text-muted-foreground text-sm mt-1">TechNova OS — Digital Workforce Overview</p>
      </div>

      {/* BDS-001 KPI grid */}
      <div className="grid grid-cols-2 gap-4 sm:grid-cols-3 xl:grid-cols-4">
        <KPICard label="Active Employees"     value={k?.active_employees}     icon={Users}          />
        <KPICard label="Active Assignments"   value={k?.active_assignments}   icon={Briefcase}      />
        <KPICard label="Companies Discovered" value={k?.companies_discovered} icon={Building2}      />
        <KPICard label="Reports Generated"    value={k?.reports_generated}    icon={FileText}       />
        <KPICard label="Opportunities Found"  value={k?.opportunities_found}  icon={TrendingUp}     />
        <KPICard label="Open Escalations"     value={k?.open_escalations}     icon={AlertTriangle}  />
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

      {/* SDR-002 Campaign section */}
      <div className="space-y-3">
        <div className="flex items-center justify-between">
          <h3 className="font-semibold text-base flex items-center gap-2">
            <Mail className="h-4 w-4 text-muted-foreground" />
            SDR-002 — Outreach Pipeline
          </h3>
          <Link
            href="/outreach"
            className="text-xs text-muted-foreground hover:text-foreground flex items-center gap-1 transition-colors"
          >
            View all <ChevronRight className="h-3 w-3" />
          </Link>
        </div>

        {/* SDR KPI mini-cards */}
        <div className="grid grid-cols-3 gap-3">
          <div className="rounded-lg border border-border bg-card p-4">
            <div className="flex items-center gap-2 mb-1">
              <Mail className="h-4 w-4 text-muted-foreground" />
              <p className="text-xs text-muted-foreground">Total Campaigns</p>
            </div>
            <p className="text-2xl font-bold">{campaigns.length}</p>
          </div>
          <div className="rounded-lg border border-amber-500/30 bg-amber-500/5 p-4">
            <div className="flex items-center gap-2 mb-1">
              <Activity className="h-4 w-4 text-amber-400" />
              <p className="text-xs text-muted-foreground">Pending Review</p>
            </div>
            <p className="text-2xl font-bold text-amber-400">{pendingApproval}</p>
          </div>
          <div className="rounded-lg border border-green-500/30 bg-green-500/5 p-4">
            <div className="flex items-center gap-2 mb-1">
              <Send className="h-4 w-4 text-green-400" />
              <p className="text-xs text-muted-foreground">Ready to Send</p>
            </div>
            <p className="text-2xl font-bold text-green-400">{readyToSend}</p>
          </div>
        </div>

        {/* Recent campaigns */}
        {recentCampaigns.length > 0 ? (
          <Card>
            <CardContent className="p-0">
              <ul className="divide-y divide-border">
                {recentCampaigns.map((campaign) => {
                  const badge = CAMPAIGN_STATUS_BADGE[campaign.status] ?? { variant: "default", label: campaign.status };
                  return (
                    <li key={campaign.id}>
                      <Link
                        href={`/outreach/${campaign.id}`}
                        className="flex items-center justify-between gap-3 px-4 py-3 hover:bg-accent/40 transition-colors"
                      >
                        <div className="min-w-0">
                          <p className="text-sm font-medium truncate">
                            {campaign.company_name ?? "Campaign"}
                          </p>
                          {campaign.decision_maker_name && (
                            <p className="text-xs text-muted-foreground truncate">
                              {campaign.decision_maker_name}
                            </p>
                          )}
                        </div>
                        <div className="flex items-center gap-3 shrink-0">
                          {campaign.outreach_confidence_score !== null && (
                            <span className="text-xs text-muted-foreground">
                              {campaign.outreach_confidence_score}%
                            </span>
                          )}
                          <Badge variant={badge.variant} className="text-xs">
                            {badge.label}
                          </Badge>
                        </div>
                      </Link>
                    </li>
                  );
                })}
              </ul>
            </CardContent>
          </Card>
        ) : (
          <Card>
            <CardContent className="py-8 text-center">
              <p className="text-muted-foreground text-sm">No campaigns yet.</p>
              <Link href="/outreach" className="text-xs text-primary hover:underline mt-1 inline-block">
                Create your first campaign →
              </Link>
            </CardContent>
          </Card>
        )}

        {/* Escalation notice */}
        {escalatedCampaigns > 0 && (
          <div className="flex items-center gap-3 rounded-lg border border-destructive/30 bg-destructive/10 px-4 py-3">
            <AlertTriangle className="h-4 w-4 text-destructive shrink-0" />
            <p className="text-sm">
              <span className="font-medium">{escalatedCampaigns} campaign{escalatedCampaigns > 1 ? "s" : ""}</span>{" "}
              require manual review.{" "}
              <Link href="/outreach" className="underline hover:no-underline">
                View in Outreach →
              </Link>
            </p>
          </div>
        )}
      </div>

      {/* Recent Activity */}
      <Card>
        <CardHeader>
          <CardTitle className="text-base flex items-center gap-2">
            <CheckCircle2 className="h-4 w-4 text-muted-foreground" />
            Recent Assignment Activity
          </CardTitle>
        </CardHeader>
        <CardContent>
          <ActivityFeed assignments={assignments} />
        </CardContent>
      </Card>
    </div>
  );
}
