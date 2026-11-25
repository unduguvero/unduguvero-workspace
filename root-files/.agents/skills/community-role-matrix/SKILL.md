---
name: uvse-community-role-matrix
description: Validate organization, membership and community lifecycle operations against FastAPI role and tenant policy.
---

# Community role matrix

Owner: `uvse-api`; UI owner: `uvse-mobile`. Start with `uvse/.agents/skills/uvse-community-roles/SKILL.md` and both owners' AGENTS files.

For each operation record actor, audience, tenant/scope, target, state precondition, revision, allowed result, denied result, audit and notification. Cover Foundation, Branch, CBO, Group, Member and equal member-level executive appointments. Add positive and wrong-role/wrong-tenant/revoked-session/stale-revision/concurrent-request tests, then verify persistent effects on guarded disposable PostgreSQL. Wire existing routes before adding new ones.

Do not infer authority from a visible button, grant executive offices staff powers, or change real memberships/roles during QA.

## Shared workspace execution rules

- The independent workspace checkouts live under `/home/mianni/Projects/unduguvero`; `_local` is shared ignored runtime storage. Never stage or index private `_local` data.
- Use `gh-unduguvero` for authenticated GitHub CLI operations and verify the `unduguvero` account. Git remotes use the dedicated `github-unduguvero` SSH identity. Do not use bare `gh` for workspace operations.
- JavaScript repositories use Node.js 24.22.3 and pnpm 12.21.0 unless their checked-in manifests document an exception. Run commands with `fnm exec --using=24.22.3 -- corepack pnpm ...`; do not change workstation-wide defaults. The API uses its Python 3.13 pin and `uv`.
- Never reset or reseed the reusable `uvse_e2e` PostgreSQL database. Verify it with read-only transactions; run persistence tests only against the guarded disposable target.
- The first production release is Client/Admin mobile-only; keep browser parity deferred and production readiness NO-GO until owner-approved evidence closes every required gate. For workspace migration work, run Android device E2E after configuration, static, package and automated test checks.
