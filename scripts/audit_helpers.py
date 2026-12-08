#!/usr/bin/env python3
"""Sanitize and classify GitHub audit responses without retaining private text."""

from __future__ import annotations

import argparse
import fnmatch
import json
import re
import subprocess
import sys
from pathlib import Path
from pathlib import PurePosixPath
from typing import Any

WORKFLOW_IDENTITY_ALGORITHM = "git-selected-inputs-sha1-v2"
WORKFLOW_IDENTITY_ROOTS = (
    ".github",
    "scripts",
    "root-files",
    "config",
    "schemas",
    "tools",
)
WORKFLOW_IDENTITY_FILENAMES = {
    ".editorconfig", ".flutter-version", ".fvmrc", ".go-version", ".java-version",
    ".npmrc", ".node-version", ".nvmrc", ".python-version", ".ruby-version",
    ".tool-versions", "actionlint.yaml", "app.json", "Cargo.lock", "Cargo.toml",
    "compose.yaml", "compose.yml", "Dockerfile", "eas.json", "go.mod", "go.sum",
    "gradle.properties", "gradlew", "gradlew.bat", "Makefile", "mise.toml",
    "package-lock.json", "package.json", "Pipfile", "Pipfile.lock",
    "pnpm-lock.yaml", "pnpm-workspace.yaml", "poetry.lock", "pyproject.toml",
    "pytest.ini", "ruff.toml", "settings.gradle", "settings.gradle.kts",
    "setup.cfg", "setup.py", "tox.ini", "turbo.json", "uv.lock", "yarn.lock",
    "bun.lock", "bun.lockb", "build.gradle", "build.gradle.kts",
}
WORKFLOW_IDENTITY_CONFIG_PREFIXES = (
    "app.config.", "babel.config.", "Dockerfile.", "eslint.config.", "jest.config.",
    "metro.config.", "playwright.config.", "requirements", "tsconfig", "vitest.config.",
)


def _is_mapping(value: Any) -> bool:
    return isinstance(value, dict)


def _is_workflow_identity_config(path: str) -> bool:
    name = PurePosixPath(path).name
    return (
        name in WORKFLOW_IDENTITY_FILENAMES
        or (name.startswith("requirements") and name.endswith(".txt"))
        or (
            any(name.startswith(prefix) for prefix in WORKFLOW_IDENTITY_CONFIG_PREFIXES)
            and PurePosixPath(name).suffix in {".cjs", ".js", ".json", ".mjs", ".ts"}
        )
        or name.startswith(".eslintrc.")
    )


def _workflow_identity_paths(repo_root: Path, sha: str) -> list[str] | None:
    result = subprocess.run(
        ["git", "-C", str(repo_root), "ls-tree", "-r", "-z", "--name-only", sha],
        check=False,
        capture_output=True,
    )
    if result.returncode != 0:
        return None
    tracked_paths = {
        item.decode("utf-8", errors="surrogateescape")
        for item in result.stdout.split(b"\0")
        if item
    }
    inputs = {
        root for root in WORKFLOW_IDENTITY_ROOTS
        if any(path == root or path.startswith(f"{root}/") for path in tracked_paths)
    }
    for path in tracked_paths:
        parts = PurePosixPath(path).parts
        if _is_workflow_identity_config(path):
            inputs.add(path)
        if path.startswith("policy/") and path != "policy/workflow-expectations.json":
            inputs.add(path)
        for index, part in enumerate(parts[:-1]):
            if part in {"test", "tests", "__tests__", "android", "gradle"}:
                inputs.add("/".join(parts[: index + 1]))
    return sorted(
        path for path in inputs
        if not any(path.startswith(f"{root}/") for root in inputs if path != root)
    )


def workflow_content_identity(repo_root: Path, sha: str) -> dict[str, Any] | None:
    if not re.fullmatch(r"[0-9a-f]{40}", sha):
        return None
    commit = subprocess.run(
        ["git", "-C", str(repo_root), "cat-file", "-e", f"{sha}^{{commit}}"],
        check=False,
        capture_output=True,
    )
    if commit.returncode != 0:
        return None
    paths = _workflow_identity_paths(repo_root, sha)
    if paths is None:
        return None
    inputs: list[dict[str, str | None]] = []
    for path in paths:
        result = subprocess.run(
            ["git", "-C", str(repo_root), "rev-parse", "--verify", f"{sha}:{path}"],
            check=False,
            capture_output=True,
            text=True,
        )
        object_id = result.stdout.strip() if result.returncode == 0 else None
        if object_id is not None and not re.fullmatch(r"[0-9a-f]{40}", object_id):
            return None
        inputs.append({"path": path, "object_id": object_id})
    return {"algorithm": WORKFLOW_IDENTITY_ALGORITHM, "inputs": inputs}


def pull_request_merge_identity(
    repo_root: Path,
    number: int,
    base_sha: str,
    head_sha: str,
) -> dict[str, Any] | None:
    if (
        not isinstance(number, int)
        or isinstance(number, bool)
        or number < 1
        or not re.fullmatch(r"[0-9a-f]{40}", base_sha)
        or not re.fullmatch(r"[0-9a-f]{40}", head_sha)
    ):
        return None
    local_ref = (
        f"refs/audit-pr-workflow-policy/pull/{number}/{base_sha}/{head_sha}"
    )
    fetched = subprocess.run(
        [
            "git", "-C", str(repo_root), "fetch", "--no-tags",
            "--no-write-fetch-head", "origin",
            f"+refs/pull/{number}/merge:{local_ref}",
        ],
        check=False,
        capture_output=True,
    )
    if fetched.returncode != 0:
        return None
    merge_result = subprocess.run(
        ["git", "-C", str(repo_root), "rev-parse", "--verify", f"{local_ref}^{{commit}}"],
        check=False,
        capture_output=True,
        text=True,
    )
    merge_sha = merge_result.stdout.strip()
    if merge_result.returncode != 0 or not re.fullmatch(r"[0-9a-f]{40}", merge_sha):
        return None
    parents_result = subprocess.run(
        ["git", "-C", str(repo_root), "rev-list", "--parents", "-n", "1", merge_sha],
        check=False,
        capture_output=True,
        text=True,
    )
    parents = parents_result.stdout.split()
    if (
        parents_result.returncode != 0
        or parents != [merge_sha, base_sha, head_sha]
    ):
        return None
    identity = workflow_content_identity(repo_root, merge_sha)
    if identity is None:
        return None
    return {
        "pull_request_number": number,
        "base_sha": base_sha,
        "head_sha": head_sha,
        "merge_sha": merge_sha,
        "workflow_identity": identity,
    }


