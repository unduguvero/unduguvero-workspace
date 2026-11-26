#!/usr/bin/env bash
set -Eeuo pipefail
export GIT_PAGER=cat GH_PAGER=cat PAGER=cat GIT_TERMINAL_PROMPT=0 GH_PROMPT_DISABLED=1

repo_root="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd -P)"
workspace_root="${UNDUGUVERO_WORKSPACE_ROOT:-$(dirname -- "$repo_root")/unduguvero}"
repositories_manifest="$repo_root/config/repositories.json"
helper="$repo_root/scripts/isolation_helpers.py"
failed=0
passed=0
unknown=0
skipped=0
offline=0

while (($#)); do
  case "$1" in
    --workspace-root) (($# >= 2)) || exit 2; workspace_root="$2"; shift 2 ;;
    --repositories-manifest) (($# >= 2)) || exit 2; repositories_manifest="$2"; shift 2 ;;
    --offline) offline=1; shift ;;
    *) echo "Usage: scripts/workspace-isolation-check.sh [--workspace-root PATH] [--repositories-manifest PATH] [--offline]" >&2; exit 2 ;;
  esac
done

record_state() {
  local state="$1" label="$2"
  printf '[%s] %s\n' "$state" "$label"
  case "$state" in
    PASSED) passed=$((passed + 1)) ;;
    FAILED) failed=$((failed + 1)) ;;
    UNKNOWN) unknown=$((unknown + 1)) ;;
    SKIPPED) skipped=$((skipped + 1)) ;;
    *) unknown=$((unknown + 1)) ;;
  esac
}

summary_state() {
  python3 -c 'import json,sys; print(json.load(sys.stdin).get("status", "UNKNOWN"))' 2>/dev/null || printf 'UNKNOWN\n'
}

repositories_output="$(python3 - "$repositories_manifest" <<'PY'
import json
import re
import sys

try:
    with open(sys.argv[1], encoding="utf-8") as source:
        manifest = json.load(source)
except (OSError, json.JSONDecodeError):
    raise SystemExit(1)
repositories = manifest.get("repositories") if isinstance(manifest, dict) else None
if not isinstance(repositories, list) or not repositories or any(
    not isinstance(item, str) or re.fullmatch(r"[a-z0-9][a-z0-9-]*", item) is None
    for item in repositories
) or len(repositories) != len(set(repositories)):
    raise SystemExit(1)
print(*repositories, sep="\n")
PY
)" || { echo "[FAILED] repository manifest is invalid"; exit 1; }
mapfile -t repositories <<<"$repositories_output"

echo "Undugu Vero workspace isolation"
echo "workspace_root=$workspace_root"
if [[ -d "$workspace_root" ]]; then
  record_state PASSED "product workspace path exists"
else
  record_state FAILED "product workspace path exists"
fi
if [[ -e "$workspace_root/.git" || -L "$workspace_root/.git" ]]; then
  record_state FAILED "product workspace parent remains outside Git"
else
  record_state PASSED "product workspace parent remains outside Git"
fi

if ((offline)); then
  record_state SKIPPED "dedicated GitHub identity (offline mode)"
elif command -v gh-unduguvero >/dev/null 2>&1; then
  if command -v timeout >/dev/null 2>&1; then
    github_account="$(timeout 20s gh-unduguvero api user --jq .login 2>/dev/null || true)"
  else
    github_account="$(gh-unduguvero api user --jq .login 2>/dev/null || true)"
  fi
  if [[ "$github_account" == unduguvero ]]; then
    record_state PASSED "dedicated GitHub identity"
  elif [[ -n "$github_account" && "$github_account" != UNKNOWN ]]; then
    record_state FAILED "dedicated GitHub identity"
  else
    record_state UNKNOWN "dedicated GitHub identity unavailable"
  fi
else
  record_state UNKNOWN "gh-unduguvero unavailable"
fi

