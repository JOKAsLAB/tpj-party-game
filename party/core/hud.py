"""What every minigame shows over its own drawing: the score and, at the end, who won."""

import time
from collections.abc import Callable
from typing import Any

import pygame

from party.core.minigame import PLAYERS
from party.core.services import services
from party.core.state import WON_BY, Outcome, ScoreKind, State
from party.ui.node import BoxNode, ImageNode, Node
from party.ui.panel import centred, column

Colour = tuple[int, int, int]

SCORE_SIZE: int = 72  # pixels: the default font's height for the score
SCORE_GAP: int = 24  # pixels between the centre line and each player's number
SCORE_TOP: int = 8  # pixels from the top of the screen
SCORE_ALPHA: int = 160  # of 255: the puck shows through the numbers, which stand out 7:1 on the ice
YOU_SIZE: int = 40  # pixels: the default font's height for the word under this PC's number
AVATAR_GAP: int = 16  # pixels between a number and its player's avatar, on the outer side: the pulse fits in it
LEFT_SEAT: int = 0  # the seat whose number sits left of the centre line
LEFT_SIDE: int = 0  # where a number sits: left of the centre line
RIGHT_SIDE: int = 1  # or right of it
SIDES: tuple[int, int] = (LEFT_SIDE, RIGHT_SIDE)
RESULT_SIZE: int = 80  # pixels: the default font's height for the result
RESULT_PADDING: int = 24  # pixels of backdrop around the result's lines
RESULT_LINE_GAP: int = 0  # pixels between the result's two lines: the font's own spacing is enough
TEXT_COLOUR: Colour = (245, 245, 245)
BACKDROP_COLOUR: Colour = (10, 12, 16)  # behind the result, so it reads over anything on the ice
DRAW_TEXT: str = "EMPATE"  # the same words on both PCs: nobody won
WINNER_TEXT: dict[Outcome, str] = {
    Outcome.SEAT_0_WON: "GANHA A ESQUERDA", Outcome.SEAT_1_WON: "GANHA A DIREITA", Outcome.DRAW: DRAW_TEXT,
}
YOU_TEXT: str = "TU"  # in a room, under this PC's player's number
YOU_WON: str = "GANHASTE"
YOU_LOST: str = "PERDESTE"
PULSE_PEAK: float = 1.5  # the scorer's number grows to this many times its size at the goal
PULSE_NS: int = 400_000_000  # and is back to its size after this long
PULSE_STEPS: int = 12  # sizes rendered at each goal; each frame shows the one its moment falls in
PULSE_EASE_POWER: int = 2  # the shrink's curve: 2 slows it down as a square near the end; higher, sooner


def pulse_scale(progress: float) -> float:
    """How big the scorer's number is, `progress` (0 to 1) into the pulse: at its peak at once,
    then back to its size, slower as it gets there, so the end does not jump (ease-out)."""
    return 1 + (PULSE_PEAK - 1) * (1 - progress) ** PULSE_EASE_POWER


def result_text(outcome: Outcome, local_seat: int | None) -> str:
    """The result's first line, once the match is over: against the AI, the winning side; in a
    room, whether this PC's player won, since "left" and "right" make the guest work out which is
    theirs. A draw reads the same everywhere."""
    if local_seat is None or outcome is Outcome.DRAW:
        return WINNER_TEXT[outcome]
    return YOU_WON if outcome is WON_BY[local_seat] else YOU_LOST


def score_text(points: int, kind: ScoreKind) -> str:
    """How a score reads: a share with its percent sign, so "37%" is not taken for 37 goals."""
    return f"{points}%" if kind is ScoreKind.PERCENT else str(points)


def side_of(seat: int) -> int:
    """Where a seat's number sits: on the left side of the centre line or on the right one."""
    return LEFT_SIDE if seat == LEFT_SEAT else RIGHT_SIDE


