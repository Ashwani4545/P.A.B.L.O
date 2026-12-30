import asyncio
import os
import time
from datetime import datetime
from typing import List

import pyautogui
from pynput.keyboard import Key, Controller as KeyboardController
from pynput.mouse import Button, Controller as MouseController
from livekit.agents import function_tool

from pablo_security import desktop_control_enabled, desktop_control_block_message, confirm_desktop_action


class SafeController:
    """Short-lived, opt-in gate for local keyboard and mouse operations."""

    def __init__(self):
        self.active = False
        self.activation_deadline = 0.0
        self.keyboard = KeyboardController()
        self.mouse = MouseController()
        self.valid_keys = set("abcdefghijklmnopqrstuvwxyz1234567890")
        # Explicitly allow common, non-destructive shortcuts only.
        self.allowed_hotkeys = {
            ("ctrl", "a"), ("ctrl", "c"), ("ctrl", "v"), ("ctrl", "x"),
            ("ctrl", "s"), ("ctrl", "z"), ("ctrl", "y"),
            ("ctrl", "shift", "s"), ("alt", "tab"),
            ("win", "d"), ("win", "e"),
        }
        self.special_keys = {
            "enter": Key.enter, "space": Key.space, "tab": Key.tab,
            "shift": Key.shift, "ctrl": Key.ctrl, "alt": Key.alt,
            "esc": Key.esc, "backspace": Key.backspace, "delete": Key.delete,
            "up": Key.up, "down": Key.down, "left": Key.left, "right": Key.right,
            "caps_lock": Key.caps_lock, "cmd": Key.cmd, "win": Key.cmd,
            "home": Key.home, "end": Key.end, "page_up": Key.page_up,
            "page_down": Key.page_down,
        }

    def resolve_key(self, key):
        return self.special_keys.get(key.lower(), key)

    def log(self, action: str):
        # Never pass user-entered text or credentials to this method.
        # Logging must not leave desktop control active if the log is unavailable.
        try:
            with open("control_log.txt", "a", encoding="utf-8") as log_file:
                log_file.write(f"{datetime.now().isoformat()}: {action}\n")
        except OSError:
            pass

    def activate(self) -> bool:
        if not desktop_control_enabled():
            self.deactivate()
            return False

        try:
            timeout = float(os.getenv("PABLO_CONTROL_TIMEOUT_SECONDS", "15"))
        except (TypeError, ValueError):
            timeout = 15.0
        if not (timeout > 0):
            timeout = 15.0
        timeout = min(timeout, 60.0)

        self.active = True
        self.activation_deadline = time.monotonic() + timeout
        self.log("Temporary desktop-control window opened.")
        return True

    def deactivate(self):
        was_active = self.active
        # Clear state before logging so an I/O failure cannot preserve activation.
        self.active = False
        self.activation_deadline = 0.0
        if was_active:
            self.log("Temporary desktop-control window closed.")

    def is_active(self) -> bool:
        if not self.active:
            return False
        if time.monotonic() >= self.activation_deadline or not desktop_control_enabled():
            self.deactivate()
            return False
        return True

    def press_and_release(self, key):
        """Release a key even if pressing or subsequent work raises."""
        try:
            self.keyboard.press(key)
        finally:
            self.keyboard.release(key)

    async def move_cursor(self, direction: str, distance: int = 100):
        if not self.is_active():
            return "Desktop controller is inactive."
        if not isinstance(direction, str) or direction not in {"left", "right", "up", "down"}:
            return "Invalid cursor direction."
        if isinstance(distance, bool) or not isinstance(distance, int) or not 1 <= distance <= 500:
            return "Cursor distance must be an integer from 1 to 500."
        x, y = self.mouse.position
        width, height = pyautogui.size()
        x = max(0, min(width - 1, x + (distance if direction == "right" else -distance if direction == "left" else 0)))
        y = max(0, min(height - 1, y + (distance if direction == "down" else -distance if direction == "up" else 0)))
        self.mouse.position = (x, y)
        self.log(f"Mouse moved {direction} by {distance}px.")
        return f"Moved mouse {direction}."

    async def mouse_click(self, button: str = "left"):
        if not self.is_active():
            return "Desktop controller is inactive."
        if not isinstance(button, str):
            return "Invalid mouse button."
        buttons = {"left": Button.left, "right": Button.right}
        if button == "double":
            self.mouse.click(Button.left, 2)
        elif button in buttons:
            self.mouse.click(buttons[button], 1)
        else:
            return "Invalid mouse button."
        self.log(f"Mouse click: {button}.")
        return f"{button.capitalize()} click completed."

    async def scroll_cursor(self, direction: str, amount: int = 10):
        if not self.is_active():
            return "Desktop controller is inactive."
        if not isinstance(direction, str) or direction not in {"up", "down"}:
            return "Invalid scroll direction."
        if isinstance(amount, bool) or not isinstance(amount, int) or not 1 <= amount <= 20:
            return "Scroll amount must be an integer from 1 to 20."
        self.mouse.scroll(0, amount if direction == "up" else -amount)
        self.log(f"Mouse scrolled {direction}.")
        return f"Scrolled {direction}."

    async def type_text(self, text: str):
        if not self.is_active():
            return "Desktop controller is inactive."
        if not isinstance(text, str):
            return "Text must be a string."
        if len(text) > 2000:
            return "Text is too long; maximum is 2000 characters."
        typed = 0
        for char in text:
            if not self.is_active():
                break
            if char.isprintable():
                try:
                    self.press_and_release(char)
                    typed += 1
                except Exception:
                    continue
                await asyncio.sleep(0.03)
        # Record only the length, never the actual text.
        self.log(f"Text entry attempted ({typed} characters); content omitted.")
        return f"Typed {typed} characters."

    async def press_key(self, key: str):
        if not self.is_active():
            return "Desktop controller is inactive."
        if not isinstance(key, str) or len(key) > 20:
            return "Key must be a short string."
        if key.lower() not in self.special_keys and key.lower() not in self.valid_keys:
            return f"Invalid key: {key}"
        resolved = self.resolve_key(key)
        try:
            self.press_and_release(resolved)
        except Exception:
            return f"Failed to press key: {key}"
        self.log(f"Pressed key: {key}.")
        return f"Key '{key}' pressed."

    async def press_hotkey(self, keys: List[str]):
        if not self.is_active():
            return "Desktop controller is inactive."
        if not isinstance(keys, (list, tuple)) or not 1 <= len(keys) <= 3:
            return "Hotkey must contain between 1 and 3 keys."
        if any(not isinstance(key, str) or len(key) > 20 for key in keys):
            return "Hotkey keys must be short strings."
        normalized = tuple(key.lower() for key in keys)
        if len(set(normalized)) != len(normalized):
            return "Duplicate keys are not allowed in a hotkey."
        if any(key not in self.special_keys and key not in self.valid_keys for key in normalized):
            return "Hotkey contains an unsupported key."
        if normalized not in self.allowed_hotkeys:
            return "This hotkey is not allowlisted for safety."
        resolved = [self.resolve_key(key) for key in normalized]
        pressed = []
        try:
            for key in resolved:
                self.keyboard.press(key)
                pressed.append(key)
        finally:
            for key in reversed(pressed):
                try:
                    self.keyboard.release(key)
                except Exception:
                    pass
        self.log(f"Hotkey pressed: {' + '.join(normalized)}.")
        return f"Hotkey {' + '.join(normalized)} pressed."

    async def control_volume(self, action: str):
        if not self.is_active():
            return "Desktop controller is inactive."
        volume_keys = {"up": "volumeup", "down": "volumedown", "mute": "volumemute"}
        if not isinstance(action, str) or action not in volume_keys:
            return "Invalid volume action."
        pyautogui.press(volume_keys[action])
        self.log(f"Volume action: {action}.")
        return f"Volume {action}."

    async def swipe_gesture(self, direction: str):
        if not self.is_active():
            return "Desktop controller is inactive."
        if not isinstance(direction, str) or direction not in {"up", "down", "left", "right"}:
            return "Invalid swipe direction."
        width, height = pyautogui.size()
        x, y = width // 2, height // 2
        starts_ends = {
            "up": ((x, y + 150), (x, y - 150)),
            "down": ((x, y - 150), (x, y + 150)),
            "left": ((x + 150, y), (x - 150, y)),
            "right": ((x - 150, y), (x + 150, y)),
        }
        start, end = starts_ends[direction]
        pyautogui.moveTo(*start)
        pyautogui.dragTo(*end, duration=0.4)
        self.log(f"Swipe gesture: {direction}.")
        return f"Swipe {direction} completed."


