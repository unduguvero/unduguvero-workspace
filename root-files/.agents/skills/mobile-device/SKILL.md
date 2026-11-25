---
name: uvse-mobile-device
description: Validate Expo Client/Admin workflows on Android devices with privacy-safe evidence.
---

# Mobile device acceptance

Owner: `uvse-mobile`; reusable UI owner: `uvse-nativekit`. Follow `uvse/.agents/skills/uvse-mobile-device/SKILL.md` and both repo AGENTS files.

Use synthetic seeded users and approved local API URLs. Distinguish Metro from embedded release APK. Verify Client/Admin audiences and each authorized role, permission denials, loading/error/retry, keyboard, accessibility labels, light/dark and state persistence. Record device/build/source SHA and redacted evidence path.

Do not capture credentials, recovery codes, KYC documents, personal finance data or private avatars. Do not submit financial, role, KYC or profile mutations unless explicitly scoped and approved.

## Shared workspace execution rules

- The independent workspace checkouts live under `/home/mianni/Projects/unduguvero`; `_local` is shared ignored runtime storage. Never stage or index private `_local` data.
- Use `gh-unduguvero` for authenticated GitHub CLI operations and verify the `unduguvero` account. Git remotes use the dedicated `github-unduguvero` SSH identity. Do not use bare `gh` for workspace operations.
- JavaScript repositories use Node.js 24.22.3 and pnpm 12.21.0 unless their checked-in manifests document an exception. Run commands with `fnm exec --using=24.22.3 -- corepack pnpm ...`; do not change workstation-wide defaults. The API uses its Python 3.13 pin and `uv`.
- Never reset or reseed the reusable `uvse_e2e` PostgreSQL database. Verify it with read-only transactions; run persistence tests only against the guarded disposable target.
- The first production release is Client/Admin mobile-only; keep browser parity deferred and production readiness NO-GO until owner-approved evidence closes every required gate. For workspace migration work, run Android device E2E after configuration, static, package and automated test checks.
