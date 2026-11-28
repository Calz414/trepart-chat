"""Participant identities are separate from their model provider."""
import re


def validate_extra(items):
    if not isinstance(items, list) or len(items) > 6:
        raise ValueError('Du kan lägga till högst sex extra AI-deltagare.')
    seen = {'antigravity', 'chatgpt', 'user'}
    names = {'agy', 'chatgpt', 'du'}
    result = []
    for item in items:
        if not isinstance(item, dict):
            raise ValueError('Ogiltig deltagare.')
        values = {key: item.get(key, '') for key in ('id', 'name', 'provider', 'model', 'role')}
        if not all(isinstance(value, str) for value in values.values()):
            raise ValueError('Ogiltiga deltagaruppgifter.')
        values['name'] = values['name'].strip()
        if not re.fullmatch(r'p_[a-zA-Z0-9_-]{1,64}', values['id']) or values['id'] in seen:
            raise ValueError('Deltagarna måste ha unika ID:n.')
        if not 1 <= len(values['name']) <= 40 or values['name'].casefold() in names or '\n' in values['name']:
            raise ValueError('Ge varje deltagare ett unikt namn på 1–40 tecken.')
        if values['provider'] not in ('antigravity', 'chatgpt'):
            raise ValueError('Välj Agy eller Codex som leverantör.')
        if len(values['role']) > 2000 or len(values['model']) > 200:
            raise ValueError('Roll eller modellnamn är för långt.')
        seen.add(values['id'])
        names.add(values['name'].casefold())
        result.append(values)
    return result


def roster(session, models):
    return [
        {'id': 'antigravity', 'name': 'Agy', 'provider': 'antigravity', 'model': models.get('antigravity', ''), 'role': ''},
        {'id': 'chatgpt', 'name': 'ChatGPT', 'provider': 'chatgpt', 'model': models.get('chatgpt', ''), 'role': ''},
    ] + validate_extra(session.get('participants', []))


def speaking_order(roster, mode):
    if mode.startswith('participant:'):
        chosen = [p for p in roster if p['id'] == mode.split(':', 1)[1]]
        if not chosen:
            raise ValueError('Deltagaren finns inte kvar. Välj vem som ska svara igen.')
        return chosen
    if mode == 'only_agy':
        return roster[:1]
    if mode == 'only_gpt':
        return roster[1:2]
    if mode == 'both_gpt_first':
        return [roster[1], roster[0]] + roster[2:]
    return roster
