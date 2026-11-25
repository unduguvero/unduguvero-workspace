---
name: uvse-domain-api-contracts
description: Change FastAPI-owned UVSE contracts and propagate reviewed OpenAPI changes to Mobile.
---

# FastAPI domain contracts

Owner: `uvse-api`; consumer: `uvse-mobile`.

1. Read `uvse-api/AGENTS.md` and use code-review-graph to locate route, service, model, migration and tests.
2. Define actor, audience, scope, state/revision, denial and idempotency behavior before editing.
3. Add failing positive and negative tests; include wrong tenant/audience, revoked session, duplicate/replay and concurrency as applicable.
4. Use explicit SQLAlchemy/Alembic ownership and caller-owned transactions. Do not weaken audit/outbox atomicity.
5. Regenerate the API OpenAPI artifact and Mobile generated types; run owner checks and guarded disposable-PostgreSQL tests for persistence.
6. Update API docs, Mobile status, and the `uvse` feature/evidence records with exact SHA and command results.

Never read from Django/legacy auth tables, place secrets in contracts, or test mutations against `uvse_e2e`/production.

## Shared workspace execution rules

- The independent workspace checkouts live under `/home/mianni/Projects/unduguvero`; `_local` is shared ignored runtime storage. Never stage or index private `_local` data.
- Use `gh-unduguvero` for authenticated GitHub CLI operations and verify the `unduguvero` account. Git remotes use the dedicated `github-unduguvero` SSH identity. Do not use bare `gh` for workspace operations.
- JavaScript repositories use Node.js 24.22.3 and pnpm 12.21.0 unless their checked-in manifests document an exception. Run commands with `fnm exec --using=24.22.3 -- corepack pnpm ...`; do not change workstation-wide defaults. The API uses its Python 3.13 pin and `uv`.
- Never reset or reseed the reusable `uvse_e2e` PostgreSQL database. Verify it with read-only transactions; run persistence tests only against the guarded disposable target.
- The first production release is Client/Admin mobile-only; keep browser parity deferred and production readiness NO-GO until owner-approved evidence closes every required gate. For workspace migration work, run Android device E2E after configuration, static, package and automated test checks.
