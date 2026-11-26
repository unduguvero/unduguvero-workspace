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

The repository audit records sanitized local and live GitHub governance data,
including exact-main workflow jobs. The isolation check reads Compose and
Docker metadata, configuration-derived port allocations, graph registrations
and indexed SHAs, shared local storage, and existing Android/Gradle resource
state. Both tools report unavailable evidence as `UNKNOWN` and avoid changing
product services or repository branches.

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

## Verification

Run `make test` from this management checkout. From the product workspace root,
verify `auth-check`, `workspace-doctor`, `workspace-config-check`,
`workspace-stale-check`, `workspace-restore-check`, `workspace-isolation-check`,
`graph-check`, `docs-check` and `readiness-report`. Rendering readiness is not
production acceptance.

### Verification snapshot before PR publication (UTC 25 November 2026, 23:53)

The management suite passed 44 Python tests plus shell syntax, Python compile
and restoration checks. Parent authentication, doctor, status, configuration,
stale-reference, restoration, graph, documentation and readiness targets
passed. Root configuration parity matched 16 files; stale scanning covered 83
active configuration files. Documentation checks passed 43 tests and 33 local
Markdown link scans. The isolation check passed 51 checks and confirmed the
preserved `uvse_e2e` container/volume through Docker metadata only.

The readiness renderer remains **NO-GO** with 16 product gates open. Online
audit output is stored with mode `0600` under `~/.local/state/unduguvero`
(UTC stamp `20261125T235320Z`): 82 passed, 3 failed and 20 unknown. Failures
are the two intentionally dirty implementation worktrees and the management
repository's GitHub default branch still being the feature branch; unknown
results include unavailable branch-governance/combined-check evidence, three
missing exact-main workflow results and the missing local management `main`.
These are reported as unresolved, not successful.
The read-only sync preflight blocked the dirty feature branches without
changing them. The four unallocated listeners (53, 631, 5432, 6379) were left
untouched. At this snapshot, the local implementation changes had not yet been
published; the statements above about dirty worktrees and absent UVSE PR are
historical and are superseded by the publication follow-up below.

### Publication follow-up (26 November 2026)

- Management implementation commit: `a6fcb408c02ee2c9451b663a7ea131852ca52ed8`.
  [PR #1](https://github.com/unduguvero/unduguvero-workspace/pull/1) is open
  against `main`; its `validate` check passed for that commit.
- UVSE ownership commit: `da23969411fe49de047ec24b35ea1c6ab27c89c8`.
  [PR #5](https://github.com/unduguvero/uvse/pull/5) is open against `main`;
  GitHub reported no hosted checks when inspected. Local documentation checks
  passed.
- Both branches were pushed without force and are tracking their remotes. No
  PR was merged. The management repository's default-branch setting remains
  `feature/workspace-management-repository`; it was left unchanged as a
  separate remote configuration decision.
