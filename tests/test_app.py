import contextlib
import io
import os
import shutil
import tempfile
import unittest
import warnings
from collections.abc import Callable
from functools import partial
from pathlib import Path
from typing import Any, cast
from unittest import mock

import pygame

from party.app import (
    MAX_FPS,
    SOUNDS_NOT_LOADED,
    VSYNC_GUARD_FPS,
    WINDOW_SIZE,
    build_flow,
    deliver_events,
    handle_event,
    open_window,
    run,
    start_audio,
    start_images,
    subscribe_sounds,
    switch_debug,
    update_screen,
)
from party.core.codes import OTHER_KEY
from party.core.events import GOAL_SCORED, MATCH_OVER, GameEvents
from party.core.flow import Flow, ScreenId, next_screen
from party.core.hud import Hud
from party.core.keyboard import BACK_KEY, DEBUG_KEY, KeyboardController
from party.core.loop import NANOSECONDS_PER_SECOND, TICK_NS, GameLoop
from party.core.mixer_audio import SOUNDS_DIR, MixerAudio, ask_for_mixer, sound_file
from party.core.images import IMAGES_DIR, SPARK_SHEET_FILE, LoadedImages
from party.core.services import Audio, Images, NullAudio, NullImages, Sound, services
from party.core.state import MinigameId, Outcome
from party.matches import (
    AGAINST_AI,
    AGAINST_AI_LABEL,
    NETWORKED,
    AIOption,
    MinigameChoice,
    MinigameRenderers,
    MinigameSounds,
    clearing_targets,
    hockey_against_ai,
    hockey_in_room,
    match_in_room,
    paint_against_ai,
    paint_codes,
    petanque_levels,
    room_match,
)
from party.minigames.hockey.renderer import HockeyRenderer
from party.minigames.hockey.state import HockeyState
from party.minigames.paint.arena import OPEN_SEED
from party.minigames.paint.renderer import DEFAULT_PALETTE, PALETTES, PaintRenderer
from party.minigames.petanque.mcts import NO_CHOICE, MctsTargets
from party.minigames.petanque.simulation import PetanqueSimulation
from party.minigames.petanque.state import PetanqueState, Phase
from party.minigames.paint.simulation import ARENA_HEIGHT as PAINT_HEIGHT
from party.minigames.paint.simulation import ARENA_WIDTH as PAINT_WIDTH
from party.minigames.paint.state import PaintState, paint_of
from party.net.lobby import LobbyEvent, MatchNumbers, Throw
from party.net.remote_match import HOST_SEAT, PEER_SILENCE_NS, GuestMatch, HostMatch
from party.net.rooms import Room, RoomAnnouncer, RoomFinder, pack_announcement, unpack_announcement
from party.net.session import RoomSession
from party.screens.match import END_INPUT_DELAY_NS, PlayingScreen
from party.screens.menus import MenuScreen, key_symbol
from party.screens.room_match import RoomMatch, RoomMatchScreen
from party.screens.rooms import FindRoomScreen
from party.screens.screen import CONFIRM_KEYS, DOWN_KEYS, UP_KEYS, Screen
from tests.doubles import (
    EventQueue,
    FakeRoomNetwork,
    FakeSocket,
    RecordingAudio,
    RecordingSounds,
    WonAtOnce,
    won_at_once,
)

FIRST_NUMBER: int = 41  # a PC's first match number; the game draws it at random
OTHER_FIRST_NUMBER: int = 200  # the other PC's own

LOCAL_IP: str = "192.168.1.98"  # this PC's card, as the room screens see it
HOST_IP: str = "192.168.1.50"  # the other PC, which made a room
HOST_PORT: int = 61000  # whatever port the host's announcements leave from
FOCUS_LOST: pygame.event.Event = pygame.event.Event(pygame.WINDOWFOCUSLOST)
FOCUS_GAINED: pygame.event.Event = pygame.event.Event(pygame.WINDOWFOCUSGAINED)
WINDOW_CLOSED: pygame.event.Event = pygame.event.Event(pygame.QUIT)
PINTA_SPLAT_FRAMES: int = 70  # a tap's ball flies 49 ticks, and the guest draws a few ticks behind
PETANQUE_HOST_OPTION: int = 3  # the petanque's mode menu: its three levels, then "Criar sala"
PETANQUE_SETTLE_FRAMES: int = 20 * 60  # far longer than a throw takes to come to rest on both PCs
PETANQUE_CHARGE_FRAMES: int = 20  # the guest holds the charge this long
WATCHED_TICKS: int = 10  # the AI sees each state a tick late; ten ticks leave it time to answer
ALT_TAB_CHARGE_FRAMES: int = 10  # the space held this long before the alt-tab: a charge under way
KEYBOARD_SEAT: int = 0  # the seat of this PC's keyboard against the AI, the left one
SOUND_TICK: int = 300  # any tick of a match: the sounds do not read it
# A game event reaches its handlers at the start of the frame after the one that published it (P7 p.13).
EVENT_DELAY_FRAMES: int = 1
# Frames for a match won on its first tick to end on the guest too: in one the host plays that tick
# and sends the state; in the next the guest reads it and draws it at once, still, as it draws any
# first state until its drawn moment gets there, and publishes the end, which its flow hears next.
END_TO_GUEST_FRAMES: int = 2 + EVENT_DELAY_FRAMES

RoomFactory = Callable[[RoomSession, int, KeyboardController], RoomMatch[Any]]


def won_in_room(session: RoomSession, number: int, keyboard: KeyboardController) -> RoomMatch[HockeyState]:
    """A room's match, made as `party.app` makes one, that the host's seat wins on its first tick."""
    return match_in_room(WonAtOnce, session, number, keyboard)


def _key(event_type: int, key: int) -> pygame.event.Event:
    return pygame.event.Event(event_type, key=key)


def _tap(flow: Flow[Screen], key: int) -> None:
    handle_event(_key(pygame.KEYDOWN, key), flow)
    handle_event(_key(pygame.KEYUP, key), flow)


def _balls_of(state: PaintState, seat: int) -> int:
    """How many of `seat`'s balls are in the air."""
    return sum(1 for ball in state.balls if ball.seat == seat)


def _renderers() -> MinigameRenderers:
    return MinigameRenderers({MinigameId.HOCKEY: HockeyRenderer(), MinigameId.PAINT: PaintRenderer()})


def _frame(flow: Flow[Screen], queue: EventQueue, renderer: MinigameRenderers, frame_ns: int) -> None:
    """One frame as `run` makes it, with no keys: first the game events the last frame published,
    through the same `deliver_events` (P7 p.13), then the screen's own step."""
    deliver_events(queue.take(), queue.events, flow, renderer)
    update_screen(flow, frame_ns)


