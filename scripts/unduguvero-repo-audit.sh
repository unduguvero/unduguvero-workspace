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
skipped=0
gh_account=SKIPPED
gh_ready=0
audit_helpers="$repo_root/scripts/audit_helpers.py"
workflow_policy="${WORKFLOW_EXPECTATIONS_PATH:-$(dirname -- "$repo_root")/naneware-infrastructure/policy/workflow-expectations.json}"
audit_jobs_file=""

cleanup_audit_temp() {
  if [[ -n "${audit_jobs_file:-}" ]]; then
    rm -f -- "$audit_jobs_file"
  fi
}
trap cleanup_audit_temp EXIT

github_call() {
  if command -v timeout >/dev/null 2>&1; then
    timeout 20s gh-unduguvero "$@" 2>/dev/null
  else
    gh-unduguvero "$@" 2>/dev/null
  fi
}

if [[ "$mode" == fetch ]] && command -v gh-unduguvero >/dev/null; then
  gh_account="$(github_call api user --jq .login || echo UNKNOWN)"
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

record_state() {
  local state="$1"
  case "$state" in
    PASSED) passed=$((passed + 1)) ;;
    FAILED) failed=$((failed + 1)) ;;
    SKIPPED) skipped=$((skipped + 1)) ;;
    *) unknown=$((unknown + 1)) ;;
  esac
}

combine_github_json() {
  (($# % 2 == 0)) || return 2
  local -a keys=() values=()
  while (($#)); do
    keys+=("$1")
    values+=("$2")
    shift 2
  done
  printf '%s\0' "${values[@]}" | python3 -c '
import json
import sys

keys = sys.argv[1:]
values = sys.stdin.buffer.read().split(b"\0")
if values and values[-1] == b"":
    values.pop()
if len(keys) != len(values):
    raise SystemExit(2)
result = {}
for key, raw in zip(keys, values):
    try:
        result[key] = json.loads(raw.decode("utf-8")) if raw else None
    except (UnicodeDecodeError, json.JSONDecodeError):
        result[key] = None
print(json.dumps(result, separators=(",", ":")))
' "${keys[@]}"
}

audit_summary() {
  local kind="$1" input="$2" expected_sha="${3:-}"
  if [[ "$kind" == workflows || "$kind" == run-ids ]]; then
    printf '%s' "$input" | python3 "$audit_helpers" "$kind" --expected-sha "$expected_sha"
  else
    printf '%s' "$input" | python3 "$audit_helpers" "$kind"
  fi
}

record_governance_summary() {
  local key="$1" label="$2" summary="$3" state
  state="$(python3 -c 'import json,sys; print(json.load(sys.stdin).get("status", "UNKNOWN"))' <<<"$summary" 2>/dev/null || echo UNKNOWN)"
  printf 'governance_%s=%s\n' "$key" "$summary"
  printf '[%s] %s\n' "$state" "$label"
  case "$state" in
    PASSED) passed=$((passed + 1)) ;;
    FAILED) failed=$((failed + 1)) ;;
    SKIPPED) skipped=$((skipped + 1)) ;;
    *) unknown=$((unknown + 1)) ;;
  esac
}

run_workspace_check() {
  local key="$1" label="$2"; shift 2
  local output rc state details evidence payload
  if output="$("$@" 2>&1)"; then
    rc=0
    state=PASSED
  else
    rc=$?
    if grep -Eqi 'command not found|not installed|unavailable' <<<"$output"; then
      state=UNKNOWN
    else
      state=FAILED
    fi
  fi

  details=""
  evidence='{}'
  case "$key" in
    toolchain_inventory)
      details="$(python3 -c 'import re,sys; repo="unknown"; rows=[]
for line in sys.stdin:
 line=line.strip()
 if line.startswith("== ") and line.endswith(" =="): repo=line[3:-3]
 elif line.startswith(("node_pin=", "python_pin=")):
  fields=[item for item in line.split() if item.startswith(("node_pin=", "node_engine=", "package_manager_pin=", "resolved_node=", "resolved_pnpm=", "python_pin=", "installed_uv="))]
  rows.append(repo+": "+" ".join(fields))
