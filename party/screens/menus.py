"""The menus: a list of options that the arrows move and Enter confirms, a menu whose options hang
on an earlier choice, and the main menu, with the codes typed on it."""

from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass

import pygame

from party.core.codes import ALPHABET, OTHER_KEY, CodeRecogniser
from party.core.flow import FlowEvent
from party.core.keyboard import BACK_KEY
from party.core.services import Sound
from party.screens.menu_panel import LINE_GAP, MenuPanel, draw_panel
from party.screens.screen import CONFIRM_KEYS, DOWN_KEYS, UP_KEYS, Screen, draw_menu_background, interface_sound
from party.screens.texts import CODE_NOTICE, GAME_TITLE
from party.ui.panel import centred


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
    behave differently are subclasses. A menu makes its panel once, the first time it is drawn,
    and every frame after that draws the same tree; moving the choice renders nothing."""

    __slots__ = ("_title", "_items", "_chosen", "_panel")

    def __init__(self, title: str | None, items: Sequence[MenuItem]) -> None:
        if not items:
            raise ValueError("a menu needs at least one option")
        self._title: str | None = title
        self._items: tuple[MenuItem, ...] = tuple(items)
        self._chosen: int = 0
        self._panel: MenuPanel | None = None  # made on the first draw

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
            self._move(-1)
        elif key in DOWN_KEYS:
            self._move(1)
        elif key in CONFIRM_KEYS:
            interface_sound(Sound.MENU_CONFIRM)
            item = self._items[self._chosen]
            if item.action is not None:
                item.action()
            return item.event
        elif key == BACK_KEY:
            return self.back()
        return None

    def _move(self, step: int) -> None:
        """Move the choice `step` options, wrapping around. With one option nothing moves, so
        nothing sounds: a sound says something changed."""
        if len(self._items) > 1:
            self._chosen = (self._chosen + step) % len(self._items)
            interface_sound(Sound.MENU_MOVE)

    def back(self) -> FlowEvent | None:
        """What Esc means on this menu, and how it sounds: going back, unless a subclass says otherwise."""
        interface_sound(Sound.MENU_BACK)
        return FlowEvent.BACK

    def draw(self, surface: pygame.Surface) -> None:
        self._draw_under(surface)
        if self._panel is None:
            self._panel = MenuPanel(self._title, [item.label for item in self._items])
        self._panel.choose(self._chosen)
        draw_panel(surface, self._panel, self._panel_top(surface, self._panel.node.size[1]))

    def _draw_under(self, surface: pygame.Surface) -> None:
        """What the menu goes over: the menus' background, unless a subclass says otherwise."""
        draw_menu_background(surface)

    def _panel_top(self, surface: pygame.Surface, height: int) -> int:
        """Where the menu's panel, `height` pixels tall, starts: centred, unless a subclass says otherwise."""
        return centred(surface.get_height(), height)


class ChangingMenuScreen(MenuScreen):
    """A menu whose options hang on a choice made on an earlier screen, as the modes hang on the
    minigame: the petanque has three levels against the AI, the others one. `options` gives them, and
    each visit reads them again; the panel is made again only when they changed."""

    __slots__ = ("_options",)

    def __init__(self, title: str | None, options: Callable[[], Sequence[MenuItem]]) -> None:
        super().__init__(title, options())
        self._options: Callable[[], Sequence[MenuItem]] = options

    def enter(self) -> None:
        items = tuple(self._options())
        if not items:
            raise ValueError("a menu needs at least one option")
        if items != self._items:
            self._items = items
            self._panel = None  # made again on the next draw, with these options
        super().enter()


def key_symbol(key: int) -> str:
    """The symbol of the codes' alphabet a key stands for: its letter, or one symbol for any other
    key. pygame names a letter key by the letter the keyboard's layout puts on it."""
    name = pygame.key.name(key)
    return name if len(name) == 1 and name in ALPHABET else OTHER_KEY


class MainMenuScreen(MenuScreen):
    """The first screen, q0. Esc does not close the game from here: it moves the choice to "Sair",
    which Enter then confirms, so two quick presses of Esc never close the game by mistake.
    Every key also goes to the NDFA of the codes (P5 pp.11-13; #40), and the menu still does what
    the key does: no code has W or S, the letters that move the choice. A code recognised does what
    `codes` says for it, sounds, and a line under the menu says which one it was, until the menu is
    left. Each visit starts with no code typed (P5 p.19)."""

    __slots__ = ("_codes", "_unlock", "_notice")

    def __init__(self, codes: Mapping[str, Callable[[], None]] | None = None) -> None:
        super().__init__(GAME_TITLE, (MenuItem("Jogar", FlowEvent.PLAY), MenuItem("Sair", FlowEvent.QUIT)))
        self._unlock: dict[str, Callable[[], None]] = dict(codes or {})
        self._codes: CodeRecogniser = CodeRecogniser(self._unlock)
        self._notice: MenuPanel | None = None  # the line of the last code recognised on this visit

    @property
    def notice(self) -> MenuPanel | None:
        """The line under the menu that says the last code recognised on this visit, if any."""
        return self._notice

    def enter(self) -> None:
        super().enter()
        self._codes.reset()
        self._notice = None

    def key_down(self, key: int) -> FlowEvent | None:
        for code in self._codes.read(key_symbol(key)):
            self._unlock[code]()
            interface_sound(Sound.CODE_ACCEPTED)
            self._notice = MenuPanel(None, (CODE_NOTICE.format(code.upper()),), choices=0)
        return super().key_down(key)

    def draw(self, surface: pygame.Surface) -> None:
        super().draw(surface)
        if self._notice is not None and self._panel is not None:
            menu = self._panel.node
            draw_panel(surface, self._notice, menu.offset[1] + menu.size[1] + LINE_GAP)

    def back(self) -> FlowEvent | None:
        quit_line = len(self._items) - 1  # "Sair", the last option
        if self._chosen != quit_line:
            self._chosen = quit_line
            interface_sound(Sound.MENU_MOVE)  # the choice moved; nothing went back
        return None
