# Concurrent Development

Run `make workspace-isolation-check` before device, Docker or service work. It
checks the dedicated GitHub identity, canonical fetch and push remotes, effective
author identity and checkout roots for all eight repositories. It also verifies
the shared `_local` link, renders the two API Compose files without starting
services, checks Docker project/container/volume metadata, compares each graph
registration and indexed SHA with the repository's current HEAD, and inventories
the existing ADB server and Gradle daemons.

Configured ports are derived from Compose, the parent Makefile's guarded API
settings, the Android helper and explicit package scripts. The listener report
shows configured occupied ports and non-ephemeral unallocated listeners; it does
not infer ownership from a port number. The E2E listener is considered protected
only when its expected Compose container and volume match. Missing tools or
unavailable metadata are reported as `UNKNOWN`.

The check does not start or stop Compose services, contact a database, start a
stopped ADB server, print device serials, terminate processes, or remove Docker
resources. Resolve reported conflicts with the owning service before starting
another process on that port.

The E2E database `uvse_e2e` on loopback port 5546 is preserved read-only.
Destructive integration mutations are allowed only against the explicitly
confirmed disposable `uvse_foundation_test` database on port 32768.

## Repository-local Git worktrees

Before creating a worktree under a repository, fetch the intended base branch
and verify that its tracked root `.gitignore` contains the root-anchored rule
`/.worktrees/`. A generic `.worktrees` entry or a nested ignore file does not
satisfy this guard. Confirm the effective rule with
`git check-ignore --no-index -v .worktrees/guard-probe` before adding a managed
worktree there.

If the rule or tracked root `.gitignore` is missing, keep the bootstrap change
narrow: work from a temporary external Git worktree, add the rule while
preserving existing ignores, and submit a maintenance PR to the affected base
branch. After review and merge, fetch that base, verify the tracked file and
guard again, then remove the temporary worktree only after confirming it is
clean. Never disable the guard or use an unignored in-repository path as a
workaround.
