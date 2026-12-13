from __future__ import annotations

from contextdev_strands import web_scrape, web_search
from tests.conftest import fake_response


def test_search_formats_results_and_clamps_count(make_client):
    body = {"results": [{"url": "https://a.example", "title": "A", "description": "first"}], "request_id": "r"}
    client = make_client(fake_response(200, body))

    out = web_search(query="otel", num_results=500)

    assert client.session.post.call_args.kwargs["json"]["numResults"] == 20
    assert out == "1. A\n   https://a.example\n   first"


def test_search_with_no_results(make_client):
    make_client(fake_response(200, {"results": [], "request_id": "r"}))
    assert web_search(query="nothing") == "No results for: nothing"


def test_scrape_cuts_long_pages(make_client):
    make_client(fake_response(200, {"markdown": {"success": True, "data": "x" * 50}, "request_id": "r"}))
    out = web_scrape(url="https://a.example/", max_chars=10)
    assert out == "x" * 10 + "\n\n[cut off here]"


def test_scrape_failure_is_reported_to_the_agent(make_client):
    markdown = {"success": False, "error_code": "WEBSITE_ACCESS_ERROR", "message": "blocked"}
    body = {"markdown": markdown, "request_id": "r"}
    make_client(fake_response(200, body))
    assert web_scrape(url="https://a.example/") == "Could not read https://a.example/: WEBSITE_ACCESS_ERROR blocked"
