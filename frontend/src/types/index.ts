// TechNova OS v1 — shared TypeScript types
// These mirror the FastAPI API response shapes from api/routers/*

export interface ApiResponse<T> {
  data: T | null;
  error: string | null;
  meta: Record<string, unknown>;
}

// ── Auth ─────────────────────────────────────────────────────────────────────

export interface User {
  id: string;
  email: string;
  role: string;
  created_at: string;
}

export interface LoginResponse {
  user_id: string;
  email: string;
  role: string;
}

// ── Digital Employee ──────────────────────────────────────────────────────────

export interface Employee {
  id: string;
  name: string;
  mission: string;
  status: "active" | "inactive";
  current_assignment_id: string | null;
  current_stage: string | null;
  confidence_last_run: number | null;
  reports_generated: number;
  responsibilities: string[];
  // Detail-only fields
  memory_summary?: MemorySummary;
  recent_reports?: ReportSummary[];
  // Joined fields from current assignment
  target_industry?: string;
  geographic_region?: string;
}

export interface MemorySummary {
  working: number;
  episodic: number;
  longterm: number;
  semantic: number;
}

// ── Assignment ────────────────────────────────────────────────────────────────

export interface Assignment {
  id: string;
  target_industry: string;
  geographic_region: string;
  stage: string;
  status: "in_progress" | "needs_validation" | "complete" | "rework_required";
  assigned_to: string;
  sales_manager_id: string;
  created_at: string;
  completed_at: string | null;
  icp_id?: string;
  stages?: AssignmentStage[];
}

export interface AssignmentStage {
  stage_name: string;
  status: "waiting" | "running" | "complete" | "failed" | "escalated";
}

export interface NewAssignmentRequest {
  industry: string;
  country: string;
  company_size_min?: number;
  company_size_max?: number;
  company_limit: number;
  priority: "high" | "medium" | "low";
  notes?: string;
}

// ── Progress (WebSocket) ──────────────────────────────────────────────────────

export interface ProgressEvent {
  assignment_id: string;
  stage_name: string;
  status: "waiting" | "running" | "complete" | "failed" | "escalated";
  escalation_id?: string | null;
  company_name?: string | null;
  timestamp: string;
  type?: "ping"; // keepalive
}

export interface EscalationAlert {
  escalation_id: string;
  stage_name: string;
  company_name: string | null;
  timestamp: string;
}

// ── Company ───────────────────────────────────────────────────────────────────

export interface Company {
  id: string;
  company_name: string;
  industry: string;
  geographic_region: string;
  company_domain: string;
  priority_score: number;
  legitimacy_verified: boolean;
  qualified_at: string;
  assignment_id: string;
  overall_confidence_score?: number | null;
  completion_status?: string | null;
}

export interface CompanyDetail {
  company: Company;
  business_profile: BusinessProfile | null;
  decision_makers: DecisionMaker[];
  bottlenecks: Bottleneck[];
  opportunities: Opportunity[];
  roi_estimates: ROIEstimate[];
  report: Report | null;
}

export interface BusinessProfile {
  id: string;
  qualified_company_id: string;
  products_services: unknown;
  revenue_model: string;
  customer_segments: unknown;
  company_size_estimate: string;
  growth_stage: string;
  sources: unknown;
  confidence_score: number;
}

export interface DecisionMaker {
  id: string;
  qualified_company_id: string;
  name: string;
  role: string;
  public_contact_info: string;
}

export interface Bottleneck {
  id: string;
  qualified_company_id: string;
  bottleneck_category: string;
  description: string;
  business_impact: string;
  evidence: unknown;
  confidence_score: number;
}

export interface Opportunity {
  id: string;
  qualified_company_id: string;
  bottleneck_id: string;
  recommended_capability: string;
  expected_business_outcome: string;
  confidence_score: number;
  not_applicable: boolean;
}

export interface ROIEstimate {
  id: string;
  opportunity_id: string;
  time_saved_hours_per_week?: number;
  cost_reduction_estimate?: string;
  revenue_opportunity?: string;
  assumptions: string[];
  confidence_score: number;
}

// ── Report ────────────────────────────────────────────────────────────────────

export interface Report {
  id: string;
  assignment_id: string;
  qualified_company_id: string;
  completion_status: "complete" | "needs_validation" | "rework_required";
  overall_confidence_score: number;
  executive_summary: string;
  created_at: string;
  company_name?: string;
  industry?: string;
  markdown?: string | null;
}

export interface ReportSummary {
  id: string;
  created_at: string;
  completion_status: string;
  overall_confidence_score: number;
  company_name: string;
}

// ── KPIs ──────────────────────────────────────────────────────────────────────

export interface KPIs {
  reports_generated: number;
  avg_confidence: number | null;
  avg_completion_time_minutes: number | null;
  escalation_rate: number;
  industries_processed: number;
  opportunities_found: number;
  active_employees: number;
  active_assignments: number;
  companies_discovered: number;
  open_escalations: number;
}

// ── Memory ────────────────────────────────────────────────────────────────────

export type MemoryLayerName = "working" | "episodic" | "longterm" | "semantic";

export interface MemoryLayer {
  layer: MemoryLayerName;
  data: unknown;
}

// ── Escalation ────────────────────────────────────────────────────────────────

export interface Escalation {
  id: string;
  assignment_id: string;
  company_name: string | null;
  stage_at_escalation: string;
  reason_code: string;
  evidence_summary: string;
  required_action: string;
  resolved: boolean;
  notified_at: string;
}
