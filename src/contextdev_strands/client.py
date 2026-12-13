"""A small Context.dev REST client that traces every call.

Strands wraps each tool call in an ``execute_tool <name>`` span. Calls made here open a
CLIENT span inside it, so a trace shows the tool call and, under it, the HTTP request to
Context.dev with its status, latency, cache status and credits.
"""

from __future__ import annotations

import logging
from typing import Any

import requests
from opentelemetry.trace import SpanKind, Status, StatusCode
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

from contextdev_strands import telemetry
from contextdev_strands.config import Settings
from contextdev_strands.exceptions import ContextDevError

logger = logging.getLogger(__name__)

# Rate limits and server errors are worth one or two more tries. Search and scrape only
# read data, so retrying a POST here is safe.
RETRY_STATUSES = (429, 500, 502, 503, 504)


class ContextDevClient:
    """Calls Context.dev's web search and web scrape endpoints."""

    def __init__(self, settings: Settings | None = None, session: requests.Session | None = None) -> None:
        self.settings = settings or Settings.from_env()
        self.session = session or self._build_session(self.settings.max_retries)

    @staticmethod
    def _build_session(max_retries: int) -> requests.Session:
        retry = Retry(
            total=max_retries,
            status_forcelist=RETRY_STATUSES,
            allowed_methods=frozenset({"POST"}),
            backoff_factor=0.5,
            respect_retry_after_header=True,
            raise_on_status=False,
        )
        session = requests.Session()
        session.mount("https://", HTTPAdapter(max_retries=retry))
        return session

    def search(self, query: str, num_results: int = 5) -> dict[str, Any]:
        """POST /web/search. Returns Context.dev's JSON response."""
        return self._post("web_search", "/web/search", {"query": query, "numResults": num_results})

    def scrape(self, url: str) -> dict[str, Any]:
        """POST /web/scrape for the page's Markdown. Returns Context.dev's JSON response."""
        return self._post("web_scrape", "/web/scrape", {"url": url, "formats": {"markdown": True}})

    def _post(self, operation: str, path: str, body: dict[str, Any]) -> dict[str, Any]:
        url = f"{self.settings.base_url}{path}"
        headers = {"Content-Type": "application/json"}
        if self.settings.api_key:
            headers["Authorization"] = f"Bearer {self.settings.api_key}"

        with telemetry.TRACER.start_as_current_span(f"context_dev {operation}", kind=SpanKind.CLIENT) as span:
            span.set_attribute("http.request.method", "POST")
            span.set_attribute("url.full", url)
            span.set_attribute(telemetry.OPERATION, operation)
            span.set_attribute(telemetry.KEYLESS, self.settings.api_key is None)

            response = self.session.post(url, json=body, headers=headers, timeout=self.settings.timeout_seconds)
            try:
                data: dict[str, Any] = response.json()
            except ValueError:
                data = {}
            request_id = telemetry.record_response(span, response, data)

            if response.status_code >= 400:
                error = ContextDevError(
                    response.status_code,
                    data.get("error_code"),
                    data.get("message") or response.reason or "request failed",
                    request_id,
                )
                if error.error_code:
                    span.set_attribute("error.type", error.error_code)
                span.record_exception(error)
                span.set_status(Status(StatusCode.ERROR, str(error)))
                logger.warning("Context.dev %s failed: %s (request_id=%s)", operation, error, request_id)
                raise error

            logger.debug("Context.dev %s ok (request_id=%s)", operation, request_id)
            return data