print("; ".join(rows))' <<<"$output")"
      ;;
    workspace_doctor)
      details="pinned toolchains and workspace prerequisites checked"
      ;;
    readiness_report)
      details="$(python3 -c 'import re,sys; match=re.search(r"^Decision:\s*([A-Z][A-Z0-9_-]*)",sys.stdin.read(),re.M); print("production_status="+(match.group(1) if match else "UNKNOWN"))' <<<"$output")"
      ;;
    isolation)
      details="$(sed -n 's/^summary /isolation_&/p' <<<"$output" | tail -n 1)"
      evidence="$(python3 - "$output" <<'PY'
import json
import re
import sys

result = {"graph": {}, "unallocated_listeners": []}
json_prefixes = ("compose_standard=", "compose_e2e=", "docker_resources=", "port_summary=", "graph_")
for line in sys.argv[1].splitlines():
    if line.startswith("shared_storage="):
        result["shared_storage"] = {"path": line.split("=", 1)[1], "status": "PASSED"}
    elif line.startswith("authorized_android_devices="):
        try: result["authorized_android_devices"] = int(line.split("=", 1)[1])
        except ValueError: result["authorized_android_devices"] = None
    elif line.startswith("active_gradle_daemons="):
        try: result["active_gradle_daemons"] = int(line.split("=", 1)[1])
        except ValueError: result["active_gradle_daemons"] = None
    elif line.startswith("[UNALLOCATED LISTENER]"):
        match = re.search(r"port (\d+)", line)
        if match: result["unallocated_listeners"].append(int(match.group(1)))
    elif line.startswith(json_prefixes):
        key, raw = line.split("=", 1)
        try: value = json.loads(raw)
        except json.JSONDecodeError: value = {"status": "UNKNOWN"}
        if key.startswith("graph_"):
            result["graph"][key.removeprefix("graph_")] = value
        else:
            result[key] = value
    elif line.startswith("summary "):
        for pair in line.split()[1:]:
            key, _, value = pair.partition("=")
            if value.isdigit(): result["summary_" + key] = int(value)
print(json.dumps(result, sort_keys=True, separators=(",", ":")))
PY
)"
      ;;
  esac
  if [[ "$state" == FAILED ]]; then
    details="command failed; rerun the corresponding workspace target for diagnostics"
  fi
  payload="$(python3 - "$state" "$rc" "$details" "$evidence" <<'PY'
import json
import sys
try:
    evidence = json.loads(sys.argv[4])
except json.JSONDecodeError:
    evidence = {"status": "UNKNOWN"}
print(json.dumps({"status": sys.argv[1], "exit_code": int(sys.argv[2]), "details": sys.argv[3] or None, "evidence": evidence}, separators=(",", ":")))
PY
)"
  printf 'workspace_check_%s=%s\n' "$key" "$payload"
  printf '[%s] %s\n' "$state" "$label"
  record_state "$state" "$label"
}

