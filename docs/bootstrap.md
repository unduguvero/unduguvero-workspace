# Bootstrap

Run `scripts/bootstrap-workspace.sh --workspace-root /controlled/path` for a
read-only report. Add `--apply` only to opt into cloning missing approved
repositories and restoring missing approved root files.

Existing checkouts, local changes and databases are never reset or recreated.

Bootstrap checks the dedicated GitHub account, canonical remotes and workspace
root before it applies changes. In `--apply` mode, it preflights and restores
only missing approved root files, verifies canonical parity, then clones only
missing repositories. A failed identity, root, remote or root-file conflict
stops before any clone. It does not install global packages, change global
toolchain settings, or start services.

Keep private configuration in its existing private locations. Do not copy
`.env` files, provider credentials, signing keys, device-specific settings,
screenshots or build artifacts into this repository or `root-files/`. The
workspace `_local` link continues to point at the existing shared local storage.
