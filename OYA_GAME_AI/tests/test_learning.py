import tempfile, unittest
from PIL import Image
from oya_game_ai.learning import QLearningBrain, encode_screen, ACTIONS, MOVEMENT_ACTIONS

class LearningTests(unittest.TestCase):
    def test_encoder(self):
        image = Image.new("RGB", (64, 48), (128, 128, 128))
        self.assertEqual(len(encode_screen(image)), 48)
        self.assertEqual(encode_screen(image), encode_screen(image))

    def test_action_allowlist(self):
        with tempfile.TemporaryDirectory() as folder:
            self.assertIn(QLearningBrain("Test", folder, seed=2).choose_action("s"), ACTIONS)

    def test_exploration_does_not_stick_on_wait(self):
        with tempfile.TemporaryDirectory() as folder:
            brain = QLearningBrain("Test", folder, seed=4)
            actions = [brain.choose_action("same-state") for _ in range(1)]
            self.assertIn(actions[0], MOVEMENT_ACTIONS)

    def test_wait_is_not_default_when_values_tie(self):
        with tempfile.TemporaryDirectory() as folder:
            brain = QLearningBrain("Test", folder, seed=3)
            brain.q["s"] = {a: 0.0 for a in ACTIONS}
            brain.steps = 10000  # deterministic exploitation path
            for _ in range(50):
                self.assertIn(brain.choose_action("s"), MOVEMENT_ACTIONS)

    def test_avoids_repeating_the_same_action(self):
        with tempfile.TemporaryDirectory() as folder:
            brain = QLearningBrain("Test", folder, seed=3)
            first = brain.choose_action("same-state")
            brain.learn_from_play("changed-state")
            second = brain.choose_action("same-state", avoid=(first,))
            self.assertNotEqual(first, second)

    def test_automatic_reward_without_feedback(self):
        with tempfile.TemporaryDirectory() as folder:
            brain = QLearningBrain("Test", folder, seed=2)
            brain.pending = ("state-a", "w")
            self.assertGreater(brain.learn_from_play("state-b"), 0)
            self.assertEqual(brain.auto_updates, 1)
            self.assertIsNone(brain.pending)

    def test_stagnation_penalty(self):
        with tempfile.TemporaryDirectory() as folder:
            brain = QLearningBrain("Test", folder, seed=2)
            brain.pending = ("same", "wait")
            self.assertLess(brain.learn_from_play("same"), 0)

    def test_persistent_per_game_learning(self):
        with tempfile.TemporaryDirectory() as folder:
            first = QLearningBrain("Roblox Obby", folder, seed=1)
            first.pending = ("state-a", "space")
            first.learn_from_play("state-b")
            first.save()
            second = QLearningBrain("Roblox Obby", folder, seed=2)
            self.assertEqual(second.values("state-a")["space"], first.values("state-a")["space"])
            self.assertEqual(second.auto_updates, 1)
            self.assertIn("state-b", second.visits)

    def test_games_separate(self):
        with tempfile.TemporaryDirectory() as folder:
            self.assertNotEqual(QLearningBrain("Game A", folder).path, QLearningBrain("Game B", folder).path)

if __name__ == "__main__":
    unittest.main()
