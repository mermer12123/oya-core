# OYA BRAIN BloxStrike 1.2

OYA BRAIN 1.0 is a local game-exploration prototype built without Moondream, Qwen, Ollama, hosted APIs, or pretrained AI models.

## Original components
- Vision: custom spatial grayscale, coarse RGB histogram, and edge-feature extraction.
- Decision: an original tabular action-value policy chooses ordinary WASD, diagonal, jump, and wait inputs.
- Learning: a local exploration reward and Q-learning update are computed on-device.
- Memory: per-game JSON experience is saved under %LOCALAPPDATA%/OYA BRAIN/memory and restored next session.
- Control: normal keyboard events are sent to the selected visible game window. No game injection, hidden game-state access, exploit API, or anti-cheat bypass is used.

## BloxStrike profile\nThis build selects the BloxStrike FPS profile even when the Roblox window title is generic. It explores with normal WASD/diagonal/jump inputs and small camera-look movements. The learner stores per-BloxStrike state/action values locally. It does not yet read score, opponents, hits, rounds, or victory reliably.\n\n## Honest current limitation
This first version learns correlations between visual changes and its own actions. It does not yet understand natural-language objectives, identify all objects, know whether it won, or learn a complete game strategy. A large screen change is not proof of progress. Those abilities require additional original perception and feedback systems, built and tested incrementally.

Windows screenshot/input interfaces and common Python GUI/image libraries are infrastructure; OYA's perception features, decision policy, reward logic, and memory format are authored for this project. Dependency-free is not claimed.

## Build
GitHub Actions builds the Windows installer after the branch is pushed. Runtime dependencies are listed in requirements.txt.
