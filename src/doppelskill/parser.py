"""Parser for SKILL.md files with YAML frontmatter."""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any

import yaml

from doppelskill.models import SkillDocument

_FRONTMATTER_RE = re.compile(r"\A---\s*\r?\n(.*?)\r?\n---\s*(?:\r?\n|\Z)", re.DOTALL)


def _infer_plugin_name(path: Path, root: Path | None = None) -> str | None:
    """Infer a plugin or marketplace namespace from directory structure.

    Common layouts supported:
    - <root>/<plugin>/skills/<skill>/SKILL.md -> <plugin>
    - <root>/plugins/<plugin>/skills/<skill>/SKILL.md -> <plugin>
    - <root>/<skill>/SKILL.md -> None
    """
    try:
        rel = path.resolve().relative_to(root.resolve()) if root else path
    except ValueError:
        rel = path

    parts = list(rel.parts)
    if "skills" in parts:
        idx = parts.index("skills")
        if idx > 0:
            candidate = parts[idx - 1]
            if candidate not in {".", "plugins", "marketplace"}:
                return candidate
    if "plugins" in parts:
        idx = parts.index("plugins")
        if idx + 1 < len(parts) - 1:
            return parts[idx + 1]
    return None


def _build_skill_id(name: str, path: Path, root: Path | None = None) -> str:
    """Build a stable, readable skill identifier."""
    if root is not None:
        try:
            rel = path.resolve().relative_to(root.resolve())
            return rel.parent.as_posix() if rel.parent.as_posix() != "." else rel.stem
        except ValueError:
            pass
    return name


def parse_skill_file(path: str | Path, root: Path | None = None) -> SkillDocument:
    """Parse a SKILL.md file into a structured SkillDocument."""
    skill_path = Path(path).expanduser().resolve()
    if not skill_path.is_file():
        raise FileNotFoundError(f"Skill file not found: {skill_path}")

    raw_text = skill_path.read_text(encoding="utf-8")
    frontmatter: dict[str, Any] = {}
    body = raw_text

    match = _FRONTMATTER_RE.match(raw_text)
    if match:
        fm_text = match.group(1)
        body = raw_text[match.end() :]
        try:
            parsed = yaml.safe_load(fm_text)
            if isinstance(parsed, dict):
                frontmatter = parsed
        except yaml.YAMLError:
            # Gracefully fall back if a skill has non-standard frontmatter
            frontmatter = {}

    fallback_name = skill_path.parent.name if skill_path.name.lower() == "skill.md" else skill_path.stem
    name = str(frontmatter.get("name") or fallback_name).strip()
    description = str(frontmatter.get("description") or "").strip()

    # If no description in frontmatter, use the first non-heading paragraph as a fallback
    if not description:
        for line in body.splitlines():
            stripped = line.strip()
            if stripped and not stripped.startswith("#"):
                description = stripped[:300]
                break

    plugin_name = _infer_plugin_name(skill_path, root=root)
    skill_id = _build_skill_id(name=name, path=skill_path, root=root)

    return SkillDocument(
        id=skill_id,
        name=name,
        description=description,
        body=body.strip(),
        path=skill_path,
        plugin_name=plugin_name,
        frontmatter=frontmatter,
    )
