#!/usr/bin/env python3
"""Download the skills folder of cartesia-ai/skills at SKILLS_REF into cartesia_mcp/skills/.
Builds run this before packaging; bump SKILLS_REF to ship newer skills.

    python scripts/fetch_skills.py
"""

from __future__ import annotations

import io
import shutil
import sys
import tarfile
import urllib.request
from pathlib import Path

SKILLS_REF = "589563ccc72d8c63efaf7f77dbb98d2030bbb263"
TARBALL_URL = f"https://codeload.github.com/cartesia-ai/skills/tar.gz/{SKILLS_REF}"
DEST = Path(__file__).resolve().parents[1] / "cartesia_mcp" / "skills"


def main() -> None:
    with urllib.request.urlopen(TARBALL_URL, timeout=60) as response:
        data = response.read()
    shutil.rmtree(DEST, ignore_errors=True)
    with tarfile.open(fileobj=io.BytesIO(data), mode="r:gz") as tar:
        for member in tar.getmembers():
            # Members are named "skills-<ref>/skills/<skill>/<path>".
            parts = member.name.split("/", 2)
            if member.isfile() and len(parts) == 3 and parts[1] == "skills":
                target = DEST / parts[2]
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(tar.extractfile(member).read())  # type: ignore[union-attr]
    count = len(list(DEST.glob("*/SKILL.md")))
    if not count:
        sys.exit(f"No skills found under skills/ in cartesia-ai/skills at {SKILLS_REF}")
    print(f"Fetched {count} skills at {SKILLS_REF[:7]} into {DEST}")


if __name__ == "__main__":
    main()
