"""Agent config inputs for fields the Cartesia SDK doesn't type yet.

`create_agent` and `update_agent` validate `config` against these types.
Pydantic drops keys a TypedDict doesn't declare, so a system tool missing from
the SDK's `ConfigSystemTools` would be removed from the request without an
error. Remove each addition once the SDK declares it.
"""

from __future__ import annotations

import typing

from cartesia.types import agent_create_params, agent_update_params
from pydantic import Field
from typing_extensions import Required, TypedDict


class SayVerbatimMessage(TypedDict):
    name: typing.Annotated[
        str,
        Field(
            pattern=r"^[a-z][a-z0-9_]{0,63}$",
            description="Identifies the message, such as `recording_consent`. Unique within the list.",
        ),
    ]
    condition: typing.Annotated[
        str,
        Field(min_length=1, max_length=1000, description="When the agent should say this message."),
    ]
    text: typing.Annotated[
        str,
        Field(
            min_length=1,
            max_length=1000,
            description="What the agent says, word for word. Supports `{{name}}` references.",
        ),
    ]


SayVerbatimMessages = typing.Annotated[
    list[SayVerbatimMessage],
    Field(
        min_length=1,
        max_length=5,
        description="Messages the agent says word for word, each when its condition is met. Replaces the whole saved list.",
    ),
]


class _SayVerbatimSettings(TypedDict, total=False):
    description: typing.Annotated[
        typing.Optional[str],
        Field(
            min_length=1,
            max_length=2000,
            description="When the agent should use the tool. `null` uses the built-in description.",
        ),
    ]
    interruptions: typing.Annotated[
        typing.Literal["ignore", "respond_after"],
        Field(
            description="What the agent does when the caller speaks during a message, which they can't interrupt. `respond_after` (default) replies once the message ends; `ignore` keeps it as context without replying."
        ),
    ]


class SayVerbatimCreate(_SayVerbatimSettings, total=False):
    messages: Required[SayVerbatimMessages]


class SayVerbatimUpdate(_SayVerbatimSettings, total=False):
    messages: SayVerbatimMessages


_SAY_VERBATIM = (
    "Say fixed messages word for word, such as a recording disclosure or consent question. "
    "The caller can't interrupt them. Turning it on requires `messages`; `null` turns it off."
)


class CreateSystemTools(agent_create_params.ConfigSystemTools, total=False):
    say_verbatim: typing.Annotated[typing.Optional[SayVerbatimCreate], Field(description=_SAY_VERBATIM)]


class UpdateSystemTools(agent_update_params.ConfigSystemTools, total=False):
    say_verbatim: typing.Annotated[
        typing.Optional[SayVerbatimUpdate],
        Field(description=f"{_SAY_VERBATIM} When the tool is already on, omit `messages` to keep the saved list."),
    ]


class AgentCreateConfig(agent_create_params.Config, total=False):
    system_tools: CreateSystemTools  # pyright: ignore[reportIncompatibleVariableOverride]


class AgentUpdateConfig(agent_update_params.Config, total=False):
    system_tools: UpdateSystemTools  # pyright: ignore[reportIncompatibleVariableOverride]
