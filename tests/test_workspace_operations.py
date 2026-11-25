from __future__ import annotations

import json
import os
import subprocess
import tempfile
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


class WorkspaceOperationsTests(unittest.TestCase):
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
        self.git("add", "README.md")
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
        self.assertEqual(len(report["repositories"]), 1)
        repo = report["repositories"][0]
        self.assertEqual(repo["name"], "sample")
        self.assertEqual(repo["local_main"], repo["cached_origin_main"])
        self.assertIn("[PASSED] canonical fetch and push remotes", repo["findings"])
        self.assertIn("[PASSED] effective Git author identity", repo["findings"])
        self.assertIn("[UNKNOWN] pull requests, required checks, workflows and branch protection need live governance review", repo["findings"])
        self.assertFalse(any(item.startswith("[UNKNOWN]") for item in repo["recent_commits"]))
        report_files = list(self.state.glob("repository-audit-*.json"))
        self.assertEqual(len(report_files), 1)
        self.assertEqual(report_files[0].stat().st_mode & 0o777, 0o600)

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


if __name__ == "__main__":
    unittest.main()
