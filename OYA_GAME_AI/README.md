# OYA GAME AI

Independent Windows desktop game assistant project (separate application, branch-isolated from OYA CORE).

## Included in this build
- Native Windows visible-window discovery with process names.
- Candidate game window list, live CPU/RAM monitoring.
- Start/stop monitor with grey/off, green/working, orange/error status.
- Standalone PyInstaller executable build.
- Inno Setup installer producing **OYA_GAME_AI_Setup.exe**.
- GitHub Actions Windows build and installer artifact.

This initial installer is a real desktop monitor/perception foundation. It does not yet autonomously play arbitrary games or farm accounts. Gameplay support must be implemented and validated game-by-game, using methods allowed by each game's rules and official interfaces. No anti-cheat bypass or hidden process manipulation is included.

## Local build
Install Python 3.12 and Inno Setup 6, then run build_windows.bat.
