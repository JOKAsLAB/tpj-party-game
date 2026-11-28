"""What every minigame shows over its own drawing: the score and, at the end, who won."""

import time
from collections.abc import Callable
from typing import Any

import pygame

from party.core.state import WON_BY, Outcome, State

Colour = tuple[int, int, int]

SCORE_SIZE: int = 72  # pixels: the default font's height for the score
SCORE_GAP: int = 24  # pixels between the centre line and each player's number
SCORE_TOP: int = 8  # pixels from the top of the screen
SCORE_ALPHA: int = 160  # of 255: the puck shows through the numbers, which stand out 7:1 on the ice
YOU_SIZE: int = 40  # pixels: the default font's height for the word under this PC's number
LEFT_SEAT: int = 0  # the seat whose number sits left of the centre line
LEFT_SIDE: int = 0  # where a number sits: left of the centre line
RIGHT_SIDE: int = 1  # or right of it
RESULT_SIZE: int = 80  # pixels: the default font's height for the result
RESULT_PADDING: int = 24  # pixels of backdrop around the result's lines
TEXT_COLOUR: Colour = (245, 245, 245)
BACKDROP_COLOUR: Colour = (10, 12, 16)  # behind the result, so it reads over anything on the ice
WINNER_TEXT: dict[Outcome, str] = {Outcome.SEAT_0_WON: "GANHA A ESQUERDA", Outcome.SEAT_1_WON: "GANHA A DIREITA"}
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
    """The result's first line, once a seat has won: against the AI, the winning side; in a room,
    whether this PC's player won, since "left" and "right" make the guest work out which is theirs."""
    if local_seat is None:
        return WINNER_TEXT[outcome]
    return YOU_WON if outcome is WON_BY[local_seat] else YOU_LOST


def side_of(seat: int) -> int:
    """Where a seat's number sits: on the left side of the centre line or on the right one."""
    return LEFT_SIDE if seat == LEFT_SEAT else RIGHT_SIDE


def _blit_number(surface: pygame.Surface, number: pygame.Surface, x: float, pulse: pygame.Surface | None) -> None:
    """A seat's number at `x`, or, while it pulses, the pulse's size of it centred on that place."""
    if pulse is None:
        surface.blit(number, (x, SCORE_TOP))
    else:
        middle_y = SCORE_TOP + (number.get_height() - pulse.get_height()) / 2
        surface.blit(pulse, (x + (number.get_width() - pulse.get_width()) / 2, middle_y))


