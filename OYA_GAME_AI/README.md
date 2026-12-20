# OYA GAME AI 0.8.0

OYA GAME AI now includes **OYA Brain**, a lightweight from-scratch tabular Q-learning foundation.

## How the learning loop works

1. The app captures the desktop game screen.
2. A compact 8×6 grayscale signature represents the current visual state.
3. Q-learning chooses a bounded action from wait, W, A, S, D, and Space.
4. The player can label the outcome with **İYİ HAMLE** or **KÖTÜ HAMLE**.
5. The Q-table is updated and saved separately for each detected game under:
   `%LOCALAPPDATA%\\OYA GAME AI\\learning`

The learner is independent of Ollama and does not download or use Moondream or Qwen. It is an early learning foundation: the coarse screen signature does not understand arbitrary game objectives or identify objects. Reliable skill improvement requires game-specific state/reward signals and repeated feedback. Start with a simple Roblox experience and provide feedback during play.

## Safety and controls

- F8 or the in-app stop button stops input.
- Actions are restricted to W/A/S/D/Space and short durations.
- No scripts are injected into games and no anti-cheat bypass is used.

## Build

Run `build_windows.bat` on Windows, or use the GitHub Actions workflow to create `OYA_GAME_AI_Setup.exe`.
