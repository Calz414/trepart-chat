"""Worker adapter for web and OpenAI-compatible routes; delegates to provider_adapter."""
import provider_adapter


def call_antigravity(prompt: str, on_chunk=None) -> str:
    return provider_adapter.reply('antigravity', prompt, '', on_chunk or (lambda _text: None))


def call_chatgpt(prompt: str, on_chunk=None) -> str:
    return provider_adapter.reply('chatgpt', prompt, '', on_chunk or (lambda _text: None))
