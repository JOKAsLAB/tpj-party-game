import unittest

from party.core.state import MinigameId
from party.screens.texts import MINIGAME_NAMES


class MinigameNamesTest(unittest.TestCase):
    def test_every_minigame_has_a_name_to_show(self) -> None:
        """A room of a minigame with no name would crash the list of whoever is looking."""
        self.assertEqual(set(MINIGAME_NAMES), set(MinigameId))


if __name__ == "__main__":
    unittest.main()