class AppTest(unittest.TestCase):
    def setUp(self) -> None:
        self.down: set[int] = set()  # the keys SDL would say are down
        self.sockets: list[FakeSocket] = []  # every socket the room screens opened, in order
        self._assemble(hockey_against_ai)

    def _assemble(
        self, make_match: Callable[[KeyboardController], GameLoop[HockeyState]], events: GameEvents | None = None
    ) -> None:
        """The game put together as `run` does it, with the matches `make_match` makes. Its game
        events wait in `self.queue`, a list, unless a test gives `events` of its own."""
        keyboard = KeyboardController()
        self.renderer: MinigameRenderers = _renderers()
        self.queue: EventQueue = EventQueue()
        self.events: GameEvents = self.queue.events if events is None else events
        self.choice: MinigameChoice = MinigameChoice({
            MinigameId.HOCKEY: (AIOption(AGAINST_AI_LABEL, make_match),),
            MinigameId.PAINT: (AIOption(AGAINST_AI_LABEL, paint_against_ai),),
            MinigameId.PETANQUE: AGAINST_AI[MinigameId.PETANQUE],
        }, NETWORKED)
        self.playing: PlayingScreen[Any] = PlayingScreen(
            keyboard, self.choice.against_ai, self.renderer, Hud(), self.events, self.down.__contains__
        )
        self.net: FakeRoomNetwork = FakeRoomNetwork()
        self.session: RoomSession = RoomSession(
            MinigameId.HOCKEY, MatchNumbers(FIRST_NUMBER), self.net.open_port, self.net.connect
        )
        room = RoomMatchScreen(
            self.session, keyboard, hockey_in_room, self.renderer, self.events, self.down.__contains__
        )
        self.flow: Flow[Screen] = build_flow(
            self.playing, room, self._announcer, self._finder, self.net.listen, self.session, self.events, self.choice
        )

    def _announcer(self) -> RoomAnnouncer:
        """The host's network, on a socket that never touches the real one."""
        self.sockets.append(FakeSocket())
        return RoomAnnouncer(MinigameId.HOCKEY, self.sockets[-1], (LOCAL_IP,))

    def _finder(self) -> RoomFinder:
        self.sockets.append(FakeSocket())
        return RoomFinder(self.sockets[-1], (LOCAL_IP,))

    def _choose_mode(self, option: int) -> None:
        """From the main menu to the mode, then the option that many lines down."""
        _tap(self.flow, pygame.K_RETURN)  # Jogar
        _tap(self.flow, pygame.K_RETURN)  # Hóquei
        for _ in range(option):
            _tap(self.flow, pygame.K_DOWN)
        _tap(self.flow, pygame.K_RETURN)

    def _match(self) -> GameLoop[Any]:
        loop = self.playing.match
        if loop is None:
            raise AssertionError("no match")
        return loop

    def _start_match(self) -> GameLoop[HockeyState]:
        for _ in range(3):  # Jogar, Hóquei, Contra a IA
            _tap(self.flow, pygame.K_RETURN)
        return self._match()

    def _tick(self, ticks: int = 1) -> None:
        """Frames of one tick each, as the window loop makes them."""
        for _ in range(ticks):
            _frame(self.flow, self.queue, self.renderer, TICK_NS)

    def test_the_game_opens_on_the_main_menu_with_no_match(self) -> None:
        self.assertIs(self.flow.current, ScreenId.MAIN_MENU)
        self.assertIsNone(self.playing.match)

    def test_three_enters_start_the_hockey_against_the_ai(self) -> None:
        loop = self._start_match()
        self.assertIs(self.flow.current, ScreenId.PLAYING)
        self.assertEqual(loop.current.tick, 0)

    def test_closing_the_window_quits_from_the_menu(self) -> None:
        handle_event(WINDOW_CLOSED, self.flow)
        self.assertTrue(self.flow.finished)

    def test_closing_the_window_quits_from_a_match(self) -> None:
        self._start_match()
        handle_event(WINDOW_CLOSED, self.flow)
        self.assertTrue(self.flow.finished)

    def test_keys_reach_the_left_paddle_through_the_keyboard(self) -> None:
        loop = self._start_match()
        start = loop.current.paddles[0].x
        handle_event(_key(pygame.KEYDOWN, pygame.K_d), self.flow)
        self._tick()
        self.assertGreater(loop.current.paddles[0].x, start)

    def test_letting_go_of_a_key_stops_the_paddle(self) -> None:
        loop = self._start_match()
        handle_event(_key(pygame.KEYDOWN, pygame.K_d), self.flow)
        self._tick()
        moved_to = loop.current.paddles[0].x
        handle_event(_key(pygame.KEYUP, pygame.K_d), self.flow)
        self._tick()
        self.assertEqual(loop.current.paddles[0].x, moved_to)

    def test_the_ai_plays_the_right_paddle_whatever_the_left_one_does(self) -> None:
        loop = self._start_match()
        left_start, right_start = loop.current.paddles[0].x, loop.current.paddles[1]
        handle_event(_key(pygame.KEYDOWN, pygame.K_d), self.flow)
        self._tick(WATCHED_TICKS)
        self.assertGreater(loop.current.paddles[0].x, left_start)  # the left paddle did move
        self.assertEqual(loop.current.paddles[1], right_start)  # on its spot, level with the puck

    def test_esc_pauses_a_match_and_esc_again_resumes_it(self) -> None:
        loop = self._start_match()
        _tap(self.flow, BACK_KEY)
        self.assertIs(self.flow.current, ScreenId.PAUSED)
        self.assertEqual(loop.advance(NANOSECONDS_PER_SECOND), 0)  # the clock stopped
        _tap(self.flow, BACK_KEY)
        self.assertIs(self.flow.current, ScreenId.PLAYING)
        self.assertFalse(loop.paused)

    def test_losing_focus_in_a_match_opens_the_pause_and_coming_back_keeps_it(self) -> None:
        loop = self._start_match()
        handle_event(FOCUS_LOST, self.flow)
        self.assertIs(self.flow.current, ScreenId.PAUSED)
        handle_event(FOCUS_GAINED, self.flow)
        self.assertIs(self.flow.current, ScreenId.PAUSED)  # the player chooses when to go on
        self.assertTrue(loop.paused)

    def test_losing_focus_on_a_menu_changes_nothing(self) -> None:
        handle_event(FOCUS_LOST, self.flow)
        self.assertIs(self.flow.current, ScreenId.MAIN_MENU)

    def test_a_key_held_through_an_alt_tab_stops_on_the_first_tick_back(self) -> None:
        """If the key's release is lost with the focus, the Neutral stops it on the first tick back."""
        loop = self._start_match()
        handle_event(_key(pygame.KEYDOWN, pygame.K_d), self.flow)
        self._tick()
        moved_to = loop.current.paddles[0].x
        handle_event(FOCUS_LOST, self.flow)
        handle_event(FOCUS_GAINED, self.flow)
        _tap(self.flow, pygame.K_RETURN)  # Continuar
        self._tick()
        self.assertEqual(loop.current.paddles[0].x, moved_to)

    def _hold_the_space_in_the_pinta(self) -> GameLoop[Any]:
        """Into the Pinta against the AI, with the space held long enough to be charging."""
        _tap(self.flow, pygame.K_RETURN)  # Jogar
        _tap(self.flow, pygame.K_DOWN)
        _tap(self.flow, pygame.K_RETURN)  # Pinta a arena
        _tap(self.flow, pygame.K_RETURN)  # Contra a IA
        handle_event(_key(pygame.KEYDOWN, pygame.K_SPACE), self.flow)
        self._tick(ALT_TAB_CHARGE_FRAMES)
        return self._match()

    def test_a_charge_let_go_in_the_frame_of_an_alt_tab_does_not_shoot(self) -> None:
        """What SDL sent at an alt-tab with the space held (#48): its KEYUP, then the focus loss, in
        one frame's events. The release waits in the keyboard's queue, the focus loss opens the
        pause, and the match screen's exit lets go of it before any tick."""
        loop = self._hold_the_space_in_the_pinta()
        deliver_events([_key(pygame.KEYUP, pygame.K_SPACE), FOCUS_LOST], self.events, self.flow, self.renderer)
        _tap(self.flow, pygame.K_RETURN)  # Continuar
        self._tick()
        self.assertEqual(_balls_of(loop.current, KEYBOARD_SEAT), 0)

    def test_a_charge_let_go_a_frame_before_the_alt_tab_shoots(self) -> None:
        """The control of the test above: with the KEYUP one frame earlier, that frame's tick reads
        the release before the focus loss comes, and the ball goes."""
        loop = self._hold_the_space_in_the_pinta()
        deliver_events([_key(pygame.KEYUP, pygame.K_SPACE)], self.events, self.flow, self.renderer)
        self._tick()
        deliver_events([FOCUS_LOST], self.events, self.flow, self.renderer)
        _tap(self.flow, pygame.K_RETURN)  # Continuar
        self._tick()
        self.assertEqual(_balls_of(loop.current, KEYBOARD_SEAT), 1)

    def test_the_pause_leads_back_to_the_main_menu(self) -> None:
        self._start_match()
        _tap(self.flow, BACK_KEY)
        _tap(self.flow, pygame.K_DOWN)  # Menu principal
        _tap(self.flow, pygame.K_RETURN)
        self.assertIs(self.flow.current, ScreenId.MAIN_MENU)

    def test_a_match_played_to_the_end_offers_a_rematch_that_starts_another(self) -> None:
        self._assemble(won_at_once)  # the left seat wins on the first tick
        old = self._start_match()
        self._tick(1 + EVENT_DELAY_FRAMES)  # the tick that ends it, then the frame that hears the end
        self.assertIs(self.flow.current, ScreenId.MATCH_OVER)
        update_screen(self.flow, END_INPUT_DELAY_NS)  # the moment the end ignores keys goes by
        _tap(self.flow, pygame.K_RETURN)  # Revanche
        self.assertIs(self.flow.current, ScreenId.PLAYING)
        self.assertIsNot(self._match(), old)
        self.assertEqual(self._match().current.tick, 0)

    def test_an_end_heard_after_the_focus_went_still_shows_and_not_the_pause(self) -> None:
        """Should the focus come out of the queue before the end, the pause opens, and the end, which
        is published once, must still land: "Continuar" would go back to a match already over."""
        self._assemble(won_at_once)
        self._start_match()
        self._tick()  # the tick that ends it publishes the end
        handle_event(FOCUS_LOST, self.flow)  # the focus goes first
        self.assertIs(self.flow.current, ScreenId.PAUSED)
        self._tick()  # the frame that hears the end
        self.assertIs(self.flow.current, ScreenId.MATCH_OVER)

    def test_on_pygames_queue_the_end_comes_out_before_the_next_frames_keys(self) -> None:
        """`deliver_events`, as `run` calls it, on pygame's own queue with no window (SDL's dummy
        driver): the frame of P7 p.28, publication, delivery and reaction, with the real queue."""
        self.enterContext(mock.patch.dict(os.environ, {"SDL_VIDEODRIVER": "dummy"}))
        pygame.display.init()
        self.addCleanup(pygame.display.quit)
        pygame.event.clear()
        events = GameEvents()  # pygame's own post, as in `run`
        heard_on: list[ScreenId] = []  # the screen on when the end came out of the queue
        events.subscribe(MATCH_OVER, lambda _event: heard_on.append(self.flow.current))  # before the flow's
        self._assemble(won_at_once, events)
        self._start_match()
        update_screen(self.flow, TICK_NS)  # the tick that ends the match publishes the end
        pygame.event.post(_key(pygame.KEYDOWN, BACK_KEY))  # then the player presses Esc
        deliver_events(pygame.event.get(), events, self.flow, self.renderer)
        self.assertEqual(heard_on, [ScreenId.PLAYING])  # the end came out first, with the match still on
        self.assertIs(self.flow.current, ScreenId.MATCH_OVER)  # and the Esc found the end, which ignores it

    def test_the_frames_delivery_gives_f3_to_the_debug_drawing_and_the_other_keys_to_the_flow(self) -> None:
        self._start_match()
        keys = [_key(pygame.KEYDOWN, DEBUG_KEY), _key(pygame.KEYUP, DEBUG_KEY), _key(pygame.KEYDOWN, BACK_KEY)]
        deliver_events(keys, self.events, self.flow, self.renderer)
        self.assertTrue(self.renderer.debug)
        self.assertIs(self.flow.current, ScreenId.PAUSED)

    def test_against_the_ai_stays_the_first_mode_so_three_enters_still_play(self) -> None:
        """The smoke test goes into a match with three Enters (README, how to run)."""
        mode = self.flow.screens[ScreenId.CHOOSE_MODE]
        if not isinstance(mode, MenuScreen):
            raise AssertionError("the mode screen is not a menu")
        self.assertEqual([item.label for item in mode.items], ["Contra a IA", "Criar sala", "Procurar sala"])

    def test_the_pinta_is_the_second_minigame_and_plays_against_the_ai(self) -> None:
        _tap(self.flow, pygame.K_RETURN)  # Jogar
        _tap(self.flow, pygame.K_DOWN)
        _tap(self.flow, pygame.K_RETURN)  # Pinta a arena
        mode = self.flow.screens[ScreenId.CHOOSE_MODE]
        if not isinstance(mode, MenuScreen):
            raise AssertionError("the mode screen is not a menu")
        self.assertEqual([item.label for item in mode.items], ["Contra a IA", "Criar sala", "Procurar sala"])
        _tap(self.flow, pygame.K_RETURN)
        self.assertIs(self.flow.current, ScreenId.PLAYING)
        self.assertIsInstance(self._match().current, PaintState)
        self.assertNotEqual(self._match().current.seed, OPEN_SEED)  # an arena with blocks, drawn at random
        self._tick(2)
        self.assertEqual(self._match().current.tick, 2)

    def test_the_petanque_offers_its_three_levels_and_plays_the_one_picked(self) -> None:
        _tap(self.flow, pygame.K_RETURN)  # Jogar
        _tap(self.flow, pygame.K_DOWN)
        _tap(self.flow, pygame.K_DOWN)
        _tap(self.flow, pygame.K_RETURN)  # Petanca
        mode = self.flow.screens[ScreenId.CHOOSE_MODE]
        if not isinstance(mode, MenuScreen):
            raise AssertionError("the mode screen is not a menu")
        self.assertEqual([item.label for item in mode.items], [
            "Contra a IA: fácil", "Contra a IA: médio", "Contra a IA: difícil", "Criar sala", "Procurar sala",
        ])  # the levels first, then the rooms (#39)
        _tap(self.flow, pygame.K_DOWN)
        _tap(self.flow, pygame.K_RETURN)  # médio
        self.assertIs(self.flow.current, ScreenId.PLAYING)
        self.assertIsInstance(self._match().current, PetanqueState)
        self.assertEqual(self.choice.level, 1)

    def test_going_back_from_the_pinta_to_the_hockey_brings_the_rooms_back(self) -> None:
        _tap(self.flow, pygame.K_RETURN)  # Jogar
        _tap(self.flow, pygame.K_DOWN)
        _tap(self.flow, pygame.K_RETURN)  # Pinta a arena
        _tap(self.flow, BACK_KEY)
        _tap(self.flow, pygame.K_RETURN)  # Hóquei: each visit to a menu starts on its first option
        mode = self.flow.screens[ScreenId.CHOOSE_MODE]
        if not isinstance(mode, MenuScreen):
            raise AssertionError("the mode screen is not a menu")
        self.assertEqual([item.label for item in mode.items], ["Contra a IA", "Criar sala", "Procurar sala"])
        _tap(self.flow, pygame.K_RETURN)
        self.assertIsInstance(self._match().current, HockeyState)

    def test_each_minigame_is_drawn_by_its_own_renderer_and_f3_switches_both(self) -> None:
        hockey, paint = HockeyRenderer(), PaintRenderer()
        renderers = MinigameRenderers({MinigameId.HOCKEY: hockey, MinigameId.PAINT: paint})
        renderers.debug = True
        self.assertTrue(hockey.debug and paint.debug and renderers.debug)
        surface = pygame.Surface(WINDOW_SIZE)
        with mock.patch.object(PaintRenderer, "draw") as draw:
            state = paint_against_ai(KeyboardController()).current
            renderers.draw(surface, state, state, 0.0)
        draw.assert_called_once_with(surface, state, state, 0.0)

    def test_each_minigame_is_heard_by_its_own_sounds_and_one_without_any_by_none(self) -> None:
        hockey: RecordingSounds[Any] = RecordingSounds()
        sounds = MinigameSounds({MinigameId.HOCKEY: hockey})
        hockey_state = hockey_against_ai(KeyboardController()).current
        paint_state = paint_against_ai(KeyboardController()).current
        sounds.start(hockey_state)
        sounds.hear([hockey_state])
        sounds.start(paint_state)  # the Pinta has no sounds of its own (ADR 0062): nothing to follow
        sounds.hear([paint_state])
        sounds.hear([])  # a frame with no ticks
        self.assertEqual((hockey.started, hockey.heard), ([hockey_state], [[hockey_state]]))

    def test_the_window_fits_the_pinta_too(self) -> None:
        self.assertEqual(WINDOW_SIZE, (int(PAINT_WIDTH), int(PAINT_HEIGHT)))

    def test_making_a_room_announces_it_until_esc_goes_back_to_the_mode(self) -> None:
        self._choose_mode(1)  # Criar sala
        self.assertIs(self.flow.current, ScreenId.HOST_ROOM)
        update_screen(self.flow, TICK_NS)
        self.assertEqual(len(self.sockets[0].sent), 1)  # announced on the first frame
        _tap(self.flow, BACK_KEY)
        self.assertIs(self.flow.current, ScreenId.CHOOSE_MODE)
        self.assertTrue(self.sockets[0].closed)

    def test_finding_rooms_lists_the_one_announced(self) -> None:
        self._choose_mode(2)  # Procurar sala
        self.assertIs(self.flow.current, ScreenId.FIND_ROOM)
        self.sockets[0].inbox.append((pack_announcement(MinigameId.HOCKEY), (HOST_IP, HOST_PORT)))
        update_screen(self.flow, TICK_NS)
        screen = self.flow.screens[ScreenId.FIND_ROOM]
        if not isinstance(screen, FindRoomScreen) or screen.network is None:
            raise AssertionError("no room finder open")
        self.assertEqual(screen.network.rooms, (Room(HOST_IP, MinigameId.HOCKEY),))

    def test_closing_the_window_on_a_room_screen_closes_its_socket(self) -> None:
        self._choose_mode(2)
        handle_event(WINDOW_CLOSED, self.flow)
        self.assertTrue(self.flow.finished)
        self.assertTrue(self.sockets[0].closed)

    def test_each_visit_to_a_room_screen_opens_a_new_socket(self) -> None:
        self._choose_mode(1)
        _tap(self.flow, BACK_KEY)
        _tap(self.flow, pygame.K_DOWN)
        _tap(self.flow, pygame.K_RETURN)  # Criar sala again
        self.assertEqual(len(self.sockets), 2)
        self.assertEqual([sock.closed for sock in self.sockets], [True, False])

    def test_making_a_room_listens_for_the_guest_until_esc(self) -> None:
        self._choose_mode(1)  # Criar sala
        self.assertEqual([listener.closed for listener in self.net.listeners], [False])
        _tap(self.flow, BACK_KEY)
        self.assertEqual([listener.closed for listener in self.net.listeners], [True])

    def test_closing_the_window_while_joining_ends_the_connection(self) -> None:
        self._choose_mode(2)  # Procurar sala
        self.sockets[0].inbox.append((pack_announcement(MinigameId.HOCKEY), (HOST_IP, HOST_PORT)))
        update_screen(self.flow, TICK_NS)
        _tap(self.flow, pygame.K_RETURN)  # the room
        self.assertIs(self.flow.current, ScreenId.JOINING)
        handle_event(WINDOW_CLOSED, self.flow)
        self.assertTrue(self.flow.finished)
        self.assertTrue(self.net.links[0].closed)
        self.assertTrue(self.net.ports[0].closed)

    def test_no_option_of_any_menu_is_a_dead_end(self) -> None:
        """An option with no rule would run its action and leave the player where they were."""
        for screen_id, screen in self.flow.screens.items():
            if isinstance(screen, MenuScreen):
                for item in screen.items:
                    self.assertIsNot(next_screen(screen_id, item.event), screen_id, (screen_id, item.label))

    def test_the_end_of_a_match_asks_for_its_sound_on_the_frame_that_hears_it(self) -> None:
        self._assemble(won_at_once)
        audio = RecordingAudio()
        services.provide_audio(audio)
        self.addCleanup(services.provide_audio, None)  # the null service back, for the tests after
        subscribe_sounds(self.events)  # as `run` does, on the game events the screens publish to
        self._start_match()
        audio.played.clear()  # the menus' own sounds, on the way to the match
        self._tick(1)  # the tick that ends it publishes the end
        self.assertEqual(audio.played, [])
        self._tick(EVENT_DELAY_FRAMES)  # the frame that hears it
        self.assertEqual(audio.played, [Sound.MATCH_OVER])


