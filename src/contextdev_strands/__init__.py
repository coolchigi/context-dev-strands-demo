"""Context.dev web search and scrape tools for Strands Agents, with OpenTelemetry tracing."""

from contextdev_strands.client import ContextDevClient
from contextdev_strands.config import Settings
from contextdev_strands.exceptions import ContextDevError
from contextdev_strands.tools import set_default_client, web_scrape, web_search

__all__ = [
    "ContextDevClient",
    "ContextDevError",
    "Settings",
    "set_default_client",
    "web_scrape",
    "web_search",
]
