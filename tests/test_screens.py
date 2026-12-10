import unittest
from collections.abc import Callable, Sequence
from dataclasses import dataclass, fields, replace
from unittest import mock

import pygame

from party.core.codes import OTHER_KEY
from party.core.events import GOAL_SCORED, MATCH_OVER, GameEvents
from party.core.flow import FlowEvent
from party.core.hud import BACKDROP_COLOUR, PULSE_NS, Hud
from party.core.keyboard import BACK_KEY, KeyboardController
from party.core.loop import TICK_NS, FixedStep, GameLoop
from party.core.services import Sound, services
from party.core.state import MinigameId, Outcome
from party.minigames.hockey.ai import HockeyAI
from party.minigames.hockey.renderer import HockeyRenderer
from party.minigames.hockey.simulation import ARENA_HEIGHT, ARENA_WIDTH, HockeySimulation
from party.minigames.hockey.state import HockeyState
from party.net.lobby import JOIN_TIMEOUT_NS, Lobby, LobbyEvent, MatchNumbers, Ready, Welcome
from party.net.remote_match import GUEST_SEAT, HOST_SEAT
from party.net.remote_state import PlayoutCounts
from party.net.rooms import ROOM_TIMEOUT_NS, RoomAnnouncer, RoomFinder, pack_announcement
from party.net.session import RoomSession
from party.screens.match import END_INPUT_DELAY_NS, END_MENU_OFFSET, MatchOverScreen, PauseScreen, PlayingScreen
from party.screens.menu_panel import CHOSEN_COLOUR, MARKER_GAP, PANEL_PADDING, MenuPanel
from party.screens.menus import ChangingMenuScreen, MainMenuScreen, MenuItem, MenuScreen, key_symbol
from party.screens.room_match import (
    COUNTS_CORNER,
    COUNTS_SIZE,
    PlayoutCountsPanel,
    RoomMatchOverScreen,
    RoomMatchScreen,
    RoomMenuScreen,
    playout_lines,
)
from party.screens.rooms import (
    MAX_ADDRESSES_SHOWN,
    MAX_ROOMS_SHOWN,
    FindRoomScreen,
    HostRoomScreen,
    JoiningScreen,
    LobbyScreen,
    PanelScreen,
)
from party.screens.screen import MENU_BACKGROUND, Screen
from party.screens.texts import (
    BACK_HINT,
    CONNECTION_LOST,
    FIND_TITLE,
    HOST_TITLE,
    JOIN_FAILED,
    JOIN_TITLE,
    JOINING,
    LEAVE_ROOM,
    LOBBY_HINT,
    LOBBY_TITLE,
    MINIGAME_NAMES,
    NO_NETWORK,
    OTHER_LEFT,
    OTHER_READY,
    OTHER_WAITING,
    ROOM_END_OPTIONS,
    ROOM_MENU_TITLE,
    ROOM_TAKEN,
    WAITING,
    YOU_READY,
    YOU_WAITING,
)
from tests.doubles import (
    STUB_BACKGROUND, EventQueue, FakeRoomNetwork, FakeSocket, RecordingAudio, RecordingSounds, StubImages, won_at_once,
)

SIZE: tuple[int, int] = (int(ARENA_WIDTH), int(ARENA_HEIGHT))
LOCAL_IP: str = "192.168.1.98"  # this PC's card, as the room screens see it
HOST_IP: str = "192.168.1.50"  # the other PC, when it is the one with the room
HOST_PORT: int = 61000  # whatever port a host's announcements leave from
HOST_UDP_PORT: int = 50300  # where a host played by the test takes datagrams; any will do
FIRST_NUMBER: int = 41  # this PC's first match number; the game draws it at random
OTHER_FIRST_NUMBER: int = 200  # the other PC's own
HOCKEY: str = MINIGAME_NAMES[MinigameId.HOCKEY]
MATCH_COLOUR: tuple[int, int, int] = (40, 160, 90)  # what the stand-in for the match paints
EXACT: tuple[int, int, int, int] = (1, 1, 1, 255)  # a mask threshold that keeps only the exact colour


class _SpyKeyboard(KeyboardController):
    """The keyboard controller, noting every key it is given."""

    def __init__(self) -> None:
        super().__init__()
        self.pressed: list[int] = []

    def press(self, key: int) -> None:
        self.pressed.append(key)
        super().press(key)


class _Painted(Screen):
    """A stand-in for the match under a menu: it paints the whole surface one colour."""

    def draw(self, surface: pygame.Surface) -> None:
        surface.fill(MATCH_COLOUR)


def _hockey(keyboard: KeyboardController) -> GameLoop[HockeyState]:
    return GameLoop(HockeySimulation(), (keyboard, HockeyAI(seat=1)), FixedStep())


def _loop(playing: PlayingScreen[HockeyState]) -> GameLoop[HockeyState]:
    loop = playing.match
    if loop is None:
        raise AssertionError("no match")
    return loop


INITIAL: HockeyState = HockeySimulation().initial_state()


class _LifeKeyboard(_SpyKeyboard):
    """The keyboard controller, noting also when it lets go of every key and takes those held down."""

    def __init__(self) -> None:
        super().__init__()
        self.calls: list[str] = []

    def let_go(self) -> None:
        self.calls.append("let_go")
        super().let_go()

    def hold_pressed(self, is_down: Callable[[int], bool]) -> None:
        self.calls.append("hold_pressed")
        super().hold_pressed(is_down)


class _StubMatch:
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


class _Matches:
    """Makes a room's matches as the game does, the host's or the guest's, and keeps each one."""

    def __init__(self) -> None:
        self.made: list[_StubMatch] = []

    def __call__(self, session: RoomSession, number: int, keyboard: KeyboardController) -> _StubMatch:
        self.made.append(_StubMatch(number, session.hosting))
        return self.made[-1]


class _SpyHud(Hud):
    """The HUD, noting every goal it hears."""

    def __init__(self, local_seat: int | None = None) -> None:
        super().__init__(local_seat)
        self.seat: int | None = local_seat
        self.goals: list[pygame.event.Event] = []

    def goal(self, event: pygame.event.Event) -> None:
        self.goals.append(event)
        super().goal(event)


class _SpyHuds:
    """Makes a room screen's HUDs, one per side, and keeps each one."""

    def __init__(self) -> None:
        self.made: list[_SpyHud] = []

    def __call__(self, seat: int) -> _SpyHud:
        self.made.append(_SpyHud(seat))
        return self.made[-1]

    def heard(self) -> dict[int | None, int]:
        """How many goals the HUD of each side heard."""
        return {hud.seat: len(hud.goals) for hud in self.made}


def _goal(seat: int) -> pygame.event.Event:
    return pygame.event.Event(GOAL_SCORED, seat=seat, score=(1, 0) if seat == 0 else (0, 1), tick=1)


def _types(queue: EventQueue) -> list[int]:
    return [event.type for event in queue.posted]


def _never_down(key: int) -> bool:
    return False


def _listen(test: unittest.TestCase) -> RecordingAudio:
    """Give the game's locator a provider that writes down the sounds, until the test ends."""
    audio = RecordingAudio()
    services.provide_audio(audio)
    test.addCleanup(services.provide_audio, None)  # the null service back, for the tests after
    return audio


def _pixels(surface: pygame.Surface, colour: tuple[int, int, int]) -> pygame.mask.Mask:
    return pygame.mask.from_threshold(surface, colour, EXACT)


class MenuScreenTest(unittest.TestCase):
    def setUp(self) -> None:
        self.actions: list[str] = []
        self.menu: MenuScreen = MenuScreen("TITLE", (
            MenuItem("first", FlowEvent.PLAY),
            MenuItem("second", FlowEvent.REMATCH, lambda: self.actions.append("second")),
            MenuItem("third", FlowEvent.QUIT),
        ))
        self.menu.enter()

    def test_down_and_up_move_the_choice_and_wrap_around(self) -> None:
        self.menu.key_down(pygame.K_DOWN)
        self.assertEqual(self.menu.chosen.label, "second")
        self.menu.key_down(pygame.K_UP)
        self.menu.key_down(pygame.K_UP)
        self.assertEqual(self.menu.chosen.label, "third")
        self.menu.key_down(pygame.K_DOWN)
        self.assertEqual(self.menu.chosen.label, "first")

    def test_w_and_s_move_the_choice_too(self) -> None:
        self.menu.key_down(pygame.K_s)
        self.assertEqual(self.menu.chosen.label, "second")
        self.menu.key_down(pygame.K_w)
        self.assertEqual(self.menu.chosen.label, "first")

    def test_moving_the_choice_tells_the_flow_nothing(self) -> None:
        for key in (pygame.K_DOWN, pygame.K_UP, pygame.K_x):
            self.assertIsNone(self.menu.key_down(key))

    def test_enter_space_and_the_keypad_enter_confirm(self) -> None:
        for key in (pygame.K_RETURN, pygame.K_SPACE, pygame.K_KP_ENTER):
            self.assertIs(self.menu.key_down(key), FlowEvent.PLAY)

    def test_confirming_runs_the_options_action_once(self) -> None:
        self.menu.key_down(pygame.K_DOWN)
        self.assertEqual(self.actions, [])  # choosing is not confirming
        self.assertIs(self.menu.key_down(pygame.K_RETURN), FlowEvent.REMATCH)
        self.assertEqual(self.actions, ["second"])

    def test_esc_goes_back(self) -> None:
        self.assertIs(self.menu.key_down(BACK_KEY), FlowEvent.BACK)

    def test_moving_confirming_and_going_back_each_sound_and_other_keys_do_not(self) -> None:
        audio = _listen(self)
        for key in (pygame.K_DOWN, pygame.K_w, pygame.K_x, pygame.K_RETURN, BACK_KEY):
            self.menu.key_down(key)
        self.assertEqual(audio.played, [Sound.MENU_MOVE, Sound.MENU_MOVE, Sound.MENU_CONFIRM, Sound.MENU_BACK])

    def test_with_one_option_the_arrows_move_nothing_so_say_nothing(self) -> None:
        alone = MenuScreen("TITLE", (MenuItem("only", FlowEvent.PLAY),))
        alone.enter()
        audio = _listen(self)
        alone.key_down(pygame.K_DOWN)
        alone.key_down(pygame.K_UP)
        self.assertEqual(audio.played, [])

    def test_each_visit_starts_on_the_first_option(self) -> None:
        self.menu.key_down(pygame.K_DOWN)
        self.menu.exit()
        self.menu.enter()
        self.assertEqual(self.menu.chosen.label, "first")

    def test_a_menu_without_options_is_refused(self) -> None:
        with self.assertRaises(ValueError):
            MenuScreen("TITLE", ())

    def test_only_the_chosen_option_takes_the_chosen_colour(self) -> None:
        surface = pygame.Surface(SIZE)
        self.menu.draw(surface)
        first = _pixels(surface, CHOSEN_COLOUR).get_bounding_rects()
        self.menu.key_down(pygame.K_DOWN)
        self.menu.draw(surface)
        second = _pixels(surface, CHOSEN_COLOUR).get_bounding_rects()
        self.assertTrue(first and second)
        self.assertGreater(second[0].top, first[0].top)  # the colour went down with the choice

    def test_the_choice_shows_without_colour_too(self) -> None:
        """The marker goes with the choice, so with the colours taken away the two menus still
        differ. A pixel of text, whatever its colour, is never exactly the backdrop's colour."""
        surface = pygame.Surface(SIZE)
        self.menu.draw(surface)
        first = _pixels(surface, BACKDROP_COLOUR)  # where nothing is written
        self.menu.key_down(pygame.K_DOWN)
        self.menu.draw(surface)
        second = _pixels(surface, BACKDROP_COLOUR)
        self.assertLess(first.overlap_area(second, (0, 0)), first.count())


