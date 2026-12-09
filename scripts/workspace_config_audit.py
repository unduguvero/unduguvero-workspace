"""Compare parent workspace files with their canonical templates and scan active paths.

The scanner reports only filenames, line numbers, and reference categories. It
never prints matching content, which lets it inspect private local config files
without exposing credentials. Timestamped logs, evidence, screenshots, and
temporary snapshots and dated migration backups are excluded from the default scan and should be preserved.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from pathlib import PurePosixPath
from typing import Iterable


DEFAULT_MANIFEST = Path(__file__).resolve().parents[1] / "config" / "root-files-manifest.json"

STALE_PATTERNS = {
    "old_workspace": re.compile(r"(?:/home/[^/\s]+/Projects|~/Projects)/undugu-vero"),
    "old_storage": re.compile(r"\.local/share/undugu-vero"),
    "old_owner_repo": re.compile(r"miannilisso/uvse(?:[-/]|\b)"),
    "old_ssh_alias": re.compile(r"github-uvse"),
    "old_workspace_file": re.compile(r"undugu-vero\.code-workspace"),
    "deprecated_docs_repo": re.compile(r"(?<![A-Za-z0-9_])uvse-docs(?![A-Za-z0-9_-])"),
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


def _manifest_paths(manifest_path: Path) -> list[PurePosixPath]:
    try:
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as error:
        raise ValueError("manifest is unreadable or malformed") from error
    files = manifest.get("files") if isinstance(manifest, dict) else None
    if not isinstance(files, list) or not files or any(not isinstance(item, str) for item in files):
        raise ValueError("manifest must contain a non-empty list of file paths")

    paths: list[PurePosixPath] = []
    for item in files:
        path = PurePosixPath(item)
        if (
            path.is_absolute()
            or "\\" in item
            or any(ord(char) < 32 or ord(char) == 127 for char in item)
            or any(part in {"", ".", ".."} for part in item.split("/"))
        ):
            raise ValueError("manifest contains an unsafe path")
        paths.append(path)
    if len(set(paths)) != len(paths):
        raise ValueError("manifest contains duplicate paths")
    return paths


def _has_symlink_component(root: Path, relative: PurePosixPath) -> bool:
    current = root
    for part in relative.parts:
        current /= part
        if current.is_symlink():
            return True
    return False


def template_mismatches(
    workspace_root: Path,
    template_dir: Path,
    manifest_path: Path = DEFAULT_MANIFEST,
) -> list[str]:
    """Return allowlisted missing/different filenames, never file contents."""
    mismatches: list[str] = []
    try:
        paths = _manifest_paths(manifest_path)
    except ValueError:
        return ["root-files-manifest.json (invalid or unreadable)"]

    for relative in paths:
        name = relative.as_posix()
        template = template_dir.joinpath(*relative.parts)
        local = workspace_root.joinpath(*relative.parts)
        if _has_symlink_component(template_dir, relative):
            mismatches.append(f"{name} (unsafe template path)")
        elif not template.is_file():
            mismatches.append(f"{name} (template missing)")
        elif _has_symlink_component(workspace_root, relative):
            mismatches.append(f"{name} (unsafe workspace path)")
        elif not local.is_file():
            mismatches.append(f"{name} (workspace file missing)")
        elif template.read_bytes() != local.read_bytes():
            mismatches.append(f"{name} (differs from template)")
    return mismatches


def active_reference_paths(workspace_root: Path) -> list[tuple[str, Path]]:
    """Return active workspace/config paths; dated historical evidence is excluded."""
    roots = {
        "uvse": workspace_root / "uvse",
        "uvse-api": workspace_root / "uvse-api",
        "uvse-web": workspace_root / "uvse-web",
        "uvse-site": workspace_root / "uvse-site",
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
        "uvse-site": ("AGENTS.md", "README.md", "package.json", ".nvmrc"),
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

    management_root = Path(__file__).resolve().parents[1]
    for relative in _manifest_paths(DEFAULT_MANIFEST):
        path = management_root / "root-files" / Path(*relative.parts)
        add(f"unduguvero-workspace/root-files/{relative.as_posix()}", path)
    for name in ("README.md",):
        add(f"unduguvero-workspace/{name}", management_root / name)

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
                    matches.append(f"{label}:{line_number} [{category}]")
    return matches


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)

    sync = commands.add_parser("check-sync", help="compare parent files with the management repository manifest")
    sync.add_argument("--workspace-root", type=Path, required=True)
    sync.add_argument("--template-dir", type=Path, default=Path(__file__).resolve().parents[1] / "root-files")
    sync.add_argument("--manifest", type=Path, default=DEFAULT_MANIFEST)

    stale = commands.add_parser("stale-refs", help="scan active configuration and report redacted matches")
    stale.add_argument("--workspace-root", type=Path)
    stale.add_argument("--paths", type=Path, nargs="+", help="explicit paths for a focused check")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = _parser().parse_args(argv)
    if args.command == "check-sync":
        mismatches = template_mismatches(args.workspace_root, args.template_dir, args.manifest)
        if mismatches:
            for mismatch in mismatches:
                print(f"Mismatch: {mismatch}")
            return 1
        print(f"Workspace configuration matches the canonical manifest ({len(_manifest_paths(args.manifest))} files).")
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
