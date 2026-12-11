"""Doubles and helpers shared by the tests of more than one module of `party.screens`: a room's
match with no network, a keyboard and a HUD that note what they are given, and the sums that
draw a panel or read the pixels of a screen."""

import unittest
from collections.abc import Callable

import pygame

from party.core.events import GOAL_SCORED, GameEvents
from party.core.hud import Hud
from party.core.keyboard import KeyboardController
from party.core.services import services
from party.core.state import MinigameId
from party.minigames.hockey.renderer import HockeyRenderer
from party.minigames.hockey.simulation import ARENA_HEIGHT, ARENA_WIDTH, HockeySimulation
from party.minigames.hockey.state import HockeyState
from party.net.lobby import Lobby, MatchNumbers
from party.net.remote_state import PlayoutCounts
from party.net.session import RoomSession
from party.screens.menu_panel import MenuPanel
from party.screens.room_match import RoomMatchScreen
from party.screens.screen import Screen
from tests.doubles import EventQueue, FakeRoomNetwork, RecordingAudio

SIZE: tuple[int, int] = (int(ARENA_WIDTH), int(ARENA_HEIGHT))
HOST_IP: str = "192.168.1.50"  # the other PC, when it is the one with the room
FIRST_NUMBER: int = 41  # this PC's first match number; the game draws it at random
OTHER_FIRST_NUMBER: int = 200  # the other PC's own
EXACT: tuple[int, int, int, int] = (1, 1, 1, 255)  # a mask threshold that keeps only the exact colour


class SpyKeyboard(KeyboardController):
    """The keyboard controller, noting every key it is given."""

    def __init__(self) -> None:
        super().__init__()
        self.pressed: list[int] = []

    def press(self, key: int) -> None:
        self.pressed.append(key)
        super().press(key)


INITIAL: HockeyState = HockeySimulation().initial_state()


class StubMatch:
    """A room's match with no network: it notes each frame, and a test sets its state and whether
    the other PC fell silent."""

    def __init__(self, number: int, hosting: bool) -> None:
        self.number: int = number
        self.hosting: bool = hosting
        self.previous: HockeyState = INITIAL
        self.current: HockeyState = INITIAL
        self.alpha: float = 0.0
        self.peer_silent: bool = False
        self.frames: list[int] = []
        self.frame_states: list[HockeyState] = []  # the states of the last frame, for the sounds
        self.counters: PlayoutCounts | None = None  # the guest's playout counters, which a test sets

    def advance(self, frame_ns: int) -> int:
        self.frames.append(frame_ns)
        return 0


class StubMatches:
    """Makes a room's matches as the game does, the host's or the guest's, and keeps each one."""

    def __init__(self) -> None:
        self.made: list[StubMatch] = []

    def __call__(self, session: RoomSession, number: int, keyboard: KeyboardController) -> StubMatch:
        self.made.append(StubMatch(number, session.hosting))
        return self.made[-1]


class SpyHud(Hud):
    """The HUD, noting every goal it hears."""

    def __init__(self, local_seat: int | None = None) -> None:
        super().__init__(local_seat)
        self.seat: int | None = local_seat
        self.goals: list[pygame.event.Event] = []

    def goal(self, event: pygame.event.Event) -> None:
        self.goals.append(event)
        super().goal(event)


def goal_event(seat: int) -> pygame.event.Event:
    return pygame.event.Event(GOAL_SCORED, seat=seat, score=(1, 0) if seat == 0 else (0, 1), tick=1)


def posted_types(queue: EventQueue) -> list[int]:
    return [event.type for event in queue.posted]


def never_down(key: int) -> bool:
    return False


def record_sounds(test: unittest.TestCase) -> RecordingAudio:
    """Give the game's locator a provider that writes down the sounds, until the test ends."""
    audio = RecordingAudio()
    services.provide_audio(audio)
    test.addCleanup(services.provide_audio, None)  # the null service back, for the tests after
    return audio


def colour_mask(surface: pygame.Surface, colour: tuple[int, int, int]) -> pygame.mask.Mask:
    return pygame.mask.from_threshold(surface, colour, EXACT)


def draw_panel_at(surface: pygame.Surface, panel: MenuPanel, top: int) -> None:
    """Draws `panel` centred across `surface`, `top` pixels down, placed by the test's own sums."""
    panel.node.offset = ((surface.get_width() - panel.node.size[0]) // 2, top)
    panel.node.draw(surface)


def drawn_pixels(screen: Screen) -> bytes:
    surface = pygame.Surface(SIZE)
    screen.draw(surface)
    return pygame.image.tobytes(surface, "RGB")


def room_session(net: FakeRoomNetwork, first_number: int = FIRST_NUMBER) -> RoomSession:
    """The room of a PC whose ports and connections are `net`'s."""
    return RoomSession(MinigameId.HOCKEY, MatchNumbers(first_number), net.open_port, net.connect)


def lobby_of(session: RoomSession) -> Lobby:
    lobby = session.lobby
    if lobby is None:
        raise AssertionError("in no room")
    return lobby


def make_room_screen(
    session: RoomSession,
    matches: StubMatches,
    keyboard: KeyboardController | None = None,
    events: GameEvents | None = None,
    make_hud: Callable[[int], Hud] = Hud,
) -> RoomMatchScreen[HockeyState]:
    """With no `events`, the screen's game events go to a queue that no test reads."""
    return RoomMatchScreen(
        session, keyboard or KeyboardController(), matches, HockeyRenderer(), events or EventQueue().events,
        never_down, make_hud,
    )
