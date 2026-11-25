# Workspace tooling ownership

`unduguvero-workspace` is the sole canonical authority for parent-workspace
configuration, development orchestration, bootstrap and repository governance.
The source is `root-files/`, with `config/root-files-manifest.json` as the one
allowlist used by parity checks and guarded restoration.

## Management-owned files

- Parent `AGENTS.md`, `Makefile`, VS Code workspace, README, `.gitignore`,
  `.editorconfig` and the ten shareable root skills.
- Workspace config auditor and its tests.
- Safe root restoration, bootstrap, repository audit, main synchronization and
  isolation scripts.
- Sanitized Android helper and graph management commands in the canonical
  parent Makefile.

The parent Makefile delegates product documentation and readiness commands to
UVSE. Its graph and workspace commands are sourced from this repository's
canonical root Makefile; the product workspace continues to contain its seven
independent folders.

## UVSE-owned files

UVSE keeps `check_docs.py`, `test_check_docs.py`, `readiness_report.py`,
`test_readiness_report.py`, the structured readiness ledger, production audits,
feature/role matrices, architecture and domain requirements, implementation
roadmaps, migration records and product/release acceptance evidence.

`make docs-check` and `make readiness-report` continue to run those UVSE-owned
tools. The readiness ledger remains the single source of product readiness;
workspace migration evidence does not close product gates or change NO-GO.

## Canonical update procedure

1. Change an approved file under `root-files/` and update its tests as needed.
2. Keep the root-files manifest as the sole restoration/parity allowlist.
3. Inspect local parent changes before synchronizing; never overwrite conflicts.
4. Run workspace management tests and parent parity/stale-reference checks.
5. Change UVSE product documentation or evidence only when its own responsibility
   requires it. Historical migration evidence is not rewritten.
