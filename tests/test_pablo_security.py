import os
import tempfile
import unittest
from unittest.mock import patch

from pablo_security import (
    desktop_control_enabled,
    destructive_file_actions_enabled,
    require_local_console,
    safe_to_open_file,
    user_content_directories,
)


class FakeConsoleContext:
    def is_fake_job(self):
        return True


class RemoteWorkerContext:
    def is_fake_job(self):
        return False


class LocalSecurityTests(unittest.TestCase):
    def test_desktop_control_is_disabled_by_default(self):
        with patch.dict(os.environ, {}, clear=True):
            self.assertFalse(desktop_control_enabled())

    def test_desktop_control_requires_explicit_opt_in(self):
        with patch.dict(os.environ, {"PABLO_ENABLE_DESKTOP_CONTROL": "true"}):
            self.assertTrue(desktop_control_enabled())

    def test_destructive_file_actions_are_disabled_by_default(self):
        with patch.dict(os.environ, {}, clear=True):
            self.assertFalse(destructive_file_actions_enabled())

    def test_destructive_file_actions_require_separate_opt_in(self):
        with patch.dict(os.environ, {"PABLO_ALLOW_DESTRUCTIVE_FILE_ACTIONS": "true"}):
            self.assertTrue(destructive_file_actions_enabled())

    def test_only_passive_document_and_media_extensions_are_allowed(self):
        self.assertTrue(safe_to_open_file("report.pdf"))
        self.assertTrue(safe_to_open_file("photo.jpg"))
        self.assertFalse(safe_to_open_file("payload.exe"))
        self.assertFalse(safe_to_open_file("script.py"))
        self.assertFalse(safe_to_open_file("installer.msi"))

    def test_user_content_directories_only_returns_standard_existing_folders(self):
        with tempfile.TemporaryDirectory() as home:
            os.mkdir(os.path.join(home, "Documents"))
            os.mkdir(os.path.join(home, "Downloads"))
            with patch("pablo_security.os.path.expanduser", return_value=home):
                self.assertEqual(
                    user_content_directories(),
                    [os.path.join(home, "Documents"), os.path.join(home, "Downloads")],
                )

    def test_local_console_context_is_allowed(self):
        require_local_console(FakeConsoleContext())

    def test_remote_worker_context_is_rejected(self):
        with self.assertRaises(RuntimeError):
            require_local_console(RemoteWorkerContext())

    def test_context_without_console_marker_is_rejected(self):
        with self.assertRaises(RuntimeError):
            require_local_console(object())


if __name__ == "__main__":
    unittest.main()
