"use client";

import { useParams } from "next/navigation";
import Link from "next/link";
import { useQuery } from "@tanstack/react-query";
import { ArrowLeft, Loader2, Lightbulb } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { SequenceTimeline } from "@/components/employees/sdr-002/SequenceTimeline";
import { api } from "@/lib/api";
import { formatDate } from "@/lib/utils";
import type { OutreachMessage } from "@/types";

interface SequenceResponse {
  id: string;
  campaign_id: string;
  schedule: Array<{
    step: number;
    message_type: string;
    recommended_send_day: number;
  }>;
  current_step: number;
  created_at: string;
  messages: OutreachMessage[];
}

const MESSAGE_TYPE_LABELS: Record<string, string> = {
  cold_email: "Cold Email",
  email_followup_1: "Follow-Up #1",
  email_followup_2: "Follow-Up #2",
  email_breakup: "Break-Up Email",
};

export default function CampaignSequencePage() {
  const { id } = useParams<{ id: string }>();

  const { data, isLoading, error } = useQuery({
    queryKey: ["campaign-sequence", id],
    queryFn: () => api.get<SequenceResponse>(`/api/outreach/${id}/sequence`),
    staleTime: 30_000,
  });

  const sequence = data?.data;

  if (isLoading) {
    return (
      <div className="flex items-center justify-center h-64">
        <Loader2 className="h-6 w-6 animate-spin text-muted-foreground" />
      </div>
    );
  }

  if (error || !sequence) {
    return (
      <div className="space-y-4">
        <Link href={`/outreach/${id}`}>
          <Button variant="ghost" size="sm" className="gap-1">
            <ArrowLeft className="h-4 w-4" />
            Back to Campaign
          </Button>
        </Link>
        <p className="text-muted-foreground text-center py-12">
          Sequence not yet generated for this campaign.
        </p>
      </div>
    );
  }

  const sequenceMessages = sequence.messages.filter(
    (m) => m.message_type !== "cold_email",
  );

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
          <h2 className="text-xl font-bold">Outreach Sequence</h2>
          <p className="text-sm text-muted-foreground">
            {sequence.schedule.length}-step sequence created {formatDate(sequence.created_at)}
          </p>
        </div>
      </div>

      {/* Timeline + messages layout */}
      <div className="grid grid-cols-1 gap-6 lg:grid-cols-3">
        {/* Timeline */}
        <Card className="lg:col-span-1 self-start">
          <CardHeader>
            <CardTitle className="text-sm">Schedule</CardTitle>
          </CardHeader>
          <CardContent>
            <SequenceTimeline
              schedule={sequence.schedule}
              currentStep={sequence.current_step}
            />
          </CardContent>
        </Card>

        {/* Follow-up message cards */}
        <div className="lg:col-span-2 space-y-4">
          {sequenceMessages.length === 0 ? (
            <p className="text-muted-foreground text-sm">No follow-up messages yet.</p>
          ) : (
            sequenceMessages.map((message) => (
              <Card key={message.id}>
                <CardHeader className="pb-3">
                  <div className="flex items-center justify-between gap-2">
                    <CardTitle className="text-sm font-semibold">
                      {MESSAGE_TYPE_LABELS[message.message_type] ?? message.message_type}
                    </CardTitle>
                    <Badge
                      variant={
                        message.approval_status === "approved"
                          ? "success"
                          : message.approval_status === "edited"
                          ? "info"
                          : message.approval_status === "rejected"
                          ? "destructive"
                          : "warning"
                      }
                      className="capitalize"
                    >
                      {message.approval_status}
                    </Badge>
                  </div>
                </CardHeader>
                <CardContent className="space-y-3">
                  {/* New value point callout */}
                  {!!(message.content as Record<string, unknown>)?.new_value_point && (
                    <div className="flex items-start gap-2 rounded-md bg-primary/10 border border-primary/20 p-3">
                      <Lightbulb className="h-4 w-4 text-primary shrink-0 mt-0.5" />
                      <div>
                        <p className="text-xs font-semibold text-primary mb-0.5">
                          New Value Point
                        </p>
                        <p className="text-xs text-foreground">
                          {String((message.content as Record<string, unknown>).new_value_point)}
                        </p>
                      </div>
                    </div>
                  )}

                  {/* Message body */}
                  <div className="rounded-md bg-muted/50 p-3 text-sm text-foreground whitespace-pre-wrap leading-relaxed font-mono">
                    {message.rendered_body || "(No preview available)"}
                  </div>
                </CardContent>
              </Card>
            ))
          )}
        </div>
      </div>
    </div>
  );
}
