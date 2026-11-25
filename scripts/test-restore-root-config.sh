#!/usr/bin/env bash
set -Eeuo pipefail
tmp="$(mktemp -d)"
trap 'rm -rf -- "$tmp"' EXIT
repo="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd -P)"

test_missing() {
  local root="$tmp/missing"; mkdir -p "$root"
  if "$repo/scripts/restore-root-config.sh" --check --workspace-root "$root" >/dev/null 2>&1; then return 1; fi
  "$repo/scripts/restore-root-config.sh" --apply --workspace-root "$root" >/dev/null
  cmp -s "$repo/root-files/AGENTS.md" "$root/AGENTS.md"
}

test_identical() {
  local root="$tmp/identical"; mkdir -p "$root"
  "$repo/scripts/restore-root-config.sh" --apply --workspace-root "$root" >/dev/null
  "$repo/scripts/restore-root-config.sh" --check --workspace-root "$root" >/dev/null
}

test_conflict_atomic() {
  local root="$tmp/conflict"; mkdir -p "$root"
  printf 'private local content\n' >"$root/AGENTS.md"
  if "$repo/scripts/restore-root-config.sh" --apply --workspace-root "$root" >/dev/null 2>&1; then return 1; fi
  grep -Fxq 'private local content' "$root/AGENTS.md"
  [[ ! -e "$root/Makefile" ]]
}

test_symlinks() {
  local root="$tmp/symlink"; mkdir -p "$root" "$tmp/external"
  ln -s "$tmp/external" "$root/Makefile"
  if "$repo/scripts/restore-root-config.sh" --apply --workspace-root "$root" >/dev/null 2>&1; then return 1; fi
  [[ -L "$root/Makefile" ]]
}

test_nested_git() {
  local root="$tmp/nested"; mkdir -p "$root/uvse/.git"
  "$repo/scripts/restore-root-config.sh" --apply --workspace-root "$root" >/dev/null
  [[ -f "$root/AGENTS.md" ]]
  [[ ! -e "$root/uvse/AGENTS.md" ]]
}

test_parent_git() {
  local root="$tmp/parent"; mkdir -p "$root/.git"
  if "$repo/scripts/restore-root-config.sh" --check --workspace-root "$root" >/dev/null 2>&1; then return 1; fi
}

test_malformed() {
  local saved="$repo/config/root-files-manifest.json"
  local backup="$tmp/root-files-manifest.json"
  cp "$saved" "$backup"
  printf '{malformed\n' >"$saved"
  if "$repo/scripts/restore-root-config.sh" --check --workspace-root "$tmp" >/dev/null 2>&1; then
    cp "$backup" "$saved"
    return 1
  fi
  cp "$backup" "$saved"
}

test_missing
test_identical
test_conflict_atomic
test_symlinks
test_nested_git
test_parent_git
test_malformed
echo "Restore-root-config tests: PASS"
