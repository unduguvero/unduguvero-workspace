---
name: uvse-finance-ledger
description: Implement and verify UVSE ledger, transfer, withdrawal, deposit, approval and reconciliation flows safely.
---

# Finance ledger

Owner: `uvse-api`; UI owner: `uvse-mobile`. Read `uvse/.agents/skills/uvse-finance-security/SKILL.md` and the API finance release docs.

Preserve integer KES minor units, immutable balanced journals, holds, quote policy version, atomic audit/outbox, source-side approval rules and idempotent recovery. Validate the documented 0-KES eligible internal transfer and configurable 0–200 free / 2% above-threshold withdrawal policy against current source; do not invent fee basis or approval thresholds.

Tests must assert journals, balances/projections, approvals, audit/inbox/outbox and retry/reversal after duplicate, concurrent, insufficient/held-funds, expired quote, wrong-role/tenant and revoked-session cases on guarded disposable PostgreSQL. Complete the Mobile flow through server outcome; sheet opening/cancel is not acceptance.

Never use real provider rails or customer funds.

## Shared workspace execution rules

- The independent workspace checkouts live under `/home/mianni/Projects/unduguvero`; `_local` is shared ignored runtime storage. Never stage or index private `_local` data.
- Use `gh-unduguvero` for authenticated GitHub CLI operations and verify the `unduguvero` account. Git remotes use the dedicated `github-unduguvero` SSH identity. Do not use bare `gh` for workspace operations.
- JavaScript repositories use Node.js 24.22.3 and pnpm 12.21.0 unless their checked-in manifests document an exception. Run commands with `fnm exec --using=24.22.3 -- corepack pnpm ...`; do not change workstation-wide defaults. The API uses its Python 3.13 pin and `uv`.
- Never reset or reseed the reusable `uvse_e2e` PostgreSQL database. Verify it with read-only transactions; run persistence tests only against the guarded disposable target.
- The first production release is Client/Admin mobile-only; keep browser parity deferred and production readiness NO-GO until owner-approved evidence closes every required gate. For workspace migration work, run Android device E2E after configuration, static, package and automated test checks.