class _Pc:
    """One PC's game, put together as `run` does it, with a network of its own."""

    def __init__(self, first_number: int, make_room: RoomFactory) -> None:
        self.sockets: list[FakeSocket] = []  # the announcer's and the finder's, in the order they opened
        self.down: set[int] = set()  # the keys SDL would say are down
        self.net: FakeRoomNetwork = FakeRoomNetwork()
        self.session: RoomSession = RoomSession(
            MinigameId.HOCKEY, MatchNumbers(first_number), self.net.open_port, self.net.connect
        )
        keyboard = KeyboardController()
        self.renderer: MinigameRenderers = _renderers()
        self.queue: EventQueue = EventQueue()  # this PC's game events
        self.choice: MinigameChoice = MinigameChoice({
            MinigameId.HOCKEY: (AIOption(AGAINST_AI_LABEL, hockey_against_ai),),
            MinigameId.PAINT: (AIOption(AGAINST_AI_LABEL, paint_against_ai),),
            MinigameId.PETANQUE: AGAINST_AI[MinigameId.PETANQUE],
        }, NETWORKED)
        choice = self.choice
        playing: PlayingScreen[Any] = PlayingScreen(
            keyboard, choice.against_ai, self.renderer, Hud(), self.queue.events, self.down.__contains__
        )
        self.room: RoomMatchScreen[Any] = RoomMatchScreen(
            self.session, keyboard, make_room, self.renderer, self.queue.events, self.down.__contains__
        )
        self.flow: Flow[Screen] = build_flow(
            playing, self.room, self._announcer, self._finder, self.net.listen, self.session, self.queue.events,
            choice,
        )

    def _announcer(self) -> RoomAnnouncer:
        self.sockets.append(FakeSocket())
        return RoomAnnouncer(self.choice.chosen, self.sockets[-1], (LOCAL_IP,))

    def _finder(self) -> RoomFinder:
        self.sockets.append(FakeSocket())
        return RoomFinder(self.sockets[-1], (LOCAL_IP,))

    def choose_mode(self, option: int, minigame: int = 0) -> None:
        """From the main menu to the mode of the minigame that many lines down (0, the hockey), then
        the option that many lines down."""
        _tap(self.flow, pygame.K_RETURN)  # Jogar
        for _ in range(minigame):
            _tap(self.flow, pygame.K_DOWN)
        _tap(self.flow, pygame.K_RETURN)  # the minigame
        for _ in range(option):
            _tap(self.flow, pygame.K_DOWN)
        _tap(self.flow, pygame.K_RETURN)

    def match_number(self) -> int | None:
        return None if self.session.lobby is None else self.session.lobby.match_number

    def match(self) -> RoomMatch[Any]:
        if self.room.match is None:
            raise AssertionError("no room match started")
        return self.room.match


