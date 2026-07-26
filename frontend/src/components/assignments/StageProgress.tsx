import { CheckCircle, Circle, XCircle, Loader2, AlertTriangle, MinusCircle } from "lucide-react";
import { cn } from "@/lib/utils";
import type { AssignmentStage } from "@/types";

type StageStatus = "waiting" | "running" | "complete" | "failed" | "escalated" | "skipped";

interface StageProgressProps {
  stages: AssignmentStage[];
  liveStatuses: Record<string, string>;
}

const STAGE_DISPLAY: Record<string, string> = {
  receive: "1. Receive Assignment",
  discovery: "2. Company Discovery",
  qualification: "3. Qualification",
  research: "4. Business Research",
  decision_makers: "5. Decision Makers",
  analysis: "6. Operational Analysis",
  bottlenecks: "7. Bottleneck Identification",
  opportunities: "8. AI Opportunities",
  roi: "9. ROI Estimation",
  report: "10. Report Compilation",
};

function StageIcon({ status }: { status: StageStatus }) {
  switch (status) {
    case "complete":
      return <CheckCircle className="h-5 w-5 text-green-400 shrink-0" />;
    case "running":
      return <Loader2 className="h-5 w-5 text-blue-400 shrink-0 animate-spin" />;
    case "failed":
      return <XCircle className="h-5 w-5 text-red-400 shrink-0" />;
    case "escalated":
      return <AlertTriangle className="h-5 w-5 text-yellow-400 shrink-0" />;
    case "skipped":
      return <MinusCircle className="h-5 w-5 text-muted-foreground shrink-0" />;
    default:
      return <Circle className="h-5 w-5 text-muted-foreground shrink-0" />;
  }
}

function statusLabel(status: StageStatus): string {
  return {
    waiting: "Waiting",
    running: "Running",
    complete: "Complete",
    failed: "Failed",
    escalated: "Escalated",
    skipped: "Skipped",
  }[status] ?? status;
}

export function StageProgress({ stages, liveStatuses }: StageProgressProps) {
  return (
    <ol className="space-y-2">
      {stages.map((stage) => {
        const live = liveStatuses[stage.stage_name] as StageStatus | undefined;
        const status = (live ?? stage.status) as StageStatus;
        const display = STAGE_DISPLAY[stage.stage_name] ?? stage.stage_name;

        return (
          <li
            key={stage.stage_name}
            className={cn(
              "flex items-center gap-3 rounded-lg border p-3 transition-colors",
              status === "running" && "border-blue-500/30 bg-blue-500/5",
              status === "complete" && "border-green-500/20 bg-green-500/5",
              status === "failed" && "border-red-500/20 bg-red-500/5",
              status === "escalated" && "border-yellow-500/20 bg-yellow-500/5",
              status === "waiting" && "border-border",
              status === "skipped" && "border-border opacity-60",
            )}
          >
            <StageIcon status={status} />
            <div className="flex-1 min-w-0">
              <p className="text-sm font-medium text-foreground">{display}</p>
            </div>
            <span
              className={cn(
                "text-xs font-medium shrink-0",
                status === "complete" && "text-green-400",
                status === "running" && "text-blue-400",
                status === "failed" && "text-red-400",
                status === "escalated" && "text-yellow-400",
                status === "waiting" && "text-muted-foreground",
              )}
            >
              {statusLabel(status)}
            </span>
          </li>
        );
      })}
    </ol>
  );
}
