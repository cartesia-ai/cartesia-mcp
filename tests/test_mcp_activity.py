"""Activation and daily-active org counters."""

from cartesia_mcp import mcp_activity, mcp_session_guard
from cartesia_mcp.oauth_store import MemoryBackend, oauth_store


def _capture(monkeypatch) -> list[tuple[str, list[str]]]:
    sent: list[tuple[str, list[str]]] = []
    monkeypatch.setenv("MCP_INTERNAL_SECRET", "s3cret")
    monkeypatch.setattr(
        mcp_session_guard,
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


def test_first_call_and_day_per_user_and_client_report_to_backend(monkeypatch):
    _capture(monkeypatch)
    reported: list[tuple] = []
    monkeypatch.setattr(
        mcp_activity,
        "report_user_activity",
        lambda *a, **kw: reported.append((*a, kw["user_id"], kw["tool"], kw["region"])),
    )
    for _ in range(2):
        mcp_activity.record_successful_tool_call(
            "org_a", "Cursor", user_id="user_1", tool="text_to_speech", region="US-CA"
        )
    mcp_activity.record_successful_tool_call(
        "org_a", "Cursor", user_id="user_2", tool="list_voices"
    )
    mcp_activity.record_successful_tool_call("org_a", "Cursor")
    assert reported == [
        ("first_tool_call", "user_1", "text_to_speech", "US-CA"),
        ("active_day", "user_1", "text_to_speech", "US-CA"),
        ("first_tool_call", "user_2", "list_voices", None),
        ("active_day", "user_2", "list_voices", None),
    ]


def test_next_day_reports_active_day_only(monkeypatch):
    _capture(monkeypatch)
    reported: list[str] = []
    monkeypatch.setattr(
        mcp_activity,
        "report_user_activity",
        lambda activity, **_kw: reported.append(activity),
    )
    mcp_activity.record_successful_tool_call(
        "org_a", "Cursor", user_id="user_1", tool="t"
    )
    reported.clear()

    class _Tomorrow:
        @staticmethod
        def now(_tz):
            from datetime import UTC, datetime, timedelta

            return datetime.now(UTC) + timedelta(days=1)

    monkeypatch.setattr(mcp_activity, "datetime", _Tomorrow)
    mcp_activity.record_successful_tool_call(
        "org_a", "Cursor", user_id="user_1", tool="t"
    )
    assert reported == ["active_day"]


def test_backend_post_sends_secret_and_body(monkeypatch):
    posted: list[dict] = []

    class _Resp:
        def raise_for_status(self) -> None:
            return None

    def _post(url, *, json, headers, timeout):
        posted.append({"url": url, "json": json, "auth": headers["Authorization"]})
        return _Resp()

    monkeypatch.setenv("MCP_INTERNAL_SECRET", "s3cret")
    monkeypatch.setenv("BACKEND_URL", "https://backend.example/")
    monkeypatch.setattr(mcp_activity.httpx, "post", _post)

    class _Inline:
        def __init__(self, target, args, daemon):
            self._run = lambda: target(*args)

        def start(self) -> None:
            self._run()

    monkeypatch.setattr(mcp_activity.threading, "Thread", _Inline)
    mcp_activity.report_user_activity(
        "active_day",
        "user_1",
        "org_a",
        "Cursor",
        "tts",
        "US-CA",
        secret="s3cret",
        claim="k",
    )
    assert posted == [
        {
            "url": "https://backend.example/mcp/activity",
            "json": {
                "activity": "active_day",
                "user_id": "user_1",
                "owner_id": "org_a",
                "mcp_client": "Cursor",
                "tool": "tts",
                "region": "US-CA",
            },
            "auth": "Bearer s3cret",
        }
    ]


def test_missing_secret_does_not_use_up_the_users_keys(monkeypatch):
    _capture(monkeypatch)
    reported: list[str] = []
    monkeypatch.setattr(
        mcp_activity,
        "report_user_activity",
        lambda activity, **_kw: reported.append(activity),
    )
    monkeypatch.delenv("MCP_INTERNAL_SECRET")
    mcp_activity.record_successful_tool_call("org_a", "Cursor", user_id="u", tool="t")
    assert reported == []
    monkeypatch.setenv("MCP_INTERNAL_SECRET", "s3cret")
    mcp_activity.record_successful_tool_call("org_a", "Cursor", user_id="u", tool="t")
    assert reported == ["first_tool_call", "active_day"]


def test_failed_backend_post_releases_the_key_so_a_later_call_retries(monkeypatch):
    _capture(monkeypatch)
    monkeypatch.setenv("BACKEND_URL", "https://backend.example/")

    def _down(*_a, **_k):
        raise mcp_activity.httpx.ConnectError("down")

    class _Inline:
        def __init__(self, target, args, daemon):
            self._run = lambda: target(*args)

        def start(self) -> None:
            self._run()

    monkeypatch.setattr(mcp_activity.httpx, "post", _down)
    monkeypatch.setattr(mcp_activity.threading, "Thread", _Inline)
    mcp_activity.record_successful_tool_call("org_a", "Cursor", user_id="u", tool="t")

    posted: list[str] = []

    class _Resp:
        def raise_for_status(self) -> None:
            return None

    monkeypatch.setattr(
        mcp_activity.httpx,
        "post",
        lambda _url, *, json, **_kw: posted.append(json["activity"]) or _Resp(),
    )
    mcp_activity.record_successful_tool_call("org_a", "Cursor", user_id="u", tool="t")
    mcp_activity.record_successful_tool_call("org_a", "Cursor", user_id="u", tool="t")
    assert posted == ["first_tool_call", "active_day"]
