"""Compare parent workspace files with their canonical templates and scan active paths.

The scanner reports only filenames, line numbers, and reference categories. It
never prints matching content, which lets it inspect private local config files
without exposing credentials. Timestamped logs, evidence, screenshots, and
temporary snapshots and dated migration backups are excluded from the default scan and should be preserved.
"""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path
from typing import Iterable


TEMPLATE_PAIRS = (
    ("AGENTS.md", "AGENTS.md"),
    ("Makefile", "Makefile"),
    ("unduguvero.code-workspace", "unduguvero.code-workspace"),
)
LEGACY_TEMPLATE_PAIRS = (
    ("AGENTS.example.md", "AGENTS.md"),
    ("Makefile.example", "Makefile"),
    ("unduguvero.code-workspace.example", "unduguvero.code-workspace"),
)

STALE_PATTERNS = {
    "old_workspace": re.compile(r"/home/mianni/Projects/undugu-vero|~/Projects/undugu-vero"),
    "old_storage": re.compile(r"\.local/share/undugu-vero"),
    "old_owner_repo": re.compile(r"miannilisso/uvse(?:[-/]|\b)"),
    "old_ssh_alias": re.compile(r"github-uvse"),
    "old_workspace_file": re.compile(r"undugu-vero\.code-workspace"),
    "deprecated_docs_repo": re.compile(r"uvse-docs"),
}

TEXT_SUFFIXES = {".conf", ".env", ".gradle", ".ini", ".json", ".md", ".properties", ".py", ".sh", ".toml", ".txt", ".yaml", ".yml"}
EXCLUDED_LOCAL_PARTS = {
    ".git",
    ".gradle",
    ".venv",
    "builds",
    "captures",
    "device-qa",
    "evidence",
    "handoff",
    "logs",
    "screenshots",
    "tmp",
    "workspace-migration-backups",
    "__pycache__",
}


def template_mismatches(workspace_root: Path, template_dir: Path) -> list[str]:
    """Return names of missing or different parent files without exposing content."""
    mismatches: list[str] = []
    pairs = TEMPLATE_PAIRS
    if not all((template_dir / name).is_file() for name, _ in TEMPLATE_PAIRS):
        pairs = LEGACY_TEMPLATE_PAIRS
    for template_name, local_name in pairs:
        template = template_dir / template_name
        local = workspace_root / local_name
        if not template.is_file():
            mismatches.append(f"{template_name} (template missing)")
        elif not local.is_file():
            mismatches.append(f"{local_name} (workspace file missing)")
        elif template.read_bytes() != local.read_bytes():
            mismatches.append(f"{local_name} (differs from template)")
    return mismatches


