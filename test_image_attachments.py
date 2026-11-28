import base64
import json
import struct
import tempfile
import threading
import unittest
import urllib.request
import urllib.error
import zlib
from pathlib import Path
from unittest.mock import patch
import attachments
import image_attachments
import server


def png(width=3, height=2):
    def chunk(kind, data):
        return struct.pack('>I', len(data)) + kind + data + struct.pack('>I', zlib.crc32(kind + data) & 0xffffffff)
    return (b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', struct.pack('>IIBBBBB', width, height, 8, 2, 0, 0, 0))
            + chunk(b'IDAT', zlib.compress((b'\0' + b'\xff\x20\x40' * width) * height)) + chunk(b'IEND', b''))


def upload(raw=None):
    return {'name': 'skärmbild.png', 'data': base64.b64encode(raw if raw is not None else png()).decode()}


class ImageAttachmentsTest(unittest.TestCase):
    def test_validation_and_storage(self):
        image = attachments.extract([upload()])[0]
        self.assertEqual((image['width'], image['height']), (3, 2))
        self.assertEqual(image['kind'], 'image')
        with tempfile.TemporaryDirectory() as directory:
            directory = Path(directory)
            image_attachments.save([image], directory)
            self.assertNotIn('_image_bytes', image)
            json.dumps(image)  # Metadata is safe for sessions and GET responses.
            paths = image_attachments.paths([{'attachments': [image]}], directory)
            self.assertEqual(Path(paths[0]).read_bytes(), png())
            image['storage_id'] = '../private.png'
            with self.assertRaises(ValueError):
                image_attachments.paths([{'attachments': [image]}], directory)

    def test_eleven_images_rejected_before_processing(self):
        with self.assertRaisesRegex(ValueError, 'tio filer'):
            attachments.extract([upload() for _ in range(11)])

    def test_reject_corrupt_and_oversized_dimensions(self):
        for raw in (b'not a picture', png()[:35]):
            with self.subTest(raw=raw), self.assertRaises(ValueError):
                attachments.extract([upload(raw)])
        with patch.object(image_attachments, 'MAX_PIXELS', 5), self.assertRaises(ValueError):
            attachments.extract([upload()])

    def test_both_models_and_followup_receive_original_images(self):
        with tempfile.TemporaryDirectory() as directory, patch.object(server, 'DATA_DIR', Path(directory)), patch.object(server, 'SESSIONS_FILE', Path(directory)/'sessions.json'):
            server.load_sessions()
            http = server.ReusableThreadingHTTPServer(('127.0.0.1', 0), server.TrepartRequestHandler)
            thread = threading.Thread(target=http.serve_forever, daemon=True)
            thread.start()
            calls = []
            def reply(provider, prompt, model, on_chunk, image_paths=None):
                self.assertEqual(len(image_paths), 10)
                self.assertEqual(Path(image_paths[0]).read_bytes(), png())
                self.assertIn('Bild 1: skärmbild.png', prompt)
                calls.append(provider)
                on_chunk('Läst bilden')
                return 'Läst bilden'
            def post(body):
                req = urllib.request.Request(f'http://127.0.0.1:{http.server_port}/api/chat/stream', data=json.dumps(body).encode(), headers={'Content-Type':'application/json'})
                with urllib.request.urlopen(req) as response:
                    return response.read().decode()
            try:
                with patch.object(server.mobile_api, 'reply', side_effect=reply):
                    self.assertIn('turn_complete', post({'client':'android', 'attachments':[upload() for _ in range(10)]}))
                    self.assertIn('turn_complete', post({'client':'android', 'message':'Och färgen?'}))
                self.assertEqual(calls, ['antigravity','chatgpt']*2)
                history = server.load_sessions()['default']['messages']
                self.assertEqual(history[0]['attachments'][0]['kind'], 'image')
                self.assertNotIn('_image_bytes', server.SESSIONS_FILE.read_text())
                self.assertNotIn(upload()['data'], server.SESSIONS_FILE.read_text())
                with patch.object(image_attachments, 'MAX_IMAGES', 1):
                    with self.assertRaises(urllib.error.HTTPError) as caught:
                        post({'client':'android', 'attachments':[upload()]})
                    self.assertEqual(caught.exception.code, 400)
                    caught.exception.close()
                self.assertEqual(len(server.load_sessions()['default']['messages']), len(history))
            finally:
                http.shutdown()
                http.server_close()
                thread.join()
