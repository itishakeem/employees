"use client";
import { useParams } from "next/navigation";
import { useQuery } from "@tanstack/react-query";
import Link from "next/link";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { Skeleton } from "@/components/ui/skeleton";
import { AssignmentForm } from "@/components/employees/AssignmentForm";
import { api } from "@/lib/api";
import { formatDate, formatConfidence } from "@/lib/utils";
import type { Employee } from "@/types";

export default function EmployeeDetailPage() {
  const { id } = useParams<{ id: string }>();
  const { data, isLoading } = useQuery({
    queryKey: ["employee", id],
    queryFn: () => api.get<Employee>(`/api/employees/${id}`),
  });

  const emp = data?.data;

  if (isLoading) {
    return <div className="space-y-4">{[1,2,3].map(n => <Skeleton key={n} className="h-32" />)}</div>;
  }
  if (!emp) return <p className="text-muted-foreground">Employee not found.</p>;

  const memory = emp.memory_summary;

  return (
    <div className="space-y-6">
      {/* Identity */}
      <div className="flex items-start gap-4">
        <div className="space-y-1">
          <div className="flex items-center gap-2 flex-wrap">
            <Badge variant="outline" className="font-mono">{emp.id.toUpperCase()}</Badge>
            <Badge variant={emp.status === "active" ? "success" : "muted"}>{emp.status}</Badge>
            {emp.current_stage && <Badge variant="info">Stage: {emp.current_stage}</Badge>}
          </div>
          <h2 className="text-2xl font-bold">{emp.name}</h2>
          <p className="text-muted-foreground text-sm max-w-2xl">{emp.mission}</p>
        </div>
      </div>

      <div className="grid grid-cols-1 gap-4 lg:grid-cols-3">
        {/* Stats */}
        <div className="space-y-4">
          <Card>
            <CardHeader><CardTitle className="text-sm">Performance</CardTitle></CardHeader>
            <CardContent className="grid grid-cols-2 gap-3 text-sm">
              <div>
                <p className="text-muted-foreground">Reports</p>
                <p className="font-semibold text-lg">{emp.reports_generated}</p>
              </div>
              <div>
                <p className="text-muted-foreground">Confidence</p>
                <p className="font-semibold text-lg">{formatConfidence(emp.confidence_last_run)}</p>
              </div>
            </CardContent>
          </Card>

          {/* Memory Summary */}
          {memory && (
            <Card>
              <CardHeader><CardTitle className="text-sm">Memory Summary</CardTitle></CardHeader>
              <CardContent className="grid grid-cols-2 gap-2 text-sm">
                {(["working", "episodic", "longterm", "semantic"] as const).map((layer) => (
                  <div key={layer} className="flex items-center justify-between">
                    <span className="text-muted-foreground capitalize">{layer}</span>
                    <span className="font-medium">{memory[layer]}</span>
                  </div>
                ))}
              </CardContent>
            </Card>
          )}
        </div>

        {/* Responsibilities + Recent Reports */}
        <div className="space-y-4">
          <Card>
            <CardHeader><CardTitle className="text-sm">Responsibilities</CardTitle></CardHeader>
            <CardContent>
              <ul className="space-y-1.5">
                {emp.responsibilities.map((r, i) => (
                  <li key={i} className="flex gap-2 text-sm">
                    <span className="text-primary shrink-0">·</span>
                    <span className="text-muted-foreground">{r}</span>
                  </li>
                ))}
              </ul>
            </CardContent>
          </Card>

          {emp.recent_reports && emp.recent_reports.length > 0 && (
            <Card>
              <CardHeader><CardTitle className="text-sm">Recent Reports</CardTitle></CardHeader>
              <CardContent className="space-y-2">
                {emp.recent_reports.map((r) => (
                  <Link key={r.id} href={`/reports`} className="block">
                    <div className="flex items-center justify-between text-sm hover:bg-accent rounded-md p-2 transition-colors">
                      <span className="font-medium truncate">{r.company_name}</span>
                      <span className="text-muted-foreground shrink-0 ml-2">{formatDate(r.created_at)}</span>
                    </div>
                  </Link>
                ))}
              </CardContent>
            </Card>
          )}
        </div>

        {/* Assignment form */}
        <div>
          <AssignmentForm />
        </div>
      </div>
    </div>
  );
}
