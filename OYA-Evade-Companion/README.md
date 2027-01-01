# OYA Evade Companion

Windows desktop companion for a user-controlled Roblox Evade session.

## Features
- Turkish local chat through Ollama.
- Captures the primary display and sends frames to an Ollama vision model.
- Optional short W/A/S/D/Space key pulses. Disabled by default.
- Stop button releases held keys.
- Does not log in to Roblox or request account credentials.

## Setup
1. Install and open Ollama.
2. Ensure `qwen2.5:3b` is available for chat.
3. Run the app and click **Görüntü modelini indir** to pull `qwen2.5vl:3b`.
4. Open Roblox and join Evade yourself.
5. Click **Ekranı izle**. Test with movement permission off first.
6. Only enable movement after you are comfortable with the behavior.

## Build
The GitHub Actions workflow builds a Windows executable. Open Actions → Build OYA Evade Companion → latest run → Artifacts.

This is an experimental prototype. Screen interpretation can be wrong; it is not guaranteed to follow a player accurately. It uses ordinary desktop screen capture and keyboard input; it does not inject into Roblox, bypass anti-cheat, or automate account login.
