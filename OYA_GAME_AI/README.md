# OYA GAME AI 0.10.0

OYA GAME AI is a lightweight local game-exploration prototype with a tabular Q-learning agent.

## Roblox experience detection

When Roblox is running, OYA checks the newest recent files in the local Roblox logs folder:

`%LOCALAPPDATA%\\Roblox\\logs`

It looks for a PlaceId and, when present in the log, an experience title. The PlaceId becomes the stable learning-profile key, so the same Roblox experience reuses its saved learning data without asking the user to type its name. If the recent logs do not contain a PlaceId, the app asks for a fallback profile name.

Roblox logs do not always contain the human-readable experience title. In that case OYA can still identify the place by its numeric PlaceId; it does not guess a title or inspect private game state.

## How learning works

1. OYA captures the desktop and converts the image to a compact 8×6 grayscale signature.
2. Q-learning selects from a limited set of actions: wait, W, A, S, D, and Space.
3. OYA observes the next screen, calculates a novelty-based exploration reward, updates its Q table, and saves the profile after each step.

Learning data is stored separately under:
`%LOCALAPPDATA%\\OYA GAME AI\\learning`

## Important limitations

- The visual signature is not OCR or semantic vision. It does not understand objectives, instructions, characters, obstacles, wins, or losses.
- Novelty rewards visual change, not actual success. More screen changes do not necessarily mean better play.
- The current controller only sends short keyboard actions; it does not aim with the mouse or understand camera movement.
- Roblox experience detection reads local client logs only. It does not inject scripts, modify Roblox, access hidden game state, or bypass anti-cheat.
- The agent is an early autonomous exploration prototype, not a human-level player. Test in a simple experience and use F8 or the Stop button if needed.

## Build

Run `build_windows.bat` on Windows or use the GitHub Actions workflow to create `OYA_GAME_AI_Setup.exe`.
