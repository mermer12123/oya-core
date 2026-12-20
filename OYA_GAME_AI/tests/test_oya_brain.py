import tempfile
import unittest
from pathlib import Path
from PIL import Image
from oya_brain.vision import inspect_frame,visual_change
from oya_brain.learning import Brain,ACTIONS

class VisionTests(unittest.TestCase):
    def test_features_are_deterministic(self):
        image=Image.new("RGB",(320,240),(40,100,180))
        self.assertEqual(inspect_frame(image)["state"],inspect_frame(image)["state"])
    def test_same_frame_has_no_change(self):
        image=Image.new("RGB",(320,240),(40,100,180))
        self.assertEqual(visual_change(inspect_frame(image),inspect_frame(image)),0.0)
    def test_different_frame_is_detected(self):
        a=inspect_frame(Image.new("RGB",(320,240),(0,0,0)))
        b=inspect_frame(Image.new("RGB",(320,240),(255,255,255)))
        self.assertGreater(visual_change(a,b),0.1)

class LearningTests(unittest.TestCase):
    def test_learning_persists_between_sessions(self):
        with tempfile.TemporaryDirectory() as folder:
            brain=Brain("BloxStrike",root=folder,seed=1)
            self.assertIn(brain.choose("state-a"),ACTIONS)
            self.assertGreater(brain.learn("state-b",0.4),0)
            brain.save()
            restored=Brain("BloxStrike",root=folder,seed=2)
            self.assertEqual(restored.steps,1)
            self.assertEqual(restored.updates,1)
            self.assertTrue(Path(restored.path).exists())
            self.assertGreater(restored.curiosity,0.0)
            self.assertIn(restored.mood,("meraklı","heyecanlı","sabırsız","sakin"))

    def test_new_visual_state_gets_exploration_bonus(self):
        with tempfile.TemporaryDirectory() as folder:
            brain=Brain("BloxStrike",root=folder,seed=3)
            brain.choose("same")
            first=brain.learn("new-place",0.0)
            brain.choose("same")
            second=brain.learn("new-place",0.0)
            self.assertGreater(first,second)

    def test_action_memory_is_saved(self):
        with tempfile.TemporaryDirectory() as folder:
            brain=Brain("BloxStrike",root=folder,seed=4)
            action=brain.choose("room")
            brain.learn("corridor",0.2)
            brain.save()
            restored=Brain("BloxStrike",root=folder,seed=5)
            self.assertEqual(restored.recent_actions,[action])
            self.assertGreater(restored.action_visits["room"][action],0)

if __name__=="__main__": unittest.main()
