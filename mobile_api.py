"""Android bridge entry point into provider_adapter."""
import provider_adapter


def models():
    return provider_adapter.models()


def reply(speaker, prompt, model, on_chunk, image_paths=None):
    return provider_adapter.reply(speaker, prompt, model, on_chunk, image_paths=image_paths)
