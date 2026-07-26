# Quickstart: TechNova OS v1

This describes the experience Phase 6 delivers. Until then, use the per-phase verification steps
in `plan.md` / `tasks.md`.

## Local development (target end state)

```bash
cp .env.example .env   # fill in real secrets; TEST_MODE defaults to true — leave it that way
                        # until you intend to send real client emails
docker compose up
```

This brings up, in order: `postgres` (health-checked before anything else starts), `redis`,
`api` (FastAPI backend, waits on postgres), `worker` (APScheduler + RedisJobStore, waits on
postgres + redis), `frontend` (Next.js dashboard, waits on `api`).

Open `http://localhost:3000`, log in, and land on the dashboard home. You should see a status
card for every registered digital employee (BDS-001, SDR-002, and any others since registered)
without navigating anywhere else.

## Smoke test the trust boundary

1. Trigger any pending human decision (an SDR outreach message, or a BDS-001 escalation).
2. Open **Approvals** — confirm it appears in the single queue, not a per-employee page.
3. Approve it. With `TEST_MODE=true` (the default), confirm the resulting action is clearly
   labeled as sandboxed and no real external message is sent.
4. Force a failure (e.g. temporarily break Gmail credentials) and approve a message. Confirm the
   failure appears as a notification on the dashboard, with a retry option — not only in
   `docker compose logs worker`.

## Add a placeholder employee (proves Principle XIV)

Create `backend/employees/example_003/blueprint.py` exposing a minimal `register(runtime)` that
returns an `EmployeeBlueprint` with no routers, just metadata. Restart the `api` service.
Confirm the new employee appears in the dashboard's navigation and employee list with zero
changes to any other file — this is the acceptance test for User Story 4 in spec.md.
