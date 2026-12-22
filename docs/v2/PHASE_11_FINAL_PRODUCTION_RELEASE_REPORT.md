# Phase 11 production release report

**PARTIAL — awaiting staging resources and separate remote authorization. Release blocked.** No release version, production URL or public registration. Phase 10A owner approval applies to 4fd3e39. All prior recovery tags retained.

## 1–3. Architecture, cost and endpoints

Owner approved only the zero-cost staging design. Cloudflare Pages serves the SPA. Render Free would run a single API instance. A separate Supabase Free project would provide PostgreSQL and Auth. ₹0 spent by this work. Supabase Free nexora-staging provisioned in Singapore. No hosted Nexora application URL. Cloudflare account home and Render Hobby observed. Neither frontend nor backend deployed. The [runbook](PHASE_11_RUNBOOK.md) records alternatives and limits. The architecture still needs private ingress and memory validation.

### Staging provisioning checkpoint after 4423310

Supabase reported Healthy. Data API was deselected and automatic RLS selected on creation. Confirm grants and enforcement independently before migrations. Signups were initially enabled by provider default. The dashboard confirmed a successful update disabling them. Anonymous sign-in and manual linking were off and email confirmation on. No real student records imported. No changes to existing projects. The staging project uses the remaining active free slot. No paid plan selected.

## 4–6. Authentication, isolation and security

Hosted auth and tenant tests pending. New checks reject mismatched standard Supabase project URLs, runtime roles or transaction pool ports, and enabled regional search without a key. Custom auth domains require separate verification. Hosted API schema endpoints are disabled. Static build rejects desktop flags, missing values and unexpected VITE variables, excludes dotenv files and generates scoped CSP headers. A tracked-tree pattern check found no matches for the selected key formats. This is not full historical secret scanning. No credentials, private student records or migrations moved.

## 7–9. Containers, documents and privacy

Retain all 51 high API package entries across 15 distinct IDs from the [last scanner evidence](phase10-summary.json). No fresh scanner result or exception approval. Require rebuild, current scan and individual disposition. Hosted resume uploads remain blocked. Use manual evidence entry. Python, Java and JavaScript remain practice only. Existing local rollback, scoped deletion and access checks do not demonstrate comprehensive erasure. Policy, provider handling, backup expiry, deletion replay, audited resolution of cited evidence and independent review are outstanding. See the runbook for the draft notice.

## 10–12. CI and deployment

Verification workflow includes a synthetic Pages build with no deployment action. Hosted Actions, protected environments, staged deployment, private access, callback allowlists, HTTPS and rollback have not been verified. Do not connect automatic deploys. Never deploy the QA stack. Separate staging and production deployment workflows remain pending provider access and environment approvals. No production smoke test or real-user beta took place.

## 13–16. Evidence

- Fresh isolated PostgreSQL migration and backend suite passed 675 tests with two dependency warnings. Frontend passed 50 tests and ESLint. Ruff passed after launcher cleanup. A subsequent focused run passed 25 tests. Counts overlap.
- Synthetic Pages build passed. Missing configuration and desktop-only configuration rejected. Chromium rendered home, login, signup and recovery request with generated CSP and local network interception. No provider calls. This did not verify delivery or login.
- Historical [audit](ANTI_AI_SLOP_AUDIT.md) records 37 browser, 221 journey, 190 responsive, 24 recovery, 22 keyboard checks, five Windows cycles and two Groq turns. Local API burst was 1,100 requests with zero errors and p95 840.1 ms. Earlier [engineering evidence](PHASE_10_PRODUCTION_ENGINEERING_REPORT.md) covers worker interruption and backup recovery. None of these historical runs is a new staging measurement.
- Full candidate regression, genuine staging AI consent and fallback, live job providers, native GPU, physical devices, independent assistive technology checks, provider limits, incident alert delivery and off-host restore remain outstanding.

## 17–20. Candidate notes, operations and gates

Local candidate adds environment guards and static hosting preparation. No visual changes. Follow the [operator runbook](PHASE_11_RUNBOOK.md) and [release register](RELEASE_BLOCKERS.md). Checkpoints include 6d57fef for approval, b2814ea for hosted guardrails, ca9b303 for Pages and e07362d for lint. Local recovery label phase-11-staging-preparation is not a release tag.

Before any remote change, refresh the remote comparison, review the complete branch history including binaries and secrets, and obtain explicit approval for the exact range on v2-development. Production database changes, paid services, public access, risk acceptance and release tagging each remain outside approval.
