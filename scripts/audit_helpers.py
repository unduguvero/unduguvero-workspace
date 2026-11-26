#!/usr/bin/env python3
"""Sanitize and classify GitHub audit responses without retaining private text."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any


def _is_mapping(value: Any) -> bool:
    return isinstance(value, dict)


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
) -> dict[str, Any]:
    if _is_mapping(protection) and isinstance(protection.get("required_status_checks"), dict):
        required = protection["required_status_checks"]
        protection_status = "PASSED"
        contexts = required.get("contexts") or []
        checks = required.get("checks") or []
        required_checks = sorted({
            value for value in contexts if isinstance(value, str)
        } | {
            value.get("context") for value in checks
            if _is_mapping(value) and isinstance(value.get("context"), str)
        })
        strict = required.get("strict")
    elif _is_mapping(protection) and "required_status_checks" in protection:
        protection_status = "PASSED"
        required_checks = []
        strict = False
    else:
        protection_status = "UNKNOWN"
        required_checks = []
        strict = None

    if isinstance(rulesets, list):
        ruleset_summaries = []
        malformed_ruleset = False
        for item in rulesets:
            if not _is_mapping(item) or not isinstance(item.get("id"), int):
                malformed_ruleset = True
                continue
            rules = item.get("rules")
            required_from_rules = set()
            if isinstance(rules, list):
                for rule in rules:
                    if not _is_mapping(rule) or rule.get("type") != "required_status_checks":
                        continue
                    parameters = rule.get("parameters")
                    checks = parameters.get("required_status_checks") if _is_mapping(parameters) else None
                    if isinstance(checks, list):
                        required_from_rules.update(
                            check.get("context") for check in checks
                            if _is_mapping(check) and isinstance(check.get("context"), str)
                        )
            ruleset_summaries.append({
                "id": item["id"],
                "target": item.get("target") if isinstance(item.get("target"), str) else "UNKNOWN",
                "enforcement": item.get("enforcement") if isinstance(item.get("enforcement"), str) else "UNKNOWN",
                "rules_available": isinstance(rules, list),
                "required_checks": sorted(required_from_rules),
            })
        ruleset_summaries.sort(key=lambda item: item["id"])
        ruleset_status = "UNKNOWN" if malformed_ruleset else "PASSED"
        ruleset_ids = [item["id"] for item in ruleset_summaries]
        ruleset_count = len(rulesets)
    else:
        ruleset_status = "UNKNOWN"
        ruleset_ids = []
        ruleset_count = None
        ruleset_summaries = []

    statuses = {protection_status, ruleset_status}
    status = "UNKNOWN" if "UNKNOWN" in statuses else "PASSED"
    return {
        "status": status,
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
    checks: list[dict[str, Any]] = []
    for item in status_response.get("statuses") or []:
        if _is_mapping(item):
            checks.append({
                "name": item.get("context") or "UNKNOWN",
                "status": "completed" if item.get("state") in {"success", "failure", "error"} else "in_progress",
                "conclusion": item.get("state"),
            })
    for item in check_runs_response.get("check_runs") or []:
        if _is_mapping(item):
            checks.append({
                "name": item.get("name") or "UNKNOWN",
                "status": item.get("status") or "UNKNOWN",
                "conclusion": item.get("conclusion"),
            })
    failed_conclusions = {"failure", "error", "timed_out", "cancelled", "action_required"}
    if combined in {"failure", "error"} or any(item["conclusion"] in failed_conclusions for item in checks):
        state = "FAILED"
    elif combined == "pending" or any(
        item["status"] != "completed" or item["conclusion"] is None
        for item in checks
    ):
        state = "UNKNOWN"
    elif any(
        item["status"] == "completed" and item["conclusion"] != "success"
        for item in checks
    ):
        state = "UNKNOWN"
    elif combined == "success" or checks:
        state = "PASSED"
    else:
        state = "UNKNOWN"
    return {"status": state, "combined_status": combined, "checks": checks}


def exact_main_runs(runs_response: Any, expected_sha: str) -> list[dict[str, Any]]:
    if not _is_mapping(runs_response) or not isinstance(runs_response.get("workflow_runs"), list):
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
) -> dict[str, Any]:
    runs = exact_main_runs(runs_response, expected_sha)
    if not runs:
        return {"status": "UNKNOWN", "runs": []}
    if not _is_mapping(jobs_by_run):
        jobs_by_run = {}
    result_runs: list[dict[str, Any]] = []
    failed = False
    unknown = False
    failed_conclusions = {"failure", "cancelled", "timed_out", "action_required"}
    for item in runs:
        run_id = item.get("id")
        jobs_response = jobs_by_run.get(str(run_id), jobs_by_run.get(run_id))
        jobs_available = _is_mapping(jobs_response) and isinstance(jobs_response.get("jobs"), list)
        jobs: list[dict[str, Any]] = []
        if jobs_available:
            for job in jobs_response["jobs"]:
                if _is_mapping(job):
                    jobs.append({
                        "name": job.get("name") or "UNKNOWN",
                        "status": job.get("status") or "UNKNOWN",
                        "conclusion": job.get("conclusion"),
                    })
        else:
            unknown = True
        run_conclusion = item.get("conclusion")
        run_status = item.get("status") or "UNKNOWN"
        if run_conclusion in failed_conclusions or any(job["conclusion"] in failed_conclusions for job in jobs):
            failed = True
        if run_status != "completed" or run_conclusion != "success" or not jobs_available or not jobs or any(
            job["status"] != "completed" or job["conclusion"] is None
            or job["conclusion"] != "success"
            for job in jobs
        ):
            unknown = True
        result_runs.append({
            "id": run_id,
            "workflow_id": item.get("workflow_id"),
            "name": item.get("name") or "UNKNOWN",
            "head_sha": item.get("head_sha"),
            "head_branch": item.get("head_branch"),
            "status": run_status,
            "conclusion": run_conclusion,
            "jobs": jobs,
        })
    status = "FAILED" if failed else "UNKNOWN" if unknown else "PASSED"
    return {"status": status, "runs": result_runs}


def merge_workflow_jobs(
    existing: Any,
    response: Any,
    run_id: int,
) -> dict[str, Any]:
    if not _is_mapping(existing):
        existing = {}
    if not _is_mapping(response) or not isinstance(response.get("jobs"), list):
        existing[str(run_id)] = None
        return existing
    jobs = []
    for job in response["jobs"]:
        if _is_mapping(job):
            jobs.append({
                "name": job.get("name") or "UNKNOWN",
                "status": job.get("status") or "UNKNOWN",
                "conclusion": job.get("conclusion"),
            })
    existing[str(run_id)] = {"jobs": jobs}
    return existing


def _load_stdin() -> Any:
    try:
        return json.load(sys.stdin)
    except (json.JSONDecodeError, OSError):
        return None


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("kind", choices=("metadata", "pull-requests", "branch-governance", "commit-checks", "workflows", "run-ids", "merge-jobs"))
    parser.add_argument("--expected-sha", default="")
    parser.add_argument("--jobs-file")
    parser.add_argument("--run-id", type=int)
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
        result = summarize_exact_main_workflows(data, jobs_by_run, args.expected_sha)
    else:
        result = summarize_exact_main_workflows(
            data.get("runs") if _is_mapping(data) else None,
            data.get("jobs_by_run") if _is_mapping(data) else None,
            args.expected_sha,
        )
    print(json.dumps(result, sort_keys=True, separators=(",", ":")))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
