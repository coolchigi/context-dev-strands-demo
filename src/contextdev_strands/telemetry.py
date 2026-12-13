"""OpenTelemetry names and helpers for Context.dev calls.

Standard attributes follow the OpenTelemetry HTTP semantic conventions. Context.dev
specific ones sit under the ``context_dev.`` prefix.
"""

from __future__ import annotations

from typing import Any

import requests
from opentelemetry import trace
from opentelemetry.trace import Span

TRACER = trace.get_tracer("contextdev_strands")

KEYLESS = "context_dev.keyless"
OPERATION = "context_dev.operation"
REQUEST_ID = "context_dev.request_id"
CACHE_STATUS = "context_dev.cache.status"
CREDITS_CONSUMED = "context_dev.credits.consumed"
CREDITS_REMAINING = "context_dev.credits.remaining"
RATE_LIMIT_REMAINING = "context_dev.rate_limit.remaining"
RESULTS_COUNT = "context_dev.results.count"
MARKDOWN_SUCCESS = "context_dev.markdown.success"
MARKDOWN_CHARS = "context_dev.markdown.chars"


def record_response(span: Span, response: requests.Response, data: dict[str, Any]) -> str | None:
    """Copy what matters from a Context.dev response onto the span. Returns the request ID."""
    span.set_attribute("http.response.status_code", response.status_code)

    remaining = response.headers.get("X-RateLimit-Remaining")
    if remaining is not None and remaining.isdigit():
        span.set_attribute(RATE_LIMIT_REMAINING, int(remaining))

    request_id = data.get("request_id") or response.headers.get("X-Request-Id")
    if request_id:
        span.set_attribute(REQUEST_ID, str(request_id))

    cache = data.get("cache_metadata") or {}
    if "status" in cache:
        span.set_attribute(CACHE_STATUS, str(cache["status"]))

    # Context.dev only returns key_metadata when the request carried an API key.
    credits = data.get("key_metadata") or {}
    if "credits_consumed" in credits:
        span.set_attribute(CREDITS_CONSUMED, int(credits["credits_consumed"]))
    if "credits_remaining" in credits:
        span.set_attribute(CREDITS_REMAINING, int(credits["credits_remaining"]))

    if isinstance(data.get("results"), list):
        span.set_attribute(RESULTS_COUNT, len(data["results"]))

    markdown = data.get("markdown")
    if isinstance(markdown, dict):
        span.set_attribute(MARKDOWN_SUCCESS, bool(markdown.get("success")))
        if isinstance(markdown.get("data"), str):
            span.set_attribute(MARKDOWN_CHARS, len(markdown["data"]))

    return str(request_id) if request_id else None
