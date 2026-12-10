"""A match against the AI: the screen where it is played, the pause over it and its end; and what a
match screen needs from a minigame to draw it and to sound it (`MatchRenderer`, `MatchSounds`)."""

from collections.abc import Callable, Sequence
from typing import Any, Protocol

import pygame

from party.core.events import GOAL_SCORED, GameEvents, MatchEvents
from party.core.flow import FlowEvent
from party.core.hud import Hud
from party.core.keyboard import BACK_KEY, KeyboardController
from party.core.loop import NANOSECONDS_PER_SECOND, GameLoop
from party.core.services import Sound
from party.core.state import State
from party.screens.menus import MenuItem, MenuScreen
from party.screens.screen import Screen, interface_sound

DIM_ALPHA: int = 150  # of 255: how much the pause darkens the stopped match under it
END_MENU_OFFSET: int = 110  # pixels below the centre: the end's options go under the HUD's result
END_INPUT_DELAY_NS: int = NANOSECONDS_PER_SECOND // 2  # how long the end of a match ignores keys


class MatchRenderer[S](Protocol):
    """How a minigame draws a frame between its last two states (interpolation, ADR 0009)."""

    def draw(self, surface: pygame.Surface, previous: S, current: S, alpha: float) -> None: ...


class MatchSounds[S](Protocol):
    """How a minigame plays what happens in a match: it follows each match from its first state and
    hears every state of each frame, oldest first, so a frame that ran two ticks misses neither
    (ADR 0056)."""

    def start(self, first: S) -> None: ...

    def hear(self, states: Sequence[S]) -> None: ...


class Silent:
    """The sounds of a match screen built without any, as the tests that do not listen: nothing to
    follow, nothing to play. A Null Object, as the null audio service: from the Service Locator
    chapter of the book P4 follows (Nystrom), not from the slides. The goal and the end still
    sound, from the game events."""

    __slots__ = ()

    def start(self, first: object) -> None:
        """Nothing to follow."""

    def hear(self, states: Sequence[object]) -> None:
        """Nothing to play."""


SILENT: Silent = Silent()


def is_key_down(key: int) -> bool:
    """Whether `key` is down now. SDL keeps the state of every key, even of the presses a menu
    took, so the answer is right as play comes back from the pause."""
    return pygame.key.get_pressed()[key]


class PlayingScreen[S: State[Any]](Screen):
    """The match. The keys go to the keyboard controller, except Esc, which goes back: to the
    pause. The match lives in this object, outside Q: a DFA remembers only its state (P5 p.7), and
    the match has to outlive a pause. `enter` and `exit` do the same whatever the way in or out (P5
    p.19), so a new match is made by the option that asks for one, before the flow moves here. The
    match's goals and end go out as game events (ADR 0033): the end moves the flow, through whoever
    hears it, and the HUD hears the goals while the match is on screen, from `enter` to `exit`. The
    rest of what happens in it, the minigame's `sounds` hear from the states of each frame."""

    __slots__ = (
        "_keyboard", "_make_match", "_renderer", "_hud", "_events", "_match_events", "_is_down", "_sounds", "_match",
    )

    def __init__(
        self,
        keyboard: KeyboardController,
        make_match: Callable[[KeyboardController], GameLoop[S]],
        renderer: MatchRenderer[S],
        hud: Hud,
        events: GameEvents,
        is_down: Callable[[int], bool] = is_key_down,
        sounds: MatchSounds[S] = SILENT,
    ) -> None:
        self._keyboard: KeyboardController = keyboard
        self._make_match: Callable[[KeyboardController], GameLoop[S]] = make_match
        self._renderer: MatchRenderer[S] = renderer
        self._hud: Hud = hud
        self._events: GameEvents = events
        self._match_events: MatchEvents = MatchEvents(events)  # the producer: what changed in each frame
        self._is_down: Callable[[int], bool] = is_down
        self._sounds: MatchSounds[S] = sounds
        self._match: GameLoop[S] | None = None

    @property
    def match(self) -> GameLoop[S] | None:
        """The match being played or paused, or None before the first one."""
        return self._match

    def new_match(self) -> None:
        """Make a new match, which starts when the flow enters this screen; the old one is dropped."""
        match = self._make_match(self._keyboard)
        self._match = match
        self._match_events.start(match.current)
        self._sounds.start(match.current)

    def enter(self) -> None:
        """Start or resume the match, with the movement keys that are already down (ADR 0024), and
        have the HUD hear the goals. Whoever subscribes unsubscribes (P7 p.25): `exit` does."""
        self._loop().resume()  # a new match was never paused, and resume leaves it as it is
        self._keyboard.hold_pressed(self._is_down)
        self._events.subscribe(GOAL_SCORED, self._hud.goal)

    def exit(self) -> None:
        """Stop the clock, let go of every key and stop the HUD hearing goals, whether to the
        pause, to the end or out."""
        self._loop().pause()
        self._keyboard.let_go()
        self._events.unsubscribe(GOAL_SCORED, self._hud.goal)

    def key_down(self, key: int) -> FlowEvent | None:
        if key == BACK_KEY:
            interface_sound(Sound.MENU_BACK)
            return FlowEvent.BACK
        self._keyboard.press(key)
        return None

    def key_up(self, key: int) -> None:
        self._keyboard.release(key)

    def update(self, frame_ns: int) -> FlowEvent | None:
        """The match's frame, then what changed in it goes out as game events (P7 p.3), and its
        states to the sounds. The screen says nothing to the flow: the end reaches it as an event,
        at the start of the next frame."""
        loop = self._loop()
        loop.advance(frame_ns)
        self._match_events.watch(loop.current)
        self._sounds.hear(loop.frame_states)
        return None

    def draw(self, surface: pygame.Surface) -> None:
        loop = self._loop()
        self._renderer.draw(surface, loop.previous, loop.current, loop.alpha)
        self._hud.draw(surface, loop.current)  # over the minigame: the score, and who won at the end

    def _loop(self) -> GameLoop[S]:
        if self._match is None:
            raise RuntimeError("no match: the option that leads here must call new_match first")
        return self._match


