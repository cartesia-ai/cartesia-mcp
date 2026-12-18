"""README stays aligned with the hosted session-creation limits."""

from __future__ import annotations

from pathlib import Path

from cartesia_mcp.mcp_rate_limit import (
    MCP_INITIALIZE_IP_RATE_LIMIT,
    MCP_INITIALIZE_RATE_LIMIT,
    MCP_INITIALIZE_RATE_WINDOW_SECONDS,
    MCP_IP_RATE_LIMIT,
    MCP_IP_RATE_WINDOW_SECONDS,
    MCP_RATE_LIMIT,
    MCP_RATE_WINDOW_SECONDS,
)

_README = Path(__file__).resolve().parents[1] / "README.md"


def test_readme_documents_session_creation_limits() -> None:
    readme = _README.read_text()
    section = readme.split("### Hosted sessions and rate limits", 1)[1].split("### ", 1)[0]
    assert "stateless" in section
    assert "405" in section
    assert "Retry-After" in section
    assert "not an expired login" in section
    token_limit = f"**{MCP_RATE_LIMIT} per {MCP_RATE_WINDOW_SECONDS} seconds"
    ip_limit = f"**{MCP_IP_RATE_LIMIT} per {MCP_IP_RATE_WINDOW_SECONDS} seconds"
    assert f"{token_limit} per access token**" in section
    assert f"{ip_limit} per client IP**" in section
    assert f"**{MCP_INITIALIZE_RATE_LIMIT} per minute per access token**" in section
    assert f"**{MCP_INITIALIZE_IP_RATE_LIMIT} per minute per client IP**" in section
    assert str(MCP_INITIALIZE_RATE_WINDOW_SECONDS) in section