class _TwoPcsInARoom(unittest.TestCase):
    """The host's game and the guest's, each with its own flow, joined by a connection with no
    socket: the guest has heard the room and picked it, and its connection waits at the host. The
    datagrams each PC sends reach the other one frame later, none lost, while `lan_up` holds."""

    def _make_room(self) -> RoomFactory:
        return hockey_in_room

    def setUp(self) -> None:
        self.lan_up: bool = True
        self.host: _Pc = _Pc(FIRST_NUMBER, self._make_room())
        self.guest: _Pc = _Pc(OTHER_FIRST_NUMBER, self._make_room())
        self.host.choose_mode(1)  # Criar sala
        self.guest.choose_mode(2)  # Procurar sala
        self.guest.sockets[0].inbox.append((pack_announcement(MinigameId.HOCKEY), (HOST_IP, HOST_PORT)))
        self._frames(1)
        _tap(self.guest.flow, pygame.K_RETURN)  # the room heard
        self.host.net.listeners[0].arrived.append(self.guest.net.far_ends[0])

    def _frames(self, count: int, frame_ns: int = TICK_NS) -> None:
        for _ in range(count):
            _frame(self.guest.flow, self.guest.queue, self.guest.renderer, frame_ns)
            self._carry(self.guest, self.host)
            _frame(self.host.flow, self.host.queue, self.host.renderer, frame_ns)
            self._carry(self.host, self.guest)

    def _carry(self, sender: _Pc, receiver: _Pc) -> None:
        """The datagrams `sender` sent this frame go to `receiver`'s room port, for its next read."""
        if not self.lan_up or not sender.net.ports or not receiver.net.ports:
            return
        sent = sender.net.ports[-1].sent
        receiver.net.ports[-1].inbox.extend(sent)
        sent.clear()

    def _start(self) -> None:
        """Into the lobby, a yes from each, and the host starts the match."""
        self._frames(3)
        _tap(self.guest.flow, pygame.K_RETURN)
        self._frames(1)
        _tap(self.host.flow, pygame.K_RETURN)
        self._frames(1)

    def _screens(self) -> list[ScreenId]:
        return [self.host.flow.current, self.guest.flow.current]