def collect_pull_request_merge_identities(
    repo_root: Path,
    pull_requests: Any,
    ref: str,
    expected_sha: str,
) -> dict[str, dict[str, Any]]:
    sources: dict[str, dict[str, Any]] = {}
    if not isinstance(pull_requests, list):
        return sources
    branch = ref.removeprefix("refs/heads/")
    for item in pull_requests:
        if not _is_mapping(item):
            continue
        base_ref = item.get("baseRefName")
        base_sha = item.get("baseRefOid")
        head_sha = item.get("headRefOid")
        number = item.get("number")
        if (
            base_ref != branch
            or base_sha != expected_sha
            or not isinstance(number, int)
            or isinstance(number, bool)
            or not isinstance(head_sha, str)
        ):
            continue
        source = pull_request_merge_identity(
            repo_root, number, expected_sha, head_sha
        )
        if source is not None:
            sources[str(number)] = source
    return sources


def _valid_workflow_content_identity(value: Any) -> bool:
    if (
        not _is_mapping(value)
        or value.get("algorithm") != WORKFLOW_IDENTITY_ALGORITHM
    ):
        return False
    inputs = value.get("inputs")
    if not isinstance(inputs, list) or not inputs or len(inputs) > 2048:
        return False
    paths: list[str] = []
    for item in inputs:
        if not _is_mapping(item) or not isinstance(item.get("path"), str):
            return False
        path = item["path"]
        if (
            not path
            or PurePosixPath(path).is_absolute()
            or ".." in PurePosixPath(path).parts
            or path in paths
        ):
            return False
        object_id = item.get("object_id")
        if object_id is not None and (
            not isinstance(object_id, str)
            or not re.fullmatch(r"[0-9a-f]{40}", object_id)
        ):
            return False
        paths.append(path)
    return paths == sorted(paths)


def _has_complete_collection(response: Any, key: str) -> bool:
    if not _is_mapping(response) or not isinstance(response.get(key), list):
        return False
    total_count = response.get("total_count")
    return isinstance(total_count, int) and total_count == len(response[key])


def _normalize_ref(ref: str) -> str | None:
    if not ref or not isinstance(ref, str):
        return None
    if ref.startswith("refs/heads/") or ref.startswith("refs/tags/"):
        return ref
    if ref.startswith("refs/"):
        return None
    return f"refs/heads/{ref}"


def _matches_ref_pattern(pattern: Any, actual_ref: str) -> bool | None:
    if not isinstance(pattern, str) or not pattern.strip():
        return None
    if pattern == "~DEFAULT_BRANCH":
        return actual_ref == "refs/heads/main"
    if pattern == "~ALL":
        return actual_ref.startswith("refs/heads/")
    if pattern.startswith("~") or "[" in pattern or "]" in pattern or "\\" in pattern:
        return None
    normalized_pattern = _normalize_ref(pattern)
    if normalized_pattern is None:
        return None
    if not re.fullmatch(r"[A-Za-z0-9._/-]+(?:[*?][A-Za-z0-9._/*?-]*)*", normalized_pattern):
        return None
    return fnmatch.fnmatchcase(actual_ref, normalized_pattern)


def _ruleset_applies_to_ref(item: dict[str, Any], actual_ref: str) -> bool | None:
    if item.get("target") != "branch":
        return False if item.get("target") == "tag" else None
    conditions = item.get("conditions")
    if not _is_mapping(conditions) or set(conditions) != {"ref_name"}:
        return None
    ref_name = conditions.get("ref_name")
    if not _is_mapping(ref_name) or set(ref_name) != {"include", "exclude"}:
        return None
    includes = ref_name.get("include")
    excludes = ref_name.get("exclude")
    if (
        not isinstance(includes, list)
        or not includes
        or not isinstance(excludes, list)
    ):
        return None
    include_matches = [_matches_ref_pattern(pattern, actual_ref) for pattern in includes]
    exclude_matches = [_matches_ref_pattern(pattern, actual_ref) for pattern in excludes]
    if any(match is None for match in include_matches + exclude_matches):
        return None
    return any(include_matches) and not any(exclude_matches)


def _is_valid_workflow_run(item: Any) -> bool:
    return (
        _is_mapping(item)
        and isinstance(item.get("id"), int)
        and isinstance(item.get("workflow_id"), int)
        and isinstance(item.get("head_branch"), str)
        and isinstance(item.get("head_sha"), str)
        and isinstance(item.get("status"), str)
        and (
            item.get("conclusion") is None
            or isinstance(item.get("conclusion"), str)
        )
    )


def _run_matches_pull_request(run: dict[str, Any], pull_request: dict[str, Any]) -> bool:
    associations = run.get("pull_requests")
    if not isinstance(associations, list):
        return False
    for association in associations:
        if not _is_mapping(association):
            continue
        base = association.get("base")
        head = association.get("head")
        if not _is_mapping(base) or not _is_mapping(head):
            continue
        if (
            association.get("number") == pull_request["number"]
            and base.get("ref") == pull_request["base"]
            and base.get("sha") == pull_request["base_sha"]
            and head.get("ref") == pull_request["head"]
            and head.get("sha") == pull_request["head_sha"]
        ):
            return True
    return False


def merge_paginated_collection(pages: Any, key: str) -> dict[str, Any]:
    if not isinstance(pages, list) or not pages:
        return {"total_count": None, key: []}
    total_count: int | None = None
    items: list[Any] = []
    seen_ids: set[int | str] = set()
    invalid = False
    for page in pages:
        if not _is_mapping(page) or not isinstance(page.get(key), list):
            return {"total_count": None, key: []}
        page_total = page.get("total_count")
        if not isinstance(page_total, int) or page_total < 0:
            invalid = True
        elif total_count is None:
            total_count = page_total
        elif page_total != total_count:
            invalid = True
        for item in page[key]:
            if not _is_mapping(item) or not isinstance(item.get("id"), int):
                invalid = True
            else:
                item_id = item["id"]
                if item_id in seen_ids:
                    invalid = True
                seen_ids.add(item_id)
            items.append(item)
    if total_count != len(items):
        invalid = True
    return {
        "total_count": None if invalid else total_count,
        key: items,
    }


def summarize_repository_metadata(
    response: Any,
    *,
    expected_owner: str = "unduguvero",
    expected_default_branch: str = "main",
) -> dict[str, Any]:
    if not _is_mapping(response):
        return {"status": "UNKNOWN", "owner": None, "default_branch": None}
    owner_obj = response.get("owner")
    owner = owner_obj.get("login") if _is_mapping(owner_obj) else None
    default_branch = response.get("default_branch")
    if not isinstance(owner, str) or not isinstance(default_branch, str):
        return {"status": "UNKNOWN", "owner": owner, "default_branch": default_branch}
    status = "PASSED" if owner == expected_owner and default_branch == expected_default_branch else "FAILED"
    return {"status": status, "owner": owner, "default_branch": default_branch}


