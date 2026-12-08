import asyncio

import pytest

from tribunal.llm import ScriptedLLM
from tribunal.mcp_server import create_server

HINTS = ("readOnlyHint", "destructiveHint", "idempotentHint", "openWorldHint")
EXPECTED = {
    "submit": (False, False, False, True),
    "verdict": (True, False, True, False),
    "verify": (True, False, True, False),
    "replay": (False, False, True, True),
}


@pytest.fixture
def server(make_runner, make_pipeline):
    runner = make_runner(lambda workdir, argv: (0, "ok", ""))
    return create_server(pipeline=make_pipeline(runner, ScriptedLLM([])))


def test_every_tool_declares_all_four_hints_explicitly(server) -> None:
    tools = {tool.name: tool for tool in asyncio.run(server.list_tools())}
    assert set(tools) == set(EXPECTED)
    for name, expected in EXPECTED.items():
        annotations = tools[name].annotations
        assert annotations is not None
        assert tuple(getattr(annotations, hint) for hint in HINTS) == expected
