"use client";
import { useState } from "react";
import { useRouter } from "next/navigation";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Textarea } from "@/components/ui/textarea";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { api } from "@/lib/api";
import type { NewAssignmentRequest } from "@/types";

interface AssignmentResponse {
  assignment_id: string;
  stage: string;
}

export function AssignmentForm() {
  const router = useRouter();
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [form, setForm] = useState<NewAssignmentRequest>({
    industry: "",
    country: "",
    company_size_min: undefined,
    company_size_max: undefined,
    company_limit: 5,
    priority: "medium",
    notes: "",
  });

  function set<K extends keyof NewAssignmentRequest>(key: K, value: NewAssignmentRequest[K]) {
    setForm((prev) => ({ ...prev, [key]: value }));
  }

  function validate(): string | null {
    if (!form.industry.trim()) return "Industry is required";
    if (!form.country.trim()) return "Country is required";
    if (!form.company_limit || form.company_limit < 1) return "Company limit must be at least 1";
    return null;
  }

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    const validationError = validate();
    if (validationError) { setError(validationError); return; }

    setError(null);
    setLoading(true);
    try {
      const res = await api.post<AssignmentResponse>("/api/assignments", form);
      if (res.data?.assignment_id) {
        router.push(`/assignments/${res.data.assignment_id}/progress`);
      }
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Failed to create assignment");
    } finally {
      setLoading(false);
    }
  }

  return (
    <Card>
      <CardHeader>
        <CardTitle className="text-base">New Assignment</CardTitle>
      </CardHeader>
      <CardContent>
        <form onSubmit={handleSubmit} className="space-y-4">
          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
            <div className="space-y-1.5">
              <label className="text-sm font-medium">Industry *</label>
              <Input
                placeholder="e.g. Healthcare, Real Estate"
                value={form.industry}
                onChange={(e) => set("industry", e.target.value)}
                disabled={loading}
              />
            </div>
            <div className="space-y-1.5">
              <label className="text-sm font-medium">Country *</label>
              <Input
                placeholder="e.g. United Kingdom"
                value={form.country}
                onChange={(e) => set("country", e.target.value)}
                disabled={loading}
              />
            </div>
            <div className="space-y-1.5">
              <label className="text-sm font-medium">Company Size Min</label>
              <Input
                type="number"
                placeholder="e.g. 10"
                value={form.company_size_min ?? ""}
                onChange={(e) => set("company_size_min", e.target.value ? Number(e.target.value) : undefined)}
                disabled={loading}
              />
            </div>
            <div className="space-y-1.5">
              <label className="text-sm font-medium">Company Size Max</label>
              <Input
                type="number"
                placeholder="e.g. 500"
                value={form.company_size_max ?? ""}
                onChange={(e) => set("company_size_max", e.target.value ? Number(e.target.value) : undefined)}
                disabled={loading}
              />
            </div>
            <div className="space-y-1.5">
              <label className="text-sm font-medium">Company Limit *</label>
              <Input
                type="number"
                min={1}
                max={50}
                value={form.company_limit}
                onChange={(e) => set("company_limit", Number(e.target.value))}
                disabled={loading}
              />
            </div>
            <div className="space-y-1.5">
              <label className="text-sm font-medium">Priority *</label>
              <Select
                value={form.priority}
                onValueChange={(v) => set("priority", v as "high" | "medium" | "low")}
                disabled={loading}
              >
                <SelectTrigger>
                  <SelectValue />
                </SelectTrigger>
                <SelectContent>
                  <SelectItem value="high">High</SelectItem>
                  <SelectItem value="medium">Medium</SelectItem>
                  <SelectItem value="low">Low</SelectItem>
                </SelectContent>
              </Select>
            </div>
          </div>
          <div className="space-y-1.5">
            <label className="text-sm font-medium">Notes</label>
            <Textarea
              placeholder="Additional instructions for BDS-001…"
              value={form.notes ?? ""}
              onChange={(e) => set("notes", e.target.value)}
              disabled={loading}
              rows={3}
            />
          </div>
          {error && (
            <p className="text-sm text-red-400 bg-red-500/10 rounded-md px-3 py-2">{error}</p>
          )}
          <Button type="submit" disabled={loading} className="w-full sm:w-auto">
            {loading ? "Creating assignment…" : "Start Discovery"}
          </Button>
        </form>
      </CardContent>
    </Card>
  );
}