def _pull_request_row(item: Any) -> dict[str, Any] | None:
    if not _is_mapping(item):
        return None
    head = item.get("headRefName")
    base = item.get("baseRefName")
    if head is None and _is_mapping(item.get("head")):
        head = item["head"].get("ref")
    if base is None and _is_mapping(item.get("base")):
        base = item["base"].get("ref")
    number = item.get("number")
    if not isinstance(number, int) or not isinstance(head, str) or not isinstance(base, str):
        return None
    checks = _summarize_check_rollup(item.get("statusCheckRollup", item.get("status_check_rollup")))
    return {
        "number": number,
        "base": base,
        "head": head,
        "draft": item.get("isDraft", item.get("draft")),
        "review_decision": item.get("reviewDecision", item.get("review_decision")) or "UNKNOWN",
        "checks": checks,
    }


def _summarize_check_rollup(value: Any) -> dict[str, Any]:
    if not isinstance(value, list) or not value:
        return {"status": "UNKNOWN", "checks": []}
    checks = []
    failed_conclusions = {"failure", "error", "timed_out", "cancelled", "action_required"}
    failed = False
    unknown = False
    for item in value:
        if not _is_mapping(item):
            unknown = True
            continue
        name = item.get("name") or item.get("context") or "UNKNOWN"
        raw_status = item.get("status") or item.get("state") or "UNKNOWN"
        raw_conclusion = item.get("conclusion")
        status = str(raw_status).lower()
        conclusion = str(raw_conclusion).lower() if raw_conclusion is not None else None
        if status == "completed" or status in {"success", "failure", "error"}:
            status = "completed"
        if conclusion is None and str(raw_status).lower() in {"success", "failure", "error"}:
            conclusion = str(raw_status).lower()
        checks.append({"name": name if isinstance(name, str) else "UNKNOWN", "status": status, "conclusion": conclusion})
        if conclusion in failed_conclusions:
            failed = True
        elif status != "completed" or conclusion != "success":
            unknown = True
    result_status = "FAILED" if failed else "UNKNOWN" if unknown or not checks else "PASSED"
    return {"status": result_status, "checks": checks}


def summarize_pull_requests(
    open_pull_requests: Any,
    merged_pull_requests: Any,
) -> dict[str, Any]:
    if not isinstance(open_pull_requests, list) or not isinstance(merged_pull_requests, list):
        return {"status": "UNKNOWN", "open": [], "merged": []}
    open_items = [_pull_request_row(item) for item in open_pull_requests]
    merged_items = [_pull_request_row(item) for item in merged_pull_requests]
    if any(item is None for item in open_items + merged_items):
        return {"status": "UNKNOWN", "open": [], "merged": []}
    open_checks = [item["checks"]["status"] for item in open_items if item is not None]
    status = "FAILED" if "FAILED" in open_checks else "UNKNOWN" if "UNKNOWN" in open_checks else "PASSED"
    return {"status": status, "open": open_items, "merged": merged_items}


def summarize_branch_governance(
    protection: Any,
    rulesets: Any,
    *,
    actual_ref: str = "main",
) -> dict[str, Any]:
    protection_evidence_complete = False
    if _is_mapping(protection) and isinstance(protection.get("required_status_checks"), dict):
        required = protection["required_status_checks"]
        protection_status = "PASSED"
        contexts = required.get("contexts", [])
        checks = required.get("checks", [])
        if not isinstance(contexts, list) or not isinstance(checks, list):
            protection_status = "UNKNOWN"
            contexts = []
            checks = []
        else:
            protection_evidence_complete = True
        if any(not isinstance(value, str) or not value.strip() for value in contexts):
            protection_evidence_complete = False
        if any(
            not _is_mapping(value)
            or not isinstance(value.get("context"), str)
            or not value["context"].strip()
            for value in checks
        ):
            protection_evidence_complete = False
        required_checks = sorted({
            value for value in contexts if isinstance(value, str) and value.strip()
        } | {
            value.get("context") for value in checks
            if _is_mapping(value) and isinstance(value.get("context"), str) and value["context"].strip()
        })
        strict = required.get("strict")
    elif _is_mapping(protection) and "required_status_checks" in protection:
        protection_status = "PASSED"
        required_checks = []
        strict = False
        protection_evidence_complete = True
    else:
        protection_status = "UNKNOWN"
        required_checks = []
        strict = None

    collection_complete = True
    effective_ruleset_checks: set[str] = set()
    if _is_mapping(rulesets):
        collection_complete = _has_complete_collection(rulesets, "rulesets")
        rulesets = rulesets.get("rulesets")
    if isinstance(rulesets, list):
        ruleset_summaries = []
        ruleset_evidence_complete = collection_complete
        normalized_actual_ref = _normalize_ref(actual_ref)
        if normalized_actual_ref is None:
            ruleset_evidence_complete = False
        for item in rulesets:
            if not _is_mapping(item) or not isinstance(item.get("id"), int):
                ruleset_evidence_complete = False
                continue
            target = item.get("target")
            enforcement = item.get("enforcement")
            if target not in {"branch", "tag"} or enforcement not in {
                "active", "evaluate", "disabled",
            }:
                ruleset_evidence_complete = False
            applies = (
                _ruleset_applies_to_ref(item, normalized_actual_ref)
                if normalized_actual_ref is not None and target == "branch"
                else False if target == "tag"
                else None
            )
            if applies is None:
                ruleset_evidence_complete = False
            rules = item.get("rules")
            required_from_rules = set()
            if isinstance(rules, list):
                for rule in rules:
                    if not _is_mapping(rule):
                        ruleset_evidence_complete = False
                        continue
                    if rule.get("type") != "required_status_checks":
                        continue
                    parameters = rule.get("parameters")
                    checks = parameters.get("required_status_checks") if _is_mapping(parameters) else None
                    if isinstance(checks, list):
                        if any(
                            not _is_mapping(check)
                            or not isinstance(check.get("context"), str)
                            or not check["context"].strip()
                            for check in checks
                        ):
                            ruleset_evidence_complete = False
                        rule_checks = {
                            check.get("context") for check in checks
                            if _is_mapping(check)
                            and isinstance(check.get("context"), str)
                            and check["context"].strip()
                        }
                        required_from_rules.update(rule_checks)
                        if applies is True and enforcement == "active":
                            effective_ruleset_checks.update(rule_checks)
                    else:
                        ruleset_evidence_complete = False
            else:
                ruleset_evidence_complete = False
            ruleset_summaries.append({
                "id": item["id"],
                "target": target if isinstance(target, str) else "UNKNOWN",
                "enforcement": enforcement if isinstance(enforcement, str) else "UNKNOWN",
                "rules_available": isinstance(rules, list),
                "required_checks": sorted(required_from_rules),
            })
        ruleset_summaries.sort(key=lambda item: item["id"])
        ruleset_status = "PASSED" if ruleset_evidence_complete else "UNKNOWN"
        ruleset_ids = [item["id"] for item in ruleset_summaries]
        ruleset_count = len(rulesets)
    else:
        ruleset_status = "UNKNOWN"
        ruleset_evidence_complete = False
        ruleset_ids = []
        ruleset_count = None
        ruleset_summaries = []

    required_checks = sorted(set(required_checks) | {
        check
        for check in effective_ruleset_checks
    })
    evidence_status = (
        "PASSED"
        if protection_evidence_complete and ruleset_evidence_complete
        else "UNKNOWN"
    )
    if evidence_status != "PASSED":
        compliance_status = "UNKNOWN"
    elif not required_checks:
        compliance_status = "FAILED"
    else:
        compliance_status = "PASSED"
    return {
        "status": compliance_status,
        "evidence_status": evidence_status,
        "compliance_status": compliance_status,
        "protection_status": protection_status,
        "required_checks": required_checks,
        "strict": strict,
        "ruleset_status": ruleset_status,
        "ruleset_count": ruleset_count,
        "ruleset_ids": ruleset_ids,
        "rulesets": ruleset_summaries,
    }


