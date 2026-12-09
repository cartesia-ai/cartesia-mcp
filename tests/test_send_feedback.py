from unittest.mock import MagicMock, patch

import pytest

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
    return_value={"org_id": "org_1", "key_id": "key_1"},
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
        "key_id": "key_1",
        "mcp_version": get_package_version(),
    }


def test_feedback_url_targets_the_backend_mcp_route(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.delenv("BACKEND_URL", raising=False)
    assert feedback_url() == "https://backend.cartesia.ai/mcp/feedback"
    monkeypatch.setenv("BACKEND_URL", "http://localhost:3001/")
    assert feedback_url() == "http://localhost:3001/mcp/feedback"
