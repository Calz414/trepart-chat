import os
import unittest
from unittest.mock import patch
import mobile_api


class MobileApiOfflineTest(unittest.TestCase):
    def test_models_returns_both_provider_slots(self):
        catalog = mobile_api.models()
        self.assertIn('antigravity', catalog)
        self.assertIn('chatgpt', catalog)

    def test_reply_delegates_to_offline_adapter_and_handles_long_prompt(self):
        prompt = 'Början åäö\n' + 'diskussion ' * 8000 + '\nSLUT'
        chunks = []
        with patch.dict(os.environ, {'TREPART_DEMO': '1'}, clear=True):
            result = mobile_api.reply('antigravity', prompt, 'demo', chunks.append)
        self.assertIn('[DEMO', result)
        self.assertIn(str(len(prompt)), result)
        self.assertEqual(chunks, [result])

    def test_unknown_provider_or_model_is_rejected(self):
        with patch.dict(os.environ, {'TREPART_DEMO': '1'}, clear=True):
            with self.assertRaises(ValueError):
                mobile_api.reply('unknown', 'Hej', '', lambda text: None)
            with self.assertRaises(ValueError):
                mobile_api.reply('antigravity', 'Hej', 'nonexistent', lambda text: None)


if __name__ == '__main__':
    unittest.main()
