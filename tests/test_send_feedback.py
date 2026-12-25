from types import SimpleNamespace
from unittest.mock import MagicMock, patch

import httpx
import pytest
from cartesia import APIConnectionError, APIStatusError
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


@pytest.mark.parametrize(
    "api_error",
    [
        APIStatusError(
            "Unauthorized",
            response=httpx.Response(
                401, request=httpx.Request("GET", "https://api.test")
            ),
            body={"message": "invalid"},
        ),
        APIConnectionError(request=httpx.Request("GET", "https://api.test")),
    ],
    ids=["unauthorized", "connection-error"],
)
@pytest.mark.parametrize(
    ("bearer", "stored", "expected_owner"),
    [
        ("oauth-token", SimpleNamespace(owner_id="org_from_oauth"), "org_from_oauth"),
        (None, None, None),
        ("missing-session", None, None),
        ("ownerless-session", SimpleNamespace(owner_id=None), None),
    ],
    ids=["authenticated-oauth", "raw-api-key", "missing-session", "ownerless-session"],
)
def test_send_feedback_requires_authenticated_owner_when_whoami_fails(
    monkeypatch, api_error, bearer, stored, expected_owner
) -> None:
    from cartesia_mcp.oauth_store import oauth_store

    mock_post = MagicMock()
    resolve_token = MagicMock(return_value=stored)
    monkeypatch.setattr(server.httpx, "post", mock_post)
    monkeypatch.setattr(server, "hosted_enabled", lambda: True)
    monkeypatch.setattr(server, "internal_secret", lambda: "test-secret")
    monkeypatch.setattr(server, "_api_client", MagicMock())
    monkeypatch.setattr(
        server.extra_api, "get_whoami", MagicMock(side_effect=api_error)
    )
    monkeypatch.setattr(server, "get_mcp_oauth_bearer", lambda: bearer)
    monkeypatch.setattr(oauth_store, "resolve_mcp_access_token", resolve_token)

    if expected_owner is None:
        with pytest.raises(ToolError, match="Could not verify your identity"):
            server.send_feedback(message="Auth failure", category="bug")
        mock_post.assert_not_called()
    else:
        assert server.send_feedback(message="Auth failure", category="bug") == {
            "submitted": True
        }
        assert mock_post.call_args.kwargs["json"] == {
            "category": "bug",
            "message": "Auth failure",
            "owner_id": expected_owner,
            "key_id": server._UNKNOWN_FEEDBACK_KEY_ID,
            "mcp_version": get_package_version(),
        }

    if bearer is None:
        resolve_token.assert_not_called()
    else:
        resolve_token.assert_called_once_with(bearer)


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
def test_send_feedback_hides_error_details_when_ingest_fails(
    _client: MagicMock,
    _whoami: MagicMock,
    _hosted: MagicMock,
    _secret: MagicMock,
    _url: MagicMock,
    mock_post: MagicMock,
) -> None:
    mock_post.side_effect = httpx.HTTPError("sensitive error details")

    with pytest.raises(ToolError, match="could not be confirmed") as exc_info:
        server.send_feedback(message="Confusing error", category="bug")

    assert "sensitive" not in str(exc_info.value)


def test_feedback_url_targets_the_backend_mcp_route(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.delenv("BACKEND_URL", raising=False)
    assert feedback_url() == "https://backend.cartesia.ai/mcp/feedback"
    monkeypatch.setenv("BACKEND_URL", "http://localhost:3001/")
    assert feedback_url() == "http://localhost:3001/mcp/feedback"
