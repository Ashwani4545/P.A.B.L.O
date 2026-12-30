import unittest

from pablo_prompts import behavior_prompts, Reply_prompts


class VoiceCommandSafetyTests(unittest.TestCase):
    def test_desktop_action_requires_readback_before_tool_call(self):
        self.assertIn("action और उसके सभी महत्वपूर्ण parameters", behavior_prompts)
        self.assertIn("अलग से पूछें", behavior_prompts)
        self.assertIn("नया, स्पष्ट affirmative response", behavior_prompts)

    def test_ambiguous_or_background_speech_is_not_authorization(self):
        for phrase in (
            "background conversation",
            "overlapping speech",
            "अस्पष्ट transcription",
            "audio/video clip",
            "ambient sound",
        ):
            self.assertIn(phrase, behavior_prompts)

    def test_readback_does_not_replace_local_windows_confirmation(self):
        self.assertIn("local Windows confirmation dialog", behavior_prompts)
        self.assertIn("Cancel", behavior_prompts)

    def test_reply_prompt_preserves_local_confirmation_requirement(self):
        self.assertIn("local Windows confirmation", Reply_prompts)


if __name__ == "__main__":
    unittest.main()
