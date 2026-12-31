# Cartesia MCP Server

<!-- mcp-name: ai.cartesia/mcp -->

[![PyPI version](https://img.shields.io/pypi/v/cartesia-mcp)](https://pypi.org/project/cartesia-mcp/)

The Cartesia MCP server exposes [Cartesia](https://cartesia.ai/) APIs over the [Model Context Protocol (MCP)](https://modelcontextprotocol.io/) so clients such as **Cursor**, **Claude Desktop**, and **OpenAI Agents** can list voices, run **TTS** and **STT**, manage pronunciation dictionaries, clone voices, and more—without one-off scripts.

**Documentation:** [Cartesia docs — MCP](https://docs.cartesia.ai/tools/ai/mcp)

## Setup

**Hosted (recommended)** — connect to `https://mcp.cartesia.ai/mcp` and sign in when prompted. A Cartesia MCP API key is created for your organization if one does not exist yet. You can also connect from [API Keys](https://play.cartesia.ai/keys) in the Playground.

**Cursor** — [Install Cartesia MCP](cursor://anysphere.cursor-deeplink/mcp/install?name=cartesia-mcp&config=eyJ1cmwiOiJodHRwczovL21jcC5jYXJ0ZXNpYS5haS9tY3AifQ==), then sign in to the Playground when your browser opens.

**Claude Code:**

```bash
claude mcp add --transport http --scope user cartesia-mcp https://mcp.cartesia.ai/mcp
```

Run `/mcp`, select **cartesia-mcp**, and sign in when prompted.

Or add to `.cursor/mcp.json` / your client’s MCP config:

```json
{
  "mcpServers": {
    "cartesia-mcp": {
      "url": "https://mcp.cartesia.ai/mcp"
    }
  }
}
```

### Local (`uvx`)

Run the published package on your machine with an API key. Requires **[uv](https://docs.astral.sh/uv/)** (Python 3.13+ is installed by `uvx`) and a **[Cartesia API key](https://play.cartesia.ai/keys)**. Optionally set an **[admin API key](https://play.cartesia.ai/keys)** (Keys → Admin) for `get_credit_usage` and `get_agent_usage`. Admin keys and standard keys are separate credentials; each only works on its own route class.

**CLI** — `npx add-mcp "uvx cartesia-mcp" --name cartesia --env 'CARTESIA_API_KEY=${CARTESIA_API_KEY}'`

**Cursor** — [Install local Cartesia MCP](cursor://anysphere.cursor-deeplink/mcp/install?name=cartesia&config=eyJjb21tYW5kIjoidXZ4IiwiYXJncyI6WyJjYXJ0ZXNpYS1tY3AiXX0=), then set `CARTESIA_API_KEY` in **Settings → MCP**.

**Claude Code** — `claude mcp add -e CARTESIA_API_KEY=<your-api-key> cartesia -- uvx cartesia-mcp`

```json
{
  "mcpServers": {
    "cartesia": {
      "command": "uvx",
      "args": ["cartesia-mcp"],
      "env": {
        "CARTESIA_API_KEY": "<your-api-key>"
      }
    }
  }
}
```

## Try it

Ask your agent things like:

- List all available Cartesia voices
- Convert text to audio with a chosen voice (speed, volume, emotion)
- Transcribe an audio file to text
- Clone my voice from a recording on my computer
- Create a pronunciation dictionary and use it in TTS
- Check credit usage for your account
- Localize an existing voice into another language
- List catalog accent IDs, then add British English to a cloned voice
- Create a voice agent that takes pizza orders, then give me a link to try it
- Why did my agent's last call end early?
- Add our returns policy to my support agent's knowledge base
- Score my agent's calls on whether it confirmed the appointment, then show last week's results
- Show Managed Agents usage by day for the last month

## Tools

Keep this table in sync with `@mcp.tool` registrations in `cartesia_mcp/server.py` and `cartesia_mcp/agents.py` (`tests/test_readme_tools.py` enforces that). Mirror the same tool names on [Cartesia docs — MCP](https://docs.cartesia.ai/tools/ai/mcp) when you ship a change.

| Tool | Description |
|------|-------------|
| `text_to_speech` | Convert text to audio; optional `output_path` (local server), speed, volume, emotion, accent, pronunciation dict, and `word_timestamps` (per-word `start`/`end`; needs `wav` or `raw` with `pcm_s16le`). Default `save=true` returns `file_id` and a 24h `download_url`. |
| `create_file_upload` | Hosted only: get a one-file upload command, so `clone_voice`, `speech_to_text` or `create_knowledge_documents` can use a file from your computer |
| `speech_to_text` | Transcribe audio from `upload_id`, `file_id` or a server `file_path` (`mode=batch` default, or `mode=stream`) |
| `list_voices` | List available voices (filter by language, search, gender, etc.) |
| `get_voice` | Fetch metadata for a voice by ID. MCP Apps clients also show an inline card that speaks a sample line or your own text through `text_to_speech`, highlighting each word. The card generates its sample line (one short generation, about a second) when it opens, so Play starts at once. |
| `clone_voice` | Clone a voice from `upload_id`, `file_id` or a server `file_path` |
| `update_voice` | Update a cloned voice's name or description |
| `delete_voice` | Delete a cloned voice |
| `localize_voice` | Adapt a voice to another language or dialect |
| `list_accents` | List catalog accent IDs and metadata (`british`, `standard-japanese`, …) |
| `list_models` | List Sonic and Ink ids for TTS and STT. Not a Managed Agent `model.id` |
| `whoami` | Show the organization and API key the connection acts as, including the admin key when one is configured |
| `send_feedback` | For agents to report a problem with this MCP server (bug, usability, feature request). Stored by the hosted server only; a local server does nothing |
| `list_skills` | List Cartesia's skills (guides for building agents and using the speech APIs), bundled from the [cartesia-ai/skills](https://github.com/cartesia-ai/skills) repo at build time |
| `get_skill` | Read a skill's `SKILL.md` or one of its other files |
| `list_agents` | List Managed Agents (search by name) |
| `get_agent` | Get an agent's current config and a Playground link to try it |
| `preview_agent` | Open an in-chat browser call preview for a Managed Agent with optional unpublished edits |
| `create_agent` | Create a Managed Agent from instructions, model, voice, and system tools; returns a Playground link |
| `update_agent` | Change an agent's name, description, or config (config changes publish a new version) |
| `delete_agent` | Permanently delete a Managed Agent |
| `list_agent_tools` | List webhook and client tools an agent can call |
| `get_agent_tool` | Get a tool's request schema (credentials are never returned) |
| `create_agent_tool` | Create a webhook or client tool, then `attach_agent_tool` |
| `attach_agent_tool` | Add one tool to an agent and keep the tools already attached |
| `detach_agent_tool` | Remove one tool from an agent and keep the others |
| `update_agent_tool` | Change a tool. Schema fields replace the stored value |
| `delete_agent_tool` | Delete a tool that no agent uses |
| `list_agent_models` | List Managed Agents LLM ids. Not Sonic or Ink ids from `list_models` |
| `list_agent_calls` | List a Managed Agent's calls with status, end reason, error, and config version |
| `get_agent_call` | Debug one call: outcome, variables, and turns with timing and tool calls (`detail=full` for raw JSON) |
| `list_agent_versions` | List a Managed Agent's config versions |
| `get_agent_version` | Get the config a version (or a call's `agent_version_id`) ran with |
| `get_agent_traffic_allocation` | Get how an agent's new calls are split across its versions |
| `list_agent_traffic_allocations` | List an agent's traffic allocation history |
| `update_agent_traffic_allocation` | Split new calls across versions for an A/B test or rollout (confirm first) |
| `clear_agent_traffic_allocation` | End the split so new calls use the current version |
| `list_phone_numbers` | List phone numbers and the agent each routes inbound calls to (read only) |
| `get_phone_number` | Get one phone number, its assigned agent, and provider (read only) |
| `create_agent_calls` | Place real outbound calls with an agent (asks the user to confirm numbers first) |
| `cancel_agent_call` | Cancel an outbound call that has not connected |
| `delete_agent_call` | Permanently delete a call record |
| `list_call_batches` | List outbound call batches |
| `get_call_batch` | Get a batch's status, progress, and per-recipient results |
| `create_call_batch` | Start a batch that dials many recipients, now or scheduled (confirm first) |
| `cancel_call_batch` | Stop dialing a batch |
| `retry_call_batch` | Dial a batch's failed recipients again (confirm first) |
| `get_phone_provisioning_usage` | This month's phone number provisioning usage and remaining quota (read only) |
| `provision_phone_number` | Buy a Cartesia-managed phone number, unassigned until the user confirms it |
| `import_phone_number` | Link a number you own through a provider linked in the Playground |
| `update_phone_number` | Change a number's label, inbound agent, or provider |
| `delete_phone_number` | Remove a phone number |
| `list_phone_providers` | List linked Twilio and SIP trunk providers (secrets never returned) |
| `get_phone_provider` | Get one provider |
| `update_phone_provider` | Change a SIP trunk provider's label or routing (credentials are changed in the Playground) |
| `delete_phone_provider` | Unlink a provider |
| `list_knowledge_folders` | List knowledge base folders, their documents, and the agents that can search them |
| `get_knowledge_folder` | Get one folder |
| `create_knowledge_folder` | Create a folder |
| `update_knowledge_folder` | Rename or move a folder |
| `delete_knowledge_folder` | Delete a folder (`force` also deletes its contents) |
| `list_knowledge_documents` | List documents with status and size, without their text |
| `get_knowledge_document` | Get one document's text and processing status |
| `create_knowledge_documents` | Upload up to 100 documents from text, an `upload_id`, a `file_id`, or a local `file_path` |
| `attach_knowledge_folder` | Let an agent search one more folder and keep the folders already attached |
| `detach_knowledge_folder` | Stop an agent searching one folder, without deleting it |
| `attach_knowledge_document` | Let an agent search one more document and keep the documents already attached |
| `detach_knowledge_document` | Stop an agent searching one document, without deleting it |
| `update_knowledge_document` | Change a document's text, name, metadata, or folder |
| `delete_knowledge_document` | Delete a document |
| `retry_knowledge_document` | Reprocess a failed document |
| `list_event_webhooks` | List call event webhooks |
| `get_event_webhook` | Get one event webhook, including whether it is disabled and which agents use it |
| `update_event_webhook` | Change a webhook's URL or name, or disable it |
| `delete_event_webhook` | Delete an event webhook |
| `list_agent_metrics` | List evaluation metrics |
| `get_agent_metric` | Get one metric and its scoring prompt |
| `create_agent_metric` | Create a metric that scores finished calls |
| `delete_agent_metric` | Delete a metric |
| `attach_agent_metric` | Score an agent's calls with a metric |
| `detach_agent_metric` | Stop scoring an agent's calls with a metric |
| `list_agent_metric_results` | List evaluation scores, filtered by agent, call, metric, or date |
| `export_agent_metric_results` | Export evaluation scores as CSV text |
| `add_voice_accents` | Add catalog accents to an instant voice clone (`british`, `parisian`, …) |
| `delete_voice_accent` | Remove a catalog accent from an instant voice clone |
| `list_pronunciation_dicts` | List pronunciation dictionaries |
| `create_pronunciation_dict` | Create a pronunciation dictionary |
| `get_pronunciation_dict` | Get a pronunciation dictionary by ID |
| `update_pronunciation_dict` | Update a pronunciation dictionary |
| `delete_pronunciation_dict` | Delete a pronunciation dictionary |
| `download_file` | Fetch a cloud file by ID (`download_url` + local copy) |
| `get_credit_usage` | Credit usage over time (`CARTESIA_ADMIN_API_KEY`) |
| `get_agent_usage` | Managed Agents cents, minutes, and calls over time (`CARTESIA_ADMIN_API_KEY`) |

See [`cartesia_mcp/server.py`](./cartesia_mcp/server.py) for parameters and return types.

## Prompts

| Prompt | Description |
| --- | --- |
| `generate_and_transcribe` | Synthesize text with a voice, then transcribe it back to verify |
| `clone_and_localize` | Clone a voice from a `file_id`, then localize it to another language |

## Releases

Versions and PyPI publishes are driven by [Conventional Commits](https://www.conventionalcommits.org/) on `main` via release-please. Use PR titles like `feat: …` or `fix: …` (especially when squash merging). See [CONTRIBUTING.md](./CONTRIBUTING.md).

## Local development

Run your checkout in an MCP client instead of the published `uvx cartesia-mcp` package:

```sh
git clone https://github.com/cartesia-ai/cartesia-mcp.git
cd cartesia-mcp
uv sync --dev
```

Set `CARTESIA_API_KEY` (and optionally `CARTESIA_ADMIN_API_KEY`). Replace `/path/to/cartesia-mcp` below with your checkout path.

**Cursor** — add to `.cursor/mcp.json`:

```json
{
  "mcpServers": {
    "cartesia": {
      "command": "uv",
      "args": ["--directory", "/path/to/cartesia-mcp", "run", "cartesia-mcp"],
      "env": {
        "CARTESIA_API_KEY": "<your-api-key>"
      }
    }
  }
}
```

Restart Cursor or reload MCP servers, then confirm **cartesia** appears under **Settings → MCP**.

**Claude Code**:

```bash
claude mcp add -e CARTESIA_API_KEY=<your-api-key> cartesia -- uv --directory /path/to/cartesia-mcp run cartesia-mcp
```

In a Claude Code session, run `/mcp`, select **cartesia**, and verify tools load.

## Testing

Unit tests (no API keys):

```sh
uv sync --dev
uv run pytest
```

Smoke-test all tools (requires `CARTESIA_API_KEY`):

```sh
uv run python scripts/test_all_tools.py
```

The script creates temporary cloned/localized voices and pronunciation dictionaries, then deletes only those. It does not delete catalog or other existing resources.

## Advanced

### Output directory

On the **local** server, generated audio is written to the working directory by default. To choose a fixed folder, add `OUTPUT_DIRECTORY` to `env`:

```json
"env": {
  "CARTESIA_API_KEY": "<your-api-key>",
  "OUTPUT_DIRECTORY": "~/cartesia-output"
}
```

With the local server (`uvx` / stdio), `text_to_speech` also accepts `output_path` to write a specific file (for example an absolute path under your project). Relative paths resolve against the MCP process working directory (often not your project root), so prefer absolute paths. Hosted MCP (`mcp.cartesia.ai`) rejects `output_path` — use `file_id` / `download_url` there. Hosted `text_to_speech` with `save=true` (the default) does not keep a local `file_path`; hosted `download_file` returns only `download_url`. When `speech_to_text` or `clone_voice` needs a `file_id` on hosted MCP, the server streams it to a temporary file, deletes it after the call, and rejects files over `MAX_CLOUD_FILE_BYTES` (default 500 MiB). Other temporary files live under the system temp directory and are deleted after about an hour (`OUTPUT_FILE_TTL_SECONDS`). Hosted cleanup emits JSON logs (`mcp_output_cleanup` / `mcp_output_disk_warn`) and DogStatsD gauges (`mcp.output.bytes`, `mcp.output.files`); warn when the dir exceeds `OUTPUT_DIRECTORY_WARN_BYTES` (default 2GiB).

### Audio inputs (`upload_id`, `file_id` or `file_path`)

`speech_to_text` and `clone_voice` take one of:

- **`upload_id`** — audio on your computer, for hosted MCP (`mcp.cartesia.ai`). The agent calls `create_file_upload`, runs the `curl` command it returns, then passes the `upload_id`. The command sends the file straight to Cartesia storage with a token that expires after 6 hours and works only for that upload. Formats: flac, m4a, mp3, mpga, oga, ogg, wav, webm. Limits: 16.7 MB for `clone_voice` (use at least 5 seconds of audio), 100 MB for `speech_to_text`. The file stays in your Cartesia storage, so later calls can pass its `file_id`.
- **`file_id`** — a Cartesia cloud file from `text_to_speech` (`save=true`) or `download_file`. Use this on hosted MCP (`mcp.cartesia.ai`). The server downloads the bytes. A path on the agent machine will not be found.
- **`file_path`** — an absolute path on the machine running MCP that must exist. Use this with local `uvx`, or pass a `file_path` from `download_file` / `save=false` TTS in the same hosted session. On hosted MCP, only files the server wrote for the same API key are accepted; any other path (missing, client-local like `/Users/...`, written for another account, or elsewhere on the server) returns a validation error telling you to use `create_file_upload` or `file_id`.

`download_url` is a 24-hour browser link. It is not an input to those tools.

For `speech_to_text`, use the default batch mode for common containers (mp3, flac, wav, etc.). Use `mode="stream"` for mono PCM WAV or raw PCM with `encoding` and `sample_rate`.

### Admin API key

Some tools call [management endpoints](https://docs.cartesia.ai/api-reference/usage/credits) that accept **admin** API keys only (`sk_car_admin_...`). Set `CARTESIA_ADMIN_API_KEY` in `env` alongside `CARTESIA_API_KEY`:

- `CARTESIA_API_KEY` — TTS, STT, voices, pronunciation dictionaries, etc.
- `CARTESIA_ADMIN_API_KEY` — optional; required for `get_credit_usage` and `get_agent_usage`. Admin keys do not work on generation routes, and standard keys do not work on admin routes.

Mint admin keys in the Playground under **Keys → Admin** (org admins only).

### Hosted sessions and rate limits

Hosted MCP is stateless: it does not issue an `mcp-session-id`, and any request can be served by any replica. Send each JSON-RPC request as a `POST /mcp`. `GET /mcp` and `DELETE /mcp` return HTTP 405, because the server never opens a server-initiated stream.

All `/mcp` requests, including `tools/call`, are limited to **100 per 10 seconds per access token** and **300 per 10 seconds per client IP**.

Requests with `MCP-Protocol-Version: 2026-07-28` are not counted against the `initialize` limit below.

`initialize` calls are limited to **5 per minute per access token** and **15 per minute per client IP**. Over the limit, the server returns HTTP 429:

```json
{
  "error": "too_many_requests",
  "error_description": "MCP initialize rate limit exceeded"
}
```

`Retry-After` is the window in seconds (60 for `initialize`). Wait and retry. A 429 is not an expired login — do not mark the connector failed or start a new OAuth flow.

### Hosted OAuth redirect URIs

Hosted MCP (`mcp.cartesia.ai`) accepts Dynamic Client Registration with a restricted redirect-URI policy (open DCR; the redirect URI is the security boundary). Authorization uses PKCE (`S256`).

Allowed redirects:

- **Custom schemes** for desktop apps (e.g. `cursor://…`) — dangerous browser schemes such as `javascript:` / `data:` are rejected
- **Loopback HTTP** — `http://localhost|127.0.0.1|::1` (any port/path; not `*.localhost`)
- **Allowlisted HTTPS** — first-party callbacks for known MCP hosts (exact host + path, or a documented path prefix). The living list is in code (`_HTTPS_REDIRECT_EXACT` / `_HTTPS_REDIRECT_PREFIXES` in `cartesia_mcp/oauth_provider.py`).

Rejected `redirect_uri` values return an actionable OAuth error. Self-hosted operators can add exact HTTPS callbacks without a code change:

```text
MCP_OAUTH_EXTRA_HTTPS_REDIRECTS=partner.example|/mcp/oauth/callback
```

(comma-separated `host|/path` pairs). Prefer adding durable hosts in code for known products.

**Unlisted / custom clients:** use a [Cartesia API key](https://play.cartesia.ai/keys) with `Authorization: Bearer <CARTESIA_API_KEY>` (local `uvx` / stdio or HTTP clients that support bearer auth). To request an official HTTPS callback allowlist entry, [open a GitHub issue](https://github.com/cartesia-ai/cartesia-mcp/issues/new).

### Claude directory path (`/mcp-claude`)

The hosted server also answers on `/mcp-claude`, the URL listed in the Claude Connectors Directory. The directory bars AI audio generation, so requests on that path only see the tools named in [`cartesia_mcp/claude_tools.py`](cartesia_mcp/claude_tools.py): the Managed Agents tools plus `list_voices`, `get_voice` and `send_feedback`. The other tools, every prompt and every resource are hidden there, the Apps extension (TTS player and voice preview) isn't advertised and tools carry no UI binding, and calling a hidden tool returns `Unknown tool`. Its instructions point users to the [MCP docs](https://docs.cartesia.ai/tools/ai/mcp) for Cartesia's other APIs.

Both paths run on one deployment and share sign-in and sessions. `/mcp-claude` has its own OAuth resource metadata at `/.well-known/oauth-protected-resource/mcp-claude`. Every new tool is served on `/mcp`. To also serve it on `/mcp-claude`, add its name to `claude_tools.py`. Never add a tool that generates or clones speech.

### API version

All tools send `Cartesia-Version` (default `2026-08-14`, the latest in [Cartesia docs](https://docs.cartesia.ai/use-the-api/api-conventions)). Override with `CARTESIA_VERSION` in `env` if you pin an older integration date.
