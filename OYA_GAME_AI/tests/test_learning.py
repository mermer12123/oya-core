import tempfile
import unittest
from pathlib import Path
from PIL import Image

from oya_game_ai.learning import QLearningBrain, encode_screen, ACTIONS


class LearningTests(unittest.TestCase):
    def test_screen_encoder_is_compact_and_repeatable(self):
        image = Image.new("RGB", (64, 48), (128, 128, 128))
        state = encode_screen(image)
        self.assertEqual(len(state), 48)
        self.assertEqual(state, encode_screen(image))

    def test_action_is_in_allowlist(self):
        with tempfile.TemporaryDirectory() as folder:
            brain = QLearningBrain("TestGame", folder, seed=4)
            self.assertIn(brain.choose_action("state-a"), ACTIONS)

    def test_positive_feedback_increases_action_value(self):
        with tempfile.TemporaryDirectory() as folder:
            brain = QLearningBrain("TestGame", folder, seed=1)
            brain.pending = ("state-a", "w")
            before = brain.values("state-a")["w"]
            self.assertTrue(brain.reward("good", "state-b"))
            self.assertGreater(brain.values("state-a")["w"], before)

    def test_negative_feedback_decreases_action_value(self):
        with tempfile.TemporaryDirectory() as folder:
            brain = QLearningBrain("TestGame", folder, seed=1)
            brain.pending = ("state-a", "a")
            self.assertTrue(brain.reward("bad", "state-b"))
            self.assertLess(brain.values("state-a")["a"], 0)

    def test_learning_persists_per_game(self):
        with tempfile.TemporaryDirectory() as folder:
            first = QLearningBrain("Roblox Obby", folder, seed=1)
            first.pending = ("state-a", "space")
            first.reward("good", "state-b")
            first.save()
            second = QLearningBrain("Roblox Obby", folder, seed=2)
            self.assertEqual(second.values("state-a")["space"], first.values("state-a")["space"])
            self.assertEqual(second.feedback_count, 1)

    def test_games_have_separate_files(self):
        with tempfile.TemporaryDirectory() as folder:
            a = QLearningBrain("Game A", folder)
            b = QLearningBrain("Game B", folder)
            self.assertNotEqual(a.path, b.path)


if __name__ == "__main__":
    unittest.main()
