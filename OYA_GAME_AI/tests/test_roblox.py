import tempfile, unittest, os, time
from pathlib import Path
from oya_game_ai.roblox import detect_roblox_experience

class RobloxLogTests(unittest.TestCase):
    def test_detects_place_id_and_logged_name(self):
        with tempfile.TemporaryDirectory() as folder:
            log = Path(folder) / "Player_test.log"
            log.write_text('Joining game placeId: 123456789 universeName: "Example Obby"\n', encoding="utf-8")
            result = detect_roblox_experience(Path(folder), now=time.time())
            self.assertEqual(result["place_id"], "123456789")
            self.assertEqual(result["name"], "Example Obby")
            self.assertEqual(result["profile"], "Roblox Place 123456789")

    def test_ignores_old_logs(self):
        with tempfile.TemporaryDirectory() as folder:
            log = Path(folder) / "Player_old.log"
            log.write_text("placeId: 123456789", encoding="utf-8")
            old = time.time() - 7200
            os.utime(log, (old, old))
            self.assertIsNone(detect_roblox_experience(Path(folder), now=time.time()))

    def test_no_place_id_returns_none(self):
        with tempfile.TemporaryDirectory() as folder:
            (Path(folder) / "Player_test.log").write_text("Roblox started", encoding="utf-8")
            self.assertIsNone(detect_roblox_experience(Path(folder), now=time.time()))

if __name__ == "__main__":
    unittest.main()
