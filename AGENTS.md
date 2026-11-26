# Workspace management repository

This repository is the canonical owner of Undugu Vero parent-workspace
configuration, orchestration, restoration, bootstrap, repository audit,
synchronization and workspace governance.

- The product workspace is the sibling `../unduguvero` directory. It is not a
  Git repository and contains seven independent product repositories. Never
  initialize Git at that parent or combine the product repositories.
- `root-files/` and `config/root-files-manifest.json` are the sole canonical
  source and allowlist for approved parent configuration. Inspect local files
  before any synchronization; restore only missing allowlisted files.
- UVSE owns product documentation, planning, readiness renderers, structured
  readiness evidence, production audits and release acceptance evidence. Do
  not move or duplicate them here.
- Preserve the dedicated `gh-unduguvero` identity, canonical SSH remotes,
  repository author identity, Node/pnpm and Python pins, database protections,
  and the production `NO-GO` policy.
- Keep audit output sanitized and private. Treat missing remote evidence as
  `UNKNOWN` or `SKIPPED`, never as a pass.
- Make synchronization check-only by default. Never reset, stash, clean,
  force-push, delete branches, merge feature work, deploy, or run provider,
  device, database-mutation or destructive Docker actions implicitly.
- Keep bootstrap opt-in. It must not replace existing repositories, local
  changes, private configuration, or databases.
- Run `make test` for management changes and the relevant parent-workspace
  parity, stale-reference and readiness checks. Report commands and outcomes
  precisely; successful readiness rendering is not production acceptance.
