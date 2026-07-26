"use client";
import { useParams } from "next/navigation";
import { useQuery } from "@tanstack/react-query";
import { useState } from "react";
import { ArrowLeft, Download } from "lucide-react";
import Link from "next/link";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { Skeleton } from "@/components/ui/skeleton";
import { api } from "@/lib/api";
import { formatConfidence, formatDate } from "@/lib/utils";
import type { CompanyDetail } from "@/types";

export default function CompanyDetailPage() {
  const { id } = useParams<{ id: string }>();
  const { data, isLoading } = useQuery({
    queryKey: ["company", id],
    queryFn: () => api.get<CompanyDetail>(`/api/companies/${id}`),
  });
  const [reportView, setReportView] = useState<"preview" | "markdown">("preview");

  const detail = data?.data;

  if (isLoading) {
    return <div className="space-y-4">{[1,2,3].map(n => <Skeleton key={n} className="h-32" />)}</div>;
  }
  if (!detail) return <p className="text-muted-foreground">Company not found.</p>;

  const { company: c, business_profile: bp, decision_makers: dms, bottlenecks, opportunities, roi_estimates, report } = detail;

  async function downloadReport() {
    if (!report) return;
    const blob = await api.download(`/api/reports/${report.id}/download`);
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = `${c.company_name}-discovery-report.md`;
    a.click();
    URL.revokeObjectURL(url);
  }

  return (
    <div className="space-y-6">
      <div className="flex items-center gap-3">
        <Link href="/companies"><Button variant="ghost" size="sm"><ArrowLeft className="h-4 w-4 mr-1" />Back</Button></Link>
        <div className="flex-1">
          <h2 className="text-xl font-bold">{c.company_name}</h2>
          <p className="text-sm text-muted-foreground">{c.industry} · {c.geographic_region}</p>
        </div>
        {report && (
          <Badge variant={report.completion_status === "complete" ? "success" : "warning"}>
            {report.completion_status}
          </Badge>
        )}
        {report && (
          <Button variant="outline" size="sm" onClick={downloadReport}>
            <Download className="h-4 w-4 mr-1" />Download Report
          </Button>
        )}
      </div>

      <Tabs defaultValue="profile">
        <TabsList>
          <TabsTrigger value="profile">Business Profile</TabsTrigger>
          <TabsTrigger value="people">Decision Makers</TabsTrigger>
          <TabsTrigger value="bottlenecks">Bottlenecks</TabsTrigger>
          <TabsTrigger value="opportunities">AI Opportunities</TabsTrigger>
          <TabsTrigger value="roi">ROI</TabsTrigger>
          <TabsTrigger value="report">Report</TabsTrigger>
        </TabsList>

        <TabsContent value="profile">
          <Card>
            <CardContent className="pt-6 space-y-3 text-sm">
              {bp ? (
                <>
                  <div><p className="text-muted-foreground">Revenue Model</p><p className="font-medium">{bp.revenue_model || "—"}</p></div>
                  <div><p className="text-muted-foreground">Company Size</p><p className="font-medium">{bp.company_size_estimate || "—"}</p></div>
                  <div><p className="text-muted-foreground">Growth Stage</p><p className="font-medium">{bp.growth_stage || "—"}</p></div>
                  <div><p className="text-muted-foreground">Confidence</p><p className="font-medium">{formatConfidence(bp.confidence_score)}</p></div>
                </>
              ) : (
                <p className="text-muted-foreground">No business profile available yet.</p>
              )}
            </CardContent>
          </Card>
        </TabsContent>

        <TabsContent value="people">
          <Card>
            <CardContent className="pt-6">
              {dms.length === 0 ? (
                <p className="text-muted-foreground text-sm">No decision makers identified yet.</p>
              ) : (
                <ul className="space-y-3">
                  {dms.map((dm) => (
                    <li key={dm.id} className="flex items-center gap-3 text-sm">
                      <div className="h-8 w-8 rounded-full bg-secondary flex items-center justify-center text-xs font-bold shrink-0">
                        {dm.name.charAt(0)}
                      </div>
                      <div>
                        <p className="font-medium">{dm.name}</p>
                        <p className="text-muted-foreground">{dm.role}</p>
                      </div>
                    </li>
                  ))}
                </ul>
              )}
            </CardContent>
          </Card>
        </TabsContent>

        <TabsContent value="bottlenecks">
          <div className="space-y-3">
            {bottlenecks.length === 0 ? (
              <Card><CardContent className="pt-6"><p className="text-muted-foreground text-sm">No bottlenecks identified yet.</p></CardContent></Card>
            ) : (
              bottlenecks.map((b) => (
                <Card key={b.id}>
                  <CardHeader className="pb-2">
                    <div className="flex items-center gap-2">
                      <Badge variant="outline">{b.bottleneck_category}</Badge>
                      <span className="text-xs text-muted-foreground">{formatConfidence(b.confidence_score)}</span>
                    </div>
                  </CardHeader>
                  <CardContent className="space-y-2 text-sm">
                    <p>{b.description}</p>
                    <p className="text-muted-foreground">Impact: {b.business_impact}</p>
                  </CardContent>
                </Card>
              ))
            )}
          </div>
        </TabsContent>

        <TabsContent value="opportunities">
          <div className="space-y-3">
            {opportunities.length === 0 ? (
              <Card><CardContent className="pt-6"><p className="text-muted-foreground text-sm">No AI opportunities identified yet.</p></CardContent></Card>
            ) : (
              opportunities.map((o) => (
                <Card key={o.id}>
                  <CardHeader className="pb-2">
                    <CardTitle className="text-sm">{o.recommended_capability}</CardTitle>
                  </CardHeader>
                  <CardContent className="text-sm">
                    <p className="text-muted-foreground">{o.expected_business_outcome}</p>
                    <p className="text-xs mt-1">Confidence: {formatConfidence(o.confidence_score)}</p>
                  </CardContent>
                </Card>
              ))
            )}
          </div>
        </TabsContent>

        <TabsContent value="roi">
          <div className="space-y-3">
            {roi_estimates.length === 0 ? (
              <Card><CardContent className="pt-6"><p className="text-muted-foreground text-sm">No ROI estimates available yet.</p></CardContent></Card>
            ) : (
              roi_estimates.map((r) => (
                <Card key={r.id}>
                  <CardContent className="pt-6 space-y-2 text-sm">
                    {r.time_saved_hours_per_week && <p>Time saved: <strong>{r.time_saved_hours_per_week}h/week</strong></p>}
                    {r.cost_reduction_estimate && <p>Cost reduction: <strong>{r.cost_reduction_estimate}</strong></p>}
                    {r.revenue_opportunity && <p>Revenue opportunity: <strong>{r.revenue_opportunity}</strong></p>}
                    <p className="text-muted-foreground text-xs">Confidence: {formatConfidence(r.confidence_score)}</p>
                  </CardContent>
                </Card>
              ))
            )}
          </div>
        </TabsContent>

        <TabsContent value="report">
          {!report ? (
            <Card><CardContent className="pt-6"><p className="text-muted-foreground text-sm">Report not yet generated.</p></CardContent></Card>
          ) : (
            <Card>
              <CardHeader className="flex-row items-center justify-between pb-3">
                <CardTitle className="text-sm">Business Discovery Report</CardTitle>
                <div className="flex gap-2">
                  <Button variant={reportView === "preview" ? "secondary" : "ghost"} size="sm" onClick={() => setReportView("preview")}>Preview</Button>
                  <Button variant={reportView === "markdown" ? "secondary" : "ghost"} size="sm" onClick={() => setReportView("markdown")}>Markdown</Button>
                </div>
              </CardHeader>
              <CardContent>
                {reportView === "preview" ? (
                  <p className="text-sm text-muted-foreground">{report.executive_summary}</p>
                ) : (
                  <pre className="text-xs bg-muted rounded-md p-4 overflow-x-auto whitespace-pre-wrap">
                    {report.markdown ?? "Markdown not available."}
                  </pre>
                )}
              </CardContent>
            </Card>
          )}
        </TabsContent>
      </Tabs>
    </div>
  );
}
