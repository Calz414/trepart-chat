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


class ServerHardeningTest(unittest.TestCase):
    def test_corrupt_sessions_refuses_overwrite_and_rejects_bad_requests(self):
        import json
        import tempfile
        import threading
        import urllib.error
        import urllib.request
        from pathlib import Path
        import server

        with tempfile.TemporaryDirectory() as directory:
            sessions_file = Path(directory) / 'sessions.json'
            with patch.object(server, 'SESSIONS_FILE', sessions_file), patch.object(server, 'DATA_DIR', Path(directory)):
                http = server.ReusableThreadingHTTPServer(('127.0.0.1', 0), server.TrepartRequestHandler)
                thread = threading.Thread(target=http.serve_forever, daemon=True)
                thread.start()
                base = f'http://127.0.0.1:{http.server_port}'
                def raw_post(path, payload):
                    req = urllib.request.Request(base + path, data=payload, headers={'Content-Type': 'application/json'})
                    with self.assertRaises(urllib.error.HTTPError) as cm:
                        urllib.request.urlopen(req)
                    code = cm.exception.code
                    cm.exception.close()
                    return code
                try:
                    # 1. Corrupt sessions.json must return 500 and NOT overwrite the file.
                    sessions_file.write_text('{corrupt', encoding='utf-8')
                    self.assertEqual(raw_post('/api/session/new', b'{}'), 500)
                    self.assertEqual(sessions_file.read_text(encoding='utf-8'), '{corrupt')

                    # 2. Valid sessions: reject unknown session_id (404), malformed JSON (400), non-string title/system (400), empty message (400).
                    sessions_file.unlink()
                    server.load_sessions()
                    self.assertEqual(raw_post('/api/chat/stream', json.dumps({'session_id': 'nonexistent', 'message': 'Hi'}).encode()), 404)
                    self.assertEqual(raw_post('/api/session/new', b'{bad json'), 400)
                    self.assertEqual(raw_post('/api/session/new', json.dumps({'title': 123}).encode()), 400)
                    self.assertEqual(raw_post('/api/session/system', json.dumps({'session_id': 'default', 'system_prompt': ['bad']}).encode()), 400)
                    self.assertEqual(raw_post('/api/chat/stream', json.dumps({'session_id': 'default', 'message': ''}).encode()), 400)

                    # 3. Frame headers on index page.
                    with urllib.request.urlopen(base + '/') as resp:
                        self.assertEqual(resp.headers.get('X-Frame-Options'), 'DENY')
                        self.assertIn("frame-ancestors 'none'", resp.headers.get('Content-Security-Policy', ''))
                finally:
                    http.shutdown()
                    http.server_close()
                    thread.join()


if __name__ == '__main__':
    unittest.main()
