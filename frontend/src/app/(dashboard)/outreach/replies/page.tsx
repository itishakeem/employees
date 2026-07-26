"use client";

import { useState } from "react";
import Link from "next/link";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { ArrowLeft, Mail, Check, X, Edit2, Loader2, MessageSquare } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { api } from "@/lib/api";
import { formatDate } from "@/lib/utils";
import type { InboundReply, ReplyStatus } from "@/types";

const STATUS_BADGE: Record<ReplyStatus, { variant: "warning" | "success" | "muted" | "info"; label: string }> = {
  pending_review: { variant: "warning", label: "Pending Review" },
  approved:       { variant: "info",    label: "Approved"       },
  sent:           { variant: "success", label: "Sent"           },
  dismissed:      { variant: "muted",   label: "Dismissed"      },
};

function ReplyCard({ reply, onAction }: { reply: InboundReply; onAction: () => void }) {
  const [expanded, setExpanded] = useState(false);
  const [editMode, setEditMode] = useState(false);
  const [draftText, setDraftText] = useState(reply.draft_reply);
  const [loading, setLoading] = useState<"approve" | "edit" | "dismiss" | null>(null);
  const [error, setError] = useState<string | null>(null);

  const badge = STATUS_BADGE[reply.status];
  const isPending = reply.status === "pending_review";

  async function handleApprove() {
    setLoading("approve");
    setError(null);
    try {
      await api.post(`/api/replies/${reply.id}/approve`, {});
      onAction();
    } catch (e) {
      setError(e instanceof Error ? e.message : "Failed to send reply.");
    } finally {
      setLoading(null);
    }
  }

  async function handleEditSend() {
    setLoading("edit");
    setError(null);
    try {
      await api.post(`/api/replies/${reply.id}/edit`, { draft_reply: draftText });
      onAction();
    } catch (e) {
      setError(e instanceof Error ? e.message : "Failed to send reply.");
    } finally {
      setLoading(null);
    }
  }

  async function handleDismiss() {
    setLoading("dismiss");
    setError(null);
    try {
      await api.post(`/api/replies/${reply.id}/dismiss`, {});
      onAction();
    } catch (e) {
      setError(e instanceof Error ? e.message : "Failed to dismiss.");
    } finally {
      setLoading(null);
    }
  }

  return (
    <Card className={isPending ? "border-amber-500/30" : ""}>
      <CardHeader className="pb-3">
        <div className="flex items-start justify-between gap-3">
          <div className="min-w-0">
            <div className="flex items-center gap-2 flex-wrap">
              <span className="font-semibold text-sm">{reply.company_name}</span>
              {reply.decision_maker_name && (
                <span className="text-xs text-muted-foreground">· {reply.decision_maker_name}</span>
              )}
              <Badge variant={badge.variant} className="text-xs">{badge.label}</Badge>
            </div>
            <p className="text-xs text-muted-foreground mt-0.5">
              From: {reply.prospect_email} · {formatDate(reply.received_at)}
            </p>
          </div>
          <div className="flex items-center gap-1.5 shrink-0">
            <Link href={`/outreach/${reply.campaign_id}`}>
              <Button variant="ghost" size="sm" className="text-xs">View Campaign</Button>
            </Link>
            <Button variant="ghost" size="sm" onClick={() => setExpanded(!expanded)}>
              {expanded ? "Collapse" : "Expand"}
            </Button>
          </div>
        </div>
      </CardHeader>

      {expanded && (
        <CardContent className="space-y-4 pt-0">
          {/* Prospect's message */}
          <div>
            <p className="text-xs font-medium text-muted-foreground mb-1.5 flex items-center gap-1.5">
              <MessageSquare className="h-3 w-3" /> Prospect's Reply
            </p>
            <div className="rounded-md bg-muted/50 border border-border p-3 text-sm whitespace-pre-wrap">
              {reply.prospect_message}
            </div>
          </div>

          {/* AI draft */}
          <div>
            <p className="text-xs font-medium text-muted-foreground mb-1.5 flex items-center gap-1.5">
              <Mail className="h-3 w-3" /> AI Draft Reply
              {isPending && !editMode && (
                <button
                  onClick={() => setEditMode(true)}
                  className="ml-auto text-xs text-primary hover:underline flex items-center gap-1"
                >
                  <Edit2 className="h-3 w-3" /> Edit
                </button>
              )}
            </p>
            {editMode ? (
              <textarea
                value={draftText}
                onChange={(e) => setDraftText(e.target.value)}
                rows={6}
                className="w-full rounded-md border border-border bg-background px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-ring resize-none"
              />
            ) : (
              <div className="rounded-md bg-muted/30 border border-border p-3 text-sm whitespace-pre-wrap">
                {reply.draft_reply}
              </div>
            )}
          </div>

          {error && <p className="text-xs text-destructive">{error}</p>}

          {isPending && (
            <div className="flex gap-2">
              {editMode ? (
                <>
                  <Button
                    size="sm"
                    onClick={handleEditSend}
                    disabled={loading !== null || !draftText.trim()}
                    className="gap-1.5"
                  >
                    {loading === "edit" ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <Check className="h-3.5 w-3.5" />}
                    Send Edited Reply
                  </Button>
                  <Button
                    size="sm"
                    variant="outline"
                    onClick={() => { setEditMode(false); setDraftText(reply.draft_reply); }}
                    disabled={loading !== null}
                  >
                    Cancel Edit
                  </Button>
                </>
              ) : (
                <Button
                  size="sm"
                  onClick={handleApprove}
                  disabled={loading !== null}
                  className="gap-1.5"
                >
                  {loading === "approve" ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <Check className="h-3.5 w-3.5" />}
                  Send Reply
                </Button>
              )}
              <Button
                size="sm"
                variant="ghost"
                onClick={handleDismiss}
                disabled={loading !== null}
                className="gap-1.5 text-muted-foreground"
              >
                {loading === "dismiss" ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <X className="h-3.5 w-3.5" />}
                Dismiss
              </Button>
            </div>
          )}

          {reply.status === "sent" && reply.sent_at && (
            <p className="text-xs text-muted-foreground">
              Sent on {formatDate(reply.sent_at)}
            </p>
          )}
        </CardContent>
      )}
    </Card>
  );
}

