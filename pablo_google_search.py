import logging
import os
from datetime import datetime
from urllib.parse import urlparse

import requests
from dotenv import load_dotenv
from livekit.agents import function_tool

load_dotenv()

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


def format_search_results(items) -> str:
    """Bound and normalize external search content before returning it to the agent."""
    if not isinstance(items, list) or not items:
        return "No search results were found."

    formatted = []
    for item in items[:3]:
        if not isinstance(item, dict):
            continue
        title = item.get("title", "No title")
        link = item.get("link", "")
        snippet = item.get("snippet", "")
        title = title[:200] if isinstance(title, str) else "No title"
        snippet = snippet[:800] if isinstance(snippet, str) else ""
        if not isinstance(link, str):
            link = ""
        parsed = urlparse(link)
        if parsed.scheme not in {"http", "https"} or not parsed.netloc:
            link = "Link unavailable"
        formatted.append(f"{len(formatted) + 1}. {title}\\n{link}\\n{snippet}")

    if not formatted:
        return "No usable search results were returned."
    # Keep a single tool response within a predictable context budget.
    return "\\n\\n".join(formatted)[:3000]


@function_tool
async def google_search(query: str) -> str:
    api_key = os.getenv("GOOGLE_SEARCH_API_KEY")
    search_engine_id = os.getenv("SEARCH_ENGINE_ID")

    if not api_key or not search_engine_id:
        logger.error("Google Custom Search credentials are not configured.")
        return "Google Search credentials are missing. Configure GOOGLE_SEARCH_API_KEY and SEARCH_ENGINE_ID."

    query = query.strip() if isinstance(query, str) else ""
    if not query or len(query) > 500:
        return "Please provide a search query between 1 and 500 characters."

    params = {"key": api_key, "cx": search_engine_id, "q": query, "num": 3}
    try:
        response = requests.get(
            "https://www.googleapis.com/customsearch/v1",
            params=params,
            timeout=10,
        )
        if response.status_code in {400, 401, 403}:
            logger.error(
                "Google Custom Search rejected the request or credentials (HTTP %s).",
                response.status_code,
            )
            return "Google Search rejected the request. Check the API key, search engine ID, and API permissions."
        response.raise_for_status()
        payload = response.json()
        if not isinstance(payload, dict):
            raise ValueError("Unexpected search response")
        items = payload.get("items", [])
    except (requests.RequestException, ValueError, TypeError):
        # Do not log exception text: request URLs can contain the API key.
        logger.error("Google Search request failed; details omitted to protect credentials.")
        return "Google Search is temporarily unavailable. Please try again later."

    return format_search_results(items)


@function_tool
async def get_current_datetime() -> str:
    return datetime.now().isoformat()
