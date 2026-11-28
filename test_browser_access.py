"""Real HTTP regression tests: rejected browser requests must not read or mutate state."""
import http.client
import tempfile
import threading
import unittest
from pathlib import Path
from unittest.mock import patch
import server


class BrowserAccessTest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.patch = patch.object(server, 'SESSIONS_FILE', Path(self.temp.name) / 'sessions.json')
        self.patch.start()
        self.http = server.ReusableThreadingHTTPServer(('127.0.0.1', 0), server.TrepartRequestHandler)
        self.thread = threading.Thread(target=self.http.serve_forever, daemon=True)
        self.thread.start()
        self.origin = f'http://127.0.0.1:{self.http.server_port}'

    def tearDown(self):
        self.http.shutdown()
        self.http.server_close()
        self.thread.join()
        self.patch.stop()
        self.temp.cleanup()

    def request(self, method='GET', path='/api/sessions', headers=None, body=None):
        conn = http.client.HTTPConnection('127.0.0.1', self.http.server_port, timeout=3)
        try:
            conn.request(method, path, body=body, headers=headers or {})
            response = conn.getresponse()
            return response.status, dict(response.getheaders()), response.read()
        finally:
            conn.close()

    def test_foreign_origin_cannot_read_or_create_sessions(self):
        for origin in ('https://untrusted.example', 'null', self.origin + '.evil.example'):
            status, headers, _ = self.request(headers={'Origin': origin})
            self.assertEqual(status, 403)
            self.assertNotIn('Access-Control-Allow-Origin', headers)
            self.assertEqual(self.request('POST', '/api/session/new', {'Origin': origin}, '{}')[0], 403)
        self.assertFalse(server.SESSIONS_FILE.exists())

    def test_foreign_preflight_and_originless_cross_site_are_denied(self):
        self.assertEqual(self.request('OPTIONS', headers={'Origin': 'https://untrusted.example'})[0], 403)
        self.assertEqual(self.request(headers={'Sec-Fetch-Site': 'cross-site'})[0], 403)

    def test_rebinding_host_denied_even_when_origin_matches(self):
        self.assertEqual(self.request(headers={'Host': 'untrusted.example', 'Origin': 'http://untrusted.example'})[0], 403)

    def test_same_origin_and_native_clients_work_without_cors(self):
        for headers in ({}, {'Origin': self.origin, 'Sec-Fetch-Site': 'same-origin'}):
            status, response_headers, _ = self.request(headers=headers)
            self.assertEqual(status, 200)
            self.assertNotIn('Access-Control-Allow-Origin', response_headers)
            self.assertEqual(self.request('POST', '/api/session/new', headers, '{}')[0], 200)

    def test_explicit_proxy_origin_is_exact(self):
        with patch.dict('os.environ', {'TREPART_PUBLIC_ORIGIN': 'https://trepart.example.ts.net'}):
            self.assertEqual(self.request(headers={'Host': 'trepart.example.ts.net', 'Origin': 'https://trepart.example.ts.net'})[0], 200)
            self.assertEqual(self.request(headers={'Host': 'trepart.example.ts.net', 'Origin': 'https://other.example.ts.net'})[0], 403)

    def test_malformed_proxy_configuration_does_not_break_local_access(self):
        for origin in ('https://[', 'https://proxy.example:bad', 'https://proxy.example/path'):
            with patch.dict('os.environ', {'TREPART_PUBLIC_ORIGIN': origin}):
                self.assertEqual(self.request()[0], 200)
                self.assertEqual(self.request(headers={'Host': 'proxy.example'})[0], 403)
