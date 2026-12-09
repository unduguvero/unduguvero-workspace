from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[1]
AUDITOR = REPO_ROOT / "scripts" / "workspace_config_audit.py"
sys.path.insert(0, str(AUDITOR.parent))

TEMPLATE_PATHS = (
    "AGENTS.md",
    "Makefile",
    "unduguvero.code-workspace",
    ".agents/skills/example/SKILL.md",
)


class WorkspaceConfigAuditTests(unittest.TestCase):
    def setUp(self) -> None:
        self.assertTrue(AUDITOR.is_file(), "workspace_config_audit.py is not implemented")

    def create_sync_fixture(self, temporary: str, content: str) -> tuple[Path, Path, Path]:
        root = Path(temporary) / "workspace"
        templates = Path(temporary) / "root-files"
        root.mkdir()
        templates.mkdir()
        for relative in TEMPLATE_PATHS:
            for base in (root, templates):
                path = base / relative
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text(content)
        manifest = Path(temporary) / "root-files-manifest.json"
        manifest.write_text(json.dumps({"files": TEMPLATE_PATHS}))
        return root, templates, manifest

    def test_check_sync_accepts_matching_workspace_templates(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root, templates, manifest = self.create_sync_fixture(temporary, "canonical\n")

            result = subprocess.run(
                [
                    sys.executable,
                    str(AUDITOR),
                    "check-sync",
                    "--workspace-root",
                    str(root),
                    "--template-dir",
                    str(templates),
                    "--manifest",
                    str(manifest),
                ],
                check=False,
                capture_output=True,
                text=True,
            )

            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            self.assertIn("4 files", result.stdout)

    def test_check_sync_reports_only_mismatched_filenames(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root, templates, manifest = self.create_sync_fixture(temporary, "PRIVATE_SENTINEL_DO_NOT_PRINT\n")
            for relative in TEMPLATE_PATHS:
                template = templates / relative
                template.write_text(f"canonical:{relative}\n")

            result = subprocess.run(
                [
                    sys.executable,
                    str(AUDITOR),
                    "check-sync",
                    "--workspace-root",
                    str(root),
                    "--template-dir",
                    str(templates),
                    "--manifest",
                    str(manifest),
                ],
                check=False,
                capture_output=True,
                text=True,
            )

            self.assertEqual(result.returncode, 1)
            self.assertIn("AGENTS.md", result.stdout)
            self.assertNotIn("PRIVATE_SENTINEL_DO_NOT_PRINT", result.stdout + result.stderr)

    def test_check_sync_rejects_unsafe_manifest_paths(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary) / "workspace"
            templates = Path(temporary) / "root-files"
            root.mkdir()
            templates.mkdir()
            manifest = Path(temporary) / "manifest.json"
            manifest.write_text(json.dumps({"files": ["../private.env"]}))
            result = subprocess.run(
                [
                    sys.executable,
                    str(AUDITOR),
                    "check-sync",
                    "--workspace-root",
                    str(root),
                    "--template-dir",
                    str(templates),
                    "--manifest",
                    str(manifest),
                ],
                check=False,
                capture_output=True,
                text=True,
            )
            self.assertEqual(result.returncode, 1)
            self.assertIn("root-files-manifest.json (invalid or unreadable)", result.stdout)

    def test_stale_path_scan_redacts_matching_file_contents(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            private_config = Path(temporary) / "private.env"
            private_config.write_text("LOCAL_PATH=/home/example-user/Projects/undugu-vero\nTOKEN=PRIVATE_SENTINEL_DO_NOT_PRINT\n")

            result = subprocess.run(
                [sys.executable, str(AUDITOR), "stale-refs", "--paths", str(private_config)],
                check=False,
                capture_output=True,
                text=True,
            )

            self.assertEqual(result.returncode, 1)
            self.assertIn("private.env:1 [old_workspace]", result.stdout)
            self.assertNotIn("PRIVATE_SENTINEL_DO_NOT_PRINT", result.stdout + result.stderr)

    def test_legacy_workspace_reference_is_not_exempt_from_stale_scan(self) -> None:
        from workspace_config_audit import stale_reference_matches

        with tempfile.TemporaryDirectory() as temporary:
            makefile = Path(temporary) / "Makefile"
            makefile.write_text('legacy_root="/home/example-user/Projects/undugu-vero"\n')
            self.assertEqual(
                stale_reference_matches([("Makefile", makefile)]),
                ["Makefile:1 [old_workspace]"],
            )

    def test_docs_workflow_group_is_not_a_deprecated_repository_reference(self) -> None:
        from workspace_config_audit import stale_reference_matches

        with tempfile.TemporaryDirectory() as temporary:
            workflow = Path(temporary) / "docs-ci.yml"
            workflow.write_text("group: uvse-docs-${{ github.ref }}\n")
            self.assertEqual(stale_reference_matches([("docs-ci.yml", workflow)]), [])

    def test_deprecated_docs_repository_name_is_still_reported(self) -> None:
        from workspace_config_audit import stale_reference_matches

        with tempfile.TemporaryDirectory() as temporary:
            workflow = Path(temporary) / "deploy.yml"
            workflow.write_text("repository: unduguvero/uvse-docs\n")
            self.assertEqual(
                stale_reference_matches([("deploy.yml", workflow)]),
                ["deploy.yml:1 [deprecated_docs_repo]"],
            )

    def test_active_reference_scan_excludes_dated_production_audit(self) -> None:
        from workspace_config_audit import active_reference_paths

        with tempfile.TemporaryDirectory() as temporary:
            hub = Path(temporary) / "uvse"
            current = hub / "AGENTS.md"
            historical = hub / "docs/status/production-audit-2026-11-20.md"
            current.parent.mkdir(parents=True)
            historical.parent.mkdir(parents=True)
            current.write_text("Current agent guidance\n")
            historical.write_text("Historical snapshot\n")

            labels = {label for label, _ in active_reference_paths(Path(temporary))}

            self.assertIn("uvse/AGENTS.md", labels)
            self.assertNotIn("uvse/docs/status/production-audit-2026-11-20.md", labels)
            self.assertIn(
                "unduguvero-workspace/root-files/.agents/skills/graph-impact/SKILL.md",
                labels,
            )

    def test_active_reference_scan_excludes_preserved_migration_backups(self) -> None:
        from workspace_config_audit import active_reference_paths

        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            active = root / "_local/runtime/config.sh"
            backup = root / "_local/runtime/workspace-migration-backups/2026-11-25/autolinking.json"
            active.parent.mkdir(parents=True)
            backup.parent.mkdir(parents=True)
            active.write_text("CURRENT_CONFIG=true\n")
            backup.write_text("pre-migration snapshot\n")

            labels = {label for label, _ in active_reference_paths(root)}

            self.assertIn("_local/runtime/config.sh", labels)
            self.assertFalse(any("workspace-migration-backups" in label for label in labels))

    def test_active_reference_scan_includes_uvse_site_sources_and_workflow(self) -> None:
        from workspace_config_audit import active_reference_paths

        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            site = root / "uvse-site"
            (site / ".github" / "workflows").mkdir(parents=True)
            for name in ("README.md", "package.json", ".nvmrc"):
                (site / name).write_text("active site configuration\n")
            workflow = site / ".github" / "workflows" / "site-ci.yml"
            workflow.write_text("name: Site CI\n")

            labels = {label for label, _ in active_reference_paths(root)}

            self.assertIn("uvse-site/README.md", labels)
            self.assertIn("uvse-site/package.json", labels)
            self.assertIn("uvse-site/.nvmrc", labels)
            self.assertIn("uvse-site/.github/workflows/site-ci.yml", labels)


if __name__ == "__main__":
    unittest.main()