def summarize_commit_checks(
    status_response: Any,
    check_runs_response: Any,
) -> dict[str, Any]:
    if not _is_mapping(status_response) or not _is_mapping(check_runs_response):
        return {"status": "UNKNOWN", "combined_status": None, "checks": []}
    combined = status_response.get("state")
    statuses = status_response.get("statuses")
    check_runs = check_runs_response.get("check_runs")
    if not isinstance(statuses, list) or not isinstance(check_runs, list):
        return {"status": "UNKNOWN", "combined_status": combined, "checks": []}
    checks: list[dict[str, Any]] = []
    malformed = not _has_complete_collection(check_runs_response, "check_runs")
    for item in statuses:
        if not _is_mapping(item):
            malformed = True
            continue
        name = item.get("context")
        state = item.get("state")
        if not isinstance(name, str) or not name or not isinstance(state, str):
            malformed = True
        checks.append({
            "name": name if isinstance(name, str) and name else "UNKNOWN",
            "status": "completed" if state in {"success", "failure", "error"} else "in_progress",
            "conclusion": state,
        })
    for item in check_runs:
        if not _is_mapping(item):
            malformed = True
            continue
        name = item.get("name")
        status = item.get("status")
        conclusion = item.get("conclusion")
        if (
            not isinstance(item.get("id"), int)
            or not isinstance(name, str)
            or not name
            or not isinstance(status, str)
            or (conclusion is not None and not isinstance(conclusion, str))
        ):
            malformed = True
        checks.append({
            "name": name if isinstance(name, str) and name else "UNKNOWN",
            "status": status if isinstance(status, str) else "UNKNOWN",
            "conclusion": conclusion,
        })
    failed_conclusions = {"failure", "error", "timed_out", "cancelled", "action_required"}
    if combined in {"failure", "error"} or any(item["conclusion"] in failed_conclusions for item in checks):
        state = "FAILED"
    elif (
        malformed
        or combined not in {"success", "pending"}
        or combined == "pending"
        or not checks
        or any(
        item["status"] != "completed" or item["conclusion"] is None
        for item in checks
        )
        or any(
            item["status"] == "completed" and item["conclusion"] != "success"
            for item in checks
        )
    ):
        state = "UNKNOWN"
    else:
        state = "PASSED"
    return {"status": state, "combined_status": combined, "checks": checks}


def exact_main_runs(runs_response: Any, expected_sha: str) -> list[dict[str, Any]]:
    if not _has_complete_collection(runs_response, "workflow_runs"):
        return []
    if any(not _is_valid_workflow_run(item) for item in runs_response["workflow_runs"]):
        return []
    candidates = [
        item for item in runs_response["workflow_runs"]
        if _is_mapping(item)
        and item.get("head_sha") == expected_sha
        and item.get("head_branch") == "main"
    ]
    candidates.sort(key=lambda item: str(item.get("created_at") or ""), reverse=True)
    selected: dict[str, dict[str, Any]] = {}
    for item in candidates:
        workflow_id = item.get("workflow_id")
        key = str(workflow_id) if workflow_id is not None else f"run:{item.get('id')}"
        selected.setdefault(key, item)
    return list(selected.values())


