import ast
from pathlib import Path
import unittest


ROOT = Path(__file__).resolve().parents[1]


class VoiceInputSafetyTests(unittest.TestCase):
    def test_preconnect_audio_buffering_is_disabled(self):
        source = (ROOT / "agent.py").read_text(encoding="utf-8")
        tree = ast.parse(source)
        room_options = [
            node for node in ast.walk(tree)
            if isinstance(node, ast.Call)
            and isinstance(node.func, ast.Name)
            and node.func.id == "RoomInputOptions"
        ]
        self.assertEqual(len(room_options), 1)
        kwargs = {item.arg: item.value for item in room_options[0].keywords}
        self.assertIn("pre_connect_audio", kwargs)
        self.assertIsInstance(kwargs["pre_connect_audio"], ast.Constant)
        self.assertIs(kwargs["pre_connect_audio"].value, False)

    def test_prompt_requires_separate_turn_for_voice_approval(self):
        source = (ROOT / "pablo_prompts.py").read_text(encoding="utf-8")
        self.assertIn("अगले अलग turn", source)
        self.assertIn("speaker identity", source)
        self.assertIn("TV, video, music, speakerphone", source)

    def test_prompt_rejects_uncertain_speaker_or_transcription(self):
        source = (ROOT / "pablo_prompts.py").read_text(encoding="utf-8")
        self.assertIn("आवाज़ user की है", source)
        self.assertIn("action न करें", source)


if __name__ == "__main__":
    unittest.main()
