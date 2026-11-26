# Undugu Vero Workspace Management

Canonical configuration and governance for the sibling `unduguvero` product
workspace. Set `WORKSPACE_ROOT` when the product workspace is not at `../unduguvero`.
This repository manages independent checkouts; it is not a monorepo.

## Safe commands

```bash
make test
make restore-check
make workspace-audit-offline
make workspace-isolation-check
make workspace-sync-check
```

Restoration is read-only by default. `make restore-apply` writes only missing
allowlisted files and refuses conflicts or unsafe paths.

All authenticated GitHub operations use `gh-unduguvero` and
`git@github-unduguvero:unduguvero/<repository>.git`.