class ChangingMenuScreenTest(unittest.TestCase):
    def setUp(self) -> None:
        self.wide: bool = True
        self.menu: ChangingMenuScreen = ChangingMenuScreen("TITLE", self._options)

    def _options(self) -> tuple[MenuItem, ...]:
        first = MenuItem("first", FlowEvent.PLAY)
        return (first, MenuItem("second", FlowEvent.QUIT)) if self.wide else (first,)

    def test_the_options_are_read_again_on_each_visit(self) -> None:
        self.menu.enter()
        self.assertEqual([item.label for item in self.menu.items], ["first", "second"])
        self.wide = False
        self.assertEqual(len(self.menu.items), 2)  # nothing changes until the next visit
        self.menu.enter()
        self.assertEqual([item.label for item in self.menu.items], ["first"])

    def test_the_panel_shows_the_options_of_this_visit(self) -> None:
        surface = pygame.Surface((int(ARENA_WIDTH), int(ARENA_HEIGHT)))
        self.menu.enter()
        self.menu.draw(surface)
        wide = pygame.image.tobytes(surface, "RGB")
        self.wide = False
        self.menu.enter()
        self.menu.draw(surface)
        self.assertNotEqual(pygame.image.tobytes(surface, "RGB"), wide)

    def test_the_choice_stays_on_an_option_that_exists(self) -> None:
        self.menu.enter()
        self.menu.key_down(pygame.K_DOWN)
        self.wide = False
        self.menu.enter()
        self.assertEqual(self.menu.chosen.label, "first")


class MainMenuScreenTest(unittest.TestCase):
    def setUp(self) -> None:
        self.menu: MainMenuScreen = MainMenuScreen()
        self.menu.enter()

    def test_play_comes_first(self) -> None:
        self.assertIs(self.menu.key_down(pygame.K_RETURN), FlowEvent.PLAY)

    def test_esc_chooses_quit_without_quitting(self) -> None:
        self.assertIsNone(self.menu.key_down(BACK_KEY))
        self.assertIs(self.menu.chosen.event, FlowEvent.QUIT)
        self.assertIs(self.menu.key_down(pygame.K_RETURN), FlowEvent.QUIT)

    def test_esc_sounds_as_the_choice_moving_because_nothing_went_back(self) -> None:
        audio = _listen(self)
        self.menu.key_down(BACK_KEY)
        self.assertEqual(audio.played, [Sound.MENU_MOVE])

    def test_esc_with_quit_already_chosen_moves_nothing_so_says_nothing(self) -> None:
        audio = _listen(self)
        self.menu.key_down(pygame.K_DOWN)  # "Sair"
        self.menu.key_down(BACK_KEY)
        self.menu.key_down(BACK_KEY)
        self.assertEqual(audio.played, [Sound.MENU_MOVE])
        self.assertIs(self.menu.chosen.event, FlowEvent.QUIT)


def _keys(word: str) -> list[int]:
    """The keys of a word's letters, as a keyboard sends them: pygame's K_a to K_z."""
    return [getattr(pygame, f"K_{letter}") for letter in word]


class MainMenuCodesTest(unittest.TestCase):
    """The codes typed on the main menu, read by the NDFA (P5 pp.11-13; #40)."""

    def setUp(self) -> None:
        self.unlocked: list[str] = []
        self.menu: MainMenuScreen = MainMenuScreen({
            "coral": lambda: self.unlocked.append("coral"), "cobre": lambda: self.unlocked.append("cobre"),
        })
        self.menu.enter()

    def _type(self, keys: Sequence[int]) -> list[FlowEvent | None]:
        return [self.menu.key_down(key) for key in keys]

    def test_a_letter_key_is_its_letter_and_any_other_key_one_other_symbol(self) -> None:
        self.assertEqual(key_symbol(pygame.K_c), "c")
        for key in (pygame.K_RETURN, pygame.K_UP, BACK_KEY, pygame.K_1, pygame.K_F3):
            with self.subTest(key=key):
                self.assertEqual(key_symbol(key), OTHER_KEY)

    def test_a_code_typed_does_what_it_unlocks_once(self) -> None:
        self._type(_keys("cobre"))
        self.assertEqual(self.unlocked, ["cobre"])

    def test_two_codes_with_a_prefix_in_common_both_work(self) -> None:
        self._type(_keys("cocoral") + _keys("cobre"))
        self.assertEqual(self.unlocked, ["coral", "cobre"])

    def test_a_code_broken_by_another_key_unlocks_nothing(self) -> None:
        self._type([*_keys("cor"), pygame.K_DOWN, *_keys("al")])
        self.assertEqual(self.unlocked, [])

    def test_the_letters_of_a_code_do_nothing_to_the_menu(self) -> None:
        self.assertEqual(self._type(_keys("coral")), [None] * len("coral"))
        self.assertIs(self.menu.chosen.event, FlowEvent.PLAY)

    def test_the_menu_keys_still_work_while_a_code_is_typed(self) -> None:
        self._type(_keys("cor"))
        self.assertIs(self.menu.key_down(pygame.K_RETURN), FlowEvent.PLAY)

    def test_a_code_sounds_and_says_so_under_the_menu(self) -> None:
        audio = _listen(self)
        self.assertIsNone(self.menu.notice)
        self._type(_keys("coral"))
        self.assertEqual(audio.played, [Sound.CODE_ACCEPTED])
        self.assertIsNotNone(self.menu.notice)

    def test_the_notice_is_drawn_under_the_menu(self) -> None:
        surface = pygame.Surface(SIZE)
        self._type(_keys("coral"))
        self.menu.draw(surface)
        notice = self.menu.notice
        assert notice is not None
        box = pygame.Rect(notice.node.offset, notice.node.size)
        self.assertLessEqual(box.bottom, SIZE[1])
        self.assertEqual(tuple(surface.get_at(box.topleft))[:3], BACKDROP_COLOUR)

    def test_each_visit_starts_with_no_code_typed_and_no_notice(self) -> None:
        self._type(_keys("coral"))
        self._type(_keys("cob"))
        self.menu.enter()
        self.assertIsNone(self.menu.notice)
        self._type(_keys("re"))
        self.assertEqual(self.unlocked, ["coral"])

    def test_with_no_codes_letters_do_nothing(self) -> None:
        menu = MainMenuScreen()
        menu.enter()
        self.assertEqual([menu.key_down(key) for key in _keys("coral")], [None] * len("coral"))
        self.assertIsNone(menu.notice)


class PlayingScreenTest(unittest.TestCase):
    def setUp(self) -> None:
        self.down: set[int] = set()  # the keys SDL would say are down
        self.keyboard: _SpyKeyboard = _SpyKeyboard()
        self.queue: EventQueue = EventQueue()
        self.playing: PlayingScreen[HockeyState] = PlayingScreen(
            self.keyboard, _hockey, HockeyRenderer(), Hud(), self.queue.events, self.down.__contains__
        )
        self.playing.new_match()
        self.playing.enter()

    def _left_x(self) -> float:
        return _loop(self.playing).current.paddles[0].x

    def test_esc_goes_back_and_never_reaches_the_keyboard(self) -> None:
        self.assertIs(self.playing.key_down(BACK_KEY), FlowEvent.BACK)
        self.playing.key_down(pygame.K_d)
        self.assertEqual(self.keyboard.pressed, [pygame.K_d])  # D got there, Esc did not

    def test_esc_sounds_as_going_back_and_the_players_keys_make_no_interface_sound(self) -> None:
        audio = _listen(self)
        self.playing.key_down(pygame.K_d)
        self.playing.key_down(pygame.K_RETURN)
        self.assertEqual(audio.played, [])
        self.playing.key_down(BACK_KEY)
        self.assertEqual(audio.played, [Sound.MENU_BACK])

    def test_the_other_keys_go_to_the_keyboard(self) -> None:
        start = self._left_x()
        self.assertIsNone(self.playing.key_down(pygame.K_d))
        self.playing.update(TICK_NS)
        self.assertGreater(self._left_x(), start)

    def test_leaving_stops_the_clock_and_lets_go_of_the_keys(self) -> None:
        self.playing.key_down(pygame.K_d)
        self.playing.update(TICK_NS)
        moved_to = self._left_x()
        self.playing.exit()
        self.assertTrue(_loop(self.playing).paused)
        self.playing.enter()  # back from the pause, with no key down
        self.playing.update(TICK_NS)
        self.assertEqual(self._left_x(), moved_to)

    def test_a_movement_key_down_on_coming_back_moves_at_once(self) -> None:
        self.playing.exit()
        self.down.add(pygame.K_d)  # pressed while the pause was on
        start = self._left_x()
        self.playing.enter()
        self.playing.update(TICK_NS)
        self.assertGreater(self._left_x(), start)

    def test_a_match_being_played_goes_on(self) -> None:
        self.assertIsNone(self.playing.update(TICK_NS))

    def _won_at_once(self) -> PlayingScreen[HockeyState]:
        return PlayingScreen(
            KeyboardController(), won_at_once, HockeyRenderer(), Hud(), self.queue.events, self.down.__contains__
        )

    def test_a_match_that_is_won_ends(self) -> None:
        playing = self._won_at_once()
        playing.new_match()
        playing.enter()
        self.assertIsNone(playing.update(TICK_NS))  # the screen says nothing: the end goes out as an event
        playing.update(TICK_NS)  # the minigame goes on ticking after its end
        self.assertEqual(_types(self.queue), [MATCH_OVER])  # once

    def test_a_rematch_is_watched_from_its_own_first_state(self) -> None:
        playing = self._won_at_once()
        for _ in range(2):  # the match, then the rematch: each one ends
            playing.new_match()
            playing.enter()
            playing.update(TICK_NS)
            playing.exit()
        self.assertEqual(_types(self.queue), [MATCH_OVER, MATCH_OVER])

    def test_the_hud_hears_the_goals_only_while_the_match_is_on_screen(self) -> None:
        hud = _SpyHud()
        playing = PlayingScreen(KeyboardController(), _hockey, HockeyRenderer(), hud, self.queue.events, _never_down)
        playing.new_match()
        playing.enter()
        self.queue.events.publish(_goal(0))
        self.queue.deliver()
        playing.exit()  # to the pause
        self.queue.events.publish(_goal(1))
        self.queue.deliver()
        playing.enter()  # back: one subscription again, not two (P7 p.25)
        self.queue.events.publish(_goal(1))
        self.queue.deliver()
        self.assertEqual([event.seat for event in hud.goals], [0, 1])

    def test_a_new_match_starts_from_the_first_tick(self) -> None:
        self.playing.update(TICK_NS)
        self.playing.exit()
        self.playing.new_match()
        self.playing.enter()
        self.assertEqual(_loop(self.playing).current.tick, 0)
        self.assertFalse(_loop(self.playing).paused)

    def test_there_is_no_playing_without_a_match(self) -> None:
        playing = PlayingScreen(
            KeyboardController(), _hockey, HockeyRenderer(), Hud(), self.queue.events, self.down.__contains__
        )
        with self.assertRaises(RuntimeError):
            playing.enter()

    def test_the_sounds_follow_each_match_and_hear_every_state_of_each_frame(self) -> None:
        sounds: RecordingSounds[HockeyState] = RecordingSounds()
        playing = PlayingScreen(
            KeyboardController(), _hockey, HockeyRenderer(), Hud(), self.queue.events, self.down.__contains__,
            sounds,
        )
        playing.new_match()
        self.assertEqual(sounds.started, [_loop(playing).current])
        playing.enter()
        playing.update(3 * TICK_NS)  # a frame that runs three ticks
        playing.update(0)  # and one that runs none
        self.assertEqual([[state.tick for state in states] for states in sounds.heard], [[1, 2, 3], []])
        playing.new_match()
        self.assertEqual(len(sounds.started), 2)


