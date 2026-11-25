---
name: uvse-repo-audit
description: Audit local UVSE repositories, branch state, toolchains and checks without changing branches or exposing secrets.
---

# UVSE repository audit

Use before cross-repository planning, workspace edits or release reporting.

1. Run `make workspace-status`; it must not fetch or reveal environment secrets.
2. If fresh remote comparison is needed, ask for/require `CONFIRM_FETCH=yes` and run `make workspace-fetch CONFIRM_FETCH=yes` (fetch only).
3. Read each changed repository's `AGENTS.md`, manifests, source and tests. Preserve dirty/untracked files.
4. Record repository, branch, HEAD, origin tracking state, command, result, environment and unknowns in `uvse/docs/status`.

Never use reset/clean/force-push, print `.env` contents, index `_local`, or call production/provider systems.

## Shared workspace execution rules

- The independent workspace checkouts live under `/home/mianni/Projects/unduguvero`; `_local` is shared ignored runtime storage. Never stage or index private `_local` data.
- Use `gh-unduguvero` for authenticated GitHub CLI operations and verify the `unduguvero` account. Git remotes use the dedicated `github-unduguvero` SSH identity. Do not use bare `gh` for workspace operations.
- JavaScript repositories use Node.js 24.22.3 and pnpm 12.21.0 unless their checked-in manifests document an exception. Run commands with `fnm exec --using=24.22.3 -- corepack pnpm ...`; do not change workstation-wide defaults. The API uses its Python 3.13 pin and `uv`.
- Never reset or reseed the reusable `uvse_e2e` PostgreSQL database. Verify it with read-only transactions; run persistence tests only against the guarded disposable target.
- The first production release is Client/Admin mobile-only; keep browser parity deferred and production readiness NO-GO until owner-approved evidence closes every required gate. For workspace migration work, run Android device E2E after configuration, static, package and automated test checks.
