"""What changes from one minigame to another: how each match is made, against the AI and between
two PCs; the minigame and the option against the AI the player picked; and the drawing and the
sounds of each minigame, picked by the id each state carries."""

import random
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from functools import partial
from typing import Any, Protocol

import pygame

from party.core.controller import Controller
from party.core.keyboard import KeyboardController
from party.core.loop import FixedStep, GameLoop, Simulation
from party.core.state import MinigameId, State
from party.minigames.hockey.ai import HockeyAI
from party.minigames.hockey.simulation import HockeySimulation
from party.minigames.hockey.state import HockeyState
from party.minigames.paint.arena import MAX_SEED, OPEN_SEED
from party.minigames.paint.ai import AIPaths, PaintAI
from party.minigames.paint.codec import PaintCodec
from party.minigames.paint.renderer import PALETTES, PaintRenderer
from party.minigames.paint.simulation import PaintSimulation
from party.minigames.paint.state import PaintState
from party.minigames.petanque.ai import PetanqueAI, ThrowPlanner
from party.minigames.petanque.mcts import MctsPlanner, MctsTargets
from party.minigames.petanque.net import NET_INVERSE
from party.minigames.petanque.room import ThrowSender
from party.minigames.petanque.search import EASY_DEPTH, MEDIUM_DEPTH, MinimaxPlanner
from party.minigames.petanque.simulation import PetanqueSimulation
from party.minigames.petanque.state import PetanqueState
from party.net.lobby import GuestLobby, HostLobby
from party.net.remote_match import GUEST_SEAT, GuestMatch, HostMatch
from party.net.remote_state import StateCodec
from party.net.session import RoomSession
from party.screens.match import MatchRenderer, MatchSounds
from party.screens.room_match import RoomMatch


def hockey_against_ai(keyboard: KeyboardController) -> GameLoop[HockeyState]:
    """The M1 match: this PC's keyboard plays the left paddle (seat 0), the AI the right (seat 1)."""
    return GameLoop(HockeySimulation(), (keyboard, HockeyAI(seat=1)), FixedStep())


def paint_against_ai(keyboard: KeyboardController, paths: AIPaths | None = None) -> GameLoop[PaintState]:
    """The Pinta against the AI: this PC's keyboard plays the left seat, the AI the right one, in an
    arena from a seed drawn at random, never the open one (ADR 0046). The AI writes the path it
    plans into `paths`, for the debug view (ADR 0047)."""
    seed = random.randint(OPEN_SEED + 1, MAX_SEED)
    return GameLoop(PaintSimulation(seed), (keyboard, PaintAI(1, paths)), FixedStep())


def petanque_against_ai(keyboard: KeyboardController, planner: Callable[[], ThrowPlanner]) -> GameLoop[PetanqueState]:
    """The petanque against the AI: this PC's keyboard plays the left seat, which throws first, and
    the AI the right one, with the planner `planner` makes: MINIMAX (ADR 0050) or MCTS (ADR 0051),
    each aiming with the neural network (ADR 0052). The keyboard's seat may undo its last throw
    with U (ADR 0053)."""
    return GameLoop(PetanqueSimulation(undo_seat=0), (keyboard, PetanqueAI(1, planner())), FixedStep())


MatchMaker = Callable[[KeyboardController], GameLoop[Any]]  # makes a match against the AI


@dataclass(frozen=True, slots=True)
class AIOption:
    """One way to play a minigame against the AI, an option of the mode menu: its words, and what
    makes its match. A minigame with AI levels has one option for each."""

    label: str
    make: MatchMaker


AGAINST_AI_LABEL: str = "Contra a IA"
EASY_PLANNER: Callable[[], ThrowPlanner] = partial(MinimaxPlanner, EASY_DEPTH, inverse=NET_INVERSE)
MEDIUM_PLANNER: Callable[[], ThrowPlanner] = partial(MinimaxPlanner, MEDIUM_DEPTH, inverse=NET_INVERSE)
HARD_PLANNER: partial[MctsPlanner] = partial(MctsPlanner, inverse=NET_INVERSE)  # a partial: the debug view adds its targets


def petanque_levels(targets: MctsTargets | None = None) -> tuple[AIOption, ...]:
    """The petanque's levels in the mode menu, the easiest first. The hard AI writes its last search
    into `targets`, for the debug view."""
    hard: Callable[[], ThrowPlanner] = partial(HARD_PLANNER, targets=targets)
    return (
        AIOption(f"{AGAINST_AI_LABEL}: fácil", partial(petanque_against_ai, planner=EASY_PLANNER)),
        AIOption(f"{AGAINST_AI_LABEL}: médio", partial(petanque_against_ai, planner=MEDIUM_PLANNER)),
        AIOption(f"{AGAINST_AI_LABEL}: difícil", partial(petanque_against_ai, planner=hard)),
    )