class PauseScreenTest(unittest.TestCase):
    def setUp(self) -> None:
        self.pause: PauseScreen = PauseScreen(_Painted())
        self.pause.enter()

    def test_continue_main_menu_and_quit_in_that_order(self) -> None:
        self.assertIs(self.pause.key_down(pygame.K_RETURN), FlowEvent.RESUME)
        self.pause.key_down(pygame.K_DOWN)
        self.assertIs(self.pause.key_down(pygame.K_RETURN), FlowEvent.TO_MENU)
        self.pause.key_down(pygame.K_DOWN)
        self.assertIs(self.pause.key_down(pygame.K_RETURN), FlowEvent.QUIT)

    def test_esc_goes_back(self) -> None:
        self.assertIs(self.pause.key_down(BACK_KEY), FlowEvent.BACK)

    def test_the_stopped_match_shows_darker_under_it(self) -> None:
        surface = pygame.Surface(SIZE)
        self.pause.draw(surface)
        corner = surface.get_at((0, 0))  # far from the menu's panel
        self.assertLess(sum(corner[:3]), sum(MATCH_COLOUR))
        self.assertGreater(corner.g, 0)  # darkened, not hidden


class MatchOverScreenTest(unittest.TestCase):
    def setUp(self) -> None:
        self.rematches: list[bool] = []
        self.end: MatchOverScreen = MatchOverScreen(_Painted(), lambda: self.rematches.append(True))
        self.end.enter()

    def test_the_winning_goals_pulse_is_over_before_a_rematch_can_start(self) -> None:
        """The HUD stays from one match to the next, so a pulse still on would grow the last
        match's number over the new 0-0. The end ignores keys for longer than the pulse lasts."""
        self.assertGreater(END_INPUT_DELAY_NS, PULSE_NS)

    def test_the_keys_are_ignored_for_a_moment(self) -> None:
        self.end.update(END_INPUT_DELAY_NS - 1)
        self.assertIsNone(self.end.key_down(pygame.K_RETURN))
        self.assertIsNone(self.end.key_down(BACK_KEY))
        self.assertEqual(self.rematches, [])

    def test_a_key_ignored_makes_no_sound(self) -> None:
        audio = _listen(self)
        self.end.update(END_INPUT_DELAY_NS - 1)
        self.end.key_down(pygame.K_RETURN)
        self.assertEqual(audio.played, [])
        self.end.update(1)
        self.end.key_down(pygame.K_RETURN)
        self.assertEqual(audio.played, [Sound.MENU_CONFIRM])

    def test_then_enter_asks_for_a_rematch(self) -> None:
        self.end.update(END_INPUT_DELAY_NS)
        self.assertIs(self.end.key_down(pygame.K_RETURN), FlowEvent.REMATCH)
        self.assertEqual(self.rematches, [True])

    def test_the_main_menu_is_the_other_option_and_esc_goes_back(self) -> None:
        self.end.update(END_INPUT_DELAY_NS)
        self.assertIs(self.end.key_down(BACK_KEY), FlowEvent.BACK)
        self.end.key_down(pygame.K_DOWN)
        self.assertIs(self.end.key_down(pygame.K_RETURN), FlowEvent.TO_MENU)

    def test_each_end_waits_again(self) -> None:
        self.end.update(END_INPUT_DELAY_NS)
        self.end.exit()
        self.end.enter()
        self.assertIsNone(self.end.key_down(pygame.K_RETURN))

    def test_the_options_show_only_when_they_take_keys(self) -> None:
        surface = pygame.Surface(SIZE)
        self.end.update(END_INPUT_DELAY_NS - 1)
        self.end.draw(surface)
        self.assertEqual(_pixels(surface, CHOSEN_COLOUR).count(), 0)
        self.assertEqual(surface.get_at((0, 0))[:3], MATCH_COLOUR)  # the match's last frame, as it was
        self.end.update(1)
        self.end.draw(surface)
        self.assertGreater(_pixels(surface, CHOSEN_COLOUR).count(), 0)

    def test_the_options_go_under_the_centre_where_the_result_is(self) -> None:
        surface = pygame.Surface(SIZE)
        self.end.update(END_INPUT_DELAY_NS)
        self.end.draw(surface)
        rects = _pixels(surface, CHOSEN_COLOUR).get_bounding_rects()
        self.assertTrue(rects)
        self.assertGreater(min(rect.top for rect in rects), SIZE[1] / 2)


def _no_network() -> RoomAnnouncer:
    raise OSError("no network")


