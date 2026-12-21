# Phase 10A findings register

Baseline f32d0f5. Register recorded before material edits. Evidence keys refer to the before directory in the local gallery or the source at this commit. No critical defect established. Severity reflects observed impact.

| ID | Route or file | Category and evidence | Severity | Impact | Correction | Verification |
|---|---|---|---|---|---|---|
| A01 | /jobs, /app/jobs | Authenticity. public-jobs and fresh-jobs show disabled Remotive above “Search live listings” | Major | Students are instructed to use an unavailable provider | Use actual provider and filter state, keep manual entry, offer filter reset | Offline browser and filtered saved role |
| A02 | /app/jobs | Visual hierarchy. fresh-jobs shows two Add opportunity buttons and empty detail pane | Minor | Competing actions and wasted mobile space | Keep one action, omit details without selection | Compare full and empty routes |
| A03 | /onboarding/review and /app/profile | Copy. fresh-profile and onboarding-review repeat No records yet and “Add experience when you have it here” | Minor | Five repeated instructions and little help | Use one specific example per category | Compare review and profile |
| A04 | /app/resume | Control state. ResumeWorkspacePage.tsx 166–169 duplicates All versions and resets an unrelated category | Minor | Unclear scope of selection | Only show selection and return control for a selected version, preserve category | Source and resume workflow |
| A05 | /forgot-password | Copy. public-forgot-password says College Email Address while registration accepts any address | Minor | Implies unsupported restriction | Match login email label | Browser and recovery review |
| A06 | /app/copilot and /app/ai | Copy. fresh-copilot and fresh-ai use “Particle send feedback”, “in-flight” and “deterministic tools” | Minor | Implementation terms obscure controls | Name animation and consent effects directly | Verify consent, fallback and sending |
| A07 | frontend/src/features | Source. Local import graph from main.tsx and router.tsx excludes 17 useApp screens, including a second tracker and simulated upload | Major | Two implementations of the same feature invite fixes to dead code | Retire unreachable pages, keep fixture contracts and tests | Graph, build, all original tests |
| A08 | README.md lines 25–50 | Documentation. Describes delivered features as future work, assumes a specific Gemini extraction path | Major | Setup and privacy guidance conflict with runtime | Replace with verified capabilities and operator links | Compare against runtime and release gates |
| A09 | / | Marketing. LandingPage.tsx repeats abstract slogans in secondary headings | Minor | Hard to scan actual tasks | Keep hero, replace secondary headings with functional copy | Public captures |
| A10 | Calendar and application shell | Style. Existing compact controls and metric groupings | Optional | No demonstrated defect | Preserve | Reflow and keyboard regression |
