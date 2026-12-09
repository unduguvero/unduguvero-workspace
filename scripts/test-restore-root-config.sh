#!/usr/bin/env bash
set -Eeuo pipefail
tmp="$(mktemp -d)"
trap 'rm -rf -- "$tmp"' EXIT
management_repo="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd -P)"

test_missing() {
  local root="$tmp/missing"; mkdir -p "$root"
  if "$management_repo/scripts/restore-root-config.sh" --check --workspace-root "$root" >/dev/null 2>&1; then return 1; fi
  "$management_repo/scripts/restore-root-config.sh" --apply --workspace-root "$root" >/dev/null
  cmp -s "$management_repo/root-files/AGENTS.md" "$root/AGENTS.md"
  grep -Fxq '/.worktrees/' "$root/.gitignore"
}

test_identical() {
  local root="$tmp/identical"; mkdir -p "$root"
  "$management_repo/scripts/restore-root-config.sh" --apply --workspace-root "$root" >/dev/null
  "$management_repo/scripts/restore-root-config.sh" --check --workspace-root "$root" >/dev/null
}

test_conflict_atomic() {
  local root="$tmp/conflict"; mkdir -p "$root"
  printf 'private local content\n' >"$root/AGENTS.md"
  if "$management_repo/scripts/restore-root-config.sh" --apply --workspace-root "$root" >/dev/null 2>&1; then return 1; fi
  grep -Fxq 'private local content' "$root/AGENTS.md"
  [[ ! -e "$root/Makefile" ]]
}

test_symlinks() {
  local root="$tmp/symlink"; mkdir -p "$root" "$tmp/external"
  ln -s "$tmp/external" "$root/Makefile"
  if "$management_repo/scripts/restore-root-config.sh" --apply --workspace-root "$root" >/dev/null 2>&1; then return 1; fi
  [[ -L "$root/Makefile" ]]
}

test_nested_git() {
  local root="$tmp/nested"
  local repo
  for repo in uvse uvse-api uvse-web uvse-mobile uvse-nativekit uvse-surfacekit uvse-design-tokens uvse-site; do
    mkdir -p "$root/$repo/.git"
  done
  "$management_repo/scripts/restore-root-config.sh" --apply --workspace-root "$root" >/dev/null
  [[ -f "$root/AGENTS.md" ]]
  for repo in uvse uvse-api uvse-web uvse-mobile uvse-nativekit uvse-surfacekit uvse-design-tokens uvse-site; do
    [[ -z "$(find "$root/$repo" -type f -print -quit)" ]]
  done
}

test_manifest_cannot_write_into_nested_git_checkout() {
  local fixture="$tmp/management-fixture" root="$tmp/nested-destination" manifest="$tmp/nested-destination.json"
  mkdir -p "$fixture/scripts" "$fixture/root-files/uvse" "$root/uvse/.git"
  cp -p "$management_repo/scripts/restore-root-config.sh" "$fixture/scripts/restore-root-config.sh"
  printf 'canonical fixture\n' >"$fixture/root-files/uvse/README.md"
  printf '{"files":["uvse/README.md"]}\n' >"$manifest"
  if "$fixture/scripts/restore-root-config.sh" --apply --workspace-root "$root" --manifest "$manifest" >/dev/null 2>&1; then
    return 1
  fi
  [[ ! -e "$root/uvse/README.md" ]]
}

test_parent_git() {
  local root="$tmp/parent"; mkdir -p "$root/.git"
  if "$management_repo/scripts/restore-root-config.sh" --check --workspace-root "$root" >/dev/null 2>&1; then return 1; fi
}

test_inside_git_checkout() {
  local repository="$tmp/enclosing-repo" root="$tmp/enclosing-repo/workspace"
  mkdir -p "$root"
  git -C "$repository" init -q
  if "$management_repo/scripts/restore-root-config.sh" --apply --workspace-root "$root" >/dev/null 2>&1; then return 1; fi
  [[ ! -e "$root/AGENTS.md" ]]
}

test_malformed() {
  local manifest="$tmp/malformed.json"
  printf '{malformed\n' >"$manifest"
  if "$management_repo/scripts/restore-root-config.sh" --check --workspace-root "$tmp" --manifest "$manifest" >/dev/null 2>&1; then
    return 1
  fi
}

test_unsafe_manifest() {
  local manifest="$tmp/unsafe.json"
  printf '{"files":["../private.env"]}\n' >"$manifest"
  if "$management_repo/scripts/restore-root-config.sh" --apply --workspace-root "$tmp" --manifest "$manifest" >/dev/null 2>&1; then
    return 1
  fi
  [[ ! -e "$tmp/private.env" ]]
}

test_missing
grep -Fq '.gitignore:' <<<"$(git -C "$management_repo" check-ignore -v --no-index -- .worktrees/worktree-policy-test)"
test_identical
test_conflict_atomic
test_symlinks
test_nested_git
test_manifest_cannot_write_into_nested_git_checkout
test_parent_git
test_inside_git_checkout
test_malformed
test_unsafe_manifest
echo "Restore-root-config tests: PASS"
