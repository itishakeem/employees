"use client";

import { useState } from "react";
import { useParams } from "next/navigation";
import Link from "next/link";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import {
  ArrowLeft, CalendarCheck, Loader2, CheckCircle2, AlertTriangle,
  MessageSquare, Phone, ThumbsUp, ThumbsDown, Clock,
} from "lucide-react";
import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { api } from "@/lib/api";
import { formatDate } from "@/lib/utils";

// ---------------------------------------------------------------------------
// Types
// ---------------------------------------------------------------------------

type ResponseStatus = "replied_positive" | "replied_negative" | "no_reply" | null;

interface CrmRecord {
  campaign_id: string;
  response_status: ResponseStatus;
  meeting_booked: boolean;
  updated_at: string;
  // Joined fields
  company_name?: string;
  company_industry?: string;
  decision_maker_name?: string;
  decision_maker_linkedin?: string;
  decision_maker_email?: string;
  outreach_confidence_score?: number | null;
  approved_messages_count?: number;
  follow_up_schedule?: unknown;
}

// ---------------------------------------------------------------------------
// Helpers
// ---------------------------------------------------------------------------

const RESPONSE_OPTIONS: { value: ResponseStatus; label: string; icon: React.ElementType; variant: "success" | "destructive" | "muted" }[] = [
  { value: "replied_positive", label: "Replied — Positive",  icon: ThumbsUp,    variant: "success"     },
  { value: "replied_negative", label: "Replied — Negative",  icon: ThumbsDown,  variant: "destructive" },
  { value: "no_reply",         label: "No Reply",            icon: Clock,       variant: "muted"       },
];

function responseLabel(status: ResponseStatus): string {
  return RESPONSE_OPTIONS.find((o) => o.value === status)?.label ?? "Not set";
}

// ---------------------------------------------------------------------------
// Page
// ---------------------------------------------------------------------------

