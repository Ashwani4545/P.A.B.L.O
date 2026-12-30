import sys
import types
import unittest
from unittest.mock import Mock, patch

from pablo_security import confirm_desktop_action


class DesktopActionAuthorizationTests(unittest.TestCase):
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
        with patch("pablo_security.os.name", "nt"), patch.dict(sys.modules, {"tkinter": module}):
            approved = confirm_desktop_action("type text", "hello world")
        self.assertTrue(approved)
        args, kwargs = messagebox.askyesno.call_args
        self.assertIn("type text", args[1])
        self.assertIn("hello world", args[1])
        self.assertIn("Search results", args[1])
        self.assertEqual(kwargs["default"], False)
        root.destroy.assert_called_once()

    def test_declining_dialog_cancels_action(self):
        module, root, _ = self._fake_tkinter(False)
        with patch("pablo_security.os.name", "nt"), patch.dict(sys.modules, {"tkinter": module}):
            self.assertFalse(confirm_desktop_action("click", "left"))
        root.destroy.assert_called_once()

    def test_dialog_error_fails_closed(self):
        root = Mock()
        root.attributes.side_effect = RuntimeError("display unavailable")
        module = types.SimpleNamespace(Tk=Mock(return_value=root))
        with patch("pablo_security.os.name", "nt"), patch.dict(sys.modules, {"tkinter": module}):
            self.assertFalse(confirm_desktop_action("launch", "browser"))
        root.destroy.assert_called_once()


if __name__ == "__main__":
    unittest.main()