def summarize_exact_main_workflows(
    runs_response: Any,
    jobs_by_run: Any,
    expected_sha: str,
    workflows_response: Any = None,
) -> dict[str, Any]:
    if not _is_mapping(workflows_response) or not isinstance(workflows_response.get("workflows"), list):
        return {
            "status": "UNKNOWN",
            "evidence_status": "UNKNOWN",
            "compliance_status": "UNKNOWN",
            "expected_workflows": [],
            "missing_workflows": [],
            "runs": [],
        }

    expected_workflows: list[dict[str, Any]] = []
    inventory_unknown = False
    for workflow in workflows_response["workflows"]:
        if not _is_mapping(workflow):
            inventory_unknown = True
            continue
        workflow_id = workflow.get("id")
        name = workflow.get("name")
        state = workflow.get("state")
        if not isinstance(workflow_id, int) or not isinstance(name, str) or not isinstance(state, str):
            inventory_unknown = True
            continue
        if state not in {"active", "disabled_manually", "disabled_inactivity"}:
            inventory_unknown = True
            continue
        if state == "active":
            expected_workflows.append({"id": workflow_id, "name": name})

    total_count = workflows_response.get("total_count")
    if (
        inventory_unknown
        or not isinstance(total_count, int)
        or total_count != len(workflows_response["workflows"])
        or not _has_complete_collection(runs_response, "workflow_runs")
        or any(not _is_valid_workflow_run(run) for run in runs_response["workflow_runs"])
    ):
        return {
            "status": "UNKNOWN",
            "evidence_status": "UNKNOWN",
            "compliance_status": "UNKNOWN",
            "expected_workflows": expected_workflows,
            "missing_workflows": [],
            "runs": [],
        }

    runs = exact_main_runs(runs_response, expected_sha)
    if not _is_mapping(jobs_by_run):
        jobs_by_run = {}
    result_runs: list[dict[str, Any]] = []
    failed = False
    compliance_unknown = False
    evidence_unknown = any(
        not _is_mapping(run) for run in runs_response["workflow_runs"]
    )
    runs_by_workflow: dict[int, dict[str, Any]] = {}
    for item in runs:
        workflow_id = item.get("workflow_id")
        if isinstance(workflow_id, int):
            runs_by_workflow.setdefault(workflow_id, item)

    missing_workflows = [
        {"id": workflow["id"], "name": workflow["name"]}
        for workflow in expected_workflows
        if workflow["id"] not in runs_by_workflow
    ]
    if missing_workflows or not expected_workflows:
        failed = True

    failed_conclusions = {"failure", "cancelled", "timed_out", "action_required"}
    for workflow in expected_workflows:
        item = runs_by_workflow.get(workflow["id"])
        if item is None:
            continue
        run_id = item.get("id")
        jobs_response = jobs_by_run.get(str(run_id), jobs_by_run.get(run_id))
        jobs_available = _is_mapping(jobs_response) and isinstance(jobs_response.get("jobs"), list)
        jobs_complete = (
            jobs_available
            and isinstance(jobs_response.get("total_count"), int)
            and jobs_response["total_count"] == len(jobs_response["jobs"])
        )
        jobs: list[dict[str, Any]] = []
        if jobs_available:
            raw_jobs = jobs_response["jobs"]
            if not jobs_complete:
                evidence_unknown = True
                compliance_unknown = True
            for job in raw_jobs:
                if _is_mapping(job):
                    jobs.append({
                        "name": job.get("name") or "UNKNOWN",
                        "status": job.get("status") or "UNKNOWN",
                        "conclusion": job.get("conclusion"),
                    })
                    if not job.get("status") or job.get("conclusion") is None:
                        evidence_unknown = True
                else:
                    evidence_unknown = True
        else:
            raw_jobs = []
            evidence_unknown = True
            compliance_unknown = True
        run_conclusion = item.get("conclusion")
        run_status = item.get("status") or "UNKNOWN"
        if (
            run_conclusion in failed_conclusions
            or any(job["conclusion"] in failed_conclusions for job in jobs)
        ):
            failed = True
        if jobs_complete and not raw_jobs:
            failed = True
        if (
            run_status != "completed"
            or run_conclusion not in {"success", *failed_conclusions}
            or any(
                job["status"] != "completed"
                or job["conclusion"] not in {"success", *failed_conclusions}
                for job in jobs
            )
        ):
            compliance_unknown = True
        result_runs.append({
            "id": run_id,
            "workflow_id": item.get("workflow_id"),
            "name": item.get("name") or workflow["name"],
            "head_sha": item.get("head_sha"),
            "head_branch": item.get("head_branch"),
            "status": run_status,
            "conclusion": run_conclusion,
            "jobs": jobs,
        })
    evidence_status = "UNKNOWN" if evidence_unknown else "PASSED"
    if failed:
        compliance_status = "FAILED"
    elif compliance_unknown or evidence_unknown:
        compliance_status = "UNKNOWN"
    else:
        compliance_status = "PASSED"
    return {
        "status": compliance_status,
        "evidence_status": evidence_status,
        "compliance_status": compliance_status,
        "expected_workflows": expected_workflows,
        "missing_workflows": missing_workflows,
        "runs": result_runs,
    }


def _authorized_pull_request_source_matches(
    entry: dict[str, Any],
    pull_request: dict[str, Any],
) -> bool | None:
    declarations = entry.get("authorized_pull_request_identities", [])
    if not isinstance(declarations, list):
        return None
    by_number: dict[int, dict[str, Any]] = {}
    for declaration in declarations:
        if (
            not _is_mapping(declaration)
            or not isinstance(declaration.get("number"), int)
            or not re.fullmatch(r"[0-9a-f]{40}", str(declaration.get("base_sha", "")))
            or not re.fullmatch(r"[0-9a-f]{40}", str(declaration.get("head_sha", "")))
            or not re.fullmatch(r"[0-9a-f]{40}", str(declaration.get("merge_sha", "")))
            or not _valid_workflow_content_identity(declaration.get("workflow_identity"))
        ):
            return None
        number = declaration["number"]
        if number in by_number:
            return None
        by_number[number] = declaration
    declaration = by_number.get(pull_request["number"])
    return declaration is not None and (
        declaration.get("base_sha") == pull_request["base_sha"]
        and declaration.get("head_sha") == pull_request["head_sha"]
        and declaration.get("merge_sha") == pull_request["merge_sha"]
        and declaration.get("workflow_identity")
        == pull_request["workflow_identity"]
    )


