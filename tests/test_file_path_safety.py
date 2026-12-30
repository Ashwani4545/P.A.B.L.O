import tempfile
import unittest
from pathlib import Path

from pablo_security import safe_to_open_file, safe_user_content_path


class SafeUserContentPathTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name) / "Documents"
        self.root.mkdir()
        self.outside = Path(self.temp.name) / "private"
        self.outside.mkdir()

    def tearDown(self):
        self.temp.cleanup()

    def test_accepts_existing_file_inside_approved_root(self):
        target = self.root / "notes.PDF"
        target.write_text("safe")
        self.assertEqual(safe_user_content_path(str(target), [str(self.root)]), target.resolve())
        self.assertTrue(safe_to_open_file(str(target), [str(self.root)]))

    def test_rejects_path_traversal_outside_root(self):
        target = self.outside / "secret.pdf"
        target.write_text("private")
        traversal = self.root / ".." / "private" / "secret.pdf"
        self.assertIsNone(safe_user_content_path(str(traversal), [str(self.root)]))
        self.assertFalse(safe_to_open_file(str(traversal), [str(self.root)]))

    def test_rejects_unsupported_extension(self):
        target = self.root / "payload.PY"
        target.write_text("print('no')")
        self.assertFalse(safe_to_open_file(str(target), [str(self.root)]))

    def test_allows_nonexistent_destination_only_inside_root(self):
        destination = self.root / "new-folder"
        self.assertEqual(
            safe_user_content_path(str(destination), [str(self.root)], must_exist=False),
            destination.resolve(),
        )
        self.assertIsNone(
            safe_user_content_path(str(self.outside / "new-folder"), [str(self.root)], must_exist=False)
        )

    def test_rejects_symlinked_parent_inside_approved_root(self):
        linked_dir = self.root / "linked-folder"
        try:
            linked_dir.symlink_to(self.outside, target_is_directory=True)
        except (OSError, NotImplementedError):
            self.skipTest("Symlink creation is unavailable on this system.")
        target = linked_dir / "secret.pdf"
        (self.outside / "secret.pdf").write_text("private")
        self.assertIsNone(safe_user_content_path(str(target), [str(self.root)]))
        self.assertFalse(safe_to_open_file(str(target), [str(self.root)]))

    def test_rejects_symlink_destination_for_nonexistent_path(self):
        link = self.root / "linked-destination"
        try:
            link.symlink_to(self.outside, target_is_directory=True)
        except (OSError, NotImplementedError):
            self.skipTest("Symlink creation is unavailable on this system.")
        destination = link / "new-folder"
        self.assertIsNone(
            safe_user_content_path(str(destination), [str(self.root)], must_exist=False)
        )

    def test_rejects_symlink_escape_when_supported(self):
        link = self.root / "linked-secret.pdf"
        target = self.outside / "secret.pdf"
        target.write_text("private")
        try:
            link.symlink_to(target)
        except (OSError, NotImplementedError):
            self.skipTest("Symlink creation is unavailable on this system.")
        self.assertIsNone(safe_user_content_path(str(link), [str(self.root)]))
        self.assertFalse(safe_to_open_file(str(link), [str(self.root)]))


if __name__ == "__main__":
    unittest.main()
