from __future__ import annotations

import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
import sys


REPO_ROOT = Path(__file__).resolve().parents[1]
AUDITOR = REPO_ROOT / "scripts" / "workspace_config_audit.py"
sys.path.insert(0, str(AUDITOR.parent))
TEMPLATE_NAMES = {
    "AGENTS.example.md": "AGENTS.md",
    "Makefile.example": "Makefile",
    "unduguvero.code-workspace.example": "unduguvero.code-workspace",
}


class WorkspaceConfigAuditTests(unittest.TestCase):
    def setUp(self) -> None:
        self.assertTrue(AUDITOR.is_file(), "workspace_config_audit.py is not implemented")

    def test_check_sync_accepts_matching_workspace_templates(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary) / "workspace"
            templates = Path(temporary) / "templates"
            root.mkdir()
            templates.mkdir()
            for template_name, local_name in TEMPLATE_NAMES.items():
                content = f"canonical:{template_name}\n"
                (templates / template_name).write_text(content)
                (root / local_name).write_text(content)

            result = subprocess.run(
                [sys.executable, str(AUDITOR), "check-sync", "--workspace-root", str(root), "--template-dir", str(templates)],
                check=False,
                capture_output=True,
                text=True,
            )

            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            self.assertIn("3 files", result.stdout)

    def test_check_sync_reports_only_mismatched_filenames(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary) / "workspace"
            templates = Path(temporary) / "templates"
            root.mkdir()
            templates.mkdir()
            for template_name, local_name in TEMPLATE_NAMES.items():
                (templates / template_name).write_text(f"canonical:{template_name}\n")
                (root / local_name).write_text("PRIVATE_SENTINEL_DO_NOT_PRINT\n")

            result = subprocess.run(
                [sys.executable, str(AUDITOR), "check-sync", "--workspace-root", str(root), "--template-dir", str(templates)],
                check=False,
                capture_output=True,
                text=True,
            )

            self.assertEqual(result.returncode, 1)
            self.assertIn("AGENTS.md", result.stdout)
            self.assertNotIn("PRIVATE_SENTINEL_DO_NOT_PRINT", result.stdout + result.stderr)

    def test_stale_path_scan_redacts_matching_file_contents(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            private_config = Path(temporary) / "private.env"
            private_config.write_text("LOCAL_PATH=/home/mianni/Projects/undugu-vero\nTOKEN=PRIVATE_SENTINEL_DO_NOT_PRINT\n")

            result = subprocess.run(
                [sys.executable, str(AUDITOR), "stale-refs", "--paths", str(private_config)],
                check=False,
                capture_output=True,
                text=True,
            )

            self.assertEqual(result.returncode, 1)
            self.assertIn("private.env:1 [old_workspace]", result.stdout)
            self.assertNotIn("PRIVATE_SENTINEL_DO_NOT_PRINT", result.stdout + result.stderr)

    def test_graph_cleanup_legacy_root_is_an_intentional_exception(self) -> None:
        from workspace_config_audit import stale_reference_matches

        with tempfile.TemporaryDirectory() as temporary:
            makefile = Path(temporary) / "Makefile"
            makefile.write_text('legacy_root="/home/mianni/Projects/undugu-vero"\n')
            self.assertEqual(stale_reference_matches([("Makefile", makefile)]), [])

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


if __name__ == "__main__":
    unittest.main()