for repo in "${repositories[@]}"; do
  if [[ "$repo" == unduguvero-workspace ]]; then
    path="$repo_root"
  else
    path="$workspace_root/$repo"
  fi
  echo "== $repo =="
  if [[ ! -d "$path/.git" && ! -f "$path/.git" ]]; then
    record_state FAILED "checkout exists"
    continue
  fi
  actual_root="$(git -C "$path" rev-parse --show-toplevel 2>/dev/null || true)"
  expected_root="$(realpath -e -- "$path" 2>/dev/null || true)"
  if [[ -n "$actual_root" && "$actual_root" == "$expected_root" ]]; then
    record_state PASSED "repository root ownership"
  else
    record_state FAILED "repository root ownership"
  fi

  expected_remote="git@github-unduguvero:unduguvero/$repo.git"
  fetch_remote="$(git -C "$path" remote get-url origin 2>/dev/null || true)"
  push_remote="$(git -C "$path" remote get-url --push origin 2>/dev/null || true)"
  if [[ "$fetch_remote" == "$expected_remote" ]]; then
    echo "fetch_remote=CANONICAL"
    record_state PASSED "canonical fetch remote"
  else
    echo "fetch_remote=NONCANONICAL_OR_UNAVAILABLE"
    record_state FAILED "canonical fetch remote"
  fi
  if [[ "$push_remote" == "$expected_remote" ]]; then
    echo "push_remote=CANONICAL"
    record_state PASSED "canonical push remote"
  else
    echo "push_remote=NONCANONICAL_OR_UNAVAILABLE"
    record_state FAILED "canonical push remote"
  fi

  author="$(git -C "$path" var GIT_AUTHOR_IDENT 2>/dev/null || true)"
  if [[ "$author" == "Undugu Vero <316181299+unduguvero@users.noreply.github.com>"* ]]; then
    record_state PASSED "effective Git author identity"
  else
    record_state FAILED "effective Git author identity"
  fi

  head_sha="$(git -C "$path" rev-parse HEAD 2>/dev/null || true)"
  branch="$(git -C "$path" branch --show-current 2>/dev/null || true)"
  staged=CLEAN
  unstaged=CLEAN
  if ! git -C "$path" diff --cached --quiet 2>/dev/null; then staged=CHANGED; fi
  if ! git -C "$path" diff --quiet 2>/dev/null || [[ -n "$(git -C "$path" ls-files --others --exclude-standard 2>/dev/null)" ]]; then unstaged=CHANGED; fi
  echo "branch=${branch:-UNKNOWN} head=${head_sha:-UNKNOWN} staged=$staged unstaged=$unstaged"
done

if [[ -L "$workspace_root/_local" && -d "$workspace_root/_local" ]]; then
  shared_storage="$(readlink -f -- "$workspace_root/_local" 2>/dev/null || true)"
  if [[ -n "$shared_storage" && -d "$shared_storage" ]]; then
    echo "shared_storage=$shared_storage"
    record_state PASSED "workspace _local link resolves to an existing directory"
  else
    record_state FAILED "workspace _local link resolves to an existing directory"
  fi
else
  record_state FAILED "workspace _local is a symlink to shared storage"
fi

api_root="$workspace_root/uvse-api"
compose_standard='{"status":"UNKNOWN","project":null,"services":[]}'
compose_e2e='{"status":"UNKNOWN","project":null,"services":[]}'
if command -v docker >/dev/null 2>&1 && docker compose version --short >/dev/null 2>&1; then
  if [[ -f "$api_root/compose.yaml" ]]; then
    if compose_standard="$(POSTGRES_PASSWORD=workspace-isolation-placeholder docker compose --project-directory "$api_root" -f "$api_root/compose.yaml" config --format json 2>/dev/null | python3 "$helper" compose --expected-project uvse-api --expected-database uvse)"; then
      :
    else
      compose_standard='{"status":"UNKNOWN","project":null,"services":[]}'
    fi
  fi
  if [[ -f "$api_root/compose.e2e.yaml" ]]; then
    if compose_e2e="$(UVSE_E2E_POSTGRES_PASSWORD=workspace-isolation-placeholder docker compose --project-directory "$api_root" -f "$api_root/compose.e2e.yaml" config --format json 2>/dev/null | python3 "$helper" compose --expected-project uvse-api --expected-database uvse_e2e)"; then
      :
    else
      compose_e2e='{"status":"UNKNOWN","project":null,"services":[]}'
    fi
  fi
