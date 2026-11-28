"""The game's flow as a DFA (P5 pp.7-10): the screens are its states, what the player chooses is its
input, and a table says where each choice leads. Pure Python, so the table is tested without
pygame; the object of each screen is in `party.screens`."""

from collections.abc import Mapping
from enum import Enum, auto
from typing import Protocol


class ScreenId(Enum):
    """Q, the states (P5 p.7): one per screen. EXIT is terminal, since no rule leaves it; it is not
    an accepting state, because the flow is not a recogniser of words (P5 p.7)."""

    MAIN_MENU = auto()
    CHOOSE_MINIGAME = auto()
    CHOOSE_MODE = auto()
    HOST_ROOM = auto()  # this PC made a room and announces it
    FIND_ROOM = auto()  # this PC lists the rooms it hears
    JOINING = auto()  # this PC is connecting to the room it picked
    LOBBY = auto()  # the two PCs know each other, and each player says yes to the match
    PLAYING = auto()  # a match against the AI, which pauses
    PAUSED = auto()
    MATCH_OVER = auto()
    ROOM_MATCH = auto()  # a match between two PCs, which never pauses (ADR 0031)
    ROOM_MENU = auto()  # the menu over a room's match, which goes on under it
    ROOM_MATCH_OVER = auto()  # the end of a room's match, where each player says yes to the rematch
    EXIT = auto()


class FlowEvent(Enum):
    """Σ, the input alphabet (P5 p.7): what the player chooses, and what the window or the match
    reports. FOCUS_LOST is a symbol of its own, not BACK, so that losing focus on a menu does not
    go back a screen."""

    PLAY = auto()
    PICKED = auto()  # a minigame was chosen
    VS_AI = auto()  # the mode against the AI was chosen
    HOST = auto()  # "Criar sala"
    FIND = auto()  # "Procurar sala"
    JOIN = auto()  # a room was picked from the list
    JOINED = auto()  # the lobby reports that the two PCs know each other (ADR 0029)
    STARTED = auto()  # the lobby reports that both said yes and a match began, the first or a rematch
    ROOM_ENDED = auto()  # the other player left, or the connection fell
    LEAVE = auto()  # "Sair da sala"
    BACK = auto()  # Esc
    FOCUS_LOST = auto()  # the window lost focus, as with alt-tab
    MATCH_ENDED = auto()  # the match's state says a seat has won
    RESUME = auto()
    REMATCH = auto()
    TO_MENU = auto()
    QUIT = auto()  # "Sair", or the window was closed


START: ScreenId = ScreenId.MAIN_MENU  # q0 (P5 p.7)