# In the menu's order. Each minigame's first option is the one the smoke test plays (SMOKE_RUNS).
AGAINST_AI: dict[MinigameId, tuple[AIOption, ...]] = {
    MinigameId.HOCKEY: (AIOption(AGAINST_AI_LABEL, hockey_against_ai),),
    MinigameId.PAINT: (AIOption(AGAINST_AI_LABEL, paint_against_ai),),
    MinigameId.PETANQUE: petanque_levels(),
}
NETWORKED: frozenset[MinigameId] = frozenset({MinigameId.HOCKEY, MinigameId.PAINT, MinigameId.PETANQUE})


def clearing_targets[**P, M](targets: MctsTargets, make: Callable[P, M]) -> Callable[P, M]:
    """`make`, which first empties `targets`: every match starts with no search in the debug view,
    whatever its level or room, and a rematch shows none before the hard AI's first search."""
    def make_clear(*args: P.args, **kwargs: P.kwargs) -> M:
        targets.clear()
        return make(*args, **kwargs)
    return make_clear


class MinigameChoice:
    """The minigame picked on the menu, and its option against the AI, which the mode menu and the
    match against the AI read. It lives outside the flow's states, like the match of the playing
    screen: a DFA remembers only its state (P5 p.7), and the minigame is a choice of the player,
    not a state of the flow."""

    __slots__ = ("_against_ai", "_networked", "_chosen", "_level")

    def __init__(
        self, against_ai: Mapping[MinigameId, Sequence[AIOption]], networked: frozenset[MinigameId]
    ) -> None:
        if not against_ai:
            raise ValueError("there must be a minigame to choose")
        if not all(against_ai.values()):
            raise ValueError("every minigame needs an option against the AI")
        self._against_ai: dict[MinigameId, tuple[AIOption, ...]] = {
            minigame: tuple(options) for minigame, options in against_ai.items()
        }
        self._networked: frozenset[MinigameId] = networked
        self._chosen: MinigameId = next(iter(self._against_ai))
        self._level: int = 0  # the chosen minigame's option against the AI

    @property
    def minigames(self) -> tuple[MinigameId, ...]:
        """The minigames, in the order the menu shows them."""
        return tuple(self._against_ai)

    @property
    def chosen(self) -> MinigameId:
        return self._chosen

    @property
    def networked(self) -> bool:
        """Whether the chosen minigame can be played in a room yet."""
        return self._chosen in self._networked

    @property
    def level(self) -> int:
        """The chosen option against the AI, an index into `options`."""
        return self._level

    def options(self, minigame: MinigameId) -> tuple[AIOption, ...]:
        """`minigame`'s options against the AI, in the menu's order."""
        return self._against_ai[minigame]

    def choose(self, minigame: MinigameId) -> None:
        """Pick `minigame`, with its first option against the AI until another is picked."""
        if minigame not in self._against_ai:
            raise ValueError(f"no minigame {minigame!r} to choose")
        self._chosen = minigame
        self._level = 0

    def choose_level(self, level: int) -> None:
        if not 0 <= level < len(self._against_ai[self._chosen]):
            raise ValueError(f"no option {level} against the AI for {self._chosen!r}")
        self._level = level

    def against_ai(self, keyboard: KeyboardController) -> GameLoop[Any]:
        """A new match of the chosen minigame against the AI, with the chosen option: a rematch
        keeps it."""
        return self._against_ai[self._chosen][self._level].make(keyboard)


class Debuggable(Protocol):
    """Whatever F3 switches: a drawing with a debug view."""

    debug: bool


class DebugRenderer[S](MatchRenderer[S], Debuggable, Protocol):
    """A minigame's renderer: it draws a frame and has a debug view."""


class MinigameRenderers:
    """Draws each state with its own minigame's renderer, picked by the id the state carries
    (`MINIGAME`), so a match screen holds one renderer whatever the minigame. F3 switches the
    debug view of all of them at once: it stays on from one minigame to the next."""

    __slots__ = ("_renderers", "_debug")

    def __init__(self, renderers: Mapping[MinigameId, DebugRenderer[Any]]) -> None:
        self._renderers: dict[MinigameId, DebugRenderer[Any]] = dict(renderers)
        self._debug: bool = False

    @property
    def debug(self) -> bool:
        return self._debug

    @debug.setter
    def debug(self, on: bool) -> None:
        self._debug = on
        for renderer in self._renderers.values():
            renderer.debug = on

    def draw(self, surface: pygame.Surface, previous: State[Any], current: State[Any], alpha: float) -> None:
        self._renderers[current.MINIGAME].draw(surface, previous, current, alpha)


