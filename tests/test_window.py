import unittest

from party.app import WINDOW_SIZE
from party.core.window import WINDOW_HEIGHT, WINDOW_WIDTH
from party.minigames.hockey import simulation as hockey
from party.minigames.paint import arena as paint
from party.minigames.petanque import simulation as petanque


class WindowTest(unittest.TestCase):
    def test_the_app_opens_the_window_at_the_size_written_in_core(self) -> None:
        self.assertEqual(WINDOW_SIZE, (WINDOW_WIDTH, WINDOW_HEIGHT))

    def test_every_minigames_field_fills_the_window(self) -> None:
        fields = {
            "hockey": (hockey.ARENA_WIDTH, hockey.ARENA_HEIGHT),
            "paint": (paint.ARENA_WIDTH, paint.ARENA_HEIGHT),
            "petanque": (petanque.FIELD_WIDTH, petanque.FIELD_HEIGHT),
        }
        for minigame, size in fields.items():
            with self.subTest(minigame):
                self.assertEqual(size, (WINDOW_WIDTH, WINDOW_HEIGHT))
