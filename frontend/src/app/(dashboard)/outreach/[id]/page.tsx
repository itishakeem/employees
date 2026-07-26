"use client";

import { useEffect, useRef, useState } from "react";
import { useParams, useRouter } from "next/navigation";
import Link from "next/link";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { ArrowLeft, AlertTriangle, CheckCircle2, Clock, Loader2, MinusCircle, Pause, Play, Trash2, Send } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { MessagePreview } from "@/components/employees/sdr-002/MessagePreview";
import { ApprovalActions } from "@/components/employees/sdr-002/ApprovalActions";
import { CampaignProgressSocket } from "@/lib/websocket";
import { api } from "@/lib/api";
import { formatDate } from "@/lib/utils";
import type { OutreachCampaign, CampaignProgressEvent, CampaignStatus } from "@/types";

const STATUS_BADGE: Record<CampaignStatus, { variant: "warning" | "success" | "info" | "muted" | "destructive" | "default"; label: string }> = {
  draft: { variant: "muted", label: "Draft" },
  generating: { variant: "info", label: "Generating…" },
  pending_approval: { variant: "warning", label: "Pending Approval" },
  ready_to_send: { variant: "success", label: "Ready to Send" },
  active: { variant: "info", label: "Active" },
  completed: { variant: "success", label: "Completed" },
  escalated: { variant: "destructive", label: "Escalated" },
  rejected: { variant: "muted", label: "Rejected" },
};

const PIPELINE_STAGES = [
  { key: "validate", label: "Validate BDR" },
  { key: "extract", label: "Extract Context" },
  { key: "gate", label: "Quality Gate" },
  { key: "email", label: "Cold Email" },
  { key: "linkedin", label: "LinkedIn Messages" },
  { key: "sequence", label: "Follow-up Sequence" },
  { key: "call_notes", label: "Call Notes" },
  { key: "crm", label: "CRM Record" },
  { key: "score", label: "Confidence Score" },
];

type StageStatus = "waiting" | "running" | "complete" | "failed" | "escalated" | "skipped";

