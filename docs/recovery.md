# Workspace Recovery

Check first:

```bash
scripts/restore-root-config.sh --check
```

Apply missing allowlisted files only:

```bash
scripts/restore-root-config.sh --apply
```

Conflicting files are left unchanged and the apply operation stops before writes.
The restorer also rejects symlinked paths, nested Git repositories and unsafe
manifest paths; it never traverses a product checkout.
