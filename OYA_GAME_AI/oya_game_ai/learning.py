"""Lightweight from-scratch tabular Q-learning for OYA GAME AI.

This is an algorithmic learner, not a pretrained language model. It learns action
values from state transitions and explicit outcome feedback. Screen encoding is
intentionally small so it can run on low-memory Windows PCs.
"""
from __future__ import annotations

import json
import math
import os
import random
import re
import tempfile
from pathlib import Path
from typing import Iterable

ACTIONS = ("wait", "w", "a", "s", "d", "space")
DEFAULT_ALPHA = 0.18
DEFAULT_GAMMA = 0.92
DEFAULT_EPSILON = 0.35
MIN_EPSILON = 0.06


def encode_screen(image) -> str:
    """Turn a PIL image into a compact 8x6 luminance state signature."""
    gray = image.convert("L").resize((8, 6))
    # Four luminance levels per cell; 48 cells form a compact state key.
    values = []
    for pixel in gray.getdata():
        values.append(str(min(3, int(pixel) // 64)))
    return "".join(values)


class QLearningBrain:
    """Persistent tabular Q-learning policy with user-confirmed rewards."""

    def __init__(self, game_name: str, storage_dir=None, seed=None):
        self.game_name = (game_name or "default").strip()[:80]
        safe = re.sub(r"[^a-zA-Z0-9_-]+", "_", self.game_name).strip("_") or "default"
        if storage_dir is None:
            root = os.environ.get("LOCALAPPDATA") or str(Path.home() / "AppData" / "Local")
            storage_dir = Path(root) / "OYA GAME AI" / "learning"
        self.storage_dir = Path(storage_dir)
        self.path = self.storage_dir / (safe.lower() + ".json")
        self.random = random.Random(seed)
        self.q: dict[str, dict[str, float]] = {}
        self.steps = 0
        self.feedback_count = 0
        self.pending = None
        self.load()

    @property
    def epsilon(self):
        # Exploration gradually decreases as the game-specific experience grows.
        return max(MIN_EPSILON, DEFAULT_EPSILON * math.exp(-self.steps / 500.0))

    def values(self, state: str):
        row = self.q.setdefault(state, {})
        return {action: float(row.get(action, 0.0)) for action in ACTIONS}

    def choose_action(self, state: str) -> str:
        values = self.values(state)
        if self.random.random() < self.epsilon:
            action = self.random.choice(ACTIONS)
        else:
            best = max(values.values())
            candidates = [a for a in ACTIONS if values[a] == best]
            action = self.random.choice(candidates)
        self.pending = (state, action)
        self.steps += 1
        return action

    def learn(self, next_state: str, reward: float, terminal=False):
        """Apply one Q-learning update using the latest action and observed result."""
        if self.pending is None:
            return False
        state, action = self.pending
        row = self.q.setdefault(state, {})
        old = float(row.get(action, 0.0))
        future = 0.0 if terminal else max(self.values(next_state).values())
        target = float(reward) + DEFAULT_GAMMA * future
        row[action] = old + DEFAULT_ALPHA * (target - old)
        self.pending = None
        self.feedback_count += 1
        return True

    def reward(self, outcome: str, next_state: str):
        """Translate explicit user feedback into a bounded learning reward."""
        labels = {
            "good": 1.0,
            "bad": -1.0,
            "neutral": 0.0,
        }
        if outcome not in labels:
            raise ValueError("outcome must be good, bad, or neutral")
        return self.learn(next_state, labels[outcome])

    def save(self):
        self.storage_dir.mkdir(parents=True, exist_ok=True)
        payload = {
            "version": 1,
            "game_name": self.game_name,
            "steps": self.steps,
            "feedback_count": self.feedback_count,
            "q": self.q,
        }
        fd, temp_name = tempfile.mkstemp(prefix=self.path.name, suffix=".tmp", dir=str(self.storage_dir))
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as stream:
                json.dump(payload, stream, ensure_ascii=False, separators=(",", ":"))
            os.replace(temp_name, self.path)
        finally:
            if os.path.exists(temp_name):
                os.unlink(temp_name)

    def load(self):
        try:
            payload = json.loads(self.path.read_text(encoding="utf-8"))
            if payload.get("version") != 1:
                return
            self.steps = max(0, int(payload.get("steps", 0)))
            self.feedback_count = max(0, int(payload.get("feedback_count", 0)))
            raw = payload.get("q", {})
            if isinstance(raw, dict):
                self.q = {
                    str(state): {
                        str(action): max(-100.0, min(100.0, float(value)))
                        for action, value in row.items() if action in ACTIONS
                    }
                    for state, row in raw.items() if isinstance(row, dict)
                }
        except (OSError, ValueError, TypeError, json.JSONDecodeError):
            self.q = {}
            self.steps = 0
            self.feedback_count = 0

    def summary(self):
        return {
            "game": self.game_name,
            "states": len(self.q),
            "steps": self.steps,
            "feedback": self.feedback_count,
            "exploration": round(self.epsilon, 3),
            "file": str(self.path),
        }