def summarize_declared_workflow_policy(
    runs_response: Any,
    jobs_by_run: Any,
    expected_sha: str,
    workflows_response: Any,
    policy: Any,
    owner_repo: str,
    actual_ref: str,
    events: list[str],
    pull_requests: Any = None,
    source_identity: Any = None,
    pull_request_sources: Any = None,
    pull_requests_complete: bool = True,
) -> dict[str, Any]:
    unknown = {
        "status": "UNKNOWN",
        "evidence_status": "UNKNOWN",
        "compliance_status": "UNKNOWN",
        "event_results": {},
        "reason": "workflow evidence or declared policy is unavailable",
    }
    if (
        not _is_mapping(policy)
        or not isinstance(policy.get("entries"), list)
        or not isinstance(owner_repo, str)
        or not isinstance(actual_ref, str)
        or not re.fullmatch(r"[0-9a-f]{40}", expected_sha)
        or not isinstance(events, list)
        or not events
    ):
        return unknown
    if (
        not _has_complete_collection(runs_response, "workflow_runs")
        or any(not _is_valid_workflow_run(run) for run in runs_response["workflow_runs"])
        or any(
            run.get("head_sha") == expected_sha
            and run.get("head_branch") == actual_ref.removeprefix("refs/heads/")
            and not isinstance(run.get("event"), str)
            for run in runs_response["workflow_runs"]
        )
        or not _is_mapping(workflows_response)
        or not _has_complete_collection(workflows_response, "workflows")
    ):
        return unknown

    workflow_by_path: dict[str, dict[str, Any]] = {}
    expected_workflows: list[dict[str, Any]] = []
    missing_workflows: list[dict[str, Any]] = []
    result_runs: list[dict[str, Any]] = []
    for workflow in workflows_response["workflows"]:
        if (
            not _is_mapping(workflow)
            or not isinstance(workflow.get("id"), int)
            or not isinstance(workflow.get("path"), str)
            or not isinstance(workflow.get("name"), str)
            or not isinstance(workflow.get("state"), str)
        ):
            return unknown
        if workflow["path"] in workflow_by_path:
            return unknown
        workflow_by_path[workflow["path"]] = workflow

    if not _is_mapping(jobs_by_run):
        jobs_by_run = {}
    event_results: dict[str, dict[str, Any]] = {}
    for event in events:
        target_pull_requests: list[dict[str, Any]] = []
        stale_pull_requests: list[int] = []
        unknown_pr_source = False
        if event == "pull_request":
            branch = actual_ref.removeprefix("refs/heads/")
            if pull_requests_complete is not True:
                event_results[event] = {
                    "status": "UNKNOWN",
                    "reason": "open pull request inventory is incomplete",
                }
                continue
            if not isinstance(pull_requests, list):
                event_results[event] = {
                    "status": "UNKNOWN",
                    "reason": "open pull request base evidence is unavailable",
                }
                continue
            for item in pull_requests:
                if not _is_mapping(item):
                    event_results[event] = {
                        "status": "UNKNOWN",
                        "reason": "open pull request metadata is incomplete",
                    }
                    break
                base_ref = item.get("baseRefName")
                if not isinstance(base_ref, str):
                    event_results[event] = {
                        "status": "UNKNOWN",
                        "reason": "open pull request base ref is unavailable",
                    }
                    break
                if base_ref != branch:
                    continue
                base_sha = item.get("baseRefOid")
                head_ref = item.get("headRefName")
                head_sha = item.get("headRefOid")
                number = item.get("number")
                if (
                    not isinstance(number, int)
                    or isinstance(number, bool)
                    or not isinstance(base_sha, str)
                    or not isinstance(head_ref, str)
                    or not isinstance(head_sha, str)
                    or not re.fullmatch(r"[0-9a-f]{40}", base_sha)
                    or not re.fullmatch(r"[0-9a-f]{40}", head_sha)
                ):
                    event_results[event] = {
                        "status": "UNKNOWN",
                        "reason": "open pull request base or head SHA is unavailable",
                    }
                    break
                if base_sha != expected_sha:
                    stale_pull_requests.append(number)
                    continue
                target_pull_requests.append({
                    "number": number,
                    "base": base_ref,
                    "base_sha": base_sha,
                    "head": head_ref,
                    "head_sha": head_sha,
                })
            if event in event_results:
                continue
            sources_by_number = (
                pull_request_sources if _is_mapping(pull_request_sources) else {}
            )
            for target_pr in target_pull_requests:
                source = sources_by_number.get(str(target_pr["number"]))
                if (
                    not _is_mapping(source)
                    or source.get("pull_request_number") != target_pr["number"]
                    or source.get("base_sha") != target_pr["base_sha"]
                    or source.get("head_sha") != target_pr["head_sha"]
                    or not isinstance(source.get("merge_sha"), str)
                    or not re.fullmatch(r"[0-9a-f]{40}", source["merge_sha"])
                    or not _valid_workflow_content_identity(source.get("workflow_identity"))
                ):
                    unknown_pr_source = True
                    continue
                target_pr["merge_sha"] = source["merge_sha"]
                target_pr["workflow_identity"] = source["workflow_identity"]
            if not target_pull_requests:
                if stale_pull_requests:
                    event_results[event] = {
                        "status": "UNKNOWN",
                        "reason": "open pull request base SHA differs from the audited ref SHA",
                        "stale_pull_requests": stale_pull_requests,
                    }
                else:
                    event_results[event] = {
                        "status": "SKIPPED",
                        "reason": "no open pull requests target this ref",
                    }
                continue

        entry = next(
            (
                item for item in policy["entries"]
                if _is_mapping(item)
                and item.get("owner_repo") == owner_repo
                and item.get("ref") == actual_ref
                and item.get("event") == event
            ),
            None,
        )
        if not _is_mapping(entry):
            event_results[event] = {
                "status": "UNKNOWN",
                "reason": "policy key is missing",
            }
            continue
        if not _valid_workflow_content_identity(source_identity):
            event_results[event] = {
                "status": "UNKNOWN",
                "reason": "workflow source-content identity is unavailable or invalid",
            }
            continue
        if entry.get("workflow_identity") != source_identity:
            event_results[event] = {
                "status": "UNKNOWN",
                "reason": "workflow content or referenced-input identity differs from policy",
            }
            continue
        source_status = entry.get("source_status")
        if source_status == "inapplicable":
            exact = []
            if event == "pull_request":
                exact = [
                    run for run in runs_response["workflow_runs"]
                    if run.get("event") == event
                    and any(
                        _run_matches_pull_request(run, pull_request)
                        for pull_request in target_pull_requests
                    )
                ]
            else:
                exact = [
                    run for run in runs_response["workflow_runs"]
                    if run.get("head_sha") == expected_sha
                    and run.get("head_branch") == actual_ref.removeprefix("refs/heads/")
                    and run.get("event") == event
                ]
            event_results[event] = {
                "status": "FAILED" if exact else "UNKNOWN" if unknown_pr_source else "SKIPPED",
                "reason": (
                    "workflow run exists for a source-confirmed inapplicable key"
                    if exact
                    else "pull-request merge-source identity is incomplete"
                    if unknown_pr_source
                    else "source policy establishes no applicable workflow"
                ),
                "pull_request_sources": [
                    {
                        "number": item["number"],
                        "base_sha": item["base_sha"],
                        "head_sha": item["head_sha"],
                        **(
                            {"merge_sha": item["merge_sha"]}
                            if isinstance(item.get("merge_sha"), str)
                            else {}
                        ),
                    }
                    for item in target_pull_requests
                ],
            }
            continue
        if source_status != "established":
            event_results[event] = {
                "status": "UNKNOWN",
                "reason": "workflow/job source policy is unestablished",
            }
            continue
        expected = entry.get("workflows")
        if not isinstance(expected, list) or not expected:
            event_results[event] = {
                "status": "UNKNOWN",
                "reason": "established policy has no expected workflows",
            }
            continue
        if event == "workflow_dispatch":
            exact_dispatch_runs = [
                run for run in runs_response["workflow_runs"]
                if run.get("head_sha") == expected_sha
                and run.get("head_branch") == actual_ref.removeprefix("refs/heads/")
                and run.get("event") == event
            ]
            if not exact_dispatch_runs:
                event_results[event] = {
                    "status": "SKIPPED",
                    "reason": "no manual dispatch was recorded for the audited source",
                }
                continue

        failures: list[str] = []
        evidence_unknown = bool(stale_pull_requests) or unknown_pr_source
        if event == "pull_request":
            for target_pr in target_pull_requests:
                if "workflow_identity" not in target_pr:
                    continue
                if target_pr["workflow_identity"] == source_identity:
                    continue
                authorized = _authorized_pull_request_source_matches(entry, target_pr)
                if authorized is None:
                    evidence_unknown = True
                elif not authorized:
                    failures.append(
                        "tested workflow/input identity differs from the target branch "
                        f"and is not authorized for PR #{target_pr['number']}"
                    )
        seen_workflow_ids: set[int] = set()
        for expected_workflow in expected:
            if not _is_mapping(expected_workflow):
                evidence_unknown = True
                continue
            path = expected_workflow.get("path")
            name = expected_workflow.get("name")
            required_jobs = expected_workflow.get("jobs")
            conditional_jobs = expected_workflow.get("conditional_jobs", [])
            conditional_job_patterns = expected_workflow.get("conditional_job_patterns", [])
            if (
                not isinstance(path, str)
                or not isinstance(name, str)
                or not isinstance(required_jobs, list)
                or not all(isinstance(job, str) and job for job in required_jobs)
                or not isinstance(conditional_jobs, list)
                or not all(isinstance(job, str) and job for job in conditional_jobs)
                or not isinstance(conditional_job_patterns, list)
                or not all(
                    isinstance(pattern, str) and pattern
                    for pattern in conditional_job_patterns
                )
            ):
                evidence_unknown = True
                continue
            live_workflow = workflow_by_path.get(path)
            if live_workflow is None:
                failures.append(f"missing expected workflow {path}")
                missing_workflows.append({"id": None, "name": name})
                continue
            workflow_id = live_workflow["id"]
            if not any(item["id"] == workflow_id for item in expected_workflows):
                expected_workflows.append({"id": workflow_id, "name": name})
            if workflow_id in seen_workflow_ids:
                evidence_unknown = True
                continue
            seen_workflow_ids.add(workflow_id)
            if live_workflow["name"] != name or live_workflow["state"] != "active":
                failures.append(f"workflow source or enabled state differs for {path}")
                continue

            target_prs = target_pull_requests if event == "pull_request" else [None]
            for target_pr in target_prs:
                matching_runs = [
                    run for run in runs_response["workflow_runs"]
                    if run.get("event") == event
                    and run.get("workflow_id") == workflow_id
                    and (
                        _run_matches_pull_request(run, target_pr)
                        if target_pr is not None
                        else run.get("head_sha") == expected_sha
                        and run.get("head_branch") == actual_ref.removeprefix("refs/heads/")
                    )
                ]
                if not matching_runs:
                    label = f" for PR #{target_pr['number']}" if target_pr is not None else ""
                    failures.append(f"missing exact-source run for {path}{label}")
                    missing_workflows.append({"id": workflow_id, "name": name})
                    continue
                matching_runs.sort(
                    key=lambda run: (
                        run.get("run_attempt", 0) if isinstance(run.get("run_attempt"), int) else 0,
                        str(run.get("created_at") or ""),
                    ),
                    reverse=True,
                )
                run = matching_runs[0]
                run_id = run["id"]
                jobs_response = jobs_by_run.get(str(run_id), jobs_by_run.get(run_id))
                if (
                    not _is_mapping(jobs_response)
                    or not _has_complete_collection(jobs_response, "jobs")
                ):
                    evidence_unknown = True
                    continue
                jobs: list[dict[str, Any]] = []
                for job in jobs_response["jobs"]:
                    if (
                        not _is_mapping(job)
                        or not isinstance(job.get("name"), str)
                        or not job["name"]
                        or not isinstance(job.get("status"), str)
                        or (job.get("conclusion") is not None and not isinstance(job.get("conclusion"), str))
                    ):
                        evidence_unknown = True
                        continue
                    jobs.append({
                        "name": job["name"],
                        "status": job["status"],
                        "conclusion": job.get("conclusion"),
                        **(
                            {"run_attempt": job["run_attempt"]}
                            if "run_attempt" in job
                            else {}
                        ),
                    })
                result_run = {
                    "id": run_id,
                    "workflow_id": workflow_id,
                    "name": name,
                    "head_sha": run.get("head_sha"),
                    "head_branch": run.get("head_branch"),
                    "status": run.get("status"),
                    "conclusion": run.get("conclusion"),
                    "jobs": jobs,
                }
                if target_pr is not None:
                    result_run["pull_request_number"] = target_pr["number"]
                    result_run["merge_sha"] = target_pr.get("merge_sha")
                    run_attempt = run.get("run_attempt")
                    result_run["run_attempt"] = run_attempt
                    if (
                        not isinstance(run_attempt, int)
                        or isinstance(run_attempt, bool)
                        or run_attempt < 1
                        or any(
                            not isinstance(job.get("run_attempt"), int)
                            or isinstance(job.get("run_attempt"), bool)
                            or job.get("run_attempt") != run_attempt
                            for job in jobs
                        )
                    ):
                        result_run["attempt_binding"] = "unresolved"
                        evidence_unknown = True
                        result_runs.append(result_run)
                        continue
                    result_run["attempt_binding"] = "current"
                result_runs.append(result_run)
                if evidence_unknown:
                    continue
                names = [job["name"] for job in jobs]
                if len(names) != len(set(names)):
                    evidence_unknown = True
                    continue
                by_name = {job["name"]: job for job in jobs}
                for job_name in required_jobs:
                    job = by_name.get(job_name)
                    if job is None:
                        failures.append(f"missing expected job {path}:{job_name}")
                    elif job["status"] != "completed" or job["conclusion"] != "success":
                        failures.append(f"expected job did not succeed {path}:{job_name}")
                for job_name in conditional_jobs:
                    job = by_name.get(job_name)
                    if job is not None and (
                        job["status"] != "completed"
                        or job["conclusion"] not in {"success", "skipped"}
                    ):
                        failures.append(f"conditional job did not complete successfully {path}:{job_name}")
                matched_conditional_names: set[str] = set()
                for pattern in conditional_job_patterns:
                    matching_jobs = [
                        job for job in jobs
                        if fnmatch.fnmatchcase(job["name"], pattern)
                    ]
                    matched_conditional_names.update(job["name"] for job in matching_jobs)
                    if any(
                        job["status"] != "completed"
                        or job["conclusion"] not in {"success", "skipped"}
                        for job in matching_jobs
                    ):
                        failures.append(f"conditional job pattern failed {path}:{pattern}")
                allowed = set(required_jobs) | set(conditional_jobs) | matched_conditional_names
                unexpected = sorted(set(names) - allowed)
                failures.extend(f"unexpected job {path}:{job_name}" for job_name in unexpected)
                if run.get("status") != "completed" or run.get("conclusion") != "success":
                    failures.append(f"expected workflow did not succeed {path}")

        event_results[event] = {
            "status": "FAILED" if failures else "UNKNOWN" if evidence_unknown else "PASSED",
            "reason": "; ".join(failures) if failures else (
                (
                    "workflow/job policy evidence is incomplete"
                    + (
                        f"; stale pull request base SHAs: {', '.join(map(str, stale_pull_requests))}"
                        if stale_pull_requests else ""
                    )
                ) if evidence_unknown
                else "declared workflow/job policy satisfied"
            ),
            **({"stale_pull_requests": stale_pull_requests} if stale_pull_requests else {}),
            **({
                "pull_request_sources": [
                    {
                        "number": item["number"],
                        "base_sha": item["base_sha"],
                        "head_sha": item["head_sha"],
                        **(
                            {"merge_sha": item["merge_sha"]}
                            if isinstance(item.get("merge_sha"), str)
                            else {}
                        ),
                    }
                    for item in target_pull_requests
                ]
            } if event == "pull_request" else {}),
        }

    statuses = [result["status"] for result in event_results.values()]
    if "FAILED" in statuses:
        status = "FAILED"
    elif "UNKNOWN" in statuses:
        status = "UNKNOWN"
    elif all(value == "SKIPPED" for value in statuses):
        status = "SKIPPED"
    else:
        status = "PASSED"
    return {
        "status": status,
        "evidence_status": "UNKNOWN" if "UNKNOWN" in statuses else "PASSED",
        "compliance_status": status,
        "expected_workflows": expected_workflows,
        "missing_workflows": missing_workflows,
        "runs": result_runs,
        "event_results": event_results,
    }


