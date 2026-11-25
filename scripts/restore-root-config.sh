#!/usr/bin/env bash
set -Eeuo pipefail

repo_root="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd -P)"
requested_root="${UNDUGUVERO_WORKSPACE_ROOT:-/home/mianni/Projects/unduguvero}"
mode=--check

while (($#)); do
  case "$1" in
    --check|--apply) mode="$1"; shift ;;
    --workspace-root)
      (($# >= 2)) || { echo "Missing value for --workspace-root" >&2; exit 2; }
      requested_root="$2"; shift 2 ;;
    *) echo "Usage: scripts/restore-root-config.sh [--check|--apply] [--workspace-root PATH]" >&2; exit 2 ;;
  esac
done

export GIT_PAGER=cat PAGER=cat GH_PAGER=cat GIT_TERMINAL_PROMPT=0
[[ -d "$requested_root" ]] || { echo "Workspace root does not exist: $requested_root" >&2; exit 1; }
root_lexical="$(realpath -m -s -- "$requested_root")"
workspace_root="$(realpath -e -- "$requested_root")"
[[ "$root_lexical" == "$workspace_root" ]] || { echo "Workspace root contains a symlink; refusing it." >&2; exit 1; }
[[ ! -e "$workspace_root/.git" && ! -L "$workspace_root/.git" ]] || { echo "Workspace root is a Git checkout; refusing product-root writes." >&2; exit 1; }

manifest="$repo_root/config/root-files-manifest.json"
python3 -m json.tool "$manifest" >/dev/null || exit 1
mapfile -t files < <(python3 - "$manifest" <<'PY'
import json, sys
print(*json.load(open(sys.argv[1]))["files"], sep="\n")
PY
) || exit 1

failed=0
pending=()

safe_relative() {
  local rel="$1" component
  [[ -n "$rel" && "$rel" != /* ]] || return 1
  IFS=/ read -r -a components <<<"$rel"
  for component in "${components[@]}"; do
    [[ -n "$component" && "$component" != "." && "$component" != ".." ]] || return 1
  done
}

validate_destination() {
  local rel="$1" current="$workspace_root" index final_index
  local -a components
  IFS=/ read -r -a components <<<"$rel"
  final_index=$((${#components[@]} - 1))
  for index in "${!components[@]}"; do
    current="$current/${components[$index]}"
    [[ ! -L "$current" ]] || { echo "Symlink in destination path: $rel" >&2; return 1; }
    [[ ! -e "$current" ]] && continue
    if ((index == final_index)); then
      [[ -f "$current" ]] || { echo "Destination is not a regular file: $rel" >&2; return 1; }
    else
      [[ -d "$current" ]] || { echo "Destination parent is unsafe: $rel" >&2; return 1; }
    fi
  done
}

for rel in "${files[@]}"; do
  if ! safe_relative "$rel"; then
    echo "Unsafe path in root manifest: $rel" >&2
    failed=1
    continue
  fi
  source="$repo_root/root-files/$rel"
  destination="$workspace_root/$rel"
  if [[ ! -f "$source" || -L "$source" ]] || [[ "$(realpath -e -- "$source")" != "$source" ]]; then
    echo "Missing or unsafe allowlisted source: $rel" >&2
    failed=1
    continue
  fi
  if ! validate_destination "$rel"; then
    failed=1
    continue
  fi
  if [[ -e "$destination" || -L "$destination" ]]; then
    if [[ -f "$destination" && ! -L "$destination" ]] && cmp -s -- "$source" "$destination"; then
      printf '[OK] %s\n' "$rel"
    else
      printf '[CONFLICT] %s (existing file left unchanged)\n' "$rel" >&2
      failed=1
    fi
  elif [[ "$mode" == --check ]]; then
    printf '[MISSING] %s\n' "$rel"
    failed=1
  else
    printf '[MISSING] %s\n' "$rel"
    pending+=("$rel")
  fi
done

if [[ "$mode" == --check ]]; then
  ((failed == 0)) || { echo "Root configuration differs or contains unsafe paths; inspect before applying." >&2; exit 1; }
  exit 0
fi
((failed == 0)) || { echo "No files were written. Review conflicts and unsafe paths before retrying." >&2; exit 1; }

for rel in "${pending[@]}"; do
  destination="$workspace_root/$rel"
  mkdir -p -- "$(dirname -- "$destination")"
  validate_destination "$rel"
  source="$repo_root/root-files/$rel"
  tmp="$(mktemp --tmpdir="$(dirname -- "$destination")" ".restore-root-config.XXXXXXXX")"
  cp -p -- "$source" "$tmp"
  cmp -s -- "$source" "$tmp" || { rm -f -- "$tmp"; echo "Source changed while preparing restore: $rel" >&2; exit 1; }
  if ln -- "$tmp" "$destination" 2>/dev/null; then
    rm -f -- "$tmp"
    printf '[APPLIED] %s\n' "$rel"
  else
    rm -f -- "$tmp"
    echo "Destination changed during restore; refusing to overwrite: $rel" >&2
    exit 1
  fi
done
