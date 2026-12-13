from __future__ import annotations

from typing import Any
from unittest import mock

import pytest
import requests
from opentelemetry import trace
from opentelemetry.sdk.trace import ReadableSpan, TracerProvider
from opentelemetry.sdk.trace.export import SimpleSpanProcessor
from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter

from contextdev_strands import ContextDevClient, Settings, set_default_client

_EXPORTER = InMemorySpanExporter()
_provider = TracerProvider()
_provider.add_span_processor(SimpleSpanProcessor(_EXPORTER))
trace.set_tracer_provider(_provider)


@pytest.fixture(autouse=True)
def _clean(monkeypatch: pytest.MonkeyPatch):
    for name in ("CONTEXT_DEV_API_KEY", "CONTEXT_DEV_API_KEY_SECRET_ID"):
        monkeypatch.delenv(name, raising=False)
    _EXPORTER.clear()
    yield
    set_default_client(None)


@pytest.fixture
def spans():
    def by_name() -> dict[str, ReadableSpan]:
        return {s.name: s for s in _EXPORTER.get_finished_spans()}

    return by_name


def fake_response(status: int, body: dict[str, Any], headers: dict[str, str] | None = None) -> mock.Mock:
    resp = mock.Mock(spec=requests.Response)
    resp.status_code = status
    resp.json.return_value = body
    resp.headers = headers or {}
    resp.reason = "OK" if status < 400 else "Error"
    return resp


@pytest.fixture
def make_client():
    """Build a client whose session returns the given response, and make the tools use it."""

    def build(response: mock.Mock, api_key: str | None = None) -> ContextDevClient:
        session = mock.Mock(spec=requests.Session)
        session.post.return_value = response
        client = ContextDevClient(Settings(api_key=api_key), session=session)
        set_default_client(client)
        return client

    return build
