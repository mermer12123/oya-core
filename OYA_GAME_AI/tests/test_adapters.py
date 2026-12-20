import unittest
from oya_game_ai.adapters import GameAdapter

class AdapterTests(unittest.TestCase):
    def test_base_adapter_reports_unsupported(self):
        self.assertFalse(GameAdapter().supported)

if __name__ == "__main__":
    unittest.main()
