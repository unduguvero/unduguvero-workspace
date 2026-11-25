#!/usr/bin/env bash
set -uo pipefail
umask 077

repo_root="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd -P)"
workspace_root="${UNDUGUVERO_WORKSPACE_ROOT:-$(dirname -- "$repo_root")/unduguvero}"
state_dir="${UNDUGUVERO_STATE_DIR:-$HOME/.local/state/unduguvero}"
mode=offline
format=text
repositories_manifest="$repo_root/config/repositories.json"
while (($#)); do
  case "$1" in
    --offline) mode=offline; shift ;;
    --fetch) mode=fetch; shift ;;
    --format) (($# >= 2)) || exit 2; format="$2"; shift 2 ;;
    --workspace-root) (($# >= 2)) || exit 2; workspace_root="$2"; shift 2 ;;
    --repositories-manifest) (($# >= 2)) || exit 2; repositories_manifest="$2"; shift 2 ;;
    *) echo "Usage: scripts/unduguvero-repo-audit.sh [--offline|--fetch] [--format text|json] [--workspace-root PATH] [--repositories-manifest PATH]" >&2; exit 2 ;;
  esac
done
[[ "$format" == text || "$format" == json ]] || { echo "Report format must be text or json." >&2; exit 2; }

export GIT_PAGER=cat GH_PAGER=cat PAGER=cat GIT_TERMINAL_PROMPT=0 GH_PROMPT_DISABLED=1
mkdir -p "$state_dir"
stamp="$(date -u +%Y%m%dT%H%M%SZ)"
txt="$state_dir/repository-audit-$stamp.txt"
json="$state_dir/repository-audit-$stamp.json"
passed=0
failed=0
unknown=0
gh_account=SKIPPED
gh_ready=0

if [[ "$mode" == fetch ]] && command -v gh-unduguvero >/dev/null; then
  gh_account="$(gh-unduguvero api user --jq .login 2>/dev/null || echo UNKNOWN)"
  if [[ "$gh_account" == unduguvero ]]; then
    gh_ready=1
    passed=$((passed + 1))
  elif [[ "$gh_account" == UNKNOWN ]]; then
    unknown=$((unknown + 1))
  else
    failed=$((failed + 1))
  fi
elif [[ "$mode" == fetch ]]; then
  gh_account=UNAVAILABLE
  unknown=$((unknown + 1))
fi

repos_output="$(python3 - "$repositories_manifest" <<'PY'
import json
import re
import sys

try:
    with open(sys.argv[1], encoding="utf-8") as source:
        config = json.load(source)
except (OSError, json.JSONDecodeError):
    sys.exit(1)
repos = config.get("repositories") if isinstance(config, dict) else None
if not isinstance(repos, list) or not repos or any(
    not isinstance(repo, str) or re.fullmatch(r"[a-z0-9][a-z0-9-]*", repo) is None
    for repo in repos
):
    sys.exit(1)
if len(set(repos)) != len(repos):
    sys.exit(1)
print(*repos, sep="\n")
PY
)" || { echo "Repository manifest is malformed or contains unsafe repository names." >&2; exit 1; }
mapfile -t repos <<<"$repos_output"

{
  echo "Undugu Vero repository audit"
  echo "timestamp=$stamp"
  echo "mode=$mode"
  echo "workspace_root=$workspace_root"
  echo "github_account=$gh_account"
  if [[ "$mode" == offline ]]; then
    echo "[SKIPPED] live GitHub checks (offline mode)"
    unknown=$((unknown + 1))
  elif [[ "$gh_account" == unduguvero ]]; then
    echo "[PASSED] dedicated GitHub account"
  elif [[ "$gh_account" != UNAVAILABLE ]]; then
    echo "[FAILED] dedicated GitHub account"
  else
    echo "[UNKNOWN] dedicated GitHub account"
  fi
  if [[ -e "$workspace_root/.git" || -L "$workspace_root/.git" ]]; then
    echo "[FAILED] product workspace parent is a Git checkout"
    failed=$((failed + 1))
  else
    echo "[PASSED] product workspace parent is not a Git checkout"
    passed=$((passed + 1))
  fi
  echo

  for repo in "${repos[@]}"; do
    path="$workspace_root/$repo"
    if [[ "$repo" == unduguvero-workspace ]]; then path="$repo_root"; fi
    echo "== $repo =="
    if [[ ! -d "$path/.git" && ! -f "$path/.git" ]]; then
      echo "root=$path"
      echo "[FAILED] checkout missing"
      failed=$((failed + 1))
      echo
      continue
    fi

    actual_root="$(git -C "$path" rev-parse --show-toplevel 2>/dev/null || echo UNKNOWN)"
    echo "root=$actual_root"
    if [[ "$actual_root" == "$(realpath -e -- "$path")" ]]; then
      echo "[PASSED] repository root ownership"
      passed=$((passed + 1))
    else
      echo "[FAILED] repository root ownership"
      failed=$((failed + 1))
    fi

    branch="$(git -C "$path" branch --show-current 2>/dev/null || echo UNKNOWN)"
    head="$(git -C "$path" rev-parse HEAD 2>/dev/null || echo UNKNOWN)"
    author="$(git -C "$path" var GIT_AUTHOR_IDENT 2>/dev/null || echo UNKNOWN)"
    fetch="$(git -C "$path" remote get-url origin 2>/dev/null || echo UNKNOWN)"
    push="$(git -C "$path" remote get-url --push origin 2>/dev/null || echo UNKNOWN)"
    expected="git@github-unduguvero:unduguvero/$repo.git"
    local_main="$(git -C "$path" rev-parse refs/heads/main 2>/dev/null || echo UNKNOWN)"
    origin_main="$(git -C "$path" rev-parse refs/remotes/origin/main 2>/dev/null || echo UNKNOWN)"

    echo "branch=$branch"
    echo "head=$head"
    echo "author=$author"
    echo "fetch_remote=$fetch"
    echo "push_remote=$push"
    echo "local_main=$local_main"
    echo "cached_origin_main=$origin_main"

    if [[ "$fetch" == "$expected" && "$push" == "$expected" ]]; then
      echo "[PASSED] canonical fetch and push remotes"
      passed=$((passed + 1))
    else
      echo "[FAILED] canonical fetch and push remotes"
      failed=$((failed + 1))
    fi
    if [[ "$author" == "Undugu Vero <316181299+unduguvero@users.noreply.github.com>"* ]]; then
      echo "[PASSED] effective Git author identity"
      passed=$((passed + 1))
    else
      echo "[FAILED] effective Git author identity"
      failed=$((failed + 1))
    fi

    if [[ "$local_main" != UNKNOWN && "$origin_main" != UNKNOWN ]]; then
      counts="$(git -C "$path" rev-list --left-right --count refs/heads/main...refs/remotes/origin/main 2>/dev/null || echo UNKNOWN)"
      echo "local_main_vs_cached_origin_main=$counts"
      if [[ "$counts" == $'0\t0' ]]; then
        echo "[PASSED] local and cached main match"
        passed=$((passed + 1))
      else
        echo "[INFO] local and cached main differ"
      fi
    else
      echo "[UNKNOWN] local or cached main ref unavailable"
      unknown=$((unknown + 1))
    fi

    if [[ "$mode" == fetch ]]; then
      if [[ "$fetch" == "$expected" ]] && git -C "$path" fetch origin >/dev/null 2>&1; then
        origin_main="$(git -C "$path" rev-parse refs/remotes/origin/main 2>/dev/null || echo UNKNOWN)"
        echo "cached_origin_main_after_fetch=$origin_main"
        echo "[PASSED] fetch"
        passed=$((passed + 1))
      else
        echo "[FAILED] fetch"
        failed=$((failed + 1))
      fi
      if ((gh_ready)); then
        live_main="$(gh-unduguvero api "repos/unduguvero/$repo/branches/main" --jq .commit.sha 2>/dev/null || echo UNKNOWN)"
        echo "live_main=$live_main"
        if [[ "$live_main" == "$origin_main" && "$live_main" != UNKNOWN ]]; then
          echo "[PASSED] cached main matches live GitHub main"
          passed=$((passed + 1))
        elif [[ "$live_main" == UNKNOWN ]]; then
          echo "[UNKNOWN] live GitHub main unavailable"
          unknown=$((unknown + 1))
        else
          echo "[FAILED] cached main differs from live GitHub main"
          failed=$((failed + 1))
        fi
      else
        echo "[UNKNOWN] live GitHub main unavailable"
        unknown=$((unknown + 1))
      fi
    else
      echo "[SKIPPED] fetch (offline mode)"
    fi

    status="$(git -C "$path" status --porcelain=v1 --untracked-files=all 2>/dev/null || echo UNKNOWN)"
    if [[ -n "$status" && "$status" != UNKNOWN ]]; then
      while IFS= read -r line; do printf '[TREE] %s\n' "$line"; done <<<"$status"
      echo "[FAILED] working tree clean"
      failed=$((failed + 1))
    elif [[ "$status" == UNKNOWN ]]; then
      echo "[UNKNOWN] working tree status"
      unknown=$((unknown + 1))
    else
      echo "[PASSED] working tree clean"
      passed=$((passed + 1))
    fi

    echo "branches:"
    git -C "$path" branch --format='%(refname:short)' 2>/dev/null | sed 's/^/  /'
    echo "remote_branches:"
    git -C "$path" branch -r --format='%(refname:short)' 2>/dev/null | sed 's/^/  /'
    echo "worktrees:"
    git -C "$path" worktree list --porcelain 2>/dev/null | sed -n 's/^worktree /  /p'
    echo "recent_commits:"
    git -C "$path" log -5 --pretty='format:  %h %ad %s' --date=iso-strict 2>/dev/null
    echo
    echo "[UNKNOWN] pull requests, required checks, workflows and branch protection need live governance review"
    unknown=$((unknown + 1))
    echo
  done
  echo "summary passed=$passed failed=$failed unknown=$unknown"
} >"$txt"

python3 - "$txt" "$json" "$passed" "$failed" "$unknown" <<'PY'
import json
import re
import sys

text = open(sys.argv[1], encoding="utf-8").read()
repositories = []
metadata = {}
current = None
for line in text.splitlines():
    match = re.fullmatch(r"== (.+) ==", line)
    if match:
        current = {"name": match.group(1), "findings": [], "branches": [], "remote_branches": [], "worktrees": [], "recent_commits": []}
        repositories.append(current)
        continue
    if current is None:
        if "=" in line:
            key, value = line.split("=", 1)
            metadata[key] = value
        continue
    if line.startswith("["):
        current["findings"].append(line)
        if current.get("_section") == "recent_commits":
            current.pop("_section", None)
    elif line.startswith("branches:") or line.startswith("remote_branches:") or line.startswith("worktrees:") or line.startswith("recent_commits:"):
        current["_section"] = line[:-1]
    elif current.get("_section") in {"branches", "remote_branches", "worktrees", "recent_commits"}:
        current[current["_section"]].append(line.strip())
    elif "=" in line and not line.startswith(" "):
        key, value = line.split("=", 1)
        current[key] = value
    if current.get("_section") == "recent_commits" and not line.strip():
        current.pop("_section", None)
for item in repositories:
    item.pop("_section", None)
report = {
    "format": "unduguvero-repository-audit-v1",
    **metadata,
    "passed": int(sys.argv[3]),
    "failed": int(sys.argv[4]),
    "unknown": int(sys.argv[5]),
    "repositories": repositories,
    "text_report": text,
}
with open(sys.argv[2], "w", encoding="utf-8") as output:
    json.dump(report, output, indent=2)
    output.write("\n")
PY
chmod 600 "$txt" "$json"

if [[ "$format" == json ]]; then
  cat "$json"
else
  cat "$txt"
fi
exit "$(( failed > 0 ? 1 : 0 ))"
