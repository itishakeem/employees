# SDR-002 Quickstart Guide

**Branch**: `002-sdr-002-outreach` | **Date**: 2026-07-21
**Extends**: `specs/001-bds-001-discovery/quickstart.md` (BDS-001 setup must be complete first)

---

## Prerequisites

- TechNova OS v1 running (BDS-001 + FastAPI + Next.js + PostgreSQL — see `specs/001-bds-001-discovery/quickstart.md`)
- At least one completed Business Discovery Report in the system (BDS-001 output)
- Claude API key already configured in `.env` (shared with BDS-001)

---

## Step 1: Apply Database Migrations

Run the three new migrations in order:

```bash
psql $DATABASE_URL -f migrations/009_outreach_campaigns.sql
psql $DATABASE_URL -f migrations/010_outreach_messages.sql
psql $DATABASE_URL -f migrations/011_crm_records.sql
```

Verify:

```bash
psql $DATABASE_URL -c "\dt outreach_*" -c "\dt crm_activity_records"
```

---

## Step 2: Configure SDR-002 Environment Variables

Add to `.env` (alongside existing BDS-001 variables):

```env
# SDR-002 Configuration
SDR_CONFIDENCE_THRESHOLD=65          # Default outreach gate threshold (0–100)
SDR_GENERATION_MODEL=claude-sonnet-4-6
SDR_MAX_REGENERATION_ATTEMPTS=2      # Max retries per message on validation failure
SDR_DUPLICATE_WINDOW_DAYS=90         # Days to check for duplicate outreach to same contact
SDR_MEETING_BOOKING_URL=https://cal.technova.ai/book   # Default CTA booking link
```

---

## Step 3: Load TechNova Offer Library

SDR-002 requires the Offer Library to match AI opportunities. Load the initial catalogue:

```bash
python -m sdr.tools.load_offer_library --file config/offer-library.json
```

Expected output:
```
Loaded 12 TechNova Digital Employee offers into sdr_knowledge table.
```

---

## Step 4: Run SDR-002 Tests

```bash
# Unit tests (stage modules)
pytest tests/sdr/unit/ -v

# Scenario tests (end-to-end outreach generation with fixture BDR)
pytest tests/sdr/scenarios/ -v

# Contract validation tests
pytest tests/sdr/contract/ -v
```

All tests should pass before starting the service.

---

## Step 5: Register SDR-002 in Digital Employee Registry

```bash
python -m api.tools.register_employee --id sdr-002 \
  --name "SDR-002 Sales Development Representative" \
  --mission "Transform qualified business intelligence into personalized outreach that starts meaningful sales conversations."
```

Verify in the TechNova OS dashboard under **Employees** — SDR-002 should appear alongside BDS-001.

---

## Step 6: Start the Full Stack

No new service is required — SDR-002 runs inside the existing FastAPI process:

```bash
docker-compose up
```

Or in development:

```bash
# Terminal 1 — FastAPI
uvicorn api.main:app --reload --port 8000

# Terminal 2 — Next.js dashboard
cd dashboard && npm run dev
```

---

## Step 7: Generate Your First Outreach Campaign

1. Navigate to **TechNova OS Dashboard → Outreach** in your browser.
2. Click **New Campaign**.
3. Select a completed Business Discovery Report.
4. Configure campaign settings (tone, ICP, meeting booking URL).
5. Click **Generate Outreach**.

SDR-002 will run stages 1–9. Stage progress appears in real time via WebSocket.

Expected generation time: under 5 minutes for a complete campaign.

---

## Step 8: Review and Approve Outreach

1. Open the campaign from the Outreach list.
2. Review each generated message in the preview panel.
3. For each message, select one of: **Approve / Edit / Reject / Regenerate**.
4. When all messages are approved or edited, the campaign status changes to **Ready to Send**.

No message will be sent without your explicit approval.

---

## Troubleshooting

**Campaign status stuck at `generating`**
- Check FastAPI logs: `docker-compose logs api --tail=100`
- Look for `SDR Stage X` entries; identify which stage is hanging.
- Common cause: Claude API rate limit — wait 60 seconds and retry.

**Campaign escalated immediately**
- Check the escalation reason in the campaign detail page.
- Common causes: low BDR confidence, missing decision maker, AI opportunity not in Offer Library.
- Resolution: return to BDS-001 to enrich the Business Discovery Report.

**Content validation failure loop**
- If a message fails structural validation after 2 regeneration attempts, the campaign
  status is set to `escalated` with the validation error logged.
- Check `SDR_MAX_REGENERATION_ATTEMPTS` in `.env`; increase if needed for difficult edge cases.

**Offer Library not loading**
- Verify `config/offer-library.json` exists and matches the expected schema.
- Check `sdr_knowledge` table: `psql $DATABASE_URL -c "SELECT count(*) FROM sdr_knowledge WHERE category='offer'"`
