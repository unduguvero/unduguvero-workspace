from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from scripts.audit_helpers import (
    summarize_branch_governance,
    summarize_commit_checks,
    summarize_exact_main_workflows,
    summarize_pull_requests,
    summarize_repository_metadata,
)


class AuditHelperTests(unittest.TestCase):
    def test_large_workflow_job_response_is_streamed_and_sanitized(self) -> None:
        helper = Path(__file__).resolve().parents[1] / "scripts" / "audit_helpers.py"
        response = {
            "jobs": [
                {
                    "name": f"job-{index}",
                    "status": "completed",
                    "conclusion": "success",
                    "html_url": "private-job-url",
                    "details": "x" * 300,
                }
                for index in range(500)
            ]
        }
        with tempfile.TemporaryDirectory() as directory:
            jobs_file = Path(directory) / "jobs.json"
            jobs_file.write_text("{}", encoding="utf-8")
            result = subprocess.run(
                [sys.executable, str(helper), "merge-jobs", "--run-id", "42", "--jobs-file", str(jobs_file)],
                input=json.dumps(response),
                text=True,
                capture_output=True,
                check=False,
            )

            self.assertEqual(result.returncode, 0, result.stderr)
            stored = json.loads(jobs_file.read_text(encoding="utf-8"))
            self.assertEqual(len(stored["42"]["jobs"]), 500)
            self.assertEqual(
                set(stored["42"]["jobs"][0]),
                {"name", "status", "conclusion"},
            )
            self.assertNotIn("private-job-url", jobs_file.read_text(encoding="utf-8"))

    def test_large_workflow_runs_response_is_read_from_stdin(self) -> None:
        helper = Path(__file__).resolve().parents[1] / "scripts" / "audit_helpers.py"
        sha = "e" * 40
        response = {
            "workflow_runs": [{
                "id": 99,
                "workflow_id": 8,
                "name": "CI",
                "head_branch": "main",
                "head_sha": sha,
                "status": "completed",
                "conclusion": "success",
            }],
            "large_unused_payload": "x" * 150_000,
        }
        with tempfile.TemporaryDirectory() as directory:
            jobs_file = Path(directory) / "jobs.json"
            jobs_file.write_text(
                json.dumps({"99": {"jobs": [{
                    "name": "verify",
                    "status": "completed",
                    "conclusion": "success",
                }]}}),
                encoding="utf-8",
            )
            result = subprocess.run(
                [sys.executable, str(helper), "workflows", "--expected-sha", sha, "--jobs-file", str(jobs_file)],
                input=json.dumps(response),
                text=True,
                capture_output=True,
                check=False,
            )

            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(json.loads(result.stdout)["status"], "PASSED")

    def test_repository_metadata_verifies_owner_and_primary_branch(self) -> None:
        result = summarize_repository_metadata(
            {
                "name": "uvse",
                "owner": {"login": "unduguvero"},
                "default_branch": "main",
            }
        )

        self.assertEqual(
            result,
            {
                "status": "PASSED",
                "owner": "unduguvero",
                "default_branch": "main",
            },
        )

    def test_repository_metadata_fails_wrong_owner(self) -> None:
        result = summarize_repository_metadata(
            {
                "owner": {"login": "someone-else"},
                "default_branch": "main",
            }
        )

        self.assertEqual(result["status"], "FAILED")
        self.assertEqual(result["owner"], "someone-else")

    def test_pull_requests_keep_governance_fields_and_omit_private_text(self) -> None:
        result = summarize_pull_requests(
            open_pull_requests=[
                {
                    "number": 7,
                    "baseRefName": "main",
                    "headRefName": "feature/workspace",
                    "isDraft": True,
                    "reviewDecision": "REVIEW_REQUIRED",
                    "statusCheckRollup": [
                        {"name": "ci", "status": "COMPLETED", "conclusion": "SUCCESS"}
                    ],
                    "title": "private title must not be retained",
                }
            ],
            merged_pull_requests=[
                {
                    "number": 6,
                    "baseRefName": "main",
                    "headRefName": "fix/audit",
                    "isDraft": False,
                    "reviewDecision": "APPROVED",
                    "title": "private merged title must not be retained",
                }
            ],
        )

        self.assertEqual(result["status"], "PASSED")
        self.assertEqual(result["open"], [{
            "number": 7,
            "base": "main",
            "head": "feature/workspace",
            "draft": True,
            "review_decision": "REVIEW_REQUIRED",
            "checks": {
                "status": "PASSED",
                "checks": [{"name": "ci", "status": "completed", "conclusion": "success"}],
            },
        }])
        self.assertEqual(result["merged"][0]["number"], 6)
        self.assertNotIn("title", str(result))

    def test_unavailable_pull_request_query_is_unknown(self) -> None:
        result = summarize_pull_requests(open_pull_requests=None, merged_pull_requests=[])

        self.assertEqual(result["status"], "UNKNOWN")

    def test_failed_open_pull_request_checks_fail_governance_summary(self) -> None:
        result = summarize_pull_requests(
            open_pull_requests=[{
                "number": 8,
                "baseRefName": "main",
                "headRefName": "feature/checks",
                "isDraft": False,
                "statusCheckRollup": [
                    {"name": "ci", "status": "COMPLETED", "conclusion": "FAILURE"}
                ],
            }],
            merged_pull_requests=[],
        )

        self.assertEqual(result["status"], "FAILED")
        self.assertEqual(result["open"][0]["checks"]["checks"][0]["conclusion"], "failure")

    def test_branch_governance_reports_protection_and_rulesets(self) -> None:
        result = summarize_branch_governance(
            protection={
                "required_status_checks": {
                    "strict": True,
                    "contexts": ["root-config-ci"],
                }
            },
            rulesets=[{
                "id": 13,
                "name": "main-rules",
                "target": "branch",
                "enforcement": "active",
                "rules": [{
                    "type": "required_status_checks",
                    "parameters": {
                        "required_status_checks": [{"context": "root-config-ci"}]
                    },
                }],
            }],
        )

        self.assertEqual(result, {
            "status": "PASSED",
            "protection_status": "PASSED",
            "required_checks": ["root-config-ci"],
            "strict": True,
            "ruleset_status": "PASSED",
            "ruleset_count": 1,
            "ruleset_ids": [13],
            "rulesets": [{
                "id": 13,
                "target": "branch",
                "enforcement": "active",
                "rules_available": True,
                "required_checks": ["root-config-ci"],
            }],
        })

    def test_unavailable_protection_stays_unknown_when_rulesets_are_empty(self) -> None:
        result = summarize_branch_governance(protection=None, rulesets=[])

        self.assertEqual(result["status"], "UNKNOWN")
        self.assertEqual(result["protection_status"], "UNKNOWN")
        self.assertEqual(result["ruleset_status"], "PASSED")
        self.assertEqual(result["ruleset_count"], 0)

    def test_commit_checks_distinguish_failed_from_unavailable(self) -> None:
        failed = summarize_commit_checks(
            status_response={"state": "success", "statuses": []},
            check_runs_response={
                "check_runs": [
                    {"name": "validate", "status": "completed", "conclusion": "success"},
                    {"name": "tests", "status": "completed", "conclusion": "failure"},
                ]
            },
        )
        unavailable = summarize_commit_checks(None, None)

        self.assertEqual(failed["status"], "FAILED")
        self.assertEqual(failed["checks"][1]["conclusion"], "failure")
        self.assertEqual(unavailable["status"], "UNKNOWN")

    def test_green_overall_status_does_not_pass_a_skipped_check(self) -> None:
        result = summarize_commit_checks(
            status_response={"state": "success", "statuses": []},
            check_runs_response={
                "check_runs": [
                    {"name": "conditional", "status": "completed", "conclusion": "skipped"}
                ]
            },
        )

        self.assertEqual(result["status"], "UNKNOWN")

    def test_workflows_include_only_runs_on_exact_main_sha_and_jobs(self) -> None:
        current_sha = "a" * 40
        old_sha = "b" * 40
        result = summarize_exact_main_workflows(
            runs_response={
                "workflow_runs": [
                    {
                        "id": 10,
                        "workflow_id": 1,
                        "name": "Workspace CI",
                        "head_branch": "main",
                        "head_sha": old_sha,
                        "status": "completed",
                        "conclusion": "success",
                    },
                    {
                        "id": 11,
                        "workflow_id": 1,
                        "name": "Workspace CI",
                        "head_branch": "main",
                        "head_sha": current_sha,
                        "status": "completed",
                        "conclusion": "success",
                    },
                ]
            },
            jobs_by_run={
                11: {
                    "jobs": [
                        {"name": "validate", "status": "completed", "conclusion": "success"}
                    ]
                }
            },
            expected_sha=current_sha,
        )

        self.assertEqual(result["status"], "PASSED")
        self.assertEqual([run["id"] for run in result["runs"]], [11])
        self.assertEqual(result["runs"][0]["jobs"][0]["name"], "validate")

    def test_missing_exact_sha_run_or_jobs_is_unknown(self) -> None:
        result = summarize_exact_main_workflows(
            runs_response={"workflow_runs": []},
            jobs_by_run={},
            expected_sha="c" * 40,
        )

        self.assertEqual(result["status"], "UNKNOWN")
        self.assertEqual(result["runs"], [])

    def test_skipped_workflow_job_is_unknown(self) -> None:
        sha = "d" * 40
        result = summarize_exact_main_workflows(
            runs_response={
                "workflow_runs": [{
                    "id": 12,
                    "workflow_id": 2,
                    "name": "CI",
                    "head_branch": "main",
                    "head_sha": sha,
                    "status": "completed",
                    "conclusion": "success",
                }]
            },
            jobs_by_run={12: {"jobs": [{"name": "conditional", "status": "completed", "conclusion": "skipped"}]}},
            expected_sha=sha,
        )

        self.assertEqual(result["status"], "UNKNOWN")


if __name__ == "__main__":
    unittest.main()
