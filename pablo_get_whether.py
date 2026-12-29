import logging
import os

import requests
from dotenv import load_dotenv
from livekit.agents import function_tool

load_dotenv()

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


@function_tool
async def get_weather(city: str = "") -> str:
    """Fetch weather only for a city explicitly supplied by the user."""
    city = city.strip() if isinstance(city, str) else ""
    if not city or len(city) > 100:
        return "Please tell me the city for which you want the weather."

    api_key = os.getenv("OPENWEATHER_API_KEY")
    if not api_key:
        logger.error("OpenWeather API key is not configured.")
        return "OpenWeather API key is missing. Configure OPENWEATHER_API_KEY."

    params = {"q": city, "appid": api_key, "units": "metric"}
    try:
        response = requests.get(
            "https://api.openweathermap.org/data/2.5/weather",
            params=params,
            timeout=10,
        )
        if response.status_code == 401:
            logger.error("OpenWeather rejected the configured API key.")
            return "Weather service credentials were rejected. Check the API key."
        if response.status_code == 404:
            return f"Could not find weather for {city}. Please check the city name."
        response.raise_for_status()
        data = response.json()
        weather = data["weather"][0]["description"]
        temperature = data["main"]["temp"]
        humidity = data["main"]["humidity"]
        wind_speed = data["wind"]["speed"]
        if not isinstance(weather, str):
            raise ValueError("Invalid weather description")
        if not all(isinstance(value, (int, float)) for value in (temperature, humidity, wind_speed)):
            raise ValueError("Invalid weather measurements")
        if not 0 <= humidity <= 100:
            raise ValueError("Invalid humidity")
        return (
            f"Weather in {city}:\\n"
            f"- Condition: {weather[:100].title()}\\n"
            f"- Temperature: {temperature}°C\\n"
            f"- Humidity: {humidity}%\\n"
            f"- Wind Speed: {wind_speed} m/s"
        )
    except (requests.RequestException, ValueError, TypeError, KeyError, IndexError):
        # Exception text can contain request URLs and API credentials.
        logger.error("Weather request failed; details omitted to protect credentials.")
        return "Weather service is temporarily unavailable. Please try again later."
