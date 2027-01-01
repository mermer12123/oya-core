# OYA Evade Companion

Windows desktop companion for a user-controlled Roblox Evade session.

## Features
- Turkish local chat through Ollama.
- Finds visible Roblox/Evade windows and captures the selected game window for an Ollama vision model.
- Opens the official Roblox login page and Evade game page in the default browser. The user completes login and game joining on Roblox; the app never asks for or stores a password.
- Optional short W/A/S/D/Space key pulses. Disabled by default.
- Stop button releases held keys.
- Does not log in to Roblox or request account credentials.

## Setup
1. Install and open Ollama.
2. Ensure `qwen2.5:3b` is available for chat.
3. Run the app and click **Görüntü modelini indir** to pull `qwen2.5vl:3b`.
4. Use **Roblox giriş sayfasını aç** and sign in to the OYA account on Roblox's own site. Never enter the password into OYA.
5. Use **Evade oyun sayfasını aç** and join the game yourself. To join the same server as your main account, use Roblox's normal friend/join flow when available.
6. Click **Roblox pencerelerini bul**, select the game window, then click **Ekranı izle**. Test with movement permission off first.
7. Only enable movement after you are comfortable with the behavior.

## Build
The GitHub Actions workflow builds a Windows executable. Open Actions → Build OYA Evade Companion → latest run → Artifacts.

This is an experimental prototype, not an autonomous second player. It does not store credentials, type passwords, automatically press Roblox's login buttons, or guarantee joining the same server. Screen interpretation can be wrong and following a player is not implemented reliably. It uses ordinary desktop screen capture and keyboard input; it does not inject into Roblox or bypass anti-cheat.
