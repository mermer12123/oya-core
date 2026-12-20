# OYA GAME AI v0.4.0

Independent Windows desktop application, separate from OYA CORE.

## v0.4.0
- Excludes OYA GAME AI itself from detected games.
- Recognizes common games from process names/window titles.
- Reduces polling frequency to lower background load.
- Optional local visual analysis using the Moondream vision model through Ollama.
- Model is downloaded locally on request; first download requires internet, later inference is local.
- Screen analysis describes visible game/UI state in Turkish.

## Model setup
1. Install and start Ollama for Windows.
2. Open OYA GAME AI and choose **GÖRSEL MODELİ KUR**.
3. The app downloads the `moondream` model through Ollama.
4. Open a game, start game detection, then choose **EKRANI ANALİZ ET**.

The app does not yet autonomously play games. This release is game detection plus local visual understanding. Future control adapters must be validated for games and modes that explicitly permit automation; no anti-cheat bypass or online account farming.

## Build
Install Python 3.12 and Inno Setup 6, then run build_windows.bat.
