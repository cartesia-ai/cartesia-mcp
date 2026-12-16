from unittest.mock import Mock

from cartesia import omit

from cartesia_mcp import server


def test_pronunciation_writes_use_sdk_fields(monkeypatch):
    client = Mock()
    monkeypatch.setattr(server.mcp_app, "client", client)
    items = [
        {"text": "a", "pronunciation": "ay"},
        {"text": "B", "pronunciation": "bee", "case_sensitive": True},
    ]
    expected = [
        {"text": "a", "pronunciation": "ay", "case_sensitive": False},
        {"text": "B", "pronunciation": "bee", "case_sensitive": True},
    ]
    server.create_pronunciation_dict(name="letters", items=items)
    client.pronunciation_dicts.create.assert_called_once_with(
        name="letters", items=expected, description=omit, access=omit
    )
    server.update_pronunciation_dict(dict_id="abc", items=items)
    client.pronunciation_dicts.update.assert_called_once_with("abc", items=expected)


def test_omitting_items_and_clearing_items_are_distinct(monkeypatch):
    client = Mock()
    monkeypatch.setattr(server.mcp_app, "client", client)
    server.create_pronunciation_dict(name="letters")
    client.pronunciation_dicts.create.assert_called_once_with(
        name="letters", items=omit, description=omit, access=omit
    )
    server.update_pronunciation_dict(dict_id="abc", name="renamed")
    client.pronunciation_dicts.update.assert_called_once_with("abc", name="renamed")
    server.update_pronunciation_dict(dict_id="abc", items=[])
    client.pronunciation_dicts.update.assert_called_with("abc", items=[])


def test_create_pronunciation_dict_passes_access_and_description(monkeypatch):
    client = Mock()
    monkeypatch.setattr(server.mcp_app, "client", client)
    server.create_pronunciation_dict(
        name="letters", description="Letter names", access="public"
    )
    client.pronunciation_dicts.create.assert_called_once_with(
        name="letters",
        items=omit,
        description="Letter names",
        access="public",
    )