def _fits(surface: pygame.Surface) -> bool:
    """Whether the panel, which is centred, left the edges of the window alone."""
    width, height = surface.get_size()
    edges = ((0, height // 2), (width - 1, height // 2), (width // 2, 0), (width // 2, height - 1))
    return all(surface.get_at(point)[:3] == MENU_BACKGROUND for point in edges)


def _window_with(title: str, lines: Sequence[str], hint: str = BACK_HINT, choices: int = 0, chosen: int = 0) -> bytes:
    """The pixels of a window where a panel screen shows these lines, above the way out. With
    `choices`, the first that many lines can be chosen, and the one at `chosen` is."""
    surface = pygame.Surface(SIZE)
    surface.fill(MENU_BACKGROUND)
    panel = MenuPanel(title, (*lines, hint), choices)
    panel.choose(chosen)
    _draw_at(surface, panel, (SIZE[1] - panel.node.size[1]) // 2)
    return pygame.image.tobytes(surface, "RGB")


def _draw_at(surface: pygame.Surface, panel: MenuPanel, top: int) -> None:
    """Draws `panel` centred across `surface`, `top` pixels down, placed by the test's own sums."""
    panel.node.offset = ((surface.get_width() - panel.node.size[0]) // 2, top)
    panel.node.draw(surface)


def _drawn(screen: Screen) -> bytes:
    surface = pygame.Surface(SIZE)
    screen.draw(surface)
    return pygame.image.tobytes(surface, "RGB")


def _session(net: FakeRoomNetwork, first_number: int = FIRST_NUMBER) -> RoomSession:
    """The room of a PC whose ports and connections are `net`'s."""
    return RoomSession(MinigameId.HOCKEY, MatchNumbers(first_number), net.open_port, net.connect)


def _lobby(session: RoomSession) -> Lobby:
    lobby = session.lobby
    if lobby is None:
        raise AssertionError("in no room")
    return lobby


def _room_screen(
    session: RoomSession,
    matches: _Matches,
    keyboard: KeyboardController | None = None,
    events: GameEvents | None = None,
    make_hud: Callable[[int], Hud] = Hud,
) -> RoomMatchScreen[HockeyState]:
    """With no `events`, the screen's game events go to a queue that no test reads."""
    return RoomMatchScreen(
        session, keyboard or KeyboardController(), matches, HockeyRenderer(), events or EventQueue().events,
        _never_down, make_hud,
    )


def _over_match(under: Screen, lines: Sequence[str], choices: int = 0, chosen: int = 0) -> bytes:
    """The pixels of the end of a room's match: its last frame, and these lines under the centre.
    With `choices`, the first that many lines can be chosen, and the one at `chosen` is."""
    surface = pygame.Surface(SIZE)
    under.draw(surface)
    panel = MenuPanel(None, lines, choices)
    panel.choose(chosen)
    _draw_at(surface, panel, min(SIZE[1] // 2 + END_MENU_OFFSET, SIZE[1] - panel.node.size[1]))
    return pygame.image.tobytes(surface, "RGB")


class MenuPanelTest(unittest.TestCase):
    def test_only_the_first_lines_can_be_chosen_when_a_count_is_given(self) -> None:
        panel = MenuPanel("T", ("a", "b", "c"), choices=2)
        panel.choose(1)
        self.assertIs(panel.marker.parent, panel.lines[1])
        with self.assertRaises(ValueError):
            panel.choose(2)

    def test_with_no_line_to_choose_none_is_chosen(self) -> None:
        panel = MenuPanel("T", ("a", "b"), choices=0)
        panel.choose(0)  # nothing to choose: does nothing
        self.assertIsNone(panel.marker.parent)
        surface = pygame.Surface(SIZE)
        panel.node.draw(surface)
        self.assertEqual(_pixels(surface, CHOSEN_COLOUR).count(), 0)

    def test_the_chosen_line_alone_is_in_the_chosen_colour(self) -> None:
        panel = MenuPanel(None, ("a", "b"))
        panel.choose(1)
        surface = pygame.Surface(SIZE)
        panel.node.draw(surface)
        top = panel.lines[1].global_position[1]
        bottom = top + panel.lines[1].size[1]
        rects = _pixels(surface, CHOSEN_COLOUR).get_bounding_rects()
        self.assertTrue(rects)
        self.assertTrue(all(top <= rect.top and rect.bottom <= bottom for rect in rects))
        line = pygame.Rect(panel.lines[1].global_position, panel.lines[1].size)
        self.assertGreater(_pixels(surface.subsurface(line), CHOSEN_COLOUR).count(), 0)  # the line, not only its marker

    def test_the_marker_sits_left_of_the_chosen_line_and_follows_the_choice(self) -> None:
        panel = MenuPanel("T", ("a", "bbbbbbbb", "c"))
        panel.node.offset = (100, 50)  # wherever a screen puts the panel
        for index, line in enumerate(panel.lines):
            panel.choose(index)
            x, y = line.global_position
            self.assertEqual(panel.marker.global_position, (x - MARKER_GAP - panel.marker.size[0], y))

    def test_the_backdrop_leaves_room_for_the_marker_on_both_sides_of_the_widest_line(self) -> None:
        panel = MenuPanel("T", ("a", "bbbbbbbb", "c"))
        margin = panel.marker.size[0] + MARKER_GAP
        self.assertEqual(panel.node.size[0], panel.lines[1].size[0] + 2 * margin + 2 * PANEL_PADDING)

    def test_moving_the_choice_moves_nothing_else(self) -> None:
        panel = MenuPanel("T", ("a", "bbbbbbbb", "c"), choices=2)
        before = (panel.node.size, [line.offset for line in panel.lines])
        panel.choose(1)
        self.assertEqual((panel.node.size, [line.offset for line in panel.lines]), before)


class MinigameNamesTest(unittest.TestCase):
    def test_every_minigame_has_a_name_to_show(self) -> None:
        """A room of a minigame with no name would crash the list of whoever is looking."""
        self.assertEqual(set(MINIGAME_NAMES), set(MinigameId))


class HostRoomScreenTest(unittest.TestCase):
    def setUp(self) -> None:
        self.sockets: list[FakeSocket] = []
        self.addresses: tuple[str, ...] = (LOCAL_IP,)
        self.net: FakeRoomNetwork = FakeRoomNetwork()
        self.session: RoomSession = _session(self.net)
        self.host: HostRoomScreen = HostRoomScreen(self._announcer, self.net.listen, self.session)
        self.guest_net: FakeRoomNetwork = FakeRoomNetwork()  # the other PC's

    def _announcer(self) -> RoomAnnouncer:
        self.sockets.append(FakeSocket())
        return RoomAnnouncer(MinigameId.HOCKEY, self.sockets[-1], self.addresses)

    def _guest_connects(self) -> RoomSession:
        """Another PC picks this room: its connection waits at the listener for the next accept."""
        guest = _session(self.guest_net, OTHER_FIRST_NUMBER)
        guest.join(LOCAL_IP)
        self.net.listeners[-1].arrived.append(self.guest_net.far_ends[-1])
        return guest

    def test_it_listens_for_the_guest_only_while_the_screen_is_on(self) -> None:
        self.host.enter()
        self.assertEqual([listener.closed for listener in self.net.listeners], [False])
        self.host.exit()
        self.assertEqual([listener.closed for listener in self.net.listeners], [True])

    def test_a_guest_that_says_who_it_is_opens_the_lobby(self) -> None:
        self.host.enter()
        guest = self._guest_connects()
        self.assertIsNone(self.host.update(TICK_NS))  # accepted
        guest.update(TICK_NS)  # connected: its Join goes out
        self.assertIs(self.host.update(TICK_NS), FlowEvent.JOINED)
        self.host.exit()  # the flow moves on to the lobby
        self.assertTrue(_lobby(self.session).joined)  # the room goes with it
        self.assertFalse(self.net.ports[0].closed)
        self.assertTrue(self.sockets[0].closed)  # a full room is no longer announced

    def test_the_frame_of_the_accept_does_not_count_for_the_guests_deadline(self) -> None:
        """Most of that frame went by before the connection was there (the lobby's contract)."""
        self.host.enter()
        guest = self._guest_connects()
        self.host.update(JOIN_TIMEOUT_NS)  # a frame as long as the whole deadline
        guest.update(TICK_NS)
        self.assertIs(self.host.update(TICK_NS), FlowEvent.JOINED)

    def test_a_guest_that_stays_silent_is_dropped_and_the_room_takes_another(self) -> None:
        self.host.enter()
        self._guest_connects()  # its Join never goes out
        self.host.update(TICK_NS)
        self.assertIsNone(self.host.update(JOIN_TIMEOUT_NS))
        self.assertIsNone(self.session.lobby)
        self.assertTrue(self.guest_net.far_ends[0].closed)
        self.assertTrue(self.net.ports[0].closed)
        self.assertEqual([listener.closed for listener in self.net.listeners], [True, False])
        guest = self._guest_connects()
        self.host.update(TICK_NS)
        guest.update(TICK_NS)
        self.assertIs(self.host.update(TICK_NS), FlowEvent.JOINED)

    def test_a_guest_gone_in_the_frame_it_joined_does_not_open_an_empty_lobby(self) -> None:
        self.host.enter()
        guest = self._guest_connects()
        self.host.update(TICK_NS)
        guest.update(TICK_NS)  # its Join goes out
        guest.leave()  # and it gives up before the welcome reaches it
        self.assertIsNone(self.host.update(TICK_NS))
        self.assertIsNone(self.session.lobby)
        self.assertEqual([listener.closed for listener in self.net.listeners], [True, False])

    def test_leaving_with_a_guest_half_way_in_drops_it(self) -> None:
        self.host.enter()
        self._guest_connects()
        self.host.update(TICK_NS)
        self.host.exit()
        self.assertIsNone(self.session.lobby)
        self.assertTrue(self.guest_net.far_ends[0].closed)
        self.assertTrue(self.net.ports[0].closed)

    def test_a_second_room_on_the_same_pc_says_so_and_is_not_announced(self) -> None:
        self.net.port_taken = True
        surface = pygame.Surface(SIZE)
        self.host.enter()
        self.host.update(TICK_NS)
        self.host.draw(surface)
        self.assertEqual(pygame.image.tobytes(surface, "RGB"), _window_with(HOST_TITLE, ROOM_TAKEN))
        self.assertTrue(_fits(surface))
        self.assertTrue(self.sockets[0].closed)
        self.assertEqual(self.sockets[0].sent, [])
        self.assertIs(self.host.key_down(BACK_KEY), FlowEvent.BACK)

    def test_once_the_other_room_closes_this_pc_can_host_again(self) -> None:
        self.net.port_taken = True
        self.host.enter()
        self.host.exit()
        self.net.port_taken = False
        self.host.enter()
        self.assertEqual(_drawn(self.host), _window_with(HOST_TITLE, (HOCKEY, WAITING, f"Este PC: {LOCAL_IP}")))

    def test_with_no_udp_port_for_the_guest_it_says_there_is_no_network(self) -> None:
        self.host.enter()
        self._guest_connects()
        self.net.no_ports = True
        self.host.update(TICK_NS)
        self.assertIsNone(self.host.network)
        self.assertTrue(self.guest_net.far_ends[0].closed)
        self.assertEqual(_drawn(self.host), _window_with(HOST_TITLE, NO_NETWORK))

    def test_the_network_is_open_only_while_the_screen_is_on(self) -> None:
        self.assertIsNone(self.host.network)
        self.host.enter()
        self.assertIsNotNone(self.host.network)
        self.host.exit()
        self.assertIsNone(self.host.network)
        self.assertTrue(self.sockets[0].closed)

    def test_it_announces_on_the_frames(self) -> None:
        self.host.enter()
        self.host.update(TICK_NS)
        self.assertEqual(len(self.sockets[0].sent), 1)

    def test_esc_goes_back_and_no_other_key_does_anything(self) -> None:
        self.host.enter()
        self.assertIs(self.host.key_down(BACK_KEY), FlowEvent.BACK)
        for key in (pygame.K_RETURN, pygame.K_DOWN, pygame.K_d):
            self.assertIsNone(self.host.key_down(key))

    def test_with_no_network_it_still_draws_and_goes_back(self) -> None:
        host = HostRoomScreen(_no_network, self.net.listen, self.session)
        host.enter()
        self.assertIsNone(host.network)
        self.assertEqual(self.net.listeners, [])  # nobody could find the room, so nobody is waited for
        host.update(TICK_NS)
        host.draw(pygame.Surface(SIZE))
        self.assertIs(host.key_down(BACK_KEY), FlowEvent.BACK)

    def test_a_network_that_fails_later_is_closed(self) -> None:
        self.host.enter()
        self.sockets[0].down.add(LOCAL_IP)
        self.host.update(TICK_NS)
        self.assertIsNone(self.host.network)
        self.assertTrue(self.sockets[0].closed)

    def test_no_line_takes_the_chosen_colour(self) -> None:
        """No option, so nothing looks chosen: the marker would promise that Enter does something."""
        surface = pygame.Surface(SIZE)
        self.host.enter()
        self.host.draw(surface)
        self.assertEqual(_pixels(surface, CHOSEN_COLOUR).count(), 0)

    def test_it_shows_the_minigame_and_the_first_three_ips_of_this_pc(self) -> None:
        self.addresses = tuple(f"10.0.0.{n}" for n in range(1, 6))
        surface = pygame.Surface(SIZE)
        self.host.enter()
        self.host.draw(surface)
        lines = ("Hóquei", WAITING, "Este PC: 10.0.0.1", "Este PC: 10.0.0.2", "Este PC: 10.0.0.3")
        self.assertEqual(pygame.image.tobytes(surface, "RGB"), _window_with(HOST_TITLE, lines))

    def test_the_most_addresses_shown_fit_the_window(self) -> None:
        self.addresses = tuple(f"255.255.255.{25 + n}" for n in range(MAX_ADDRESSES_SHOWN + 5))
        surface = pygame.Surface(SIZE)
        self.host.enter()
        self.host.draw(surface)
        self.assertTrue(_fits(surface))


class FindRoomScreenTest(unittest.TestCase):
    def setUp(self) -> None:
        self.sockets: list[FakeSocket] = []
        self.net: FakeRoomNetwork = FakeRoomNetwork()
        self.session: RoomSession = _session(self.net)
        self.find: FindRoomScreen = FindRoomScreen(self._finder, self.session)
        self.find.enter()

    def _finder(self) -> RoomFinder:
        self.sockets.append(FakeSocket())
        return RoomFinder(self.sockets[-1], (LOCAL_IP,))

    def _announce(self, ip: str) -> None:
        self.sockets[0].inbox.append((pack_announcement(MinigameId.HOCKEY), (ip, HOST_PORT)))

    def _drawn(self) -> bytes:
        surface = pygame.Surface(SIZE)
        self.find.draw(surface)
        return pygame.image.tobytes(surface, "RGB")

    def test_a_frame_with_nothing_new_draws_the_same(self) -> None:
        before = self._drawn()
        self.find.update(TICK_NS)
        self.assertEqual(self._drawn(), before)

    def test_only_keys_that_do_something_sound_moving_needs_two_rooms_and_joining_one(self) -> None:
        audio = _listen(self)
        self.find.key_down(pygame.K_DOWN)
        self.find.key_down(pygame.K_RETURN)
        self.assertEqual(audio.played, [])  # nothing to choose nor to join: no answer to give
        self._hear("10.0.0.1")
        self.find.key_down(pygame.K_DOWN)
        self.assertEqual(audio.played, [])  # one room: the choice stays where it was
        self._hear("10.0.0.2")
        self.find.key_down(pygame.K_DOWN)
        self.find.key_down(pygame.K_RETURN)
        self.assertEqual(audio.played, [Sound.MENU_MOVE, Sound.MENU_CONFIRM])
        self.find.key_down(BACK_KEY)
        self.assertEqual(audio.played[-1], Sound.MENU_BACK)

    def test_a_room_heard_shows_on_the_next_draw(self) -> None:
        before = self._drawn()
        self._announce("192.168.1.50")
        self.find.update(TICK_NS)
        self.assertNotEqual(self._drawn(), before)

    def test_a_room_that_goes_silent_leaves_the_screen(self) -> None:
        empty = self._drawn()
        self._announce("192.168.1.50")
        self.find.update(TICK_NS)
        self.find.update(ROOM_TIMEOUT_NS)
        self.assertEqual(self._drawn(), empty)

    def test_each_room_shows_its_minigame_and_ip_and_the_rest_are_counted(self) -> None:
        for n in range(1, 10):
            self._announce(f"10.0.0.{n}")
        self.find.update(TICK_NS)
        lines = [f"Hóquei · 10.0.0.{n}" for n in range(1, 7)] + ["e mais 3"]
        self.assertEqual(self._drawn(), _window_with(FIND_TITLE, lines, choices=MAX_ROOMS_SHOWN))

    def test_more_rooms_than_shown_still_fit_the_window(self) -> None:
        for n in range(MAX_ROOMS_SHOWN + 10):
            self._announce(f"255.255.255.{25 + n}")
        self.find.update(TICK_NS)
        surface = pygame.Surface(SIZE)
        self.find.draw(surface)
        self.assertTrue(_fits(surface))

    def _hear(self, *ips: str) -> None:
        for ip in ips:
            self._announce(ip)
        self.find.update(TICK_NS)

    def _rooms(self, *last_numbers: int) -> list[str]:
        return [f"Hóquei · 10.0.0.{n}" for n in last_numbers]

    def test_with_no_room_nothing_looks_chosen_and_enter_and_the_arrows_do_nothing(self) -> None:
        surface = pygame.Surface(SIZE)
        self.find.draw(surface)
        self.assertEqual(_pixels(surface, CHOSEN_COLOUR).count(), 0)
        for key in (pygame.K_RETURN, pygame.K_DOWN, pygame.K_UP):
            self.assertIsNone(self.find.key_down(key))
        self.assertEqual(self.net.dialled, [])

    def test_the_first_room_heard_is_the_chosen_one(self) -> None:
        self._hear("10.0.0.1", "10.0.0.2")
        self.assertEqual(self._drawn(), _window_with(FIND_TITLE, self._rooms(1, 2), choices=2, chosen=0))

    def test_down_and_up_move_the_choice_and_go_round(self) -> None:
        self._hear("10.0.0.1", "10.0.0.2")
        for key, chosen in ((pygame.K_DOWN, 1), (pygame.K_DOWN, 0), (pygame.K_UP, 1), (pygame.K_UP, 0)):
            self.assertIsNone(self.find.key_down(key))
            self.assertEqual(self._drawn(), _window_with(FIND_TITLE, self._rooms(1, 2), choices=2, chosen=chosen))

    def test_enter_joins_the_chosen_room(self) -> None:
        self._hear("10.0.0.1", "10.0.0.2")
        self.find.key_down(pygame.K_DOWN)
        self.assertIs(self.find.key_down(pygame.K_RETURN), FlowEvent.JOIN)
        self.assertEqual(self.net.dialled, ["10.0.0.2"])
        self.assertIsNotNone(self.session.lobby)

    def test_only_the_rooms_shown_can_be_chosen(self) -> None:
        self._hear(*(f"10.0.0.{n}" for n in range(1, MAX_ROOMS_SHOWN + 4)))
        self.find.key_down(pygame.K_UP)  # round from the first to the last one shown
        self.find.key_down(pygame.K_RETURN)
        self.assertEqual(self.net.dialled, [f"10.0.0.{MAX_ROOMS_SHOWN}"])

    def test_the_choice_stays_on_its_room_when_an_earlier_one_leaves_the_list(self) -> None:
        self._hear("10.0.0.1")
        self._announce("10.0.0.2")
        self._announce("10.0.0.3")
        self.find.update(ROOM_TIMEOUT_NS - TICK_NS)  # the first room is about to be dropped
        self.find.key_down(pygame.K_DOWN)
        self.find.key_down(pygame.K_DOWN)  # the third room
        self.find.update(TICK_NS)  # the first one leaves the list
        self.assertEqual(self._drawn(), _window_with(FIND_TITLE, self._rooms(2, 3), choices=2, chosen=1))
        self.find.key_down(pygame.K_RETURN)
        self.assertEqual(self.net.dialled, ["10.0.0.3"])

    def test_when_the_chosen_room_leaves_the_first_one_is_chosen(self) -> None:
        self._hear("10.0.0.1", "10.0.0.2", "10.0.0.3")
        self.find.key_down(pygame.K_DOWN)  # the second room
        self._announce("10.0.0.1")
        self._announce("10.0.0.3")  # the other two go on announcing
        self.find.update(ROOM_TIMEOUT_NS - TICK_NS)
        self.find.update(TICK_NS)  # the second room has been silent too long
        self.assertEqual(self._drawn(), _window_with(FIND_TITLE, self._rooms(1, 3), choices=2, chosen=0))

    def test_a_join_with_no_udp_port_says_there_is_no_network(self) -> None:
        self._hear("10.0.0.1")
        self.net.no_ports = True
        self.assertIsNone(self.find.key_down(pygame.K_RETURN))
        self.assertIsNone(self.find.network)
        self.assertTrue(self.sockets[0].closed)
        self.assertEqual(self._drawn(), _window_with(FIND_TITLE, NO_NETWORK))


class JoiningScreenTest(unittest.TestCase):
    def setUp(self) -> None:
        self.net: FakeRoomNetwork = FakeRoomNetwork()
        self.session: RoomSession = _session(self.net)
        self.joining: JoiningScreen = JoiningScreen(self.session)

    def _pick_a_room(self) -> None:
        """What the list of rooms does on Enter, just before the flow moves here."""
        self.session.join(HOST_IP)
        self.joining.enter()

    def test_it_says_it_is_connecting_and_enter_does_nothing(self) -> None:
        self._pick_a_room()
        self.assertEqual(_drawn(self.joining), _window_with(JOIN_TITLE, (JOINING,)))
        self.assertIsNone(self.joining.key_down(pygame.K_RETURN))

    def test_the_hosts_welcome_opens_the_lobby(self) -> None:
        self._pick_a_room()
        self.assertIsNone(self.joining.update(TICK_NS))  # connected: the Join goes out
        self.net.far_ends[0].send(Welcome(MinigameId.HOCKEY, HOST_UDP_PORT))
        self.assertIs(self.joining.update(TICK_NS), FlowEvent.JOINED)
        self.joining.exit()  # the flow moves on to the lobby
        self.assertTrue(_lobby(self.session).joined)  # and the room goes with it
        self.assertFalse(self.net.ports[0].closed)

    def test_a_room_that_is_gone_says_so_and_esc_goes_back(self) -> None:
        self.net.refused = True
        self._pick_a_room()
        self.assertIsNone(self.joining.update(TICK_NS))
        surface = pygame.Surface(SIZE)
        self.joining.draw(surface)
        self.assertEqual(pygame.image.tobytes(surface, "RGB"), _window_with(JOIN_TITLE, JOIN_FAILED))
        self.assertTrue(_fits(surface))
        self.assertIs(self.joining.key_down(BACK_KEY), FlowEvent.BACK)

    def test_a_host_that_never_answers_fails_the_join(self) -> None:
        self._pick_a_room()
        self.joining.update(TICK_NS)  # connected, and the Join goes out
        self.assertIsNone(self.joining.update(JOIN_TIMEOUT_NS))
        self.assertEqual(_drawn(self.joining), _window_with(JOIN_TITLE, JOIN_FAILED))

    def test_giving_up_ends_the_connection_under_way(self) -> None:
        self._pick_a_room()
        self.joining.update(TICK_NS)
        self.assertIs(self.joining.key_down(BACK_KEY), FlowEvent.BACK)
        self.joining.exit()
        self.assertIsNone(self.session.lobby)
        self.assertTrue(self.net.links[0].closed)
        self.assertTrue(self.net.ports[0].closed)

    def test_going_back_after_a_failed_join_frees_the_port(self) -> None:
        self.net.refused = True
        self._pick_a_room()
        self.joining.update(TICK_NS)
        self.joining.exit()
        self.assertIsNone(self.session.lobby)
        self.assertTrue(self.net.ports[0].closed)

    def test_a_new_try_after_a_failed_one_starts_clean(self) -> None:
        self.net.refused = True
        self._pick_a_room()
        self.joining.update(TICK_NS)
        self.joining.exit()
        self.net.refused = False
        self._pick_a_room()
        self.assertEqual(_drawn(self.joining), _window_with(JOIN_TITLE, (JOINING,)))


class LobbyScreenTest(unittest.TestCase):
    def setUp(self) -> None:
        """Two PCs in the same room, each on its lobby screen: `here` is the guest's, `there` the
        host's."""
        self.here_net: FakeRoomNetwork = FakeRoomNetwork()
        self.there_net: FakeRoomNetwork = FakeRoomNetwork()
        self.guest: RoomSession = _session(self.here_net, OTHER_FIRST_NUMBER)
        self.host: RoomSession = _session(self.there_net)
        self.guest.join(HOST_IP)
        self.host.host(self.here_net.far_ends[0])
        self.guest.update(TICK_NS)
        self.host.update(TICK_NS)
        self.guest.update(TICK_NS)
        self.here_matches: _Matches = _Matches()
        self.there_matches: _Matches = _Matches()
        self.here: LobbyScreen = LobbyScreen(self.guest, _room_screen(self.guest, self.here_matches))
        self.there: LobbyScreen = LobbyScreen(self.host, _room_screen(self.host, self.there_matches))
        self.here.enter()
        self.there.enter()

    def _lines(self, *lines: str) -> bytes:
        return _window_with(LOBBY_TITLE, lines, LOBBY_HINT)

    def test_it_shows_the_minigame_and_that_nobody_said_yes_yet(self) -> None:
        for screen in (self.here, self.there):
            self.assertEqual(_drawn(screen), self._lines(HOCKEY, YOU_WAITING, OTHER_WAITING))

    def test_enter_is_this_players_yes_and_the_other_side_sees_it(self) -> None:
        self.assertIsNone(self.here.key_down(pygame.K_RETURN))
        self.assertEqual(_drawn(self.here), self._lines(HOCKEY, YOU_READY, OTHER_WAITING))
        self.assertIsNone(self.there.update(TICK_NS))
        self.assertEqual(_drawn(self.there), self._lines(HOCKEY, YOU_WAITING, OTHER_READY))

    def test_the_yes_and_leaving_each_sound_and_a_second_yes_does_not(self) -> None:
        audio = _listen(self)
        self.here.key_down(pygame.K_RETURN)
        self.here.key_down(pygame.K_RETURN)  # the yes is not taken back nor said again
        self.here.key_down(BACK_KEY)
        self.assertEqual(audio.played, [Sound.MENU_CONFIRM, Sound.MENU_BACK])

    def test_a_frame_with_nothing_new_draws_the_same(self) -> None:
        before = _drawn(self.here)
        self.here.update(TICK_NS)
        self.assertEqual(_drawn(self.here), before)

    def test_with_both_yeses_the_host_starts_the_match_and_both_go_to_it(self) -> None:
        self.here.key_down(pygame.K_RETURN)
        self.assertIsNone(self.there.update(TICK_NS))
        self.there.key_down(pygame.K_RETURN)  # the host's yes starts the match inside the lobby's `ready`
        self.assertIs(self.there.update(TICK_NS), FlowEvent.STARTED)
        self.assertIs(self.here.update(TICK_NS), FlowEvent.STARTED)  # the host's start came
        self.assertEqual([(match.number, match.hosting) for match in self.there_matches.made], [(FIRST_NUMBER, True)])
        self.assertEqual([(match.number, match.hosting) for match in self.here_matches.made], [(FIRST_NUMBER, False)])

    def test_after_the_start_another_enter_is_not_a_yes_to_the_rematch(self) -> None:
        """The lobby would take it for one (its contract): in the frame of the host's own yes,
        before the update moves the flow, the screen reads no more of its keys."""
        self.here.key_down(pygame.K_RETURN)
        self.there.update(TICK_NS)
        self.there.key_down(pygame.K_RETURN)  # starts the match
        self.assertIsNone(self.there.key_down(pygame.K_RETURN))  # a second press in the same frame
        self.assertIsNone(self.here.key_down(pygame.K_RETURN))  # the guest's: its yes is given, so the lobby sends nothing
        self.assertFalse(_lobby(self.host).local_ready)
        self.assertEqual(self.here_net.far_ends[0].sent.count(Ready()), 1)
        self.assertEqual(self.here_net.links[0].sent.count(Ready()), 1)

    def test_esc_leaves_the_room_and_the_other_side_is_told(self) -> None:
        self.assertIs(self.here.key_down(BACK_KEY), FlowEvent.BACK)
        self.assertIsNone(self.guest.lobby)
        self.assertTrue(self.here_net.ports[0].closed)
        self.there.update(TICK_NS)
        self.assertEqual(_drawn(self.there), self._lines(OTHER_LEFT))

    def test_a_connection_that_falls_is_said_and_esc_still_leaves(self) -> None:
        self.here_net.links[0].close()  # the guest's Wi-Fi fell: the stream ends with no Leave
        self.there.update(TICK_NS)
        self.assertEqual(_drawn(self.there), self._lines(CONNECTION_LOST))
        self.assertIsNone(self.there.key_down(pygame.K_RETURN))
        self.assertFalse(_lobby(self.host).local_ready)
        self.assertIs(self.there.key_down(BACK_KEY), FlowEvent.BACK)
        self.assertIsNone(self.host.lobby)
        self.assertTrue(self.there_net.ports[0].closed)

    def test_a_yes_to_a_room_that_ended_says_nothing(self) -> None:
        self.here.key_down(BACK_KEY)  # the guest leaves
        self.there.update(TICK_NS)
        audio = _listen(self)
        self.there.key_down(pygame.K_RETURN)  # the room is over: nobody to say yes to
        self.assertEqual(audio.played, [])

    def test_every_text_of_the_lobby_fits_the_window(self) -> None:
        surface = pygame.Surface(SIZE)
        self.here.draw(surface)
        self.assertTrue(_fits(surface))
        self.here.key_down(pygame.K_RETURN)
        self.there.update(TICK_NS)
        for screen in (self.here, self.there):
            screen.draw(surface)
            self.assertTrue(_fits(surface))
        self.there.key_down(pygame.K_RETURN)
        self.there.draw(surface)
        self.assertTrue(_fits(surface))
        self.there.key_down(BACK_KEY)
        self.here.update(TICK_NS)
        self.here.draw(surface)
        self.assertTrue(_fits(surface))

    def test_with_no_room_it_says_the_connection_fell(self) -> None:
        self.guest.leave()
        self.here.enter()
        self.assertEqual(_drawn(self.here), self._lines(CONNECTION_LOST))


class _TwoPCsInARoom(unittest.TestCase):
    """Two PCs in the same room, joined, each with the screen of the room's match and matches that
    need no network: `host` and `guest` are their rooms."""

    def setUp(self) -> None:
        self.guest_net: FakeRoomNetwork = FakeRoomNetwork()
        self.host_net: FakeRoomNetwork = FakeRoomNetwork()
        self.guest: RoomSession = _session(self.guest_net, OTHER_FIRST_NUMBER)
        self.host: RoomSession = _session(self.host_net)
        self.guest.join(HOST_IP)
        self.host.host(self.guest_net.far_ends[0])
        self.guest.update(TICK_NS)
        self.host.update(TICK_NS)
        self.guest.update(TICK_NS)
        self.guest_keyboard: _LifeKeyboard = _LifeKeyboard()
        self.host_matches: _Matches = _Matches()
        self.guest_matches: _Matches = _Matches()
        self.host_queue: EventQueue = EventQueue()
        self.guest_queue: EventQueue = EventQueue()
        self.guest_huds: _SpyHuds = _SpyHuds()
        self.host_room: RoomMatchScreen[HockeyState] = _room_screen(
            self.host, self.host_matches, events=self.host_queue.events
        )
        self.guest_room: RoomMatchScreen[HockeyState] = _room_screen(
            self.guest, self.guest_matches, self.guest_keyboard, self.guest_queue.events, self.guest_huds
        )

    def _both_say_yes(self) -> None:
        """The guest first, then the host, whose yes starts the match in both lobbies."""
        self.guest.ready()
        self.host.update(TICK_NS)
        self.host.ready()
        self.guest.update(TICK_NS)

    def _start(self) -> tuple[_StubMatch, _StubMatch]:
        """Both say yes, and each screen makes its match and is entered; returns the host's and the
        guest's."""
        self._both_say_yes()
        for room in (self.host_room, self.guest_room):
            room.follow_lobby()
            room.enter()
        return self.host_matches.made[-1], self.guest_matches.made[-1]


class RoomMatchScreenTest(_TwoPCsInARoom):
    def test_it_makes_the_match_the_lobby_started_once_with_this_pcs_side(self) -> None:
        self.assertFalse(self.host_room.start_pending())
        self.assertFalse(self.host_room.follow_lobby())
        self._both_say_yes()
        self.assertTrue(self.host_room.start_pending())
        self.assertTrue(self.host_room.follow_lobby())
        self.assertFalse(self.host_room.start_pending())
        self.assertFalse(self.host_room.follow_lobby())
        self.assertTrue(self.guest_room.follow_lobby())
        self.assertEqual([(match.number, match.hosting) for match in self.host_matches.made], [(FIRST_NUMBER, True)])
        self.assertEqual([(match.number, match.hosting) for match in self.guest_matches.made], [(FIRST_NUMBER, False)])

    def test_there_is_no_match_before_the_lobby_starts_one(self) -> None:
        with self.assertRaises(RuntimeError):
            self.host_room.update(TICK_NS)

    def test_esc_goes_back_and_the_other_keys_go_to_the_keyboard(self) -> None:
        self._start()
        self.assertIs(self.guest_room.key_down(BACK_KEY), FlowEvent.BACK)
        self.assertIsNone(self.guest_room.key_down(pygame.K_d))
        self.assertEqual(self.guest_keyboard.pressed, [pygame.K_d])

    def test_only_esc_makes_an_interface_sound(self) -> None:
        self._start()
        audio = _listen(self)
        self.guest_room.key_down(pygame.K_d)
        self.guest_room.key_down(BACK_KEY)
        self.assertEqual(audio.played, [Sound.MENU_BACK])

    def test_leaving_lets_go_of_the_keys_and_coming_back_takes_those_held_down(self) -> None:
        self._start()
        self.guest_room.exit()
        self.guest_room.enter()
        self.assertEqual(self.guest_keyboard.calls, ["hold_pressed", "let_go", "hold_pressed"])

    def test_each_frame_runs_the_match_which_never_stops(self) -> None:
        host_match, _ = self._start()
        self.assertIsNone(self.host_room.update(TICK_NS))
        self.host_room.exit()  # to the menu over it: nothing stops
        self.host_room.update(TICK_NS)
        self.assertEqual(host_match.frames, [TICK_NS, TICK_NS])

    def test_the_end_of_the_match_ends_the_screen(self) -> None:
        _, guest_match = self._start()
        guest_match.current = replace(INITIAL, outcome=Outcome.SEAT_0_WON)
        self.assertIsNone(self.guest_room.update(TICK_NS))  # the screen says nothing: the end goes out as an event
        self.guest_room.update(TICK_NS)  # the host keeps sending the last state
        self.assertEqual(_types(self.guest_queue), [MATCH_OVER])  # once

    def test_a_rematch_is_watched_from_its_own_first_state(self) -> None:
        _, guest_match = self._start()
        guest_match.current = replace(INITIAL, outcome=Outcome.SEAT_0_WON)
        self.guest_room.update(TICK_NS)
        self._both_say_yes()
        self.assertIs(self.guest_room.update(TICK_NS), FlowEvent.STARTED)
        self.guest_matches.made[-1].current = replace(INITIAL, outcome=Outcome.SEAT_1_WON)
        self.guest_room.update(TICK_NS)
        self.assertEqual(_types(self.guest_queue), [MATCH_OVER, MATCH_OVER])

    def test_the_sounds_follow_each_match_and_hear_every_state_of_each_frame_menu_or_not(self) -> None:
        sounds: RecordingSounds[HockeyState] = RecordingSounds()
        room = RoomMatchScreen(
            self.guest, KeyboardController(), self.guest_matches, HockeyRenderer(), EventQueue().events,
            _never_down, Hud, sounds,
        )
        self._both_say_yes()
        room.follow_lobby()
        room.enter()
        self.assertEqual(sounds.started, [INITIAL])
        match = self.guest_matches.made[-1]
        match.frame_states = [replace(INITIAL, tick=1), replace(INITIAL, tick=2)]
        room.update(TICK_NS)
        room.exit()  # to the menu over it: the match goes on, and so do its sounds
        match.frame_states = [replace(INITIAL, tick=3)]
        room.update(TICK_NS)
        self.assertEqual([[state.tick for state in states] for states in sounds.heard], [[1, 2], [3]])

    def test_a_goal_reaches_the_hud_of_this_pcs_side_while_the_match_is_on_screen(self) -> None:
        self._start()
        self.guest_queue.events.publish(_goal(GUEST_SEAT))
        self.guest_queue.deliver()
        self.guest_room.exit()  # to the menu over it: the match goes on, and its HUD stops hearing
        self.guest_queue.events.publish(_goal(HOST_SEAT))
        self.guest_queue.deliver()
        self.assertEqual(self.guest_huds.heard(), {HOST_SEAT: 0, GUEST_SEAT: 1})

    def test_on_the_host_a_goal_reaches_the_hud_of_the_hosts_side(self) -> None:
        huds = _SpyHuds()
        room = _room_screen(self.host, _Matches(), events=self.host_queue.events, make_hud=huds)
        self._both_say_yes()
        room.follow_lobby()
        room.enter()
        self.host_queue.events.publish(_goal(GUEST_SEAT))
        self.host_queue.deliver()
        self.assertEqual(huds.heard(), {HOST_SEAT: 1, GUEST_SEAT: 0})

    def test_a_room_that_falls_publishes_nothing_of_its_last_frame(self) -> None:
        """Silence is looked at before what changed: no goal nor end of a match that will not show."""
        host_match, _ = self._start()
        host_match.current = replace(INITIAL, score=(1, 0), outcome=Outcome.SEAT_0_WON)
        host_match.peer_silent = True
        self.assertIs(self.host_room.update(TICK_NS), FlowEvent.ROOM_ENDED)
        self.assertEqual(_types(self.host_queue), [])

    def test_silence_ends_the_room_as_a_fall_on_both_pcs(self) -> None:
        host_match, _ = self._start()
        host_match.peer_silent = True
        self.assertIs(self.host_room.update(TICK_NS), FlowEvent.ROOM_ENDED)
        self.assertIs(self.host.ended, LobbyEvent.CONNECTION_LOST)
        self.assertIs(self.guest_room.update(TICK_NS), FlowEvent.ROOM_ENDED)
        self.assertIs(self.guest.ended, LobbyEvent.CONNECTION_LOST)  # not that the host's player left

    def test_the_other_player_leaving_ends_the_room(self) -> None:
        self._start()
        self.guest.leave()
        self.assertIs(self.host_room.update(TICK_NS), FlowEvent.ROOM_ENDED)
        self.assertIs(self.host.ended, LobbyEvent.OTHER_LEFT)

    def test_a_rematch_the_lobby_starts_makes_a_new_match_on_both_pcs(self) -> None:
        self._start()
        self._both_say_yes()  # at the end, the two say yes again
        self.assertIs(self.host_room.update(TICK_NS), FlowEvent.STARTED)
        self.assertIs(self.guest_room.update(TICK_NS), FlowEvent.STARTED)
        self.assertEqual([match.number for match in self.host_matches.made], [FIRST_NUMBER, FIRST_NUMBER + 1])
        self.assertEqual([match.number for match in self.guest_matches.made], [FIRST_NUMBER, FIRST_NUMBER + 1])

    def test_the_hud_says_which_side_is_this_pcs(self) -> None:
        self._start()  # both matches show the same state: only the word under one number moves
        for room, seat in ((self.host_room, HOST_SEAT), (self.guest_room, GUEST_SEAT)):
            surface = pygame.Surface(SIZE)
            HockeyRenderer().draw(surface, INITIAL, INITIAL, 0.0)
            Hud(seat).draw(surface, INITIAL)
            self.assertEqual(_drawn(room), pygame.image.tobytes(surface, "RGB"), seat)

    def test_a_start_in_a_room_that_then_ended_is_not_followed(self) -> None:
        self._both_say_yes()  # the host's yes started the match inside its lobby
        self.guest.leave()
        self.host.update(TICK_NS)  # the Leave: the room ended before the screen made the match
        self.assertFalse(self.host_room.start_pending())
        self.assertFalse(self.host_room.follow_lobby())

    def test_a_match_in_another_room_with_the_same_number_is_a_new_one(self) -> None:
        """The game draws each PC's first number at random, so two rooms in a row may share one."""
        self._start()  # the match numbered FIRST_NUMBER, in the host's room
        self.guest.leave()
        other_host = _session(FakeRoomNetwork())  # its first number is FIRST_NUMBER too
        self.guest.join(HOST_IP)
        other_host.host(self.guest_net.far_ends[-1])
        self.guest.update(TICK_NS)
        other_host.update(TICK_NS)
        self.guest.update(TICK_NS)
        self.guest.ready()
        other_host.update(TICK_NS)
        other_host.ready()
        self.assertIs(self.guest_room.update(TICK_NS), FlowEvent.STARTED)
        self.assertEqual([match.number for match in self.guest_matches.made], [FIRST_NUMBER, FIRST_NUMBER])


@dataclass
class _Counts:
    """A guest's playout counters, as a test sets them."""

    holds: int = 2
    waits: int = 0
    skips: int = 1
    late: int = 3
    opening_holds: int = 1
    opening_held_ticks: int = 42


class PlayoutCountsPanelTest(unittest.TestCase):
    def test_the_lines_say_each_counter_then_the_first_second(self) -> None:
        self.assertEqual(
            playout_lines(_Counts()), ("holds 2   waits 0   skips 1   late 3", "1.º segundo: 1 holds, 42 ticks parado")
        )

    def test_the_text_is_rendered_again_only_when_a_number_changes(self) -> None:
        pygame.font.init()
        font = mock.Mock(wraps=pygame.font.Font(None, COUNTS_SIZE))
        panel = PlayoutCountsPanel(font)
        surface = pygame.Surface(SIZE)
        counts = _Counts()
        panel.draw(surface, counts)
        panel.draw(surface, counts)
        self.assertEqual(font.render.call_count, 2)  # its two lines, once
        for field in fields(counts):
            with self.subTest(counter=field.name):
                setattr(counts, field.name, getattr(counts, field.name) + 1)
                rendered = font.render.call_count
                panel.draw(surface, counts)
                panel.draw(surface, counts)
                self.assertEqual(font.render.call_count, rendered + 2)

    def test_after_a_change_it_shows_the_new_numbers(self) -> None:
        panel = PlayoutCountsPanel()
        counts = _Counts()
        panel.draw(pygame.Surface(SIZE), counts)
        for field in fields(counts):
            with self.subTest(counter=field.name):
                setattr(counts, field.name, getattr(counts, field.name) + 1)
                shown, fresh = pygame.Surface(SIZE), pygame.Surface(SIZE)
                panel.draw(shown, counts)
                PlayoutCountsPanel().draw(fresh, counts)  # a panel that never showed the old numbers
                self.assertEqual(pygame.image.tobytes(shown, "RGB"), pygame.image.tobytes(fresh, "RGB"))


class RoomMatchCountsTest(_TwoPCsInARoom):
    """The guest's playout counters on its match's screen, with F3 (#145)."""

    def _room(self, session: RoomSession, debug: bool, counts: _Counts | None) -> RoomMatchScreen[HockeyState]:
        """The screen of this PC's match, already made, with F3 on or off; `counts` are its match's counters."""
        matches = _Matches()
        room = RoomMatchScreen(
            session, KeyboardController(), matches, HockeyRenderer(), EventQueue().events, _never_down, Hud,
            debug_on=lambda: debug,
        )
        room.follow_lobby()
        matches.made[-1].counters = counts
        return room

    def _match_alone(self, seat: int) -> pygame.Surface:
        """The match and the HUD of that seat's side, with nothing over them."""
        surface = pygame.Surface(SIZE)
        HockeyRenderer().draw(surface, INITIAL, INITIAL, 0.0)
        Hud(seat).draw(surface, INITIAL)
        return surface

    def test_with_f3_the_guests_match_shows_its_counters_in_the_corner(self) -> None:
        self._both_say_yes()
        counts = _Counts()
        shown = pygame.Surface(SIZE)
        self._room(self.guest, True, counts).draw(shown)
        expected = self._match_alone(GUEST_SEAT)
        PlayoutCountsPanel().draw(expected, counts)
        self.assertEqual(pygame.image.tobytes(shown, "RGB"), pygame.image.tobytes(expected, "RGB"))
        self.assertEqual(tuple(shown.get_at(COUNTS_CORNER))[:3], BACKDROP_COLOUR)

    def test_nothing_more_on_the_host_with_f3_nor_on_the_guest_without_it(self) -> None:
        self._both_say_yes()
        for room, seat in (
            (self._room(self.host, True, None), HOST_SEAT), (self._room(self.guest, False, _Counts()), GUEST_SEAT),
        ):
            with self.subTest(seat=seat):
                self.assertEqual(_drawn(room), pygame.image.tobytes(self._match_alone(seat), "RGB"))


class RoomMenuScreenTest(_TwoPCsInARoom):
    def setUp(self) -> None:
        super().setUp()
        self.host_match, _ = self._start()
        self.menu: RoomMenuScreen = RoomMenuScreen(self.host_room, self.host)
        self.menu.enter()

    def test_continue_comes_first_and_esc_goes_back_to_the_match(self) -> None:
        self.assertEqual([item.label for item in self.menu.items], ["Continuar", LEAVE_ROOM])
        self.assertIs(self.menu.key_down(BACK_KEY), FlowEvent.BACK)
        self.assertIs(self.menu.key_down(pygame.K_RETURN), FlowEvent.RESUME)

    def test_leaving_the_room_tells_the_other_side(self) -> None:
        self.menu.key_down(pygame.K_DOWN)
        self.assertIs(self.menu.key_down(pygame.K_RETURN), FlowEvent.LEAVE)
        self.assertIsNone(self.host.lobby)
        self.assertIs(self.guest_room.update(TICK_NS), FlowEvent.ROOM_ENDED)
        self.assertIs(self.guest.ended, LobbyEvent.OTHER_LEFT)

    def test_the_match_goes_on_under_it_to_its_end(self) -> None:
        self.assertIsNone(self.menu.update(TICK_NS))
        self.assertEqual(self.host_match.frames, [TICK_NS])
        self.host_match.current = replace(INITIAL, outcome=Outcome.SEAT_1_WON)
        self.assertIsNone(self.menu.update(TICK_NS))  # the end goes out as an event: the flow hears it
        self.assertEqual(_types(self.host_queue), [MATCH_OVER])

    def test_the_title_says_the_match_goes_on_and_the_match_is_not_darkened(self) -> None:
        surface = pygame.Surface(SIZE)
        self.host_room.draw(surface)
        panel = MenuPanel(ROOM_MENU_TITLE, ("Continuar", LEAVE_ROOM))
        _draw_at(surface, panel, (SIZE[1] - panel.node.size[1]) // 2)
        self.assertEqual(_drawn(self.menu), pygame.image.tobytes(surface, "RGB"))


class RoomMatchOverScreenTest(_TwoPCsInARoom):
    def setUp(self) -> None:
        super().setUp()
        self.host_match, self.guest_match = self._start()
        for match in (self.host_match, self.guest_match):
            match.current = replace(INITIAL, score=(5, 3), outcome=Outcome.SEAT_0_WON)
        self.host_end: RoomMatchOverScreen = RoomMatchOverScreen(self.host_room, self.host)
        self.guest_end: RoomMatchOverScreen = RoomMatchOverScreen(self.guest_room, self.guest)
        for end in (self.host_end, self.guest_end):
            end.enter()

    def _options(self, other: str, chosen: int = 0) -> bytes:
        return _over_match(self.host_room, (*ROOM_END_OPTIONS, other), len(ROOM_END_OPTIONS), chosen)

    def test_the_keys_are_ignored_for_a_moment_and_the_result_shows_alone(self) -> None:
        self.host_end.update(END_INPUT_DELAY_NS - 1)
        self.assertIsNone(self.host_end.key_down(pygame.K_RETURN))
        self.assertIsNone(self.host_end.key_down(BACK_KEY))
        self.assertIsNotNone(self.host.lobby)  # Esc did not leave the room
        self.assertEqual(_drawn(self.host_end), _drawn(self.host_room))

    def test_then_rematch_comes_first_with_the_other_players_answer_under_the_options(self) -> None:
        self.host_end.update(END_INPUT_DELAY_NS)
        self.assertEqual(_drawn(self.host_end), self._options(OTHER_WAITING))
        self.host_end.key_down(pygame.K_DOWN)
        self.assertEqual(_drawn(self.host_end), self._options(OTHER_WAITING, chosen=1))

    def test_the_yes_waits_for_the_other_player_with_only_esc_to_leave(self) -> None:
        self.guest_end.update(END_INPUT_DELAY_NS)
        self.assertIs(self.guest_end.key_down(pygame.K_RETURN), FlowEvent.REMATCH)
        self.assertTrue(_lobby(self.guest).local_ready)
        self.assertIsNone(self.guest_end.key_down(pygame.K_DOWN))
        self.assertIsNone(self.guest_end.key_down(pygame.K_RETURN))  # a second Enter does not leave the room
        self.assertIsNotNone(self.guest.lobby)
        lines = (YOU_READY, OTHER_WAITING, LOBBY_HINT)
        self.assertEqual(_drawn(self.guest_end), _over_match(self.guest_room, lines))
        self.assertIs(self.guest_end.key_down(BACK_KEY), FlowEvent.BACK)
        self.assertIsNone(self.guest.lobby)

    def test_after_the_yes_only_esc_sounds_as_only_esc_does_anything(self) -> None:
        audio = _listen(self)
        self.guest_end.update(END_INPUT_DELAY_NS)
        self.guest_end.key_down(pygame.K_DOWN)
        self.guest_end.key_down(pygame.K_UP)
        self.guest_end.key_down(pygame.K_RETURN)  # the yes
        self.guest_end.key_down(pygame.K_DOWN)
        self.guest_end.key_down(pygame.K_RETURN)
        self.guest_end.key_down(BACK_KEY)
        self.assertEqual(audio.played, [Sound.MENU_MOVE, Sound.MENU_MOVE, Sound.MENU_CONFIRM, Sound.MENU_BACK])

    def test_the_other_players_yes_shows_before_this_one(self) -> None:
        self.guest_end.update(END_INPUT_DELAY_NS)
        self.guest_end.key_down(pygame.K_RETURN)
        self.host_end.update(END_INPUT_DELAY_NS)  # reads the guest's yes
        self.assertEqual(_drawn(self.host_end), self._options(OTHER_READY))

    def test_the_same_end_draws_new_lines_when_a_yes_comes(self) -> None:
        """The panels are made once and kept; a yes must make them again on the screen that shows."""
        for end in (self.host_end, self.guest_end):
            end.update(END_INPUT_DELAY_NS)
            _drawn(end)  # the lines with no yes, kept for the frames that follow
        self.guest_end.key_down(pygame.K_RETURN)
        self.host_end.update(TICK_NS)  # reads the guest's yes
        self.assertEqual(_drawn(self.host_end), self._options(OTHER_READY))
        self.assertEqual(_drawn(self.guest_end), _over_match(self.guest_room, (YOU_READY, OTHER_WAITING, LOBBY_HINT)))

    def test_with_both_yeses_the_rematch_starts_on_both_and_a_second_enter_is_no_yes(self) -> None:
        self.guest_end.update(END_INPUT_DELAY_NS)
        self.guest_end.key_down(pygame.K_RETURN)
        self.host_end.update(END_INPUT_DELAY_NS)
        self.assertIs(self.host_end.key_down(pygame.K_RETURN), FlowEvent.REMATCH)  # starts it inside `ready`
        self.assertIsNone(self.host_end.key_down(pygame.K_RETURN))  # same frame: it would be a yes to the next
        self.assertFalse(_lobby(self.host).local_ready)
        self.assertIs(self.host_end.update(TICK_NS), FlowEvent.STARTED)
        self.assertIs(self.guest_end.update(TICK_NS), FlowEvent.STARTED)
        self.assertEqual([match.number for match in self.host_matches.made], [FIRST_NUMBER, FIRST_NUMBER + 1])
        self.assertEqual([match.number for match in self.guest_matches.made], [FIRST_NUMBER, FIRST_NUMBER + 1])

    def test_leaving_the_room_is_the_other_option_and_the_other_side_is_told(self) -> None:
        self.host_end.update(END_INPUT_DELAY_NS)
        self.host_end.key_down(pygame.K_DOWN)
        self.assertIs(self.host_end.key_down(pygame.K_RETURN), FlowEvent.LEAVE)
        self.assertIsNone(self.host.lobby)
        self.assertIs(self.guest_end.update(TICK_NS), FlowEvent.ROOM_ENDED)
        self.assertIs(self.guest.ended, LobbyEvent.OTHER_LEFT)

    def test_the_match_goes_on_under_it(self) -> None:
        frames = len(self.host_match.frames)
        self.host_end.update(TICK_NS)
        self.assertEqual(len(self.host_match.frames), frames + 1)

    def test_each_end_waits_again_and_offers_the_rematch_first(self) -> None:
        self.host_end.update(END_INPUT_DELAY_NS)
        self.host_end.key_down(pygame.K_DOWN)
        self.host_end.exit()
        self.host_end.enter()
        self.assertIsNone(self.host_end.key_down(pygame.K_RETURN))
        self.host_end.update(END_INPUT_DELAY_NS)
        self.assertIs(self.host_end.key_down(pygame.K_RETURN), FlowEvent.REMATCH)

    def test_the_lines_go_under_the_result_without_covering_it_or_leaving_the_window(self) -> None:
        self.guest_end.update(END_INPUT_DELAY_NS)
        self.host_end.update(END_INPUT_DELAY_NS)
        self.guest_end.key_down(pygame.K_RETURN)  # the guest's lines after its yes; the host's before
        for end in (self.host_end, self.guest_end):
            surface = pygame.Surface(SIZE)
            end.draw(surface)
            # The HUD's result and the end's lines are each on a dark backdrop: the two big ones.
            backdrops = [rect for rect in _pixels(surface, BACKDROP_COLOUR).get_bounding_rects() if rect.width > 100]
            result, lines = sorted(backdrops, key=lambda rect: rect.top)
            self.assertGreaterEqual(lines.top, result.bottom)
            self.assertLessEqual(lines.bottom, SIZE[1])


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
