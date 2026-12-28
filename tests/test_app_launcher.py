import os
import tempfile
import unittest
from pablo_app_launcher import APP_MAPPINGS, resolve_app_command


class AppLauncherTests(unittest.TestCase):
    def test_unknown_application_is_not_resolved(self):
        self.assertIsNone(resolve_app_command("powershell"))

    def test_approved_application_resolves_from_path(self):
        calls = []

        def fake_which(candidate):
            calls.append(candidate)
            return r"C:\\Apps\\chrome.exe" if candidate == "chrome.exe" else None

        self.assertEqual(resolve_app_command("Chrome", which=fake_which), r"C:\\Apps\\chrome.exe")
        self.assertEqual(calls[0], "chrome.exe")

    def test_standard_user_install_path_is_expanded(self):
        with tempfile.TemporaryDirectory() as local_app_data:
            app_dir = os.path.join(local_app_data, "Postman")
            os.makedirs(app_dir)
            executable = os.path.join(app_dir, "Postman.exe")
            with open(executable, "w", encoding="utf-8") as handle:
                handle.write("test")
            result = resolve_app_command(
                "postman",
                which=lambda _candidate: None,
                environ={"LOCALAPPDATA": local_app_data},
            )
            self.assertEqual(result, executable)

    def test_application_names_are_allowlisted(self):
        self.assertIn("notepad", APP_MAPPINGS)
        self.assertIn("vs code", APP_MAPPINGS)
        self.assertNotIn("powershell", APP_MAPPINGS)

    def test_mappings_do_not_contain_another_users_profile_path(self):
        all_candidates = [candidate for values in APP_MAPPINGS.values() for candidate in values]
        self.assertFalse(any(r"\\Users\\" in candidate for candidate in all_candidates))


if __name__ == "__main__":
    unittest.main()