class PauseScreen(MenuScreen):
    """The pause, over the stopped match, darkened. It has only the options that do something in
    M1: "Opções" comes in when there is something in it. Esc goes back, that is, to the match."""

    __slots__ = ("_under", "_dim")

    def __init__(self, under: Screen) -> None:
        super().__init__("PAUSA", (
            MenuItem("Continuar", FlowEvent.RESUME),
            MenuItem("Menu principal", FlowEvent.TO_MENU),
            MenuItem("Sair", FlowEvent.QUIT),
        ))
        self._under: Screen = under
        self._dim: pygame.Surface | None = None  # made on the first draw, at the window's size

    def _draw_under(self, surface: pygame.Surface) -> None:
        self._under.draw(surface)
        if self._dim is None or self._dim.get_size() != surface.get_size():
            self._dim = pygame.Surface(surface.get_size())  # black, as every new surface
            self._dim.set_alpha(DIM_ALPHA)
        surface.blit(self._dim, (0, 0))


class MatchOverScreen(MenuScreen):
    """The end of a match, over its last frame, where the HUD shows who won. It comes without the
    player asking for it, so for a moment it ignores the keys: a key meant for the match must not
    choose for the player. Until then it shows no options either, so every option on screen takes
    keys. Esc goes back, to the main menu."""

    __slots__ = ("_under", "_shown_ns")

    def __init__(self, under: Screen, rematch: Callable[[], None]) -> None:
        super().__init__(None, (
            MenuItem("Revanche", FlowEvent.REMATCH, rematch),
            MenuItem("Menu principal", FlowEvent.TO_MENU),
        ))
        self._under: Screen = under
        self._shown_ns: int = 0

    def enter(self) -> None:
        super().enter()
        self._shown_ns = 0

    def update(self, frame_ns: int) -> FlowEvent | None:
        self._shown_ns += frame_ns
        return None

    def key_down(self, key: int) -> FlowEvent | None:
        return super().key_down(key) if self._ready() else None

    def draw(self, surface: pygame.Surface) -> None:
        if self._ready():
            super().draw(surface)
        else:
            self._draw_under(surface)  # the result alone, until the options take keys

    def _ready(self) -> bool:
        """Whether the moment that ignores the keys is over."""
        return self._shown_ns >= END_INPUT_DELAY_NS

    def _draw_under(self, surface: pygame.Surface) -> None:
        self._under.draw(surface)

    def _panel_top(self, surface: pygame.Surface, height: int) -> int:
        return surface.get_height() // 2 + END_MENU_OFFSET
