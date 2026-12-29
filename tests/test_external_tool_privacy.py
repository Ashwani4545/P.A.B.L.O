import asyncio
import importlib.util
import sys
import types
import unittest
from pathlib import Path
from unittest.mock import Mock, patch


def load_module(name, filename):
    dotenv = types.ModuleType("dotenv")
    dotenv.load_dotenv = lambda: None
    livekit = types.ModuleType("livekit")
    agents = types.ModuleType("livekit.agents")
    agents.function_tool = lambda fn: fn
    with patch.dict(sys.modules, {"dotenv": dotenv, "livekit": livekit, "livekit.agents": agents}):
        spec = importlib.util.spec_from_file_location(name, Path(__file__).resolve().parents[1] / filename)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
    return module


search = load_module("pablo_search_tested", "pablo_google_search.py")
weather = load_module("pablo_weather_tested", "pablo_get_whether.py")


class ExternalToolPrivacyTests(unittest.TestCase):
    def test_search_result_limits_count_and_content_length(self):
        items = [
            {"title": "T" * 500, "link": "https://example.com", "snippet": "S" * 2000}
            for _ in range(5)
        ]
        result = search.format_search_results(items)
        self.assertLessEqual(len(result), 3000)
        self.assertEqual(result.count("https://example.com"), 3)

    def test_search_rejects_non_http_links(self):
        result = search.format_search_results([
            {"title": "Example", "link": "javascript:alert(1)", "snippet": "snippet"}
        ])
        self.assertIn("Link unavailable", result)
        self.assertNotIn("javascript:", result)

    def test_search_ignores_malformed_items(self):
        result = search.format_search_results([None, "bad", {"title": "Valid"}])
        self.assertIn("Valid", result)
        self.assertNotIn("None", result)
        self.assertNotIn("bad", result)

    def test_weather_requires_explicit_city_without_network_lookup(self):
        with patch.dict("os.environ", {"OPENWEATHER_API_KEY": "test-key"}), \
             patch.object(weather.requests, "get") as get:
            result = asyncio.run(weather.get_weather(""))
        self.assertIn("tell me the city", result.lower())
        get.assert_not_called()

    def test_weather_rejects_overlong_city_without_network_lookup(self):
        with patch.dict("os.environ", {"OPENWEATHER_API_KEY": "test-key"}), \
             patch.object(weather.requests, "get") as get:
            result = asyncio.run(weather.get_weather("x" * 101))
        self.assertIn("city", result.lower())
        get.assert_not_called()

    def test_weather_validates_response_schema(self):
        response = Mock(status_code=200)
        response.raise_for_status.return_value = None
        response.json.return_value = {"unexpected": "shape"}
        with patch.dict("os.environ", {"OPENWEATHER_API_KEY": "test-key"}), \
             patch.object(weather.requests, "get", return_value=response):
            result = asyncio.run(weather.get_weather("Delhi"))
        self.assertIn("temporarily unavailable", result.lower())


if __name__ == "__main__":
    unittest.main()
