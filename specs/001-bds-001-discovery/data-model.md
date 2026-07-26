# Data Model: BDS-001 Business Discovery Specialist

**Branch**: `001-bds-001-discovery` | **Date**: 2026-07-18

All entities correspond to Key Entities defined in `spec.md`. Field names use snake_case.
Storage layer is noted per entity (PostgreSQL = persistent; n8n Data Store = session-adjacent).

---

## Entity 1: ResearchAssignment

**Storage**: PostgreSQL (`research_assignments` table)
**Lifecycle**: Created by Sales Manager input; updated at each stage completion; archived on report delivery.

| Field | Type | Required | Description |
|-------|------|----------|-------------|
| `id` | UUID | Yes | Unique assignment identifier |
| `created_at` | ISO 8601 datetime | Yes | When the assignment was received |
| `target_industry` | string | Yes | Industry to search (e.g., "Healthcare", "Real Estate") |
| `geographic_region` | string | Yes | Country or region scope |
| `company_size_min` | integer | No | Minimum headcount (optional bound) |
| `company_size_max` | integer | No | Maximum headcount (optional bound) |
| `icp_id` | UUID | Yes | FK → ICPDefinition |
| `research_objective` | string | Yes | What the Sales Manager wants to achieve |
| `stage` | enum | Yes | One of: `pending`, `planning`, `discovery`, `qualification`, `research`, `decision_makers`, `analysis`, `bottlenecks`, `opportunities`, `roi`, `reporting`, `complete`, `escalated`, `closed` |
| `status` | enum | Yes | One of: `in_progress`, `needs_validation`, `complete`, `rework_required` |
| `assigned_to` | string | Yes | Agent identifier (always "BDS-001" for v1.0) |
| `sales_manager_id` | string | Yes | Identifier of the requesting Sales Manager |
| `completed_at` | ISO 8601 datetime | No | Populated when status = `complete` |

**State transitions**: `pending` → `planning` → `discovery` → ... → `reporting` → `complete`
Any stage may transition to `escalated`. From `escalated`, resumes at same stage after human input.

---

## Entity 2: ICPDefinition

**Storage**: PostgreSQL (`icp_definitions` table)
**Lifecycle**: Created and maintained by Sales Manager; versioned on update.

| Field | Type | Required | Description |
|-------|------|----------|-------------|
| `id` | UUID | Yes | Unique ICP identifier |
| `version` | integer | Yes | Incremented on each update |
| `name` | string | Yes | Human-readable label (e.g., "UK Healthcare SME Q3 2026") |
| `target_industries` | string[] | Yes | List of qualifying industries |
| `target_regions` | string[] | Yes | List of qualifying countries/regions |
| `size_range_min` | integer | No | Minimum headcount |
| `size_range_max` | integer | No | Maximum headcount |
| `business_model_types` | string[] | No | e.g., ["B2B", "SaaS", "Professional Services"] |
| `exclusion_rules` | string[] | No | Industries or types to explicitly reject |
| `custom_rules` | string[] | No | Free-text additional criteria |
| `created_by` | string | Yes | Sales Manager ID |
| `effective_from` | ISO 8601 date | Yes | When this version became active |
| `superseded_at` | ISO 8601 date | No | When a newer version replaced this one |

---

## Entity 3: CandidateCompany

**Storage**: n8n Data Store (per session; flushed after qualification completes)
**Lifecycle**: Created during Stage 2 (Discovery); promoted to QualifiedCompany or archived with rejection reason.

| Field | Type | Required | Description |
|-------|------|----------|-------------|
| `id` | UUID | Yes | Temporary session identifier |
| `assignment_id` | UUID | Yes | FK → ResearchAssignment |
| `company_name` | string | Yes | As found during discovery |
| `company_domain` | string | No | Website domain (used for duplicate detection) |
| `discovery_source` | string | Yes | Where the company was found (URL/search query) |
| `icp_match_score` | float (0–1) | Yes | Initial ICP criteria match estimate |
| `qualification_status` | enum | Yes | `pending`, `qualified`, `rejected`, `duplicate` |
| `rejection_reason` | string | No | Required if status = `rejected` or `duplicate` |
| `created_at` | ISO 8601 datetime | Yes | Timestamp of discovery |

---

