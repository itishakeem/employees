"use client";

import { useState } from "react";
import { Check, X, RefreshCw } from "lucide-react";
import { Button } from "@/components/ui/button";
import { api } from "@/lib/api";
import type { OutreachMessage } from "@/types";

interface ApprovalActionsProps {
  campaignId: string;
  message: OutreachMessage;
  onDecision: () => void;
}

type ActionKey = "approve" | "reject" | "regenerate";

export function ApprovalActions({ campaignId, message, onDecision }: ApprovalActionsProps) {
  const [loading, setLoading] = useState<ActionKey | null>(null);
  const [editedBody, setEditedBody] = useState(message.rendered_body);
  const [error, setError] = useState<string | null>(null);

  const isDecided = message.approval_status !== "pending";
  const isEdited = editedBody !== message.rendered_body;

  async function handleAction(action: ActionKey) {
    setError(null);
    setLoading(action);

    try {
      const base = `/api/outreach/campaigns/${campaignId}/messages/${message.id}`;

      if (action === "approve") {
        // Approving edited text is saved as an "edit" so the change is persisted;
        // approving unmodified text hits the plain approve endpoint.
        if (isEdited) {
          await api.post(`${base}/edit`, {
            decision: "edited",
            edited_content: { rendered_body: editedBody },
          });
        } else {
          await api.post(`${base}/approve`, { decision: "approved" });
        }
      } else if (action === "reject") {
        await api.post(`${base}/reject`, { decision: "rejected" });
      } else if (action === "regenerate") {
        await api.post(`${base}/regenerate`, { decision: "regenerated" });
      }

      onDecision();
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Action failed");
    } finally {
      setLoading(null);
    }
  }

  if (isDecided) {
    return null;
  }

  return (
    <div className="space-y-3">
      {error && (
        <p className="text-xs text-destructive">{error}</p>
      )}

      <textarea
        className="w-full rounded-md border border-border bg-background p-3 text-sm font-mono leading-relaxed resize-y min-h-[120px] focus:outline-none focus:ring-2 focus:ring-ring"
        value={editedBody}
        onChange={(e) => setEditedBody(e.target.value)}
        disabled={loading !== null}
      />

      <div className="flex flex-wrap gap-2">
        <Button
          size="sm"
          variant="default"
          onClick={() => handleAction("approve")}
          disabled={loading !== null}
        >
          {loading === "approve" ? (
            <RefreshCw className="h-3 w-3 animate-spin mr-1" />
          ) : (
            <Check className="h-3 w-3 mr-1" />
          )}
          {isEdited ? "Save & Approve" : "Approve"}
        </Button>

        <Button
          size="sm"
          variant="destructive"
          onClick={() => handleAction("reject")}
          disabled={loading !== null}
        >
          {loading === "reject" ? (
            <RefreshCw className="h-3 w-3 animate-spin mr-1" />
          ) : (
            <X className="h-3 w-3 mr-1" />
          )}
          Reject
        </Button>

        <Button
          size="sm"
          variant="ghost"
          onClick={() => handleAction("regenerate")}
          disabled={loading !== null}
        >
          {loading === "regenerate" ? (
            <RefreshCw className="h-3 w-3 animate-spin mr-1" />
          ) : (
            <RefreshCw className="h-3 w-3 mr-1" />
          )}
          Regenerate
        </Button>
      </div>
    </div>
  );
}
