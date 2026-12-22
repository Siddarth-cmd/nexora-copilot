# Nexora Copilot | Phase 10A product audit

**Phase 10A closed. Owner approved 4fd3e39 with documented limitations. Production release blocked.** The 95/100 evaluation belongs to the Phase 9.3 freeze. No new score was assigned.

## Native Windows startup correction after owner review

The earlier three cycles ran against the synthetic workspace. The owner workspace had its own hardcoded 55447 in backend/local_workspace.py. PostgreSQL 17 recorded that option in student-local/postgres/postmaster.opts. A connect-only probe could see no listener while Windows excluded 55391 through 55490. Exclusive loopback bind returned 10013 on 55447 and succeeded on 15432.

At e142c12, backend/workspace_ports.py checks IPv4 exclusions and probes exclusive loopback binds in order from 15432 through 15447. If netsh is unavailable Winsock still checks each candidate. Exhaustion fails explicitly. There is a short race between closing a probe and PostgreSQL binding. A failed pg_ctl startup is reported rather than treating arbitrary database errors as port conflicts. No reservation edits or elevation are needed.

A fresh start rechecks availability. PostgreSQL writes its own postmaster.opts and postmaster.pid. The launcher records db_port in student-local/startup-state.json for diagnostics only. One selected port feeds pg_ctl, preparation, migrations, application and login connections. The HTTP port remains 18080. Test instances keep their override with fallback 15448 through 15463. Integration tests reject the legacy and current owner range.

The workspace lock protects replacement of run markers. A stale server lock remains subject to PostgreSQL checks. For a live leftover server the launcher checks pg_ctl status, readiness, loopback binding, cluster path and authenticated server identity against the local postmaster file. It rechecks PID, directory, start time and port before targeted shutdown. No process is killed by port or name.

The first forced conflict returned 10048 on 15432. PostgreSQL started on 15433 but the worker exited during Alembic without a captured cause. This attempt is excluded from the pass count. The correction retains a process handle for diagnostics and supports authenticated recovery of the dedicated cluster. No evidence establishes why that worker exited.

### Windows verification after correction

| Run | Database port | HTTP and build | Shutdown |
|---|---:|---|---|
| 1, recovered while preferred port held | 15433 | 200, matched dist | Both listeners closed |
| 2 | 15432 | 200, matched dist | Both listeners closed |
| 3 | 15432 | 200, matched dist | Both listeners closed |
| 4 | 15432 | 200, matched dist | Both listeners closed |
| 5 | 15432 | 200, matched dist | Both listeners closed |
| 6, owner review | 15432 | 200, matched dist | Left running |

All six runs matched the pre-launch cluster identifier, credential file digest, migration 0017 and read-only row counts and sorted row fingerprints for 28 tables in auth and public. Private fingerprints remain outside source control. A separate native curl returned 200 after launcher exit. Check-Nexora confirmed identity, schema, database, frontend and English OCR. PostgreSQL listeners on 5432 and 5433 and Docker QA on 18081 retained their original process IDs. WSL listed docker-desktop as running.

Five focused Windows tests passed with one dependency deprecation warning (python -m pytest tests/test_workspace_ports.py -q from backend). These cover exclusion parsing, legacy exclusion and test fallback, an occupied real socket, exhaustion and protection of owner ports. Section 12 records the earlier product audit suite, not a rerun for this launcher patch.

## 1. Method

Starting at f32d0f5 on v2-development, I inspected the running Windows build, compared visual hierarchy and navigation, followed synthetic student tasks, then traced the underlying routes, state and service behavior. The [findings register](PHASE_10A_FINDINGS.md) was saved at 7a6580d before edits. Implementation checkpoint e07d61f and evidence checkpoint 7d6d9c0 separate the fixes from their verification.

