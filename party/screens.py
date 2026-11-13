"""The screens of the game's flow: one object per state of the DFA in `party.core.flow` (State,
P4 pp.20-22; P5 pp.19-24). The window loop hands the screen that is on each key, each frame and
the drawing, and the same key does something different on each screen."""

from collections.abc import Callable, Sequence
from dataclasses import dataclass
from typing import Any, Protocol

import pygame

from party.core.flow import FlowEvent
from party.core.hud import BACKDROP_COLOUR, TEXT_COLOUR, Colour, Hud
from party.core.keyboard import BACK_KEY, KeyboardController
from party.core.loop import NANOSECONDS_PER_SECOND, GameLoop
from party.core.state import Outcome, State

UP_KEYS: frozenset[int] = frozenset({pygame.K_UP, pygame.K_w})
DOWN_KEYS: frozenset[int] = frozenset({pygame.K_DOWN, pygame.K_s})
CONFIRM_KEYS: frozenset[int] = frozenset({pygame.K_RETURN, pygame.K_KP_ENTER, pygame.K_SPACE})
TITLE_SIZE: int = 72  # pixels: the default font's height for a menu's title
ITEM_SIZE: int = 48  # pixels: the default font's height for each option, readable from the sofa
LINE_GAP: int = 12  # pixels between two lines of a menu
MARKER: str = ">"  # on the left of the chosen option, so the choice does not rest on colour alone
MARKER_GAP: int = 16  # pixels between the marker and its option
PANEL_PADDING: int = 32  # pixels of backdrop around a menu's lines
CHOSEN_COLOUR: Colour = (255, 210, 90)
MENU_BACKGROUND: Colour = (20, 24, 32)  # behind the menus outside a match
DIM_ALPHA: int = 150  # of 255: how much the pause darkens the stopped match under it
END_MENU_OFFSET: int = 110  # pixels below the centre: the end's options go under the HUD's result
END_INPUT_DELAY_NS: int = NANOSECONDS_PER_SECOND // 2  # how long the end of a match ignores keys
GAME_TITLE: str = "PARTY GAME"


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


@dataclass(frozen=True, slots=True)
class MenuItem:
    """One option of a menu: its words, the input symbol it gives the flow, and what it does just
    before that, if anything (a new match, for instance)."""

    label: str
    event: FlowEvent
    action: Callable[[], None] | None = None


class MenuScreen(Screen):
    """A list of options: up and down move the choice, Enter or Space confirms it, and Esc goes
    back. The menus that differ only in their options are objects of this class; the screens that
    behave differently are subclasses. pygame makes a new surface for every text it renders, so a
    menu renders its lines once, the first time it is drawn, as one panel per chosen option, and
    every frame after that reuses them (as the HUD does)."""

    __slots__ = ("_title", "_items", "_chosen", "_panels")

    def __init__(self, title: str | None, items: Sequence[MenuItem]) -> None:
        if not items:
            raise ValueError("a menu needs at least one option")
        self._title: str | None = title
        self._items: tuple[MenuItem, ...] = tuple(items)
        self._chosen: int = 0
        self._panels: tuple[pygame.Surface, ...] = ()  # one per option, rendered on the first draw

    @property
    def chosen(self) -> MenuItem:
        return self._items[self._chosen]

    @property
    def items(self) -> tuple[MenuItem, ...]:
        """The options, top to bottom."""
        return self._items

    def enter(self) -> None:
        """Each visit starts on the first option, the one most often wanted."""
        self._chosen = 0

    def key_down(self, key: int) -> FlowEvent | None:
        if key in UP_KEYS:
            self._chosen = (self._chosen - 1) % len(self._items)
        elif key in DOWN_KEYS:
            self._chosen = (self._chosen + 1) % len(self._items)
        elif key in CONFIRM_KEYS:
            item = self._items[self._chosen]
            if item.action is not None:
                item.action()
            return item.event
        elif key == BACK_KEY:
            return self.back()
        return None

    def back(self) -> FlowEvent | None:
        """What Esc means on this menu: going back, unless a subclass says otherwise."""
        return FlowEvent.BACK

    def draw(self, surface: pygame.Surface) -> None:
        self._draw_under(surface)
        if not self._panels:
            self._panels = self._render_panels()
        panel = self._panels[self._chosen]
        left = (surface.get_width() - panel.get_width()) / 2
        surface.blit(panel, (left, self._panel_top(surface, panel)))

    def _draw_under(self, surface: pygame.Surface) -> None:
        """What the menu goes over: a plain background, unless a subclass says otherwise."""
        surface.fill(MENU_BACKGROUND)

    def _panel_top(self, surface: pygame.Surface, panel: pygame.Surface) -> float:
        """Where the menu's panel starts: centred, unless a subclass says otherwise."""
        return (surface.get_height() - panel.get_height()) / 2

    def _render_panels(self) -> tuple[pygame.Surface, ...]:
        """The title and the options on a dark backdrop, once for each option that can be chosen:
        the chosen one in another colour and with the marker on its left."""
        pygame.font.init()  # safe to call again; the menu may be made before pygame.init()
        title_font = pygame.font.Font(None, TITLE_SIZE)
        item_font = pygame.font.Font(None, ITEM_SIZE)
        title = None if self._title is None else title_font.render(self._title, True, TEXT_COLOUR)
        marker = item_font.render(MARKER, True, CHOSEN_COLOUR)
        plain = [item_font.render(item.label, True, TEXT_COLOUR) for item in self._items]
        lit = [item_font.render(item.label, True, CHOSEN_COLOUR) for item in self._items]
        lines_width = max(line.get_width() for line in plain) + 2 * (marker.get_width() + MARKER_GAP)
        width = max(lines_width, 0 if title is None else title.get_width()) + 2 * PANEL_PADDING
        title_height = 0 if title is None else title.get_height() + LINE_GAP
        lines_height = sum(line.get_height() for line in plain) + LINE_GAP * (len(plain) - 1)
        height = title_height + lines_height + 2 * PANEL_PADDING
        panels: list[pygame.Surface] = []
        for chosen in range(len(self._items)):
            panel = pygame.Surface((width, height))
            panel.fill(BACKDROP_COLOUR)
            top = PANEL_PADDING
            if title is not None:
                panel.blit(title, ((width - title.get_width()) / 2, top))
                top += title_height
            for index, (normal, highlighted) in enumerate(zip(plain, lit)):
                line = highlighted if index == chosen else normal
                left = (width - line.get_width()) / 2
                panel.blit(line, (left, top))
                if index == chosen:
                    panel.blit(marker, (left - MARKER_GAP - marker.get_width(), top))
                top += line.get_height() + LINE_GAP
            panels.append(panel)
        return tuple(panels)


