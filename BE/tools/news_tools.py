import logging

import requests
from langchain_core.tools import tool

from config import settings

logger = logging.getLogger("app.news")

SERPER_NEWS_URL = "https://google.serper.dev/news"
SERPER_SEARCH_URL = "https://google.serper.dev/search"


def _serper_request(url: str, query: str, num: int = 8) -> dict | None:
    if not settings.SERPER_API_KEY:
        return None
    try:
        resp = requests.post(
            url,
            headers={
                "X-API-KEY": settings.SERPER_API_KEY,
                "Content-Type": "application/json",
            },
            json={"q": query, "num": num},
            timeout=15,
        )
        resp.raise_for_status()
        return resp.json()
    except Exception as e:
        logger.warning(
            "serper.request_failed",
            extra={"event": "news", "query": query, "error": str(e)},
        )
        return {"_error": str(e)}


@tool
def search_news(query: str) -> str:
    """Search the web for recent news on ANY topic — a company, sector, macro event,
    policy, or market theme (e.g. 'Federal Reserve rate cut', 'semiconductor tariffs',
    'oil prices', 'NVIDIA earnings'). Use this to assess the impact of news on a
    client's portfolio. Powered by Google News via the Serper API."""
    if not settings.SERPER_API_KEY:
        return (
            "News search is not configured (missing SERPER_API_KEY). "
            "Set SERPER_API_KEY in the environment to enable web news search."
        )

    data = _serper_request(SERPER_NEWS_URL, query)
    if data is None:
        return "News search is not configured (missing SERPER_API_KEY)."
    if "_error" in data:
        return f"Error fetching news for '{query}': {data['_error']}"

    articles = data.get("news", [])
    if not articles:
        return f"No recent news found for '{query}'."

    lines = [f"Recent news for '{query}':", ""]
    for item in articles[:8]:
        title = item.get("title", "No title")
        source = item.get("source", "Unknown")
        date = item.get("date", "")
        snippet = item.get("snippet", "")
        link = item.get("link", "")
        header = f"- **{title}** — {source}"
        if date:
            header += f" ({date})"
        lines.append(header)
        if snippet:
            lines.append(f"  {snippet}")
        if link:
            lines.append(f"  {link}")
    return "\n".join(lines)


@tool
def search_stock_news(symbol_or_company: str) -> str:
    """Search recent news for a specific stock or company by ticker or name
    (e.g. 'NVDA', 'NVIDIA', 'Microsoft'). Powered by Google News via the Serper API."""
    if not settings.SERPER_API_KEY:
        return (
            "News search is not configured (missing SERPER_API_KEY). "
            "Set SERPER_API_KEY in the environment to enable web news search."
        )

    query = f"{symbol_or_company} stock news"
    data = _serper_request(SERPER_NEWS_URL, query)
    if data is None:
        return "News search is not configured (missing SERPER_API_KEY)."
    if "_error" in data:
        return f"Error fetching news for {symbol_or_company}: {data['_error']}"

    articles = data.get("news", [])
    if not articles:
        return f"No recent news found for {symbol_or_company}."

    lines = [f"Recent news for {symbol_or_company}:", ""]
    for item in articles[:8]:
        title = item.get("title", "No title")
        source = item.get("source", "Unknown")
        date = item.get("date", "")
        snippet = item.get("snippet", "")
        link = item.get("link", "")
        header = f"- **{title}** — {source}"
        if date:
            header += f" ({date})"
        lines.append(header)
        if snippet:
            lines.append(f"  {snippet}")
        if link:
            lines.append(f"  {link}")
    return "\n".join(lines)
