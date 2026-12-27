#!/usr/bin/env python3
"""Download the skills folder of cartesia-ai/skills at SKILLS_REF into cartesia_mcp/skills/.
Builds run this before packaging; the Bump Skills workflow keeps SKILLS_REF current.

    python scripts/fetch_skills.py
"""

from __future__ import annotations

import io
import shutil
import sys
import tarfile
import urllib.request
from pathlib import Path

SKILLS_REF = "c892d22cb7c85c345d341ea64314e8d05abde25c"
TARBALL_URL = f"https://codeload.github.com/cartesia-ai/skills/tar.gz/{SKILLS_REF}"
DEST = Path(__file__).resolve().parents[1] / "cartesia_mcp" / "skills"


def main() -> None:
    with urllib.request.urlopen(TARBALL_URL, timeout=60) as response:
        data = response.read()
    shutil.rmtree(DEST, ignore_errors=True)
    with tarfile.open(fileobj=io.BytesIO(data), mode="r:gz") as tar:
        members = []
        for member in tar.getmembers():
            # Members are named "skills-<ref>/skills/<skill>/<path>".
            parts = member.name.split("/", 2)
            if member.isfile() and len(parts) == 3 and parts[1] == "skills":
                member.name = parts[2]
                members.append(member)
        # Skills are served as tool text, so every file must be markdown.
        if others := [m.name for m in members if not m.name.endswith(".md")]:
            sys.exit(f"Skills may only contain .md files, found: {', '.join(others)}")
        # The "data" filter refuses paths that leave DEST, links and unsafe permissions.
        tar.extractall(DEST, members=members, filter="data")
    count = len(list(DEST.glob("*/SKILL.md")))
    if not count:
        sys.exit(f"No skills found under skills/ in cartesia-ai/skills at {SKILLS_REF}")
    print(f"Fetched {count} skills at {SKILLS_REF[:7]} into {DEST}")


if __name__ == "__main__":
    main()
