---
id: 004
title: Fix dashboard auth hydration race
stage: green
date: 2026-07-25
surface: agent
model: claude-sonnet-5
feature: 003-technova-os-platform
branch: 003-technova-os-platform
user: Abdul Hakeem
command: none
labels: ["bug-fix", "frontend", "auth", "zustand", "docker"]
links:
  spec: null
  ticket: null
  adr: null
  pr: null
files:
 - frontend/src/stores/authStore.ts
 - frontend/src/app/(dashboard)/layout.tsx
tests:
 - Playwright: direct page.goto() to a dashboard route (/assignments/{id}/progress) after login —
   before the fix, always redirected to /login despite a valid session cookie; after the fix, stays
   on the target page and renders correctly.
---

## Prompt

check the progress page

(in the context of verifying a just-completed BDS-001 assignment created via the real UI form,
following prior turns that fixed the "stages skipped" bug end-to-end)

## Response snapshot

While trying to open the completed assignment's progress page directly (no client-side link existed
from the employee page to jump straight there), every hard navigation to a dashboard route bounced to
/login even immediately after a successful login with a valid session cookie present in the browser
and confirmed working for API calls. This matches a bug flagged-but-not-fixed in an earlier turn (PHR
002-sdr-002-outreach/018): frontend/src/app/(dashboard)/layout.tsx's auth guard reads
useAuthStore(s => s.isAuthenticated) and redirects to /login in a useEffect if false — but zustand's
persist middleware rehydrates the store from localStorage asynchronously, strictly after the first
client render. On a hard navigation/reload, that first render always sees the default isAuthenticated
= false (Next.js SSR has no access to localStorage), so the guard's effect fires and calls
router.push("/login") before rehydration ever completes — a guaranteed redirect, not an occasional
race, confirmed by testing (100% reproduction across repeated attempts, including with an added
500ms settle delay after login).

This directly blocked completing the user's request, so fixed it: added a `hasHydrated` boolean to
authStore.ts (frontend/src/stores/authStore.ts), flipped via persist's `onRehydrateStorage` callback
once localStorage has actually been read. DashboardLayout now waits for `hasHydrated` before deciding
whether to redirect (`if (hasHydrated && !isAuthenticated) router.push("/login")`) and renders nothing
until either hydration completes or auth is confirmed, instead of unconditionally trusting the
pre-hydration default state. Standard, minimal pattern for zustand persist + Next.js App Router SSR.

Verified: tsc --noEmit clean, rebuilt the dashboard Docker image, re-ran the same Playwright direct-
navigation test that previously failed 100% of the time — now lands on and correctly renders the
target page. Screenshot confirms the BDS-001 assignment progress page renders all 10 stages as
"Complete" with green checkmarks, which is the visual confirmation the user was originally asking for
across this whole debugging session (the literal "stages skipped" symptom, now fully resolved and
visible end-to-end: real assignment, real UI, direct navigation, all green).

## Outcome

- ✅ Impact: fixes a real, user-facing bug independent of everything else fixed this session — any
  authenticated user refreshing a dashboard page, opening a bookmarked/shared link, or navigating
  directly (not just this session's testing harness) was being incorrectly bounced to /login. Also
  unblocked visual verification of the BDS-001 fix chain from this session.
- 🧪 Tests: tsc --noEmit (clean); Playwright direct-navigation repro that failed 100% of the time
  before the fix, passed after.
- 📁 Files: frontend/src/stores/authStore.ts (hasHydrated flag + onRehydrateStorage), frontend/src/app
  /(dashboard)/layout.tsx (guard waits for hydration). Dashboard Docker image rebuilt and restarted.
- 🔁 Next prompts: none outstanding from this thread — the original "BDS agent only performing 3 of 10
  stages" report is now fully resolved and visually confirmed. Residual, separately-flagged items:
  free OpenRouter model occasionally failing JSON parsing on the AI Opportunities stage (accepted
  tradeoff, user declined to change); email_followup regenerate branch gap in approvals.py (flagged,
  not exercised); this was the last of three bugs found purely by trying to click through the app as a
  real user would rather than relying on API-level or unit-level checks.
- 🧠 Reflection: this is the third bug this session (after the approvals.py rendered_body persistence
  bug and the semantic.py offer-library path bug) that was invisible to code review / type-checking /
  existing tests and only surfaced by literally trying to use the app the way a person would. The
  through-line across all three: this codebase has essentially no integration or e2e test coverage,
  so anything spanning two layers (frontend state <-> SSR, DB column <-> API response, file path
  arithmetic) silently rots until someone clicks through it by hand.

## Evaluation notes (flywheel)

- Failure modes observed: SSR/CSR state mismatch — a client store's default state being trusted before
  its async persistence layer has loaded, causing a guaranteed-not-occasional false negative on every
  hard navigation.
- Graders run and results (PASS/FAIL): Playwright repro — FAIL before fix (100% reproduction), PASS
  after (verified twice: once via the repro script, once via the full login -> direct-nav -> screenshot
  flow showing the real progress page).
- Prompt variant (if applicable): n/a
- Next experiment (smallest change to try): a lightweight Playwright smoke test suite (login, hard-nav
  to 2-3 representative dashboard routes, assert no redirect to /login) would catch this whole class of
  SSR/hydration auth bug in CI, independent of which specific route triggers it.
