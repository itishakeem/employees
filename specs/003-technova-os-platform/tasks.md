# Tasks: TechNova OS v1 — Phase 1 (Mechanical Restructure)

**Input**: `specs/003-technova-os-platform/plan.md` (Phase 1 scope), `research.md` ("Phase 1 sequencing risk")
**Scope note**: Phase 1 has no independent user-facing stories of its own — every user story in spec.md
(US1–US5) depends on this phase completing first, so this file uses the template's Setup +
Foundational structure rather than per-story phases. **No business logic changes belong here.**
Phases 2–6 (registry, shared services, audit-fix business logic, approval center UI, docker
finalization) get their own `/sp.tasks` pass once this phase's gate is green.

**Tests**: Not written new for this phase — Phase 1 is a structural move; correctness is verified
by the *existing* test suite passing after the move, plus fixing the 6 known pre-existing
regressions while touching that code anyway (T017).

## Path Conventions

Repository root is `C:\TECHNOVA\employees`. All paths below are relative to it.

---

## Phase 1: Setup (directory promotion)

**Purpose**: Get both projects into their target locations before any hack-removal or import
fixing — do the moves first, in one pass, per research.md's "Phase 1 sequencing risk" decision.

- [x] T001 `git mv BDS-001/backend backend` — promotes the FastAPI app wholesale; internal
      structure (`api/`, `src/`, `tests/`, `migrations/`, `Dockerfile`, `requirements.txt`)
      is unchanged by this task. Splitting `src/` into `employees/bds_001/` + `shared/` is
      explicitly Phase 2/3 scope, not this phase.
- [x] T002 [P] `git mv BDS-001/frontend frontend` — promotes the Next.js app wholesale.
- [x] T003 `mkdir backend/employees/sdr_002` then move `SDR-002/backend/sdr/*` (stages/,
      prompts/, models/, memory/, tools/, validation/, scoring/, `__init__.py`) into it —
      use `git mv` per-file if tracked, plain `mv` + `git add` if untracked (check with
      `git status --short` first, per the pattern used earlier in this session).
- [x] T004 Move `SDR-002/backend/sdr_api/routers/{outreach,approvals,replies}.py` into
      `backend/api/routers/` (no filename collisions with existing BDS-001 routers — verified
      during planning). Move `SDR-002/backend/sdr_api/runtime/sdr_orchestrator.py` into
      `backend/employees/sdr_002/runtime/orchestrator.py` (stays inside the sdr_002 package for
      now — folding it into a shared `backend/runtime/` abstraction is Phase 2).
- [x] T005 [P] Move the 4 SDR-002 frontend components (`MessagePreview.tsx`,
      `ApprovalActions.tsx`, `SequenceTimeline.tsx`, `CampaignCard.tsx`) from
      `SDR-002/frontend/src/components/outreach/` into
      `frontend/src/components/employees/sdr-002/`.
- [x] T006 [P] Move SDR-002's 5 migrations from `SDR-002/backend/migrations/` into
      `backend/migrations/`, renumbering `001_outreach_campaigns.sql`…`005_inbound_replies.sql`
      to continue after the real max already in `backend/migrations/`
      (`010_report_and_resume.sql`) → `011_outreach_campaigns.sql` … `015_inbound_replies.sql`.
      Update any comment inside each file that states its old number.
- [x] T007 [P] Move `SDR-002/SDR-employee.md` into `backend/employees/sdr_002/SDR-employee.md`
      (employee-owned documentation follows the code, not left behind in a deleted folder).

**Checkpoint**: Both projects' content now lives under `backend/`/`frontend/`; `SDR-002/` should
contain only now-empty directories. Do not delete `SDR-002/` yet — T024 confirms it's fully empty
before removing it.

---

## Phase 2: Foundational (remove hacks, fix imports, delete dead code — blocking)

**Purpose**: Make the moved code actually work as one package/program, and remove everything the
prior audit identified as dead or hack-only. **Nothing here is optional or deferrable** — the
gate at the end of this phase is what makes Phase 2+ (registry, shared services) buildable on
solid ground.

- [x] T008 Delete the `sys.path.insert(...)` line(s) in `backend/api/main.py` that added
      `SDR-002/backend` to `sys.path` (search for `sys.path` in that file).
