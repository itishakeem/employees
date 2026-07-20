# Quickstart: BDS-001 Business Discovery Specialist

**Branch**: `001-bds-001-discovery` | **Date**: 2026-07-18

This guide covers how to configure and run BDS-001 for the first time. It is intended for
TechNova engineers deploying BDS-001 using the TDEF framework.

---

## Prerequisites

| Requirement | Version | Purpose |
|-------------|---------|---------|
| Python | 3.12+ | Agent logic, data processing, testing |
| n8n (self-hosted or cloud) | Latest stable | Workflow orchestration |
| PostgreSQL | 15+ | Long-term memory, structured data |
| Claude API key | claude-sonnet-4-6 access | Reasoning engine |
| Tavily API key | — | Web research tool |
| Docker | 24+ | Containerised deployment |

---

## Step 1: Clone and Configure Environment

```bash
# Clone the repository (once available)
git clone <repo-url>
cd employees

# Copy the environment template
cp .env.example .env
```

Edit `.env` with your credentials:

```env
# AI Reasoning Engine
ANTHROPIC_API_KEY=sk-ant-...
CLAUDE_MODEL=claude-sonnet-4-6

# Web Research
TAVILY_API_KEY=tvly-...

# Database (long-term memory)
POSTGRES_HOST=localhost
POSTGRES_PORT=5432
POSTGRES_DB=bds001_memory
POSTGRES_USER=bds001
POSTGRES_PASSWORD=<secure-password>

# n8n Workflow Orchestration
N8N_HOST=http://localhost:5678
N8N_API_KEY=<your-n8n-api-key>

# Escalation Configuration
ESCALATION_CHANNEL=email
ESCALATION_EMAIL=sales-manager@technova.ai
# OR: ESCALATION_SLACK_WEBHOOK=https://hooks.slack.com/...

# Confidence Threshold (0.0–1.0; default 0.60)
CONFIDENCE_THRESHOLD=0.60
```

**Security**: Never commit `.env` to version control. `.env` is listed in `.gitignore`.

---

## Step 2: Start Infrastructure

```bash
# Start PostgreSQL and n8n via Docker Compose
docker compose up -d postgres n8n

# Verify services are running
docker compose ps
```

---

## Step 3: Initialise the Database

```bash
# Install Python dependencies
pip install -r requirements.txt

# Run database migrations (creates all tables from data-model.md)
python -m src.memory.migrate

# Seed the Digital Employee Library (provided by TechNova AI Architecture Team)
python -m src.memory.seed --file data/digital-employee-library.json
```

---

## Step 4: Import n8n Workflows

1. Open n8n at `http://localhost:5678`
2. Go to **Workflows → Import from file**
3. Import each workflow:
   - `src/workflows/main-discovery.json`
   - `src/workflows/weekly-summary.json`
   - `src/workflows/escalation.json`
4. Activate all three workflows
5. Note the webhook URL generated for `main-discovery.json` (you will need this for Step 5)

---

## Step 5: Create the First ICP Definition

```bash
python -m src.tools.icp_manager create \
  --name "UK Healthcare SME — Initial" \
  --industries "Healthcare" "Medical Services" \
  --regions "United Kingdom" \
  --size-min 10 \
  --size-max 250 \
  --business-models "B2B" "B2C" \
  --sales-manager-id "sm-001"
```

Note the returned `icp_id` — you will use it in research assignments.

---

## Step 6: Submit a Test Research Assignment

```bash
curl -X POST http://localhost:5678/webhook/bds001-assignment \
  -H "Content-Type: application/json" \
  -d '{
    "target_industry": "Healthcare",
    "geographic_region": "United Kingdom",
    "company_size_min": 10,
    "company_size_max": 250,
    "icp_id": "<your-icp-id-from-step-5>",
    "research_objective": "Identify private clinics with manual appointment workflows",
    "sales_manager_id": "sm-001"
  }'
```

**Expected response**: Assignment created with status `in_progress` and a tracking ID.

---

## Step 7: Monitor Discovery Progress

```bash
# Watch n8n workflow execution in browser
open http://localhost:5678/executions
```

> **Note**: Assignment status is tracked via the n8n execution log and the `research_assignments`
> PostgreSQL table. There is no standalone CLI status poller — check n8n directly or query
> `SELECT id, current_stage, completion_status FROM research_assignments WHERE id = '<id>';`

A complete Business Discovery Report will be delivered to the Sales Manager's
escalation channel when all 10 stages complete. Delivery format: Markdown document
via the configured channel.

---

## Step 8: Run Tests

```bash
# Unit tests (schema validation, scoring, prompt rendering)
pytest tests/unit/ -v

# Integration tests (per-stage workflow testing)
pytest tests/integration/ -v

# Business scenario tests (end-to-end)
pytest tests/scenarios/ -v

# All tests
pytest tests/ --tb=short
```

Expected output: All scenario tests PASS, including:
- `valid_discovery.py` → end-to-end report delivery
- `no_public_data.py` → escalation triggered correctly
- `conflicting_sources.py` → escalation triggered correctly
- `no_ai_opportunity.py` → report delivered with `not_applicable = true`

---

## Escalation Channel Configuration

