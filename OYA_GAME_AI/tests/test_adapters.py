import unittest
from oya_game_ai.adapters import GameAdapter

class AdapterTests(unittest.TestCase):
    def test_base_adapter_reports_unsupported(self):
        self.assertFalse(GameAdapter().supported)

class AgentActionTests(unittest.TestCase):
    def test_valid_key_action_is_bounded(self):
        from oya_game_ai.agent import _parse_action
        self.assertEqual(_parse_action('{"action":"press","key":"w","duration_ms":900}'),
                         {"action":"press","key":"w","duration_ms":500})

    def test_unknown_key_is_rejected(self):
        from oya_game_ai.agent import _parse_action
        self.assertEqual(_parse_action('{"action":"press","key":"f12","duration_ms":100}'),
                         {"action":"wait"})

    def test_invalid_json_waits(self):
        from oya_game_ai.agent import _parse_action
        self.assertEqual(_parse_action("not json"), {"action":"wait"})

    def test_thinking_text_does_not_become_action(self):
        from oya_game_ai.agent import _parse_action
        self.assertEqual(_parse_action("Thinking Process: press w"), {"action":"wait"})

    def test_click_action(self):
        from oya_game_ai.agent import _parse_action
        self.assertEqual(_parse_action('{"action":"click","button":"left"}'),
                         {"action":"click","button":"left"})

if __name__ == "__main__":
    unittest.main()
