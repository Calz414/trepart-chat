import os
import unittest
from unittest.mock import patch
import provider_adapter
import worker


class OfflineAdapterTest(unittest.TestCase):
    def test_no_connection_by_default(self):
        with patch.dict(os.environ, {}, clear=True):
            with self.assertRaisesRegex(RuntimeError, 'Ingen modellanslutning'):
                provider_adapter.reply('antigravity', 'Test', '', lambda text: None)

    def test_demo_is_explicit_and_works_for_both_routes(self):
        with patch.dict(os.environ, {'TREPART_DEMO': '1'}, clear=True):
            for provider in ('antigravity', 'chatgpt'):
                chunks = []
                result = provider_adapter.reply(provider, 'Test', 'demo', chunks.append)
                self.assertIn('[DEMO', result)
                self.assertEqual(chunks, [result])
            self.assertIn('[DEMO', worker.call_antigravity('Test'))
            self.assertIn('[DEMO', worker.call_chatgpt('Test'))

    def test_reject_unknown_model(self):
        with patch.dict(os.environ, {'TREPART_DEMO': '1'}, clear=True):
            with self.assertRaises(ValueError):
                provider_adapter.reply('chatgpt', 'Test', 'unknown', lambda text: None)
