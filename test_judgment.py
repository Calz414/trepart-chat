import json
import tempfile
import threading
import unittest
import urllib.request
import urllib.error
from pathlib import Path
from unittest.mock import patch
import judgment
import participants
import server


class JudgmentTest(unittest.TestCase):
    def test_full_history_includes_beginning_and_middle(self):
        roster = participants.roster({}, {})
        judge = judgment.participant({'provider':'antigravity', 'model':'test-model'}, roster)
        roster.append(judge)
        messages = [{'sender':'user','content':f'UNIKT-MEDDELANDE-{i:03d}'} for i in range(60)]
        prompt = server.build_agent_prompt(judge['id'], messages, '', roster=roster, judge=True)
        for message in messages:
            self.assertIn(message['content'], prompt)
        self.assertIn('HELA SAMTALET (60 meddelanden)', prompt)
        self.assertIn('4 deltagare totalt', prompt)
        self.assertIn('majoriteten', prompt)
        normal = server.build_agent_prompt('antigravity', messages, '')
        self.assertNotIn('UNIKT-MEDDELANDE-000', normal)

    def test_invalid_judge(self):
        for config in (None, {}, {'provider':'unknown'}, {'provider':'chatgpt','model':123}):
            with self.subTest(config=config), self.assertRaises(ValueError):
                judgment.participant(config, [])

    def test_only_judge_answers_and_oversize_is_not_silently_truncated(self):
        with tempfile.TemporaryDirectory() as directory, patch.object(server, 'SESSIONS_FILE', Path(directory)/'sessions.json'):
            sessions = server.load_sessions()
            messages = [{'sender':'user' if i%2==0 else 'chatgpt', 'content':f'Argument {i}'} for i in range(35)]
            messages[0]['attachments'] = [{'name':'underlag.md','text':'Viktigt dokument från början'}]
            sessions['default']['messages'] = messages
            server.save_sessions(sessions)
            http = server.ReusableThreadingHTTPServer(('127.0.0.1', 0), server.TrepartRequestHandler)
            thread = threading.Thread(target=http.serve_forever, daemon=True)
            thread.start()
            calls = []
            def reply(provider, prompt, model, on_chunk):
                calls.append((provider, model))
                self.assertIn('Argument 0\n', prompt)
                self.assertIn('Argument 34\n', prompt)
                self.assertIn('Viktigt dokument från början', prompt)
                self.assertIn('HELA SAMTALET (36 meddelanden)', prompt)
                on_chunk('Motiverad slutbedömning')
                return 'Motiverad slutbedömning'
            def post(body):
                req = urllib.request.Request(f'http://127.0.0.1:{http.server_port}/api/chat/stream', data=json.dumps(body).encode(), headers={'Content-Type':'application/json'})
                with urllib.request.urlopen(req) as response:
                    return response.read().decode()
            body = {'judge':{'provider':'antigravity','model':'test-judge'},'mode':'both_gpt_first'}
            try:
                with patch.object(server.mobile_api, 'reply', side_effect=reply):
                    response = post(body)
                self.assertIn('turn_complete', response)
                self.assertEqual(calls, [('antigravity','test-judge')])
                saved = server.load_sessions()['default']
                self.assertEqual(len(saved['messages']), 37)
                self.assertEqual(saved['messages'][-1]['name'], 'Domaren')
                self.assertTrue(saved['messages'][-1]['assessment'])
                self.assertEqual(len(participants.roster(saved, {})), 2)
                with patch.object(judgment, 'MAX_PROMPT_CHARS', 10), patch.object(server.mobile_api, 'reply') as blocked:
                    with self.assertRaises(urllib.error.HTTPError) as caught:
                        post(body)
                    self.assertEqual(caught.exception.code, 400)
                    self.assertIn('Inget har klippts bort', caught.exception.read().decode())
                    caught.exception.close()
                    blocked.assert_not_called()
                self.assertEqual(len(server.load_sessions()['default']['messages']), 37)
            finally:
                http.shutdown()
                http.server_close()
                thread.join()
