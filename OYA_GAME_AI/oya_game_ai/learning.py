"""Tabular Q-learning with bounded exploration and intrinsic screen rewards."""
from __future__ import annotations
import json, math, os, random, re, tempfile
from pathlib import Path

# WAIT is deliberately not the default: OYA should physically explore.
ACTIONS = ("w", "a", "s", "d", "wa", "wd", "sa", "sd", "space", "wait")
MOVEMENT_ACTIONS = ACTIONS[:-1]
DEFAULT_ALPHA, DEFAULT_GAMMA = 0.18, 0.92

def encode_screen(image) -> str:
    gray = image.convert("L").resize((8, 6))
    return "".join(str(min(3, int(pixel) // 64)) for pixel in gray.getdata())

class QLearningBrain:
    def __init__(self, game_name: str, storage_dir=None, seed=None):
        self.game_name = (game_name or "default").strip()[:80]
        safe = re.sub(r"[^a-zA-Z0-9_-]+", "_", self.game_name).strip("_") or "default"
        if storage_dir is None:
            root = os.environ.get("LOCALAPPDATA") or str(Path.home() / "AppData" / "Local")
            storage_dir = Path(root) / "OYA GAME AI" / "learning"
        self.storage_dir = Path(storage_dir)
        self.path = self.storage_dir / (safe.lower() + ".json")
        self.random = random.Random(seed)
        self.q, self.visits, self.transitions = {}, {}, {}
        self.steps = self.auto_updates = 0
        self.total_reward = 0.0
        self.pending = None
        self.load()

    @property
    def epsilon(self):
        return max(0.12, 0.40 * math.exp(-self.steps / 900.0))

    def values(self, state):
        row = self.q.setdefault(state, {})
        return {a: float(row.get(a, 0.0)) for a in ACTIONS}

    def choose_action(self, state, preferred=None):
        values = self.values(state)
        if preferred in ACTIONS:
            self.pending = (state, preferred)
            self.steps += 1
            return preferred
        # Keep a small idle chance, but spend exploration on actual controls.
        if self.random.random() < self.epsilon:
            action = "wait" if self.random.random() < 0.04 else self.random.choice(MOVEMENT_ACTIONS)
        else:
            movement_best = max(values[a] for a in MOVEMENT_ACTIONS)
            # WAIT is selected only when it has a clearly better learned value.
            if values["wait"] > movement_best + 0.15:
                action = "wait"
            else:
                best = movement_best
                action = self.random.choice([a for a in MOVEMENT_ACTIONS if values[a] == best])
        self.pending = (state, action)
        self.steps += 1
        return action

    def learn(self, next_state, reward):
        if self.pending is None:
            return False
        state, action = self.pending
        row = self.q.setdefault(state, {})
        old = float(row.get(action, 0.0))
        future = max(self.values(next_state).values())
        row[action] = old + DEFAULT_ALPHA * (float(reward) + DEFAULT_GAMMA * future - old)
        self.pending = None
        return True

    def learn_from_play(self, next_state):
        """Reward new visual states/transitions and penalize unchanged screens."""
        if self.pending is None:
            return 0.0
        previous, action = self.pending
        visits = self.visits.get(next_state, 0)
        key = previous + ":" + action + ":" + next_state
        transition_visits = self.transitions.get(key, 0)
        if next_state == previous:
            reward = -0.25
        else:
            reward = 0.65 / math.sqrt(1 + visits) + 0.25 / math.sqrt(1 + transition_visits)
        self.visits[next_state] = visits + 1
        self.transitions[key] = transition_visits + 1
        self.learn(next_state, reward)
        self.auto_updates += 1
        self.total_reward += reward
        return reward

    def save(self):
        self.storage_dir.mkdir(parents=True, exist_ok=True)
        payload = {"version": 3, "game_name": self.game_name, "steps": self.steps,
                   "auto_updates": self.auto_updates, "total_reward": self.total_reward,
                   "q": self.q, "visits": self.visits, "transitions": self.transitions}
        fd, tmp = tempfile.mkstemp(prefix=self.path.name, suffix=".tmp", dir=str(self.storage_dir))
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as f:
                json.dump(payload, f, ensure_ascii=False, separators=(",", ":"))
            os.replace(tmp, self.path)
        finally:
            if os.path.exists(tmp):
                os.unlink(tmp)

    def load(self):
        try:
            p = json.loads(self.path.read_text(encoding="utf-8"))
            if p.get("version") not in (1, 2, 3):
                return
            self.steps = max(0, int(p.get("steps", 0)))
            self.auto_updates = max(0, int(p.get("auto_updates", p.get("feedback_count", 0))))
            self.total_reward = float(p.get("total_reward", 0.0))
            self.q = {str(s): {str(a): max(-100.0, min(100.0, float(v)))
                      for a, v in row.items() if a in ACTIONS}
                      for s, row in p.get("q", {}).items() if isinstance(row, dict)}
            self.visits = {str(k): max(0, int(v)) for k, v in p.get("visits", {}).items()}
            self.transitions = {str(k): max(0, int(v)) for k, v in p.get("transitions", {}).items()}
        except (OSError, ValueError, TypeError, json.JSONDecodeError):
            self.q, self.visits, self.transitions = {}, {}, {}
            self.steps = self.auto_updates = 0
            self.total_reward = 0.0

    def summary(self):
        return {"game": self.game_name, "states": len(self.q), "steps": self.steps,
                "auto_updates": self.auto_updates, "exploration": round(self.epsilon, 3),
                "file": str(self.path)}
