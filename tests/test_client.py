from __future__ import annotations

import pytest
from opentelemetry import trace
from opentelemetry.trace import StatusCode

from contextdev_strands import ContextDevError
from tests.conftest import fake_response

SEARCH_BODY = {
    "results": [{"url": "https://a.example", "title": "A", "description": "first"}],
    "query": "otel",
    "cache_metadata": {"status": "miss", "age_ms": 0},
    "request_id": "req-1",
}


def test_keyless_search_sends_no_auth_header(make_client, spans):
    client = make_client(fake_response(200, SEARCH_BODY, {"X-RateLimit-Remaining": "9"}))
    client.search("otel", 3)

    sent = client.session.post.call_args
    assert sent.args[0] == "https://api.context.dev/v1/web/search"
    assert sent.kwargs["json"] == {"query": "otel", "numResults": 3}
    assert "Authorization" not in sent.kwargs["headers"]

    span = spans()["context_dev web_search"]
    assert span.kind == trace.SpanKind.CLIENT
    assert span.attributes["context_dev.keyless"] is True
    assert span.attributes["context_dev.request_id"] == "req-1"
    assert span.attributes["context_dev.cache.status"] == "miss"
    assert span.attributes["context_dev.results.count"] == 1
    assert span.attributes["context_dev.rate_limit.remaining"] == 9


def test_api_key_is_sent_and_credits_recorded(make_client, spans):
    body = {
        "markdown": {"requested": True, "success": True, "data": "# Hi"},
        "request_id": "req-2",
        "cache_metadata": {"status": "hit", "age_ms": 5},
        "key_metadata": {"credits_consumed": 1, "credits_remaining": 999},
    }
    client = make_client(fake_response(200, body), api_key="test-key")
    client.scrape("https://a.example/")

    assert client.session.post.call_args.kwargs["headers"]["Authorization"] == "Bearer test-key"
    span = spans()["context_dev web_scrape"]
    assert span.attributes["context_dev.keyless"] is False
    assert span.attributes["context_dev.credits.consumed"] == 1
    assert span.attributes["context_dev.credits.remaining"] == 999
    assert span.attributes["context_dev.markdown.chars"] == 4


def test_error_marks_span_and_raises(make_client, spans):
    body = {"error_code": "KEYLESS_LIMIT_REACHED", "message": "send an API key", "request_id": "req-3"}
    client = make_client(fake_response(429, body))

    with pytest.raises(ContextDevError) as err:
        client.search("anything")

    assert err.value.error_code == "KEYLESS_LIMIT_REACHED"
    assert err.value.request_id == "req-3"
    span = spans()["context_dev web_search"]
    assert span.status.status_code == StatusCode.ERROR
    assert span.attributes["error.type"] == "KEYLESS_LIMIT_REACHED"
    assert span.attributes["http.response.status_code"] == 429


def test_api_key_never_shows_in_settings_repr():
    from contextdev_strands import Settings

    assert "secret-value" not in repr(Settings(api_key="secret-value"))


def test_default_session_retries_rate_limits_and_server_errors():
    from contextdev_strands import ContextDevClient, Settings

    session = ContextDevClient(Settings(max_retries=3)).session
    retry = session.get_adapter("https://api.context.dev").max_retries
    assert retry.total == 3
    assert set(retry.status_forcelist) == {429, 500, 502, 503, 504}
    assert "POST" in retry.allowed_methods
    assert retry.respect_retry_after_header
