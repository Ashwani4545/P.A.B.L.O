import os
import tempfile
import unittest
from pathlib import Path

from pablo_app_launcher import APP_MAPPINGS, resolve_app_command


class AppLauncherTests(unittest.TestCase):
    def test_unknown_application_is_not_resolved(self):
        self.assertIsNone(resolve_app_command("powershell"))

    def test_shell_command_prompt_is_not_allowlisted(self):
        self.assertNotIn("command prompt", APP_MAPPINGS)
        self.assertIsNone(resolve_app_command("command prompt"))

    def test_path_resolution_requires_matching_executable_name(self):
        with tempfile.TemporaryDirectory() as folder:
            executable = Path(folder) / "chrome.exe"
            executable.write_text("placeholder")
            result = resolve_app_command(
                "chrome",
                which=lambda candidate: str(executable) if candidate == "chrome.exe" else None,
                environ={},
            )
            if os.name == "nt":
                self.assertIsNone(result)  # Arbitrary PATH directories are not trusted.
            else:
                self.assertIsNone(result)  # Non-executable placeholder is rejected.

    def test_path_resolution_rejects_name_mismatch(self):
        with tempfile.TemporaryDirectory() as folder:
            wrong = Path(folder) / "evil.exe"
            wrong.write_text("placeholder")
            self.assertIsNone(resolve_app_command(
                "chrome", which=lambda _candidate: str(wrong), environ={}
            ))

    def test_standard_user_install_path_is_expanded(self):
        with tempfile.TemporaryDirectory() as local_app_data:
            app_dir = Path(local_app_data) / "Postman"
            app_dir.mkdir()
            executable = app_dir / "Postman.exe"
            executable.write_text("placeholder")
            executable.chmod(0o755)
            result = resolve_app_command(
                "postman",
                which=lambda _candidate: None,
                environ={"LOCALAPPDATA": local_app_data},
            )
            self.assertEqual(result, str(executable.resolve()))

    def test_application_names_are_allowlisted(self):
        self.assertIn("notepad", APP_MAPPINGS)
        self.assertIn("vs code", APP_MAPPINGS)
        self.assertNotIn("powershell", APP_MAPPINGS)

    def test_mappings_do_not_contain_another_users_profile_path(self):
        all_candidates = [candidate for values in APP_MAPPINGS.values() for candidate in values]
        self.assertFalse(any(r"\\Users\\" in candidate for candidate in all_candidates))


if __name__ == "__main__":
    unittest.main()
