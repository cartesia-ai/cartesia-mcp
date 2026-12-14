"""Skill tools: serve the cartesia-ai/skills skills bundled into the package.
scripts/fetch_skills.py downloads them at build time, pinned to one commit."""

from __future__ import annotations

import functools
import typing
from pathlib import Path

from mcp.server.mcpserver.exceptions import ToolError
from pydantic import Field

from cartesia_mcp.mcp_app import _read_only_tool, mcp

SKILLS_DIR = Path(__file__).resolve().parent / "skills"
SKILLS_REPO_URL = "https://github.com/cartesia-ai/skills/tree/main/skills"


def parse_frontmatter(text: str) -> dict[str, str]:
    """Read flat `key: value` frontmatter; anything richer raises rather than being misread."""
    lines = text.splitlines()
    if not lines or lines[0] != "---" or "---" not in lines[1:]:
        raise ValueError("SKILL.md must start with --- frontmatter")
    fields: dict[str, str] = {}
    for line in lines[1 : lines.index("---", 1)]:
        key, sep, value = line.partition(":")
        if not sep or not key.strip() or not value.strip() or line[0].isspace():
            raise ValueError(f"unsupported frontmatter line: {line!r}")
        fields[key.strip()] = value.strip()
    return fields


@functools.cache
def _load_skills() -> dict[str, dict[str, str]]:
    """Return {skill name: {path in skill: text}}; raises until fetch_skills.py has run."""
    skills = {
        skill_md.parent.name: {
            path.relative_to(skill_md.parent).as_posix(): path.read_text(encoding="utf-8")
            for path in sorted(skill_md.parent.rglob("*"))
            if path.is_file()
        }
        for skill_md in sorted(SKILLS_DIR.glob("*/SKILL.md"))
    }
    if not skills:
        raise ToolError(
            f"Cartesia's skills aren't bundled in this build of the server. Read them at {SKILLS_REPO_URL} "
            "instead (each skill is a folder with a SKILL.md). Server developers: run scripts/fetch_skills.py."
        )
    return skills


@mcp.tool(
    annotations=_read_only_tool("List Cartesia skills"),
    description="""
        List Cartesia's skills: written guides for building, testing and debugging Managed Agents and for using Cartesia's speech APIs in code. Each skill's description says when to use it.

        When a task matches a skill's description, read it with `get_skill` before acting.

        Skip this if you already have Cartesia's skills from a Cartesia plugin (skills named cartesia-*). They are the same skills.
        """,
)
def list_skills() -> list[dict[str, typing.Any]]:
    return [
        {
            "name": name,
            "description": parse_frontmatter(files["SKILL.md"])["description"],
            "files": sorted(files),
        }
        for name, files in _load_skills().items()
    ]


@mcp.tool(
    annotations=_read_only_tool("Get a Cartesia skill"),
    description="""
        Read a Cartesia skill from `list_skills`. Returns its SKILL.md by default, or one of its other files by `path`.

        Links inside a skill file are relative to the skill's folder, so pass them as `path` unchanged (for example `references/example-prompt.md`). A link starting `../<other-skill>/` is a file in that other skill.

        Skip this if you already have Cartesia's skills from a Cartesia plugin. They are the same skills.
        """,
)
def get_skill(
    skill: typing.Annotated[str, Field(description="A skill name from `list_skills`, e.g. `cartesia-agents`.")],
    path: typing.Annotated[
        str, Field(description="A file in the skill, from its `files` in `list_skills`.")
    ] = "SKILL.md",
) -> str:
    files = _load_skills().get(skill)
    if files is None:
        raise ToolError(f"Unknown skill: {skill}. Call list_skills for the names.")
    if path not in files:
        raise ToolError(f"{skill} has no file {path}. Its files: {', '.join(sorted(files))}")
    return files[path]
