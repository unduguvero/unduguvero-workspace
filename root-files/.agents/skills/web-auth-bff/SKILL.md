---
name: uvse-web-auth-bff
description: Maintain the narrow FastAPI session/BFF and Sanity legal publishing dependencies without expanding deferred browser scope.
---

# Web auth/BFF and Sanity boundary

Owner: `uvse-web`; API authority: `uvse-api`. Browser Admin/Client parity is deferred from the mobile launch. Read `uvse/.agents/skills/uvse-web-bff/SKILL.md` before edits.

Preserve separate audiences, server-only API credentials, secure HTTP-only sessions, CSRF protections, logout/revocation and server-side role/scope checks. For Sanity, only implement a narrowly required approved legal publication path; preserve Portable Text source digest and separately computed UTF-8 API digest, reviewer provenance and explicit publication authorization. PostgreSQL remains consent authority.

Do not embed privileged Sanity/API tokens in Expo or browser bundles, publish drafts, mirror member consent/avatars to public Sanity, or promote web parity into the mobile release scope.

## Shared workspace execution rules

- The independent workspace checkouts live under `/home/mianni/Projects/unduguvero`; `_local` is shared ignored runtime storage. Never stage or index private `_local` data.
- Use `gh-unduguvero` for authenticated GitHub CLI operations and verify the `unduguvero` account. Git remotes use the dedicated `github-unduguvero` SSH identity. Do not use bare `gh` for workspace operations.
- JavaScript repositories use Node.js 24.22.3 and pnpm 12.21.0 unless their checked-in manifests document an exception. Run commands with `fnm exec --using=24.22.3 -- corepack pnpm ...`; do not change workstation-wide defaults. The API uses its Python 3.13 pin and `uv`.
- Never reset or reseed the reusable `uvse_e2e` PostgreSQL database. Verify it with read-only transactions; run persistence tests only against the guarded disposable target.
- The first production release is Client/Admin mobile-only; keep browser parity deferred and production readiness NO-GO until owner-approved evidence closes every required gate. For workspace migration work, run Android device E2E after configuration, static, package and automated test checks.