def merge_workflow_jobs(
    existing: Any,
    response: Any,
    run_id: int,
) -> dict[str, Any]:
    if not _is_mapping(existing):
        existing = {}
    if isinstance(response, list):
        response = merge_paginated_collection(response, "jobs")
    if not _is_mapping(response) or not isinstance(response.get("jobs"), list):
        existing[str(run_id)] = None
        return existing
    jobs = []
    for job in response["jobs"]:
        if _is_mapping(job):
            normalized_job: dict[str, Any] = {
                "name": job.get("name") or "UNKNOWN",
                "status": job.get("status") or "UNKNOWN",
                "conclusion": job.get("conclusion"),
            }
            if "run_attempt" in job:
                normalized_job["run_attempt"] = job.get("run_attempt")
            jobs.append(normalized_job)
    existing[str(run_id)] = {
        "total_count": response.get("total_count"),
        "jobs": jobs,
    }
    return existing


def _load_stdin() -> Any:
    try:
        return json.load(sys.stdin)
    except (json.JSONDecodeError, OSError):
        return None


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("kind", choices=("metadata", "pull-requests", "branch-governance", "commit-checks", "workflows", "policy-workflows", "run-ids", "merge-jobs", "merge-pages"))
    parser.add_argument("--expected-sha", default="")
    parser.add_argument("--jobs-file")
    parser.add_argument("--run-id", type=int)
    parser.add_argument("--collection", choices=("check_runs", "workflow_runs", "workflows", "jobs"))
    parser.add_argument("--policy-file")
    parser.add_argument("--owner-repo")
    parser.add_argument("--repo-root")
    parser.add_argument("--ref", default="refs/heads/main")
    parser.add_argument("--events", nargs="+", choices=("push", "pull_request", "workflow_dispatch"), default=["push", "workflow_dispatch"])
    args = parser.parse_args()
    data = _load_stdin()
    if args.kind == "metadata":
        result = summarize_repository_metadata(data)
    elif args.kind == "pull-requests":
        result = summarize_pull_requests(
            data.get("open") if _is_mapping(data) else None,
            data.get("merged") if _is_mapping(data) else None,
        )
    elif args.kind == "branch-governance":
        result = summarize_branch_governance(
            data.get("protection") if _is_mapping(data) else None,
            data.get("rulesets") if _is_mapping(data) else None,
        )
    elif args.kind == "commit-checks":
        result = summarize_commit_checks(
            data.get("status") if _is_mapping(data) else None,
            data.get("check_runs") if _is_mapping(data) else None,
        )
    elif args.kind == "run-ids":
        for run in exact_main_runs(data, args.expected_sha):
            if isinstance(run.get("id"), int):
                print(run["id"])
        return 0
    elif args.kind == "merge-pages":
        if not args.collection:
            parser.error("merge-pages requires --collection")
        print(
            json.dumps(
                merge_paginated_collection(data, args.collection),
                sort_keys=True,
                separators=(",", ":"),
            )
        )
        return 0
    elif args.kind == "merge-jobs":
        if not args.jobs_file or not isinstance(args.run_id, int):
            parser.error("merge-jobs requires --jobs-file and --run-id")
        jobs_path = Path(args.jobs_file)
        try:
            existing = json.loads(jobs_path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            existing = {}
        updated = merge_workflow_jobs(existing, data, args.run_id)
        jobs_path.write_text(json.dumps(updated, separators=(",", ":")), encoding="utf-8")
        return 0
    elif args.kind == "workflows" and args.jobs_file:
        try:
            jobs_by_run = json.loads(Path(args.jobs_file).read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            jobs_by_run = {}
        result = summarize_exact_main_workflows(
            data.get("runs") if _is_mapping(data) else None,
            jobs_by_run,
            args.expected_sha,
            data.get("inventory") if _is_mapping(data) else None,
        )
    elif args.kind == "policy-workflows":
        if not args.policy_file or not args.owner_repo or not args.repo_root:
            parser.error("policy-workflows requires --policy-file, --owner-repo, and --repo-root")
        try:
            policy = json.loads(Path(args.policy_file).read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            policy = None
        jobs_by_run: Any = {}
        if args.jobs_file:
            try:
                jobs_by_run = json.loads(Path(args.jobs_file).read_text(encoding="utf-8"))
            except (OSError, json.JSONDecodeError):
                jobs_by_run = None
        pull_requests = data.get("pull_requests") if _is_mapping(data) else None
        pull_requests_complete = (
            data.get("pull_requests_complete") is True
            if _is_mapping(data)
            else False
        )
        pull_request_sources = collect_pull_request_merge_identities(
            Path(args.repo_root), pull_requests, args.ref, args.expected_sha
        ) if "pull_request" in args.events and pull_requests_complete else {}
        result = summarize_declared_workflow_policy(
            data.get("runs") if _is_mapping(data) else None,
            jobs_by_run,
            args.expected_sha,
            data.get("inventory") if _is_mapping(data) else None,
            policy,
            args.owner_repo,
            args.ref,
            args.events,
            pull_requests,
            workflow_content_identity(Path(args.repo_root), args.expected_sha),
            pull_request_sources,
            pull_requests_complete,
        )
    else:
        result = summarize_exact_main_workflows(
            data.get("runs") if _is_mapping(data) else None,
            data.get("jobs_by_run") if _is_mapping(data) else None,
            args.expected_sha,
            data.get("inventory") if _is_mapping(data) else None,
        )
    print(json.dumps(result, sort_keys=True, separators=(",", ":")))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
