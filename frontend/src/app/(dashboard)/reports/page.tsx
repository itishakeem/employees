"use client";
import { useEffect, useRef, useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { Download, Eye, Code, FileText, X, Loader2 } from "lucide-react";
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

type PreviewMode = "pdf" | "markdown";

export default function ReportsPage() {
  const [preview, setPreview] = useState<Report | null>(null);
  const [previewMode, setPreviewMode] = useState<PreviewMode>("pdf");
  const [pdfUrl, setPdfUrl] = useState<string | null>(null);
  const [pdfLoading, setPdfLoading] = useState(false);
  const prevPdfUrl = useRef<string | null>(null);

  const { data, isLoading } = useQuery({
    queryKey: ["reports"],
    queryFn: () => api.get<Report[]>("/api/reports?limit=50"),
  });

  const reports = data?.data ?? [];

  // Revoke old blob URL when preview changes
  useEffect(() => {
    return () => {
      if (prevPdfUrl.current) URL.revokeObjectURL(prevPdfUrl.current);
    };
  }, []);

  async function openPreview(report: Report, mode: PreviewMode) {
    // Toggle off
    if (preview?.id === report.id && previewMode === mode) {
      closePreview();
      return;
    }

    // Fetch full report for markdown mode
    if (mode === "markdown" && !report.markdown) {
      const res = await api.get<Report>(`/api/reports/${report.id}`);
      if (res.data) report = res.data;
    }

    setPreview(report);
    setPreviewMode(mode);

    if (mode === "pdf") {
      setPdfLoading(true);
      // Revoke previous
      if (prevPdfUrl.current) {
        URL.revokeObjectURL(prevPdfUrl.current);
        prevPdfUrl.current = null;
      }
      setPdfUrl(null);
      try {
        const blob = await api.download(`/api/reports/${report.id}/pdf`);
        const url = URL.createObjectURL(blob);
        prevPdfUrl.current = url;
        setPdfUrl(url);
      } catch {
        setPdfUrl(null);
      } finally {
        setPdfLoading(false);
      }
    }
  }

  function closePreview() {
    setPreview(null);
    setPdfUrl(null);
    if (prevPdfUrl.current) {
      URL.revokeObjectURL(prevPdfUrl.current);
      prevPdfUrl.current = null;
    }
  }

  async function downloadPdf(report: Report) {
    const blob = await api.download(`/api/reports/${report.id}/pdf`);
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = `${(report.company_name ?? "report").replace(/ /g, "-")}-discovery-report.pdf`;
    a.click();
    URL.revokeObjectURL(url);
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
                  <TableRow
                    key={r.id}
                    className={preview?.id === r.id ? "bg-accent/30" : ""}
                  >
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
                        <Button
                          variant={preview?.id === r.id && previewMode === "pdf" ? "secondary" : "ghost"}
                          size="icon"
                          onClick={() => openPreview(r, "pdf")}
                          title="PDF Preview"
                        >
                          <Eye className="h-4 w-4" />
                        </Button>
                        <Button
                          variant={preview?.id === r.id && previewMode === "markdown" ? "secondary" : "ghost"}
                          size="icon"
                          onClick={() => openPreview(r, "markdown")}
                          title="Markdown Source"
                        >
                          <Code className="h-4 w-4" />
                        </Button>
                        <Button
                          variant="ghost"
                          size="icon"
                          onClick={() => downloadPdf(r)}
                          title="Download PDF"
                        >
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

      {/* Preview panel */}
      {preview && (
        <Card>
          <CardHeader className="flex-row items-center justify-between pb-3">
            <CardTitle className="text-sm flex items-center gap-2">
              <FileText className="h-4 w-4 text-muted-foreground" />
              {preview.company_name} — {previewMode === "pdf" ? "PDF Preview" : "Markdown Source"}
            </CardTitle>
            <div className="flex gap-2">
              <Button
                variant={previewMode === "pdf" ? "secondary" : "ghost"}
                size="sm"
                onClick={() => openPreview(preview, "pdf")}
              >
                PDF
              </Button>
              <Button
                variant={previewMode === "markdown" ? "secondary" : "ghost"}
                size="sm"
                onClick={() => openPreview(preview, "markdown")}
              >
                Markdown
              </Button>
              <Button variant="ghost" size="sm" onClick={() => downloadPdf(preview)}>
                <Download className="h-3.5 w-3.5 mr-1" />
                Download PDF
              </Button>
              <Button variant="ghost" size="icon" onClick={closePreview}>
                <X className="h-4 w-4" />
              </Button>
            </div>
          </CardHeader>
          <CardContent className="p-0">
            {previewMode === "pdf" ? (
              <div className="relative w-full" style={{ height: "75vh" }}>
                {pdfLoading && (
                  <div className="absolute inset-0 flex items-center justify-center bg-background/80 z-10 rounded-b-lg">
                    <Loader2 className="h-6 w-6 animate-spin text-muted-foreground" />
                    <span className="ml-2 text-sm text-muted-foreground">Generating PDF…</span>
                  </div>
                )}
                {pdfUrl && !pdfLoading && (
                  <iframe
                    src={pdfUrl}
                    className="w-full h-full rounded-b-lg border-0"
                    title={`${preview.company_name} Report PDF`}
                  />
                )}
                {!pdfUrl && !pdfLoading && (
                  <div className="flex items-center justify-center h-full text-sm text-muted-foreground">
                    PDF could not be generated for this report.
                  </div>
                )}
              </div>
            ) : (
              <pre className="text-xs bg-muted rounded-b-lg p-4 overflow-x-auto whitespace-pre-wrap max-h-[75vh]">
                {(preview as Report & { markdown?: string }).markdown ?? "Markdown not available — click the eye icon first."}
              </pre>
            )}
          </CardContent>
        </Card>
      )}
    </div>
  );
}
