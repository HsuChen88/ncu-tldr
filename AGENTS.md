# NCU-TLDR Engineering Guide

## Authority and priorities

NCU-TLDR is in market validation and rapid iteration. Optimize decisions in this order:

1. User value and delivery speed.
2. Correctness, data safety, and recoverability.
3. Simplicity and ease of maintenance.
4. Scalability proven necessary by real usage.

Do not build infrastructure for hypothetical traffic, team size, or compliance needs.

This file is authoritative for architecture and delivery direction. Source code and tests are the
truth for current runtime behavior. Do not follow conflicting documentation. Update it when that is
inside the task scope; otherwise report the conflict. Architecture decisions change only with
explicit user approval and an update to this file.

## Current invariants

These are implemented constraints that new changes must preserve:

- The application is a modular monolith: Vue SPA, FastAPI backend, PostgreSQL, Redis, and ARQ worker.
- Browser requests use same-origin `/api/v1/*` routes.
- API endpoints handle validation, authorization, service calls, and response shaping.
- Business rules belong in services; data access belongs in repositories.
- Workers coordinate background execution and reuse service-layer business rules.
- Frontend code uses Vue 3 Composition API, `<script setup>` and TypeScript.
- Access and refresh tokens use HttpOnly cookies and must never move to localStorage.
- PostgreSQL stores only a hash of each refresh token. Refresh tokens rotate on use.
- Reuse of a revoked refresh token revokes the user's active refresh-token family/sessions.
- Auth cookie changes must preserve Secure production transport, an intentional SameSite policy, and
  the restricted refresh-cookie path unless the security model is explicitly redesigned.

Prefer maintained libraries for cryptography, security protocols, parsers, and provider SDKs. For
ordinary code, weigh dependency cost against a small local implementation.

## Approved target architecture — not fully implemented

Do not claim any item in this section works until its code and verification have landed.

- Production runs on one campus host managed with a standalone Docker Compose file.
- Caddy serves built Vue assets and proxies `/api/*` to FastAPI.
- Long-running services are Caddy, backend, PostgreSQL, Redis, and an AI worker.
- ncu-course-fetcher runs as a one-shot container started by the host timer, not as a service.
- Alembic migration is a one-shot deployment job.
- RedisInsight is optional for local development and absent from production.
- Do not add Kubernetes, a service mesh, an event bus, multi-host orchestration, or another
  long-running infrastructure service without a demonstrated requirement and explicit approval.

For a new long-running service, external platform, or hard-to-reverse architecture change, record a
short ADR covering the current requirement, simpler alternatives, operational cost, and exit path.

### Target local workflow

- Compose starts PostgreSQL and Redis dependencies.
- Vue, FastAPI, and the worker run on the host for hot reload and debugging.
- Full-Docker development may remain an optional mode, not the only workflow.
- The root must eventually provide one `dev` entry point and one `check` entry point.
- Local email uses a console backend that sends no real mail; SES is for integration and production.

Until this target lands, inspect `package.json` and Compose for commands that actually exist. Do not
add a parallel workflow to work around the transition.

### Target CI/CD

CI jobs may run in parallel but expose one aggregate required result. They verify:

- frontend lint, typecheck/production build, and tests;
- backend lint, format check, and tests;
- Alembic `upgrade head` on an empty PostgreSQL database;
- representative-data upgrade from the previous head when schema changes;
- Compose config when Compose changes;
- production image builds at the appropriate main-branch stage.

Deployment rules:

- Use trunk-based development; `main` stays deployable and there is no long-lived `develop` branch.
- Only a `main` commit that passed CI may reach production.
- Frontend and backend images use the same Git commit SHA as the release identifier.
- Do not use semver retagging as a deployment gate.
- A workflow must not rewrite Compose and commit it back to `main`.
- Do not grant a bot branch-protection bypass for release bookkeeping.
- Serialize production deployments.
- Record the current release SHA, select the candidate SHA, and verify a recent restorable off-host
  backup. Create an additional backup before schema migration or high-risk data work.
- Run migration with the candidate backend image, start the candidate release, and perform an HTTP
  smoke test. Persist the new release as current only after success.
- Application rollback selects the previous verified SHA. Database failures are fixed forward.

Exact commands belong in a concise runbook only after the new deployment has been exercised. Agents
must not deploy, rotate production credentials, or modify external services without explicit user
authorization.

## Rules for AI summary jobs

Redis is transport only. PostgreSQL is the sole source of truth for job state, results, and recovery.
Never expose ARQ result keys or `keep_result` as the product API.

Persist at minimum:

- job ID, target entity, status, and attempt count;
- input version and an idempotency key;
- created, started, finished, and updated timestamps;
- result reference or stable error code.