else
  record_state UNKNOWN "Docker Compose unavailable; service configuration not rendered"
fi
echo "compose_standard=$compose_standard"
record_state "$(summary_state <<<"$compose_standard")" "standard Compose project, database, ports and volumes"
echo "compose_e2e=$compose_e2e"
record_state "$(summary_state <<<"$compose_e2e")" "E2E Compose project, protected database, port and volume"

protected_details="$(python3 - "$compose_e2e" <<'PY'
import json
import sys

try:
    summary = json.loads(sys.argv[1])
except json.JSONDecodeError:
    summary = {}
for service in summary.get("services", []) if isinstance(summary, dict) else []:
    if service.get("database") != "uvse_e2e":
        continue
    container = service.get("container_name") or ""
    port = next((str(item.get("published")) for item in service.get("ports", []) if item.get("published")), "")
    volume = next((item.get("actual") for item in service.get("volumes", []) if item.get("actual")), "")
    print(container)
    print(port)
    print(volume)
    break
PY
)"
protected_container="$(sed -n '1p' <<<"$protected_details")"
protected_port="$(sed -n '2p' <<<"$protected_details")"
protected_volume="$(sed -n '3p' <<<"$protected_details")"

docker_summary='{"status":"UNKNOWN","containers":[],"protected_runtime_confirmed":null,"protected_volume_present":null}'
if command -v docker >/dev/null 2>&1; then
  docker_args=(--expected-project uvse-api)
  [[ -n "$protected_container" ]] && docker_args+=(--protected-container-name "$protected_container")
  [[ "$protected_port" =~ ^[0-9]{1,5}$ ]] && docker_args+=(--protected-port "$protected_port")
  [[ -n "$protected_volume" ]] && docker_args+=(--protected-volume-name "$protected_volume")
  docker_summary="$(python3 "$helper" docker "${docker_args[@]}")"
fi
echo "docker_resources=$docker_summary"
docker_state="$(summary_state <<<"$docker_summary")"
record_state "$docker_state" "Docker metadata and preserved E2E volume"
protected_runtime="$(python3 -c 'import json,sys; value=json.load(sys.stdin).get("protected_runtime_confirmed"); print("yes" if value is True else "no" if value is False else "unknown")' <<<"$docker_summary" 2>/dev/null || echo unknown)"

package_args=()
for repo in "${repositories[@]}"; do
  [[ "$repo" == unduguvero-workspace ]] && continue
  path="$workspace_root/$repo"
  [[ -d "$path" ]] || continue
  while IFS= read -r package_file; do
    [[ -n "$package_file" ]] && package_args+=(--package "$package_file")
  done < <(rg --files -g package.json "$path" 2>/dev/null || true)
done
adb_server_port=""
if command -v pgrep >/dev/null 2>&1 && pgrep -x adb >/dev/null 2>&1; then
  adb_server_port="${ADB_SERVER_PORT:-5037}"
fi
port_args=(--root-makefile "$workspace_root/Makefile" --android-helper "$repo_root/root-files/scripts/android-device.sh")
for compose_summary in "$compose_standard" "$compose_e2e"; do
  port_args+=(--compose-summary "$compose_summary")
done
for package_arg in "${package_args[@]}"; do port_args+=("$package_arg"); done
if [[ "$adb_server_port" =~ ^[0-9]{1,5}$ ]]; then port_args+=(--adb-server-port "$adb_server_port"); fi
configured_ports="$(python3 "$helper" ports "${port_args[@]}")"
record_state "$(summary_state <<<"$configured_ports")" "configured ports derived from Compose, Make, Android and package scripts"

