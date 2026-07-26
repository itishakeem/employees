"use client";

import { useState } from "react";
import { useRouter } from "next/navigation";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { Plus, Loader2, X } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { CampaignCard } from "@/components/employees/sdr-002/CampaignCard";
import { api } from "@/lib/api";
import { formatDate } from "@/lib/utils";
import type { OutreachCampaign, Report } from "@/types";

// ---------------------------------------------------------------------------
// New-campaign modal
// ---------------------------------------------------------------------------

interface NewCampaignModalProps {
  onClose: () => void;
}

function NewCampaignModal({ onClose }: NewCampaignModalProps) {
  const router = useRouter();
  const queryClient = useQueryClient();

  const [selectedReportId, setSelectedReportId] = useState("");
  const [tone, setTone] = useState<"professional" | "friendly" | "assertive">("professional");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const { data: reportsRes, isLoading: loadingReports } = useQuery({
    queryKey: ["reports-for-campaign-modal"],
    queryFn: () => api.get<Report[]>("/api/reports?limit=100"),
    staleTime: 60_000,
  });

  const reports = reportsRes?.data ?? [];

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    if (!selectedReportId) {
      setError("Please select a BDR Report.");
      return;
    }
    setLoading(true);
    setError(null);
    try {
      const res = await api.post<{ campaign_id: string }>("/api/outreach", {
        bdr_report_id: selectedReportId,
        campaign_settings: {
          tone,
        },
      });
      if (res.data?.campaign_id) {
        queryClient.invalidateQueries({ queryKey: ["campaigns"] });
        router.push(`/outreach/${res.data.campaign_id}`);
      }
    } catch (err: unknown) {
      const msg = err instanceof Error ? err.message : "";
      if (msg === "duplicate_campaign") {
        setError("A campaign for this report was already created recently. Open it from the list below.");
      } else if (!msg || msg === "Failed to fetch") {
        setError("Cannot reach the server. Make sure the backend is running on port 8000.");
      } else {
        setError(msg);
      }
      setLoading(false);
    }
  }

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/50">
      <div className="bg-card border border-border rounded-xl shadow-xl w-full max-w-md p-6 space-y-5">
        <div className="flex items-center justify-between">
          <h3 className="font-semibold text-base">New Outreach Campaign</h3>
          <button
            onClick={onClose}
            className="text-muted-foreground hover:text-foreground transition-colors"
          >
            <X className="h-4 w-4" />
          </button>
        </div>

        <form onSubmit={handleSubmit} className="space-y-4">
          {/* BDR Report selector */}
          <div>
            <label className="text-xs font-medium text-muted-foreground block mb-1">
              BDR Report <span className="text-destructive">*</span>
            </label>
            {loadingReports ? (
              <div className="flex items-center gap-2 text-sm text-muted-foreground py-2">
                <Loader2 className="h-3 w-3 animate-spin" />
                Loading reports…
              </div>
            ) : reports.length === 0 ? (
              <p className="text-xs text-muted-foreground py-2">
                No BDR reports available. Run a discovery assignment first.
              </p>
            ) : (
              <select
                value={selectedReportId}
                onChange={(e) => setSelectedReportId(e.target.value)}
                className="w-full rounded-md border border-border bg-background px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-ring"
              >
                <option value="">Select a BDR report…</option>
                {reports.map((r) => (
                  <option key={r.id} value={r.id}>
                    {r.company_name ?? "Unknown"} — {formatDate(r.created_at)}
                  </option>
                ))}
              </select>
            )}
          </div>

          {/* Tone */}
          <div>
            <label className="text-xs font-medium text-muted-foreground block mb-1">
              Tone
            </label>
            <select
              value={tone}
              onChange={(e) => setTone(e.target.value as typeof tone)}
              className="w-full rounded-md border border-border bg-background px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-ring"
            >
              <option value="professional">Professional</option>
              <option value="friendly">Friendly</option>
              <option value="assertive">Assertive</option>
            </select>
          </div>

          {error && <p className="text-xs text-destructive">{error}</p>}

          <div className="flex gap-2 pt-1">
            <Button
              type="submit"
              disabled={loading || !selectedReportId}
              className="flex-1"
            >
              {loading && <Loader2 className="h-4 w-4 animate-spin mr-2" />}
              {loading ? "Creating…" : "Create Campaign"}
            </Button>
            <Button
              type="button"
              variant="outline"
              onClick={onClose}
              disabled={loading}
            >
              Cancel
            </Button>
          </div>
        </form>
      </div>
    </div>
  );
}

// ---------------------------------------------------------------------------
// Campaign list page
// ---------------------------------------------------------------------------

const PIPELINE_STATS = [
  { key: "pending_approval" as const, label: "Awaiting Review" },
  { key: "ready_to_send" as const,   label: "Ready to Send"  },
  { key: "escalated" as const,       label: "Escalated"      },
] satisfies { key: import("@/types").CampaignStatus; label: string }[];

export default function OutreachPage() {
  const [showModal, setShowModal] = useState(false);

  const { data, isLoading } = useQuery({
    queryKey: ["campaigns"],
    queryFn: () => api.get<OutreachCampaign[]>("/api/outreach"),
    refetchInterval: 30_000,
  });

  const campaigns = data?.data ?? [];

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex items-center justify-between">
        <div>
          <h2 className="text-xl font-bold">Outreach Campaigns</h2>
          <p className="text-sm text-muted-foreground">
            SDR-002 personalised outreach generated from Business Discovery Reports
          </p>
        </div>
        <Button onClick={() => setShowModal(true)} className="gap-2">
          <Plus className="h-4 w-4" />
          New Campaign
        </Button>
      </div>

      {/* Campaign grid */}
      {isLoading ? (
        <div className="flex items-center justify-center h-48">
          <Loader2 className="h-6 w-6 animate-spin text-muted-foreground" />
        </div>
      ) : campaigns.length === 0 ? (
        <Card>
          <CardContent className="py-12 text-center">
            <p className="text-muted-foreground text-sm">No campaigns yet.</p>
            <p className="text-muted-foreground text-xs mt-1">
              Click <strong>New Campaign</strong> to generate outreach from a BDR report.
            </p>
          </CardContent>
        </Card>
      ) : (
        <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-3">
          {campaigns.map((campaign) => (
            <CampaignCard key={campaign.id} campaign={campaign} />
          ))}
        </div>
      )}

      {/* Pipeline summary */}
      {campaigns.length > 0 && (
        <Card>
          <CardHeader>
            <CardTitle className="text-sm">Pipeline Summary</CardTitle>
          </CardHeader>
          <CardContent>
            <div className="grid grid-cols-3 gap-4 text-center text-sm">
              {PIPELINE_STATS.map(({ key, label }) => (
                <div key={key}>
                  <p className="text-2xl font-bold">
                    {campaigns.filter((c) => c.status === key).length}
                  </p>
                  <p className="text-xs text-muted-foreground">{label}</p>
                </div>
              ))}
            </div>
          </CardContent>
        </Card>
      )}

      {showModal && <NewCampaignModal onClose={() => setShowModal(false)} />}
    </div>
  );
}
