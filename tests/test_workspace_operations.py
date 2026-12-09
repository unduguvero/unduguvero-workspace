from __future__ import annotations

import json
import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

from scripts.audit_helpers import workflow_content_identity


ROOT = Path(__file__).resolve().parents[1]


class WorkspaceOperationsTests(unittest.TestCase):
    def test_site_is_a_product_repo_before_the_management_sibling(self) -> None:
        repositories = json.loads(
            (ROOT / "config" / "repositories.json").read_text(encoding="utf-8")
        )["repositories"]

        self.assertIn("uvse-site", repositories[:-1])
        self.assertEqual(repositories[-1], "unduguvero-workspace")

    def test_site_workspace_folder_and_tasks_are_unique(self) -> None:
        workspace = json.loads(
            (ROOT / "root-files" / "unduguvero.code-workspace").read_text(encoding="utf-8")
        )

        folders = [folder["name"] for folder in workspace["folders"]]
        self.assertEqual(folders.count("uvse-site"), 1)

        task_labels = [task["label"] for task in workspace["tasks"]["tasks"]]
        for label in ("Site: lint", "Site: typecheck", "Site: build"):
            self.assertEqual(task_labels.count(label), 1)

    def setUp(self) -> None:
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        base = Path(self.temporary.name)
        self.workspace = base / "workspace"
        self.workspace.mkdir()
        self.repo = self.workspace / "sample"
        self.repo.mkdir()
        self.state = base / "state"
        self.state.mkdir()
        self.manifest = base / "repositories.json"
        self.manifest.write_text(json.dumps({"repositories": ["sample"]}))
        self.git("init", "-b", "main")
        self.git("config", "user.name", "Undugu Vero")
        self.git("config", "user.email", "316181299+unduguvero@users.noreply.github.com")
        (self.repo / "README.md").write_text("fixture\n")
        workflow = self.repo / ".github" / "workflows" / "ci.yml"
        workflow.parent.mkdir(parents=True)
        workflow.write_text(
            "name: CI\non: push\njobs:\n  validate:\n    runs-on: ubuntu-latest\n",
            encoding="utf-8",
        )
        self.git("add", "README.md", ".github/workflows/ci.yml")
        self.git("commit", "-m", "fixture")
        self.git("remote", "add", "origin", "git@github-unduguvero:unduguvero/sample.git")
        self.git("update-ref", "refs/remotes/origin/main", "HEAD")

    def git(self, *args: str) -> str:
        result = subprocess.run(
            ["git", "-C", str(self.repo), *args],
            check=True,
            capture_output=True,
            text=True,
        )
        return result.stdout.strip()

    def run_script(self, script: str, *args: str) -> subprocess.CompletedProcess[str]:
        environment = os.environ.copy()
        environment["UNDUGUVERO_STATE_DIR"] = str(self.state)
        return subprocess.run(
            [
                "bash",
                str(ROOT / "scripts" / script),
                "--workspace-root",
                str(self.workspace),
                "--repositories-manifest",
                str(self.manifest),
                *args,
            ],
            check=False,
            capture_output=True,
            text=True,
            env=environment,
        )

    def test_offline_audit_emits_structured_private_report(self) -> None:
        result = self.run_script("unduguvero-repo-audit.sh", "--offline", "--format", "json")

        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        report = json.loads(result.stdout)
        self.assertEqual(report["format"], "unduguvero-repository-audit-v1")
        self.assertEqual(report["mode"], "offline")
        self.assertEqual(report["workspace_root"], str(self.workspace))
        self.assertTrue(report["timestamp"])
        self.assertEqual(report["github_account"], "SKIPPED")
        self.assertEqual(report["failed"], 0)
        self.assertEqual(report["workspace_checks"]["fixture"]["status"], "SKIPPED")
        self.assertEqual(len(report["repositories"]), 1)
        repo = report["repositories"][0]
        self.assertEqual(repo["name"], "sample")
        self.assertEqual(repo["local_main"], repo["cached_origin_main"])
        self.assertEqual(repo["staged_status"], "CLEAN")
        self.assertEqual(repo["unstaged_status"], "CLEAN")
        self.assertIn("INTEGRATED main", repo["local_branch_tips"][0])
        self.assertIn("[PASSED] canonical fetch and push remotes", repo["findings"])
        self.assertIn("[PASSED] effective Git author identity", repo["findings"])
        self.assertEqual(repo["governance"]["status"]["status"], "SKIPPED")
        self.assertIn("[SKIPPED] live repository governance (offline)", repo["findings"])
        self.assertFalse(any(item.startswith("[UNKNOWN]") for item in repo["recent_commits"]))
        report_files = list(self.state.glob("repository-audit-*.json"))
        self.assertEqual(len(report_files), 1)
        self.assertEqual(report_files[0].stat().st_mode & 0o777, 0o600)

    def test_offline_audit_never_invokes_github_cli(self) -> None:
        fake_bin = Path(self.temporary.name) / "bin"
        fake_bin.mkdir()
        invoked = Path(self.temporary.name) / "gh-invoked"
        fake_gh = fake_bin / "gh-unduguvero"
        fake_gh.write_text(f"#!/bin/sh\ntouch '{invoked}'\nexit 0\n")
        fake_gh.chmod(0o755)
        environment = os.environ.copy()
        environment["UNDUGUVERO_STATE_DIR"] = str(self.state)
        environment["PATH"] = f"{fake_bin}:{environment['PATH']}"

        result = subprocess.run(
            [
                "bash",
                str(ROOT / "scripts" / "unduguvero-repo-audit.sh"),
                "--offline",
                "--format",
                "json",
                "--workspace-root",
                str(self.workspace),
                "--repositories-manifest",
                str(self.manifest),
            ],
            check=False,
            capture_output=True,
            text=True,
            env=environment,
        )

        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertFalse(invoked.exists())

    def test_fetch_audit_summarizes_github_governance_from_fixtures(self) -> None:
        bare = Path(self.temporary.name) / "origin.git"
        subprocess.run(["git", "init", "--bare", str(bare)], check=True, capture_output=True)
        subprocess.run(
            ["git", "-C", str(self.repo), "push", str(bare), "main"],
            check=True,
            capture_output=True,
        )
        subprocess.run(
            ["git", f"--git-dir={bare}", "symbolic-ref", "HEAD", "refs/heads/main"],
            check=True,
            capture_output=True,
        )
        sha = self.git("rev-parse", "HEAD")
        fake_bin = Path(self.temporary.name) / "bin"
        fake_bin.mkdir()
        fake_gh = fake_bin / "gh-unduguvero"
        fake_gh.write_text(
            """#!/usr/bin/env python3
import json
import os
import sys

args = sys.argv[1:]
sha = os.environ["GH_FIXTURE_SHA"]

def respond(payload):
    if "--slurp" in args:
        payload = [payload]
    print(json.dumps(payload))

if args[:2] == ["api", "user"]:
    print("unduguvero")
elif args and args[0] == "api":
    endpoint = next((arg for arg in args[1:] if arg.startswith("repos/")), "")
    if endpoint == "repos/unduguvero/sample":
        respond({"owner": {"login": "unduguvero"}, "default_branch": "main"})
    elif endpoint == "repos/unduguvero/sample/branches/main":
        print(sha)
    elif endpoint.endswith("/commits/" + sha + "/status"):
        respond({"state": "success", "statuses": []})
    elif endpoint.endswith("/check-runs?per_page=100"):
        respond({"total_count": 1, "check_runs": [{"id": 10, "name": "ci", "status": "completed", "conclusion": "success"}]})
    elif endpoint == "repos/unduguvero/sample/branches/main/protection":
        respond({"required_status_checks": {"strict": True, "contexts": ["ci"]}})
    elif endpoint == "repos/unduguvero/sample/rulesets?includes_parents=true":
        print("[]")
    elif endpoint == "repos/unduguvero/sample/actions/runs?branch=main&per_page=100":
        respond({
            "total_count": 1,
            "workflow_runs": [{
                "id": 77,
                "run_number": 1,
                "workflow_id": 5,
                "name": "CI",
                "head_branch": "main",
                "head_sha": sha,
                "event": "push",
                "status": "completed",
                "conclusion": "success",
                "run_attempt": 1,
            }],
        })
    elif endpoint == "repos/unduguvero/sample/actions/workflows?per_page=100":
        respond({"total_count": 1, "workflows": [{"id": 5, "path": ".github/workflows/ci.yml", "name": "CI", "state": "active"}]})
    elif endpoint == "repos/unduguvero/sample/actions/runs/77/jobs?per_page=100&filter=latest":
        respond({"total_count": 1, "jobs": [{"id": 88, "name": "validate", "status": "completed", "conclusion": "success", "run_attempt": 1}]})
    else:
        sys.exit(2)
elif args[:2] == ["pr", "list"]:
    print("[]")
else:
    sys.exit(2)
"""
        )
        fake_gh.chmod(0o755)
        environment = os.environ.copy()
        environment["UNDUGUVERO_STATE_DIR"] = str(self.state)
        environment["PATH"] = f"{fake_bin}:{environment['PATH']}"
        environment["GH_FIXTURE_SHA"] = sha
        source_identity = workflow_content_identity(self.repo, sha)
        self.assertIsNotNone(source_identity)
        workflow_policy = Path(self.temporary.name) / "workflow-expectations.json"
        workflow_policy.write_text(json.dumps({"entries": [
            {
                "owner_repo": "unduguvero/sample",
                "ref": "refs/heads/main",
                "event": "push",
                "source_status": "established",
                "workflow_identity": source_identity,
                "workflows": [{
                    "path": ".github/workflows/ci.yml",
                    "name": "CI",
                    "jobs": ["validate"],
                    "conditional_jobs": [],
                }],
            },
            {
                "owner_repo": "unduguvero/sample",
                "ref": "refs/heads/main",
                "event": "workflow_dispatch",
                "source_status": "inapplicable",
                "workflow_identity": source_identity,
                "source_note": "No manual trigger in fixture source.",
                "workflows": [],
            },
        ]}), encoding="utf-8")
        environment["WORKFLOW_EXPECTATIONS_PATH"] = str(workflow_policy)
        real_git = shutil.which("git")
        self.assertIsNotNone(real_git)
        fake_git = fake_bin / "git"
        fake_git.write_text(
            f"""#!/bin/sh
for argument in "$@"; do
  if [ "$argument" = fetch ]; then exit 0; fi
done
exec '{real_git}' "$@"
"""
        )
        fake_git.chmod(0o755)

        result = subprocess.run(
            [
                "bash",
                str(ROOT / "scripts" / "unduguvero-repo-audit.sh"),
                "--fetch",
                "--format",
                "json",
                "--workspace-root",
                str(self.workspace),
                "--repositories-manifest",
                str(self.manifest),
            ],
            check=False,
            capture_output=True,
            text=True,
            env=environment,
        )

        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        report = json.loads(result.stdout)
        repo = report["repositories"][0]
        self.assertEqual(repo["live_main"], sha)
        self.assertEqual(repo["governance"]["repository_metadata"]["status"], "PASSED")
        self.assertEqual(repo["governance"]["pull_requests"]["status"], "PASSED")
        self.assertEqual(repo["governance"]["branch_governance"]["required_checks"], ["ci"])
        self.assertEqual(repo["governance"]["branch_governance"]["evidence_status"], "PASSED")
        self.assertEqual(repo["governance"]["branch_governance"]["compliance_status"], "PASSED")
        self.assertEqual(repo["governance"]["commit_checks"]["status"], "PASSED")
        self.assertEqual(repo["governance"]["exact_main_workflows"]["status"], "PASSED")
        self.assertEqual(repo["governance"]["exact_main_workflows"]["evidence_status"], "PASSED")
        self.assertEqual(repo["governance"]["exact_main_workflows"]["expected_workflows"], [{"id": 5, "name": "CI"}])
        self.assertEqual(repo["governance"]["exact_main_workflows"]["runs"][0]["jobs"][0]["name"], "validate")
        self.assertEqual(report["workspace_checks"]["fixture"]["status"], "SKIPPED")

    def test_offline_isolation_does_not_invoke_github_cli(self) -> None:
        fake_bin = Path(self.temporary.name) / "bin"
        fake_bin.mkdir()
        invoked = Path(self.temporary.name) / "gh-invoked"
        fake_gh = fake_bin / "gh-unduguvero"
        fake_gh.write_text(f"#!/bin/sh\ntouch '{invoked}'\nexit 0\n")
        fake_gh.chmod(0o755)
        environment = os.environ.copy()
        environment["UNDUGUVERO_WORKSPACE_ROOT"] = str(self.workspace)
        environment["PATH"] = f"{fake_bin}:{environment['PATH']}"

        result = subprocess.run(
            [
                "bash",
                str(ROOT / "scripts" / "workspace-isolation-check.sh"),
                "--offline",
                "--repositories-manifest",
                str(self.manifest),
            ],
            check=False,
            capture_output=True,
            text=True,
            env=environment,
        )

        self.assertIn("[SKIPPED] dedicated GitHub identity (offline mode)", result.stdout)
        self.assertFalse(invoked.exists())

    def test_android_doctor_does_not_start_adb_or_create_state(self) -> None:
        mobile = self.workspace / "uvse-mobile"
        api = self.workspace / "uvse-api"
        mobile.mkdir()
        api.mkdir()
        (mobile / "package.json").write_text("{}\n")
        (mobile / ".nvmrc").write_text("24.22.3\n")
        (api / "pyproject.toml").write_text("[project]\nname='fixture'\n")
        fake_bin = Path(self.temporary.name) / "bin"
        fake_bin.mkdir()
        adb_invoked = Path(self.temporary.name) / "adb-invoked"
        adb = fake_bin / "adb"
        adb.write_text(f"#!/bin/sh\ntouch '{adb_invoked}'\nexit 0\n")
        adb.chmod(0o755)
        pgrep = fake_bin / "pgrep"
        pgrep.write_text("#!/bin/sh\nexit 1\n")
        pgrep.chmod(0o755)
        state_home = Path(self.temporary.name) / "xdg-state"
        environment = os.environ.copy()
        environment["PATH"] = f"{fake_bin}:{environment['PATH']}"
        environment["UVSE_WORKSPACE_ROOT"] = str(self.workspace)
        environment["ANDROID_HOME"] = str(Path(self.temporary.name) / "android-sdk")
        environment["XDG_STATE_HOME"] = str(state_home)

        result = subprocess.run(
            ["bash", str(ROOT / "root-files" / "scripts" / "android-device.sh"), "doctor"],
            check=False,
            capture_output=True,
            text=True,
            env=environment,
        )

        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("ADB server is stopped; doctor leaves it stopped.", result.stdout)
        self.assertFalse(adb_invoked.exists())
        self.assertFalse((state_home / "unduguvero" / "android").exists())

    def test_offline_audit_fails_noncanonical_remote(self) -> None:
        self.git("remote", "set-url", "origin", "git@github.com:someone-else/sample.git")

        result = self.run_script("unduguvero-repo-audit.sh", "--offline")

        self.assertEqual(result.returncode, 1)
        self.assertIn("[FAILED] canonical fetch and push remotes", result.stdout)

    def test_sync_check_is_read_only_for_clean_main(self) -> None:
        head_before = self.git("rev-parse", "HEAD")

        result = self.run_script("sync-main.sh", "--check")

        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("[READY] sample branch=main behind=0", result.stdout)
        self.assertEqual(self.git("rev-parse", "HEAD"), head_before)
        self.assertEqual(self.git("branch", "--show-current"), "main")

    def test_sync_check_blocks_dirty_tree_without_modifying_it(self) -> None:
        local_file = self.repo / "local-change.txt"
        local_file.write_text("keep\n")

        result = self.run_script("sync-main.sh", "--check")

        self.assertEqual(result.returncode, 1)
        self.assertIn("[BLOCKED] sample:", result.stdout)
        self.assertTrue(local_file.is_file())
        self.assertEqual(self.git("branch", "--show-current"), "main")

    def test_sync_check_blocks_feature_branch_without_switching(self) -> None:
        self.git("switch", "-c", "feature/local-work")

        result = self.run_script("sync-main.sh", "--check")

        self.assertEqual(result.returncode, 1)
        self.assertIn("current branch is feature/local-work", result.stdout)
        self.assertEqual(self.git("branch", "--show-current"), "feature/local-work")

    def test_sync_check_blocks_unintegrated_local_commits_without_switching(self) -> None:
        self.git("switch", "-c", "feature/pending-work")
        (self.repo / "pending.txt").write_text("keep on feature\n")
        self.git("add", "pending.txt")
        self.git("commit", "-m", "pending work")
        self.git("switch", "main")

        result = self.run_script("sync-main.sh", "--check")

        self.assertEqual(result.returncode, 1)
        self.assertIn("unintegrated local commits on feature/pending-work", result.stdout)
        self.assertEqual(self.git("branch", "--show-current"), "main")
        self.assertEqual(self.git("show", "feature/pending-work:pending.txt"), "keep on feature")

    def test_sync_check_handles_missing_local_main_without_git_fatal_output(self) -> None:
        self.git("switch", "-c", "feature/no-main")
        self.git("branch", "-D", "main")

        result = self.run_script("sync-main.sh", "--check")

        self.assertEqual(result.returncode, 1)
        self.assertIn("local or cached origin main is unavailable", result.stdout)
        self.assertNotIn("fatal:", result.stdout + result.stderr)
        self.assertEqual(self.git("branch", "--show-current"), "feature/no-main")

    def test_bootstrap_refuses_to_clone_for_wrong_github_identity(self) -> None:
        base = Path(self.temporary.name)
        fake_bin = base / "bin"
        fake_bin.mkdir()
        clone_log = base / "clone-attempted"
        gh = fake_bin / "gh-unduguvero"
        git = fake_bin / "git"
        real_git = shutil.which("git")
        self.assertIsNotNone(real_git)
        gh.write_text("#!/usr/bin/env bash\nprintf 'personal-account\\n'\n")
        git.write_text(
            "#!/usr/bin/env bash\n"
            f"if [[ \"${{1:-}}\" == clone ]]; then touch '{clone_log}'; exit 41; fi\n"
            f"exec '{real_git}' \"$@\"\n"
        )
        gh.chmod(0o755)
        git.chmod(0o755)
        environment = os.environ.copy()
        environment["PATH"] = f"{fake_bin}:{os.environ['PATH']}"
        result = subprocess.run(
            [
                "bash",
                str(ROOT / "scripts" / "bootstrap-workspace.sh"),
                "--apply",
                "--workspace-root",
                str(self.workspace),
            ],
            check=False,
            capture_output=True,
            text=True,
            env=environment,
        )

        self.assertNotEqual(result.returncode, 0)
        self.assertIn("Validation failed", result.stderr)
        self.assertFalse(clone_log.exists())

    def test_bootstrap_refuses_to_clone_before_root_conflict_is_resolved(self) -> None:
        base = Path(self.temporary.name)
        fake_bin = base / "bin"
        fake_bin.mkdir()
        clone_log = base / "clone-attempted"
        gh = fake_bin / "gh-unduguvero"
        git = fake_bin / "git"
        real_git = shutil.which("git")
        self.assertIsNotNone(real_git)
        gh.write_text("#!/usr/bin/env bash\nprintf 'unduguvero\\n'\n")
        git.write_text(
            "#!/usr/bin/env bash\n"
            f"if [[ \"${{1:-}}\" == clone ]]; then touch '{clone_log}'; exit 41; fi\n"
            f"exec '{real_git}' \"$@\"\n"
        )
        gh.chmod(0o755)
        git.chmod(0o755)
        conflict = self.workspace / "AGENTS.md"
        conflict.write_text("keep user-owned root file\n")
        environment = os.environ.copy()
        environment["PATH"] = f"{fake_bin}:{os.environ['PATH']}"

        result = subprocess.run(
            [
                "bash",
                str(ROOT / "scripts" / "bootstrap-workspace.sh"),
                "--apply",
                "--workspace-root",
                str(self.workspace),
            ],
            check=False,
            capture_output=True,
            text=True,
            env=environment,
        )

        self.assertNotEqual(result.returncode, 0)
        self.assertIn("Root restoration preflight failed", result.stderr)
        self.assertFalse(clone_log.exists())
        self.assertEqual(conflict.read_text(), "keep user-owned root file\n")


if __name__ == "__main__":
    unittest.main()
