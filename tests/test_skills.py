"""Skill tools serve the skills bundled by scripts/fetch_skills.py."""

from __future__ import annotations

from collections.abc import Iterator
from pathlib import Path

import pytest
from mcp.server.mcpserver.exceptions import ToolError

from cartesia_mcp import skills

FILES = {
    "cartesia-agents/SKILL.md": "---\nname: cartesia-agents\ndescription: Build agents.\n---\nBody\n",
    "cartesia-agents/references/example.md": "Example",
    "cartesia-api/SKILL.md": "---\nname: cartesia-api\ndescription: Use the APIs.\n---\n",
    "drafts/notes.md": "No SKILL.md here.",
}


@pytest.fixture
def bundled(monkeypatch, tmp_path: Path) -> Iterator[None]:
    for name, text in FILES.items():
        (tmp_path / name).parent.mkdir(parents=True, exist_ok=True)
        (tmp_path / name).write_text(text)
    monkeypatch.setattr(skills, "SKILLS_DIR", tmp_path)
    skills._load_skills.cache_clear()
    yield
    skills._load_skills.cache_clear()


def test_list_skills_lists_folders_with_skill_md(bundled: None) -> None:
    assert skills.list_skills() == [
        {
            "name": "cartesia-agents",
            "description": "Build agents.",
            "files": ["SKILL.md", "references/example.md"],
        },
        {"name": "cartesia-api", "description": "Use the APIs.", "files": ["SKILL.md"]},
    ]


def test_get_skill_reads_skill_md_or_a_named_file(bundled: None) -> None:
    assert skills.get_skill("cartesia-agents").endswith("Body\n")
    assert skills.get_skill("cartesia-agents", "references/example.md") == "Example"


def test_get_skill_names_what_exists_when_lookup_fails(bundled: None) -> None:
    with pytest.raises(ToolError, match="Unknown skill: nope"):
        skills.get_skill("nope")
    with pytest.raises(ToolError, match="SKILL.md, references/example.md"):
        skills.get_skill("cartesia-agents", "references/missing.md")


def test_tools_point_to_the_repo_when_nothing_is_bundled(monkeypatch, tmp_path: Path) -> None:
    monkeypatch.setattr(skills, "SKILLS_DIR", tmp_path)
    skills._load_skills.cache_clear()
    for call in (skills.list_skills, lambda: skills.get_skill("cartesia-agents")):
        with pytest.raises(ToolError, match=skills.SKILLS_REPO_URL):
            call()
    skills._load_skills.cache_clear()


@pytest.mark.parametrize(
    "frontmatter",
    [
        "name: bad",
        "name: bad\ndescription: >\n  Folded values are not supported.",
    ],
)
def test_parse_frontmatter_rejects_what_it_cannot_read(frontmatter: str) -> None:
    with pytest.raises((ValueError, KeyError)):
        skills.parse_frontmatter(f"---\n{frontmatter}\n---\n")["description"]


@pytest.mark.skipif(
    not any(skills.SKILLS_DIR.glob("*/SKILL.md")), reason="run scripts/fetch_skills.py first"
)
def test_bundled_skills_load() -> None:
    skills._load_skills.cache_clear()
    listed = skills.list_skills()
    assert listed
    for skill in listed:
        assert skills.parse_frontmatter(skills.get_skill(skill["name"]))["name"] == skill["name"]
