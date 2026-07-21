import { Badge } from "@/components/ui/badge";
import { formatRelativeTime } from "@/lib/utils";
import type { Assignment } from "@/types";

interface ActivityFeedProps {
  assignments: Assignment[];
}

const statusVariant: Record<string, "success" | "info" | "warning" | "destructive" | "muted"> = {
  complete: "success",
  in_progress: "info",
  needs_validation: "warning",
  rework_required: "destructive",
};

export function ActivityFeed({ assignments }: ActivityFeedProps) {
  if (assignments.length === 0) {
    return (
      <div className="py-8 text-center text-sm text-muted-foreground">
        No recent activity
      </div>
    );
  }

  return (
    <ul className="space-y-3">
      {assignments.map((a) => (
        <li key={a.id} className="flex items-start gap-3">
          <div className="mt-1 h-2 w-2 rounded-full bg-primary shrink-0" />
          <div className="flex-1 min-w-0">
            <div className="flex items-center gap-2 flex-wrap">
              <span className="text-sm font-medium text-foreground truncate">
                {a.target_industry} — {a.geographic_region}
              </span>
              <Badge variant={statusVariant[a.status] ?? "muted"} className="shrink-0">
                {a.status.replace("_", " ")}
              </Badge>
            </div>
            <p className="text-xs text-muted-foreground mt-0.5">
              Stage: {a.stage} · {formatRelativeTime(a.created_at)}
            </p>
          </div>
        </li>
      ))}
    </ul>
  );
}
