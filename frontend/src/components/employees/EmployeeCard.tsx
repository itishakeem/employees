"use client";
import { useRouter } from "next/navigation";
import { Card, CardContent, CardHeader } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { formatConfidence } from "@/lib/utils";
import type { Employee } from "@/types";

interface EmployeeCardProps {
  employee: Employee;
}

export function EmployeeCard({ employee: emp }: EmployeeCardProps) {
  const router = useRouter();

  return (
    <Card
      className="cursor-pointer hover:border-primary/50 transition-colors"
      onClick={() => router.push(`/employees/${emp.id}`)}
    >
      <CardHeader className="pb-3">
        <div className="flex items-start justify-between gap-2">
          <div>
            <div className="flex items-center gap-2">
              <Badge variant="outline" className="text-xs font-mono">{emp.id.toUpperCase()}</Badge>
              <Badge variant={emp.status === "active" ? "success" : "muted"}>
                {emp.status}
              </Badge>
            </div>
            <h3 className="mt-2 font-semibold text-foreground">{emp.name}</h3>
          </div>
        </div>
      </CardHeader>
      <CardContent className="space-y-3">
        <p className="text-xs text-muted-foreground line-clamp-2">{emp.mission}</p>
        <div className="grid grid-cols-2 gap-2 text-xs">
          <div>
            <p className="text-muted-foreground">Current Stage</p>
            <p className="font-medium text-foreground">{emp.current_stage ?? "Idle"}</p>
          </div>
          {emp.id === "sdr-002" ? (
            <>
              <div>
                <p className="text-muted-foreground">Campaigns</p>
                <p className="font-medium text-foreground">{(emp as Employee & { campaigns_generated?: number }).campaigns_generated ?? 0}</p>
              </div>
              <div>
                <p className="text-muted-foreground">Channel</p>
                <p className="font-medium text-foreground">Email · LinkedIn</p>
              </div>
            </>
          ) : (
            <>
              <div>
                <p className="text-muted-foreground">Confidence</p>
                <p className="font-medium text-foreground">{formatConfidence(emp.confidence_last_run)}</p>
              </div>
              <div>
                <p className="text-muted-foreground">Reports</p>
                <p className="font-medium text-foreground">{emp.reports_generated}</p>
              </div>
            </>
          )}
          {emp.current_assignment_id && (
            <div>
              <p className="text-muted-foreground">Assignment</p>
              <p className="font-medium text-foreground truncate">{emp.target_industry ?? "Active"}</p>
            </div>
          )}
        </div>
      </CardContent>
    </Card>
  );
}
