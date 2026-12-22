# Nexora Copilot 2.0

Nexora is a student career workspace under development. The Windows desktop setup runs a local FastAPI service, a React frontend and PostgreSQL. [Production release remains blocked](docs/v2/RELEASE_BLOCKERS.md).

## Using the workspace

1. Complete your profile or import a resume locally. Check extracted facts before confirming them. Hosted document parsing remains restricted.
2. Save an opportunity or add one manually. Public search depends on an available provider. Check the employer's requirements directly.
3. Draft a resume and cover letter, review their sources and approve the exact versions you want to export. Submit to the employer yourself and record the outcome in the tracker.
4. Practice interview questions, review feedback and schedule roadmap tasks. Coding practice does not promise secure execution of arbitrary code.
5. Ask Career Copilot about a selected record. External assistance requires configuration and consent. Check the displayed mode and sources. Local responses can appear if a provider fails validation. Review proposed actions before confirming.

Job matches and feedback can be wrong. Nexora cannot guarantee employment. Keep credentials, student files, backups and database directories out of Git.

## Windows launch

From the repository root on the provisioned Windows machine, run in CMD with the normal development environment. The first command rebuilds the frontend. Keep that window open.

```bat
powershell.exe -NoProfile -File .\Start-Nexora.ps1 -Rebuild -KeepAlive
```

Open [Nexora locally](http://127.0.0.1:18080). Check or stop it from another CMD window in the same directory.

```bat
powershell.exe -NoProfile -File .\Check-Nexora.ps1
powershell.exe -NoProfile -File .\Stop-Nexora.ps1
```

A fresh checkout needs Node and npm, a Python 3.12+ environment with [backend dependencies](backend/pyproject.toml) in `backend\.venv`, and PostgreSQL binaries available via `NEXORA_PG_BIN` or the workspace package. Run `npm ci` in `frontend` before building. OCR needs local language data. Review [launcher prerequisites](Nexora-Tools.ps1) and [startup](Start-Nexora.ps1) before provisioning. Preserve the existing sibling student-local directory. Use isolated synthetic databases for testing.

## Verification

Run `npm run lint`, `npm test` and `npm run build` from `frontend`. Review the [engineering report](docs/v2/PHASE_10_PRODUCTION_ENGINEERING_REPORT.md) for backend isolation, QA load, recovery evidence and outstanding hosted verification. The [product audit](docs/v2/ANTI_AI_SLOP_AUDIT.md) distinguishes local behavior from external dependencies.

Work on a development branch. Preserve migrations, add tests for changed behavior and document changes to setup or API contracts.

## Hosted architecture under validation

No public release URL yet. See the [staging runbook](docs/v2/PHASE_11_RUNBOOK.md) for Docker QA, hosted configuration, monitoring and rollback.

```mermaid
flowchart LR
  Pages[Cloudflare Pages / React] --> Auth[Supabase Auth]
  Pages --> API[Render / FastAPI]
  API --> DB[(PostgreSQL / owner-scoped records)]
  API --> Local[Local guidance]
  API --> Consent{Consent and provider checks}
  Consent --> Provider[External AI]
  Provider --> Validation[Evidence validation]
```

[Product screenshot](docs/v2/phase10a/after/record-jobs-light-1280.jpg) | [Comparison gallery](docs/v2/phase10a/gallery.html) | [Release evidence](docs/v2/PHASE_11_FINAL_PRODUCTION_RELEASE_REPORT.md)

### Engineering case study

The prototype spread student tasks across fixture screens. The current workspace links confirmed facts to job requirements, generated document versions and explicit approval. A model response must pass evidence checks before use. Local guidance remains available when external help is unavailable.

A 100-client local burst originally lost 66 of 1,046 requests before application admission. Matching missing request IDs with Uvicorn warnings located the bottleneck. Bounded admission separated incoming connections from database work. The later synthetic audit recorded zero errors in 1,100 requests. This demonstrates the value of tracing a failure across layers. It leaves hosted capacity to be measured on the actual instance.

CI checks the API, frontend and synthetic containers. For backend testing use the isolated database setup in [.github/workflows/verify.yml](.github/workflows/verify.yml) before running `python -m pytest -q` in backend. Never use the student database.
