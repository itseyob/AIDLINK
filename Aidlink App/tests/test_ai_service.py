"""Tests for the AidLink AI service fallback and chat interface contract."""
import unittest
from unittest.mock import patch

import ai_service


class AIServiceTests(unittest.TestCase):
    def test_chat_fallback_is_clear_and_role_aware(self):
        with patch.object(ai_service, "_client_or_none", return_value=None):
            result = ai_service.chat_reply("How do I offer help?", role="donor")
        self.assertTrue(result["_demo"])
        self.assertIn("donor", result["reply"].lower())

    def test_chat_fallback_supports_amharic(self):
        with patch.object(ai_service, "_client_or_none", return_value=None):
            result = ai_service.chat_reply("እንዴት ልርዳ?", role="donor", language="Amharic")
        self.assertTrue(result["_demo"])
        self.assertIn("AidLink", result["reply"])

    def test_chat_rejects_empty_message(self):
        with self.assertRaises(ValueError):
            ai_service.chat_reply("   ")

    def test_chat_rejects_oversized_message(self):
        with self.assertRaises(ValueError):
            ai_service.chat_reply("x" * 3001)

    def test_analysis_fallback_preserves_amharic(self):
        with patch.object(ai_service, "_client_or_none", return_value=None):
            result = ai_service.analyze_request("User", "Food", "Addis", "Need food", "Amharic")
        self.assertTrue(result["_demo"])
        self.assertIn("ጠያቂው", result["summary"])


if __name__ == "__main__":
    unittest.main()
