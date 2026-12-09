from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from scripts.audit_helpers import (
    merge_paginated_collection,
    merge_workflow_jobs,
    summarize_branch_governance,
    summarize_commit_checks,
    summarize_declared_workflow_policy,
    summarize_exact_main_workflows,
    summarize_pull_requests,
    summarize_repository_metadata,
    workflow_content_identity,
)

WORKFLOW_IDENTITY = {
    "algorithm": "git-root-tree-inputs-sha1-v3",
    "inputs": [
        {"path": ".github", "object_id": "4" * 40},
        {"path": "tests", "object_id": "5" * 40},
    ],
}
MERGE_SHA = "9" * 40


class AuditHelperTests(unittest.TestCase):
    def test_workflow_identity_tracks_all_root_inputs_except_self_reference(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            repo = Path(temporary_directory)
            (repo / ".github" / "actions" / "local").mkdir(parents=True)
            (repo / ".github" / "actions" / "local" / "action.yml").write_text(
                "runs:\n  using: composite\n", encoding="utf-8"
            )
            source_file = repo / "src" / "ci_helper.py"
            source_file.parent.mkdir()
            source_file.write_text("RESULT = True\n", encoding="utf-8")
            (repo / "policy").mkdir()
            (repo / "policy" / "workflow-expectations.json").write_text(
                "{}\n", encoding="utf-8"
            )
            (repo / "policy" / "other.json").write_text("{}\n", encoding="utf-8")
            (repo / "unlisted-config.json").write_text("{}\n", encoding="utf-8")
            subprocess.run(["git", "-C", str(repo), "init", "-q"], check=True)
            subprocess.run(
                ["git", "-C", str(repo), "config", "user.email", "test@example.com"],
                check=True,
            )
            subprocess.run(
                ["git", "-C", str(repo), "config", "user.name", "Test"],
                check=True,
            )
            subprocess.run(["git", "-C", str(repo), "add", "."], check=True)
            subprocess.run(
                ["git", "-C", str(repo), "commit", "-qm", "Initial workflow inputs"],
                check=True,
            )
            first_sha = subprocess.run(
                ["git", "-C", str(repo), "rev-parse", "HEAD"],
                check=True,
                capture_output=True,
                text=True,
            ).stdout.strip()

            first_identity = workflow_content_identity(repo, first_sha)

            self.assertIsNotNone(first_identity)
            paths = [item["path"] for item in first_identity["inputs"]]
            self.assertEqual(
                paths,
                [".github", "policy/other.json", "src", "unlisted-config.json"],
            )

            source_file.write_text("RESULT = False\n", encoding="utf-8")
            subprocess.run(["git", "-C", str(repo), "add", "src"], check=True)
            subprocess.run(
                ["git", "-C", str(repo), "commit", "-qm", "Change executed source"],
                check=True,
            )
            second_sha = subprocess.run(
                ["git", "-C", str(repo), "rev-parse", "HEAD"],
                check=True,
                capture_output=True,
                text=True,
            ).stdout.strip()
            self.assertNotEqual(
                first_identity,
                workflow_content_identity(repo, second_sha),
            )

    def test_declared_workflow_policy_verifies_exact_source_and_expected_jobs(self) -> None:
        sha = "a" * 40
        policy = {"entries": [{
            "owner_repo": "unduguvero/uvse",
            "ref": "refs/heads/main",
            "event": "push",
            "source_status": "established",
            "workflow_identity": WORKFLOW_IDENTITY,
            "workflows": [{
                "path": ".github/workflows/ci.yml",
                "name": "Workspace CI",
                "jobs": ["validate"],
                "conditional_jobs": ["optional"],
                "conditional_job_patterns": ["PostgreSQL * compatibility"],
            }],
        }]}
        runs = {"total_count": 1, "workflow_runs": [{
            "id": 14,
            "run_number": 1,
            "workflow_id": 3,
            "head_branch": "main",
            "head_sha": sha,
            "event": "push",
            "status": "completed",
            "conclusion": "success",
            "run_attempt": 1,
        }]}
        workflows = {"total_count": 1, "workflows": [{
            "id": 3,
            "path": ".github/workflows/ci.yml",
            "name": "Workspace CI",
            "state": "active",
        }]}
        jobs = {14: {"total_count": 3, "jobs": [
            {"name": "validate", "status": "completed", "conclusion": "success"},
            {"name": "optional", "status": "completed", "conclusion": "skipped"},
            {"name": "PostgreSQL 16 compatibility", "status": "completed", "conclusion": "skipped"},
        ]}}

        result = summarize_declared_workflow_policy(
            runs, jobs, sha, workflows, policy, "unduguvero/uvse",
            "refs/heads/main", ["push"], source_identity=WORKFLOW_IDENTITY,
        )

        self.assertEqual(result["status"], "PASSED")
        self.assertEqual(result["event_results"]["push"]["status"], "PASSED")

        jobs[14]["jobs"][-1]["conclusion"] = "failure"
        failed = summarize_declared_workflow_policy(
            runs, jobs, sha, workflows, policy, "unduguvero/uvse",
            "refs/heads/main", ["push"], source_identity=WORKFLOW_IDENTITY,
        )
        self.assertEqual(failed["status"], "FAILED")

        del runs["workflow_runs"][0]["run_number"]
        missing_run_number = summarize_declared_workflow_policy(
            runs, jobs, sha, workflows, policy, "unduguvero/uvse",
            "refs/heads/main", ["push"], source_identity=WORKFLOW_IDENTITY,
        )
        self.assertEqual(missing_run_number["status"], "UNKNOWN")

    def test_declared_workflow_policy_fails_missing_workflow_or_job(self) -> None:
        sha = "b" * 40
        policy = {"entries": [{
            "owner_repo": "unduguvero/uvse",
            "ref": "refs/heads/main",
            "event": "push",
            "source_status": "established",
            "workflow_identity": WORKFLOW_IDENTITY,
            "workflows": [{
                "path": ".github/workflows/ci.yml",
                "name": "Workspace CI",
                "jobs": ["validate"],
                "conditional_jobs": [],
            }],
        }]}
        base_runs = {"total_count": 1, "workflow_runs": [{
            "id": 15,
            "run_number": 1,
            "workflow_id": 3,
            "head_branch": "main",
            "head_sha": sha,
            "event": "push",
            "status": "completed",
            "conclusion": "success",
            "run_attempt": 1,
        }]}
        workflows = {"total_count": 1, "workflows": [{
            "id": 3,
            "path": ".github/workflows/ci.yml",
            "name": "Workspace CI",
            "state": "active",
        }]}
        missing_job = summarize_declared_workflow_policy(
            base_runs, {15: {"total_count": 0, "jobs": []}}, sha, workflows,
            policy, "unduguvero/uvse", "refs/heads/main", ["push"],
            source_identity=WORKFLOW_IDENTITY,
        )
        missing_workflow = summarize_declared_workflow_policy(
            {"total_count": 0, "workflow_runs": []}, {}, sha, workflows,
            policy, "unduguvero/uvse", "refs/heads/main", ["push"],
            source_identity=WORKFLOW_IDENTITY,
        )

        self.assertEqual(missing_job["status"], "FAILED")
        self.assertEqual(missing_workflow["status"], "FAILED")

    def test_declared_workflow_policy_preserves_unknown_and_inapplicable(self) -> None:
        sha = "c" * 40
        runs = {"total_count": 0, "workflow_runs": []}
        workflows = {"total_count": 0, "workflows": []}
        unestablished = {"entries": [{
            "owner_repo": "unduguvero/uvse",
            "ref": "refs/heads/main",
            "event": "push",
            "source_status": "unestablished",
            "workflow_identity": WORKFLOW_IDENTITY,
            "source_limitation": "conditional matrix names are unresolved",
            "workflows": None,
        }]}
        inapplicable = {"entries": [{
            "owner_repo": "unduguvero/uvse",
            "ref": "refs/heads/main",
            "event": "push",
            "source_status": "inapplicable",
            "workflow_identity": WORKFLOW_IDENTITY,
            "source_note": "No matching workflow trigger.",
            "workflows": [],
        }]}
        unknown = summarize_declared_workflow_policy(
            runs, {}, sha, workflows, unestablished,
            "unduguvero/uvse", "refs/heads/main", ["push"],
            source_identity=WORKFLOW_IDENTITY,
        )
        not_applicable = summarize_declared_workflow_policy(
            runs, {}, sha, workflows, inapplicable,
            "unduguvero/uvse", "refs/heads/main", ["push"],
            source_identity=WORKFLOW_IDENTITY,
        )

        self.assertEqual(unknown["status"], "UNKNOWN")
        self.assertEqual(not_applicable["status"], "SKIPPED")
        self.assertNotEqual(not_applicable["status"], "PASSED")

    def test_pull_request_policy_matches_target_base_and_head_association(self) -> None:
        base_sha = "1" * 40
        head_sha = "2" * 40
        policy = {"entries": [{
            "owner_repo": "unduguvero/uvse-mobile",
            "ref": "refs/heads/develop",
            "event": "pull_request",
            "source_status": "established",
            "workflow_identity": WORKFLOW_IDENTITY,
            "workflows": [{
                "path": ".github/workflows/mobile-ci.yml",
                "name": "Mobile CI",
                "jobs": ["quality"],
                "conditional_jobs": [],
            }],
        }]}
        runs = {"total_count": 1, "workflow_runs": [{
            "id": 25,
            "run_number": 1,
            "workflow_id": 7,
            "head_branch": "integration/mobile",
            "head_sha": head_sha,
            "event": "pull_request",
            "status": "completed",
            "conclusion": "success",
            "run_attempt": 1,
            "pull_requests": [{
                "number": 15,
                "base": {"ref": "develop", "sha": base_sha},
                "head": {"ref": "integration/mobile", "sha": head_sha},
            }],
        }]}
        workflows = {"total_count": 1, "workflows": [{
            "id": 7,
            "path": ".github/workflows/mobile-ci.yml",
            "name": "Mobile CI",
            "state": "active",
        }]}
        pull_requests = [{
            "number": 15,
            "baseRefName": "develop",
            "baseRefOid": base_sha,
            "headRefName": "integration/mobile",
            "headRefOid": head_sha,
        }]
        pull_request_sources = {"15": {
            "pull_request_number": 15,
            "base_sha": base_sha,
            "head_sha": head_sha,
            "merge_sha": MERGE_SHA,
            "workflow_identity": WORKFLOW_IDENTITY,
        }}

        result = summarize_declared_workflow_policy(
            runs,
            {25: {"total_count": 1, "jobs": [{
                "name": "quality",
                "status": "completed",
                "conclusion": "success",
                "run_attempt": 1,
            }]}},
            base_sha,
            workflows,
            policy,
            "unduguvero/uvse-mobile",
            "refs/heads/develop",
            ["pull_request"],
            pull_requests,
            WORKFLOW_IDENTITY,
            pull_request_sources,
        )

        self.assertEqual(result["status"], "PASSED")
        self.assertEqual(result["runs"][0]["pull_request_number"], 15)

        older_rerun = {
            **runs["workflow_runs"][0],
            "id": 24,
            "run_number": 6,
            "run_attempt": 3,
            "created_at": "2026-12-06T12:00:00Z",
        }
        newest_run = {
            **runs["workflow_runs"][0],
            "id": 26,
            "run_number": 7,
            "run_attempt": 1,
            "conclusion": "failure",
            "created_at": "2026-12-07T12:00:00Z",
        }
        newest_run["status"] = "completed"
        selected_newest = summarize_declared_workflow_policy(
            {"total_count": 2, "workflow_runs": [older_rerun, newest_run]},
            {
                24: {"total_count": 1, "jobs": [{
                    "name": "quality",
                    "status": "completed",
                    "conclusion": "success",
                    "run_attempt": 3,
                }]},
                26: {"total_count": 1, "jobs": [{
                    "name": "quality",
                    "status": "completed",
                    "conclusion": "failure",
                    "run_attempt": 1,
                }]},
            },
            base_sha,
            workflows,
            policy,
            "unduguvero/uvse-mobile",
            "refs/heads/develop",
            ["pull_request"],
            pull_requests,
            WORKFLOW_IDENTITY,
            pull_request_sources,
        )
        self.assertEqual(selected_newest["status"], "FAILED")
        self.assertEqual(selected_newest["runs"][0]["id"], 26)

        stale_pr = {
            **pull_requests[0],
            "number": 11,
            "baseRefOid": "9" * 40,
            "headRefName": "chore/older-candidate",
            "headRefOid": "8" * 40,
        }
        with_stale_base = summarize_declared_workflow_policy(
            runs,
            {25: {"total_count": 1, "jobs": [{
                "name": "quality",
                "status": "completed",
                "conclusion": "success",
                "run_attempt": 1,
            }]}},
            base_sha,
            workflows,
            policy,
            "unduguvero/uvse-mobile",
            "refs/heads/develop",
            ["pull_request"],
            [*pull_requests, stale_pr],
            WORKFLOW_IDENTITY,
            pull_request_sources,
        )
        self.assertEqual(with_stale_base["status"], "UNKNOWN")
        self.assertEqual(with_stale_base["runs"][0]["pull_request_number"], 15)
        self.assertEqual(
            with_stale_base["event_results"]["pull_request"]["stale_pull_requests"],
            [11],
        )

    def test_pull_request_policy_requires_exact_authorized_merge_source(self) -> None:
        base_sha = "1" * 40
        head_sha = "2" * 40
        pull_requests = [{
            "number": 15,
            "baseRefName": "develop",
            "baseRefOid": base_sha,
            "headRefName": "integration/mobile",
            "headRefOid": head_sha,
        }]
        changed_identity = {
            **WORKFLOW_IDENTITY,
            "inputs": [
                {**item, "object_id": "f" * 40}
                if item["path"] == ".github"
                else item
                for item in WORKFLOW_IDENTITY["inputs"]
            ],
        }
        sources = {"15": {
            "pull_request_number": 15,
            "base_sha": base_sha,
            "head_sha": head_sha,
            "merge_sha": MERGE_SHA,
            "workflow_identity": changed_identity,
        }}
        policy = {"entries": [{
            "owner_repo": "unduguvero/uvse-mobile",
            "ref": "refs/heads/develop",
            "event": "pull_request",
            "source_status": "established",
            "workflow_identity": WORKFLOW_IDENTITY,
            "workflows": [{
                "path": ".github/workflows/mobile-ci.yml",
                "name": "Mobile CI",
                "jobs": ["quality"],
                "conditional_jobs": [],
            }],
        }]}
        runs = {"total_count": 1, "workflow_runs": [{
            "id": 25,
            "run_number": 1,
            "workflow_id": 7,
            "head_branch": "integration/mobile",
            "head_sha": head_sha,
            "event": "pull_request",
            "status": "completed",
            "conclusion": "success",
            "run_attempt": 1,
            "pull_requests": [{
                "number": 15,
                "base": {"ref": "develop", "sha": base_sha},
                "head": {"ref": "integration/mobile", "sha": head_sha},
            }],
        }]}
        workflows = {"total_count": 1, "workflows": [{
            "id": 7,
            "path": ".github/workflows/mobile-ci.yml",
            "name": "Mobile CI",
            "state": "active",
        }]}
        jobs = {25: {"total_count": 1, "jobs": [{
            "name": "quality",
            "status": "completed",
            "conclusion": "success",
            "run_attempt": 1,
        }]}}
        args = (
            runs,
            jobs,
            base_sha,
            workflows,
            policy,
            "unduguvero/uvse-mobile",
            "refs/heads/develop",
            ["pull_request"],
            pull_requests,
            WORKFLOW_IDENTITY,
        )

        rejected = summarize_declared_workflow_policy(
            *args,
            sources,
        )
        self.assertEqual(rejected["status"], "FAILED")

        policy["entries"][0]["authorized_pull_request_identities"] = [{
            "number": 15,
            "base_sha": base_sha,
            "head_sha": head_sha,
            "merge_sha": MERGE_SHA,
            "workflow_identity": changed_identity,
        }]
        authorized = summarize_declared_workflow_policy(
            *args,
            sources,
        )
        self.assertEqual(authorized["status"], "PASSED")

        mismatched_attempt = summarize_declared_workflow_policy(
            runs,
            {25: {"total_count": 1, "jobs": [{
                "name": "quality",
                "status": "completed",
                "conclusion": "success",
                "run_attempt": 0,
            }]}},
            base_sha,
            workflows,
            policy,
            "unduguvero/uvse-mobile",
            "refs/heads/develop",
            ["pull_request"],
            pull_requests,
            WORKFLOW_IDENTITY,
            sources,
        )
        self.assertEqual(mismatched_attempt["status"], "UNKNOWN")
        self.assertEqual(
            mismatched_attempt["runs"][0]["attempt_binding"],
            "unresolved",
        )

        jobs[25]["jobs"][0]["run_attempt"] = True
        boolean_attempt = summarize_declared_workflow_policy(
            *args,
            sources,
        )
        self.assertEqual(boolean_attempt["status"], "UNKNOWN")
        jobs[25]["jobs"][0]["run_attempt"] = 1

        sources["15"]["head_sha"] = "8" * 40
        unavailable = summarize_declared_workflow_policy(
            *args,
            sources,
        )
        self.assertEqual(unavailable["status"], "UNKNOWN")

    def test_pull_request_policy_is_unknown_without_base_evidence_and_skipped_without_prs(self) -> None:
        sha = "3" * 40
        policy = {"entries": [{
            "owner_repo": "unduguvero/uvse",
            "ref": "refs/heads/staging",
            "event": "pull_request",
            "source_status": "established",
            "workflow_identity": WORKFLOW_IDENTITY,
            "workflows": [{
                "path": ".github/workflows/ci.yml",
                "name": "CI",
                "jobs": ["validate"],
                "conditional_jobs": [],
            }],
        }]}
        runs = {"total_count": 0, "workflow_runs": []}
        workflows = {"total_count": 0, "workflows": []}

        unavailable = summarize_declared_workflow_policy(
            runs, {}, sha, workflows, policy, "unduguvero/uvse",
            "refs/heads/staging", ["pull_request"],
            source_identity=WORKFLOW_IDENTITY,
        )
        no_prs = summarize_declared_workflow_policy(
            runs, {}, sha, workflows, policy, "unduguvero/uvse",
            "refs/heads/staging", ["pull_request"], [],
            WORKFLOW_IDENTITY,
        )
        incomplete_inventory = summarize_declared_workflow_policy(
            runs, {}, sha, workflows, policy, "unduguvero/uvse",
            "refs/heads/staging", ["pull_request"], [],
            WORKFLOW_IDENTITY,
            pull_requests_complete=False,
        )

        self.assertEqual(unavailable["status"], "UNKNOWN")
        self.assertEqual(no_prs["status"], "SKIPPED")
        self.assertEqual(incomplete_inventory["status"], "UNKNOWN")

    def test_applicable_workflow_dispatch_without_a_dispatch_run_is_skipped(self) -> None:
        sha = "4" * 40
        policy = {"entries": [{
            "owner_repo": "unduguvero/uvse",
            "ref": "refs/heads/main",
            "event": "workflow_dispatch",
            "source_status": "established",
            "workflow_identity": WORKFLOW_IDENTITY,
            "workflows": [{
                "path": ".github/workflows/ci.yml",
                "name": "CI",
                "jobs": ["validate"],
                "conditional_jobs": [],
            }],
        }]}

        result = summarize_declared_workflow_policy(
            {"total_count": 0, "workflow_runs": []},
            {},
            sha,
            {"total_count": 0, "workflows": []},
            policy,
            "unduguvero/uvse",
            "refs/heads/main",
            ["workflow_dispatch"],
            source_identity=WORKFLOW_IDENTITY,
        )

        self.assertEqual(result["status"], "SKIPPED")
        self.assertNotEqual(result["status"], "PASSED")

    def test_exact_target_sha_remains_required_for_workflow_runs(self) -> None:
        sha = "d" * 40
        policy = {"entries": [{
            "owner_repo": "unduguvero/uvse",
            "ref": "refs/heads/main",
            "event": "push",
            "source_status": "established",
            "workflow_identity": WORKFLOW_IDENTITY,
            "workflows": [{
                "path": ".github/workflows/ci.yml",
                "name": "Workspace CI",
                "jobs": ["validate"],
                "conditional_jobs": [],
            }],
        }]}
        result = summarize_declared_workflow_policy(
            {"total_count": 1, "workflow_runs": [{
                "id": 61,
                "workflow_id": 3,
                "head_sha": "e" * 40,
                "head_branch": "main",
                "event": "push",
                "status": "completed",
                "conclusion": "success",
            }]},
            {},
            sha,
            {"total_count": 1, "workflows": [{
                "id": 3,
                "path": ".github/workflows/ci.yml",
                "name": "Workspace CI",
                "state": "active",
            }]},
            policy,
            "unduguvero/uvse",
            "refs/heads/main",
            ["push"],
            source_identity=WORKFLOW_IDENTITY,
        )

        self.assertEqual(result["status"], "FAILED")

    def test_changed_or_missing_workflow_identity_remains_unknown(self) -> None:
        sha = "d" * 40
        policy = {"entries": [{
            "owner_repo": "unduguvero/uvse",
            "ref": "refs/heads/main",
            "event": "push",
            "source_status": "established",
            "workflow_identity": WORKFLOW_IDENTITY,
            "workflows": [{
                "path": ".github/workflows/ci.yml",
                "name": "Workspace CI",
                "jobs": ["validate"],
                "conditional_jobs": [],
            }],
        }]}
        changed_identity = {
            **WORKFLOW_IDENTITY,
            "inputs": [
                {**item, "object_id": "f" * 40}
                if item["path"] == ".github"
                else item
                for item in WORKFLOW_IDENTITY["inputs"]
            ],
        }
        for identity in (changed_identity, None):
            result = summarize_declared_workflow_policy(
                {"total_count": 0, "workflow_runs": []},
                {},
                sha,
                {"total_count": 0, "workflows": []},
                policy,
                "unduguvero/uvse",
                "refs/heads/main",
                ["push"],
                source_identity=identity,
            )
            self.assertEqual(result["status"], "UNKNOWN")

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
            ],
            "total_count": 500,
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

    def test_merge_workflow_jobs_preserves_attempt_identity(self) -> None:
        result = merge_workflow_jobs(
            {},
            {
                "total_count": 1,
                "jobs": [{
                    "id": 8,
                    "name": "verify",
                    "status": "completed",
                    "conclusion": "success",
                    "run_attempt": 2,
                }],
            },
            42,
        )

        self.assertEqual(
            result["42"]["jobs"],
            [{
                "name": "verify",
                "status": "completed",
                "conclusion": "success",
                "run_attempt": 2,
            }],
        )

    def test_large_workflow_runs_response_is_read_from_stdin(self) -> None:
        helper = Path(__file__).resolve().parents[1] / "scripts" / "audit_helpers.py"
        sha = "e" * 40
        response = {
            "total_count": 1,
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
                json.dumps({"99": {"total_count": 1, "jobs": [{
                    "name": "verify",
                    "status": "completed",
                    "conclusion": "success",
                }]}}),
                encoding="utf-8",
            )
            result = subprocess.run(
                [sys.executable, str(helper), "workflows", "--expected-sha", sha, "--jobs-file", str(jobs_file)],
                input=json.dumps({
                    "runs": response,
                    "inventory": {
                        "total_count": 1,
                        "workflows": [{"id": 8, "name": "CI", "state": "active"}],
                    },
                }),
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
                "conditions": {
                    "ref_name": {
                        "include": ["refs/heads/main"],
                        "exclude": [],
                    }
                },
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
            "evidence_status": "PASSED",
            "compliance_status": "PASSED",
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

    def test_only_active_matching_branch_rulesets_contribute_required_checks(self) -> None:
        def ruleset(
            ruleset_id: int,
            *,
            enforcement: str = "active",
            target: str = "branch",
            include: list[str] | None = None,
            exclude: list[str] | None = None,
        ) -> dict[str, object]:
            item: dict[str, object] = {
                "id": ruleset_id,
                "target": target,
                "enforcement": enforcement,
                "rules": [{
                    "type": "required_status_checks",
                    "parameters": {
                        "required_status_checks": [{"context": f"check-{ruleset_id}"}]
                    },
                }],
            }
            if target == "branch":
                item["conditions"] = {"ref_name": {
                    "include": include or ["refs/heads/main"],
                    "exclude": exclude or [],
                }}
            return item

        for item in (
            ruleset(1, enforcement="disabled"),
            ruleset(2, enforcement="evaluate"),
            ruleset(3, target="tag"),
            ruleset(4, include=["refs/heads/release/*"]),
            ruleset(5, exclude=["refs/heads/main"]),
        ):
            with self.subTest(ruleset=item["id"]):
                result = summarize_branch_governance(
                    protection={"required_status_checks": {"strict": True, "contexts": []}},
                    rulesets=[item],
                )
                self.assertNotEqual(result["compliance_status"], "PASSED")
                self.assertNotIn(f"check-{item['id']}", result["required_checks"])

    def test_matching_active_ruleset_contributes_required_check(self) -> None:
        result = summarize_branch_governance(
            protection={"required_status_checks": {"strict": True, "contexts": []}},
            rulesets=[{
                "id": 21,
                "target": "branch",
                "enforcement": "active",
                "conditions": {"ref_name": {
                    "include": ["refs/heads/release/*"],
                    "exclude": [],
                }},
                "rules": [{
                    "type": "required_status_checks",
                    "parameters": {
                        "required_status_checks": [{"context": "release-ci"}]
                    },
                }],
            }],
            actual_ref="release/2026.12",
        )

        self.assertEqual(result["compliance_status"], "PASSED")
        self.assertEqual(result["required_checks"], ["release-ci"])

    def test_unknown_ruleset_matcher_keeps_compliance_unknown(self) -> None:
        result = summarize_branch_governance(
            protection={"required_status_checks": {"strict": True, "contexts": []}},
            rulesets=[{
                "id": 22,
                "target": "branch",
                "enforcement": "active",
                "conditions": {"ref_name": {
                    "include": ["refs/heads/[main]"],
                    "exclude": [],
                }},
                "rules": [{
                    "type": "required_status_checks",
                    "parameters": {
                        "required_status_checks": [{"context": "maybe-applicable"}]
                    },
                }],
            }],
        )

        self.assertEqual(result["evidence_status"], "UNKNOWN")
        self.assertEqual(result["compliance_status"], "UNKNOWN")
        self.assertNotIn("maybe-applicable", result["required_checks"])

    def test_incomplete_ruleset_collection_keeps_compliance_unknown(self) -> None:
        result = summarize_branch_governance(
            protection={"required_status_checks": {"strict": True, "contexts": ["ci"]}},
            rulesets={
                "total_count": 2,
                "rulesets": [{
                    "id": 23,
                    "target": "branch",
                    "enforcement": "active",
                    "conditions": {"ref_name": {
                        "include": ["refs/heads/main"],
                        "exclude": [],
                    }},
                    "rules": [],
                }],
            },
        )

        self.assertEqual(result["evidence_status"], "UNKNOWN")
        self.assertEqual(result["compliance_status"], "UNKNOWN")

    def test_unavailable_protection_stays_unknown_when_rulesets_are_empty(self) -> None:
        result = summarize_branch_governance(protection=None, rulesets=[])

        self.assertEqual(result["status"], "UNKNOWN")
        self.assertEqual(result["evidence_status"], "UNKNOWN")
        self.assertEqual(result["compliance_status"], "UNKNOWN")
        self.assertEqual(result["protection_status"], "UNKNOWN")
        self.assertEqual(result["ruleset_status"], "PASSED")
        self.assertEqual(result["ruleset_count"], 0)

    def test_empty_required_checks_fail_compliance_with_complete_evidence(self) -> None:
        result = summarize_branch_governance(
            protection={"required_status_checks": {"strict": True, "contexts": [], "checks": []}},
            rulesets=[],
        )

        self.assertEqual(result["evidence_status"], "PASSED")
        self.assertEqual(result["compliance_status"], "FAILED")
        self.assertEqual(result["status"], "FAILED")
        self.assertEqual(result["required_checks"], [])

    def test_commit_checks_distinguish_failed_from_unavailable(self) -> None:
        failed = summarize_commit_checks(
            status_response={"state": "success", "statuses": []},
            check_runs_response={
                "total_count": 2,
                "check_runs": [
                    {"id": 1, "name": "validate", "status": "completed", "conclusion": "success"},
                    {"id": 2, "name": "tests", "status": "completed", "conclusion": "failure"},
                ]
            },
        )
        unavailable = summarize_commit_checks(None, None)

        self.assertEqual(failed["status"], "FAILED")
        self.assertEqual(failed["checks"][1]["conclusion"], "failure")
        self.assertEqual(unavailable["status"], "UNKNOWN")

    def test_green_overall_status_with_no_check_evidence_is_unknown(self) -> None:
        result = summarize_commit_checks(
            status_response={"state": "success", "statuses": []},
            check_runs_response={"total_count": 0, "check_runs": []},
        )

        self.assertEqual(result["status"], "UNKNOWN")
        self.assertEqual(result["checks"], [])

    def test_malformed_commit_check_collections_are_unknown(self) -> None:
        result = summarize_commit_checks(
            status_response={"state": "success", "statuses": None},
            check_runs_response={"total_count": 0, "check_runs": []},
        )

        self.assertEqual(result["status"], "UNKNOWN")
        self.assertEqual(result["checks"], [])

    def test_green_overall_status_does_not_pass_a_skipped_check(self) -> None:
        result = summarize_commit_checks(
            status_response={"state": "success", "statuses": []},
            check_runs_response={
                "total_count": 1,
                "check_runs": [
                    {"id": 3, "name": "conditional", "status": "completed", "conclusion": "skipped"}
                ]
            },
        )

        self.assertEqual(result["status"], "UNKNOWN")

    def test_incomplete_or_malformed_commit_checks_are_unknown(self) -> None:
        incomplete = summarize_commit_checks(
            status_response={"state": "success", "statuses": []},
            check_runs_response={
                "total_count": 2,
                "check_runs": [
                    {"id": 4, "name": "validate", "status": "completed", "conclusion": "success"}
                ],
            },
        )
        malformed = summarize_commit_checks(
            status_response={
                "state": "success",
                "statuses": [{"context": "validate", "state": "success"}, None],
            },
            check_runs_response={"total_count": 0, "check_runs": []},
        )

        self.assertEqual(incomplete["status"], "UNKNOWN")
        self.assertEqual(malformed["status"], "UNKNOWN")

    def test_paginated_collections_merge_only_complete_consistent_pages(self) -> None:
        complete = merge_paginated_collection(
            [
                {"total_count": 2, "workflow_runs": [{"id": 1}]},
                {"total_count": 2, "workflow_runs": [{"id": 2}]},
            ],
            "workflow_runs",
        )
        incomplete = merge_paginated_collection(
            [{"total_count": 2, "workflow_runs": [{"id": 1}]}],
            "workflow_runs",
        )
        inconsistent = merge_paginated_collection(
            [
                {"total_count": 2, "workflow_runs": [{"id": 1}]},
                {"total_count": 3, "workflow_runs": [{"id": 2}]},
            ],
            "workflow_runs",
        )

        self.assertEqual(complete, {"total_count": 2, "workflow_runs": [{"id": 1}, {"id": 2}]})
        self.assertEqual(incomplete["total_count"], None)
        self.assertEqual(inconsistent["total_count"], None)

    def test_incomplete_and_malformed_workflow_run_inventories_are_unknown(self) -> None:
        sha = "a" * 40
        workflow = {"total_count": 1, "workflows": [{"id": 7, "name": "CI", "state": "active"}]}
        job = {"total_count": 1, "jobs": [{"name": "verify", "status": "completed", "conclusion": "success"}]}
        run = {
            "id": 15,
            "workflow_id": 7,
            "name": "CI",
            "head_branch": "main",
            "head_sha": sha,
            "status": "completed",
            "conclusion": "success",
        }
        incomplete = summarize_exact_main_workflows(
            {"total_count": 2, "workflow_runs": [run]},
            {15: job},
            sha,
            workflow,
        )
        malformed = summarize_exact_main_workflows(
            {"total_count": 1, "workflow_runs": [{"id": 15}]},
            {15: job},
            sha,
            workflow,
        )

        self.assertEqual(incomplete["status"], "UNKNOWN")
        self.assertEqual(incomplete["evidence_status"], "UNKNOWN")
        self.assertEqual(malformed["status"], "UNKNOWN")
        self.assertEqual(malformed["evidence_status"], "UNKNOWN")

    def test_workflows_include_only_runs_on_exact_main_sha_and_jobs(self) -> None:
        current_sha = "a" * 40
        old_sha = "b" * 40
        result = summarize_exact_main_workflows(
            runs_response={
                "total_count": 2,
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
                    ],
                    "total_count": 1,
                }
            },
            expected_sha=current_sha,
            workflows_response={
                "total_count": 1,
                "workflows": [{"id": 1, "name": "Workspace CI", "state": "active"}],
            },
        )

        self.assertEqual(result["status"], "PASSED")
        self.assertEqual(result["evidence_status"], "PASSED")
        self.assertEqual(result["compliance_status"], "PASSED")
        self.assertEqual([run["id"] for run in result["runs"]], [11])
        self.assertEqual(result["runs"][0]["jobs"][0]["name"], "validate")

    def test_missing_expected_workflow_is_not_compliant(self) -> None:
        sha = "c" * 40
        result = summarize_exact_main_workflows(
            runs_response={"total_count": 1, "workflow_runs": [{
                "id": 14,
                "workflow_id": 3,
                "name": "Present CI",
                "head_branch": "main",
                "head_sha": sha,
                "status": "completed",
                "conclusion": "success",
            }]},
            jobs_by_run={14: {"total_count": 1, "jobs": [{"name": "validate", "status": "completed", "conclusion": "success"}]}},
            expected_sha=sha,
            workflows_response={
                "total_count": 2,
                "workflows": [
                    {"id": 3, "name": "Present CI", "state": "active"},
                    {"id": 5, "name": "Required CI", "state": "active"},
                ],
            },
        )

        self.assertEqual(result["status"], "FAILED")
        self.assertEqual(result["evidence_status"], "PASSED")
        self.assertEqual(result["compliance_status"], "FAILED")
        self.assertEqual(result["missing_workflows"], [{"id": 5, "name": "Required CI"}])
        self.assertEqual([run["id"] for run in result["runs"]], [14])

    def test_unavailable_jobs_are_unknown_and_empty_jobs_fail(self) -> None:
        sha = "f" * 40
        runs = {"total_count": 1, "workflow_runs": [{
            "id": 13,
            "workflow_id": 4,
            "name": "CI",
            "head_branch": "main",
            "head_sha": sha,
            "status": "completed",
            "conclusion": "success",
        }]}
        workflows = {"total_count": 1, "workflows": [{"id": 4, "name": "CI", "state": "active"}]}

        unavailable = summarize_exact_main_workflows(runs, {}, sha, workflows)
        empty = summarize_exact_main_workflows(runs, {13: {"total_count": 0, "jobs": []}}, sha, workflows)

        self.assertEqual(unavailable["status"], "UNKNOWN")
        self.assertEqual(unavailable["evidence_status"], "UNKNOWN")
        self.assertEqual(empty["evidence_status"], "PASSED")
        self.assertEqual(empty["status"], "FAILED")

    def test_incomplete_job_inventory_is_unknown(self) -> None:
        sha = "a" * 40
        result = summarize_exact_main_workflows(
            runs_response={"total_count": 1, "workflow_runs": [{
                "id": 15,
                "workflow_id": 7,
                "name": "CI",
                "head_branch": "main",
                "head_sha": sha,
                "status": "completed",
                "conclusion": "success",
            }]},
            jobs_by_run={15: {
                "total_count": 2,
                "jobs": [{"name": "validate", "status": "completed", "conclusion": "success"}],
            }},
            expected_sha=sha,
            workflows_response={"total_count": 1, "workflows": [{"id": 7, "name": "CI", "state": "active"}]},
        )

        self.assertEqual(result["status"], "UNKNOWN")
        self.assertEqual(result["evidence_status"], "UNKNOWN")

    def test_incomplete_workflow_inventory_is_unknown(self) -> None:
        result = summarize_exact_main_workflows(
            runs_response={"total_count": 0, "workflow_runs": []},
            jobs_by_run={},
            expected_sha="1" * 40,
            workflows_response={
                "total_count": 101,
                "workflows": [{"id": 6, "name": "CI", "state": "active"}],
            },
        )

        self.assertEqual(result["status"], "UNKNOWN")
        self.assertEqual(result["evidence_status"], "UNKNOWN")

    def test_skipped_workflow_job_is_unknown(self) -> None:
        sha = "d" * 40
        result = summarize_exact_main_workflows(
            runs_response={
                "total_count": 1,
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
            jobs_by_run={12: {"total_count": 1, "jobs": [{"name": "conditional", "status": "completed", "conclusion": "skipped"}]}},
            expected_sha=sha,
            workflows_response={
                "total_count": 1,
                "workflows": [{"id": 2, "name": "CI", "state": "active"}],
            },
        )

        self.assertEqual(result["status"], "UNKNOWN")
        self.assertEqual(result["evidence_status"], "PASSED")


if __name__ == "__main__":
    unittest.main()
