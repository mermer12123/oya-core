import unittest
from oya_game_ai.adapters import GameAdapter


class AdapterTests(unittest.TestCase):
    def test_base_adapter_reports_unsupported(self):
        self.assertFalse(GameAdapter().supported)


class OYABrainControllerTests(unittest.TestCase):
    def test_controller_actions_are_bounded(self):
        from oya_game_ai.agent import KEYS
        self.assertEqual(set(KEYS), {"wait", "w", "a", "s", "d", "wa", "wd", "sa", "sd", "space"})
        self.assertEqual(KEYS["wait"], ())
        self.assertEqual(KEYS["space"], ("space",))

    def test_agent_starts_in_stopped_state_without_manual_feedback_api(self):
        from oya_game_ai.agent import GameAgent
        agent = GameAgent()
        self.assertFalse(agent.running)
        self.assertIsNone(agent.brain)
        self.assertFalse(hasattr(agent, "give_feedback"))


if __name__ == "__main__":
    unittest.main()