## Entity 4: QualifiedCompany

**Storage**: PostgreSQL (`qualified_companies` table)
**Lifecycle**: Promoted from CandidateCompany after qualification. FK anchor for all research entities.

| Field | Type | Required | Description |
|-------|------|----------|-------------|
| `id` | UUID | Yes | Unique qualified company identifier |
| `assignment_id` | UUID | Yes | FK → ResearchAssignment |
| `candidate_id` | UUID | Yes | FK → CandidateCompany (source record) |
| `company_name` | string | Yes | Normalised company name |
| `company_domain` | string | Yes | Primary web domain |
| `industry` | string | Yes | Confirmed industry |
| `geographic_region` | string | Yes | Confirmed region |
| `legitimacy_verified` | boolean | Yes | Passed legitimacy check |
| `operational_status` | enum | Yes | `active`, `dormant`, `uncertain` |
| `priority_score` | float (0–1) | Yes | Business potential priority for research ordering |
| `qualified_at` | ISO 8601 datetime | Yes | Qualification timestamp |
| `previously_researched` | boolean | Yes | True if found in episodic memory |
| `prior_discovery_id` | UUID | No | FK → past BusinessDiscoveryReport if previously researched |

---

## Entity 5: BusinessProfile

**Storage**: PostgreSQL (`business_profiles` table)
**Lifecycle**: Created during Stage 4 (Business Research). One per QualifiedCompany per assignment.

| Field | Type | Required | Description |
|-------|------|----------|-------------|
| `id` | UUID | Yes | |
| `qualified_company_id` | UUID | Yes | FK → QualifiedCompany |
| `assignment_id` | UUID | Yes | FK → ResearchAssignment |
| `products_services` | string[] | Yes | List of products/services offered |
| `revenue_model` | string | Yes | How revenue is generated (e.g., "subscription", "project-based") |
| `customer_segments` | string[] | Yes | Types of customers served |
| `company_size_estimate` | string | Yes | Headcount range or descriptor |
| `growth_stage` | enum | Yes | `startup`, `growth`, `established`, `enterprise` |
| `digital_presence_summary` | string | Yes | Website, social, review profile summary |
| `sources` | SourceCitation[] | Yes | At least 1 source per material claim |
| `confidence_score` | float (0–1) | Yes | Computed confidence for this profile |
| `information_age_flag` | boolean | Yes | True if any source is older than 18 months |
| `researched_at` | ISO 8601 datetime | Yes | |

**SourceCitation (embedded object)**:

| Field | Type | Required | Description |
|-------|------|----------|-------------|
| `url` | string | Yes | Source URL |
| `title` | string | Yes | Page or article title |
| `retrieved_at` | ISO 8601 datetime | Yes | When BDS-001 accessed it |
| `source_type` | enum | Yes | `official_site`, `news`, `industry_report`, `social`, `directory`, `other` |
| `recency_months` | integer | Yes | Age of the content in months |

---

## Entity 6: DecisionMakerProfile

**Storage**: PostgreSQL (`decision_maker_profiles` table)
**Lifecycle**: Created during Stage 5. One or more per QualifiedCompany.

| Field | Type | Required | Description |
|-------|------|----------|-------------|
| `id` | UUID | Yes | |
| `qualified_company_id` | UUID | Yes | FK → QualifiedCompany |
| `assignment_id` | UUID | Yes | FK → ResearchAssignment |
| `full_name` | string | Yes | Publicly available name |
| `role` | string | Yes | Job title as publicly stated |
| `role_category` | enum | Yes | `founder`, `ceo`, `owner`, `director`, `operations_manager`, `department_manager`, `other` |
| `linkedin_url` | string | No | Public LinkedIn profile URL (publicly accessible only) |
| `public_contact_info` | string | No | Any publicly available business contact (website contact page, etc.) |
| `source_url` | string | Yes | Where this information was found |
| `confidence_score` | float (0–1) | Yes | Confidence that this person holds this role |
| `identified_at` | ISO 8601 datetime | Yes | |

**Constraint**: `public_contact_info` MUST only contain information available without
authentication or paid access. Private email addresses, phone numbers from data brokers,
and non-public LinkedIn data MUST NOT be stored.

---

## Entity 7: Bottleneck