TRANSITIONS: dict[tuple[ScreenId, FlowEvent], ScreenId] = {  # δ as a table (P5 pp.9 and 17)
    (ScreenId.MAIN_MENU, FlowEvent.PLAY): ScreenId.CHOOSE_MINIGAME,
    (ScreenId.CHOOSE_MINIGAME, FlowEvent.PICKED): ScreenId.CHOOSE_MODE,
    (ScreenId.CHOOSE_MINIGAME, FlowEvent.BACK): ScreenId.MAIN_MENU,
    (ScreenId.CHOOSE_MODE, FlowEvent.VS_AI): ScreenId.PLAYING,
    (ScreenId.CHOOSE_MODE, FlowEvent.BACK): ScreenId.CHOOSE_MINIGAME,
    (ScreenId.CHOOSE_MODE, FlowEvent.HOST): ScreenId.HOST_ROOM,
    (ScreenId.CHOOSE_MODE, FlowEvent.FIND): ScreenId.FIND_ROOM,
    (ScreenId.HOST_ROOM, FlowEvent.BACK): ScreenId.CHOOSE_MODE,
    (ScreenId.HOST_ROOM, FlowEvent.JOINED): ScreenId.LOBBY,
    (ScreenId.FIND_ROOM, FlowEvent.BACK): ScreenId.CHOOSE_MODE,
    (ScreenId.FIND_ROOM, FlowEvent.JOIN): ScreenId.JOINING,
    (ScreenId.JOINING, FlowEvent.BACK): ScreenId.FIND_ROOM,
    (ScreenId.JOINING, FlowEvent.JOINED): ScreenId.LOBBY,
    (ScreenId.LOBBY, FlowEvent.BACK): ScreenId.CHOOSE_MODE,  # leaving a room, host or guest
    (ScreenId.PLAYING, FlowEvent.BACK): ScreenId.PAUSED,  # in a match, going back is pausing
    (ScreenId.PLAYING, FlowEvent.FOCUS_LOST): ScreenId.PAUSED,
    (ScreenId.PLAYING, FlowEvent.MATCH_ENDED): ScreenId.MATCH_OVER,
    (ScreenId.PAUSED, FlowEvent.RESUME): ScreenId.PLAYING,
    (ScreenId.PAUSED, FlowEvent.BACK): ScreenId.PLAYING,
    (ScreenId.PAUSED, FlowEvent.TO_MENU): ScreenId.MAIN_MENU,
    # The pause makes no end, so one heard on it was played before it: it shows (ADR 0033).
    (ScreenId.PAUSED, FlowEvent.MATCH_ENDED): ScreenId.MATCH_OVER,
    (ScreenId.MATCH_OVER, FlowEvent.REMATCH): ScreenId.PLAYING,
    (ScreenId.MATCH_OVER, FlowEvent.TO_MENU): ScreenId.MAIN_MENU,
    (ScreenId.MATCH_OVER, FlowEvent.BACK): ScreenId.MAIN_MENU,
    # A room's match reacts to Esc, focus and the end otherwise than a match against the AI, so it
    # has states of its own (ADR 0032). A room that ends, wherever, lands on the lobby, which says
    # why; leaving it lands where the lobby's Esc does.
    (ScreenId.LOBBY, FlowEvent.STARTED): ScreenId.ROOM_MATCH,
    (ScreenId.ROOM_MATCH, FlowEvent.BACK): ScreenId.ROOM_MENU,  # no pause: the match goes on under the menu
    (ScreenId.ROOM_MATCH, FlowEvent.FOCUS_LOST): ScreenId.ROOM_MENU,
    (ScreenId.ROOM_MATCH, FlowEvent.MATCH_ENDED): ScreenId.ROOM_MATCH_OVER,
    (ScreenId.ROOM_MATCH, FlowEvent.ROOM_ENDED): ScreenId.LOBBY,
    (ScreenId.ROOM_MENU, FlowEvent.RESUME): ScreenId.ROOM_MATCH,
    (ScreenId.ROOM_MENU, FlowEvent.BACK): ScreenId.ROOM_MATCH,
    (ScreenId.ROOM_MENU, FlowEvent.LEAVE): ScreenId.CHOOSE_MODE,
    (ScreenId.ROOM_MENU, FlowEvent.MATCH_ENDED): ScreenId.ROOM_MATCH_OVER,
    (ScreenId.ROOM_MENU, FlowEvent.ROOM_ENDED): ScreenId.LOBBY,
    (ScreenId.ROOM_MATCH_OVER, FlowEvent.STARTED): ScreenId.ROOM_MATCH,  # the rematch: the host had both yeses
    (ScreenId.ROOM_MATCH_OVER, FlowEvent.LEAVE): ScreenId.CHOOSE_MODE,
    (ScreenId.ROOM_MATCH_OVER, FlowEvent.BACK): ScreenId.CHOOSE_MODE,
    (ScreenId.ROOM_MATCH_OVER, FlowEvent.ROOM_ENDED): ScreenId.LOBBY,
} | {  # quitting leads to EXIT from every other screen
    (screen, FlowEvent.QUIT): ScreenId.EXIT for screen in ScreenId if screen is not ScreenId.EXIT
}


def next_screen(screen: ScreenId, event: FlowEvent) -> ScreenId:
    """δ(screen, event) (P5 p.8). A pair the table leaves out keeps the screen, as a self-loop
    would, so every pair has exactly one result and the DFA is complete (P5 p.8; the `dict.get`
    of p.17)."""
    return TRANSITIONS.get((screen, event), screen)


class Lifecycle(Protocol):
    """The two calls of a state's life cycle that the flow makes when it moves (P5 p.19)."""

    def enter(self) -> None: ...

    def exit(self) -> None: ...


class Flow[S: Lifecycle]:
    """The DFA at run time, with one object per state (State, P4 pp.20-22; P5 pp.20-24): the table
    picks the next screen, and `_change` is the only place where the current one changes (P5
    p.16)."""

    __slots__ = ("_screens", "_current")

    def __init__(self, screens: Mapping[ScreenId, S]) -> None:
        missing = [screen.name for screen in ScreenId if screen not in screens]
        if missing:
            raise ValueError(f"every screen needs an object, missing {missing}")
        self._screens: dict[ScreenId, S] = dict(screens)
        self._current: ScreenId = START
        self._screens[START].enter()

    @property
    def current(self) -> ScreenId:
        return self._current

    @property
    def screen(self) -> S:
        """The current screen's object, which the window loop hands the keys, the frames and the
        drawing to."""
        return self._screens[self._current]

    @property
    def screens(self) -> Mapping[ScreenId, S]:
        """The object of every state, read-only: to look at them all, as a test that walks every
        option of every menu does."""
        return self._screens

    @property
    def finished(self) -> bool:
        """True once the flow is at EXIT, which no rule leaves: the game closes."""
        return self._current is ScreenId.EXIT

    def fire(self, event: FlowEvent) -> None:
        """Read one input symbol (P5 p.23): look the pair up in the table and move there."""
        self._change(next_screen(self._current, event))

    def _change(self, target: ScreenId) -> None:
        """Exit the old screen, switch, enter the new one (P5 p.22). A self-loop runs neither, so an
        event that a screen ignores never restarts it."""
        if target is self._current:
            return
        self._screens[self._current].exit()
        self._current = target
        self._screens[target].enter()