| Channel | Environment Variable | Value Format |
|---------|---------------------|-------------|
| Email | `ESCALATION_EMAIL` | `user@domain.com` |
| Slack | `ESCALATION_SLACK_WEBHOOK` | `https://hooks.slack.com/services/...` |
| Custom webhook | `ESCALATION_WEBHOOK_URL` | `https://your-endpoint.com/escalation` |

Only one channel is active per deployment. Priority order if multiple are set: webhook > Slack > email.

---

## Weekly Summary Schedule

The weekly summary workflow runs automatically every Friday at 17:00 UTC (configurable in n8n).
To trigger manually:

```bash
curl -X POST http://localhost:5678/webhook/bds001-weekly-summary \
  -H "Content-Type: application/json" \
  -d '{"trigger": "manual", "week_end": "2026-07-18"}'
```

---

## Operational Health Checks

```bash
# Verify database connection
python -c "from src.memory.db import get_connection; get_connection(); print('DB OK')"

# Verify Python dependencies are installed
python -c "import anthropic, tavily, psycopg2, jsonschema; print('Dependencies OK')"

# Verify Docker services are running
docker compose ps
```

> **Note**: Dedicated CLI health-check scripts (`src.memory.health_check`,
> `src.tools.reasoning_check`) are not yet implemented. Use the inline Python snippets
> above to verify connectivity before running production assignments.

---

---

## Section 9: TechNova OS v1 Dashboard Setup

This section covers deploying the full TechNova OS v1 stack: PostgreSQL + FastAPI backend +
Next.js dashboard. Complete Sections 1–3 first (environment, database, migrations), then
follow the steps below.

### Step 9a: Install Dashboard Dependencies

```bash
cd dashboard
npm ci
cd ..
```

### Step 9b: Run New Database Migrations

Run migrations 007 and 008 to create the users, sessions, and digital_employees tables:

```bash
python -m src.memory.migrate
```

This picks up any unapplied numbered migrations in `migrations/`, including:
- `007_users.sql` — users and sessions tables (JWT auth)
- `008_employee_registry.sql` — digital_employees registry table

### Step 9c: Seed the BDS-001 Employee Row

```bash
python -m src.memory.seed --seed-employees
```

This inserts the BDS-001 row into the `digital_employees` table (id='bds-001').

### Step 9d: Create the First Operator Account

```bash
python -m src.tools.create_operator \
  --email admin@technova.ai \
  --password "change-me-secure-password"
```

> **Note**: The operator account is used to log in at `localhost:3000/login`.

### Step 9e: Configure Environment Variables

Ensure your `.env` file includes the dashboard-specific variables:

```env
# JWT Authentication (FastAPI)
JWT_SECRET_KEY=<generate with: python -c "import secrets; print(secrets.token_hex(32))">
JWT_EXPIRE_HOURS=8
COOKIE_SECURE=false          # Set to true in production (HTTPS)
ALLOW_ORIGINS=http://localhost:3000

# Next.js Dashboard (set in dashboard/.env.local)
# Copy dashboard/.env.local.example to dashboard/.env.local and edit:
# NEXT_PUBLIC_API_URL=http://localhost:8000
```

### Step 9f: Start the Full Stack

**Option A — Docker Compose (all services)**

```bash
# Builds and starts postgres, api (FastAPI), and dashboard (Next.js)
docker compose up --build
```

- PostgreSQL: port 5432
- FastAPI API: http://localhost:8000
- Dashboard: http://localhost:3000

**Option B — Development mode (hot reload)**

```bash
# Terminal 1: Start PostgreSQL
docker compose up -d postgres

# Terminal 2: Start FastAPI backend
uvicorn api.main:app --host 0.0.0.0 --port 8000 --reload

# Terminal 3: Start Next.js dashboard
cd dashboard && npm run dev
```

### Step 9g: Access the Dashboard

Open your browser and navigate to **http://localhost:3000**.

1. You will be redirected to `/login`.
2. Enter the operator email and password created in Step 9d.
3. On success, you are redirected to the Dashboard Overview (`/`).

### Step 9h: Submit a New Assignment from the Dashboard

1. Navigate to **Employees → BDS-001** (`/employees/bds-001`).
2. Fill in the New Assignment form:
   - **Industry**: e.g., "Healthcare"
   - **Country**: e.g., "United Kingdom"
   - **Company Limit**: e.g., 5
   - **Priority**: high / medium / low
3. Click **Submit**.
4. You are redirected to `/assignments/{id}/progress`.
5. Watch the 10-stage progress tracker update in real time via WebSocket.

### Step 9i: Verify the API Health Endpoint

```bash
curl http://localhost:8000/health
# Expected: {"status":"ok","service":"technova-os-api","version":"1.0.0"}
```

### Step 9j: Run the Full Test Suite

```bash
# Runtime tests (no live environment required)
python -m pytest tests/scenarios/ tests/unit/ tests/integration/ -v

# API integration tests (requires running PostgreSQL + migrated DB)
python -m pytest tests/api/test_auth.py tests/api/test_employees.py \
    tests/api/test_assignments.py tests/api/test_companies.py \
    tests/api/test_reports.py -v

# Full end-to-end test (requires full stack running)
python -m pytest tests/api/test_e2e.py -v -s
```

---

## Version History

| Version | Changes |
|---------|---------|
| v1.0.0 | Initial deployment: 10-stage SOP, English only, single n8n + Claude stack |
| v2.0.0 | TechNova OS v1: FastAPI backend + Next.js dashboard; n8n removed from active runtime |
