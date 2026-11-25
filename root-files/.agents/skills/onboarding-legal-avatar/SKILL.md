---
name: uvse-onboarding-legal-avatar
description: Implement invited Client/Admin onboarding with approved Sanity legal publishing, PostgreSQL consent and private optional avatars.
---

# Onboarding, legal consent and avatars

Read `uvse/.agents/skills/uvse-onboarding-legal-avatar/SKILL.md` and the canonical readiness specification. Owners: FastAPI `uvse-api`, Expo `uvse-mobile`, narrow legal publisher `uvse-web` only if required.

Preserve invitation recipient/audience binding; show current effective full Privacy/Terms through FastAPI with separate unchecked acceptance; store exact document version and hash in PostgreSQL. Store both Sanity Portable Text digest and exported UTF-8 digest; never equate them. Recheck legal versions during explicit final activation. Keep KYC optional under current policy.

Avatar is optional and owner-only. Validate/re-encode JPEG/PNG server-side, strip metadata, use private authenticated storage distinct from KYC, support change/remove and initials fallback. Test cross-user/audience denial, stale/replay, interrupted resume, malicious/oversize image, retry and persistent audit/consent state. No public Sanity avatar or privileged token in Mobile.

## Shared workspace execution rules

- The independent workspace checkouts live under `/home/mianni/Projects/unduguvero`; `_local` is shared ignored runtime storage. Never stage or index private `_local` data.
- Use `gh-unduguvero` for authenticated GitHub CLI operations and verify the `unduguvero` account. Git remotes use the dedicated `github-unduguvero` SSH identity. Do not use bare `gh` for workspace operations.
- JavaScript repositories use Node.js 24.22.3 and pnpm 12.21.0 unless their checked-in manifests document an exception. Run commands with `fnm exec --using=24.22.3 -- corepack pnpm ...`; do not change workstation-wide defaults. The API uses its Python 3.13 pin and `uv`.
- Never reset or reseed the reusable `uvse_e2e` PostgreSQL database. Verify it with read-only transactions; run persistence tests only against the guarded disposable target.
- The first production release is Client/Admin mobile-only; keep browser parity deferred and production readiness NO-GO until owner-approved evidence closes every required gate. For workspace migration work, run Android device E2E after configuration, static, package and automated test checks.