class MinigameSounds:
    """Plays each match with its own minigame's sounds, picked by the id the states carry
    (`MINIGAME`), as MinigameRenderers draws it, so a match screen holds one whatever the minigame.
    A minigame with none of its own (ADR 0062) plays only what sounds from the game events (ADR
    0056): the petanque, the goal (a round's points) and the end; the Pinta, only the end."""

    __slots__ = ("_sounds",)

    def __init__(self, sounds: Mapping[MinigameId, MatchSounds[Any]]) -> None:
        self._sounds: dict[MinigameId, MatchSounds[Any]] = dict(sounds)

    def start(self, first: State[Any]) -> None:
        sounds = self._sounds.get(first.MINIGAME)
        if sounds is not None:
            sounds.start(first)

    def hear(self, states: Sequence[State[Any]]) -> None:
        if not states:  # a frame that ran no tick
            return
        sounds = self._sounds.get(states[0].MINIGAME)
        if sounds is not None:
            sounds.hear(states)


def match_in_room[S: State[Any]](
    make_simulation: Callable[[], Simulation[S]], session: RoomSession, number: int, keyboard: Controller[S],
    make_codec: Callable[[], StateCodec[S]] | None = None,
) -> RoomMatch[S]:
    """A room's match, number `number` (ADR 0031): the host runs the minigame, with its keyboard on
    seat 0; the guest runs none, sends its keyboard's commands and draws the host's states, from the
    tick-0 state, the same on both PCs. `make_simulation` makes the minigame, so a test can give one
    that ends at once. `make_codec` makes the codec of this side, if the states do not go whole
    (ADR 0048)."""
    port = session.port
    if port is None:
        raise RuntimeError("no room: a match starts only in one")
    simulation = make_simulation()
    codec = None if make_codec is None else make_codec()
    if session.hosting:
        return HostMatch(simulation, keyboard, port, number, codec)
    return GuestMatch(keyboard, simulation.initial_state(), port, number, codec)


def hockey_in_room(session: RoomSession, number: int, keyboard: KeyboardController) -> RoomMatch[HockeyState]:
    """The M2 match: the hockey between two PCs, this one's keyboard on its side."""
    return match_in_room(HockeySimulation, session, number, keyboard)


def paint_in_room(session: RoomSession, number: int, keyboard: KeyboardController) -> RoomMatch[PaintState]:
    """The Pinta between two PCs, in the arena of the seed the host drew and sent in the lobby's
    Start, the same on both (ADR 0046). Only the cells that changed travel (PaintCodec, ADR 0048)."""
    lobby = session.lobby
    if lobby is None or lobby.match_seed is None:
        raise RuntimeError("no match started: its seed comes in the lobby's Start")
    return match_in_room(partial(PaintSimulation, lobby.match_seed), session, number, keyboard, PaintCodec)


def petanque_in_room(session: RoomSession, number: int, keyboard: KeyboardController) -> RoomMatch[PetanqueState]:
    """The petanque between two PCs (ADR 0054). The state goes by UDP, whole, as the hockey's; the
    guest's turning and charging too, so the host shows them. But the guest's throw goes by TCP,
    with the aim and the charge the guest saw: on the guest, its keyboard is wrapped in a
    `ThrowSender`, which sends it through the lobby; on the host, the simulation takes the guest's
    throws from the lobby's inbox and not from its Release. No undo: the two would have to agree."""
    lobby = session.lobby
    if isinstance(lobby, HostLobby):
        simulation = partial(PetanqueSimulation, remote_seat=GUEST_SEAT, throws=lobby.throws)
        return match_in_room(simulation, session, number, keyboard)
    if isinstance(lobby, GuestLobby):
        return match_in_room(PetanqueSimulation, session, number, ThrowSender(keyboard, lobby.throw, GUEST_SEAT))
    raise RuntimeError("no room: a match starts only in one")


RoomFactory = Callable[[RoomSession, int, KeyboardController], RoomMatch[Any]]
ROOM_MATCHES: dict[MinigameId, RoomFactory] = {  # every minigame in NETWORKED
    MinigameId.HOCKEY: hockey_in_room,
    MinigameId.PAINT: paint_in_room,
    MinigameId.PETANQUE: petanque_in_room,
}


def room_match(session: RoomSession, number: int, keyboard: KeyboardController) -> RoomMatch[Any]:
    """The room's match, of the minigame the room plays: the host chose it on the menu, and the
    guest learnt it from the lobby's Welcome."""
    lobby = session.lobby
    if lobby is None or lobby.minigame is None:
        raise RuntimeError("no room: a match starts only in one")
    return ROOM_MATCHES[lobby.minigame](session, number, keyboard)


def paint_codes(renderer: PaintRenderer) -> dict[str, Callable[[], None]]:
    """The main menu's codes (#40): each is the name of a palette of the Pinta, and typing it makes
    `renderer` draw with that palette, on this PC only and for as long as the game is open. Against
    the AI or in a room, the same renderer draws the Pinta, so the palette holds for both."""
    return {code: partial(renderer.use_palette, palette) for code, palette in PALETTES.items()}