def active_reference_paths(workspace_root: Path) -> list[tuple[str, Path]]:
    """Return active workspace/config paths; dated historical evidence is excluded."""
    roots = {
        "uvse": workspace_root / "uvse",
        "uvse-api": workspace_root / "uvse-api",
        "uvse-web": workspace_root / "uvse-web",
        "uvse-mobile": workspace_root / "uvse-mobile",
        "uvse-nativekit": workspace_root / "uvse-nativekit",
        "uvse-surfacekit": workspace_root / "uvse-surfacekit",
        "uvse-design-tokens": workspace_root / "uvse-design-tokens",
    }
    selected: dict[str, Path] = {}

    def add(label: str, path: Path) -> None:
        if path.is_file():
            selected[label] = path

    for name in ("AGENTS.md", "Makefile", "unduguvero.code-workspace"):
        add(name, workspace_root / name)
    for skill in sorted((workspace_root / ".agents" / "skills").glob("**/SKILL.md")):
        add(skill.relative_to(workspace_root).as_posix(), skill)

    active_repo_files = {
        "uvse": (
            "AGENTS.md", "README.md", "docs/README.md", "docs/UVSE_CODEX_PRODUCTION_MASTER_PROMPT_2026-11-20.md",
            "docs/delivery/implementation-roadmap.md", "docs/status/feature-matrix-2026-11-20.md",
            "docs/workspace/local-orchestration-and-agents.md",
        ),
        "uvse-api": ("AGENTS.md", "README.md", "package.json", "docs/architecture/planned-domains.json"),
        "uvse-web": ("AGENTS.md", "README.md", "package.json", ".nvmrc"),
        "uvse-mobile": ("AGENTS.md", "README.md", "package.json", ".nvmrc"),
        "uvse-nativekit": ("AGENTS.md", "README.md", "package.json", ".nvmrc", "packages/nativekit/src/theme/uvse-brand.ts"),
        "uvse-surfacekit": ("AGENTS.md", "README.md", "package.json", ".nvmrc"),
        "uvse-design-tokens": ("AGENTS.md", "README.md", "package.json", ".nvmrc", "scripts/create-github-repo.sh"),
    }
    for repo, files in active_repo_files.items():
        for rel in files:
            add(f"{repo}/{rel}", roots[repo] / rel)
        for workflow in sorted((roots[repo] / ".github" / "workflows").glob("**/*")):
            if workflow.is_file() and workflow.suffix in {".yaml", ".yml"}:
                add(workflow.relative_to(workspace_root).as_posix(), workflow)

    template_dir = Path(__file__).resolve().parents[1] / "root-files"
    for template in sorted(template_dir.glob("*")):
        if not template.is_file():
            continue
        add(f"unduguvero-workspace/root-files/{template.name}", template)
    add("unduguvero-workspace/root-files/README.md", template_dir / "README.md")

    codex_config = Path.home() / ".codex" / "config.toml"
    add("~/.codex/config.toml", codex_config)

    shared = workspace_root / "_local"
    private_roots = (
        ("_local/runtime", shared / "runtime"),
        ("uvse-api/_local", roots["uvse-api"] / "_local"),
        ("uvse-mobile/_local", roots["uvse-mobile"] / "_local"),
    )
    for label, private_root in private_roots:
        if not private_root.exists():
            continue
        real_root = private_root.resolve()
        for candidate in sorted(real_root.rglob("*")):
            if not candidate.is_file() or candidate.suffix.lower() not in TEXT_SUFFIXES:
                continue
            relative = candidate.relative_to(real_root)
            if EXCLUDED_LOCAL_PARTS.intersection(relative.parts) or candidate.stat().st_size > 4_000_000:
                continue
            display = f"{label}/{relative.as_posix()}"
            selected[display] = candidate

    return sorted(selected.items())


def stale_reference_matches(paths: Iterable[tuple[str, Path]]) -> list[str]:
    """Return redacted file/line/category matches; never include matching text."""
    matches: list[str] = []
    for label, path in paths:
        try:
            if path.stat().st_size > 4_000_000:
                continue
            contents = path.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        if "\0" in contents[:4096]:
            continue
        for line_number, line in enumerate(contents.splitlines(), start=1):
            for category, pattern in STALE_PATTERNS.items():
                if pattern.search(line):
                    # The workspace graph target deliberately unregisters this exact
                    # former root after replacement registrations have been verified.
                    if (
                        category == "old_workspace"
                        and label.endswith(("Makefile", "Makefile.example"))
                        and "legacy_root=" in line
                    ):
                        continue
                    matches.append(f"{label}:{line_number} [{category}]")
    return matches


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)

    sync = commands.add_parser("check-sync", help="compare parent files with canonical UVSE templates")
    sync.add_argument("--workspace-root", type=Path, required=True)
    sync.add_argument("--template-dir", type=Path, default=Path(__file__).resolve().parent)

    stale = commands.add_parser("stale-refs", help="scan active configuration and report redacted matches")
    stale.add_argument("--workspace-root", type=Path)
    stale.add_argument("--paths", type=Path, nargs="+", help="explicit paths for a focused check")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = _parser().parse_args(argv)
    if args.command == "check-sync":
        mismatches = template_mismatches(args.workspace_root, args.template_dir)
        if mismatches:
            for mismatch in mismatches:
                print(f"Mismatch: {mismatch}")
            return 1
        print(f"Workspace configuration matches canonical templates ({len(TEMPLATE_PAIRS)} files).")
        return 0

    if args.paths:
        paths = [(path.name, path) for path in args.paths]
    else:
        workspace_root = args.workspace_root or Path(__file__).resolve().parents[3]
        paths = active_reference_paths(workspace_root)
    matches = stale_reference_matches(paths)
    if matches:
        for match in matches:
            print(f"Stale reference: {match}")
        return 1
    print(f"No stale references in {len(paths)} active configuration files; contents were not printed.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