class Hud:
    """The score, always, and the result once a seat has won, read from the header that every
    state has (ADR 0021). Each number sits on its player's side of the centre line, so the place
    says whose it is without relying on colour, and the numbers are see-through, so the puck shows
    under them. In a room, `local_seat` is this PC's player: "TU" under that number says which one
    is theirs, as nothing else tells the guest that it plays on the right (ADR 0032). pygame makes
    a new surface each time it renders text, so the HUD renders only when the score or the outcome
    changes, and the frames in between reuse the surfaces (a cache; not in the slides). The words
    name the hockey's sides: a minigame whose seats have none, or the draw that ADR 0021 plans for
    the Pinta, will need words of its own. The score is state, so the HUD reads it from the state;
    a goal is something that happens, so the HUD hears it as an event (`goal`, P7 p.4). `now`
    gives the time in nanoseconds; a test gives a clock it moves by hand."""

    __slots__ = (
        "_score_font", "_result_font", "_pulse_font", "_local_seat", "_now", "_you", "_score", "_outcome",
        "_numbers", "_result", "_pulse", "_pulse_seat", "_pulse_started",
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
        self._you: pygame.Surface | None = None  # the word never changes, so it is rendered once
        if local_seat is not None:
            self._you = pygame.font.Font(None, YOU_SIZE).render(YOU_TEXT, True, TEXT_COLOUR)
            self._you.set_alpha(SCORE_ALPHA)
        self._score: tuple[int, int] = (0, 0)  # what the surfaces below show
        self._outcome: Outcome = Outcome.PLAYING
        self._numbers: tuple[pygame.Surface, pygame.Surface] = self._render_numbers(self._score)
        self._result: pygame.Surface | None = None
        self._pulse: tuple[pygame.Surface, ...] = ()  # the scorer's number at each size of the pulse
        self._pulse_seat: int | None = None  # whose number pulses; None before the first goal
        self._pulse_started: int = 0  # when, in `now`'s nanoseconds

    def goal(self, event: pygame.event.Event) -> None:
        """Handler of GOAL_SCORED (Observer, P4 p.14): the scorer's number grows and shrinks back,
        so the eye goes to the side that scored, by place and size, with no flash and no colour.
        The sizes are rendered here, once per goal, shrunk from text rendered at the peak so they
        stay sharp, and each frame only picks one: no surface is made per frame."""
        seat: int = event.seat
        peak = self._pulse_font.render(str(event.score[seat]), True, TEXT_COLOUR)
        width, height = peak.get_size()
        frames: list[pygame.Surface] = []
        for step in range(PULSE_STEPS):
            shrink = pulse_scale(step / PULSE_STEPS) / PULSE_PEAK
            frame = pygame.transform.smoothscale(peak, (round(width * shrink), round(height * shrink)))
            frame.set_alpha(SCORE_ALPHA)
            frames.append(frame)
        self._pulse, self._pulse_seat, self._pulse_started = tuple(frames), seat, self._now()

    def draw(self, surface: pygame.Surface, state: State[Any]) -> None:
        """Draw over `surface`, which already holds the minigame's frame."""
        if state.score != self._score or state.outcome is not self._outcome:
            self._score, self._outcome = state.score, state.outcome
            self._numbers = self._render_numbers(state.score)
            self._result = None if state.outcome is Outcome.PLAYING else self._render_result(state)
        centre_x = surface.get_width() / 2
        left, right = self._numbers
        left_x, right_x = centre_x - SCORE_GAP - left.get_width(), centre_x + SCORE_GAP
        pulse = self._pulse_frame()
        pulsing = None if pulse is None or self._pulse_seat is None else side_of(self._pulse_seat)
        _blit_number(surface, left, left_x, pulse if pulsing == LEFT_SIDE else None)
        _blit_number(surface, right, right_x, pulse if pulsing == RIGHT_SIDE else None)
        you = self._you
        if you is not None and self._local_seat is not None:  # centred under this PC's number
            number, number_x = left, left_x
            if side_of(self._local_seat) == RIGHT_SIDE:
                number, number_x = right, right_x
            surface.blit(you, (number_x + (number.get_width() - you.get_width()) / 2, SCORE_TOP + number.get_height()))
        result = self._result
        if result is not None:
            top = (surface.get_height() - result.get_height()) / 2
            surface.blit(result, (centre_x - result.get_width() / 2, top))

    def _pulse_frame(self) -> pygame.Surface | None:
        """The scorer's number at this moment of the pulse, or None when no pulse is on."""
        if self._pulse_seat is None:
            return None
        elapsed = self._now() - self._pulse_started
        if not 0 <= elapsed < PULSE_NS:
            return None
        return self._pulse[elapsed * PULSE_STEPS // PULSE_NS]

    def _render_numbers(self, score: tuple[int, int]) -> tuple[pygame.Surface, pygame.Surface]:
        left, right = (self._score_font.render(str(points), True, TEXT_COLOUR) for points in score)
        left.set_alpha(SCORE_ALPHA)
        right.set_alpha(SCORE_ALPHA)
        return left, right

    def _render_result(self, state: State[Any]) -> pygame.Surface:
        """Who won and the final score, one line each, centred on a dark backdrop."""
        first, second = state.score
        texts = (result_text(state.outcome, self._local_seat), f"{first}-{second}")
        lines = [self._result_font.render(text, True, TEXT_COLOUR) for text in texts]
        width = max(line.get_width() for line in lines) + 2 * RESULT_PADDING
        height = sum(line.get_height() for line in lines) + 2 * RESULT_PADDING
        panel = pygame.Surface((width, height))
        panel.fill(BACKDROP_COLOUR)
        top = RESULT_PADDING
        for line in lines:
            panel.blit(line, ((width - line.get_width()) / 2, top))
            top += line.get_height()
        return panel
