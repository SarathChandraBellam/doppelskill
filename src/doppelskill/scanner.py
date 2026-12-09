"""Filesystem scanner for discovering SKILL.md files in marketplaces or plugin folders."""

from __future__ import annotations

import os
from pathlib import Path

from doppelskill.models import SkillDocument
from doppelskill.parser import parse_skill_file

DEFAULT_IGNORED_DIRS: frozenset[str] = frozenset(
    {
        ".git",
        ".hg",
        ".svn",
        ".venv",
        "venv",
        "node_modules",
        "__pycache__",
        ".pytest_cache",
        ".mypy_cache",
        ".ruff_cache",
        "dist",
        "build",
    }
)


def discover_skill_files(
    catalog_dir: str | Path,
    *,
    skill_filename: str = "SKILL.md",
    exclude_paths: set[Path] | None = None,
    ignored_dirs: frozenset[str] = DEFAULT_IGNORED_DIRS,
) -> list[Path]:
    """Recursively find all SKILL.md files inside a marketplace or plugin directory."""
    root = Path(catalog_dir).expanduser().resolve()
    if not root.exists():
        raise FileNotFoundError(f"Catalog directory not found: {root}")
    if not root.is_dir():
        raise NotADirectoryError(f"Catalog path is not a directory: {root}")

    excluded = {p.expanduser().resolve() for p in (exclude_paths or set())}
    target_name_lower = skill_filename.lower()
    discovered: list[Path] = []

    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = sorted(d for d in dirnames if d not in ignored_dirs)
        for fname in sorted(filenames):
            if fname.lower() == target_name_lower:
                full_path = (Path(dirpath) / fname).resolve()
                if full_path not in excluded:
                    discovered.append(full_path)

    return discovered


def scan_catalog(
    catalog_dir: str | Path,
    *,
    skill_filename: str = "SKILL.md",
    exclude_paths: set[Path] | None = None,
) -> list[SkillDocument]:
    """Scan a marketplace or plugin folder and parse all discovered skills."""
    root = Path(catalog_dir).expanduser().resolve()
    files = discover_skill_files(
        root,
        skill_filename=skill_filename,
        exclude_paths=exclude_paths,
    )
    return [parse_skill_file(file_path, root=root) for file_path in files]
