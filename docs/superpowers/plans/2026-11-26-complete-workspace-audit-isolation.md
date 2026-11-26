# Complete Workspace Audit and Isolation Plan

> **For agentic workers:** Use superpowers:executing-plans task-by-task; each task uses test-driven development.

**Goal:** Complete the workspace audit and isolation checks and close out the UVSE ownership transition without changing product behavior or readiness status.

**Architecture:** Keep authenticated GitHub queries in the existing `gh-unduguvero`-based audit script. Add small dependency-free Python helpers for parsing GitHub and Compose JSON so behavior can be tested with fixtures. Keep workspace ownership and readiness evidence in their current repositories.

**Tech Stack:** Bash, Python standard library, GitHub CLI wrapper `gh-unduguvero`, Docker Compose read-only config, Code Review Graph CLI.

**Spec:** `prompt.md` in the management checkout, especially Phases 8, 12, 14, 15 and 16, plus the user's request to complete the reported issues in `uvse` and `unduguvero-workspace`.

## Global Constraints

- Keep eight Git repositories independent; the product-workspace parent is not a Git repository and the management checkout is its sibling.
- Use `gh-unduguvero` for authenticated GitHub requests; unavailable evidence is `UNKNOWN` or `SKIPPED`, never a pass.
- `--offline` must not access the network; `--fetch` may update tracking refs only and must not switch branches or edit tracked files.
- Keep reports under `~/.local/state/unduguvero` with mode `0600`; do not record credentials, environment values, record contents or secret-bearing command output.
- Inspect Docker Compose configuration without starting or stopping services. Preserve `uvse_e2e`, its port 5546 and its original volume; never query or mutate its records.
- Do not install packages, change global toolchain settings, kill processes, clean Docker resources, or deploy. Publish only after explicit user authorization; do not change product acceptance.
- UVSE remains the owner of readiness reports and evidence; keep production status `NO-GO`.

## Review Focus

- GitHub API denial, missing endpoint or empty result must not become a pass: fixture tests for unknown, empty and successful governance responses.
- A workflow run from an earlier SHA must not count as exact-main verification: fixture test with mixed head SHAs and per-run job results.
- Compose may render passwords and environment values: fixture test proves summaries expose only project, database, port, service and volume identifiers.
- A configured port may be occupied by the preserved E2E database: fixture test distinguishes protected 5546 from unallocated or conflicting listeners.
- An incomplete workspace or missing graph/device/Docker tool must be reported without starting or stopping anything: fixture tests for missing resources and unavailable tools.

---

### Task 1: Complete repository governance audit

**Files:**
- Modify: `scripts/unduguvero-repo-audit.sh`
- Create: `scripts/audit_helpers.py`
- Modify: `tests/test_workspace_operations.py`
- Create: `tests/test_audit_helpers.py`
- Modify: `.github/workflows/root-config-ci.yml`

**Interfaces:**
- `audit_helpers.py` consumes JSON objects returned by GitHub APIs and emits sanitized summaries for repository metadata, pull requests, required checks, rulesets, exact-SHA workflow runs and jobs.
- The shell audit invokes only `gh-unduguvero`, records query outcomes, and includes summaries in both text and JSON reports.

- [x] Add fixture tests for owner/default branch, open and merged PR metadata, required checks, unavailable protection/ruleset APIs, exact-main workflow filtering and job outcomes.
- [x] Run focused tests; management suite now exercises missing, failed and successful summary behavior.
- [x] Implement the helper and shell integration; offline tests verify no GitHub CLI invocation.
- [x] Verify live mode records all eight repositories, live `main` SHAs, PR/check/workflow/ruleset results, and `UNKNOWN` for inaccessible endpoints.
- [x] Run the management suite and verify text/JSON report permissions are `0600`.

### Task 2: Complete workspace isolation checks

**Files:**
- Modify: `scripts/workspace-isolation-check.sh`
- Create: `scripts/isolation_helpers.py`
- Create: `tests/test_workspace_isolation.py`
- Modify: `.github/workflows/root-config-ci.yml`
- Modify: `docs/concurrent-development.md`, `docs/local-services.md`, `docs/command-reference.md`

**Interfaces:**
- `isolation_helpers.py` summarizes Docker Compose JSON without environment values, derives configured ports from actual service and Android helper configuration, and classifies occupied, protected and unallocated ports.
- The shell check validates repository identity/paths, Compose project/database/volume configuration, shared local storage, graph registration/index SHAs and Android/Gradle resource state without mutating those resources.

- [x] Add fixture tests for Compose project/database/volume/port extraction, secret redaction, protected E2E resources and unallocated listeners.
- [x] Run focused tests for dynamic port derivation, protected resources and unavailable tools.
- [x] Implement read-only discovery for Compose, ports, graph, `_local`, ADB and Gradle; report unavailable tools as `UNKNOWN`.
- [x] Run against the current workspace and verify the existing E2E volume is reported intact without database access.
- [x] Run the management suite and configuration checks.

### Task 3: Reconcile UVSE ownership evidence

**Files:**
- Review and preserve existing changes in `uvse/AGENTS.md`, `uvse/README.md`, `uvse/docs/FILE_MANIFEST.json`, `uvse/docs/workspace/local-orchestration-and-agents.md`, and `uvse/docs/workspace/workspace-management-ownership-2026-11-26.md`.
- Modify UVSE documentation only where the completed audit/isolation interfaces require an ownership or command-reference correction.

- [x] Confirm removed workspace-management implementations are adopted in the sibling management repository and their replacement tests pass.
- [x] Confirm `check_docs.py`, readiness renderer/tests, structured evidence and historical migration reports remain in UVSE.
- [x] Run UVSE `make docs-check`, `make readiness-report`, and parent workspace parity/stale checks; preserve `NO-GO`.

### Task 4: Final verification and handoff

**Files:**
- Update: `docs/ownership-transition.md` and `docs/command-reference.md` with verified command behavior and limitations.
- Preserve: the existing UVSE ownership-transition report and historical evidence.

- [x] Run the complete management suite, root-config CI validations, all requested parent workspace targets, and `git diff --check` in both repositories.
- [x] Generate fresh text and JSON audits with private permissions and report every failed, unknown or skipped assertion.
- [x] Record current branch, commit and PR state; after user authorization, update the management PR and open the UVSE companion PR without merging.
