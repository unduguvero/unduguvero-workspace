---
name: uvse-graph-impact
description: Use the installed code-review-graph CLI for UVSE discovery and change-impact evidence.
---

# Code review graph impact

Use the installed `code-review-graph` version; see `uvse/.agents/skills/uvse-code-graph-impact/SKILL.md`.

1. Run `make graph-check`; update stale indexes with `make graph-update REPO=<repo>` after source changes.
2. Run `make graph-impact REPO=<repo>` and targeted graph `query/search/flows` operations supported by `code-review-graph --help`.
3. Trace route → service/policy → model/migration → OpenAPI → Mobile screen/client → tests → docs.
4. Verify all claims against current source; empty graph results can mean unindexed or statically invisible.

The product workspace contains six active source repositories and the `uvse` coordination hub. The separate `unduguvero-workspace` repository owns its own graph registration and is managed as a sibling. Do not index retired repos, `_local`, ignored secrets, databases, `node_modules` or compiled output. Never use graph results to auto-edit privileged source.

## Shared workspace execution rules

- Resolve product checkouts from the workspace root; `_local` is shared ignored runtime storage. Never stage or index private `_local` data.
- Use `gh-unduguvero` for authenticated GitHub CLI operations and verify the `unduguvero` account. Git remotes use the dedicated `github-unduguvero` SSH identity. Do not use bare `gh` for workspace operations.
- JavaScript repositories use Node.js 24.22.3 and pnpm 12.21.0 unless their checked-in manifests document an exception. Run commands with `fnm exec --using=24.22.3 -- corepack pnpm ...`; do not change workstation-wide defaults. The API uses its Python 3.13 pin and `uv`.
- Never reset or reseed the reusable `uvse_e2e` PostgreSQL database. Verify it with read-only transactions; run persistence tests only against the guarded disposable target.
- The first production release is Client/Admin mobile-only; keep browser parity deferred and production readiness NO-GO until owner-approved evidence closes every required gate. For workspace migration work, run Android device E2E after configuration, static, package and automated test checks.
