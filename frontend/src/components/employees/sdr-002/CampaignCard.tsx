"use client";

import Link from "next/link";
import { Badge } from "@/components/ui/badge";
import { formatDate } from "@/lib/utils";
import { cn } from "@/lib/utils";
import type { CampaignStatus } from "@/types";

interface CampaignCardData {
  id: string;
  company_name?: string | null;
  decision_maker_name?: string | null;
  status: CampaignStatus;
  outreach_confidence_score: number | null;
  created_at: string;
}

interface CampaignCardProps {
  campaign: CampaignCardData;
}

const STATUS_CONFIG: Record<CampaignStatus, { variant: "warning" | "success" | "info" | "muted" | "destructive"; label: string }> = {
  draft: { variant: "muted", label: "Draft" },
  generating: { variant: "info", label: "Generating" },
  pending_approval: { variant: "warning", label: "Pending Approval" },
  ready_to_send: { variant: "success", label: "Ready to Send" },
  active: { variant: "info", label: "Active" },
  completed: { variant: "success", label: "Completed" },
  escalated: { variant: "destructive", label: "Escalated" },
  rejected: { variant: "muted", label: "Rejected" },
};

function ConfidenceGauge({ score }: { score: number | null }) {
  if (score === null) {
    return <span className="text-xs text-muted-foreground">—</span>;
  }

  const color =
    score >= 75 ? "bg-green-500" : score >= 50 ? "bg-yellow-500" : "bg-red-500";

  return (
    <div className="flex items-center gap-2">
      <div className="h-1.5 w-16 rounded-full bg-muted overflow-hidden">
        <div
          className={cn("h-full rounded-full transition-all", color)}
          style={{ width: `${score}%` }}
        />
      </div>
      <span className="text-xs font-medium tabular-nums">{score}%</span>
    </div>
  );
}

export function CampaignCard({ campaign }: CampaignCardProps) {
  const statusCfg = STATUS_CONFIG[campaign.status] ?? { variant: "default", label: campaign.status };

  return (
    <Link href={`/outreach/${campaign.id}`}>
      <div className="rounded-lg border border-border bg-card p-4 hover:border-primary/40 hover:shadow-sm transition-all cursor-pointer space-y-3">
        <div className="flex items-start justify-between gap-2">
          <div className="flex-1 min-w-0">
            <p className="font-semibold text-sm text-foreground truncate">{campaign.company_name}</p>
            {campaign.decision_maker_name && (
              <p className="text-xs text-muted-foreground truncate">{campaign.decision_maker_name}</p>
            )}
          </div>
          <Badge variant={statusCfg.variant} className="shrink-0 text-xs">
            {statusCfg.label}
          </Badge>
        </div>

        <div className="flex items-center justify-between text-xs text-muted-foreground">
          <ConfidenceGauge score={campaign.outreach_confidence_score} />
          <span>{formatDate(campaign.created_at)}</span>
        </div>
      </div>
    </Link>
  );
}
