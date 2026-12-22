# Nexora Copilot 2.0 master roadmap

## Phase 11 | Staging preparation only

Phase 10A closed with owner approval of 4fd3e39 including the Windows port correction. Preserve the design freeze. Owner approved only the zero-cost Cloudflare Pages, Render Free and separate Supabase Free staging architecture. No push, billing or public release authorized.

Supabase Free staging created, signup disabled. Next gates are secure database authorization, private ingress and review of the proposed development push.

[Current evidence and open deployment gates](PHASE_11_FINAL_PRODUCTION_RELEASE_REPORT.md)

## Phase 10 | PARTIAL | Release blocked

Closure verified bounded admission with zero errors in the 100-user retest, interrupted document rollback, synthetic deletion, restore and restricted images. The QA result does not authorize release. See the [closure report](PHASE_10_PRODUCTION_ENGINEERING_REPORT.md) and [measurements](phase10-summary.json).

- Implementation gates include 15 distinct high API image advisories without listed fixes, hosted parser isolation (currently disabled), complete account erasure including cited evidence, durable multi-instance budgets and worker leases.
- External gates include hosted Supabase and Actions, independent security and privacy review, asset rights, off-host restore and a staging load test.
- Owner gates include retention policy, staging credentials through a secret manager, hosting budget and separate authorization for any push.
- Hardware gates include independent screen-reader, phone, tablet and native GPU checks. Static interview practice remains available without executing submissions.

[Engineering report](PHASE_10_PRODUCTION_ENGINEERING_REPORT.md) and [local results](phase10-summary.json). Local API hardening, test containers, restore drills and regression checks are recorded separately from hosted acceptance. The Phase 9.3 freeze remains in force.

Next decision points are hosted staging authorization, workload isolation and release budget. See [open gates](RELEASE_BLOCKERS.md). Older roadmap notes below describe their original milestones.


**OWNER APPROVED — DESIGN FROZEN — LOCALLY VERIFIED WITH DOCUMENTED LIMITATIONS.**

Phase 9.3 is closed on `v2-development`. The owner accepted the 95/100 internal evaluation and documented limits. Preserve the approved design foundation. Only identified functional, accessibility or security defects justify visual changes. The subsequent Phase 10 specification authorizes local engineering only.

[Final review](PHASE_093_UI_UX_FINAL_REPORT.md) · [Recorded results](phase93-summary.json) · [Release gates](RELEASE_BLOCKERS.md)

Phases 0–9.3 are the existing implementation baseline. Earlier partial results and deferred release requirements remain historical evidence. Phase 10 is partial. Phase 11 remains deferred.

| Stage | Outstanding validation | Evidence needed before release |
|---|---|---|
| 10 · Production engineering | Profile representative physical GPUs and lower-powered devices. Repeat navigation, backgrounding and reduced-motion checks. | Hardware inventory, CPU, frame intervals, GPU utilization, VRAM and resource teardown traces. SwiftShader measurements cover software rendering only. |
| 10 · Provider reliability | Exercise consent, unavailable providers, quotas, evidence rejection and multi-turn grounding on authorized configurations. | Separate accepted external responses from deterministic fallback. Record sanitized reasons and verify no unsupported claims, unauthorized actions or provider switching. |
| 11 · Release and UAT | Independent screen-reader users and physical phone, tablet and desktop testing. | Record spoken order, form errors, dialog focus, touch, zoom, reflow, native browser behavior and unresolved defects on named platform combinations. |
| 11 · Release sign-off | Repeat hardware and AI checks on the release build with approved credentials and cost controls. | Owner review of residual risk, provider availability, fallback disclosure and release evidence. |

---

## Historical entries

The current status above supersedes older phase sequencing and pending-approval statements.

# Proposed production roadmap

Planning only. Keep React, FastAPI, PostgreSQL, Supabase Auth and tested AI libraries. Each phase requires migrations and owner-isolation tests where data changes. Apply accessibility and security checks throughout. Phases 9 and 10 consolidate them. Paths are proposed change areas.


