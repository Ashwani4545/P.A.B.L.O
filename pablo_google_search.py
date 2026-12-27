import os
import logging
import requests
from dotenv import load_dotenv
from livekit.agents import function_tool
from datetime import datetime

load_dotenv()

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


@function_tool
async def google_search(query: str) -> str:
    api_key = os.getenv("GOOGLE_SEARCH_API_KEY")
    search_engine_id = os.getenv("SEARCH_ENGINE_ID")

    if not api_key or not search_engine_id:
        logger.error("Google Custom Search credentials are not configured.")
        return "Google Search credentials are missing. Configure GOOGLE_SEARCH_API_KEY and SEARCH_ENGINE_ID."

    query = query.strip()
    if not query or len(query) > 500:
        return "Please provide a search query between 1 and 500 characters."

    params = {
        "key": api_key,
        "cx": search_engine_id,
        "q": query,
        "num": 3,
    }

    try:
        response = requests.get(
            "https://www.googleapis.com/customsearch/v1",
            params=params,
            timeout=10,
        )
        if response.status_code in {400, 401, 403}:
            logger.error("Google Custom Search rejected the request or credentials (HTTP %s).", response.status_code)
            return "Google Search rejected the request. Check the API key, search engine ID, and API permissions."
        response.raise_for_status()
        items = response.json().get("items", [])
    except (requests.RequestException, ValueError):
        # Do not log exception text: request URLs can contain the API key.
        logger.error("Google Search request failed; details omitted to protect credentials.")
        return "Google Search is temporarily unavailable. Please try again later."

    if not items:
        return "No search results were found."

    formatted = []
    for index, item in enumerate(items, start=1):
        title = item.get("title", "No title")
        link = item.get("link", "No link")
        snippet = item.get("snippet", "")
        formatted.append(f"{index}. {title}\n{link}\n{snippet}")
    return "\n\n".join(formatted)


@function_tool
async def get_current_datetime() -> str:
    return datetime.now().isoformat()
