# Contributing

## Commits and releases

This project uses [Conventional Commits](https://www.conventionalcommits.org/) and [release-please](https://github.com/googleapis/release-please) to bump versions, update `CHANGELOG.md`, and publish to PyPI.

### What to write

Use a type and description in the subject line:

| Type | When |
|------|------|
| `feat` | New feature (minor version bump) |
| `fix` | Bug fix (patch version bump) |
| `docs` | Documentation only |
| `ci` | CI / GitHub Actions |
| `test` | Tests |
| `chore` | Maintenance (often hidden in changelog) |
| `release` | Release PRs only (automation) |

Examples:

```
feat: add optional CARTESIA_ADMIN_API_KEY
fix: skip blank admin env in smoke test
```

### Pull requests

1. Open a PR with a **conventional title** (e.g. `feat: …`, `fix: …`).
2. Prefer **squash merge** so the PR title becomes the single commit on `main`.
3. Wait for the `Conventional Commits` and `Test` checks.
4. After merge, release-please opens a `release: x.y.z` PR; merge that to tag and publish.

If commits on `main` are not conventional, release-please will not create a release PR. You can still cut a release manually with a `release: x.y.z` PR that updates `pyproject.toml`, `cartesia_mcp/__init__.py`, `.release-please-manifest.json`, and `CHANGELOG.md`.

## Bundled skills

`list_skills` and `get_skill` serve the skills from [cartesia-ai/skills](https://github.com/cartesia-ai/skills), pinned by `SKILLS_REF` in `scripts/fetch_skills.py`. Every hour, the `Bump Skills` workflow opens a PR that moves the pin to the latest skills on `main`, and merges it if the tests pass. Run the workflow by hand to ship a skill sooner.

When a skill depends on a tool change, merge and deploy the tool change here first, then merge the skill. The tests fail if a skill names a tool this server doesn't have. If the name isn't meant to be a tool on this server, add it to `NOT_TOOLS` in `tests/test_skills.py`.

## Inline UI (MCP Apps)

The `text_to_speech` player and the Managed Agent preview card live in `ui/` (plain JS, bundled with Vite). Each ships as one self-contained file in `cartesia_mcp/static/`. They are standalone components that other Cartesia UIs do not share code with, so they may drift from them.

After editing anything in `ui/`:

```bash
cd ui
npm ci
npm test
npm run build   # rewrites the HTML in cartesia_mcp/static/
```

Commit the rebuilt HTML with your change. The `tts player ui` CI job fails if it is stale.
