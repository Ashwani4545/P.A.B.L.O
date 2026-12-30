import sys
import threading
import types
import unittest
from collections import deque
from unittest.mock import Mock, patch

import pablo_security
from pablo_security import confirm_desktop_action


class DesktopActionAuthorizationTests(unittest.TestCase):
    def setUp(self):
        pablo_security._confirmation_times.clear()

    def _fake_tkinter(self, approved):
        root = Mock()
        messagebox = types.SimpleNamespace(
            NO=False,
            askyesno=Mock(return_value=approved),
        )
        module = types.SimpleNamespace(Tk=Mock(return_value=root), messagebox=messagebox)
        return module, root, messagebox

    def test_non_windows_platform_fails_closed(self):
        with patch("pablo_security.os.name", "posix"):
            self.assertFalse(confirm_desktop_action("launch an application", "notepad"))

    def test_windows_dialog_shows_action_and_details(self):
        module, root, messagebox = self._fake_tkinter(True)
        with patch("pablo_security.os.name", "nt"), \
             patch("pablo_security.time.monotonic", return_value=100.0), \
             patch.dict(sys.modules, {"tkinter": module}):
            approved = confirm_desktop_action("type text", "hello world")
        self.assertTrue(approved)
        args, kwargs = messagebox.askyesno.call_args
        self.assertIn("type text", args[1])
        self.assertIn("hello world", args[1])
        self.assertIn("Search results", args[1])
        self.assertIn("this request only", args[1])
        self.assertEqual(kwargs["default"], False)
        root.destroy.assert_called_once()

    def test_declining_dialog_cancels_action(self):
        module, root, _ = self._fake_tkinter(False)
        with patch("pablo_security.os.name", "nt"), \
             patch("pablo_security.time.monotonic", return_value=100.0), \
             patch.dict(sys.modules, {"tkinter": module}):
            self.assertFalse(confirm_desktop_action("click", "left"))
        root.destroy.assert_called_once()

    def test_dialog_error_fails_closed(self):
        root = Mock()
        root.attributes.side_effect = RuntimeError("display unavailable")
        module = types.SimpleNamespace(Tk=Mock(return_value=root))
        with patch("pablo_security.os.name", "nt"), \
             patch("pablo_security.time.monotonic", return_value=100.0), \
             patch.dict(sys.modules, {"tkinter": module}):
            self.assertFalse(confirm_desktop_action("launch", "browser"))
        root.destroy.assert_called_once()

    def test_repeated_prompt_inside_cooldown_is_rejected(self):
        module, _, messagebox = self._fake_tkinter(True)
        with patch("pablo_security.os.name", "nt"), \
             patch("pablo_security.time.monotonic", return_value=100.0), \
             patch.dict(sys.modules, {"tkinter": module}):
            self.assertTrue(confirm_desktop_action("click", "left"))
            self.assertFalse(confirm_desktop_action("click", "left"))
        messagebox.askyesno.assert_called_once()

    def test_prompt_burst_is_limited_to_four_per_minute(self):
        module, _, messagebox = self._fake_tkinter(True)
        times = iter([100.0, 102.0, 104.0, 106.0, 108.0])
        with patch("pablo_security.os.name", "nt"), \
             patch("pablo_security.time.monotonic", side_effect=lambda: next(times)), \
             patch.dict(sys.modules, {"tkinter": module}):
            results = [
                confirm_desktop_action("click", str(index))
                for index in range(5)
            ]
        self.assertEqual(results, [True, True, True, True, False])
        self.assertEqual(messagebox.askyesno.call_count, 4)

    def test_concurrent_confirmation_is_rejected_instead_of_queued(self):
        module, _, messagebox = self._fake_tkinter(True)
        self.assertTrue(pablo_security._confirmation_lock.acquire(blocking=False))
        try:
            with patch("pablo_security.os.name", "nt"), \
                 patch.dict(sys.modules, {"tkinter": module}):
                self.assertFalse(confirm_desktop_action("click", "left"))
        finally:
            pablo_security._confirmation_lock.release()
        messagebox.askyesno.assert_not_called()


if __name__ == "__main__":
    unittest.main()
