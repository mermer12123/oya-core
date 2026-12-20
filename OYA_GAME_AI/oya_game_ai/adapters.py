"""Game-specific integrations must be explicitly validated and permitted."""
class GameAdapter:
    supported = False
    game_id = "base"
    def start(self):
        raise NotImplementedError("No validated game adapter is installed.")
    def stop(self):
        return None
