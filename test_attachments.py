import base64
import io
import json
import tempfile
import threading
import unittest
import urllib.request
import urllib.error
import zipfile
from pathlib import Path
from unittest.mock import patch
import attachments
import server


def file(name, text):
    raw = text.encode() if isinstance(text, str) else text
    return {'name': name, 'data': base64.b64encode(raw).decode()}


class AttachmentsTest(unittest.TestCase):
    def test_markdown_and_unicode(self):
        result = attachments.extract([file('analys.md', '# Fråga\nÅäö **viktigt**')])
        self.assertEqual(result[0]['text'], '# Fråga\nÅäö **viktigt**')

    def test_reject_invalid_files(self):
        for files in ([file('bild.png', b'123')], [{'name': 'a.md', 'data': '!'}], [file('a.md', '\x00')], [file('a.md', '')], [file('a.md', 'a' * 60001)], [file('a.md', 'a')] * 11):
            with self.subTest(files=str(files)[:100]), self.assertRaises(ValueError):
                attachments.extract(files)

    def test_docx(self):
        data = io.BytesIO()
        with zipfile.ZipFile(data, 'w') as z:
            z.writestr('word/document.xml', '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"><w:p><w:r><w:t>Hej världen</w:t></w:r></w:p></w:document>')
        self.assertEqual(attachments.extract([file('test.docx', data.getvalue())])[0]['text'], 'Hej världen')

    def test_http_persistence_and_both_models(self):
        with tempfile.TemporaryDirectory() as directory, patch.object(server, 'SESSIONS_FILE', Path(directory) / 'sessions.json'):
            server.load_sessions()
            http = server.ReusableThreadingHTTPServer(('127.0.0.1', 0), server.TrepartRequestHandler)
            thread = threading.Thread(target=http.serve_forever, daemon=True)
            thread.start()
            prompts = []
            def reply(speaker, prompt, model, on_chunk):
                prompts.append((speaker, prompt))
                on_chunk('läst')
                return 'läst'
            def post(body):
                req = urllib.request.Request(f'http://127.0.0.1:{http.server_port}/api/chat/stream', data=json.dumps(body).encode(), headers={'Content-Type': 'application/json'})
                return urllib.request.urlopen(req).read().decode()
            try:
                with patch.object(server.mobile_api, 'reply', side_effect=reply):
                    response = post({'client': 'android', 'attachments': [file('obligatorisk.md', '# Hemlig testfras åäö')]})
                    self.assertIn('turn_complete', response)
                    self.assertEqual([s for s, p in prompts], ['antigravity', 'chatgpt'])
                    self.assertTrue(all('# Hemlig testfras åäö' in p for s, p in prompts))
                    history = server.load_sessions()['default']['messages']
                    self.assertEqual(history[0]['attachments'][0]['name'], 'obligatorisk.md')
                    prompts.clear()
                    post({'client': 'android', 'message': 'Vad stod i filen?'})
                    self.assertTrue(all('# Hemlig testfras åäö' in p for s, p in prompts))
                    count = len(server.load_sessions()['default']['messages'])
                    with self.assertRaises(urllib.error.HTTPError) as error:
                        post({'attachments': [file('image.png', 'bad')]})
                    self.assertEqual(error.exception.code, 400)
                    error.exception.close()
                    self.assertEqual(len(server.load_sessions()['default']['messages']), count)
            finally:
                http.shutdown()
                http.server_close()
                thread.join()

if __name__ == '__main__':
    unittest.main()
