"""Web search client via SearXNG."""

import logging

import httpx

from . import config

logger = logging.getLogger(__name__)


async def searxng_search(client: httpx.AsyncClient, query: str) -> list[dict]:
    """Search SearXNG and return a list of results.

    Each result has: title, url, content (snippet).
    """
    try:
        resp = await client.get(
            f"{config.SEARXNG_URL}/search",
            params={
                "q": query,
                "format": "json",
                "categories": "general",
            },
            timeout=config.SEARCH_TIMEOUT,
        )
        resp.raise_for_status()
        data = resp.json()
        results = data.get("results", [])[:config.SEARCH_MAX_RESULTS]
        return [
            {
                "title": r.get("title", ""),
                "url": r.get("url", ""),
                "content": r.get("content", ""),
            }
            for r in results
            if r.get("content")
        ]
    except (httpx.HTTPStatusError, httpx.RequestError) as e:
        logger.warning("SearXNG search error: %s", e)
        return []


def format_results_for_prompt(results: list[dict]) -> str:
    """Format search results for injection into LLM context."""
    if not results:
        return ""
    lines = []
    for i, r in enumerate(results, 1):
        lines.append(f"{i}. {r['title']}: {r['content']}")
    return "\n".join(lines)
