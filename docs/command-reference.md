# Command Reference

- `make test` — workspace shell and Python tests.
- `make restore-check` — canonical root parity check.
- `make restore-apply` — guarded restore of missing allowlisted files.
- `make workspace-audit-offline` — local repository audit.
- `make workspace-audit-fetch` — fetch tracking refs, then audit.
- `make workspace-isolation-check` — identity, remote and resource conflict report.
- `make workspace-sync-check` — preflight safe main synchronization.
- Parent `make docs-check` and `make readiness-report` remain delegated to UVSE's
  documentation checker and readiness renderer; their source, tests and
  readiness evidence stay in the UVSE repository.
