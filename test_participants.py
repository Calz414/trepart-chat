import json
import tempfile
import threading
import unittest
import urllib.request
import urllib.error
from pathlib import Path
from unittest.mock import patch
import participants
import server


def extra(id='p_one', name='Granskaren', provider='chatgpt'):
    return dict(id=id, name=name, provider=provider, model='chosen-model', role='Granska antaganden.')


class ParticipantsTest(unittest.TestCase):
    def test_defaults_and_order(self):
        roster = participants.roster({}, {'chatgpt': 'gpt-test'})
        self.assertEqual([p['id'] for p in roster], ['antigravity', 'chatgpt'])
        self.assertEqual(roster[1]['model'], 'gpt-test')
        roster += [extra()]
        self.assertEqual([p['id'] for p in participants.speaking_order(roster, 'both_gpt_first')], ['chatgpt', 'antigravity', 'p_one'])
        self.assertEqual(participants.speaking_order(roster, 'participant:p_one'), [extra()])
        with self.assertRaises(ValueError):
            participants.speaking_order(roster, 'participant:missing')

    def test_current_membership_overrides_old_three_party_default(self):
        legacy = ("Ni deltar i ett trepartssamtal mellan Användaren, "
                  "Antigravity (Google DeepMind agent) och ChatGPT (OpenAI GPT agent). "
                  "Svara på svenska. Behåll min anpassade instruktion.")
        roster = participants.roster({'participants': [extra()]}, {})
        for count in (3, 2):
            current = roster[:count]
            for member in current:
                prompt = server.build_agent_prompt(member['id'], [], legacy, roster=current)
                self.assertNotIn('Ni deltar i ett trepartssamtal mellan', prompt)
                self.assertIn('Behåll min anpassade instruktion.', prompt)
                before_reply = prompt.split('=== DIN TUR ===')[1]
                self.assertIn(f'{count + 1} deltagare totalt: 1 människa och {count} AI-deltagare', before_reply)
                self.assertIn('Trepart är appens namn', before_reply)
                for other in current:
                    self.assertIn(other['name'], before_reply)
                if count == 2:
                    self.assertNotIn('Granskaren', before_reply)

    def test_invalid_participants(self):
        cases = [[extra(id='chatgpt')], [extra(), extra()], [extra(name='Agy')], [extra(provider='unknown')], [extra(name='')], [extra(name='x'*41)], [extra()]*7, None]
        for case in cases:
            with self.subTest(case=case), self.assertRaises(ValueError):
                participants.validate_extra(case)

    def test_session_participants_roundtrip_and_routing(self):
        with tempfile.TemporaryDirectory() as directory, patch.object(server, 'SESSIONS_FILE', Path(directory)/'sessions.json'):
            server.load_sessions()
            http = server.ReusableThreadingHTTPServer(('127.0.0.1', 0), server.TrepartRequestHandler)
            thread = threading.Thread(target=http.serve_forever, daemon=True)
            thread.start()
            def post(path, body):
                req = urllib.request.Request(f'http://127.0.0.1:{http.server_port}{path}', data=json.dumps(body).encode(), headers={'Content-Type':'application/json'})
                with urllib.request.urlopen(req) as response:
                    return response.read().decode()
            calls = []
            def reply(provider, prompt, model, on_chunk):
                calls.append((provider, prompt, model))
                text = f'svar-{len(calls)}'
                on_chunk(text)
                return text
            try:
                extras = [extra(), extra('p_two', 'Idégivaren', 'antigravity')]
                saved = json.loads(post('/api/session/participants', {'session_id':'default','participants':extras}))
                self.assertEqual(saved['session']['participants'], extras)
                with patch.object(server.mobile_api, 'reply', side_effect=reply):
                    response = post('/api/chat/stream', {'client':'android','message':'Testa rollerna'})
                self.assertIn('turn_complete', response)
                self.assertEqual([p for p, _, _ in calls], ['antigravity','chatgpt','chatgpt','antigravity'])
                self.assertEqual([m for _, _, m in calls], ['', '', 'chosen-model', 'chosen-model'])
                self.assertIn('Du är deltagaren Granskaren (ID: p_one)', calls[2][1])
                self.assertIn('Granska antaganden.', calls[2][1])
                self.assertIn('[Granskaren]:\nsvar-3', calls[3][1])
                messages = server.load_sessions()['default']['messages']
                self.assertEqual([m['sender'] for m in messages], ['user','antigravity','chatgpt','p_one','p_two'])
                self.assertEqual(messages[3]['name'], 'Granskaren')
                # New chats retain the original two AI participants.
                new = json.loads(post('/api/session/new', {}))['session']
                self.assertEqual(len(participants.roster(new, {})), 2)
                # Removal keeps old names in history and does not affect other sessions.
                post('/api/session/participants', {'session_id':'default','participants':[]})
                self.assertEqual(server.load_sessions()['default']['messages'][3]['name'], 'Granskaren')
                count = len(server.load_sessions()['default']['messages'])
                with self.assertRaises(urllib.error.HTTPError) as caught:
                    post('/api/chat/stream', {'client':'android','message':'do not save','mode':'participant:p_one'})
                self.assertEqual(caught.exception.code,400)
                caught.exception.close()
                self.assertEqual(len(server.load_sessions()['default']['messages']),count)
            finally:
                http.shutdown()
                http.server_close()
                thread.join()

if __name__ == '__main__':
    unittest.main()
