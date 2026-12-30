import sys
import types
import unittest
from unittest.mock import Mock, patch

from pablo_security import confirm_destructive_action


class DestructiveConfirmationTests(unittest.TestCase):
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
            self.assertFalse(confirm_destructive_action("delete this item", "/safe/file.txt"))

    def test_windows_yes_dialog_allows_confirmation(self):
        module, root, messagebox = self._fake_tkinter(True)
        with patch("pablo_security.os.name", "nt"), patch.dict(sys.modules, {"tkinter": module}):
            self.assertTrue(confirm_destructive_action("delete this item", r"C:\Users\Test\Documents\notes.txt"))
        messagebox.askyesno.assert_called_once()
        args, kwargs = messagebox.askyesno.call_args
        self.assertIn("delete this item", args[1])
        self.assertIn("notes.txt", args[1])
        self.assertEqual(kwargs["default"], False)
        root.destroy.assert_called_once()

    def test_windows_no_dialog_cancels_operation(self):
        module, root, messagebox = self._fake_tkinter(False)
        with patch("pablo_security.os.name", "nt"), patch.dict(sys.modules, {"tkinter": module}):
            self.assertFalse(confirm_destructive_action("rename this item", "old -> new"))
        root.destroy.assert_called_once()

    def test_dialog_failure_fails_closed(self):
        root = Mock()
        root.attributes.side_effect = RuntimeError("display unavailable")
        module = types.SimpleNamespace(Tk=Mock(return_value=root))
        with patch("pablo_security.os.name", "nt"), patch.dict(sys.modules, {"tkinter": module}):
            self.assertFalse(confirm_destructive_action("delete this item", "file.txt"))
        root.destroy.assert_called_once()


if __name__ == "__main__":
    unittest.main()
