"""Strands tools backed by Context.dev: ``web_search`` and ``web_scrape``."""

from __future__ import annotations

from strands import tool

from contextdev_strands.client import ContextDevClient

MAX_SEARCH_RESULTS = 20
# Long pages cost model tokens. Return this much Markdown unless the agent asks for less.
DEFAULT_MAX_CHARS = 8000

_default_client: ContextDevClient | None = None


def get_default_client() -> ContextDevClient:
    """The client the tools use, built from environment variables on first use."""
    global _default_client
    if _default_client is None:
        _default_client = ContextDevClient()
    return _default_client


def set_default_client(client: ContextDevClient | None) -> None:
    """Use your own client (custom settings, a test double). Pass None to reset."""
    global _default_client
    _default_client = client


@tool
def web_search(query: str, num_results: int = 5) -> str:
    """Search the web and return the top results with their title, URL and description.

    Args:
        query: What to search for. Search operators like site: and quoted phrases work.
        num_results: How many results to return, from 1 to 20.
    """
    num_results = max(1, min(int(num_results), MAX_SEARCH_RESULTS))
    results = get_default_client().search(query, num_results).get("results") or []
    if not results:
        return f"No results for: {query}"
    return "\n".join(
        f"{i}. {r.get('title', '')}\n   {r.get('url', '')}\n   {r.get('description', '')}"
        for i, r in enumerate(results, start=1)
    )


@tool
def web_scrape(url: str, max_chars: int = DEFAULT_MAX_CHARS) -> str:
    """Read one web page and return its main content as Markdown.

    Args:
        url: The full URL of the page to read.
        max_chars: The most characters of Markdown to return.
    """
    markdown = get_default_client().scrape(url).get("markdown") or {}
    if not markdown.get("success"):
        reason = " ".join(filter(None, [markdown.get("error_code"), markdown.get("message")])) or "unknown error"
        return f"Could not read {url}: {reason}"
    text: str = markdown.get("data") or ""
    if len(text) > max_chars:
        text = text[:max_chars] + "\n\n[cut off here]"
    return text
