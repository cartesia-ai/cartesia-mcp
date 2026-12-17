"""Activation and daily-active org counters."""

from cartesia_mcp import mcp_activity
from cartesia_mcp.oauth_store import MemoryBackend, oauth_store


def _capture(monkeypatch) -> list[tuple[str, list[str]]]:
    sent: list[tuple[str, list[str]]] = []
    monkeypatch.setattr(
        mcp_activity,
        "_dogstatsd_send",
        lambda metric, _v, _k, extra_tags=None: sent.append((metric, extra_tags or [])),
    )
    oauth_store.use_backend(MemoryBackend())
    oauth_store.clear()
    return sent


def test_first_call_counts_once_per_org_and_client(monkeypatch):
    sent = _capture(monkeypatch)
    for _ in range(3):
        mcp_activity.record_successful_tool_call("org_a", "Cursor")
    mcp_activity.record_successful_tool_call("org_a", "claude-code")
    mcp_activity.record_successful_tool_call("org_b", "Cursor")
    assert sent == [
        ("mcp.owners.activated", ["mcp_client:Cursor"]),
        ("mcp.owners.active", ["mcp_client:Cursor"]),
        ("mcp.owners.activated", ["mcp_client:claude-code"]),
        ("mcp.owners.active", ["mcp_client:claude-code"]),
        ("mcp.owners.activated", ["mcp_client:Cursor"]),
        ("mcp.owners.active", ["mcp_client:Cursor"]),
    ]


def test_next_day_counts_active_but_not_activated(monkeypatch):
    sent = _capture(monkeypatch)
    mcp_activity.record_successful_tool_call("org_a", "Cursor")
    sent.clear()

    class _Tomorrow:
        @staticmethod
        def now(_tz):
            from datetime import UTC, datetime, timedelta

            return datetime.now(UTC) + timedelta(days=1)

    monkeypatch.setattr(mcp_activity, "datetime", _Tomorrow)
    mcp_activity.record_successful_tool_call("org_a", "Cursor")
    assert sent == [("mcp.owners.active", ["mcp_client:Cursor"])]


def test_no_owner_or_store_failure_sends_nothing(monkeypatch):
    sent = _capture(monkeypatch)
    mcp_activity.record_successful_tool_call(None, "Cursor")

    def _boom(*_a, **_k):
        raise RuntimeError("redis down")

    monkeypatch.setattr(oauth_store, "mark_first", _boom)
    mcp_activity.record_successful_tool_call("org_a", "Cursor")
    assert sent == []
