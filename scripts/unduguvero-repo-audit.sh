#!/usr/bin/env bash
set -uo pipefail
umask 077

repo_root="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd -P)"
workspace_root="${UNDUGUVERO_WORKSPACE_ROOT:-/home/mianni/Projects/unduguvero}"
state_dir="${UNDUGUVERO_STATE_DIR:-$HOME/.local/state/unduguvero}"
mode=offline
format=text
while (($#)); do
  case "$1" in
    --offline) mode=offline; shift ;;
    --fetch) mode=fetch; shift ;;
    --format) (($# >= 2)) || exit 2; format="$2"; shift 2 ;;
    --workspace-root) (($# >= 2)) || exit 2; workspace_root="$2"; shift 2 ;;
    *) echo "Usage: scripts/unduguvero-repo-audit.sh [--offline|--fetch] [--format text|json] [--workspace-root PATH]" >&2; exit 2 ;;
  esac
done

export GIT_PAGER=cat GH_PAGER=cat PAGER=cat GIT_TERMINAL_PROMPT=0 GH_PROMPT_DISABLED=1
mkdir -p "$state_dir"
stamp="$(date -u +%Y%m%dT%H%M%SZ)"
txt="$state_dir/repository-audit-$stamp.txt"
json="$state_dir/repository-audit-$stamp.json"
passed=0; failed=0; unknown=0

exec 3>&1
audit() {
  local name="$1"; shift
  if "$@"; then passed=$((passed+1)); return 0; else rc=$?; failed=$((failed+1)); printf '[FAILED] %s (exit %s)\n' "$name" "$rc" >&2; return 0; fi
}

mapfile -t repos < <(python3 - "$repo_root/config/repositories.json" <<'PY'
import json,sys
print(*json.load(open(sys.argv[1]))["repositories"], sep="\n")
PY
)

{
  echo "Undugu Vero repository audit"
  echo "timestamp=$stamp"
  echo "mode=$mode"
  echo "workspace_root=$workspace_root"
  echo
  for repo in "${repos[@]}"; do
    path="$workspace_root/$repo"
    [[ "$repo" == unduguvero-workspace ]] && path="$repo_root"
    echo "== $repo == "
    if [[ ! -d "$path/.git" && ! -f "$path/.git" ]]; then
      echo "[FAILED] checkout missing"
      failed=$((failed+1))
      continue
    fi
    echo "root=$path"
    echo "branch=$(git -C "$path" branch --show-current 2>/dev/null || echo UNKNOWN)"
    echo "head=$(git -C "$path" rev-parse HEAD 2>/dev/null || echo UNKNOWN)"
    echo "author=$(git -C "$path" config user.name 2>/dev/null || echo UNKNOWN) <$(git -C "$path" config user.email 2>/dev/null || echo UNKNOWN)>"
    fetch="$(git -C "$path" remote get-url origin 2>/dev/null || echo UNKNOWN)"
    push="$(git -C "$path" remote get-url --push origin 2>/dev/null || echo UNKNOWN)"
    echo "fetch_remote=$fetch"
    echo "push_remote=$push"
    echo "origin_main=$(git -C "$path" rev-parse refs/remotes/origin/main 2>/dev/null || echo UNKNOWN)"
    if [[ "$mode" == fetch ]]; then
      if git -C "$path" fetch origin >/dev/null 2>&1; then
        echo "[PASSED] fetch"
        passed=$((passed+1))
      else
        echo "[FAILED] fetch"
        failed=$((failed+1))
      fi
    else
      echo "[SKIPPED] fetch (offline mode)"
    fi
    git -C "$path" status --porcelain=v1 --untracked-files=all 2>/dev/null | sed 's/^/[TREE] /'
    if git -C "$path" status --porcelain=v1 --untracked-files=all 2>/dev/null | grep -q .; then
      echo "[FAILED] working tree must be clean for audit"
      failed=$((failed+1))
    else
      echo "[PASSED] working tree clean"
      passed=$((passed+1))
    fi
    echo "branches:"
    git -C "$path" branch --format='%(refname:short)' 2>/dev/null | sed 's/^/  /'
    echo "remote_branches:"
    git -C "$path" branch -r --format='%(refname:short)' 2>/dev/null | sed 's/^/  /'
    echo "recent_commits:"
    git -C "$path" log -5 --pretty='format:  %h %ad %s' --date=iso-strict 2>/dev/null
    echo
    if command -v gh-unduguvero >/dev/null; then
      account="$(gh-unduguvero api user --jq .login 2>/dev/null || echo UNKNOWN)"
      echo "[INFO] github_account=$account"
      echo "[UNKNOWN] live GitHub API, workflow runs and branch protection require an explicit authenticated live check"
      unknown=$((unknown+1))
    else
      echo "[SKIPPED] gh-unduguvero unavailable"
    fi
    echo
  done
  echo "summary passed=$passed failed=$failed unknown=$unknown"
} | tee "$txt" >/dev/null

python3 - "$txt" "$json" "${passed}" "${failed}" "${unknown}" <<'PY'
import json,sys
text=open(sys.argv[1],encoding="utf-8").read()
out={"format":"unduguvero-repository-audit-v1","passed":int(sys.argv[3]),"failed":int(sys.argv[4]),"unknown":int(sys.argv[5]),"text_report":text}
open(sys.argv[2],"w",encoding="utf-8").write(json.dumps(out,indent=2)+"\n")
PY
chmod 600 "$txt" "$json"
if [[ "$format" == json ]]; then
  cat "$json"
else
  cat "$txt"
fi
exit "$(( failed > 0 ? 1 : 0 ))"
