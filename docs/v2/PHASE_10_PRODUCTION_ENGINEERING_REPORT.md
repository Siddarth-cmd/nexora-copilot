# Phase 10 production engineering review

**PARTIAL · Release blocked.** Baseline 4b7bce8 on v2-development, tagged phase-9.3-owner-approved. Preserve the 95/100 owner-approved UI. No hosted changes, production data movement or Phase 11 authorization. See [machine-readable results](phase10-summary.json) and [release gates](RELEASE_BLOCKERS.md).

## 1. Architecture

```text
Native Windows (development only)
browser -> loopback launcher / local auth + static build + FastAPI -> local PostgreSQL

Isolated Compose QA
browser -> 127.0.0.1:18081 -> nginx -> FastAPI (one process) -> PostgreSQL 17 volume
synthetic signed requests -----------^       |                     ^
                                        parser / OCR        Alembic one-shot

Proposed hosted boundary
untrusted SPA -> Supabase Auth -> short-lived bearer token
SPA -> HTTPS edge -> FastAPI -> restricted pooled PostgreSQL
                         |-> JWKS verification, consent and quota gates -> optional AI
                         |-> validated listings -> manual path on provider loss
                         |-> bounded in-process jobs -> parser subprocess
private release job -> migration connection only
```

The server owns identity and state transitions. Treat browser fields, files, model responses, job text and public URLs as hostile. Configuration and backup operators are privileged. A single process currently owns scheduling, watchdog recovery and process budgets. Do not horizontally scale until lease ownership, shared quotas and interruption recovery are validated. No separate queue broker or execution service has been approved.

## 2. Threat model

| Risk | Control and evidence | Residual gate |
|---|---|---|
| Critical tenant crossover or forged identity | JWT validation, owner-bound queries, DB roles, peer denial tests | Repeat with hosted claims and direct API grants |
| Critical secret disclosure | Separate migrator, restricted build contexts, no raw request fields in access logs | Scan image layers and history before release |
| High parser exploitation or denial of service | Byte and slot limits, parser subprocess, time limits, container ceilings | Independent egress, filesystem and resource isolation |
| High prompt injection or unwanted actions | Confirmed facts, evidence checks, scoped consent and action confirmation | Adversarial live-provider and revocation races |
| High data loss or overload | Migration head, recovery rehearsal, connection pre-ping, bounded admission | Off-host restore and sustained capacity |
| Medium dependency or rendering regression | Locks, package audits, unchanged visual sources | License clearance and physical testing |

## 3. Security and privacy

