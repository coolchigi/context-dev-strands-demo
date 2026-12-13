"""Runs a real Strands agent loop with a scripted model, then checks how the spans nest."""

from __future__ import annotations

import json
from typing import Any

from strands import Agent
from strands.models.model import Model

from contextdev_strands import web_scrape, web_search
from tests.conftest import fake_response


class ScriptedModel(Model):
    """Asks for one tool call, then answers. Stands in for Bedrock so no AWS is needed."""

    def __init__(self, tool_name: str, tool_input: dict[str, Any]) -> None:
        self.tool_name = tool_name
        self.tool_input = tool_input
        self.calls = 0

    def get_config(self) -> dict[str, Any]:
        return {}

    def update_config(self, **kwargs: Any) -> None:
        pass

    async def structured_output(self, *args: Any, **kwargs: Any):  # type: ignore[override]
        raise NotImplementedError

    async def stream(self, messages, tool_specs=None, system_prompt=None, **kwargs):  # type: ignore[override]
        self.calls += 1
        yield {"messageStart": {"role": "assistant"}}
        if self.calls == 1:
            yield {"contentBlockStart": {"start": {"toolUse": {"toolUseId": "t1", "name": self.tool_name}}}}
            yield {"contentBlockDelta": {"delta": {"toolUse": {"input": json.dumps(self.tool_input)}}}}
            yield {"contentBlockStop": {}}
            yield {"messageStop": {"stopReason": "tool_use"}}
        else:
            yield {"contentBlockStart": {"start": {}}}
            yield {"contentBlockDelta": {"delta": {"text": "done"}}}
            yield {"contentBlockStop": {}}
            yield {"messageStop": {"stopReason": "end_turn"}}


def test_context_dev_span_nests_under_strands_tool_span(make_client, spans):
    body = {"results": [{"url": "https://a.example", "title": "A", "description": "d"}], "request_id": "req-1"}
    make_client(fake_response(200, body))

    agent = Agent(model=ScriptedModel("web_search", {"query": "otel"}), tools=[web_search, web_scrape])
    agent("find otel docs")

    found = spans()
    tool_span = found["execute_tool web_search"]
    api_span = found["context_dev web_search"]
    assert api_span.parent is not None
    assert api_span.parent.span_id == tool_span.context.span_id
    assert api_span.context.trace_id == tool_span.context.trace_id
