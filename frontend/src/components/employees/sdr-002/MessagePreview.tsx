"use client";

import { Badge } from "@/components/ui/badge";
import type { OutreachMessage, ApprovalStatus, MessageType } from "@/types";

const MESSAGE_TYPE_LABELS: Record<MessageType, string> = {
  cold_email: "Cold Email",
  linkedin_connection: "LinkedIn Connection Request",
  linkedin_followup: "LinkedIn Follow-Up",
  email_followup_1: "Email Follow-Up #1",
  email_followup_2: "Email Follow-Up #2",
  email_breakup: "Break-Up Email",
  call_notes: "Call Notes",
};

const STATUS_BADGE_VARIANT: Record<ApprovalStatus, "warning" | "success" | "info" | "destructive"> = {
  pending: "warning",
  approved: "success",
  edited: "info",
  rejected: "destructive",
};

interface MessagePreviewProps {
  message: OutreachMessage;
}

export function MessagePreview({ message }: MessagePreviewProps) {
  const label = MESSAGE_TYPE_LABELS[message.message_type] ?? message.message_type;
  const badgeVariant = STATUS_BADGE_VARIANT[message.approval_status] ?? "default";

  return (
    <div className="rounded-lg border border-border bg-card p-4 space-y-3">
      <div className="flex items-center justify-between gap-2">
        <span className="text-sm font-semibold text-foreground">{label}</span>
        <div className="flex items-center gap-2">
          {message.generation_attempts > 1 && (
            <span className="text-xs text-muted-foreground">
              Attempt {message.generation_attempts}
            </span>
          )}
          <Badge variant={badgeVariant} className="capitalize">
            {message.approval_status}
          </Badge>
        </div>
      </div>

      {message.approval_status !== "pending" && (
        <div className="rounded-md bg-muted/50 p-3 text-sm text-foreground whitespace-pre-wrap leading-relaxed font-mono">
          {message.rendered_body || "(No preview available)"}
        </div>
      )}

      {message.outreach_confidence_score !== null && (
        <div className="text-xs text-muted-foreground">
          Confidence: {message.outreach_confidence_score}%
        </div>
      )}
    </div>
  );
}
