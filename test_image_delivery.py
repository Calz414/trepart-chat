import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
import mobile_api
from test_image_attachments import png


class ImageDeliveryTest(unittest.TestCase):
    def test_offline_adapter_receives_image_paths_for_both_providers(self):
        with tempfile.TemporaryDirectory() as directory:
            picture = Path(directory) / 'test.png'
            picture.write_bytes(png())
            with patch.dict(os.environ, {'TREPART_DEMO': '1'}, clear=True):
                for provider in ('antigravity', 'chatgpt'):
                    chunks = []
                    result = mobile_api.reply(provider, 'Analyze', 'demo', chunks.append, [str(picture)])
                    self.assertIn('[DEMO', result)
                    self.assertIn('1 bilder', result)
                    self.assertEqual(chunks, [result])


if __name__ == '__main__':
    unittest.main()
