# OYA BRAIN BloxStrike 1.3 — Living NPC prototype

OYA BRAIN is a local, BloxStrike-only game exploration agent. Its "personality" and mood are simulations, not consciousness or feelings.

## What changed in 1.3
- Curiosity bonus favours visual states the agent has not encountered often.
- Action memory tracks which ordinary movement choices it has tried in each visual state.
- Repeated behaviour is discouraged and exploration choices vary over time.
- A simulated mood label (curious, excited, impatient, calm) reflects recent learning rewards.
- Per-BloxStrike Q-values, visual-state visits, action visits, personality traits and recent experiences persist between sessions.

## How it works
- Vision: custom spatial grayscale, coarse RGB histogram and edge-feature extraction.
- Decision: a tabular action-value policy chooses ordinary WASD, diagonal movement, jump, small camera-look movements and wait.
- Learning: local exploration reward and Q-learning update run on-device.
- Memory: JSON experience is saved under %LOCALAPPDATA%/OYA BRAIN/memory and restored next session.
- Control: normal keyboard/mouse input is sent to the selected visible game window. No game injection, hidden game-state access, exploit API or anti-cheat bypass is used.

## Honest limitations
It currently learns correlations between visual changes and its own actions. It does not understand natural-language objectives, identify every object, read score/opponents/hits/rounds or reliably know whether it won. Screen movement is not proof of success. The mood and personality labels are behavioural simulations, not a real soul or consciousness.

## Build
GitHub Actions runs unit tests and builds the Windows installer. Runtime dependencies are listed in requirements.txt.
