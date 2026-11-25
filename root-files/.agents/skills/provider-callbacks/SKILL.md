---
name: uvse-provider-callbacks
description: Review and implement M-Pesa/Resend callback, reconciliation, retry and worker behavior.
---

# Provider callbacks and durable operations

Owner: `uvse-api`. Read the API AGENTS and provider/security sections of `uvse/docs` before changing integrations.

Trace signed callback → correlation → state machine → idempotency → ledger/audit/outbox → worker/reconciliation. Test bad signatures, wrong recipient/amount, duplicate/reordered/late callback, timeout/unknown state, replay, worker lease retry and reversal. Provider fakes and synthetic fixtures only for automated tests.

Never initiate a live payout, settlement, B2C, real Resend message or production state change. Require a precise bounded operator approval for external sandbox transactions; stop at that boundary.

## Shared workspace execution rules

- The independent workspace checkouts live under `/home/mianni/Projects/unduguvero`; `_local` is shared ignored runtime storage. Never stage or index private `_local` data.
- Use `gh-unduguvero` for authenticated GitHub CLI operations and verify the `unduguvero` account. Git remotes use the dedicated `github-unduguvero` SSH identity. Do not use bare `gh` for workspace operations.
- JavaScript repositories use Node.js 24.22.3 and pnpm 12.21.0 unless their checked-in manifests document an exception. Run commands with `fnm exec --using=24.22.3 -- corepack pnpm ...`; do not change workstation-wide defaults. The API uses its Python 3.13 pin and `uv`.
- Never reset or reseed the reusable `uvse_e2e` PostgreSQL database. Verify it with read-only transactions; run persistence tests only against the guarded disposable target.
- The first production release is Client/Admin mobile-only; keep browser parity deferred and production readiness NO-GO until owner-approved evidence closes every required gate. For workspace migration work, run Android device E2E after configuration, static, package and automated test checks.
