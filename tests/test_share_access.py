from unittest.mock import MagicMock, patch

import pytest
from cartesia import omit
from mcp.server.mcpserver.exceptions import ToolError

from cartesia_mcp import server


@patch("cartesia_mcp.mcp_app.client")
def test_update_voice_shares_without_resending_name(mock_client: MagicMock) -> None:
    mock_client.voices.update.return_value = MagicMock(locales=[])

    server.update_voice("voice_abc", access="public")

    mock_client.voices.update.assert_called_once_with(
        id="voice_abc",
        name=omit,
        description=omit,
        access="public",
    )


@patch("cartesia_mcp.mcp_app.client")
def test_update_pronunciation_dict_sets_access_only(mock_client: MagicMock) -> None:
    server.update_pronunciation_dict("dict_abc", access="private")

    mock_client.pronunciation_dicts.update.assert_called_once_with(
        "dict_abc", access="private"
    )


def test_update_voice_requires_a_change() -> None:
    with pytest.raises(ToolError):
        server.update_voice("voice_abc")