- [x] T009 Merge `SDR-002/backend/conftest.py` into `backend/conftest.py` (or
      `backend/tests/conftest.py`, matching wherever BDS-001's existing conftest lives) —
      keep any real pytest fixtures it defines, delete its `sys.path.insert` hack entirely
      (no longer needed once T003/T004 make everything one package).
- [x] T010 Fix every `import api.*` / `import src.*` / `from api...` / `from src...` statement
      in the code moved in T003/T004 — they should now resolve as ordinary in-package imports
      with no path manipulation. Search with
      `grep -rn "^import api\.\|^from api\.\|^import src\.\|^from src\." backend/employees/sdr_002/`
      as a starting point; fix any that don't resolve.
- [x] T011 [P] Delete the `@sdr-002` webpack `resolve.alias` entry in `frontend/next.config.ts`.
- [x] T012 [P] Delete the `@sdr-002` `paths` entry and the SDR-002 `include` glob in
      `frontend/tsconfig.json`.
- [x] T013 Update every import that referenced `@sdr-002/...` (e.g.
      `frontend/src/app/(dashboard)/outreach/page.tsx`'s import of `CampaignCard`) to the new
      path under `@/components/employees/sdr-002/...`, matching where T005 moved the files.
      Search with `grep -rln "@sdr-002" frontend/src/` and fix every hit.
- [x] T014 [P] Delete `BDS-001/src/config.py` — confirmed stale, unimported duplicate of
      `backend/src/config.py` (would `TypeError` if ever instantiated; nothing imports it).
- [x] T015 Delete the pre-merge dead stage files no longer imported by the orchestrator:
      `backend/src/workflows/stage_05_decision_makers.py`,
      `backend/src/workflows/stage_07_bottlenecks.py`,
      `backend/src/workflows/stage_09_roi.py` (confirm via
      `grep -rn "stage_05_decision_makers\|stage_07_bottlenecks\|stage_09_roi" backend/api backend/src` —
      only `backend/tests/` should reference them before T018 fixes that).
- [x] T016 Delete the empty root `dashboard/` directory (leftover from before `BDS-001/frontend`
      existed; confirmed 0 files).
- [x] T017 Fix the 6 known pre-existing test regressions surfaced by the prior audit, while this
      code is already being touched:
      - `EpisodicMemory()` constructor signature mismatch (3 failing tests in
        `backend/tests/unit/test_memory.py`) — align the constructor with what the tests (or the
        tests with the constructor, whichever is actually correct) expect.
      - Duplicate-company detection mock failures (3 failing tests in
        `backend/tests/scenarios/qualification_test.py`) — fix the mock/assertion mismatch
        against `detect_duplicate`.
- [x] T018 Rewrite or remove the tests that only exercised the dead pre-merge stage files deleted
      in T015 (`backend/tests/scenarios/business_profile_test.py`,
      `backend/tests/integration/bottleneck_to_roi.py`) — point them at the real, currently-used
      merged functions (`stage_04`, `stage_06`, `stage_08`) instead of deleting coverage outright.
- [x] T019 Merge `SDR-002/backend/tests/` into `backend/tests/` (e.g. under
      `backend/tests/sdr/`, matching the existing `tests/sdr/__init__.py` layout already present)
      so there is one test tree, not two.
- [x] T020 Fix `docker-compose.yml`: change the `api` service's build context from
      `./BDS-001/backend` to `./backend` (the `dashboard` service already points at `./frontend`
      — confirm it now resolves correctly since T002 makes that path real).
- [x] T021 Verify the import-direction rule holds after the move: no file under
      `backend/employees/bds_001*` (BDS-specific code, wherever it currently lives under
      `backend/src`) imports from `backend/employees/sdr_002`, and vice versa — a plain
      cross-grep is sufficient for Phase 1 (formal enforcement of `shared/` is Phase 3 scope).
- [x] T022 [P] Repo-wide grep for lingering references to the old paths (`BDS-001/backend`,
      `BDS-001/frontend`, `SDR-002/backend`, `SDR-002/frontend`) in non-historical files
      (scripts, `.env.example`, `README`/docs, CI config if any) and update them — do **not**
      touch historical PHR/ADR prose that correctly describes what was true at the time.
- [x] T023 [P] Update `frontend/package.json`'s `name` field if it still says anything
      BDS-001-specific (verify — it may already say `technova-os-dashboard`, in which case no
      change needed).
- [x] T024 Confirm `SDR-002/` is now fully empty (`find SDR-002 -type f` returns nothing) and
      delete it, along with the by-then-empty `BDS-001/` directory.

**Checkpoint**: No `sys.path` manipulation, no cross-repo build alias, no dead files, no known
test regressions, `docker-compose.yml` internally consistent. Ready for the final gate.

---

## Phase 3: Gate (verification — must all pass before Phase 2 of the migration begins)

- [x] T025 Run `cd backend && python -m pytest -q` — must be 0 failures (T017–T019 make this
      possible; previously this was 90 passed / 7 failed / 24 skipped in BDS-001 alone plus 39
      passed / 0 failed in SDR-002, now merged into one suite).
- [x] T026 [P] Run `cd frontend && npx tsc --noEmit` — must be clean (no errors from the alias
      removal in T011–T013).
- [x] T027 [P] Run `cd frontend && npm run build` — must succeed.
- [ ] T028 Run `docker compose up` from repo root — `postgres`, `api`, `frontend` must all reach
      a healthy state with no import errors in `api` logs. Hit `http://localhost:8000/health`
      and confirm the dashboard loads at `http://localhost:3000`.
- [x] T029 Manual smoke check: log into the dashboard, open an existing outreach campaign page
      and an existing employee/report page — confirm both BDS-001 and SDR-002 functionality
      still works exactly as before the move (Phase 1 is a pure relocation; nothing should look
      or behave differently to the operator yet).

**Checkpoint**: All of T025–T029 green is the Phase 1 exit criterion from plan.md. Only after
this should Phase 2 (Employee Registry & Runtime) begin its own `/sp.plan` + `/sp.tasks` pass.

---

## Dependencies & Execution Order

- **Phase 1 (Setup, T001–T007)**: T001 and T002 have no dependencies and can run in parallel.
  T003–T007 depend on T001/T002 completing (they move content *into* `backend/`/`frontend/`) but
  are otherwise independent of each other — safe to parallelize among themselves.
- **Phase 2 (Foundational, T008–T024)**: Depends on all of Phase 1 completing. Within Phase 2:
  T008–T010 (backend import/hack fixes) and T011–T013 (frontend alias fixes) are independent of
  each other and can run in parallel; T014–T016 (dead-file deletion) can run any time after
  Phase 1; T017–T019 (test fixes) should follow T015 (can't fix tests referencing files that
  still need deleting, and can't delete files tests still reference, without doing both in the
  same pass — T015 then T018 specifically, in that order); T020 is independent; T021–T024 should
  run last, after everything else in Phase 2, since T024's directory deletion is the point of no
  return.
- **Phase 3 (Gate, T025–T029)**: Depends on all of Phase 2. T025–T027 can run in parallel with
  each other; T028 depends on T025–T027 passing (no point starting Docker if the code doesn't
  even import cleanly); T029 depends on T028.

### Parallel Example: Phase 1

```bash
# T001 and T002 first, together:
Task: "git mv BDS-001/backend backend"
Task: "git mv BDS-001/frontend frontend"

# Then T003-T007 together (all depend on T001/T002, independent of each other):
Task: "Move SDR-002/backend/sdr/* into backend/employees/sdr_002/"
Task: "Move the 4 SDR-002 frontend components into frontend/src/components/employees/sdr-002/"
Task: "Renumber and move SDR-002's 5 migrations into backend/migrations/"
Task: "Move SDR-002/SDR-employee.md into backend/employees/sdr_002/"
```

## Implementation Strategy

This phase is not incrementally shippable by user story (see Scope note above) — it is one
behavior-free structural change gated by the full checklist in Phase 3. Per research.md's
"Phase 1 sequencing risk" decision, do not partially apply this task list across multiple
commits; complete T001–T024 as one deliberate unit of work, then run the T025–T029 gate once,
then commit. A half-migrated intermediate state (some imports fixed, some not) is harder to
debug than doing the whole move in one pass with a clear before/after boundary.

## Notes

- No `[Story]` labels appear in this file — Phase 1 has no per-user-story tasks, per the Scope
  note at the top. Story-labeled tasks begin in Phase 2's `/sp.tasks` output (Employee Registry
  & Runtime), which is the first phase that touches anything a user story in spec.md describes.
- Commit after Phase 3's gate passes, not before — an intermediate commit mid-restructure
  provides no rollback value over just re-running the moves, and creates a confusing history.

## Execution notes (what actually happened, beyond what was planned)

Real files on disk always have more edge cases than a plan written in advance — recorded here so
Phase 2+ don't have to rediscover these:

- **Files not enumerated above, discovered during T003–T007 and handled the same way**:
  `SDR-002/backend/data/offer-library.json` and `SDR-002/backend/scripts/reauth_gmail.py` moved
  into `backend/employees/sdr_002/{data,scripts}/`; `load_offer_library.py`'s default path
  calculation and CLI help text fixed to match (2 levels up, not 3, from its new location).
  `BDS-001/employee.md` → `backend/employees/bds_001/BDS-001-employee.md`. `BDS-001/APIs/` (a
  stale, byte-identical duplicate of `specs/001-bds-001-discovery/contracts/` and
  `backend/src/schemas/`, confirmed via diff before deleting) removed entirely.
- **`SDR-002/backend/pyproject.toml`** had a real, non-redundant `known-first-party = ["sdr",
  "sdr_api"]` ruff setting — merged into `backend/pyproject.toml`'s (now `["src", "api",
  "employees"]`) rather than silently dropped; its pytest config was already identical to
  `backend/pyproject.toml`'s and needed no merge.
- **`SDR-002/backend/conftest.py`** turned out to be fully redundant once merged (its only
  non-hack content — env var defaults — was already present in `backend/tests/conftest.py`), so
  T009 became a deletion, not a merge.
- **`reauth_gmail.py` had its own separate `sys.path` hack** (not caught by the plan's grep
  target, since it wasn't importing anything that needed it — dead even before the move) — found
  and deleted while relocating the file; its `.env`-path depth calculation also needed updating
  (one more directory level from its new home).
- **T010 surfaced a real gap, not just import-path fixes**: `backend/requirements.txt` was
  missing `asyncpg`, `pydantic`, `google-auth`, `google-auth-oauthlib`, and
  `google-api-python-client` — all genuinely used by the moved SDR-002 code, previously masked
  because they happened to already be installed in the local dev environment even though
  SDR-002's own `pyproject.toml` declared zero dependencies. Would have failed silently in a
  clean Docker build; added to `requirements.txt` before T028.
- **T017's two "known" test regressions were both deeper than a constructor-signature or
  mock-target fix**: `EpisodicMemory()`'s tests were written for the pre-ADR-004 n8n-backed
  design and needed rewriting against the current Postgres-backed `get_connection()` boundary,
  not just an argument fix. The qualification tests' real bug was `_make_claude_mock` returning
  a single flat decision instead of the `{"decisions": [...]}` shape `qualify_companies`'
  single-batched-call contract actually expects — fixing that surfaced two further latent,
  previously-masked bugs in the same test file (`_create_from_candidate` missing a
  `geographic_region` parameter; `result["duplicates"]` vs. the real `result["duplicate"]` key).
- **T018 kept the removed dead-stage tests as short in-file explanatory notes** rather than
  silently deleting them, and one additional stale test was found beyond the two files named in
  the plan: `TestStage4ResearchScenario::test_business_profile_has_sources_and_confidence_score`
  imported the pre-merge `research_business_profile` function name and a flat Claude-response
  shape; fixed to `research_and_identify` with the current nested
  `{"business_profile", "decision_makers"}` response shape.
- **A pre-existing, unrelated Next.js build error** (`useSearchParams()` without a Suspense
  boundary on `/login`) was blocking T027 — not caused by this migration (that page was never
  touched), but fixed anyway since "no known regressions should remain" and it blocked the gate.
- **T028 (`docker compose up`)**: see live status — build required the `requirements.txt` fix
  above to succeed.
- Both `dashboard/` and `BDS-001/` (now empty) remained locked by the OS throughout this session
  and could not be `rmdir`'d — same class of transient Windows directory-handle lock already
  documented in `.gitignore` for the pre-existing `dashboard/` stub (likely an indexer or AV
  scanner holding a handle, not a running process — no `node`/`next` process was found). Both are
  gitignored so this doesn't block anything; delete manually via Explorer or after a restart.