{
  echo "Undugu Vero repository audit"
  echo "timestamp=$stamp"
  echo "mode=$mode"
  echo "workspace_root=$workspace_root"
  echo "github_account=$gh_account"
  if [[ "$mode" == offline ]]; then
    echo "[SKIPPED] live GitHub checks (offline mode)"
    skipped=$((skipped + 1))
    echo "[SKIPPED] dedicated GitHub identity (offline mode)"
    skipped=$((skipped + 1))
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
    primary_branch="$(git -C "$path" symbolic-ref --short refs/remotes/origin/HEAD 2>/dev/null || echo UNKNOWN)"
    author="$(git -C "$path" var GIT_AUTHOR_IDENT 2>/dev/null || echo UNKNOWN)"
    fetch="$(git -C "$path" remote get-url origin 2>/dev/null || echo UNKNOWN)"
    push="$(git -C "$path" remote get-url --push origin 2>/dev/null || echo UNKNOWN)"
    expected="git@github-unduguvero:unduguvero/$repo.git"
    local_main="$(git -C "$path" show-ref --verify --hash refs/heads/main 2>/dev/null || echo UNKNOWN)"
    origin_main="$(git -C "$path" show-ref --verify --hash refs/remotes/origin/main 2>/dev/null || echo UNKNOWN)"

    echo "branch=$branch"
    echo "primary_branch=$primary_branch"
    echo "head=$head"
    if [[ "$author" == "Undugu Vero <316181299+unduguvero@users.noreply.github.com>"* ]]; then
      echo "author_identity=CANONICAL"
    else
      echo "author_identity=NONCANONICAL_REDACTED"
    fi
    if [[ "$fetch" == "$expected" ]]; then fetch_status=CANONICAL; else fetch_status=NONCANONICAL_OR_UNAVAILABLE; fi
    if [[ "$push" == "$expected" ]]; then push_status=CANONICAL; else push_status=NONCANONICAL_OR_UNAVAILABLE; fi
    echo "fetch_remote=$fetch_status"
    echo "push_remote=$push_status"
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
        origin_main="$(git -C "$path" show-ref --verify --hash refs/remotes/origin/main 2>/dev/null || echo UNKNOWN)"
        echo "cached_origin_main_after_fetch=$origin_main"
        echo "[PASSED] fetch"
        passed=$((passed + 1))
        if [[ "$local_main" != UNKNOWN && "$origin_main" != UNKNOWN ]]; then
          counts="$(git -C "$path" rev-list --left-right --count "$local_main...$origin_main" 2>/dev/null || echo UNKNOWN)"
          echo "local_main_vs_cached_origin_main_after_fetch=$counts"
        fi
      else
        echo "[FAILED] fetch"
        failed=$((failed + 1))
      fi
      if ((gh_ready)); then
        repo_metadata_raw="$(github_call api "repos/unduguvero/$repo" || true)"
        if [[ -n "$repo_metadata_raw" ]]; then
          repo_metadata_summary="$(audit_summary metadata "$repo_metadata_raw")"
        else
          repo_metadata_summary='{"status":"UNKNOWN","owner":null,"default_branch":null}'
        fi
        record_governance_summary repository_metadata "GitHub owner and primary branch" "$repo_metadata_summary"
        live_primary_branch="$(python3 -c 'import json,sys; print(json.load(sys.stdin).get("default_branch") or "UNKNOWN")' <<<"$repo_metadata_summary" 2>/dev/null || echo UNKNOWN)"
        echo "live_primary_branch=$live_primary_branch"

        live_main="$(github_call api "repos/unduguvero/$repo/branches/main" --jq .commit.sha || echo UNKNOWN)"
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

        open_prs_raw="$(github_call pr list -R "unduguvero/$repo" --state open --limit 100 --json number,baseRefName,headRefName,isDraft,reviewDecision,statusCheckRollup || true)"
        merged_prs_raw="$(github_call pr list -R "unduguvero/$repo" --state merged --limit 10 --json number,baseRefName,headRefName,isDraft,reviewDecision,statusCheckRollup || true)"
        prs_payload="$(combine_github_json open "$open_prs_raw" merged "$merged_prs_raw")"
        prs_summary="$(audit_summary pull-requests "$prs_payload")"
        record_governance_summary pull_requests "open and recent merged pull requests" "$prs_summary"

        protection_raw="$(github_call api "repos/unduguvero/$repo/branches/main/protection" || true)"
        rulesets_raw="$(github_call api "repos/unduguvero/$repo/rulesets?includes_parents=true" || true)"
        governance_payload="$(combine_github_json protection "$protection_raw" rulesets "$rulesets_raw")"
        branch_governance_summary="$(audit_summary branch-governance "$governance_payload")"
        record_governance_summary branch_governance "branch protection and ruleset evidence" "$branch_governance_summary"

        if [[ "$live_main" != UNKNOWN ]]; then
          status_raw="$(github_call api "repos/unduguvero/$repo/commits/$live_main/status" || true)"
          checks_pages_raw="$(github_call api --paginate --slurp "repos/unduguvero/$repo/commits/$live_main/check-runs?per_page=100" || true)"
          checks_raw="$(printf '%s' "$checks_pages_raw" | python3 "$audit_helpers" merge-pages --collection check_runs)"
          checks_payload="$(combine_github_json status "$status_raw" check_runs "$checks_raw")"
          checks_summary="$(audit_summary commit-checks "$checks_payload")"
          record_governance_summary commit_checks "required and reported checks for live main" "$checks_summary"

          workflow_pages_raw="$(github_call api --paginate --slurp "repos/unduguvero/$repo/actions/runs?branch=main&per_page=100" || true)"
          workflows_raw="$(printf '%s' "$workflow_pages_raw" | python3 "$audit_helpers" merge-pages --collection workflow_runs)"
          inventory_pages_raw="$(github_call api --paginate --slurp "repos/unduguvero/$repo/actions/workflows?per_page=100" || true)"
          workflows_inventory_raw="$(printf '%s' "$inventory_pages_raw" | python3 "$audit_helpers" merge-pages --collection workflows)"
          run_ids="$(printf '%s' "$workflows_raw" | python3 "$audit_helpers" run-ids --expected-sha "$live_main" 2>/dev/null || true)"
          audit_jobs_file="$(mktemp --tmpdir="$state_dir" ".audit-workflow-jobs-$stamp.XXXXXXXX")"
          chmod 600 "$audit_jobs_file"
          printf '{}\n' >"$audit_jobs_file"
          while IFS= read -r run_id; do
            [[ "$run_id" =~ ^[0-9]+$ ]] || continue
            job_pages_raw="$(github_call api --paginate --slurp "repos/unduguvero/$repo/actions/runs/$run_id/jobs?per_page=100&filter=latest" || true)"
            jobs_raw="$(printf '%s' "$job_pages_raw" | python3 "$audit_helpers" merge-pages --collection jobs)"
            printf '%s' "$jobs_raw" | python3 "$audit_helpers" merge-jobs --run-id "$run_id" --jobs-file "$audit_jobs_file" >/dev/null
          done <<<"$run_ids"
          workflows_payload="$(combine_github_json runs "$workflows_raw" inventory "$workflows_inventory_raw")"
          workflows_summary="$(printf '%s' "$workflows_payload" | python3 "$audit_helpers" policy-workflows \
            --expected-sha "$live_main" \
            --jobs-file "$audit_jobs_file" \
            --policy-file "$workflow_policy" \
            --owner-repo "unduguvero/$repo" \
            --ref refs/heads/main \
            --repo-root "$path" \
            --events push workflow_dispatch)"
          rm -f -- "$audit_jobs_file"
          audit_jobs_file=""
          record_governance_summary exact_main_workflows "exact-main workflow runs and jobs" "$workflows_summary"

          pr_inventory_raw="$(github_call pr list -R "unduguvero/$repo" --state open --limit 1000 \
            --json number,baseRefName,baseRefOid,headRefName,headRefOid || true)"
          pr_runs='[]'
          pr_collection_complete=true
          pr_inventory_complete=true
          if ! jq -e 'type == "array" and length < 1000 and all(.[]; (.number | type == "number") and
            (.baseRefName | type == "string") and (.baseRefOid | type == "string") and
            (.headRefName | type == "string") and (.headRefOid | type == "string"))' \
            <<<"$pr_inventory_raw" >/dev/null 2>&1; then
            pr_inventory_complete=false
            pr_collection_complete=false
          else
            while IFS= read -r head_sha; do
              [[ "$head_sha" =~ ^[0-9a-f]{40}$ ]] || continue
              pr_run_pages="$(github_call api --paginate --slurp \
                "repos/unduguvero/$repo/actions/runs?event=pull_request&head_sha=$head_sha&per_page=100" || true)"
              pr_run_collection="$(printf '%s' "$pr_run_pages" |
                python3 "$audit_helpers" merge-pages --collection workflow_runs)"
              if ! jq -e '.total_count != null and .total_count == (.workflow_runs | length)' \
                <<<"$pr_run_collection" >/dev/null; then
                pr_collection_complete=false
                continue
              fi
              pr_runs="$(jq -cn --argjson existing "$pr_runs" \
                --argjson incoming "$(jq -c '.workflow_runs' <<<"$pr_run_collection")" \
                '$existing + $incoming | unique_by(.id)')"
            done < <(jq -r '[.[].headRefOid] | unique[]' <<<"$pr_inventory_raw")
          fi
          pr_runs_response="$(jq -cn --argjson runs "$pr_runs" \
            --arg complete "$pr_collection_complete" \
            '{total_count:(if $complete == "true" then ($runs | length) else null end),workflow_runs:$runs}')"
          audit_jobs_file="$(mktemp --tmpdir="$state_dir" ".audit-pr-workflow-jobs-$stamp.XXXXXXXX")"
          chmod 600 "$audit_jobs_file"
          printf '{}\n' >"$audit_jobs_file"
          while IFS= read -r run_id; do
            [[ "$run_id" =~ ^[0-9]+$ ]] || continue
            job_pages_raw="$(github_call api --paginate --slurp \
              "repos/unduguvero/$repo/actions/runs/$run_id/jobs?per_page=100&filter=latest" || true)"
            jobs_raw="$(printf '%s' "$job_pages_raw" |
              python3 "$audit_helpers" merge-pages --collection jobs)"
            printf '%s' "$jobs_raw" | python3 "$audit_helpers" merge-jobs \
              --run-id "$run_id" --jobs-file "$audit_jobs_file" >/dev/null
          done < <(jq -r '.[].id | select(type == "number")' <<<"$pr_runs")
          pr_workflows_payload="$(combine_github_json runs "$pr_runs_response" \
            inventory "$workflows_inventory_raw" pull_requests "$pr_inventory_raw" \
            pull_requests_complete "$pr_inventory_complete")"
          for branch in main develop staging; do
            branch_sha="$(github_call api "repos/unduguvero/$repo/branches/$branch" --jq '.commit.sha' || true)"
            if [[ ! "$branch_sha" =~ ^[0-9a-f]{40}$ ]]; then
              pr_summary='{"status":"UNKNOWN","reason":"lifecycle branch SHA is unavailable"}'
            else
              pr_summary="$(printf '%s' "$pr_workflows_payload" |
                python3 "$audit_helpers" policy-workflows \
                  --expected-sha "$branch_sha" \
                  --jobs-file "$audit_jobs_file" \
                  --policy-file "$workflow_policy" \
                  --owner-repo "unduguvero/$repo" \
                  --ref "refs/heads/$branch" \
                  --repo-root "$path" \
                  --events pull_request)"
            fi
            record_governance_summary "pr_workflows_$branch" \
              "pull-request workflow policy for $branch" "$pr_summary"
          done
          rm -f -- "$audit_jobs_file"
          audit_jobs_file=""
        else
          record_governance_summary commit_checks "required and reported checks for live main" '{"status":"UNKNOWN","combined_status":null,"checks":[]}'
          record_governance_summary exact_main_workflows "exact-main workflow runs and jobs" '{"status":"UNKNOWN","runs":[]}'
        fi
      else
        echo "[UNKNOWN] live GitHub main unavailable"
        unknown=$((unknown + 1))
        governance_unknown='{"status":"UNKNOWN"}'
        record_governance_summary repository_metadata "GitHub owner and primary branch" "$governance_unknown"
        record_governance_summary pull_requests "open and recent merged pull requests" "$governance_unknown"
        record_governance_summary branch_governance "branch protection and ruleset evidence" "$governance_unknown"
        record_governance_summary commit_checks "required and reported checks for live main" "$governance_unknown"
        record_governance_summary exact_main_workflows "exact-main workflow runs and jobs" "$governance_unknown"
      fi
    else
      echo "[SKIPPED] fetch (offline mode)"
      skipped=$((skipped + 1))
      echo 'governance_status={"status":"SKIPPED"}'
      echo "[SKIPPED] live repository governance (offline)"
      skipped=$((skipped + 1))
    fi

    status="$(git -C "$path" status --porcelain=v1 --untracked-files=all 2>/dev/null || echo UNKNOWN)"
    if git -C "$path" diff --cached --quiet 2>/dev/null; then staged_status=CLEAN; else staged_status=CHANGED; fi
    if git -C "$path" diff --quiet 2>/dev/null; then unstaged_status=CLEAN; else unstaged_status=CHANGED; fi
    echo "staged_status=$staged_status"
    echo "unstaged_status=$unstaged_status"
    if [[ -n "$status" && "$status" != UNKNOWN ]]; then
      changed_entries="$(awk 'NF { count++ } END { print count + 0 }' <<<"$status")"
      echo "working_tree_entries=$changed_entries"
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
    echo "local_branch_tips:"
    if [[ "$local_main" != UNKNOWN ]]; then
      while read -r local_branch branch_tip; do
        if git -C "$path" merge-base --is-ancestor "$branch_tip" "$local_main" 2>/dev/null; then
          printf '  INTEGRATED %s %s\n' "$local_branch" "$branch_tip"
        else
          printf '  UNINTEGRATED %s %s\n' "$local_branch" "$branch_tip"
        fi
      done < <(git -C "$path" for-each-ref --format='%(refname:short) %(objectname)' refs/heads)
    else
      echo '  UNKNOWN: local main unavailable'
    fi
    echo "worktrees:"
    git -C "$path" worktree list --porcelain 2>/dev/null | sed -n 's/^worktree /  /p'
    echo "recent_commits:"
    git -C "$path" log -5 --pretty='format:  %h %ad' --date=iso-strict 2>/dev/null
    echo
    echo
  done

  echo "workspace_checks:"
  canonical_workspace_root="$(realpath -m -- "$(dirname -- "$repo_root")/unduguvero")"
  canonical_manifest="$(realpath -m -- "$repo_root/config/repositories.json")"
  selected_workspace_root="$(realpath -m -- "$workspace_root")"
  selected_manifest="$(realpath -m -- "$repositories_manifest")"
  if [[ "$selected_workspace_root" == "$canonical_workspace_root" && "$selected_manifest" == "$canonical_manifest" && ${#repos[@]} -eq 8 ]]; then
    run_workspace_check configuration_parity "canonical root configuration parity" make -C "$workspace_root" workspace-config-check
    run_workspace_check stale_references "stale workspace reference scan" make -C "$workspace_root" workspace-stale-check
    run_workspace_check toolchain_inventory "workspace toolchain inventory" env COREPACK_ENABLE_NETWORK=0 make -C "$workspace_root" workspace-status
    run_workspace_check workspace_doctor "pinned workspace toolchain check" env COREPACK_ENABLE_NETWORK=0 make -C "$workspace_root" workspace-doctor
    isolation_args=(--workspace-root "$workspace_root" --repositories-manifest "$repositories_manifest")
    if [[ "$mode" == offline ]]; then isolation_args+=(--offline); fi
    run_workspace_check isolation "workspace resource and graph isolation" "$repo_root/scripts/workspace-isolation-check.sh" "${isolation_args[@]}"
    run_workspace_check documentation "UVSE documentation verification" make -C "$workspace_root" docs-check
    run_workspace_check readiness_report "UVSE readiness renderer" make -C "$workspace_root" readiness-report
  else
    workspace_fixture='{"status":"SKIPPED","exit_code":0,"details":"controlled repository fixture"}'
    echo "workspace_check_fixture=$workspace_fixture"
    echo '[SKIPPED] workspace-level checks for controlled fixture'
    skipped=$((skipped + 1))
  fi
  echo "summary passed=$passed failed=$failed unknown=$unknown skipped=$skipped"
} >"$txt"

python3 - "$txt" "$json" "$passed" "$failed" "$unknown" "$skipped" <<'PY'
import json
import re
import sys

text = open(sys.argv[1], encoding="utf-8").read()
repositories = []
metadata = {}
workspace_checks = {}
current = None
for line in text.splitlines():
    if line == "workspace_checks:":
        current = None
        continue
    match = re.fullmatch(r"== (.+) ==", line)
    if match:
        current = {"name": match.group(1), "findings": [], "branches": [], "remote_branches": [], "local_branch_tips": [], "worktrees": [], "recent_commits": [], "governance": {}}
        repositories.append(current)
        continue
    if current is None:
        if line.startswith("summary "):
            continue
        if "=" in line:
            key, value = line.split("=", 1)
            if key.startswith("workspace_check_"):
                try:
                    workspace_checks[key.removeprefix("workspace_check_")] = json.loads(value)
                except json.JSONDecodeError:
                    workspace_checks[key.removeprefix("workspace_check_")] = {"status": "UNKNOWN"}
            else:
                metadata[key] = value
        continue
    if line.startswith("["):
        current["findings"].append(line)
        if current.get("_section") == "recent_commits":
            current.pop("_section", None)
    elif line.startswith("branches:") or line.startswith("remote_branches:") or line.startswith("local_branch_tips:") or line.startswith("worktrees:") or line.startswith("recent_commits:"):
        current["_section"] = line[:-1]
    elif current.get("_section") in {"branches", "remote_branches", "local_branch_tips", "worktrees", "recent_commits"}:
        if line.strip():
            current[current["_section"]].append(line.strip())
    elif "=" in line and not line.startswith(" "):
        key, value = line.split("=", 1)
        if key.startswith("governance_"):
            try:
                current["governance"][key.removeprefix("governance_")] = json.loads(value)
            except json.JSONDecodeError:
                current["governance"][key.removeprefix("governance_")] = {"status": "UNKNOWN"}
        else:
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
    "skipped": int(sys.argv[6]),
    "workspace_checks": workspace_checks,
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