export default function CampaignCrmPage() {
  const { id } = useParams<{ id: string }>();
  const queryClient = useQueryClient();

  const [saving, setSaving] = useState(false);
  const [saveError, setSaveError] = useState<string | null>(null);
  const [saveSuccess, setSaveSuccess] = useState(false);

  const { data, isLoading, error } = useQuery({
    queryKey: ["campaign-crm", id],
    queryFn: () => api.get<CrmRecord>(`/api/outreach/${id}/crm`),
    staleTime: 30_000,
  });

  const crm = data?.data;

  async function update(patch: { response_status?: ResponseStatus; meeting_booked?: boolean }) {
    setSaving(true);
    setSaveError(null);
    setSaveSuccess(false);
    try {
      await api.patch<CrmRecord>(`/api/outreach/${id}/crm`, patch);
      queryClient.invalidateQueries({ queryKey: ["campaign-crm", id] });
      setSaveSuccess(true);
      setTimeout(() => setSaveSuccess(false), 2500);
    } catch (err: unknown) {
      setSaveError(err instanceof Error ? err.message : "Failed to update CRM record.");
    } finally {
      setSaving(false);
    }
  }

  if (isLoading) {
    return (
      <div className="flex items-center justify-center h-64">
        <Loader2 className="h-6 w-6 animate-spin text-muted-foreground" />
      </div>
    );
  }

  if (error || !crm) {
    return (
      <div className="space-y-4">
        <Link href={`/outreach/${id}`}>
          <Button variant="ghost" size="sm" className="gap-1">
            <ArrowLeft className="h-4 w-4" />
            Back to Campaign
          </Button>
        </Link>
        <div className="flex items-center gap-3 rounded-lg border border-destructive/30 bg-destructive/10 p-4">
          <AlertTriangle className="h-5 w-5 text-destructive shrink-0" />
          <p className="text-sm">CRM record not yet generated for this campaign. It is created after the pipeline completes.</p>
        </div>
      </div>
    );
  }

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex items-center gap-3">
        <Link href={`/outreach/${id}`}>
          <Button variant="ghost" size="sm" className="gap-1">
            <ArrowLeft className="h-4 w-4" />
            Back to Campaign
          </Button>
        </Link>
        <div className="flex-1">
          <h2 className="text-xl font-bold">CRM Activity</h2>
          {crm.company_name && (
            <p className="text-sm text-muted-foreground">
              {crm.company_name}
              {crm.company_industry ? ` · ${crm.company_industry}` : ""}
            </p>
          )}
        </div>
        <p className="text-xs text-muted-foreground">
          Updated {formatDate(crm.updated_at)}
        </p>
      </div>

      {/* Status feedback */}
      {saveSuccess && (
        <div className="flex items-center gap-2 rounded-lg border border-green-500/30 bg-green-500/10 px-4 py-3">
          <CheckCircle2 className="h-4 w-4 text-green-400 shrink-0" />
          <p className="text-sm text-green-300 font-medium">CRM record updated.</p>
        </div>
      )}
      {saveError && (
        <div className="flex items-center gap-2 rounded-lg border border-destructive/30 bg-destructive/10 px-4 py-3">
          <AlertTriangle className="h-4 w-4 text-destructive shrink-0" />
          <p className="text-sm text-destructive">{saveError}</p>
        </div>
      )}

      <div className="grid gap-4 lg:grid-cols-2">
        {/* Response Status */}
        <Card>
          <CardHeader>
            <CardTitle className="text-sm flex items-center gap-2">
              <MessageSquare className="h-4 w-4 text-muted-foreground" />
              Prospect Response
            </CardTitle>
          </CardHeader>
          <CardContent className="space-y-3">
            <p className="text-xs text-muted-foreground">
              Current:{" "}
              <span className="text-foreground font-medium">
                {responseLabel(crm.response_status)}
              </span>
            </p>
            <div className="grid grid-cols-1 gap-2">
              {RESPONSE_OPTIONS.map((opt) => (
                <button
                  key={opt.value}
                  disabled={saving || crm.response_status === opt.value}
                  onClick={() => update({ response_status: opt.value })}
                  className={`flex items-center gap-3 rounded-md border px-4 py-3 text-sm text-left transition-colors disabled:opacity-50 ${
                    crm.response_status === opt.value
                      ? "border-primary/50 bg-primary/10 text-primary font-medium"
                      : "border-border bg-background hover:bg-accent hover:text-accent-foreground"
                  }`}
                >
                  <opt.icon className="h-4 w-4 shrink-0" />
                  {opt.label}
                  {crm.response_status === opt.value && (
                    <CheckCircle2 className="h-4 w-4 ml-auto text-primary" />
                  )}
                </button>
              ))}
            </div>
          </CardContent>
        </Card>

        {/* Meeting Booked */}
        <Card>
          <CardHeader>
            <CardTitle className="text-sm flex items-center gap-2">
              <CalendarCheck className="h-4 w-4 text-muted-foreground" />
              Meeting Status
            </CardTitle>
          </CardHeader>
          <CardContent className="space-y-4">
            <div className="flex items-center justify-between">
              <p className="text-sm text-muted-foreground">Meeting booked</p>
              <Badge variant={crm.meeting_booked ? "success" : "muted"}>
                {crm.meeting_booked ? "Yes" : "No"}
              </Badge>
            </div>

            <div className="grid grid-cols-2 gap-2">
              <Button
                variant={crm.meeting_booked ? "default" : "outline"}
                disabled={saving || crm.meeting_booked}
                onClick={() => update({ meeting_booked: true })}
                className="gap-2"
              >
                <CalendarCheck className="h-4 w-4" />
                Mark Booked
              </Button>
              <Button
                variant={!crm.meeting_booked ? "default" : "outline"}
                disabled={saving || !crm.meeting_booked}
                onClick={() => update({ meeting_booked: false })}
                className="gap-2"
              >
                <Clock className="h-4 w-4" />
                Not Yet
              </Button>
            </div>
          </CardContent>
        </Card>

        {/* Decision Maker contact info */}
        {(crm.decision_maker_name || crm.decision_maker_email || crm.decision_maker_linkedin) && (
          <Card>
            <CardHeader>
              <CardTitle className="text-sm flex items-center gap-2">
                <Phone className="h-4 w-4 text-muted-foreground" />
                Contact Details
              </CardTitle>
            </CardHeader>
            <CardContent className="space-y-2 text-sm">
              {crm.decision_maker_name && (
                <div className="flex justify-between">
                  <span className="text-muted-foreground">Name</span>
                  <span className="font-medium">{crm.decision_maker_name}</span>
                </div>
              )}
              {crm.decision_maker_email && (
                <div className="flex justify-between gap-4">
                  <span className="text-muted-foreground shrink-0">Email</span>
                  <span className="font-mono text-xs truncate">{crm.decision_maker_email}</span>
                </div>
              )}
              {crm.decision_maker_linkedin && (
                <div className="flex justify-between gap-4">
                  <span className="text-muted-foreground shrink-0">LinkedIn</span>
                  <a
                    href={crm.decision_maker_linkedin}
                    target="_blank"
                    rel="noopener noreferrer"
                    className="text-primary hover:underline text-xs truncate"
                  >
                    {crm.decision_maker_linkedin}
                  </a>
                </div>
              )}
            </CardContent>
          </Card>
        )}

        {/* Campaign stats */}
        <Card>
          <CardHeader>
            <CardTitle className="text-sm flex items-center gap-2">
              <CheckCircle2 className="h-4 w-4 text-muted-foreground" />
              Campaign Stats
            </CardTitle>
          </CardHeader>
          <CardContent className="space-y-2 text-sm">
            {crm.outreach_confidence_score !== null && crm.outreach_confidence_score !== undefined && (
              <div className="flex justify-between">
                <span className="text-muted-foreground">Confidence Score</span>
                <span className="font-semibold">{crm.outreach_confidence_score}%</span>
              </div>
            )}
            {crm.approved_messages_count !== undefined && (
              <div className="flex justify-between">
                <span className="text-muted-foreground">Approved Messages</span>
                <span className="font-semibold">{crm.approved_messages_count}</span>
              </div>
            )}
            <div className="flex justify-between">
              <span className="text-muted-foreground">Last Updated</span>
              <span>{formatDate(crm.updated_at)}</span>
            </div>
          </CardContent>
        </Card>
      </div>
    </div>
  );
}
