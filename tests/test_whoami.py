from unittest.mock import MagicMock, patch

import cartesia_mcp.extra_api as extra_api
import cartesia_mcp.server as server


def test_extra_api_get_whoami_calls_whoami() -> None:
    client = MagicMock()
    client.get.return_value = {"org_id": "org_1"}
    assert extra_api.get_whoami(client) == {"org_id": "org_1"}
    assert client.get.call_args.args[0] == "/whoami"


@patch("cartesia_mcp.server.extra_api.get_whoami")
@patch("cartesia_mcp.mcp_app.client")
def test_whoami_tool_uses_standard_client(mock_client: MagicMock, mock_get_whoami: MagicMock) -> None:
    mock_get_whoami.return_value = {"org_id": "org_1", "key_type": "standard"}

    result = server.whoami()

    assert mock_get_whoami.call_args.args[0] is mock_client
    assert result["key_type"] == "standard"