class PintaOnTwoPcsTest(_TwoPcsInARoom):
    """The Pinta in a room (issue #32): the host made a room for the Pinta, and the guest picked it."""

    def _make_room(self) -> RoomFactory:
        return room_match

    def setUp(self) -> None:
        self.lan_up = True
        self.host = _Pc(FIRST_NUMBER, self._make_room())
        self.guest = _Pc(OTHER_FIRST_NUMBER, self._make_room())
        self.host.choose_mode(1, minigame=1)  # Pinta a arena, Criar sala
        self.guest.choose_mode(2)  # Procurar sala: the guest's menu choice does not matter, the room's does
        announced = self.host.sockets[0]
        self._frames(1)
        _card, datagram, _address = announced.sent[-1]
        self.assertIs(unpack_announcement(datagram), MinigameId.PAINT)  # the room says what it plays
        self.guest.sockets[0].inbox.append((datagram, (HOST_IP, HOST_PORT)))
        self._frames(1)
        _tap(self.guest.flow, pygame.K_RETURN)  # the room heard
        self.host.net.listeners[0].arrived.append(self.guest.net.far_ends[0])

    def test_the_room_says_it_plays_the_pinta_and_the_guest_learns_it(self) -> None:
        self._frames(3)
        lobbies = [pc.session.lobby for pc in (self.host, self.guest)]
        self.assertEqual([lobby.minigame if lobby else None for lobby in lobbies], [MinigameId.PAINT] * 2)

    def test_both_pcs_play_the_same_arena_from_the_seed_the_host_drew(self) -> None:
        self._start()
        self.assertEqual(self._screens(), [ScreenId.ROOM_MATCH, ScreenId.ROOM_MATCH])
        host, guest = self.host.match(), self.guest.match()
        self.assertIsInstance(host.current, PaintState)
        self.assertIsInstance(guest.current, PaintState)
        lobby = self.host.session.lobby
        assert lobby is not None and lobby.match_seed is not None
        self.assertEqual(host.current.seed, lobby.match_seed)
        self.assertEqual(guest.current.seed, lobby.match_seed)  # before any state came: its own tick-0 state

    def test_the_guests_shot_paints_the_floor_on_both_pcs(self) -> None:
        self._start()
        _tap(self.guest.flow, pygame.K_SPACE)  # a tap: a shot of the guest's seat
        self._frames(PINTA_SPLAT_FRAMES)
        on_host, on_guest = self.host.match().current, self.guest.match().current
        self.assertGreater(on_host.floor.count(paint_of(1)), 0)
        self.assertGreater(on_guest.floor.count(paint_of(1)), 0)  # the cells came over the network

    def _hold_the_space_on_the_host(self) -> None:
        """Into the match on both PCs, with the space held on the host long enough to be charging."""
        self._start()
        handle_event(_key(pygame.KEYDOWN, pygame.K_SPACE), self.host.flow)
        self._frames(ALT_TAB_CHARGE_FRAMES)

    def _deliver_to_the_host(self, *pending: pygame.event.Event) -> None:
        """Window events at the start of the host's next frame, in this order."""
        deliver_events(pending, self.host.queue.events, self.host.flow, self.host.renderer)

    def test_a_charge_let_go_in_the_frame_of_an_alt_tab_does_not_shoot(self) -> None:
        """As against the AI (#48), but with no pause: the focus loss opens the menu over the match,
        which goes on, and the room screen's exit lets go of the release before the next tick."""
        self._hold_the_space_on_the_host()
        self._deliver_to_the_host(_key(pygame.KEYUP, pygame.K_SPACE), FOCUS_LOST)
        self.assertIs(self.host.flow.current, ScreenId.ROOM_MENU)
        self._frames(1)
        self.assertEqual(_balls_of(self.host.match().current, HOST_SEAT), 0)

    def test_a_charge_let_go_a_frame_before_the_alt_tab_shoots(self) -> None:
        """The control: with the KEYUP one frame earlier, the host's tick reads the release first."""
        self._hold_the_space_on_the_host()
        self._deliver_to_the_host(_key(pygame.KEYUP, pygame.K_SPACE))
        self._frames(1)
        self._deliver_to_the_host(FOCUS_LOST)
        self._frames(1)
        self.assertEqual(_balls_of(self.host.match().current, HOST_SEAT), 1)


class PetanqueOnTwoPcsTest(_TwoPcsInARoom):
    """The petanque in a room (issue #39): the host made a room for the petanque, and the guest
    picked it. The guest's throws go by TCP, through the lobby (ADR 0054)."""

    def _make_room(self) -> RoomFactory:
        return room_match

    def setUp(self) -> None:
        self.lan_up = True
        self.host = _Pc(FIRST_NUMBER, self._make_room())
        self.guest = _Pc(OTHER_FIRST_NUMBER, self._make_room())
        self.host.choose_mode(PETANQUE_HOST_OPTION, minigame=2)  # Petanca, Criar sala, after the three levels
        self.guest.choose_mode(2)  # Procurar sala
        announced = self.host.sockets[0]
        self._frames(1)
        _card, datagram, _address = announced.sent[-1]
        self.assertIs(unpack_announcement(datagram), MinigameId.PETANQUE)
        self.guest.sockets[0].inbox.append((datagram, (HOST_IP, HOST_PORT)))
        self._frames(1)
        _tap(self.guest.flow, pygame.K_RETURN)  # the room heard
        self.host.net.listeners[0].arrived.append(self.guest.net.far_ends[0])

    def _frames_until(self, done: Callable[[], bool]) -> None:
        for _ in range(PETANQUE_SETTLE_FRAMES):
            if done():
                return
            self._frames(1)
        raise AssertionError("not done in time")

    def _guests_turn_on_both(self) -> bool:
        states = [pc.match().current for pc in (self.host, self.guest)]
        return all(state.phase is Phase.AIMING and state.thrower == 1 for state in states)

    def test_both_pcs_play_the_petanque_and_the_guests_throw_goes_by_tcp(self) -> None:
        self._start()
        self.assertEqual(self._screens(), [ScreenId.ROOM_MATCH, ScreenId.ROOM_MATCH])
        self.assertIsInstance(self.host.match().current, PetanqueState)
        _tap(self.host.flow, pygame.K_SPACE)  # the host's seat throws first: a tap
        self._frames_until(self._guests_turn_on_both)
        handle_event(_key(pygame.KEYDOWN, pygame.K_SPACE), self.guest.flow)
        self._frames(PETANQUE_CHARGE_FRAMES)
        handle_event(_key(pygame.KEYUP, pygame.K_SPACE), self.guest.flow)
        self._frames(1)
        throws = [message for message in self.guest.net.links[0].sent if isinstance(message, Throw)]
        self.assertEqual(len(throws), 1)
        self.assertGreater(throws[0].charge, 0.0)  # the charge the guest's screen showed
        self._frames_until(lambda: all(len(pc.match().current.balls) == 2 for pc in (self.host, self.guest)))
        self.assertEqual(self.host.match().current.balls[-1].seat, 1)