class MainMenuScreen(MenuScreen):
    """The first screen, q0. Esc does not close the game from here: it moves the choice to "Sair",
    which Enter then confirms, so two quick presses of Esc never close the game by mistake."""

    __slots__ = ()

    def __init__(self) -> None:
        super().__init__(GAME_TITLE, (MenuItem("Jogar", FlowEvent.PLAY), MenuItem("Sair", FlowEvent.QUIT)))

    def back(self) -> FlowEvent | None:
        self._chosen = len(self._items) - 1  # "Sair", the last option
        return None


class MatchRenderer[S](Protocol):
    """How a minigame draws a frame between its last two states (interpolation, ADR 0009)."""

    def draw(self, surface: pygame.Surface, previous: S, current: S, alpha: float) -> None: ...


def is_key_down(key: int) -> bool:
    """Whether `key` is down now. SDL keeps the state of every key, even of the presses a menu
    took, so the answer is right as play comes back from the pause."""
    return pygame.key.get_pressed()[key]


class PlayingScreen[S: State[Any]](Screen):
    """The match. The keys go to the keyboard controller, except Esc, which goes back: to the
    pause. The match lives in this object, outside Q: a DFA remembers only its state (P5 p.7), and
    the match has to outlive a pause. `enter` and `exit` do the same whatever the way in or out (P5
    p.19), so a new match is made by the option that asks for one, before the flow moves here."""

    __slots__ = ("_keyboard", "_make_match", "_renderer", "_hud", "_is_down", "_match")

    def __init__(
        self,
        keyboard: KeyboardController,
        make_match: Callable[[KeyboardController], GameLoop[S]],
        renderer: MatchRenderer[S],
        hud: Hud,
        is_down: Callable[[int], bool] = is_key_down,
    ) -> None:
        self._keyboard: KeyboardController = keyboard
        self._make_match: Callable[[KeyboardController], GameLoop[S]] = make_match
        self._renderer: MatchRenderer[S] = renderer
        self._hud: Hud = hud
        self._is_down: Callable[[int], bool] = is_down
        self._match: GameLoop[S] | None = None

    @property
    def match(self) -> GameLoop[S] | None:
        """The match being played or paused, or None before the first one."""
        return self._match

    def new_match(self) -> None:
        """Make a new match, which starts when the flow enters this screen; the old one is dropped."""
        self._match = self._make_match(self._keyboard)

    def enter(self) -> None:
        """Start or resume the match, with the movement keys that are already down (ADR 0024)."""
        self._loop().resume()  # a new match was never paused, and resume leaves it as it is
        self._keyboard.hold_pressed(self._is_down)

    def exit(self) -> None:
        """Stop the clock and let go of every key, whether to the pause, to the end or out."""
        self._loop().pause()
        self._keyboard.let_go()

    def key_down(self, key: int) -> FlowEvent | None:
        if key == BACK_KEY:
            return FlowEvent.BACK
        self._keyboard.press(key)
        return None

    def key_up(self, key: int) -> None:
        self._keyboard.release(key)

    def update(self, frame_ns: int) -> FlowEvent | None:
        loop = self._loop()
        loop.advance(frame_ns)
        return None if loop.current.outcome is Outcome.PLAYING else FlowEvent.MATCH_ENDED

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

    def _panel_top(self, surface: pygame.Surface, panel: pygame.Surface) -> float:
        return surface.get_height() / 2 + END_MENU_OFFSET