**Storage**: PostgreSQL (`bottlenecks` table)
**Lifecycle**: Created during Stage 7. Each bottleneck requires at least one evidence source.

| Field | Type | Required | Description |
|-------|------|----------|-------------|
| `id` | UUID | Yes | |
| `qualified_company_id` | UUID | Yes | FK → QualifiedCompany |
| `assignment_id` | UUID | Yes | FK → ResearchAssignment |
| `description` | string | Yes | Clear description of the bottleneck |
| `bottleneck_category` | enum | Yes | `manual_data_entry`, `repetitive_admin`, `communication_delay`, `slow_approval`, `data_duplication`, `customer_response`, `sales_inefficiency`, `other` |
| `business_impact` | string | Yes | How this bottleneck affects the business |
| `evidence` | SourceCitation[] | Yes | Minimum 1 evidence source; bottleneck CANNOT be saved without evidence |
| `severity` | enum | Yes | `high`, `medium`, `low` |
| `confidence_score` | float (0–1) | Yes | |
| `identified_at` | ISO 8601 datetime | Yes | |

**Constraint**: A Bottleneck record with an empty `evidence` array MUST NOT be persisted.
This is enforced at the application layer before database write.

---

## Entity 8: DigitalEmployeeOpportunity

**Storage**: PostgreSQL (`digital_employee_opportunities` table)
**Lifecycle**: Created during Stage 8. One per qualifying Bottleneck. Null if no value found.

| Field | Type | Required | Description |
|-------|------|----------|-------------|
| `id` | UUID | Yes | |
| `bottleneck_id` | UUID | Yes | FK → Bottleneck |
| `qualified_company_id` | UUID | Yes | FK → QualifiedCompany |
| `assignment_id` | UUID | Yes | FK → ResearchAssignment |
| `recommended_capability` | string | Yes | Business capability (e.g., "Automate appointment scheduling") — NOT a technology name |
| `digital_employee_id` | string | Yes | FK → DigitalEmployeeLibrary entry |
| `digital_employee_name` | string | Yes | Human-readable name (e.g., "Digital Receptionist") |
| `value_dimensions` | string[] | Yes | Which value dimensions apply: `time_savings`, `cost_reduction`, `accuracy_improvement`, `revenue_increase`, `customer_experience` |
| `expected_business_outcome` | string | Yes | Description of the expected outcome |
| `priority` | enum | Yes | `high`, `medium`, `low` — based on business impact + implementation simplicity + ROI + urgency + strategic value |
| `confidence_score` | float (0–1) | Yes | |
| `identified_at` | ISO 8601 datetime | Yes | |

**Constraint**: `recommended_capability` MUST describe a business capability, not a
technology product. "Automate appointment scheduling" is valid; "Build a chatbot" is not.

---

## Entity 9: ROIEstimate

**Storage**: PostgreSQL (`roi_estimates` table)
**Lifecycle**: Created during Stage 9. One per DigitalEmployeeOpportunity.

| Field | Type | Required | Description |
|-------|------|----------|-------------|
| `id` | UUID | Yes | |
| `opportunity_id` | UUID | Yes | FK → DigitalEmployeeOpportunity |
| `assignment_id` | UUID | Yes | FK → ResearchAssignment |
| `time_saved_description` | string | No | Narrative description of time savings |
| `cost_reduction_description` | string | No | Narrative description of cost reduction |
| `efficiency_gain_description` | string | No | Narrative description of operational improvement |
| `revenue_opportunity_description` | string | No | Narrative description of revenue upside |
| `assumptions` | string[] | Yes | Documented assumptions behind the estimate; minimum 1 required |
| `confidence_score` | float (0–1) | Yes | |
| `estimated_at` | ISO 8601 datetime | Yes | |

**Constraint**: At least one of `time_saved_description`, `cost_reduction_description`,
`efficiency_gain_description`, or `revenue_opportunity_description` MUST be populated.
`assumptions` MUST contain at least one entry.

---

## Entity 10: BusinessDiscoveryReport

**Storage**: PostgreSQL (`business_discovery_reports` table, JSON body); Markdown rendered file
**Lifecycle**: Created during Stage 10. Status = `complete` only when all 10 definition-of-completion criteria pass.

