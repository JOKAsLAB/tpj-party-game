import unittest
from collections.abc import Sequence

import pygame

from party.core.services import services
from party.screens.menus import MainMenuScreen
from party.screens.rooms import PanelScreen
from party.screens.screen import MENU_BACKGROUND, Screen
from tests.doubles import STUB_BACKGROUND, StubImages
from tests.screen_doubles import SIZE


class _Notice(PanelScreen):
    """The smallest panel screen: one line."""

    def _text(self) -> Sequence[str]:
        return ("Uma linha",)


class MenuBackgroundTest(unittest.TestCase):
    """What the menus outside a match go over (ADR 0060): a menu and a panel screen, which draw
    their backgrounds each in its own way."""

    def _corner(self, screen: Screen) -> tuple[int, ...]:
        surface = pygame.Surface(SIZE)
        screen.enter()
        screen.draw(surface)
        return tuple(surface.get_at((0, 0)))[:3]

    def test_the_menus_go_over_the_picture_when_the_images_service_has_one(self) -> None:
        services.provide_images(StubImages(SIZE))
        self.addCleanup(services.provide_images, None)  # the null service back, for the tests after
        for screen in (MainMenuScreen(), _Notice("Aviso")):
            with self.subTest(screen=type(screen).__name__):
                self.assertEqual(self._corner(screen), STUB_BACKGROUND)

    def test_with_no_picture_they_go_over_the_plain_colour(self) -> None:
        for screen in (MainMenuScreen(), _Notice("Aviso")):
            with self.subTest(screen=type(screen).__name__):
                self.assertEqual(self._corner(screen), MENU_BACKGROUND)


if __name__ == "__main__":
    unittest.main()
