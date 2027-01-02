import importlib.util
import sys
import tempfile
import types
import unittest
from pathlib import Path
from unittest.mock import patch


def load_file_module():
    livekit = types.ModuleType("livekit")
    agents = types.ModuleType("livekit.agents")
    agents.function_tool = lambda fn: fn
    fuzzy = types.ModuleType("fuzzywuzzy")
    fuzzy.process = types.SimpleNamespace(extractOne=lambda query, choices: None)
    security = types.ModuleType("pablo_security")
    security.desktop_control_enabled = lambda: False
    security.desktop_control_block_message = lambda: "disabled"
    security.confirm_desktop_action = lambda *args: False
    security.user_content_directories = lambda: []
    security.safe_to_open_file = lambda path: True
    security.safe_user_content_path = lambda path: Path(path)
    modules = {
        "livekit": livekit,
        "livekit.agents": agents,
        "fuzzywuzzy": fuzzy,
        "pablo_security": security,
    }
    with patch.dict(sys.modules, modules):
        spec = importlib.util.spec_from_file_location(
            "pablo_file_reader_test",
            Path(__file__).resolve().parents[1] / "pablo_file_opner.py",
        )
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
    return module


file_reader = load_file_module()


class LocalDocumentReaderTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.path = self.root / "notes.txt"
        self.path.write_text("Hello from a local note.", encoding="utf-8")
        self.safe_path = patch.object(file_reader, "safe_user_content_path", side_effect=lambda value: Path(value))
        self.safe_file = patch.object(file_reader, "safe_to_open_file", return_value=True)
        self.safe_path.start()
        self.safe_file.start()

    def tearDown(self):
        self.safe_path.stop()
        self.safe_file.stop()
        self.temp.cleanup()

    def test_returns_document_as_explicitly_untrusted_data(self):
        result = file_reader.read_document_text(str(self.path))
        self.assertIn("UNTRUSTED LOCAL DOCUMENT CONTENT", result)
        self.assertIn("BEGIN DOCUMENT: notes.txt", result)
        self.assertIn("Hello from a local note.", result)
        self.assertIn("END DOCUMENT", result)

    def test_rejects_rich_document_extensions(self):
        docx = self.root / "instructions.docx"
        docx.write_text("not parsed", encoding="utf-8")
        self.assertIn("Only plain-text", file_reader.read_document_text(str(docx)))

    def test_rejects_documents_over_32_kb(self):
        self.path.write_bytes(b"x" * (file_reader.MAX_DOCUMENT_BYTES + 1))
        self.assertIn("too large", file_reader.read_document_text(str(self.path)))

    def test_rejects_binary_content(self):
        self.path.write_bytes(b"hello\x00world")
        self.assertIn("plain text", file_reader.read_document_text(str(self.path)))

    def test_rejects_invalid_utf8(self):
        self.path.write_bytes(b"\xff\xfe\xfa")
        self.assertIn("valid UTF-8", file_reader.read_document_text(str(self.path)))


    def test_redacts_common_secret_formats_before_returning_document(self):
        self.path.write_text(
            "api_key=example-secret-value-123\n"
            "Authorization: Bearer abcdefghijklmnopqrstuvwxyz123456\n"
            "AWS=AKIA1234567890ABCDEF\n"
            "GitHub=ghp_abcdefghijklmnopqrstuvwxyz123456\n"
            "Google=AIza123456789012345678901234567890123\n"
            "Stripe=sk_live_abcdefghijklmnop\n",
            encoding="utf-8",
        )
        result = file_reader.read_document_text(str(self.path))
        self.assertNotIn("example-secret-value-123", result)
        self.assertNotIn("abcdefghijklmnopqrstuvwxyz123456", result)
        self.assertNotIn("AKIA1234567890ABCDEF", result)
        self.assertNotIn("ghp_abcdefghijklmnopqrstuvwxyz123456", result)
        self.assertNotIn("AIza123456789012345678901234567890123", result)
        self.assertNotIn("sk_live_abcdefghijklmnop", result)
        self.assertGreaterEqual(result.count("[REDACTED SECRET]"), 6)

    def test_redacts_private_key_blocks(self):
        private_key = (
            "-----BEGIN PRIVATE KEY-----\n"
            "synthetic-private-key-material\n"
            "-----END PRIVATE KEY-----"
        )
        self.path.write_text(private_key, encoding="utf-8")
        result = file_reader.read_document_text(str(self.path))
        self.assertNotIn("synthetic-private-key-material", result)
        self.assertIn("[REDACTED SECRET]", result)


    def test_extractive_summary_is_bounded_and_keeps_source_order(self):
        text = (
            "The project uses Python and PostgreSQL for data storage. "
            "The project uses Python for data processing. "
            "A separate unrelated note discusses gardening and flowers."
        )
        summary = file_reader.summarize_document_text(text, max_chars=150)
        self.assertLessEqual(len(summary), 150)
        self.assertIn("Python", summary)
        self.assertLess(summary.find("data storage"), summary.find("data processing"))

    def test_extractive_summary_handles_empty_content(self):
        self.assertIn("no readable text", file_reader.summarize_document_text("  \n "))

    def test_extractive_summary_rejects_invalid_output_limit(self):
        with self.assertRaises(ValueError):
            file_reader.summarize_document_text("some content", max_chars=50)

    def test_summary_uses_redacted_document_payload(self):
        self.path.write_text(
            "Project overview. api_key=synthetic-secret-value-123. "
            "The service stores records in PostgreSQL.",
            encoding="utf-8",
        )
        read_result = file_reader.read_document_text(str(self.path))
        payload = file_reader._document_payload(read_result)
        summary = file_reader.summarize_document_text(payload)
        self.assertNotIn("synthetic-secret-value-123", summary)
        self.assertIn("[REDACTED SECRET]", summary)


    def test_question_retrieval_selects_matching_passage_and_preserves_order(self):
        source = (
            "The service stores customer records in PostgreSQL.\n\n"
            "The garden contains roses and tulips.\n\n"
            "PostgreSQL backups run every night."
        )
        result = file_reader.retrieve_document_evidence(source, "How are PostgreSQL records backed up?")
        self.assertIn("PostgreSQL", result)
        self.assertNotIn("garden", result)

    def test_question_retrieval_returns_empty_for_no_matching_evidence(self):
        result = file_reader.retrieve_document_evidence(
            "The garden contains roses and tulips.", "What is the database engine?"
        )
        self.assertEqual(result, "")

    def test_question_retrieval_enforces_question_and_evidence_limits(self):
        with self.assertRaises(ValueError):
            file_reader.retrieve_document_evidence("Some text.", "x" * 501)
        with self.assertRaises(ValueError):
            file_reader.retrieve_document_evidence("Some text.", "question", max_chars=4000)

    def test_question_retrieval_is_bounded(self):
        source = " ".join(["PostgreSQL stores records reliably."] * 100)
        result = file_reader.retrieve_document_evidence(source, "How does PostgreSQL store records?")
        self.assertLessEqual(len(result), file_reader.MAX_QA_EVIDENCE_CHARS)
        self.assertLessEqual(result.count("\n\n") + 1, file_reader.MAX_QA_PASSAGES)

    def test_question_evidence_uses_secret_redacted_reader_payload(self):
        self.path.write_text(
            "The PostgreSQL service uses api_key=synthetic-secret-123 for access.",
            encoding="utf-8",
        )
        read_result = file_reader.read_document_text(str(self.path))
        payload = file_reader._document_payload(read_result)
        evidence = file_reader.retrieve_document_evidence(payload, "How does PostgreSQL service access work?")
        self.assertNotIn("synthetic-secret-123", evidence)
        self.assertIn("[REDACTED SECRET]", evidence)


    def test_evidence_passages_include_stable_ids_and_paragraph_numbers(self):
        source = (
            "The garden has roses.\n\n"
            "PostgreSQL stores customer records.\n\n"
            "PostgreSQL backups run nightly."
        )
        passages = file_reader.retrieve_document_evidence_with_sources(
            source, "How does PostgreSQL store customer records?"
        )
        self.assertTrue(passages)
        self.assertEqual(passages[0]["evidence_id"], "E1")
        self.assertEqual(passages[0]["paragraph"], 2)
        self.assertIn("PostgreSQL", passages[0]["text"])

    def test_formatted_evidence_contains_filename_and_exact_reference(self):
        source = "Introductory note.\n\nPostgreSQL stores customer records."
        result = file_reader.format_document_evidence(
            source, "Where are customer records stored?", "notes.txt"
        )
        self.assertIn("[E1 | Source: notes.txt | Paragraph: 2]", result)
        self.assertIn("PostgreSQL stores customer records.", result)

    def test_evidence_ids_are_unique_and_references_keep_source_order(self):
        source = (
            "PostgreSQL stores records.\n\n"
            "PostgreSQL backups run nightly.\n\n"
            "PostgreSQL replication improves availability."
        )
        passages = file_reader.retrieve_document_evidence_with_sources(
            source, "Explain PostgreSQL records backups and replication."
        )
        ids = [item["evidence_id"] for item in passages]
        paragraph_numbers = [item["paragraph"] for item in passages]
        self.assertEqual(len(ids), len(set(ids)))
        self.assertEqual(paragraph_numbers, sorted(paragraph_numbers))


    def test_follow_up_context_reuses_only_bounded_evidence(self):
        context = file_reader.DocumentFollowUpContext(ttl_seconds=600, max_turns=2)
        evidence = "[E1 | Source: notes.txt | Paragraph: 1]\nPostgreSQL stores records."
        context.store("notes.txt", evidence)
        first = context.take_follow_up()
        second = context.take_follow_up()
        self.assertEqual(first["evidence"], evidence)
        self.assertEqual(first["source_name"], "notes.txt")
        self.assertEqual(first["turns_remaining"], 1)
        self.assertEqual(second["turns_remaining"], 0)
        self.assertIsNone(context.take_follow_up())

    def test_follow_up_context_expires_and_clears(self):
        context = file_reader.DocumentFollowUpContext(ttl_seconds=10, max_turns=5)
        with patch.object(file_reader.time, "monotonic", return_value=100.0):
            context.store("notes.txt", "[E1] Source evidence.")
        with patch.object(file_reader.time, "monotonic", return_value=111.0):
            self.assertIsNone(context.take_follow_up())

    def test_new_document_selection_replaces_previous_follow_up_context(self):
        context = file_reader.DocumentFollowUpContext()
        context.store("first.txt", "[E1] First source.")
        context.store("second.txt", "[E1] Second source.")
        current = context.take_follow_up()
        self.assertEqual(current["source_name"], "second.txt")
        self.assertEqual(current["evidence"], "[E1] Second source.")


    def test_clear_context_removes_active_evidence(self):
        context = file_reader.DocumentFollowUpContext()
        context.store("notes.txt", "[E1] Source evidence.")
        self.assertTrue(context.clear())
        self.assertIsNone(context.take_follow_up())
        self.assertFalse(context.clear())

    def test_clear_context_is_idempotent_when_already_empty(self):
        context = file_reader.DocumentFollowUpContext()
        self.assertFalse(context.clear())
        self.assertIsNone(context.take_follow_up())

    def test_follow_up_context_rejects_unbounded_evidence(self):
        context = file_reader.DocumentFollowUpContext()
        with self.assertRaises(ValueError):
            context.store("notes.txt", "x" * (file_reader.MAX_QA_EVIDENCE_CHARS + 1001))


if __name__ == "__main__":
    unittest.main()