class Hud:
    """The score, always, and the result once a seat has won, read from the header that every
    state has (ADR 0021). Each number sits on its player's side of the centre line, so the place
    says whose it is without relying on colour, and the numbers are see-through, so the puck shows
    under them. In a room, `local_seat` is this PC's player: "TU" under that number says which one
    is theirs, as nothing else tells the guest that it plays on the right (ADR 0032). Beside each
    number, on the outer side, is its player's avatar, a shape of its own, so not even the
    avatars rely on colour (ADR 0060); the HUD asks the images service for them once, as it is
    made, and with the null service shows none. pygame makes
    a new surface each time it renders text, so the HUD renders only when the score or the outcome
    changes, and the frames in between reuse the surfaces (a cache; not in the slides). The words
    name the seats' sides, and a draw has its own (ADR 0037); a score that is a share reads with
    its percent sign (`score_text`). The score is state, so the HUD reads it from the state;
    a goal is something that happens, so the HUD hears it as an event (`goal`, P7 p.4). `now`
    gives the time in nanoseconds; a test gives a clock it moves by hand.

    What it shows is a branch of the scene graph (P9 p.16). Under the root, a group sits on the
    centre line at the top, with one group per side; each side holds its number, the number's
    pulse, the avatar and, in a room, "TU" under this PC's number. The result hangs from the root, centred.
    Each node is placed relative to its parent: a side relative to the centre line, "TU" relative
    to its side. Only the places that hang on a size are worked out again, when the score, the
    outcome or the screen's size changes; the tree adds the parents' offsets as it draws."""

    __slots__ = (
        "_score_font", "_result_font", "_pulse_font", "_local_seat", "_now", "_score", "_outcome",
        "_root", "_centre", "_sides", "_numbers", "_glows", "_you", "_result", "_placed_for",
        "_pulse", "_pulse_seat", "_pulse_started", "_score_kind", "_avatars",
    )

    def __init__(self, local_seat: int | None = None, now: Callable[[], int] = time.perf_counter_ns) -> None:
        if local_seat is not None and not 0 <= local_seat < len(WON_BY):
            raise ValueError(f"local_seat must be a seat, 0 to {len(WON_BY) - 1}, or None; got {local_seat}")
        pygame.font.init()  # safe to call again; the HUD may be made before pygame.init()
        self._score_font: pygame.font.Font = pygame.font.Font(None, SCORE_SIZE)
        self._result_font: pygame.font.Font = pygame.font.Font(None, RESULT_SIZE)
        self._pulse_font: pygame.font.Font = pygame.font.Font(None, round(SCORE_SIZE * PULSE_PEAK))
        self._now: Callable[[], int] = now
        self._local_seat: int | None = local_seat  # None against the AI
        self._score: tuple[int, int] = (0, 0)  # what the nodes below show
        self._outcome: Outcome = Outcome.PLAYING
        self._score_kind: ScoreKind = ScoreKind.POINTS  # how the numbers read; the state says
        self._root: Node = Node()
        self._centre: Node = self._root.add(Node())  # on the centre line, at the top of the screen
        left_side, right_side = self._centre.add(Node()), self._centre.add(Node((SCORE_GAP, 0)))
        self._sides: tuple[Node, Node] = (left_side, right_side)  # in the order of SIDES
        left, right = self._render_numbers(self._score)
        self._numbers: tuple[ImageNode, ImageNode] = (left_side.add(ImageNode(left)), right_side.add(ImageNode(right)))
        self._glows: tuple[ImageNode, ImageNode] = (left_side.add(ImageNode(left)), right_side.add(ImageNode(right)))
        for glow in self._glows:
            glow.visible = False  # the pulse, which shows in place of its side's number after a goal
        self._avatars: tuple[ImageNode, ...] = self._add_avatars()  # in seat order; none with no pictures
        self._you: ImageNode | None = None  # the word never changes, so it is rendered once
        if local_seat is not None:
            you = pygame.font.Font(None, YOU_SIZE).render(YOU_TEXT, True, TEXT_COLOUR)
            you.set_alpha(SCORE_ALPHA)
            self._you = self._sides[side_of(local_seat)].add(ImageNode(you))  # last, so over the pulse
        self._result: BoxNode | None = None  # hangs from the root once a seat has won
        self._placed_for: tuple[int, int] | None = None  # the screen size the nodes are placed for
        self._pulse: tuple[pygame.Surface, ...] = ()  # the scorer's number at each size of the pulse
        self._pulse_seat: int | None = None  # whose number pulses; None before the first goal
        self._pulse_started: int = 0  # when, in `now`'s nanoseconds

    def goal(self, event: pygame.event.Event) -> None:
        """Handler of GOAL_SCORED (Observer, P4 p.14): the scorer's number grows and shrinks back,
        so the eye goes to the side that scored, by place and size, with no flash and no colour.
        It reads as the plain number does (`score_text`), with the kind the last `draw` read from
        the state: the goal's own frame is drawn before its event comes, on the next frame.
        The sizes are rendered here, once per goal, shrunk from text rendered at the peak so they
        stay sharp, and each frame only picks one: no surface is made per frame."""
        seat: int = event.seat
        peak = self._pulse_font.render(score_text(event.score[seat], self._score_kind), True, TEXT_COLOUR)
        width, height = peak.get_size()
        frames: list[pygame.Surface] = []
        for step in range(PULSE_STEPS):
            shrink = pulse_scale(step / PULSE_STEPS) / PULSE_PEAK
            frame = pygame.transform.smoothscale(peak, (round(width * shrink), round(height * shrink)))
            frame.set_alpha(SCORE_ALPHA)
            frames.append(frame)
        self._pulse, self._pulse_seat, self._pulse_started = tuple(frames), seat, self._now()

    @property
    def numbers(self) -> tuple[ImageNode, ImageNode]:
        """The nodes of the two numbers, left side first."""
        return self._numbers

    @property
    def glows(self) -> tuple[ImageNode, ImageNode]:
        """The nodes of the two pulses, left side first: each hidden unless its number pulses."""
        return self._glows

    @property
    def avatars(self) -> tuple[ImageNode, ...]:
        """The nodes of the avatars, in seat order; none when the images service has no pictures."""
        return self._avatars

    @property
    def you(self) -> ImageNode | None:
        """The node of "TU", in a room; None against the AI."""
        return self._you

    @property
    def result(self) -> BoxNode | None:
        """The node of the result, once a seat has won; None while the match is on."""
        return self._result

    def draw(self, surface: pygame.Surface, state: State[Any]) -> None:
        """Draw over `surface`, which already holds the minigame's frame."""
        kind = state.SCORE_KIND
        if state.score != self._score or state.outcome is not self._outcome or kind is not self._score_kind:
            self._score, self._outcome, self._score_kind = state.score, state.outcome, kind
            for number, image in zip(self._numbers, self._render_numbers(state.score), strict=True):
                number.image = image
            self._show_result(state)
            self._placed_for = None  # the sizes changed, so the places hanging on them too
        size = surface.get_size()
        if size != self._placed_for:
            self._place(size)
            self._placed_for = size
        self._show_pulse()
        self._root.draw(surface)

    def _place(self, size: tuple[int, int]) -> None:
        """Places the nodes whose offsets hang on the screen's size or on the numbers' sizes."""
        width, height = size
        self._centre.offset = (width // 2, SCORE_TOP)
        self._sides[LEFT_SIDE].offset = (-SCORE_GAP - self._numbers[LEFT_SIDE].size[0], 0)  # ends a gap before
        you = self._you
        if you is not None and self._local_seat is not None:  # centred under this PC's number
            number = self._numbers[side_of(self._local_seat)]
            you.offset = (centred(number.size[0], you.size[0]), number.size[1])
        for seat, avatar in enumerate(self._avatars):  # outside its number, centred on its height
            number_width, number_height = self._numbers[side_of(seat)].size
            avatar_width, avatar_height = avatar.size
            x = -AVATAR_GAP - avatar_width if side_of(seat) == LEFT_SIDE else number_width + AVATAR_GAP
            avatar.offset = (x, centred(number_height, avatar_height))
        result = self._result
        if result is not None:
            result.offset = (centred(width, result.size[0]), centred(height, result.size[1]))

    def _show_pulse(self) -> None:
        """Shows the pulse's size of this moment in place of the scorer's number, centred on it,
        and each plain number everywhere else."""
        frame = self._pulse_frame()
        pulsing = None if frame is None or self._pulse_seat is None else side_of(self._pulse_seat)
        for side in SIDES:
            self._numbers[side].visible = side != pulsing
            self._glows[side].visible = side == pulsing
        if frame is not None and pulsing is not None:
            width, height = self._numbers[pulsing].size
            glow = self._glows[pulsing]
            glow.image = frame
            glow.offset = (centred(width, frame.get_width()), centred(height, frame.get_height()))

    def _pulse_frame(self) -> pygame.Surface | None:
        """The scorer's number at this moment of the pulse, or None when no pulse is on."""
        if self._pulse_seat is None:
            return None
        elapsed = self._now() - self._pulse_started
        if not 0 <= elapsed < PULSE_NS:
            return None
        return self._pulse[elapsed * PULSE_STEPS // PULSE_NS]

    def _add_avatars(self) -> tuple[ImageNode, ...]:
        """Hangs each seat's avatar on its side and returns their nodes, in seat order; none when
        the images service has no pictures. Each is the HUD's own copy, see-through as the numbers
        (SCORE_ALPHA), which leaves the service's picture as it was."""
        images = services.get_images()
        marks: list[pygame.Surface] = []
        for seat in range(PLAYERS):
            picture = images.avatar(seat)
            if picture is None:
                return ()
            mark = picture.copy()
            mark.set_alpha(SCORE_ALPHA)
            marks.append(mark)
        return tuple(self._sides[side_of(seat)].add(ImageNode(mark)) for seat, mark in enumerate(marks))

    def _render_numbers(self, score: tuple[int, int]) -> tuple[pygame.Surface, pygame.Surface]:
        left, right = (
            self._score_font.render(score_text(points, self._score_kind), True, TEXT_COLOUR) for points in score
        )
        left.set_alpha(SCORE_ALPHA)
        right.set_alpha(SCORE_ALPHA)
        return left, right

    def _show_result(self, state: State[Any]) -> None:
        """Hangs who won and the final score, one line each, centred on a dark backdrop, from the
        root, in place of any result before; while the match is on, there is none."""
        if self._result is not None:
            self._root.remove(self._result)
            self._result = None
        if state.outcome is Outcome.PLAYING:
            return
        first, second = state.score
        kind = self._score_kind
        texts = (result_text(state.outcome, self._local_seat), f"{score_text(first, kind)}-{score_text(second, kind)}")
        lines = [ImageNode(self._result_font.render(text, True, TEXT_COLOUR)) for text in texts]
        self._result = self._root.add(column(lines, RESULT_LINE_GAP, RESULT_PADDING, BACKDROP_COLOUR))