export default function CampaignDetailPage() {
  const { id } = useParams<{ id: string }>();
  const router = useRouter();
  const queryClient = useQueryClient();

  const [stageStatuses, setStageStatuses] = useState<Record<string, StageStatus>>({});
  const [escalationReason, setEscalationReason] = useState<string | null>(null);
  const [controlLoading, setControlLoading] = useState<"pause" | "resume" | "delete" | null>(null);
  const socketRef = useRef<CampaignProgressSocket | null>(null);

  const { data, isLoading } = useQuery({
    queryKey: ["campaign", id],
    queryFn: () => api.get<OutreachCampaign>(`/api/outreach/${id}`),
    refetchInterval: (q) => {
      const status = q.state.data?.data?.status;
      return status === "generating" ? 10000 : false;
    },
  });

  const campaign = data?.data;

  async function handlePauseResume(action: "pause" | "resume") {
    setControlLoading(action);
    try {
      await api.post(`/api/outreach/${id}/${action}`);
      queryClient.invalidateQueries({ queryKey: ["campaign", id] });
    } finally {
      setControlLoading(null);
    }
  }

  async function handleDelete() {
    if (!window.confirm("Permanently delete this campaign and all its emails? This cannot be undone.")) {
      return;
    }
    setControlLoading("delete");
    try {
      await api.del(`/api/outreach/${id}`);
      queryClient.invalidateQueries({ queryKey: ["campaigns"] });
      router.push("/outreach");
    } finally {
      setControlLoading(null);
    }
  }

  // WebSocket subscription for live pipeline progress (T040)
  useEffect(() => {
    if (!id) return;

    const socket = new CampaignProgressSocket(id);
    socketRef.current = socket;

    const sub = socket.subscribe((event: CampaignProgressEvent) => {
      // Update stage statuses for the generating view
      if (event.stage_name !== "complete") {
        setStageStatuses((prev) => ({ ...prev, [event.stage_name]: event.status }));
      }

      // On escalation, capture the reason
      if (event.status === "escalated") {
        setEscalationReason(event.escalation_reason ?? "Campaign requires human review.");
      }

      // On pipeline completion (any terminal event from the "complete" stage),
      // invalidate the TanStack Query cache so the page re-fetches fresh data
      if (
        event.stage_name === "complete" ||
        event.status === "escalated" ||
        event.status === "failed"
      ) {
        queryClient.invalidateQueries({ queryKey: ["campaign", id] });
      }
    });

    socket.connect();

    return () => {
      sub.unsubscribe();
      socket.disconnect();
    };
  }, [id, queryClient]);

  if (isLoading) {
    return (
      <div className="flex items-center justify-center h-64">
        <Loader2 className="h-6 w-6 animate-spin text-muted-foreground" />
      </div>
    );
  }

  if (!campaign) {
    return (
      <div className="text-center py-12 text-muted-foreground">Campaign not found.</div>
    );
  }

  const statusConfig = STATUS_BADGE[campaign.status] ?? { variant: "default", label: campaign.status };

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex items-center gap-3">
        <Link href="/outreach">
          <Button variant="ghost" size="sm" className="gap-1">
            <ArrowLeft className="h-4 w-4" />
            Back
          </Button>
        </Link>
        <div className="flex-1">
          <h2 className="text-xl font-bold">{campaign.company_name ?? "Campaign"}</h2>
          {campaign.decision_maker_name && (
            <p className="text-sm text-muted-foreground">
              Contact: {campaign.decision_maker_name}
            </p>
          )}
        </div>
        <div className="flex items-center gap-2">
          {campaign.paused && <Badge variant="muted">Paused</Badge>}
          <Badge variant={statusConfig.variant}>{statusConfig.label}</Badge>
        </div>
      </div>

      {/* Campaign controls */}
      <div className="flex flex-wrap gap-2">
        {campaign.status === "active" && (
          campaign.paused ? (
            <Button
              size="sm"
              variant="outline"
              onClick={() => handlePauseResume("resume")}
              disabled={controlLoading !== null}
            >
              {controlLoading === "resume" ? (
                <Loader2 className="h-3 w-3 animate-spin mr-1" />
              ) : (
                <Play className="h-3 w-3 mr-1" />
              )}
              Resume
            </Button>
          ) : (
            <Button
              size="sm"
              variant="outline"
              onClick={() => handlePauseResume("pause")}
              disabled={controlLoading !== null}
            >
              {controlLoading === "pause" ? (
                <Loader2 className="h-3 w-3 animate-spin mr-1" />
              ) : (
                <Pause className="h-3 w-3 mr-1" />
              )}
              Pause
            </Button>
          )
        )}
        <Button
          size="sm"
          variant="destructive"
          onClick={handleDelete}
          disabled={controlLoading !== null}
        >
          {controlLoading === "delete" ? (
            <Loader2 className="h-3 w-3 animate-spin mr-1" />
          ) : (
            <Trash2 className="h-3 w-3 mr-1" />
          )}
          Delete Campaign
        </Button>
      </div>

      {/* Escalation banner */}
      {(campaign.status === "escalated" || escalationReason) && (
        <div className="flex items-start gap-3 rounded-lg border border-destructive/30 bg-destructive/10 p-4">
          <AlertTriangle className="h-5 w-5 text-destructive shrink-0 mt-0.5" />
          <div>
            <p className="font-medium text-sm">Campaign Escalated</p>
            <p className="text-xs text-muted-foreground mt-1">
              {campaign.escalation_reason ?? escalationReason ?? "Manual review required."}
            </p>
          </div>
        </div>
      )}

      {/* Ready-to-send banner */}
      {campaign.status === "ready_to_send" && (
        <div className="flex items-center gap-3 rounded-lg border border-green-500/30 bg-green-500/10 p-4">
          <CheckCircle2 className="h-5 w-5 text-green-400 shrink-0" />
          <p className="text-sm font-medium text-green-300">
            All messages approved — campaign is ready to send.
          </p>
        </div>
      )}

      {/* Pipeline progress (shown while generating) */}
      {campaign.status === "generating" && (
        <Card>
          <CardHeader>
            <CardTitle className="text-base flex items-center gap-2">
              <Loader2 className="h-4 w-4 animate-spin" />
              Generating Campaign…
            </CardTitle>
          </CardHeader>
          <CardContent>
            <ul className="space-y-2">
              {PIPELINE_STAGES.map(({ key, label }) => {
                const s = stageStatuses[key] ?? "waiting";
                return (
                  <li key={key} className="flex items-center gap-3 text-sm">
                    {s === "complete" && <CheckCircle2 className="h-4 w-4 text-green-400 shrink-0" />}
                    {s === "running" && <Loader2 className="h-4 w-4 animate-spin text-blue-400 shrink-0" />}
                    {s === "waiting" && <Clock className="h-4 w-4 text-muted-foreground shrink-0" />}
                    {(s === "failed" || s === "escalated") && <AlertTriangle className="h-4 w-4 text-destructive shrink-0" />}
                    {s === "skipped" && <MinusCircle className="h-4 w-4 text-muted-foreground shrink-0" />}
                    <span className={s === "complete" ? "text-foreground" : "text-muted-foreground"}>
                      {label}
                      {s === "skipped" && " (skipped)"}
                    </span>
                  </li>
                );
              })}
            </ul>
          </CardContent>
        </Card>
      )}

      {/* Campaign meta */}
      <div className="grid grid-cols-3 gap-3 text-sm">
        <div className="rounded-lg border border-border bg-card p-3">
          <p className="text-muted-foreground text-xs">Confidence Score</p>
          <p className="font-semibold text-lg">
            {campaign.outreach_confidence_score !== null
              ? `${campaign.outreach_confidence_score}%`
              : "—"}
          </p>
        </div>
        <div className="rounded-lg border border-border bg-card p-3">
          <p className="text-muted-foreground text-xs">Messages</p>
          <p className="font-semibold text-lg">{campaign.messages?.length ?? 0}</p>
        </div>
        <div className="rounded-lg border border-border bg-card p-3">
          <p className="text-muted-foreground text-xs">Created</p>
          <p className="font-semibold text-sm">{formatDate(campaign.created_at)}</p>
        </div>
      </div>

      {/* Action links */}
      {(campaign.sequence || !["draft", "generating"].includes(campaign.status)) && (
        <div className="flex gap-2 justify-end">
          {campaign.sequence && (
            <Link href={`/outreach/${id}/sequence`}>
              <Button variant="outline" size="sm">View Sequence Timeline</Button>
            </Link>
          )}
          {!["draft", "generating"].includes(campaign.status) && (
            <Link href={`/outreach/${id}/crm`}>
              <Button variant="outline" size="sm">CRM Record</Button>
            </Link>
          )}
        </div>
      )}

      {/* Messages — approval review */}
      {campaign.messages && campaign.messages.length > 0 && (
        <div className="space-y-4">
          <h3 className="font-semibold text-base">
            Emails <span className="text-muted-foreground font-normal">({campaign.messages.length})</span>
          </h3>
          {campaign.messages.map((message) => {
            const isSent = message.send_status === "sent";
            const isFollowup = message.message_type.startsWith("email_followup");
            // Approvals are available while the campaign awaits review OR is active
            // (so remaining follow-ups can still be approved), for messages not yet sent.
            const canReview =
              !isSent &&
              (campaign.status === "pending_approval" || campaign.status === "active");
            return (
              <div key={message.id} className="space-y-2">
                <div className="flex items-center gap-2">
                  {isSent && (
                    <Badge variant="success" className="gap-1">
                      <Send className="h-3 w-3" /> Sent
                    </Badge>
                  )}
                  {!isSent && isFollowup && (message.approval_status === "approved" || message.approval_status === "edited") && (
                    <Badge variant="info" className="gap-1">
                      <Clock className="h-3 w-3" /> Scheduled (if no reply)
                    </Badge>
                  )}
                </div>
                <MessagePreview message={message} />
                {canReview && (
                  <ApprovalActions
                    campaignId={campaign.id}
                    message={message}
                    onDecision={() =>
                      queryClient.invalidateQueries({ queryKey: ["campaign", id] })
                    }
                  />
                )}
              </div>
            );
          })}
        </div>
      )}
    </div>
  );
}