| Field | Type | Required | Description |
|-------|------|----------|-------------|
| `id` | UUID | Yes | |
| `assignment_id` | UUID | Yes | FK → ResearchAssignment |
| `qualified_company_id` | UUID | Yes | FK → QualifiedCompany |
| `business_profile_id` | UUID | Yes | FK → BusinessProfile |
| `decision_maker_profile_ids` | UUID[] | Yes | FKs → DecisionMakerProfile (0 is valid if none found + escalation filed) |
| `bottleneck_ids` | UUID[] | Yes | FKs → Bottleneck |
| `opportunity_ids` | UUID[] | Yes | FKs → DigitalEmployeeOpportunity (empty = no opportunity found) |
| `roi_estimate_ids` | UUID[] | Yes | FKs → ROIEstimate |
| `executive_summary` | string | Yes | 3–5 sentence high-level summary for Sales Manager |
| `answers_definition_of_success` | boolean | Yes | True only when all 8 DoS questions answered |
| `personalized_outreach_insights` | string | Yes | Specific angles the Sales Team can use |
| `completion_status` | enum | Yes | `complete`, `rework_required`, `needs_validation` |
| `overall_confidence_score` | float (0–1) | Yes | Weighted average of all component scores |
| `no_opportunity_rationale` | string | No | Required when opportunity_ids is empty |
| `delivered_at` | ISO 8601 datetime | No | Populated on delivery to Sales Manager |
| `created_at` | ISO 8601 datetime | Yes | |

---

## Entity 11: WeeklyDiscoverySummary

**Storage**: PostgreSQL (`weekly_summaries` table)

| Field | Type | Required | Description |
|-------|------|----------|-------------|
| `id` | UUID | Yes | |
| `week_start` | ISO 8601 date | Yes | Monday of the summarised week |
| `week_end` | ISO 8601 date | Yes | Friday of the summarised week |
| `companies_researched` | integer | Yes | Total qualified companies researched |
| `reports_completed` | integer | Yes | Reports with status = `complete` |
| `reports_failed` | integer | Yes | Assignments closed without a complete report |
| `escalations_filed` | integer | Yes | Number of escalation events |
| `industries_covered` | string[] | Yes | List of industries researched |
| `top_bottleneck_categories` | string[] | Yes | Most frequent bottleneck categories observed |
| `methodology_improvements` | string[] | Yes | Minimum 1 recommendation |
| `icp_quality_assessment` | string | Yes | Assessment of ICP effectiveness this week |
| `generated_at` | ISO 8601 datetime | Yes | |

---

## Entity 12: EscalationRecord

**Storage**: PostgreSQL (`escalation_records` table)

| Field | Type | Required | Description |
|-------|------|----------|-------------|
| `id` | UUID | Yes | |
| `assignment_id` | UUID | Yes | FK → ResearchAssignment |
| `stage_at_escalation` | string | Yes | Discovery stage name when escalation triggered |
| `reason_code` | enum | Yes | See escalation-notification.json contract for valid codes |
| `evidence_summary` | string | Yes | What was found and what is missing |
| `required_action` | enum | Yes | `confirm`, `override`, `provide_information`, `close` |
| `confidence_score` | float (0–1) | No | Score if below-threshold triggered escalation |
| `notified_at` | ISO 8601 datetime | Yes | When human was notified |
| `resolved_at` | ISO 8601 datetime | No | When human responded |
| `resolution` | string | No | Human's decision/response |
| `resolved_by` | string | No | Sales Manager ID who responded |

---

## Entity Relationship Summary

```
ResearchAssignment ──── ICPDefinition
       │
       ├── CandidateCompany (session, many)
       │      └── QualifiedCompany (promoted, many)
       │             ├── BusinessProfile (1:1)
       │             │      └── SourceCitation[] (embedded)
       │             ├── DecisionMakerProfile (1:many)
       │             ├── Bottleneck (1:many)
       │             │      └── SourceCitation[] (embedded, required)
       │             │      └── DigitalEmployeeOpportunity (0:1 per bottleneck)
       │             │             └── ROIEstimate (1:1)
       │             └── BusinessDiscoveryReport (1:1 per assignment)
       │
       └── EscalationRecord (0:many)

WeeklyDiscoverySummary (independent; generated from completed reports)
```