controller = SafeController()
_activation_lock = asyncio.Lock()


async def with_temporary_activation(fn, *args, **kwargs):
    """Serialize desktop actions and always close the activation window."""
    if not desktop_control_enabled():
        return desktop_control_block_message()

    async with _activation_lock:
        if not controller.activate():
            return desktop_control_block_message()
        try:
            return await fn(*args, **kwargs)
        finally:
            controller.deactivate()


@function_tool
async def move_cursor_tool(direction: str, distance: int = 100):
    if not desktop_control_enabled():
        return desktop_control_block_message()
    if not confirm_desktop_action("move the mouse cursor", f"Direction: {direction}; distance: {distance}px"):
        return "Desktop action cancelled; local confirmation was not approved."
    return await with_temporary_activation(controller.move_cursor, direction, distance)


@function_tool
async def mouse_click_tool(button: str = "left"):
    if not desktop_control_enabled():
        return desktop_control_block_message()
    if not confirm_desktop_action("click the mouse", f"Button: {button}"):
        return "Desktop action cancelled; local confirmation was not approved."
    return await with_temporary_activation(controller.mouse_click, button)


@function_tool
async def scroll_cursor_tool(direction: str, amount: int = 10):
    if not desktop_control_enabled():
        return desktop_control_block_message()
    if not confirm_desktop_action("scroll the active page or window", f"Direction: {direction}; amount: {amount}"):
        return "Desktop action cancelled; local confirmation was not approved."
    return await with_temporary_activation(controller.scroll_cursor, direction, amount)


