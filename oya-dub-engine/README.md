# OYA DUB local engine (prototype 0.2)

This folder is the local processing engine for the Chrome extension.

## What works in this prototype
- Chrome captures the active tab only after the user presses Start.
- Captured tab audio is not routed back to speakers; translated Turkish speech is played instead.
- PCM chunks are sent only to the local WebSocket at 127.0.0.1:8765.
- Faster-Whisper transcribes speech; Argos Translate translates English to Turkish; Edge TTS speaks Turkish with a generic neural voice.
- No video download, DRM circumvention, credential access, or process injection.

## Setup
1. Install Python 3.11 or 3.12.
2. Run setup.bat once. It installs Python dependencies and the Argos EN->TR package.
3. Run run.bat. Keep the local engine running while dubbing.
4. Load the chrome-extension folder at chrome://extensions using Developer mode -> Load unpacked.
5. Open a video you are authorized to access, click the OYA DUB extension, then Start Turkish Dub.

## Limitations to be clear about
- This is a first end-to-end prototype, not broadcast-quality dubbing.
- Speech is handled in short chunks; latency and occasional cut-off are expected.
- Current voice is a generic Turkish neural voice, not speaker-matched. Per-character speaker diarization and consistent distinct voices are a later model stage.
- English and Turkish are currently supported; other source languages are not yet configured.
- Edge TTS needs an internet connection. Whisper and Argos translation run locally after model/package setup.
- Protected/DRM video may not expose capturable audio. The extension does not bypass those protections.
- Do not use it to redistribute copyrighted dubbed copies. Use content you own or are authorized to process.
