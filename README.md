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