PARTIAL. Added bounded chunked write handling (2 MiB general, separate resume guard), request IDs, sanitized unexpected error responses and defensive headers. QA nginx restricts script origins, framing and objects. Replace its Supabase wildcard with the approved project and configure the actual API origin before hosting. Require TLS and edge limits including slow requests, login abuse and upload floods. Review against [OWASP REST guidance](https://cheatsheetseries.owasp.org/cheatsheets/REST_Security_Cheat_Sheet.html).

Resume processing uses a 5 MiB default plus multipart overhead, admission control, memory spooling threshold, parser limits including page and archive inflation checks, and OCR. The parser shares application trust and network boundaries. Review temporary storage, malicious documents and malware isolation against [OWASP upload guidance](https://cheatsheetseries.owasp.org/cheatsheets/File_Upload_Cheat_Sheet.html) before public ingestion.

Treat identity, academics, extracted facts, applications, generated files, answers, schedules and conversations as private records. Restrict access by owner, minimize exports, never log bodies or send complete records to providers. Conversation deletion was tested. End-to-end account erasure, portable export across all linked records, provider retention, backup expiry and deletion replay after restore need policy approval and rehearsal. Do not infer account deletion from resource deletion. Proposed log retention 14 days, encrypted snapshots 30 days subject to owner policy. Do not automatically purge student records.

## 4. Environment configuration

Use .env.example as a schema only. Explicit APP_ENV=test, staging or production loads process configuration without implicitly reading private dotenv files. Development retains launcher behavior. Use different projects, credentials, CORS origins, volumes and backup keys for each environment. Hosted settings require HTTPS, explicit exact origins, JWKS, authenticated audience and a restricted remote nexora_app password. No HS256, mock jobs or migration URL in hosted API. Configure SUPABASE_URL, CORS_ORIGINS and DATABASE_URL there. Give MIGRATION_DATABASE_URL only to the release job. Expose only public API base, project URL and publishable key via VITE_* build variables. Inject AI and authorized provider credentials at runtime only.

## 5. Database and migrations

VERIFIED locally through 0017. Fresh native PostgreSQL and Compose migrations, runtime readiness and restore. Hosted integration BLOCKED. Use [Supabase connection guidance](https://supabase.com/docs/guides/database/connecting-to-postgres), session pooling for the API and direct or session connection for DDL. Install a trusted root for asyncpg verify-full. Transaction port 6543 disables both statement caches, compatibility still needs a real pooler test. Keep application tables outside exposed schemas or enforce deny-by-default RLS and revoke broad grants. Verify runtime cannot bypass RLS or modify migration history. No schema change in this patch.

Exercise duplicate tasks, compare-and-set revisions, immutable snapshots, owner-scoped application transitions and document history through backend/tests/test_db_integration.py. The small synthetic profile scan took 0.121 ms with a volatile random predicate. This does not establish index performance at scale. Capture representative EXPLAIN plans, locks, pool wait, bloat and slow queries on staging.

## 6. Authentication and authorization

Local synthetic bearer tests reject expired and missing credentials, deny a second account conversation reads and deletion, and allow owner deletion. Hosted code restricts signature algorithms, issuer, audience, expiry, UUID subject and authenticated role using [Supabase JWT guidance](https://supabase.com/docs/guides/auth/jwts). Mocked claim checks isolate role enforcement. Native auth is development-only. Hosted signup, email verification, password reset, refresh, logout, token revocation delay, key rotation and isolation across every resource require a separate authorized staging project. Never accept user IDs from request data as authority.

## 7. Coding execution

NOT APPLICABLE for execution. Interview code review is static. No submitted JavaScript, Java or Python is launched. Keep execution disabled. A future runner requires separate approval, ephemeral non-root sandbox, denied network and host mounts, pinned runtimes, CPU, memory, process, time and output ceilings, cleanup and isolation tests.

## 8. AI and provider reliability

PARTIAL. Default external use off. Preserve explicit consent, per-student limits (20 daily, 4 per minute, two active), evidence rejection, deterministic fallback and explicit confirmations. Global guard counts attempts including retries in a single process (4 concurrent, 30 per minute, 500 per day). Restart resets that guard. Default retry count zero, maximum one. Bound input by characters. Character bounds do not certify token spend. Require durable cross-instance token accounting and hard provider ceilings before paid use. Do not share response caches between students. Track actual provider, reason and outcome separately. No automatic evidence confirmation, approval, application submission or arbitrary tools.

Manual listings remain available independently. Remotive depends on upstream availability. Mock listing traffic measures local processing only. Jooble India remains unavailable pending appropriately authorized access. Verify live region restrictions, stale entries, duplicate reconciliation and upstream throttling before release.

## 9. Containers

VERIFIED for local synthetic QA. Digest-pinned Python 3.14, Node 24, unprivileged nginx and PG17 builds. Linux npm ci initially failed on missing platform entries. Regenerated the lock and verified the multistage build. API and web have read-only root filesystems, tmpfs, no extra capabilities, non-root users, PID and CPU caps and memory limits (1536 and 128 MiB). DB persists on a dedicated 1 GiB-limited service. Migration and API share DB network namespace so SQL stays on loopback. Web alone publishes to host loopback. Synthetic credentials and placeholder auth are unsuitable for deployment. Follow [Docker build practices](https://docs.docker.com/build/building/best-practices/) and isolate production networking and secrets.

## 10. CI

PARTIAL. .github/workflows/verify.yml runs backend, migration round trip on ephemeral CI data, lint, tests, frontend build, advisory and source pattern checks. Added timeouts, stack build, API isolation, recovery, fault checks and headless Chrome landing smoke. Local component runs do not prove hosted workflow success. No deployment step. Require reviewed action SHAs, protected branch checks, full history secret scanning, image scanning, provenance and hosted browser regression before promotion. Hosted CI has not run.

## 11. Inventory

VERIFIED version advisory checks only. npm audit returned zero across 312 reported dependencies. pip-audit found no known findings on Windows inventory and Linux runtime.lock. Generated CycloneDX inventory locally. These checks exclude OS packages and do not guarantee absence of vulnerabilities. Runtime dependencies are pinned by version without full wheel hashes. apt indexes and some CI requirements remain mutable. Review base updates, action tags and rebuilds on each advisory.

Installed package metadata declares MIT for three 0.187.0, motion 15.0.3, metal-fx 2.0.11, bot-avatars 0.2.2, distortion-waves 0.1.0 and thinking-orbs 0.3.2. Preserve notices. Confirm supplied component, font, media and OCR licenses separately. Resolve [PyMuPDF licensing](https://pymupdf.readthedocs.io/en/latest/about.html) before distribution or hosting. No commercial license assumed.

## 12. Recovery

VERIFIED on same-cluster synthetic data. ops/recovery.py created a custom-format PostgreSQL snapshot and restored into a unique database with exit-on-error. Final comparison matched 0017, 204 auth fixtures and 32 validated foreign keys. Authenticated profile read and conversation write/read passed on the restored API. Dump 2.25 s, restore 15.99 s. Roles were already present. This does not test regional disaster, all table checksums, hosted identities, external files or production RTO.

## 13. Load

PARTIAL. Closed-loop concurrent synthetic HTTP journeys, one process, mixed reads, document creation, local Copilot queue, no external calls. First run used immediate document reads. At 100 users, 40 responses were 503 and one was 404 among 987 requests. Polling task success before reading removed the observed 404. The following rerun includes polling and host contention. Request rates include failures.

| Users | Requests/s | Non-2xx |
|---|---:|---:|
| 10 | 126.11 | 0/110 |
| 25 | 109.85 | 0/275 |
| 50 | 151.16 | 0/550 |
| 100 | 173.06 | 66/1046 |

At 100 users dashboard median 283 ms and p95 2061 ms. Uvicorn admission limit 64 protects resources but the 100-user burst failed the zero-error goal. Keep headroom below 50 until sustained tests. Measure edge queues and DB wait before increasing concurrency. Per-operation distributions, sampled Docker resource peaks and post-burst connection counts are in the summary. These are short bursts, not capacity guarantees. Profile reads validate JWT access, not hosted login throughput. Document generation differs from upload parsing.

## 14. Failure handling

VERIFIED locally for unavailable database (separate process, health 200, ready 503), invalidated pooled connection and subsequent readiness, invalid configuration, graceful API restart (10.54 s through readiness and profile), and synthetic browser recovery. Observed 354 succeeded tasks after load and smoke. Mocks cover provider failure paths. No live upstream outage claimed. Watchdog handles abandoned work. In-process background jobs share API resources. Mid-task hard kill, concurrent leases, large exports under load and sustained OCR pressure remain open. No automatic replay of irreversible operations.

## 15. Regression

| Scope | Result | Evidence |
|---|---|---|
| PostgreSQL backend | VERIFIED | 654 passed, two warnings. Baseline 642 plus 12 new checks. Mocked claims and provider tests are distinct from real DB integration. |
| Frontend | VERIFIED | 50 passed, ESLint and TypeScript/Vite build. No visual source changes. |
| Windows | VERIFIED | Three synthetic starts, readiness, OCR readiness, HTTP 200 identical to dist and three port closures. Owner service initially offline and left offline. |
| Chromium | VERIFIED | 37 acceptance, 221 integrated local journeys, 19 routes x 10 widths without overflow, 24 injected recovery cases, 24 targeted accessibility views. Automated checks do not establish accessibility compliance. |
| Live Groq | PARTIAL | Two consented synthetic turns on openai/gpt-oss-20b. First structured answer yielded no accepted suggestions and fell back locally. Follow-up accepted externally with job reference. Consent revoked afterward. No raw response retained to infer the exact rejected claim. |
| Burst performance | FAILED at 100 | 66 HTTP 503 responses in polling run. No failed responses at 10, 25 or 50. |
| Container and recovery | VERIFIED locally | Final two-user smoke, restricted role readiness, successful restore and restart. |
| Hosted services, physical GPU/devices and independent screen reader | BLOCKED | Require external validation. |

## 16. Hosting recommendation

Prefer a static HTTPS frontend with a same-origin API proxy, one managed Render API instance and Supabase Auth/PostgreSQL in a nearby approved region. Configure exact CSP connect origins, DNS, trust roots, pool budgets, provider egress and private migration job. Require separate staging. Alternative is a hardened single VM running a reverse proxy and the API with managed Supabase, owner responsible for patching, backups and failover. Do not use the test compose topology as a release manifest.

## 17. Cost

[Render pricing](https://render.com/pricing) lists a 1 CPU / 2 GB instance at USD 25/month. [Supabase pricing](https://supabase.com/pricing) starts Pro at USD 25/month. Plan roughly USD 50/month before workspace charges, staging, storage, egress, monitoring, OCR isolation and AI. A paid Render workspace may add USD 25/month. VM alternative adds the selected VM and operations to the database plan. [Free Render instances](https://render.com/docs/free) sleep after inactivity and have ephemeral filesystems. Zero-cost always-on availability is unverified. Reprice before authorization. No purchase or deployment.

## 18. Operations

Windows CMD from repository root for native owner use only. Keep the launcher open and use a second CMD for checks and shutdown. Never point synthetic tests at this database.

```bat
powershell.exe -NoProfile -File .\Start-Nexora.ps1 -KeepAlive
powershell.exe -NoProfile -File .\Check-Nexora.ps1
curl.exe -f http://127.0.0.1:18080/api/v1/ready
powershell.exe -NoProfile -File .\Stop-Nexora.ps1
```

Separate PowerShell session with Docker Desktop and a Python 3.14 QA virtual environment. Run from repository root. Use a trusted isolated engine. Keep the same session key while testing. Use a new QA volume for a fresh dataset. Never substitute an owner connection.

```powershell
$env:NEXORA_QA_SIGNING_KEY = python -c "import secrets; print(secrets.token_hex(48))"
python -m pip install -r backend/runtime.lock
docker compose --env-file .env.example up -d --build --wait --wait-timeout 150
docker compose --env-file .env.example ps
curl.exe -f http://127.0.0.1:18081/api/v1/health
curl.exe -f http://127.0.0.1:18081/api/v1/ready
python ops/probe.py 10 25 50 100
python ops/recovery.py
Get-Content ops/failure.py -Raw | docker compose --env-file .env.example exec -T api python -
Get-Content ops/failure.py -Raw | docker compose --env-file .env.example exec -T api python - unavailable
docker compose --env-file .env.example logs --tail 50 api
docker compose --env-file .env.example stop
Remove-Item Env:NEXORA_QA_SIGNING_KEY
```

For complete backend reproduction use the dedicated PostgreSQL role bootstrap and environment in verify.yml on a disposable host, then alembic upgrade head, alembic current --check-heads, python -m pytest -q, ruff check . and pip check from backend. From frontend run npm ci, npm run lint, npm test, npm run build and npm audit with public test variables only. Historical browser harnesses reside outside Git under adjacent browser-smoke. Run only against isolated APP_ENV=test on 18080, NEXORA_TEST_PORT=55474 with offline jobs and unique synthetic accounts. See the summary for scripts.

- Monitor liveness, readiness, request IDs, route latency, 429/503 rates, database pool saturation, task age and ai_result outcomes. Inspect restricted logs locally. Never export credentials, prompts, IDs or files. Alert on sustained readiness loss or rising failures. Drain traffic before restart, inspect migrations and role, then recheck a synthetic workflow.
- Before promotion snapshot the database, version metadata and encrypted configuration separately. Back up any retained object storage and source tags. Use daily encrypted off-host snapshots with restricted restore access and checksums. Target RPO 24 hours and RTO four hours pending owner agreement and rehearsal. Restore roles first, then pg_restore --exit-on-error into a fresh isolated DB. Compare counts by table, constraints, migration head, deletion ledger and auth before switching traffic. Never restore over the original.
- Rehearse additive migrations with a short-lived migrator. Verify old and new clients before cutover. Roll back to last compatible image digest and configuration, or restore to a separate database with owner authorization. Avoid destructive downgrades. Keep the old environment isolated for investigation.
- For suspected compromise isolate traffic, disable affected providers, preserve restricted audit evidence, revoke sessions and exposed credentials, rotate through the secret manager, verify JWKS rollover, restart and retest. Notify the owner and assess reporting duties. Record impact and corrective actions before reopening.
- Update dependencies in a review branch, regenerate platform locks, check license changes, scan packages and images, repeat builds, migrations, recovery and regression, then request promotion. No automatic deploy.

## 19. Release blockers

See [prioritized gates](RELEASE_BLOCKERS.md). Hosted evidence and physical validation are separate from implementation and capacity issues.

## 20. Phase 11 prerequisites

Resolve high and critical gates, agree on cost and retention, repeat hosted security and restore drills, approve measured capacity, complete physical and independent accessibility validation and obtain explicit owner authorization. Phase 11 has not started.