export default function RepliesPage() {
  const queryClient = useQueryClient();

  const { data, isLoading } = useQuery({
    queryKey: ["inbox-replies"],
    queryFn: () => api.get<InboundReply[]>("/api/replies"),
    refetchInterval: 60_000,
  });

  const replies = data?.data ?? [];
  const pending = replies.filter((r) => r.status === "pending_review");
  const others  = replies.filter((r) => r.status !== "pending_review");

  function invalidate() {
    queryClient.invalidateQueries({ queryKey: ["inbox-replies"] });
  }

  return (
    <div className="space-y-6">
      <div className="flex items-center gap-3">
        <Link href="/outreach">
          <Button variant="ghost" size="sm" className="gap-1">
            <ArrowLeft className="h-4 w-4" /> Back
          </Button>
        </Link>
        <div>
          <h2 className="text-xl font-bold">Prospect Replies</h2>
          <p className="text-sm text-muted-foreground">
            Inbound replies detected from Gmail — AI drafts ready for review
          </p>
        </div>
      </div>

      {isLoading ? (
        <div className="flex items-center justify-center h-48">
          <Loader2 className="h-6 w-6 animate-spin text-muted-foreground" />
        </div>
      ) : replies.length === 0 ? (
        <Card>
          <CardContent className="py-16 text-center">
            <Mail className="h-8 w-8 text-muted-foreground mx-auto mb-3" />
            <p className="text-sm font-medium">No replies yet</p>
            <p className="text-xs text-muted-foreground mt-1">
              When prospects reply to outreach emails, they'll appear here with AI-drafted responses.
            </p>
          </CardContent>
        </Card>
      ) : (
        <div className="space-y-6">
          {pending.length > 0 && (
            <div className="space-y-3">
              <h3 className="text-sm font-semibold flex items-center gap-2">
                <Badge variant="warning">{pending.length}</Badge>
                Pending Review
              </h3>
              {pending.map((r) => (
                <ReplyCard key={r.id} reply={r} onAction={invalidate} />
              ))}
            </div>
          )}

          {others.length > 0 && (
            <div className="space-y-3">
              <h3 className="text-sm font-medium text-muted-foreground">History</h3>
              {others.map((r) => (
                <ReplyCard key={r.id} reply={r} onAction={invalidate} />
              ))}
            </div>
          )}
        </div>
      )}
    </div>
  );
}
