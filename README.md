# Trepart Chat

A local Python server + native Java Android client for multi-AI group conversations, document and image analysis, and an on-demand Judge mode.

This repository ships with an offline demo adapter (`provider_adapter.py`) and contains no API keys, personal accounts, signing keys, or chat history. Wire in your own model providers (CLI tools or HTTP APIs) in `provider_adapter.py`.

Companion repositories:
- [Trepart API](https://github.com/Calz414/trepart-api) — serverless Android app connecting directly to OpenRouter and Venice.
- [Trepart MCP](https://github.com/Calz414/trepart-mcp) — local stdio MCP server for multi-model discussions.

## Features

- **Multi-participant discussions:** Start with two AI participants and add up to six extra AI participants per conversation, each with their own name, provider, model, and role.
- **Sequential turns:** Participants answer in order and see earlier replies in the same round.
- **Judge mode:** Bring in a one-turn independent reviewer that reads the full conversation and all attachments (up to 250,000 characters, never silently truncated).
- **Documents & images:** Attach Markdown/text/code files, searchable PDFs (`pdftotext`), Word `.docx`, and PNG/JPEG/WebP images (validated via ImageMagick `magick`). Attachments persist across follow-up turns.
- **Native Android app + web UI + OpenAI-compatible bridge:** Zero-dependency Java Android app (`android/Main.java`), lightweight web UI (`index.html`), and `/v1/chat/completions` endpoint.

## Quick start (offline demo mode)

Requires Python 3.10+ (standard library only). Image validation requires ImageMagick (`magick`) and PDF extraction requires `pdftotext`.

```bash
python3 -B -m unittest discover -v
TREPART_DEMO=1 TREPART_HOST=127.0.0.1 TREPART_PORT=8787 python3 -B server.py
```

Open `http://127.0.0.1:8787` for the web UI. Without `TREPART_DEMO=1`, model calls are rejected until you implement your own provider integrations in `provider_adapter.py`.

## Build the Android app

Requires Java (JDK 11+) and the Android SDK (`ANDROID_SDK_ROOT` or `ANDROID_HOME`, or explicit `ANDROID_JAR` and `BUILD_TOOLS_DIR`).

```bash
export ANDROID_SDK_ROOT="$HOME/Android/Sdk"
./android/build.sh
```

The debug APK is generated at `android/out/Trepart-debug.apk`. Connect a phone over USB with `adb reverse tcp:8787 tcp:8787` to reach the local server at `http://127.0.0.1:8787`.

## Connect your own providers

Implement `models()` and `reply(provider, prompt, model, on_chunk, image_paths=None)` in `provider_adapter.py`. See [BUILD.md](BUILD.md) for the full adapter contract, Android build steps, private network setup (e.g., Tailscale Serve), and acceptance checklist.

## Local access protection

The server rejects foreign browser origins and unknown Host headers before processing requests. Local web and native clients remain supported. For a private HTTPS reverse proxy, set `TREPART_PUBLIC_ORIGIN` to its exact HTTPS origin and preserve Host. This is not user authentication: keep the server on loopback and restrict remote access through your private proxy. See [the security fix and regression tests](docs/browser-access.md) for the threat model and setup details.
