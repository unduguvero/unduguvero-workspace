# Command Reference

- `make test` — workspace shell and Python tests.
- `make restore-check` — canonical root parity check.
- `make restore-apply` — guarded restore of missing allowlisted files.
- `make workspace-audit-offline` — local eight-repository audit plus configuration,
  stale-reference, toolchain, isolation, documentation and readiness checks; no
  network calls.
- `make workspace-audit-fetch` — fetch refs only, then query live repository
  metadata, PRs, branch governance, commit checks and workflows using
  `gh-unduguvero`. Text and JSON reports are stored privately under
  `~/.local/state/unduguvero`; unavailable evidence remains `UNKNOWN`. Governance
  summaries separate evidence collection (`evidence_status`) from policy
  compliance (`compliance_status`); an empty required-check set, missing active
  workflow run or empty workflow job list cannot pass compliance.
  Check runs, workflow inventories/runs and jobs are paginated; a partial,
  inconsistent or malformed collection remains `UNKNOWN`, never a pass.
- `make workspace-isolation-check` — read-only identity, path, Compose, Docker,
  port, graph, ADB and Gradle inventory. It derives allocations from current
  configuration, protects the E2E database/volume, and does not start or stop
  services or processes. Unallocated listeners are shown without guessing
  their owners. Pass `--offline` when running the script directly to skip the
  GitHub identity query.
- `make workspace-sync-check` — preflight safe main synchronization.
- Parent `make docs-check` and `make readiness-report` remain delegated to UVSE's
  documentation checker and readiness renderer; their source, tests and
  readiness evidence stay in the UVSE repository.
