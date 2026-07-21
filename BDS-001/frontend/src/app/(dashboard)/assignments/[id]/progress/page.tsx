"use client";
import { useParams } from "next/navigation";
import { useQuery } from "@tanstack/react-query";
import Link from "next/link";
import { AlertTriangle, ArrowLeft } from "lucide-react";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { StageProgress } from "@/components/assignments/StageProgress";
import { useAssignmentProgress } from "@/hooks/useAssignmentProgress";
import { useProgressStore } from "@/stores/progressStore";
import { api } from "@/lib/api";
import { formatDate } from "@/lib/utils";
import type { Assignment } from "@/types";

const ALL_STAGES = [
  "receive", "discovery", "qualification", "research",
  "decision_makers", "analysis", "bottlenecks", "opportunities", "roi", "report",
].map((name) => ({ stage_name: name, status: "waiting" as const }));

export default function AssignmentProgressPage() {
  const { id } = useParams<{ id: string }>();
  const { data } = useQuery({
    queryKey: ["assignment", id],
    queryFn: () => api.get<Assignment>(`/api/assignments/${id}`),
    refetchInterval: 5000,
  });

  const { stages: liveStatuses, escalation } = useAssignmentProgress(id);
  const storeEscalation = useProgressStore((s) => s.escalation);
  const currentEscalation = escalation ?? storeEscalation;

  const assignment = data?.data;
  const stages = assignment?.stages ?? ALL_STAGES;

  return (
    <div className="space-y-6">
      <div className="flex items-center gap-3">
        <Link href="/employees">
          <Button variant="ghost" size="sm" className="gap-1">
            <ArrowLeft className="h-4 w-4" />
            Back
          </Button>
        </Link>
        <div>
          <h2 className="text-xl font-bold">Assignment Progress</h2>
          {assignment && (
            <p className="text-sm text-muted-foreground">
              {assignment.target_industry} — {assignment.geographic_region}
            </p>
          )}
        </div>
        {assignment && (
          <Badge
            variant={assignment.status === "complete" ? "success" : assignment.status === "in_progress" ? "info" : "muted"}
            className="ml-auto"
          >
            {assignment.status.replace("_", " ")}
          </Badge>
        )}
      </div>

      {/* Escalation alert */}
      {currentEscalation && (
        <div className="flex items-start gap-3 rounded-lg border border-yellow-500/30 bg-yellow-500/10 p-4">
          <AlertTriangle className="h-5 w-5 text-yellow-400 shrink-0 mt-0.5" />
          <div className="flex-1">
            <p className="font-medium text-yellow-300 text-sm">Human Review Required</p>
            <p className="text-xs text-muted-foreground mt-1">
              Stage <strong>{currentEscalation.stage_name}</strong> has been escalated
              {currentEscalation.company_name ? ` for ${currentEscalation.company_name}` : ""}.
              Resolve it via the Escalations page.
            </p>
          </div>
          <Link href="/memory">
            <Button variant="outline" size="sm">View Escalations</Button>
          </Link>
        </div>
      )}

      <div className="grid grid-cols-1 gap-4 lg:grid-cols-3">
        <div className="lg:col-span-2">
          <Card>
            <CardHeader><CardTitle className="text-base">Discovery Workflow</CardTitle></CardHeader>
            <CardContent>
              <StageProgress stages={stages} liveStatuses={liveStatuses} />
            </CardContent>
          </Card>
        </div>

        {assignment && (
          <Card>
            <CardHeader><CardTitle className="text-sm">Assignment Details</CardTitle></CardHeader>
            <CardContent className="space-y-2 text-sm">
              <div>
                <p className="text-muted-foreground">Industry</p>
                <p className="font-medium">{assignment.target_industry}</p>
              </div>
              <div>
                <p className="text-muted-foreground">Region</p>
                <p className="font-medium">{assignment.geographic_region}</p>
              </div>
              <div>
                <p className="text-muted-foreground">Current Stage</p>
                <p className="font-medium">{assignment.stage}</p>
              </div>
              <div>
                <p className="text-muted-foreground">Started</p>
                <p className="font-medium">{formatDate(assignment.created_at)}</p>
              </div>
              {assignment.completed_at && (
                <div>
                  <p className="text-muted-foreground">Completed</p>
                  <p className="font-medium">{formatDate(assignment.completed_at)}</p>
                </div>
              )}
            </CardContent>
          </Card>
        )}
      </div>
    </div>
  );
}
