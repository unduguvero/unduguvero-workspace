---
name: uvse-production-readiness
description: Prepare an evidence-based mobile-only UVSE launch decision without treating code or tests as release approval.
---

# Mobile-only production readiness

Follow `uvse/.agents/skills/uvse-production-release/SKILL.md` and `uvse/docs/readiness/mobile-only-launch-scope-2026-11-20.md`.

Track each gate with owner, repo/SHA, environment, command/output, evidence URI, observed/expiry time and approving human. Distinguish implemented, tested, verified, approved, published and released. Keep unknown/P0 gates NO-GO. Require actual Client/Admin signed artifact/device evidence, legal/custody/privacy signoff, provider acceptance, DB restore, security review, workers/alerts/support and rollback evidence.

Never deploy, release, publish legal documents or enable production financial rails; prepare an approval packet and stop at the authorization boundary.

## Shared workspace execution rules

- The independent workspace checkouts live under `/home/mianni/Projects/unduguvero`; `_local` is shared ignored runtime storage. Never stage or index private `_local` data.
- Use `gh-unduguvero` for authenticated GitHub CLI operations and verify the `unduguvero` account. Git remotes use the dedicated `github-unduguvero` SSH identity. Do not use bare `gh` for workspace operations.
- JavaScript repositories use Node.js 24.22.3 and pnpm 12.21.0 unless their checked-in manifests document an exception. Run commands with `fnm exec --using=24.22.3 -- corepack pnpm ...`; do not change workstation-wide defaults. The API uses its Python 3.13 pin and `uv`.
- Never reset or reseed the reusable `uvse_e2e` PostgreSQL database. Verify it with read-only transactions; run persistence tests only against the guarded disposable target.
- The first production release is Client/Admin mobile-only; keep browser parity deferred and production readiness NO-GO until owner-approved evidence closes every required gate. For workspace migration work, run Android device E2E after configuration, static, package and automated test checks.
