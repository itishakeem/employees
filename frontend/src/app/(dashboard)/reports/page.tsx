"use client";
import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { Download, Eye, Code } from "lucide-react";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";
import {
  Table, TableBody, TableCell, TableHead, TableHeader, TableRow,
} from "@/components/ui/table";
import { Skeleton } from "@/components/ui/skeleton";
import { api } from "@/lib/api";
import { formatDate, formatConfidence } from "@/lib/utils";
import type { Report } from "@/types";

export default function ReportsPage() {
  const [preview, setPreview] = useState<Report | null>(null);
  const [previewMode, setPreviewMode] = useState<"preview" | "markdown">("preview");

  const { data, isLoading } = useQuery({
    queryKey: ["reports"],
    queryFn: () => api.get<Report[]>("/api/reports?limit=50"),
  });

  const reports = data?.data ?? [];

  async function download(report: Report) {
    const blob = await api.download(`/api/reports/${report.id}/download`);
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = `${(report.company_name ?? "report").replace(/ /g, "-")}-discovery-report.md`;
    a.click();
    URL.revokeObjectURL(url);
  }

  async function showPreview(report: Report) {
    if (preview?.id === report.id) {
      setPreview(null);
      return;
    }
    const res = await api.get<Report>(`/api/reports/${report.id}`);
    if (res.data) setPreview(res.data);
    setPreviewMode("preview");
  }

  return (
    <div className="space-y-6">
      <div>
        <h2 className="text-2xl font-bold">Reports</h2>
        <p className="text-muted-foreground text-sm mt-1">All generated Business Discovery Reports</p>
      </div>

      <Card>
        <CardHeader>
          <CardTitle className="text-base">
            {isLoading ? "Loading…" : `${reports.length} reports`}
          </CardTitle>
        </CardHeader>
        <CardContent className="p-0">
          {isLoading ? (
            <div className="p-4 space-y-3">{[1,2,3].map(n => <Skeleton key={n} className="h-12" />)}</div>
          ) : reports.length === 0 ? (
            <div className="py-16 text-center text-sm text-muted-foreground">No reports generated yet.</div>
          ) : (
            <Table>
              <TableHeader>
                <TableRow>
                  <TableHead>Company</TableHead>
                  <TableHead>Industry</TableHead>
                  <TableHead>Status</TableHead>
                  <TableHead>Confidence</TableHead>
                  <TableHead>Generated</TableHead>
                  <TableHead className="text-right">Actions</TableHead>
                </TableRow>
              </TableHeader>
              <TableBody>
                {reports.map((r) => (
                  <TableRow key={r.id}>
                    <TableCell className="font-medium">{r.company_name ?? "—"}</TableCell>
                    <TableCell className="text-muted-foreground">{r.industry ?? "—"}</TableCell>
                    <TableCell>
                      <Badge variant={r.completion_status === "complete" ? "success" : "warning"}>
                        {r.completion_status}
                      </Badge>
                    </TableCell>
                    <TableCell>{formatConfidence(r.overall_confidence_score)}</TableCell>
                    <TableCell className="text-muted-foreground">{formatDate(r.created_at)}</TableCell>
                    <TableCell className="text-right">
                      <div className="flex justify-end gap-1">
                        <Button variant="ghost" size="icon" onClick={() => showPreview(r)} title="Preview">
                          <Eye className="h-4 w-4" />
                        </Button>
                        <Button variant="ghost" size="icon" onClick={() => { showPreview(r); setPreviewMode("markdown"); }} title="Markdown">
                          <Code className="h-4 w-4" />
                        </Button>
                        <Button variant="ghost" size="icon" onClick={() => download(r)} title="Download">
                          <Download className="h-4 w-4" />
                        </Button>
                      </div>
                    </TableCell>
                  </TableRow>
                ))}
              </TableBody>
            </Table>
          )}
        </CardContent>
      </Card>

      {/* Inline preview panel */}
      {preview && (
        <Card>
          <CardHeader className="flex-row items-center justify-between pb-3">
            <CardTitle className="text-sm">{preview.company_name} — Report Preview</CardTitle>
            <div className="flex gap-2">
              <Button variant={previewMode === "preview" ? "secondary" : "ghost"} size="sm" onClick={() => setPreviewMode("preview")}>Preview</Button>
              <Button variant={previewMode === "markdown" ? "secondary" : "ghost"} size="sm" onClick={() => setPreviewMode("markdown")}>Markdown</Button>
              <Button variant="ghost" size="sm" onClick={() => setPreview(null)}>Close</Button>
            </div>
          </CardHeader>
          <CardContent>
            {previewMode === "preview" ? (
              <p className="text-sm text-muted-foreground">{preview.executive_summary ?? "No executive summary available."}</p>
            ) : (
              <pre className="text-xs bg-muted rounded-md p-4 overflow-x-auto whitespace-pre-wrap max-h-96">
                {preview.markdown ?? "Markdown content not available."}
              </pre>
            )}
          </CardContent>
        </Card>
      )}
    </div>
  );
}