| Phase | Scope | Requires | Files or directories | Risks | Tests | Exit criteria |
|---|---|---|---|---|---|---|
| 1 | Infrastructure, database and auth | None | backend/app/core, db/session.py, alembic, local_workspace.py, frontend/src/auth, package-lock.json | Launcher lifecycle, privileged login, vulnerable packages, RLS drift | Fresh install, independent launch and restart, JWT rotation, peer access, migration rollback | Documented startup survives a restart. Staging login, recovery and isolation pass. Critical and high findings resolved or explicitly adjudicated. |
| 2 | Persistent onboarding | 1 | schemas/profile.py, repositories/profile.py, StudentProfilePage.tsx, onboarding | Overwriting newer data, seeded identities | Two users, two tabs, reload, validation | Education and preferences persist per owner with conflict feedback and no fixtures. |
| 3 | Resume evidence | 1–2 | services/resume_processing.py, ai/resume_intelligence, facts.py, ResumeWorkspacePage.tsx | Parser exhaustion, stale claims, consent races | PDF, DOCX, scalar awards, interrupted parse, withdrawal | Bounded processing returns source-linked, editable revisions and visible provider state. Stale claims cannot be reused. |
| 4 | Live jobs and matching | 2–3 | ai/job_intelligence, ai/job_matching, api/v1, features/jobs | Stale listings, inflated fit, provider outage | Provider fixtures, opt-in live probe, duplicates, unknown eligibility | Dated provider listings and explained matches use confirmed facts. Outages are visible. |
| 5 | Tailoring, letters and export | 3–4 | ai/resume_tailoring, resume-studio, cover-letter, db/models | Fabrication, unsupported metrics, draft leakage | Evidence regression, edit invalidation, PDF rendering | Versioned drafts cite exact facts. Unsupported claims block finalization. Final export requires phase 6 approval. |
| 6 | Applications and approvals | 4–5 | api/v1/applications.py, features/workspace/ApplicationTracker.tsx, approvals, calendar, follow-ups | Duplicate records, unauthorized actions, timezone errors | Concurrent edits, revocation, immutable snapshot, reminder delivery | Retry-safe records, explicit review, correct deadlines and no submission without user action. |
| 7 | Adaptive interviews | 2–4 | ai/interview_intelligence, orchestration, features/interview, feedback | Cross-user reports, repeated answers, misleading scores | Resume sessions, rubric fixtures, replay, peer denial | Each answer and evaluation persists once. Adaptive feedback traces to the answer. |
| 8 | Assistant and roadmap | 3–7 | orchestration/services.py, features/assistant, roadmap | Prompt injection, private context leakage | Adversarial text, missing evidence, tenant isolation | Responses cite owned data or state uncertainty. Saved tasks survive reload. |
| 9 | UI and accessibility | 1–8 | app/router.tsx, components, features, styles | Inaccessible errors and phantom navigation | Keyboard, screen reader, mobile, loading/error/empty tests | Every exposed route completes its flow with visible focus, labels and recovery. |
| 10 | CI, security and operations | 1–9 | .github/workflows, backend/tests, frontend/tests, app/main.py | Drift, secret leakage, single-worker failures | Clean CI, dependency gates, failover, redaction, restore exercise | Repeatable green builds, migration gates, monitored task failures and tested rollback. |
| 11 | Deployment and UAT | 10 | Deployment manifests, README.md, docs/v2 | Data loss, provider costs, configuration mismatch | Staging journeys, recovery drill, student acceptance | Owner-approved release, rollback evidence, support ownership and live-provider signoff. |


## Phase 5.5 revision superseding earlier sequencing

Phase 0: Repository audit.

Phase 1: Infrastructure and authentication.

Phase 2: Persistent student career profile.

Phase 3: Advanced resume intelligence.

Phase 4: Live job discovery and matching.

Phase 5: Resume Studio and cover letters.

Phase 5.5: Genuine AI integration and critical remediation.

Phase 6: Application management and Approval Centre.

Phase 7: Adaptive AI interview coach.

Phase 8: Contextual AI Copilot and personalized skill roadmap.

Phase 8.5: Complete outstanding functional gaps.

Phase 9: Professional UI/UX refinement.

Phase 10: Security, licensing, DevOps and production engineering.

Phase 11: Deployment and final user acceptance.

The deferred Phase 8.5 backlog must include:

- OCR support.
- Broader real-world resume extraction coverage.
- Complex document layout handling.
- Additional authorized India-focused job providers.
- Advanced project narrative matching.
- Experience and achievement matching.
- Detailed work authorization evaluation.
- Relocation and availability preferences.
- Remaining resume evidence review limitations.
- Remaining functional limitations from Phases 6 through 8.

Phase 9 must include visual document verification and preview improvements.

Phase 10 must include hosted authentication, password recovery, hosted CI, dependency licensing and production resource-limit verification.

## Phase 5.6 update

Phase 5.6 remains partial. Phase 6 requires the original functional gate.