I used [GOV.UK button guidance](https://design-system.service.gov.uk/components/button/) to assess competing actions, [Carbon empty states](https://carbondesignsystem.com/patterns/empty-states-pattern/) for recovery, [Linear command navigation](https://linear.app/docs/command-menu) for keyboard access, [Teal job tracking](https://www.tealhq.com/tools/job-tracker) for continuity from opportunity to application and [Microsoft human-AI guidance](https://www.microsoft.com/en-us/haxtoolkit/ai-guidelines/) for capability boundaries. These were review criteria. Nexora retains its own layouts and assets.

The capture pass used Chromium with reduced motion and WebGL disabled. Each side covers 40 views in two requested color schemes at 390 and 1280 pixels. Public and onboarding screens can retain fixed colors. Independent sessions used synthetic records. The second pass added a job, application, document and interview. Some modules still had no records until the separate integrated journeys. Captures sample the viewport. Source review and separate interaction tests covered content below the fold. No claims of exhaustive third-party messages or independent user research.

## 2. Routes and hierarchy

The assistant alias redirects to Copilot. Redirects have no separate screen. Paths in the last group are relative to /app. Detail rows use real synthetic IDs.

| Route | Finding and disposition |
|---|---|
| / | Keep the headline, showcase and brand. Secondary headings now identify tasks and sharing controls. |
| /jobs | Disabled provider previously suggested searching. State now reflects availability. |
| /login | Form remains usable independently of artwork. Keep recovery link. |
| /signup | Account requirements are visible alongside fields. Keep confirmation. |
| /forgot-password | Removed implied college-only restriction. |
| /reset-password | Missing recovery link offers a new request. Mail delivery remains external. |
| /onboarding/profile | Identity fields grouped before preferences. Keep optional inputs. |
| /onboarding/preferences | Retain separate role, location and employment choices. |
| /onboarding/resume | Processing disclosure and skip path remain available. |
| /onboarding/review | Replace five repeated notices with field-specific examples. |
| /onboarding/summary | Actual completion and missing fields inform next steps. |
| dashboard | Empty next steps become pipeline records. Preserve period and stage filters. |
| applications | Shortlist action leads to the tracker. Preserve board and list. |
| applications/new | Separate role and employer from optional notes and deadline. Existing form retained. |
| applications/:id | History, documents and readiness distinguish tracking from submission. |
| approvals | Keep the clear queue message and separate exact-version decisions. |
| calendar | Keep date grid and agenda. Event dialog blocks invalid submission. |
| interview-prep | Mode choices affect question scope. Keep history separate. |
| interview-prep/:id | Session status, question and controls have different purposes. Keep practice boundary. |
| roadmap | Target precedes plan and scheduled tasks. Monitor layout movement on load. |
| profile | Shared examples now explain what belongs in each empty section. |
| resume | Version navigation appears for a selection and preserves the evidence category. |
| ai | Settings keep consent separate from provider preference and explain withdrawal. |
| studio | Keep template preview and version library. Creation panel yields to the generated document. |
| jobs | One manual action, no vacant inspector, reset for filtered records. |
| jobs/:id | Keep requirements and matching evidence alongside tracking actions. |
| copilot | Keep immediately available composer, optional context and draft recovery. Rename animation toggle. |

## 3. Copy

The most consequential mismatch was a prompt to search when Remotive was disabled. The view now distinguishes checking, unavailable search, an empty archive and no filter matches. It retains delay and country caveats for available listings. Profile examples replace repeated boilerplate. Email terminology follows registration. Settings describe effects on future requests. Consent, eligibility uncertainty and review disclosures remain. The README now describes actual local setup and restrictions.

## 4. Workflows

A browser test saved a manual opportunity, filtered it out, cleared the keyword and retrieved the same record. It asserted one manual-entry action and disabled public search. [Five synthetic journeys](phase10a/browser-results.json) combined browser operations and authenticated requests. They covered registration, settings, parsing, correction and confirmation, matching, tailored versions, approvals, PDF and DOCX downloads, package readiness, manual submission recording, interview feedback, roadmap progress, calendar links and contextual actions. Repeated confirmation returned the same completion. Login restored records. A download check cannot certify every document renderer.

## 5. Signature effects

| Effect | Decision and failure boundary |
|---|---|
| Meteor Grid | Keep on public hero and login art. Canvas present in enabled run. Static backdrop and controls survived disabled WebGL. Native GPU cost remains open. |
| Tubelight Navbar | Active route guides movement. Links retain labels and destinations without the light. |
| Distortion Waves | Studio preview reveal only. Keep static preview path and independent document operations. |
| Bot Avatars | Assistant identity alongside text. No business status depends on motion. |
| Metal FX | Decorative signup link treatment. Label remains independently rendered, motion pauses under reduction. |
| Thinking Orbs | Pending interview, document or assistant feedback accompanies status text. Keep separate from completion. |
| FoldSend | Retain server-linked feedback. Success created a conversation, failure preserved input and retry succeeded. |
| Text Decode | Limited to public display copy. Credentials stay outside the effect. |
| Vanishing Input | Optional Copilot feedback uses send success. Empty send remains disabled. |

No new animation or wait was introduced. The assessment combines code inspection, rendered fallback and interaction checks. Individual library crashes and physical GPU timing were outside this run.

## 6. AI quality

[Recorded outputs](phase10a/summary.json) use a confirmed Python project and a backend role requiring Python and SQL. A local-only request reported Deterministic, no model and no generated guidance. A separate no-consent test verified disclosure. These are distinct from provider failure fallback.

With synthetic consent, Groq openai/gpt-oss-20b returned two validated job-referenced answers. The first suggested JOINs and aggregation on sample data. The follow-up retained the gap and allocated 30, 30 and 60 minutes. It met the time constraint but left the last hour without a concrete deliverable. Neither answer invented experience, promised placement or claimed an action. Consent was withdrawn afterward. Two turns cannot establish a reliability rate. Document and interview journey results do not count as live generations. Validation rejection, missing credentials and provider outages can still result in local guidance. No validator or prompt was relaxed.

## 7. Source and documentation

Tracing relative imports including lazy routes from main.tsx reached 63 of 84 original frontend TypeScript files. Seventeen unused screens referenced an older fixture context, including a simulated upload and duplicate tracker. Removing those screens kept the routed implementations and original tests. The fixture context, definitions and mock records remain outside the production graph for compatibility tests. The ambient Vite declaration is also outside the graph.

Review included imports, repeated controls, disabled callbacks, placeholder data, request guards, exception handling and configuration. No TODO or FIXME markers surfaced in frontend/src or backend/app. Large backend modules including copilot.py, question_generator.py, scoring.py and tailoring.py warrant focused tests before extraction. Similar wording in deterministic and external paths alone did not justify combining evidence checks. No new dependency, network fetch, schema or service change. This review cannot prove every dynamic branch or package is necessary. Earlier engineering reports remain dated records.

## 8. Feature authenticity

| Capability | Classification within tested scope |
|---|---|
| Local accounts, onboarding, profile facts, settings | Fully functional locally |
| Hosted authentication, delivery of recovery email | Unavailable pending configuration and hosted verification |
| Resume extraction and evidence review | Functional with local parsing limitations. Hosted parsing disabled |
| Manual discovery, saving, tracker and stage filters | Fully functional locally |
| Public feed | Unavailable pending configuration in offline QA |
| Matching, resume and letter generation, exports | Functional with evidence, review and rendering limitations |
| Version and package approval | Fully functional locally. External submission remains manual |
| Interviews and feedback | Functional with provider and device limitations |
| Coding | Practice-only, no arbitrary execution |
| Roadmap, calendar, dashboard | Fully functional for tested local records |
| Copilot | Functional with consent, validation and fallback limitations |
| Comprehensive erasure | Incomplete. Refer to release gates |
| Hero and CTA effects | Cosmetic only, no progress or AI status implied |

## 9. Visual evidence

Open the [offline comparison gallery](phase10a/gallery.html) or [filter interaction recording](phase10a/jobs.webm). The repository contains eight comparisons in four configurations. The local review archive expands this to all 40 views. One early homepage frame showed the loading message. The gallery uses the settled recapture. Chromium decoded 64 repository images and 320 full-gallery images at the expected widths and played both copies of the clip.

| Before | After |
|---|---|
| ![Empty workspace](phase10a/before/fresh-jobs-light-1280.jpg) | ![Single entry and unavailable search](phase10a/after/fresh-jobs-light-1280.jpg) |

## 10. Disposition

A01 and A02 passed the dedicated job check. A03, A05, A06 and A09 were checked against rendered copy and source. A04 was checked in source and the resume regression flow, with no separate automated category-return assertion. A07 passed the original build and suites. A08 replaced stale setup and capability claims. A10 remains intentionally unchanged. No confirmed critical or major audit finding remains open in this scope.

## 11. Limits

Desktop Chromium emulation does not establish physical-device usability or screen-reader compliance. No hosted tenant, live job-feed success, email delivery, native GPU or independent accessibility certification is implied. Synthetic answers and snapshots cannot establish general accuracy.

## 12. Regression

| Check | Fresh result |
|---|---|
| [Backend and frontend](phase10a/summary.json) | 663 passed with two dependency deprecations, 50 passed. ESLint, TypeScript and Vite passed with a bundle-size warning |
| [Browser](phase10a/results.json) and [integrated](phase10a/browser-results.json) | 37/37 and 221/221 |
| [Responsive](phase10a/responsive.json) | 19 routes across 10 widths from 320 to 1920, 190 checks with no recorded overflow |
| [Recovery](phase10a/states-last.json) | 24/24 loading, alert, error and recovery sequences |
| [Keyboard](phase10a/keyboard.json) and [targeted](phase10a/targeted.json) | 22 and 9 checks passed. No reported axe findings or unnamed controls across 24 targeted views |
| Windows | Three start/check/stop cycles, HTTP 200 matching dist, port released each time. Additional live and recording sessions stopped |
| Isolated API | 100 clients, 1,100 requests, zero errors, 840.1 ms p95 and 913.02 ms p99. Expired, anonymous, cross-account and own conversation deletion probes passed |

The resize harness sums layout shifts without recent input across viewport changes. Public jobs measured 0.0052 versus 0.0104 previously, authenticated jobs 0.0051 versus 0.0099. Roadmap remained highest at 0.1715 versus 0.2777. Dashboard rose from 0.0064 to 0.0445. Timing varies and these sums are not field Core Web Vitals. No causal speedup inferred. The unchanged backend QA workload is a short burst. Backup restoration and worker crash recovery retain [Phase 10 evidence](phase10-summary.json) and were not rerun here.

## 13. Design foundation

The existing mark, favicon, type system, palette, navigation, showcase, icons and Copilot identity remain intact. Only the empty result layout, contextual controls and wording changed on active screens. No new branding or score.

## 14. Release register

The [updated blocker register](RELEASE_BLOCKERS.md) remains authoritative. No backend package, lockfile or container layer changed. None of the 15 high API advisory identities was remediated or suppressed by these frontend changes. Retain the original scanner findings pending image remediation and rescan. Hosted isolation, privacy, operational and independent review gates remain open.