class RoomOnTwoPcsTest(_TwoPcsInARoom):
    def test_picking_the_room_takes_both_pcs_to_the_lobby(self) -> None:
        self.assertIs(self.guest.flow.current, ScreenId.JOINING)
        self.assertEqual(self.guest.net.dialled, [HOST_IP])
        self._frames(3)  # connected, and the Join; accepted, and the Welcome; the guest reads it
        self.assertIs(self.host.flow.current, ScreenId.LOBBY)
        self.assertIs(self.guest.flow.current, ScreenId.LOBBY)
        self.assertTrue(self.host.sockets[0].closed)  # a full room is no longer announced
        self.assertTrue(self.guest.sockets[0].closed)  # and the guest stopped looking for rooms

    def test_both_yeses_start_the_same_match_on_both_pcs(self) -> None:
        self._frames(3)
        _tap(self.guest.flow, pygame.K_RETURN)
        self._frames(1)
        self.assertIsNone(self.host.match_number())  # one yes is not enough
        _tap(self.host.flow, pygame.K_RETURN)
        self._frames(1)
        self.assertEqual([self.host.match_number(), self.guest.match_number()], [FIRST_NUMBER, FIRST_NUMBER])

    def test_the_guest_leaving_goes_back_to_the_mode_and_the_host_is_told(self) -> None:
        self._frames(3)
        _tap(self.guest.flow, BACK_KEY)
        self.assertIs(self.guest.flow.current, ScreenId.CHOOSE_MODE)
        self.assertIsNone(self.guest.session.lobby)
        self._frames(1)
        self.assertIs(self.host.flow.current, ScreenId.LOBBY)  # it stays, to say why
        self.assertIs(self.host.session.ended, LobbyEvent.OTHER_LEFT)
        _tap(self.host.flow, BACK_KEY)
        self.assertIs(self.host.flow.current, ScreenId.CHOOSE_MODE)
        self.assertIsNone(self.host.session.lobby)
        self.assertTrue(self.host.net.ports[0].closed)

    def test_giving_up_the_join_goes_back_to_the_list_and_the_room_takes_another_guest(self) -> None:
        self._frames(1)  # connected, and accepted
        _tap(self.guest.flow, BACK_KEY)
        self.assertIs(self.guest.flow.current, ScreenId.FIND_ROOM)
        self.assertTrue(self.guest.net.ports[0].closed)
        self._frames(1)
        self.assertIs(self.host.flow.current, ScreenId.HOST_ROOM)
        self.assertEqual([listener.closed for listener in self.host.net.listeners], [True, False])

    def test_the_host_runs_the_match_and_the_guests_keys_move_the_right_paddle_on_both_pcs(self) -> None:
        self._start()
        self.assertEqual(self._screens(), [ScreenId.ROOM_MATCH, ScreenId.ROOM_MATCH])
        self.assertIsInstance(self.host.match(), HostMatch)
        self.assertIsInstance(self.guest.match(), GuestMatch)
        start = self.host.match().current.paddles
        handle_event(_key(pygame.KEYDOWN, pygame.K_s), self.guest.flow)  # down, on the guest's keyboard
        self._frames(WATCHED_TICKS)
        on_host, on_guest = self.host.match().current.paddles, self.guest.match().current.paddles
        self.assertGreater(on_host[1].y, start[1].y)
        self.assertGreater(on_guest[1].y, start[1].y)  # the host's state, drawn a few ticks behind
        self.assertEqual(on_host[0].y, start[0].y)  # the host's paddle never heard that key

    def test_esc_in_a_room_match_opens_the_menu_and_the_match_goes_on(self) -> None:
        self._start()
        _tap(self.host.flow, BACK_KEY)
        self.assertIs(self.host.flow.current, ScreenId.ROOM_MENU)
        before = self.host.match().current.tick
        self._frames(1)
        self.assertGreater(self.host.match().current.tick, before)  # no pause: the other PC plays on
        _tap(self.host.flow, BACK_KEY)
        self.assertIs(self.host.flow.current, ScreenId.ROOM_MATCH)

    def test_leaving_mid_match_takes_this_pc_to_the_mode_and_the_other_to_the_lobby_told_why(self) -> None:
        self._start()
        _tap(self.guest.flow, BACK_KEY)
        _tap(self.guest.flow, pygame.K_DOWN)  # Sair da sala
        _tap(self.guest.flow, pygame.K_RETURN)
        self.assertIs(self.guest.flow.current, ScreenId.CHOOSE_MODE)
        self.assertTrue(self.guest.net.ports[0].closed)
        self._frames(1)
        self.assertIs(self.host.flow.current, ScreenId.LOBBY)
        self.assertIs(self.host.session.ended, LobbyEvent.OTHER_LEFT)

    def test_a_network_silent_for_three_seconds_ends_the_match_on_both_pcs_as_a_fall(self) -> None:
        self._start()
        self.lan_up = False
        self._frames(PEER_SILENCE_NS // TICK_NS)
        self.assertEqual(self._screens(), [ScreenId.ROOM_MATCH, ScreenId.ROOM_MATCH])  # not yet 3 s
        self._frames(2)  # the host falls first, as the guest still had a frame's states to read
        self.assertEqual(self._screens(), [ScreenId.LOBBY, ScreenId.LOBBY])
        self.assertEqual([self.host.session.ended, self.guest.session.ended], [LobbyEvent.CONNECTION_LOST] * 2)


class RoomMatchToTheEndTest(_TwoPcsInARoom):
    """A room match that the host's seat wins on its first tick."""

    def _make_room(self) -> RoomFactory:
        return won_in_room

    def _to_the_end(self) -> None:
        self._start()
        self._frames(END_TO_GUEST_FRAMES)
        self._frames(1, END_INPUT_DELAY_NS)  # the moment the end ignores keys goes by

    def test_the_end_reaches_both_pcs(self) -> None:
        self._start()
        self._frames(1 + EVENT_DELAY_FRAMES)  # the host's tick, then the frame its flow hears the end
        self.assertEqual(self._screens(), [ScreenId.ROOM_MATCH_OVER, ScreenId.ROOM_MATCH])  # the state is on its way
        self._frames(END_TO_GUEST_FRAMES - 1 - EVENT_DELAY_FRAMES)
        self.assertEqual(self._screens(), [ScreenId.ROOM_MATCH_OVER, ScreenId.ROOM_MATCH_OVER])

    def test_two_yeses_on_the_end_start_the_rematch_on_both_pcs(self) -> None:
        self._to_the_end()
        old = self.host.match()
        _tap(self.guest.flow, pygame.K_RETURN)  # Revanche
        self._frames(1)
        self.assertEqual(self._screens(), [ScreenId.ROOM_MATCH_OVER, ScreenId.ROOM_MATCH_OVER])  # one yes waits
        _tap(self.host.flow, pygame.K_RETURN)
        self._frames(1)
        self.assertEqual(self._screens(), [ScreenId.ROOM_MATCH, ScreenId.ROOM_MATCH])
        self.assertIsNot(self.host.match(), old)
        self.assertNotEqual(self.host.match_number(), FIRST_NUMBER)
        self.assertEqual(self.guest.match_number(), self.host.match_number())

    def test_leaving_from_the_end_tells_the_other_pc_which_waits_on_the_lobby(self) -> None:
        self._to_the_end()
        _tap(self.host.flow, pygame.K_DOWN)  # Sair da sala
        _tap(self.host.flow, pygame.K_RETURN)
        self.assertIs(self.host.flow.current, ScreenId.CHOOSE_MODE)
        self._frames(1)
        self.assertIs(self.guest.flow.current, ScreenId.LOBBY)
        self.assertIs(self.guest.session.ended, LobbyEvent.OTHER_LEFT)


class MinigameChoiceTest(unittest.TestCase):
    def setUp(self) -> None:
        self.choice: MinigameChoice = MinigameChoice(AGAINST_AI, NETWORKED)

    def test_the_petanque_has_three_levels_and_the_others_one_option(self) -> None:
        labels = {minigame: [option.label for option in self.choice.options(minigame)] for minigame in AGAINST_AI}
        self.assertEqual(
            labels[MinigameId.PETANQUE], ["Contra a IA: fácil", "Contra a IA: médio", "Contra a IA: difícil"]
        )
        self.assertEqual(labels[MinigameId.HOCKEY], [AGAINST_AI_LABEL])
        self.assertEqual(labels[MinigameId.PAINT], [AGAINST_AI_LABEL])

    def test_the_petanque_levels_that_show_the_hard_search_are_the_same_levels(self) -> None:
        showing = [option.label for option in petanque_levels(MctsTargets())]
        self.assertEqual(showing, [option.label for option in AGAINST_AI[MinigameId.PETANQUE]])

    def test_picking_a_minigame_goes_back_to_its_first_level(self) -> None:
        self.choice.choose(MinigameId.PETANQUE)
        self.choice.choose_level(1)
        self.choice.choose(MinigameId.PETANQUE)
        self.assertEqual(self.choice.level, 0)

    def test_a_level_the_minigame_does_not_have_is_refused(self) -> None:
        for level in (-1, 1):  # the hockey has one option
            with self.subTest(level=level), self.assertRaises(ValueError):
                self.choice.choose_level(level)

    def test_a_minigame_with_no_option_against_the_ai_is_refused(self) -> None:
        with self.assertRaises(ValueError):
            MinigameChoice({MinigameId.HOCKEY: ()}, NETWORKED)


class PetanqueSearchTargetsTest(unittest.TestCase):
    def test_the_hard_level_writes_its_search_into_the_targets_it_is_given(self) -> None:
        targets = MctsTargets()
        make = petanque_levels(targets)[-1].make
        self.assertIsInstance(make, partial)
        planner = cast(partial[Any], make).keywords["planner"]()  # what the hard match's AI plans with
        for _ in planner.plan(PetanqueSimulation().initial_state()):
            pass
        self.assertTrue(targets.points)
        self.assertNotEqual(targets.chosen, NO_CHOICE)

    def test_each_match_starts_with_no_search_to_show(self) -> None:
        targets = MctsTargets()
        targets.points.append((300.0, 200.0))
        targets.visits.append(4)
        targets.chosen = 0
        seen: list[tuple[list[tuple[float, float]], list[int], int]] = []

        def make(number: int) -> int:
            seen.append((list(targets.points), list(targets.visits), targets.chosen))
            return number

        self.assertEqual(clearing_targets(targets, make)(7), 7)
        self.assertEqual(seen, [([], [], NO_CHOICE)])


class PaintCodesTest(unittest.TestCase):
    """The main menu's codes, put together as `run` does (#40): each one a palette of the Pinta."""

    def setUp(self) -> None:
        keyboard = KeyboardController()
        renderer = _renderers()
        events = EventQueue().events
        choice = MinigameChoice(AGAINST_AI, NETWORKED)
        net = FakeRoomNetwork()
        session = RoomSession(MinigameId.HOCKEY, MatchNumbers(FIRST_NUMBER), net.open_port, net.connect)
        self.paint: PaintRenderer = PaintRenderer()
        self.flow: Flow[Screen] = build_flow(
            PlayingScreen(keyboard, choice.against_ai, renderer, Hud(), events),
            RoomMatchScreen(session, keyboard, hockey_in_room, renderer, events),
            lambda: RoomAnnouncer(MinigameId.HOCKEY, FakeSocket(), (LOCAL_IP,)),
            lambda: RoomFinder(FakeSocket(), (LOCAL_IP,)),
            net.listen, session, events, choice, paint_codes(self.paint),
        )

    def _type(self, word: str) -> None:
        for letter in word:
            _tap(self.flow, getattr(pygame, f"K_{letter}"))

    def test_there_is_one_code_per_palette_and_two_share_a_prefix(self) -> None:
        codes = paint_codes(self.paint)
        self.assertEqual(set(codes), set(PALETTES))
        self.assertTrue(any(a != b and a[:2] == b[:2] for a in codes for b in codes))

    def test_no_code_has_a_letter_that_moves_the_menu(self) -> None:
        menu_letters = {key_symbol(key) for key in UP_KEYS | DOWN_KEYS | CONFIRM_KEYS} - {OTHER_KEY}
        for code in PALETTES:
            with self.subTest(code=code):
                self.assertFalse(menu_letters & set(code))

    def test_a_code_typed_on_the_main_menu_changes_the_pintas_palette_and_nothing_else(self) -> None:
        self.assertEqual(self.paint.palette, DEFAULT_PALETTE)
        self._type("cobre")
        self.assertEqual(self.paint.palette, PALETTES["cobre"])
        self.assertIs(self.flow.current, ScreenId.MAIN_MENU)
        self._type("coral")
        self.assertEqual(self.paint.palette, PALETTES["coral"])

    def test_a_code_typed_on_another_screen_does_nothing(self) -> None:
        _tap(self.flow, pygame.K_RETURN)  # Jogar: the minigame menu
        self._type("ciano")
        self.assertEqual(self.paint.palette, DEFAULT_PALETTE)


class SwitchDebugTest(unittest.TestCase):
    def test_f3_switches_the_debug_drawing_as_it_goes_down(self) -> None:
        renderer = HockeyRenderer()
        self.assertFalse(renderer.debug)
        self.assertTrue(switch_debug(_key(pygame.KEYDOWN, DEBUG_KEY), renderer))
        self.assertTrue(renderer.debug)
        self.assertTrue(switch_debug(_key(pygame.KEYUP, DEBUG_KEY), renderer))  # taken, so it never reaches the flow
        self.assertTrue(renderer.debug)  # but going up switches nothing
        switch_debug(_key(pygame.KEYDOWN, DEBUG_KEY), renderer)
        self.assertFalse(renderer.debug)

    def test_every_other_event_goes_on_to_the_flow(self) -> None:
        renderer = HockeyRenderer()
        events = {
            "enter": _key(pygame.KEYDOWN, pygame.K_RETURN),
            "esc going up": _key(pygame.KEYUP, BACK_KEY),
            "window closed": WINDOW_CLOSED,
            "focus lost": FOCUS_LOST,
        }
        for name, event in events.items():
            with self.subTest(name):
                self.assertFalse(switch_debug(event, renderer))
        self.assertFalse(renderer.debug)


class SubscribeSoundsTest(unittest.TestCase):
    def setUp(self) -> None:
        self.queue: EventQueue = EventQueue()
        self.audio: RecordingAudio = RecordingAudio()
        services.provide_audio(self.audio)  # the game's locator, as the handlers ask that one
        self.addCleanup(services.provide_audio, None)  # the null service back, for the tests after
        subscribe_sounds(self.queue.events)

    def test_a_goal_plays_the_goal_sound(self) -> None:
        self.queue.events.publish(pygame.event.Event(GOAL_SCORED, seat=1, score=(0, 1), tick=SOUND_TICK))
        self.assertEqual(self.audio.played, [])  # published, still waiting in the queue
        self.queue.deliver()
        self.assertEqual(self.audio.played, [Sound.GOAL])

    def test_the_winning_goal_plays_before_the_end(self) -> None:
        self.queue.events.publish(pygame.event.Event(GOAL_SCORED, seat=0, score=(5, 3), tick=SOUND_TICK))
        self.queue.events.publish(
            pygame.event.Event(MATCH_OVER, outcome=Outcome.SEAT_0_WON, score=(5, 3), tick=SOUND_TICK)
        )
        self.queue.deliver()
        self.assertEqual(self.audio.played, [Sound.GOAL, Sound.MATCH_OVER])

    def test_the_provider_is_asked_for_as_each_sound_plays(self) -> None:
        later = RecordingAudio()
        services.provide_audio(later)  # after the handlers subscribed, as a sound option would
        self.queue.events.publish(pygame.event.Event(GOAL_SCORED, seat=0, score=(1, 0), tick=SOUND_TICK))
        self.queue.deliver()
        self.assertEqual(self.audio.played, [])
        self.assertEqual(later.played, [Sound.GOAL])

    def test_subscribing_the_sounds_twice_raises(self) -> None:
        with self.assertRaises(ValueError):  # each sound would play twice (P7 p.25)
            subscribe_sounds(self.queue.events)


BROKEN_SOUND: bytes = b"not a sound file"  # 12 bytes or more: SDL keeps a shorter file open after refusing it


class StartAudioTest(unittest.TestCase):
    def test_with_a_mixer_open_the_real_provider_starts(self) -> None:
        self.enterContext(mock.patch.dict(os.environ, {"SDL_AUDIODRIVER": "dummy"}))
        ask_for_mixer()
        pygame.mixer.init()
        self.addCleanup(pygame.mixer.quit)
        self.assertIsInstance(start_audio(), MixerAudio)

    def test_with_no_mixer_the_game_stays_silent_instead_of_stopping(self) -> None:
        pygame.mixer.quit()  # as on a PC with no sound card: pygame.init could not open it
        self.assertIsNone(start_audio())

    def _start_with(self, change: Callable[[Path], object]) -> tuple[Audio | None, str]:
        """What `start_audio` gives with a copy of the sounds that `change` spoils, and what it wrote
        to the terminal. The game's own files stay as they are."""
        self.enterContext(mock.patch.dict(os.environ, {"SDL_AUDIODRIVER": "dummy"}))
        pygame.mixer.init()
        self.addCleanup(pygame.mixer.quit)
        folder = Path(self.enterContext(tempfile.TemporaryDirectory()))
        for sound in SOUNDS_DIR.glob("*.wav"):
            shutil.copy(sound, folder)
        change(folder / sound_file(Sound.GOAL))
        terminal = io.StringIO()
        with contextlib.redirect_stderr(terminal):
            audio = start_audio(folder)
        return audio, terminal.getvalue()

    def test_a_missing_sound_file_leaves_the_game_silent_with_a_warning(self) -> None:
        audio, warning = self._start_with(Path.unlink)
        self.assertIsNone(audio)
        self.assertIn(SOUNDS_NOT_LOADED, warning)
        self.assertIn(sound_file(Sound.GOAL), warning)

    def test_a_broken_sound_file_leaves_the_game_silent_with_a_warning(self) -> None:
        audio, warning = self._start_with(lambda path: path.write_bytes(BROKEN_SOUND))
        self.assertIsNone(audio)
        self.assertIn(SOUNDS_NOT_LOADED, warning)


class StartImagesTest(unittest.TestCase):
    """A missing or broken PNG leaves the game drawing by code, as before the images, with a warning
    in the terminal, instead of stopping it (ADR 0060). Each test works on a copy of the pictures in
    a folder of its own, and the game's stay as they are."""

    def setUp(self) -> None:
        self.enterContext(mock.patch.dict(os.environ, {"SDL_VIDEODRIVER": "dummy"}))
        pygame.display.init()
        self.addCleanup(pygame.display.quit)
        pygame.display.set_mode(WINDOW_SIZE)  # convert needs the window's pixel format
        self.folder = Path(self.enterContext(tempfile.TemporaryDirectory()))
        for picture in IMAGES_DIR.glob("*.png"):
            shutil.copy(picture, self.folder)

    def _start(self) -> tuple[Images | None, str]:
        """What `start_images` gives with the copy, and what it wrote to the terminal."""
        terminal = io.StringIO()
        with contextlib.redirect_stderr(terminal):
            images = start_images(self.folder)
        return images, terminal.getvalue()

    def test_with_every_picture_the_real_provider_starts_in_silence(self) -> None:
        images, terminal = self._start()
        self.assertIsInstance(images, LoadedImages)
        self.assertEqual(terminal, "")

    def test_with_a_picture_missing_the_game_draws_without_them_and_says_which(self) -> None:
        (self.folder / SPARK_SHEET_FILE).unlink()
        images, terminal = self._start()
        self.assertIsNone(images)
        self.assertIn(SPARK_SHEET_FILE, terminal)
        self.assertIn("tools.make_images", terminal)

    def test_with_a_broken_picture_the_game_draws_without_them(self) -> None:
        (self.folder / SPARK_SHEET_FILE).write_bytes(b"not a png")
        images, terminal = self._start()
        self.assertIsNone(images)
        self.assertIn("tools.make_images", terminal)


class _AtTheWindow(Exception):
    """Stops `run` where it opens the window, before any frame."""


class RunAudioTest(unittest.TestCase):
    def test_the_game_gets_the_real_sound_before_the_window_and_the_null_one_back_at_the_end(self) -> None:
        heard: list[type[Audio]] = []

        def open_window(_size: tuple[int, int], vsync: int = 0) -> pygame.Surface:
            heard.append(type(services.get_audio()))
            raise _AtTheWindow

        self.enterContext(mock.patch.dict(os.environ, {"SDL_AUDIODRIVER": "dummy", "SDL_VIDEODRIVER": "dummy"}))
        self.enterContext(mock.patch("pygame.display.set_mode", open_window))
        self.enterContext(mock.patch("pygame.quit"))  # the tests after this one keep their pygame
        self.addCleanup(pygame.mixer.quit)
        self.addCleanup(services.provide_audio, None)
        with self.assertRaises(_AtTheWindow):
            run()
        self.assertEqual(heard, [MixerAudio])
        self.assertIsInstance(services.get_audio(), NullAudio)


FASTEST_SCREEN_HZ: int = 360  # the fastest refresh rate of common laptop and desktop screens
RUN_CAP: int = 77  # a cap no constant of the game has, to see that `run` uses the one it was given


class OpenWindowTest(unittest.TestCase):
    """The window and its pace (ADR 0059), on SDL's dummy driver: no screen, no graphics card."""

    def setUp(self) -> None:
        self.enterContext(mock.patch.dict(os.environ, {"SDL_VIDEODRIVER": "dummy"}))
        pygame.display.init()
        self.addCleanup(pygame.display.quit)

    def test_with_no_fast_renderer_the_window_opens_without_vsync_and_capped(self) -> None:
        """The dummy driver accepts the vsync and only warns: nothing would wait, and the loop would
        draw as fast as the PC goes."""
        with warnings.catch_warnings(record=True) as heard:
            warnings.simplefilter("always")  # every warning that comes out is recorded, none raised
            window, cap = open_window()
        self.assertEqual(heard, [])
        self.assertEqual(window.get_size(), WINDOW_SIZE)
        self.assertFalse(pygame.display.is_vsync())
        self.assertEqual(cap, MAX_FPS)

    def test_a_driver_that_refuses_the_vsync_gets_the_window_without_it(self) -> None:
        real_set_mode = pygame.display.set_mode

        def refuse_vsync(size: tuple[int, int], vsync: int = 0) -> pygame.Surface:
            if vsync:
                raise pygame.error("vsync not available")  # what pygame-ce raises (its docs)
            return real_set_mode(size)

        self.enterContext(mock.patch("pygame.display.set_mode", refuse_vsync))
        window, cap = open_window()
        self.assertEqual(window.get_size(), WINDOW_SIZE)
        self.assertEqual(cap, MAX_FPS)

    def test_with_vsync_the_screen_sets_the_pace_and_the_cap_only_guards(self) -> None:
        set_mode = self.enterContext(mock.patch("pygame.display.set_mode", return_value=pygame.Surface(WINDOW_SIZE)))
        _window, cap = open_window()
        set_mode.assert_called_once_with(WINDOW_SIZE, vsync=1)
        self.assertEqual(cap, VSYNC_GUARD_FPS)

    def test_the_guard_never_adds_a_wait_on_a_fast_screen(self) -> None:
        """`Clock.tick` waits only when a frame was shorter than 1/cap. With the guard above the
        fastest screens, a frame paced by the vsync is always longer, and the two waits never meet
        (pygame-ce's docs warn that together they skip frames)."""
        self.assertGreater(VSYNC_GUARD_FPS, FASTEST_SCREEN_HZ)

    def test_run_caps_the_frames_with_the_cap_that_came_with_the_window(self) -> None:
        self.enterContext(mock.patch.dict(os.environ, {"SDL_AUDIODRIVER": "dummy"}))
        window = pygame.display.set_mode(WINDOW_SIZE)
        self.enterContext(mock.patch("party.app.open_window", return_value=(window, RUN_CAP)))
        clock = self.enterContext(mock.patch("pygame.time.Clock")).return_value
        self.enterContext(mock.patch("pygame.quit"))  # the tests after this one keep their pygame
        self.addCleanup(pygame.mixer.quit)
        self.addCleanup(services.provide_audio, None)
        run(max_seconds=0)  # one frame
        clock.tick.assert_called_once_with(RUN_CAP)


class RunImagesTest(unittest.TestCase):
    def test_the_game_gets_the_pictures_after_the_window_opens_and_the_null_service_back_at_the_end(self) -> None:
        seen: list[type[Images]] = []
        self.enterContext(mock.patch.dict(os.environ, {"SDL_AUDIODRIVER": "dummy", "SDL_VIDEODRIVER": "dummy"}))
        pygame.display.init()
        self.addCleanup(pygame.display.quit)  # no window left for the tests after
        window = pygame.display.set_mode(WINDOW_SIZE)

        def open_window() -> tuple[pygame.Surface, int]:
            seen.append(type(services.get_images()))
            return window, RUN_CAP

        self.enterContext(mock.patch("party.app.open_window", open_window))
        self.enterContext(mock.patch("pygame.display.flip", lambda: seen.append(type(services.get_images()))))
        self.enterContext(mock.patch("pygame.quit"))  # the tests after this one keep their pygame
        self.addCleanup(pygame.mixer.quit)
        self.addCleanup(services.provide_audio, None)
        self.addCleanup(services.provide_images, None)
        run(max_seconds=0)  # one frame
        self.assertEqual(seen, [NullImages, LoadedImages])
        self.assertIsInstance(services.get_images(), NullImages)


if __name__ == "__main__":
    unittest.main()
