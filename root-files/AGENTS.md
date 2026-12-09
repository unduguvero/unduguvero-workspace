# Undugu Vero workspace agent contract

**Workspace:** the parent directory containing the eight product repositories. These rules coordinate independent Git repositories; repository-local `AGENTS.md` files supply the technical details and take precedence within their repository.

## Repositories and ownership

- `uvse-api`: FastAPI authority for identity, consent, KYC, roles/scopes, community, finance, ledger, approvals, notifications and audit.
- `uvse-mobile`: Expo Client/Admin applications, API clients, generated contracts and route orchestration.
- `uvse-web`: Next.js applications and Sanity Studio; general web parity is deferred from the first production launch. Keep only essential legal publishing dependencies in scope.
- `uvse-nativekit`: reusable React Native UI components and accessibility; no UVSE domain authority.
- `uvse-surfacekit`: reusable browser UI components; downstream adoption is deferred from the first mobile launch.
- `uvse-design-tokens`: independent neutral and semantic token package.
- `uvse`: independent documentation and engineering coordination hub; its documents are not a deployed Control Center, Starlight site, MCP gateway or production system.

Do not restore the retired generic `surfacekit` root or deprecated `undugufcms` runtime. Keep all repositories independent with their own remotes, histories, dependency manifests and lockfiles.

## Product and data safety

- The first production launch is **mobile-only**: Client and Admin Expo apps, FastAPI, PostgreSQL, approved providers, workers and security/operations. Web parity, SurfaceKit host adoption, Control Center, Starlight and MCP remain deferred unless a concrete essential legal/backend dependency is demonstrated.
- Launch-critical onboarding is invitation → current Sanity-approved Privacy/Terms publication into FastAPI → separate PostgreSQL consent evidence → optional private own-profile avatar → optional KYC → TOTP/recovery/Wallet PIN → explicit final activation. PostgreSQL is authoritative for user consent. Do not duplicate authoritative consent in Sanity.
- Require a National ID number with National ID evidence or a passport number with passport evidence. KRA PIN and certificate are optional as a pair for either route: accept neither; require both when either is supplied; require an authorized reviewer to check the official KRA PIN Checker manually. Never call KRA programmatically. Do not make optional KYC a mandatory account-activation rule.
- Encrypt sensitive identifiers and files; enforce owner and authorized reviewer scope; redact personal identifiers from logs, analytics, graph indexes and reports. Never upload raw ID/passport/KRA files to ordinary Sanity dataset assets. Use verified private Media Library visibility or encrypted FastAPI storage with authorized Studio access and denial/audit tests.
- FastAPI owns identity, role, tenant, consent, finance, audit, KYC and provider decisions. UI visibility is never authorization. Preserve revision checks, idempotency, audience separation, immutable audit and exact ledger behavior.
- Use synthetic fixtures. Never expose credentials, tokens, Wallet PINs, TOTP/recovery values, private KYC/avatar files, personal financial data or private screenshots in Git, MCP, chat or build logs.

## Workspace toolchain and GitHub identity

- Standardize compatible JavaScript repositories on Node.js **24.22.3** and pnpm **12.21.0**, pinned per repository. Run project commands with the repository pin, for example `fnm exec --using=24.22.3 -- corepack pnpm <command>`. Do not change global Node or pnpm defaults.
- Python is pinned to 3.13; use the repository's `uv.lock` and documented frozen `uv sync` command. Do not recreate the already-repaired API environment as part of routine migration checks.
- Use `gh-unduguvero` for every authenticated GitHub CLI operation. Do not use plain `gh`, switch accounts, store tokens in files or disrupt Mianni/Naneware GitHub accounts. Git remotes use `git@github-unduguvero:unduguvero/<repo>.git` and the dedicated SSH identity.
- Use a scoped feature branch and reviewable PR for tracked changes. Never reset/clean user work, rewrite history, force-push, merge, publish or deploy without explicit authorization.
- Managed in-repository worktrees are allowed only under `.worktrees/<slug>` after a committed tracked ignore rule is present. Verify repository identity, clean state, and the exact reviewed base before creating one; use Git's worktree commands and never remove or prune unknown worktrees. Do not create worktrees inside the product workspace parent.

## Local data and verification

- The parent `_local` symlink points to `~/.local/share/unduguvero/shared`. Preserve `uvse-api/_local`, `uvse-mobile/_local`, `_references`, migration backups, private fixtures and historical evidence. Read private configs only as needed; report filenames and sanitized findings, never secret values.
- The reusable E2E PostgreSQL database is the existing `uvse_e2e` fixture on loopback port 5546 and its persistent Docker volume. Verify it read-only. Never reset, recreate, reseed, migrate, truncate or remove it. Run mutations only against an explicitly guarded disposable test database.
- Preserve existing workspace Make targets and safety guards. `workspace-fetch` fetches refs only. `verify-api-pg` requires the exact loopback disposable database and explicit confirmation. `verify-all-safe` is sequential and must not trigger providers, database writes, native builds, merges or deployments.
- Run checks in the owning repository with its pinned toolchain. Use Code Review Graph for discovery and impact, then verify findings in source. Do not index secrets, generated private data or retired repositories.
- On documentation changes, update the status snapshot, feature matrix, roadmap and master implementation prompt consistently. Date new evidence, cite exact repository SHAs, distinguish local automated tests from live provider/production/device acceptance, and preserve the production **NO-GO** decision until owner-approved evidence closes every gate.
- Maintain `uvse/docs/status/readiness-evidence-2026-11-25.json` as the structured readiness ledger and use the root `make readiness-report` command to render it. Assign owning repositories to each gate; keep implementation and acceptance status separate; retain pending, blocked, deferred and unverified states, exact evidence dates/SHAs and skipped-test notes.
- A valid readiness report only confirms that the ledger rendered. Do not treat source presence, test reports, workspace migration checks, debug builds or screenshots as product or production acceptance. Keep migration and read-only `uvse_e2e` evidence outside product gates; keep Web parity deferred and KYC optional during activation.
- For any future GO, require a shared release ID, SHA-256 artifact digest(s), and exact full SHAs for every gate's owner repositories; owner and independent-review records must name distinct people and bind to that same release ID. Evidence and approval dates must be no later than the ledger's `as_of`.

## Canonical workspace configuration

The sibling `unduguvero-workspace` repository is the sole canonical authority
for parent configuration, restoration, bootstrap, repository audits,
synchronization, graph management and workspace governance. Its `root-files/`
tree and `config/root-files-manifest.json` define the approved parent files.
`uvse` remains authoritative for product documentation, implementation planning
and readiness evidence. Inspect local files before synchronization and never
initialize a Git repository at the product workspace parent.
