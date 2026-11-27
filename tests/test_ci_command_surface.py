from __future__ import annotations

import re
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
MAKEFILE = ROOT / "root-files" / "Makefile"


class CICommandSurfaceTests(unittest.TestCase):
    def test_canonical_workspace_makefile_exposes_p0_commands(self) -> None:
        source = MAKEFILE.read_text(encoding="utf-8")
        required = {
            "check-fast",
            "test-unit",
            "test-affected",
            "test-failed",
            "test-postgres",
            "test-migrations",
            "test-full",
            "benchmark-tests",
            "verify-release",
            "ci-budget",
        }
        declared = set(re.search(r"(?m)^\.PHONY:\s*(.*)$", source).group(1).split())
        defined = set(re.findall(r"(?m)^([a-z][a-z0-9-]*):", source))
        self.assertTrue(required <= declared, f"Missing .PHONY targets: {required - declared}")
        self.assertTrue(required <= defined, f"Missing target recipes: {required - defined}")

    def test_database_and_release_targets_require_exact_disposable_confirmation(self) -> None:
        source = MAKEFILE.read_text(encoding="utf-8")
        for target in ("test-postgres", "test-migrations", "test-full", "verify-release"):
            with self.subTest(target=target):
                recipe = re.search(
                    rf"(?ms)^{re.escape(target)}:\n(.*?)(?=^[a-z][a-z0-9-]*:|\Z)", source
                )
                self.assertIsNotNone(recipe)
                self.assertIn("CONFIRM_DISPOSABLE_DB", recipe.group(1))

    def test_mobile_targets_are_explicit_and_budget_is_account_scoped(self) -> None:
        source = MAKEFILE.read_text(encoding="utf-8")
        for target in ("verify-mobile-admin", "verify-mobile-client", "verify-mobile-shared", "verify-mobile-affected", "verify-mobile-full"):
            with self.subTest(target=target):
                self.assertRegex(source, rf"(?m)^{re.escape(target)}:")
        self.assertIn("--owner unduguvero", source)


if __name__ == "__main__":
    unittest.main()
