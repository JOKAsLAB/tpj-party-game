"""The base of the screens of the game's flow: one object per state of the DFA in
`party.core.flow` (State, P4 pp.20-22; P5 pp.19-24). The window loop hands the screen that is on
each key, each frame and the drawing, and the same key does something different on each screen.
Here too is what the screens share: the keys of the menus, their background and the sounds of the
interface."""

import pygame

from party.core.flow import FlowEvent
from party.core.hud import Colour
from party.core.services import Sound, services

UP_KEYS: frozenset[int] = frozenset({pygame.K_UP, pygame.K_w})
DOWN_KEYS: frozenset[int] = frozenset({pygame.K_DOWN, pygame.K_s})
CONFIRM_KEYS: frozenset[int] = frozenset({pygame.K_RETURN, pygame.K_KP_ENTER, pygame.K_SPACE})
MENU_BACKGROUND: Colour = (20, 24, 32)  # behind the menus outside a match


def interface_sound(sound: Sound) -> None:
    """Play a sound of the interface through the Service Locator (P4 pp.36-37): the screens never
    know which provider makes it, and the null service keeps the tests silent."""
    services.get_audio().play(sound)


def draw_menu_background(surface: pygame.Surface) -> None:
    """What the menus outside a match go over: the picture from the images service, asked for on
    each frame as the sounds are (P4 pp.36-37; ADR 0060), or the plain colour with the null
    service. A blit at the corner and no scaling: the picture is made at the window's size."""
    picture = services.get_images().menu_background()
    if picture is None:
        surface.fill(MENU_BACKGROUND)
    else:
        surface.blit(picture, (0, 0))


class Screen:
    """State (P4 pp.20-22; P5 p.20): one object per screen of the flow. Here every call does
    nothing, and each screen redefines only what it needs, so the window loop makes the same calls
    whatever the screen, with no `if` on which one is on (P5 p.21). The flow calls `enter` and
    `exit` (P5 p.19); the window loop calls the rest. The EXIT screen is an object of this class."""

    __slots__ = ()

    def enter(self) -> None:
        """Runs once, when the flow moves to this screen."""

    def exit(self) -> None:
        """Runs once, when the flow leaves this screen."""

    def key_down(self, key: int) -> FlowEvent | None:
        """A key went down; returns the input symbol it means for the flow, if any."""
        return None

    def key_up(self, key: int) -> None:
        """A key went up."""

    def update(self, frame_ns: int) -> FlowEvent | None:
        """One frame of real time went by; returns what happened, for the flow, if anything."""
        return None

    def draw(self, surface: pygame.Surface) -> None:
        """Draw the screen on `surface`."""
