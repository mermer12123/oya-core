import unittest
from oya_brain.game_type import classify_game, STRATEGIES
from oya_brain.learning import Brain

class GenreTests(unittest.TestCase):
    def test_title_classification(self):
        self.assertEqual(classify_game("Roblox - Tower Obby", None)[0], "obby")
        self.assertEqual(classify_game("Roblox - Horror Doors", None)[0], "horror")
        self.assertEqual(classify_game("Roblox - Car Racing", None)[0], "racing")\n        self.assertEqual(classify_game("BloxStrike", None)[0], "fps")\n        self.assertIn("look_left", STRATEGIES["fps"])
    def test_unknown_is_honest(self):
        genre, confidence, _ = classify_game("Roblox", None)
        self.assertEqual(genre, "unknown")
        self.assertEqual(confidence, 0.0)
    def test_genres_have_distinct_action_sets(self):
        self.assertNotEqual(STRATEGIES["obby"], STRATEGIES["racing"])

class LearningActionTests(unittest.TestCase):
    def test_choose_respects_genre_actions(self):
        brain = Brain("test", seed=2)
        for _ in range(20):
            action = brain.choose("state", ("w", "space"))
            self.assertIn(action, ("w", "space"))
            brain.learn("next", .2, allowed_actions=("w", "space"))

if __name__ == "__main__":
    unittest.main()
