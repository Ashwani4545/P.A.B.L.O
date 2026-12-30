import asyncio
import importlib.util
import sys
import types
import unittest
from pathlib import Path
from unittest.mock import AsyncMock, Mock, patch


def load_controller_module():
    pyautogui = types.ModuleType("pyautogui")
    pynput = types.ModuleType("pynput")
    keyboard = types.ModuleType("pynput.keyboard")
    mouse = types.ModuleType("pynput.mouse")
    livekit = types.ModuleType("livekit")
    agents = types.ModuleType("livekit.agents")

    class Key:
        enter = "enter"
        space = "space"
        tab = "tab"
        shift = "shift"
        ctrl = "ctrl"
        alt = "alt"
        esc = "esc"
        backspace = "backspace"
        delete = "delete"
        up = "up"
        down = "down"
        left = "left"
        right = "right"
        caps_lock = "caps_lock"
        cmd = "cmd"
        home = "home"
        end = "end"
        page_up = "page_up"
        page_down = "page_down"

    class Button:
        left = "left"
        right = "right"

    keyboard.Key = Key
    keyboard.Controller = Mock
    mouse.Button = Button
    mouse.Controller = Mock
    agents.function_tool = lambda fn: fn

    modules = {
        "pyautogui": pyautogui,
        "pynput": pynput,
        "pynput.keyboard": keyboard,
        "pynput.mouse": mouse,
        "livekit": livekit,
        "livekit.agents": agents,
    }
    path = Path(__file__).resolve().parents[1] / "keyboard_mouse_CTRL.py"
    spec = importlib.util.spec_from_file_location("keyboard_mouse_CTRL_under_test", path)
    module = importlib.util.module_from_spec(spec)
    with patch.dict(sys.modules, modules):
        spec.loader.exec_module(module)
    return module


module = load_controller_module()


class KeyboardMouseSafetyTests(unittest.TestCase):
    def setUp(self):
        self.controller = module.SafeController()
        self.controller.keyboard = Mock()

    def test_key_is_released_when_press_raises(self):
        self.controller.keyboard.press.side_effect = RuntimeError("press failed")
        with self.assertRaises(RuntimeError):
            self.controller.press_and_release("a")
        self.controller.keyboard.release.assert_called_once_with("a")

    def test_activation_timeout_is_bounded_to_sixty_seconds(self):
        with patch.object(module, "desktop_control_enabled", return_value=True), \
             patch.dict("os.environ", {"PABLO_CONTROL_TIMEOUT_SECONDS": "999"}), \
             patch.object(module.time, "monotonic", return_value=100.0):
            self.assertTrue(self.controller.activate())
        self.assertEqual(self.controller.activation_deadline, 160.0)

    def test_invalid_timeout_uses_safe_default(self):
        with patch.object(module, "desktop_control_enabled", return_value=True), \
             patch.dict("os.environ", {"PABLO_CONTROL_TIMEOUT_SECONDS": "invalid"}), \
             patch.object(module.time, "monotonic", return_value=20.0):
            self.assertTrue(self.controller.activate())
        self.assertEqual(self.controller.activation_deadline, 35.0)

    def test_expired_activation_is_cleared(self):
        self.controller.active = True
        self.controller.activation_deadline = 5.0
        with patch.object(module, "desktop_control_enabled", return_value=True), \
             patch.object(module.time, "monotonic", return_value=5.0):
            self.assertFalse(self.controller.is_active())
        self.assertFalse(self.controller.active)
        self.assertEqual(self.controller.activation_deadline, 0.0)

    def test_disabling_opt_in_clears_existing_activation(self):
        self.controller.active = True
        self.controller.activation_deadline = 50.0
        with patch.object(module, "desktop_control_enabled", return_value=False):
            self.assertFalse(self.controller.is_active())
        self.assertFalse(self.controller.active)

    def test_dangerous_hotkeys_are_rejected(self):
        self.controller.active = True
        for keys in ([ "alt", "f4" ], [ "ctrl", "alt", "delete" ], [ "win", "r" ], [ "ctrl", "shift", "esc" ]):
            result = asyncio.run(self.controller.press_hotkey(keys))
            self.assertIn("not allowlisted", result)
        self.controller.keyboard.press.assert_not_called()

    def test_common_hotkey_is_allowed_and_released(self):
        self.controller.active = True
        result = asyncio.run(self.controller.press_hotkey(["ctrl", "c"]))
        self.assertIn("pressed", result)
        self.assertEqual(self.controller.keyboard.press.call_count, 2)
        self.assertEqual(self.controller.keyboard.release.call_count, 2)

    def test_invalid_numeric_input_is_rejected_without_coercion(self):
        self.controller.active = True
        result = asyncio.run(self.controller.scroll_cursor("up", "999"))
        self.assertIn("integer", result)
        result = asyncio.run(self.controller.move_cursor("left", True))
        self.assertIn("integer", result)

    def test_non_string_key_is_rejected(self):
        self.controller.active = True
        result = asyncio.run(self.controller.press_key(None))
        self.assertIn("short string", result)

    def test_desktop_tool_requires_confirmation_before_activation(self):
        with patch.object(module, "desktop_control_enabled", return_value=True), \
             patch.object(module, "confirm_desktop_action", return_value=False), \
             patch.object(module, "with_temporary_activation", new_callable=AsyncMock) as run:
            result = asyncio.run(module.move_cursor_tool("right", 25))
        self.assertIn("cancelled", result.lower())
        run.assert_not_awaited()

    def test_wrapper_deactivates_after_action_exception(self):
        async def fail():
            raise RuntimeError("simulated tool failure")

        with patch.object(module, "desktop_control_enabled", return_value=True), \
             patch.object(module.controller, "activate", return_value=True), \
             patch.object(module.controller, "deactivate") as deactivate:
            with self.assertRaises(RuntimeError):
                asyncio.run(module.with_temporary_activation(fail))
        deactivate.assert_called_once()


if __name__ == "__main__":
    unittest.main()
