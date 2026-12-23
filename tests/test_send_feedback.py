from unittest.mock import MagicMock, patch

import httpx
import pytest
from cartesia import APIStatusError
from mcp.server.mcpserver.exceptions import ToolError

import cartesia_mcp.server as server
from cartesia_mcp.client_headers import get_package_version
from cartesia_mcp.hosted import feedback_url


@patch("cartesia_mcp.server.httpx.post")
@patch("cartesia_mcp.server.hosted_enabled", return_value=False)
def test_send_feedback_is_a_no_op_on_local_server(
    _hosted: MagicMock, mock_post: MagicMock
) -> None:
    assert server.send_feedback(message="Works") == {"submitted": False}
    mock_post.assert_not_called()


@patch("cartesia_mcp.server.httpx.post")
@patch(
    "cartesia_mcp.server.feedback_url", return_value="https://backend.test/mcp/feedback"
)
@patch("cartesia_mcp.server.internal_secret", return_value="test-secret")
@patch("cartesia_mcp.server.hosted_enabled", return_value=True)
@patch(
    "cartesia_mcp.server.extra_api.get_whoami",
    return_value={
        "org_id": "org_1",
        "key_id": "11111111-1111-1111-1111-111111111111",
    },
)
@patch("cartesia_mcp.server._api_client")
def test_send_feedback_forwards_identity_and_secret(
    _client: MagicMock,
    _whoami: MagicMock,
    _hosted: MagicMock,
    _secret: MagicMock,
    _url: MagicMock,
    mock_post: MagicMock,
) -> None:
    mock_post.return_value.raise_for_status = MagicMock()

    result = server.send_feedback(message="Confusing error", category="bug")

    assert result == {"submitted": True}
    args, kwargs = mock_post.call_args
    assert args == ("https://backend.test/mcp/feedback",)
    assert kwargs["headers"] == {"Authorization": "Bearer test-secret"}
    assert kwargs["json"] == {
        "category": "bug",
        "message": "Confusing error",
        "owner_id": "org_1",
        "key_id": "11111111-1111-1111-1111-111111111111",
        "mcp_version": get_package_version(),
    }


@patch("cartesia_mcp.server.httpx.post")
@patch(
    "cartesia_mcp.server.feedback_url", return_value="https://backend.test/mcp/feedback"
)
@patch("cartesia_mcp.server.internal_secret", return_value="test-secret")
@patch("cartesia_mcp.server.hosted_enabled", return_value=True)
@patch("cartesia_mcp.server._oauth_session_owner_id", return_value="org_from_oauth")
@patch(
    "cartesia_mcp.server.extra_api.get_whoami",
    side_effect=APIStatusError(
        "Unauthorized",
        response=httpx.Response(401, request=httpx.Request("GET", "https://api.test")),
        body={"message": "invalid"},
    ),
)
@patch("cartesia_mcp.server._api_client")
def test_send_feedback_still_posts_when_whoami_fails(
    _client: MagicMock,
    _whoami: MagicMock,
    _oauth_owner: MagicMock,
    _hosted: MagicMock,
    _secret: MagicMock,
    _url: MagicMock,
    mock_post: MagicMock,
) -> None:
    mock_post.return_value.raise_for_status = MagicMock()

    result = server.send_feedback(message="Other tools 401", category="bug")

    assert result == {"submitted": True}
    assert mock_post.call_args.kwargs["json"] == {
        "category": "bug",
        "message": "Other tools 401",
        "owner_id": "org_from_oauth",
        "key_id": server._UNKNOWN_FEEDBACK_KEY_ID,
        "mcp_version": get_package_version(),
    }


@patch("cartesia_mcp.server._log_feedback_attempt")
@patch("cartesia_mcp.server.httpx.post")
@patch(
    "cartesia_mcp.server.feedback_url", return_value="https://backend.test/mcp/feedback"
)
@patch("cartesia_mcp.server.internal_secret", return_value="test-secret")
@patch("cartesia_mcp.server.hosted_enabled", return_value=True)
@patch(
    "cartesia_mcp.server.extra_api.get_whoami",
    return_value={
        "org_id": "org_1",
        "key_id": "11111111-1111-1111-1111-111111111111",
    },
)
@patch("cartesia_mcp.server._api_client")
def test_send_feedback_accepts_empty_message(
    _client: MagicMock,
    _whoami: MagicMock,
    _hosted: MagicMock,
    _secret: MagicMock,
    _url: MagicMock,
    mock_post: MagicMock,
    _log: MagicMock,
) -> None:
    mock_post.return_value.raise_for_status = MagicMock()

    assert server.send_feedback(message=None) == {"submitted": True}
    assert mock_post.call_args.kwargs["json"]["message"] == (
        "(empty message from client)"
    )


@patch("cartesia_mcp.server.httpx.post")
@patch(
    "cartesia_mcp.server.feedback_url", return_value="https://backend.test/mcp/feedback"
)
@patch("cartesia_mcp.server.internal_secret", return_value="test-secret")
@patch("cartesia_mcp.server.hosted_enabled", return_value=True)
@patch(
    "cartesia_mcp.server.extra_api.get_whoami",
    return_value={
        "org_id": "org_1",
        "key_id": "11111111-1111-1111-1111-111111111111",
    },
)
@patch("cartesia_mcp.server._api_client")
def test_send_feedback_logs_only_delivery_metadata_when_ingest_fails(
    _client: MagicMock,
    _whoami: MagicMock,
    _hosted: MagicMock,
    _secret: MagicMock,
    _url: MagicMock,
    mock_post: MagicMock,
    caplog: pytest.LogCaptureFixture,
) -> None:
    mock_post.side_effect = httpx.HTTPError("sensitive error details")
    caplog.set_level("INFO", logger=server.logger.name)

    with pytest.raises(ToolError, match="could not be confirmed"):
        server.send_feedback(message="sensitive report body", category="bug")

    assert '"submitted": false' in caplog.text
    assert "sensitive" not in caplog.text


def test_feedback_url_targets_the_backend_mcp_route(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.delenv("BACKEND_URL", raising=False)
    assert feedback_url() == "https://backend.cartesia.ai/mcp/feedback"
    monkeypatch.setenv("BACKEND_URL", "http://localhost:3001/")
    assert feedback_url() == "http://localhost:3001/mcp/feedback"
