import os
import logging
import requests
from dotenv import load_dotenv
from livekit.agents import function_tool

load_dotenv()

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


def detect_city_by_ip() -> str:
    try:
        response = requests.get("https://ipapi.co/json/", timeout=5)
        response.raise_for_status()
        city = response.json().get("city")
        return city or "Delhi"
    except (requests.RequestException, ValueError):
        logger.warning("Could not detect city from IP; using the default city.")
        return "Delhi"


@function_tool
async def get_weather(city: str = "") -> str:
    api_key = os.getenv("OPENWEATHER_API_KEY")
    if not api_key:
        logger.error("OpenWeather API key is not configured.")
        return "OpenWeather API key is missing. Configure OPENWEATHER_API_KEY."

    city = city.strip() if city else detect_city_by_ip()
    if not city or len(city) > 100:
        return "Please provide a valid city name."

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
        weather = data["weather"][0]["description"].title()
        temperature = data["main"]["temp"]
        humidity = data["main"]["humidity"]
        wind_speed = data["wind"]["speed"]
        return (
            f"Weather in {city}:\n"
            f"- Condition: {weather}\n"
            f"- Temperature: {temperature}°C\n"
            f"- Humidity: {humidity}%\n"
            f"- Wind Speed: {wind_speed} m/s"
        )
    except (requests.RequestException, ValueError, KeyError, IndexError):
        # Do not log the exception text: request URLs can contain API keys.
        logger.error("Weather request failed; details omitted to protect credentials.")
        return "Weather service is temporarily unavailable. Please try again later."