Persist model, prompt version, token usage, estimated cost, and duration when the provider supplies
them or an operational need justifies them.

Required flow:

1. The service-layer request transaction creates and commits a `pending` job in PostgreSQL.
2. Redis receives only the job ID; enqueue failure leaves a recoverable `pending` row.
3. The worker atomically claims the job, reloads its input from PostgreSQL, and calls the provider.
4. Success and terminal failure are written to PostgreSQL.
5. The API returns `202 Accepted` and the job ID.
6. Start with polling; add push delivery only after a demonstrated UX or load need.
7. Recovery safely re-enqueues unqueued `pending` jobs and stale `running` jobs.

Initial configurable defaults are concurrency `1`, timeout `600` seconds, and max attempts `3`.
Retry transient timeout, rate-limit, and provider 5xx failures with exponential backoff and jitter.
Do not blindly retry invalid input, authorization failures, or content-policy rejection. Worker
shutdown must be graceful and every job must be safe to run again.

Verification email stays outside the long AI queue. Initially use an async client or bounded thread
with a short timeout; introduce a separate lightweight queue only after measured reliability or
latency requires it. Course synchronization is an internal CLI (`app.cli.course_sync`) started by a
host systemd timer beside the stack; it writes PostgreSQL directly, bypasses the queue, and records
every run in `course_sync_runs` (ADR 0003). Token cleanup must not compete
with long AI jobs and should use the simplest scheduler already available.

Redis persistence may reduce delays, but it never replaces PostgreSQL job records or database
backups. A Redis outage should delay background work, not prevent unrelated features from starting.

## Database and migrations

- Every schema change uses Alembic and updates the ORM model and `docs/database_design.md` together.
- Review autogenerated migrations manually, especially enums, constraints, data backfills, and
  concurrent indexes.
- Keep the existing filename convention `v<N>__<revision>__<slug>.py`.
- Never edit a migration already applied in production; add a forward-fix migration.
- Deployment automation never downgrades production. Local/CI downgrade tests may remain when useful.
- Use expand/contract for destructive changes or when the previous application SHA must remain
  compatible during rollback.
- Consider existing data and lock duration before constraints, type conversions, or expensive
  indexes.
- Verify fresh-database `upgrade head`; for schema changes also verify upgrade from the previous head
  with representative data and test affected reads and writes.
- A concurrent-index migration needs an explicit, reviewed recovery procedure before production use.

## Git and change scope

- Use short-lived feature branches and PR validation. Merge PRs with a regular merge commit
  (`--no-ff`), preserving the individual commits grouped by responsibility. Do not squash or rebase
  commits when merging.
- Keep changes small enough to verify and revert independently.
- Do not mix unrelated formatting, refactoring, and product behavior.
- Inspect the working tree before editing. Existing changes belong to other contributors unless
  proven otherwise; never reset, overwrite, or clean them away.
- Make required supporting changes to tests, migrations, configuration, lockfiles, and documentation,
  but avoid unrelated edits.

## Security and operations

- Never print, commit, or log `.env` contents, real tokens, passwords, private keys, cloud
  credentials, cookies, real user email addresses, or sensitive LLM input. Synthetic test values are
  allowed.
- `.env.example` contains clearly unusable placeholders only.
- Report suspected credential exposure without repeating values. Rotation requires explicit
  authorization and is tracked outside this guide.
- Expose only required ingress: normally HTTPS, restricted administrative SSH, and optional HTTP to
  HTTPS redirect. PostgreSQL and Redis are not public.
- Target `/health/live` reports process liveness without dependency checks; target `/health/ready`
  checks PostgreSQL. Observe Redis and worker health separately.
- Prefer lightweight hosted monitoring only when approved and configured with privacy-safe payloads;
  do not build an in-repo observability stack during validation.
- Target nightly encrypted off-host PostgreSQL backups and a real monthly restore test. Initial goals
  are RPO 24 hours and RTO 2 hours.

## Verification and handoff

Run the smallest sufficient checks for the changed surface:

- frontend behavior: lint, relevant tests, and production build;
- backend behavior: Ruff lint, Ruff format check, and relevant pytest;
- schema: migration smoke tests and affected integration tests;
- queue behavior: success, transient retry, permanent failure, duplicate delivery, and recovery;
- deployment configuration: Compose config, health checks, and smoke test;
- documentation only: link/reference search and `git diff --check`.

Every handoff states what changed, what passed, what was not run and why, and any migration,
configuration, deployment, or security action still required. “Looks correct” is not verification.

Keep documentation close to stable behavior. Do not commit generated workflow tours, completed
implementation plans, point-in-time audits, or aspirational commands presented as current fact.
Update user-facing documentation in the same change that alters a command or workflow.
