# Build Trepart for your setup

Use this guide with the source code in this folder. The app starts in offline demo mode and has no model accounts or provider connections configured. It will not contact an AI service until you choose and implement your own provider integrations.

## Before you build: ask the recipient

Ask these questions first. Record the answers in a local setup note that is not committed or shared:

1. Which phone should run the app, and is it Android 10 / API 29 or newer?
2. Which computer will host the server? What operating system and Python version does it use?
3. Will the phone connect only over USB, or over a private network such as Tailscale? If remote, what private address should the app use?
4. Which model providers and models does the recipient want? Are they already available as local command-line tools on the server computer?
5. Should model calls use read-only tools, or does a specific task need a writable workspace? What exact folder may the tools access?
6. Should uploaded screenshots be kept for later questions? The default app stores them under `data/images/` until manually removed.
7. Which app package name and signing key should be used for installation or release? A release signing key must be created and kept by the recipient.
8. Which local image tool is available? The current server needs ImageMagick for image validation and `pdftotext` for text PDFs.

Do not request passwords, tokens, private keys, or account exports in the setup note. The recipient should authenticate provider CLIs directly on the server computer or use a secret store they control.

## Requirements

- JDK 17 or newer.
- Android SDK Platform 35 and Build Tools 35.0.0, plus Platform Tools (`adb`).
- Python 3.10 or newer.
- ImageMagick (`magick`) for image validation; `pdftotext` for searchable PDF text.
- `zip` and standard Python libraries. No Gradle or Maven dependency is needed.

Run the offline tests and demo server first:

```bash
python3 -B -m unittest discover -v
TREPART_DEMO=1 TREPART_HOST=127.0.0.1 TREPART_PORT=8787 python3 -B server.py
```

The demo returns clearly marked local test responses. It does not call a model. Open `http://127.0.0.1:8787` for the basic web view; Android has the full participant and attachment UI.

## Configure the Android SDK and build

Set the SDK path on the recipient's computer. Example only:

```bash
export ANDROID_SDK_ROOT="$HOME/Android/Sdk"
./android/build.sh
```

The output is `android/out/Trepart-debug.apk`, signed with a newly generated local debug key. Install it on the recipient's selected phone:

```bash
adb devices
adb install -r android/out/Trepart-debug.apk
adb reverse tcp:8787 tcp:8787
adb shell am start -n org.example.trepart/.Main
```

Replace `org.example.trepart` if the recipient chose another package name; update `Main.java`, `AndroidManifest.xml`, and the class path in `android/build.sh` together. For release distribution, the recipient creates and protects their own signing key. Keep generated keys and APKs out of the shared source folder.

## Connect the recipient's models

Implement `models()` and `reply(provider, prompt, model, on_chunk, image_paths=None)` in `provider_adapter.py`. Keep the existing provider IDs `antigravity` and `chatgpt` unless you also update the app and server. Return actual model IDs and display names. Reject unknown IDs. Send the prompt as supplied, stream response text through `on_chunk`, and return the complete response. Never silently switch models or providers.

The adapter must support image paths as actual image inputs. For Codex CLI, pass each image using the CLI's image input flag. For Agy, use the recipient's installed CLI's documented image workflow or a temporary workspace with images attached. Test this with a harmless image whose contents are known. Check `--help` for the exact installed versions before wiring the commands.

Keep credentials outside source, prompts, chat history, and logs. Prefer a dedicated operating-system user on the host. Limit tools to read-only access and to a specific working directory where practical. Do not mount personal folders or SSH keys into a model workspace.

## Connect over a private network (optional)

For USB, keep the server bound to `127.0.0.1` and use `adb reverse` above. For remote phone access, install the private network client on both phone and host, keep the application bound to localhost, and use a private HTTPS proxy such as Tailscale Serve with access restricted to the recipient's own devices. Enter the recipient's private HTTPS URL in the app connection settings. The application itself has no login, so do not publish it to the public internet.

## Configure OCR for text-only screenshots (optional)

The current app sends original images to each model turn. If screenshots only contain text, add a local OCR step in `image_attachments.py` after image validation. Store the extracted text alongside each image's metadata, include it in prompts, and allow the operator to choose whether models also receive original images for visual checks. Keep OCR on the host when possible. Preserve the existing original-image route for charts, layout, or uncertain OCR. Set a clear maximum for extracted text and show OCR errors instead of silently dropping content.

## Acceptance checks

- Offline tests pass and demo responses are visibly identified as demos.
- Android can connect over USB and reload conversation history after a restart.
- A new conversation starts with two AI participants; extra participants can use different models or the same provider.
- The judge can review the complete conversation and attachments, and reports a clear error when the configured context bound is exceeded.
- Ten screenshots can be attached, then inspected with the recipient's selected image-capable model.
- Verify model routing, image delivery, provider failure handling, and selected models using the recipient's own setup. Record which checks used real model calls.
- Inspect the final shareable folder: include source and documentation only; exclude `data/`, build output, images, logs, credentials, and signing keys.

When using the private HTTPS proxy described above, configure `TREPART_PUBLIC_ORIGIN` with its exact HTTPS origin (no trailing slash) and preserve its Host header. See [browser access protection](docs/browser-access.md). Unknown hosts and foreign browser origins are intentionally rejected; do not restore permissive CORS to work around a proxy configuration error.