if command -v ss >/dev/null 2>&1; then
  ss_output="$(ss -ltnH 2>/dev/null || true)"
  port_summary="$(python3 "$helper" classify-ports --protected-runtime "$protected_runtime" <<JSON
{"configured_ports":$(python3 -c 'import json,sys; print(json.dumps(json.load(sys.stdin).get("configured",[]),separators=(",",":")))' <<<"$configured_ports"),"ss_output":$(python3 -c 'import json,sys; print(json.dumps(sys.stdin.read()))' <<<"$ss_output")}
JSON
)"
  echo "port_summary=$port_summary"
  record_state "$(summary_state <<<"$port_summary")" "configured and occupied development port inventory"
  while IFS= read -r unallocated; do
    [[ -n "$unallocated" ]] && echo "[UNALLOCATED LISTENER] port $unallocated (owner not inferred)"
  done < <(python3 -c 'import json,sys; print("\n".join(map(str,json.load(sys.stdin).get("unallocated",[]))))' <<<"$port_summary")
else
  record_state UNKNOWN "ss unavailable; occupied listeners not inspected"
fi

if command -v pgrep >/dev/null 2>&1; then
  if pgrep -x adb >/dev/null 2>&1; then
    if command -v timeout >/dev/null 2>&1; then
      adb_devices="$(timeout 10s adb devices 2>/dev/null || true)"
    else
      adb_devices="$(adb devices 2>/dev/null || true)"
    fi
    authorized_devices="$(awk 'NR > 1 && $2 == "device" { count++ } END { print count + 0 }' <<<"$adb_devices")"
    echo "authorized_android_devices=$authorized_devices"
    record_state PASSED "existing ADB server inspected without cleanup"
  elif command -v adb >/dev/null 2>&1; then
    record_state UNKNOWN "ADB server is stopped; left stopped"
  else
    record_state UNKNOWN "ADB unavailable"
  fi
else
  record_state UNKNOWN "process inventory tool unavailable for ADB status"
fi

if command -v ps >/dev/null 2>&1; then
  gradle_daemons="$(ps -eo comm,args 2>/dev/null | awk '/[G]radleDaemon/ { count++ } END { print count + 0 }')"
  echo "active_gradle_daemons=$gradle_daemons"
  record_state PASSED "Gradle daemon inventory"
else
  record_state UNKNOWN "process inventory tool unavailable for Gradle status"
fi

if command -v code-review-graph >/dev/null 2>&1; then
  if graph_repositories_raw="$(code-review-graph repos 2>/dev/null)"; then
    graph_roots="$(printf '%s' "$graph_repositories_raw" | python3 "$helper" graph-repositories)"
    graph_ready=yes
  else
    graph_roots='[]'
    graph_ready=no
  fi
else
  graph_roots='[]'
  graph_ready=no
fi

for repo in "${repositories[@]}"; do
  if [[ "$repo" == unduguvero-workspace ]]; then path="$repo_root"; else path="$workspace_root/$repo"; fi
  if [[ "$graph_ready" != yes ]]; then
    graph_status='{"status":"UNKNOWN","registered":null,"expected_sha":"","indexed_sha":null,"current_sha":null}'
  elif [[ ! -d "$path/.git" && ! -f "$path/.git" ]]; then
    graph_status='{"status":"UNKNOWN","registered":null,"expected_sha":"","indexed_sha":null,"current_sha":null}'
  else
    expected_sha="$(git -C "$path" rev-parse HEAD 2>/dev/null || true)"
    expected_root="$(realpath -e -- "$path" 2>/dev/null || true)"
    registered="$(python3 - "$graph_roots" "$expected_root" <<'PY'
import json
import sys
try:
    roots = json.loads(sys.argv[1])
except json.JSONDecodeError:
    roots = []
print("yes" if sys.argv[2] in roots else "no")
PY
)"
    if [[ "$registered" == yes ]]; then
      graph_status_raw="$(code-review-graph status --repo "$path" --json 2>/dev/null || true)"
    else
      graph_status_raw=""
    fi
    graph_status="$(printf '%s' "$graph_status_raw" | python3 "$helper" graph-status --expected-sha "$expected_sha" --registered "$registered")"
  fi
  echo "graph_$repo=$graph_status"
  record_state "$(summary_state <<<"$graph_status")" "independent graph registration and exact indexed SHA: $repo"
done

echo "summary passed=$passed failed=$failed unknown=$unknown skipped=$skipped"
((failed == 0))
