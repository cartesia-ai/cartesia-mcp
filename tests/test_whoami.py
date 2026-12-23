from unittest.mock import MagicMock, patch

import httpx
from cartesia import APIStatusError

import cartesia_mcp.extra_api as extra_api
import cartesia_mcp.server as server


def test_extra_api_get_whoami_calls_whoami() -> None:
    client = MagicMock()
    client.get.return_value = {"org_id": "org_1"}
    assert extra_api.get_whoami(client) == {"org_id": "org_1"}
    assert client.get.call_args.args[0] == "/whoami"


@patch("cartesia_mcp.server.resolve_admin_api_credential", return_value=None)
@patch("cartesia_mcp.server.extra_api.get_whoami")
@patch("cartesia_mcp.mcp_app.client")
def test_whoami_tool_uses_standard_client(
    mock_client: MagicMock,
    mock_get_whoami: MagicMock,
    _mock_admin_credential: MagicMock,
) -> None:
    mock_get_whoami.return_value = {"org_id": "org_1", "key_type": "standard"}

    result = server.whoami()

    assert mock_get_whoami.call_args.args[0] is mock_client
    assert result == {"org_id": "org_1", "key_type": "standard"}


@patch("cartesia_mcp.server.get_admin_client")
@patch(
    "cartesia_mcp.server.resolve_admin_api_credential",
    return_value="sk_car_admin_test.key",
)
@patch("cartesia_mcp.server.extra_api.get_whoami")
@patch("cartesia_mcp.mcp_app.client")
def test_whoami_tool_includes_admin_key_when_configured(
    mock_client: MagicMock,
    mock_get_whoami: MagicMock,
    _mock_admin_credential: MagicMock,
    mock_admin_client: MagicMock,
) -> None:
    admin_client = MagicMock()
    mock_admin_client.return_value = admin_client
    mock_get_whoami.side_effect = [
        {"org_id": "org_1", "key_type": "standard"},
        {"org_id": "org_1", "key_type": "admin"},
    ]

    result = server.whoami()

    assert mock_get_whoami.call_args_list[0].args[0] is mock_client
    assert mock_get_whoami.call_args_list[1].args[0] is admin_client
    assert result["key_type"] == "standard"
    assert result["admin"]["key_type"] == "admin"


@patch("cartesia_mcp.server.get_admin_client")
@patch(
    "cartesia_mcp.server.resolve_admin_api_credential",
    return_value="sk_car_admin_test.key",
)
@patch("cartesia_mcp.server.extra_api.get_whoami")
@patch("cartesia_mcp.mcp_app.client")
def test_whoami_tool_omits_admin_when_admin_key_is_invalid(
    mock_client: MagicMock,
    mock_get_whoami: MagicMock,
    _mock_admin_credential: MagicMock,
    mock_admin_client: MagicMock,
) -> None:
    admin_client = MagicMock()
    mock_admin_client.return_value = admin_client
    mock_get_whoami.side_effect = [
        {"org_id": "org_1", "key_type": "standard"},
        APIStatusError(
            "unauthorized",
            response=httpx.Response(
                401, request=httpx.Request("GET", "https://api.test/whoami")
            ),
            body={},
        ),
    ]

    result = server.whoami()

    assert result == {"org_id": "org_1", "key_type": "standard"}
    assert "admin" not in result
    assert mock_get_whoami.call_args_list[0].args[0] is mock_client
    assert mock_get_whoami.call_args_list[1].args[0] is admin_client
