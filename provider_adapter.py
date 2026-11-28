"""Offline boundary. Implement the recipient's own integrations here explicitly.

This module does not read credentials, discover installed clients or contact a
provider. Provider keys preserve the app's existing UI and wire format only.
"""
import os


def models():
    return {
        'antigravity': [{'id': '', 'name': 'Agy · ej ansluten'}, {'id': 'demo', 'name': 'Demo · lokalt testsvar'}],
        'chatgpt': [{'id': '', 'name': 'Codex · ej ansluten'}, {'id': 'demo', 'name': 'Demo · lokalt testsvar'}],
    }


def reply(provider, prompt, model, on_chunk, image_paths=None):
    catalog = models()
    if provider not in catalog or model not in {m['id'] for m in catalog[provider]}:
        raise ValueError('Okänd leverantör eller modell.')
    if os.environ.get('TREPART_DEMO') != '1':
        raise RuntimeError('Ingen modellanslutning ingår. Konfigurera en egen adapter enligt README.md, eller starta med TREPART_DEMO=1 för lokala testsvar.')
    text = (f'[DEMO · {provider}] Detta är ett lokalt testsvar, inte ett AI-svar. '
            f'Appen överförde {len(prompt)} tecken samtalsunderlag och {len(image_paths or [])} bilder till demo-adaptern. '
            'Ingen modellleverantör har kontaktats.')
    on_chunk(text)
    return text
