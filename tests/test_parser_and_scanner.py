"""Tests for SKILL.md parser and marketplace/plugin folder scanner."""

from __future__ import annotations

from pathlib import Path

import pytest

from doppelskill.parser import parse_skill_file
from doppelskill.scanner import discover_skill_files, scan_catalog


def _write_skill(path: Path, content: str) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")
    return path


def test_parse_skill_with_frontmatter(tmp_path: Path) -> None:
    skill_file = _write_skill(
        tmp_path / "vercel-plugin" / "skills" / "deploy-app" / "SKILL.md",
        """---
name: deploy-app
description: Deploy web applications to production and manage rollbacks.
---

# Deploy App

Use this skill when the user wants to push a release to production.
""",
    )
    doc = parse_skill_file(skill_file, root=tmp_path)
    assert doc.name == "deploy-app"
    assert doc.description == "Deploy web applications to production and manage rollbacks."
    assert doc.plugin_name == "vercel-plugin"
    assert "push a release to production" in doc.body
    assert doc.id == "vercel-plugin/skills/deploy-app"


def test_parse_skill_without_frontmatter_uses_fallbacks(tmp_path: Path) -> None:
    skill_file = _write_skill(
        tmp_path / "my-custom-skill" / "SKILL.md",
        """# My Custom Skill

Automatically formats SQL queries and checks for missing indexes.
""",
    )
    doc = parse_skill_file(skill_file, root=tmp_path)
    assert doc.name == "my-custom-skill"
    assert doc.description == "Automatically formats SQL queries and checks for missing indexes."
    assert doc.plugin_name is None


def test_scan_catalog_ignores_junk_dirs_and_excludes_target(tmp_path: Path) -> None:
    s1 = _write_skill(
        tmp_path / "plugins" / "cloud" / "skills" / "deploy" / "SKILL.md",
        "---\nname: deploy\ndescription: Deploy services.\n---\nBody 1",
    )
    s2 = _write_skill(
        tmp_path / "plugins" / "cloud" / "skills" / "secrets" / "SKILL.md",
        "---\nname: secrets\ndescription: Manage secrets.\n---\nBody 2",
    )
    _write_skill(
        tmp_path / "node_modules" / "ignored" / "SKILL.md",
        "---\nname: ignored\n---\nShould not be scanned",
    )
    _write_skill(
        tmp_path / ".git" / "ignored" / "SKILL.md",
        "---\nname: git-ignored\n---\nShould not be scanned",
    )

    files = discover_skill_files(tmp_path)
    assert files == sorted([s1.resolve(), s2.resolve()])

    docs = scan_catalog(tmp_path, exclude_paths={s1})
    assert len(docs) == 1
    assert docs[0].name == "secrets"
    assert docs[0].plugin_name == "cloud"


def test_scan_catalog_missing_dir_raises(tmp_path: Path) -> None:
    with pytest.raises(FileNotFoundError):
        scan_catalog(tmp_path / "does-not-exist")