@function_tool
async def type_text_tool(text: str):
    if not desktop_control_enabled():
        return desktop_control_block_message()
    if not isinstance(text, str) or len(text) > 2000:
        return "Text must be a string of at most 2000 characters."
    if not confirm_desktop_action("type text into the currently focused application", text):
        return "Desktop action cancelled; local confirmation was not approved."
    return await with_temporary_activation(controller.type_text, text)


@function_tool
async def press_key_tool(key: str):
    if not desktop_control_enabled():
        return desktop_control_block_message()
    if not confirm_desktop_action("press a keyboard key", f"Key: {key}"):
        return "Desktop action cancelled; local confirmation was not approved."
    return await with_temporary_activation(controller.press_key, key)


@function_tool
async def press_hotkey_tool(keys: List[str]):
    if not desktop_control_enabled():
        return desktop_control_block_message()
    if not confirm_desktop_action("press a keyboard shortcut", f"Keys: {keys}"):
        return "Desktop action cancelled; local confirmation was not approved."
    return await with_temporary_activation(controller.press_hotkey, keys)


@function_tool
async def control_volume_tool(action: str):
    if not desktop_control_enabled():
        return desktop_control_block_message()
    if not confirm_desktop_action("change system volume", f"Action: {action}"):
        return "Desktop action cancelled; local confirmation was not approved."
    return await with_temporary_activation(controller.control_volume, action)


@function_tool
async def swipe_gesture_tool(direction: str):
    if not desktop_control_enabled():
        return desktop_control_block_message()
    if not confirm_desktop_action("perform a swipe gesture", f"Direction: {direction}"):
        return "Desktop action cancelled; local confirmation was not approved."
    return await with_temporary_activation(controller.swipe_gesture, direction)
