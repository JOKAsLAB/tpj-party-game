"""Draws the petanque states with pygame. It reads states and never changes them."""

import math
from collections.abc import Sequence

import pygame

from party.core.interpolation import lerp
from party.core.loop import TICK_RATE
from party.minigames.petanque.mcts import MctsTargets
from party.minigames.petanque.simulation import (
    BALL_RADIUS,
    CIRCLE_RADIUS,
    CIRCLE_X,
    CIRCLE_Y,
    FIELD_WIDTH,
    JACK_RADIUS,
    landing_point,
    score_round,
)
from party.minigames.petanque.state import CHARGE_MAX, MAX_BALLS, BallState, JackState, PetanqueState, Phase
from party.minigames.petanque.stones import STONES, Stone

Colour = tuple[int, int, int]

FIELD_COLOUR: Colour = (112, 90, 64)  # earth
CIRCLE_COLOUR: Colour = (225, 215, 190)
CIRCLE_WIDTH: int = 2
JACK_COLOUR: Colour = (240, 220, 90)
# as in the hockey and the Pinta: each player's colour in everything of theirs
PLAYER_COLOURS: tuple[Colour, Colour] = ((230, 80, 80), (80, 150, 230))
MARKED_SEAT: int = 1  # its balls carry a dot, so the two seats differ by more than colour
DOT_COLOUR: Colour = (20, 30, 60)
DOT_RADIUS: int = 4  # pixels
SHADOW_COLOUR: Colour = (60, 46, 32)
BALL_LIFT: float = 0.5  # pixels up the screen per unit of height, as in the Pinta (ADR 0036)
SQUASH: float = 0.25  # a ball as it lands: this much wider and, its area kept, lower; steel, so no bounce
SQUASH_SECONDS: float = 0.13  # how long a ball takes to be round again
SQUASH_TICKS: int = round(SQUASH_SECONDS * TICK_RATE)  # 8
AIM_LENGTH: float = 60.0  # pixels the aim line goes from the circle's centre
AIM_WIDTH: int = 3
TARGET_RADIUS: int = 12  # the ring where a charged throw would land
TARGET_WIDTH: int = 2
FULL_DOT_RADIUS: int = 4  # pixels: the dot in the target ring once the charge is full, as in the Pinta
FULL_DOT_COLOUR: Colour = (245, 245, 245)  # light: 3:1 or more against the earth and the stones (WCAG)
FULL_DOT_EDGE: int = 1  # pixels of a dark rim round it
FULL_DOT_EDGE_COLOUR: Colour = DOT_COLOUR  # dark: 3:1 or more against the balls and the jack, where light is not
NO_POINTS_TEXT: str = "SEM PONTOS"  # while a round with no points shows its end
NO_POINTS_SIZE: int = 56  # pixels: the default font's height; large text needs 3:1, which the earth and stones give
NO_POINTS_COLOUR: Colour = (245, 245, 245)  # as the HUD's text
NO_POINTS_Y: float = 120.0  # pixels from the top to the words' middle: under the score it did not change, above every jack spot
NO_POINTS_BACKDROP_COLOUR: Colour = (10, 12, 16)  # as the HUD's result: the words read over a ball or the jack too
NO_POINTS_PADDING: int = 12  # pixels of backdrop round the words
SPARE_GAP: float = 20.0  # pixels between the circle and the nearest ball still to throw
SPARE_STEP: float = 2 * BALL_RADIUS + 6.0  # pixels between the centres of two balls still to throw
SPARE_SIDES: tuple[int, int] = (-1, 1)  # each seat's balls still to throw: left of the circle, then right
POINT_RING_COLOUR: Colour = (245, 245, 245)
POINT_RING_WIDTH: int = 2
STONE_COLOUR: Colour = (128, 124, 116)  # grey rock on the earth
STONE_EDGE_COLOUR: Colour = (80, 76, 70)
STONE_EDGE_WIDTH: int = 2
SEARCH_COLOUR: Colour = (90, 255, 140)  # the debug view's MCTS points: green, as the hockey's hitboxes, apart from both seats
SEARCH_EDGE: int = 1  # pixels of a dark rim round each dot and each side of the ring, as the full charge dot's
SEARCH_EDGE_COLOUR: Colour = DOT_COLOUR  # dark: 3:1 or more against the balls and the jack, where the green is not
SEARCH_MIN_RADIUS: float = 3.0  # pixels: where the dots' sizes start; every point drawn was tried, so none is this small
SEARCH_MAX_RADIUS: float = 10.0  # pixels: the point the most rollouts went through
SEARCH_CHOSEN_RADIUS: int = 15  # pixels: the ring round the point played, outside the largest dot and its rim
SEARCH_CHOSEN_WIDTH: int = 2


def squashing(age: float) -> float:
    """How squashed a ball is `age` ticks after it landed: SQUASH as it touches the ground, then
    less and less, fast at first and slower near the end (an ease-out, the square of the time
    left), and round from SQUASH_TICKS on. Before it lands, not at all."""
    if not 0.0 <= age < SQUASH_TICKS:
        return 0.0
    left = 1.0 - age / SQUASH_TICKS
    return SQUASH * left * left


class PetanqueRenderer:
    """Draws between the last two states (the Double Buffer of the game loop, P4 p.23) while the
    balls roll: a frame between two ticks puts the balls and the jack between where those ticks
    have them. Only after a tick of MOVING are the two states' balls the same balls: a throw adds
    one and a new round takes them all, so then they are drawn where the current tick has them.
    A ball's shadow is where it is over the ground, the ball itself higher up the screen the
    higher it flies (ADR 0036). As it lands it squashes, wider and lower, and rounds again in
    SQUASH_TICKS (`squashing`): the renderer sees a landing when the last height it saw that ball
    at was above zero and now is zero, so it sees it even when a frame runs two ticks or the guest
    loses a state: a height is shown by every state, while the LAND bit is in one tick's only. The
    heights it saw are the drawing's, never the state's, as are the ticks each ball landed on, kept
    by slot in `balls`; a slot past the balls in play forgets them, for an undo or a new round took
    its ball. A ball knocked off the field moves the later ones down a slot: one squashing then
    stops early, and none starts, as only the last ball thrown is ever in the air. The seats' balls
    differ by colour and by a dot on MARKED_SEAT's.
    While a seat aims, a line from the circle shows the aim, in its colour, and while it charges a
    ring marks where the throw would land, with a light dot rimmed in dark in its middle once the
    charge is full: the full charge's sound has a sign to see too, as in the Pinta. The balls each
    seat has still to throw wait beside the circle, the left seat's on the left; the thrower's next
    one is in its hand, in the circle, so whose turn it is shows by place and by the dot, not by
    colour alone. When a round is over, a ring round the jack passes through the best ball of the
    seat without the point: the balls inside it are the points. A round with no points says so in
    words under the score instead, as its sound does. The stones are drawn from the same outlines
    the physics tests, under everything else; they never move, so they are not in the state and the
    renderer gets them as the simulation does. In debug, over everything, the hard AI's last
    search from `targets`: a dot at each point it tried, larger the more rollouts went through it,
    and a ring round the one it played (ADR 0047, as the Pinta's path)."""

    __slots__ = (
        "debug", "_stones", "_targets", "_heights", "_landed_at", "_body_box", "_dot_box", "_no_points",
        "_no_points_at", "_no_points_box",
    )

    def __init__(self, stones: Sequence[Stone] = STONES, targets: MctsTargets | None = None) -> None:
        self.debug: bool = False  # debug mode, switched by a key in app.py
        self._targets: MctsTargets | None = targets
        self._heights: list[float] = [0.0] * MAX_BALLS  # each slot's ball's height in the last state drawn
        self._landed_at: list[float] = [-math.inf] * MAX_BALLS  # the tick it landed on; -inf: none to squash
        self._body_box: pygame.Rect = pygame.Rect(0, 0, 0, 0)  # a squashed ball's, reused: none made per frame
        self._dot_box: pygame.Rect = pygame.Rect(0, 0, 0, 0)
        self._stones: tuple[tuple[tuple[float, float], ...], ...] = tuple(
            tuple((stone.x + x, stone.y + y) for x, y in stone.polygon.points) for stone in stones
        )  # each stone's corners where it lies, worked out once
        pygame.font.init()  # safe to call again; the renderer may be made before pygame.init()
        self._no_points: pygame.Surface = pygame.font.Font(None, NO_POINTS_SIZE).render(
            NO_POINTS_TEXT, True, NO_POINTS_COLOUR
        )  # drawn once, then only copied to the screen
        self._no_points_at: pygame.Rect = self._no_points.get_rect(center=(FIELD_WIDTH / 2, NO_POINTS_Y))
        self._no_points_box: pygame.Rect = self._no_points_at.inflate(2 * NO_POINTS_PADDING, 2 * NO_POINTS_PADDING)

    def draw(self, surface: pygame.Surface, previous: PetanqueState, current: PetanqueState, alpha: float) -> None:
        surface.fill(FIELD_COLOUR)
        pygame.draw.circle(surface, CIRCLE_COLOUR, (CIRCLE_X, CIRCLE_Y), CIRCLE_RADIUS, CIRCLE_WIDTH)
        for corners in self._stones:
            pygame.draw.polygon(surface, STONE_COLOUR, corners)
            pygame.draw.polygon(surface, STONE_EDGE_COLOUR, corners, STONE_EDGE_WIDTH)
        aiming = current.phase is Phase.AIMING
        self._draw_spares(surface, current.balls_left, current.thrower if aiming else None)
        rolling = previous.phase is Phase.MOVING
        jack = current.jack
        if jack.in_play:
            self._draw_jack(surface, previous.jack if rolling and previous.jack.in_play else jack, jack, alpha)
        same_balls = rolling and len(previous.balls) == len(current.balls)
        self._watch_landings(current)
        drawn = lerp(previous.tick, current.tick, alpha)  # the moment this frame shows
        for index, (before, after) in enumerate(zip(previous.balls if same_balls else current.balls, current.balls)):
            self._draw_ball(surface, before, after, alpha, squashing(drawn - self._landed_at[index]))
        if aiming:
            self._draw_aim(surface, current)
        elif current.phase is Phase.ROUND_OVER:
            self._draw_round_over(surface, jack, current.balls)
        if self.debug and self._targets is not None:
            self._draw_targets(surface, self._targets)

    def _draw_targets(self, surface: pygame.Surface, targets: MctsTargets) -> None:
        """The last search's points and the ring, each with its dark rim. A dot's radius is
        SEARCH_MIN_RADIUS plus the span up to SEARCH_MAX_RADIUS times its visits over the most
        any point had: the most tried gets the largest dot."""
        most = max(targets.visits, default=0)
        for index, (point, visits) in enumerate(zip(targets.points, targets.visits)):
            share = visits / most if most else 0.0
            radius = SEARCH_MIN_RADIUS + (SEARCH_MAX_RADIUS - SEARCH_MIN_RADIUS) * share
            pygame.draw.circle(surface, SEARCH_EDGE_COLOUR, point, radius + SEARCH_EDGE)
            pygame.draw.circle(surface, SEARCH_COLOUR, point, radius)
            if index == targets.chosen:
                pygame.draw.circle(
                    surface, SEARCH_EDGE_COLOUR, point, SEARCH_CHOSEN_RADIUS + SEARCH_EDGE,
                    SEARCH_CHOSEN_WIDTH + 2 * SEARCH_EDGE,
                )
                pygame.draw.circle(surface, SEARCH_COLOUR, point, SEARCH_CHOSEN_RADIUS, SEARCH_CHOSEN_WIDTH)

    def _draw_spares(self, surface: pygame.Surface, balls_left: tuple[int, int], in_hand: int | None) -> None:
        """The balls each seat has still to throw, beside the circle; `in_hand`'s next one is in the circle."""
        for seat, (left, side) in enumerate(zip(balls_left, SPARE_SIDES)):
            for index in range(left - 1 if seat == in_hand else left):
                x = CIRCLE_X + side * (CIRCLE_RADIUS + SPARE_GAP + BALL_RADIUS + index * SPARE_STEP)
                self._draw_body(surface, seat, x, CIRCLE_Y)

    def _draw_jack(self, surface: pygame.Surface, before: JackState, after: JackState, alpha: float) -> None:
        pygame.draw.circle(
            surface, JACK_COLOUR, (lerp(before.x, after.x, alpha), lerp(before.y, after.y, alpha)), JACK_RADIUS
        )

    def _watch_landings(self, current: PetanqueState) -> None:
        """Note the tick each ball in play landed on, and its height, for the next frame."""
        balls = current.balls
        for index in range(MAX_BALLS):
            if index < len(balls):
                z = balls[index].z
                if z == 0.0 and self._heights[index] > 0.0:
                    self._landed_at[index] = current.tick
                self._heights[index] = z
            else:
                self._heights[index] = 0.0
                self._landed_at[index] = -math.inf

    def _draw_ball(
        self, surface: pygame.Surface, before: BallState, after: BallState, alpha: float, squash: float
    ) -> None:
        x, y = lerp(before.x, after.x, alpha), lerp(before.y, after.y, alpha)
        if squash > 0.0:  # on the ground, so its shadow is under it
            self._draw_squashed(surface, after.seat, x, y, squash)
            return
        z = lerp(before.z, after.z, alpha)
        pygame.draw.circle(surface, SHADOW_COLOUR, (x, y), BALL_RADIUS)
        self._draw_body(surface, after.seat, x, y - z * BALL_LIFT)

    def _draw_squashed(self, surface: pygame.Surface, seat: int, x: float, y: float, squash: float) -> None:
        """A ball on the ground at (x, y), 1 + `squash` times as wide and as many times lower, so
        its area stays, with its base where a round one's is; the dot squashes with it."""
        wide = 1.0 + squash
        body = self._body_box
        body.size = (round(2.0 * BALL_RADIUS * wide), round(2.0 * BALL_RADIUS / wide))
        body.midbottom = (int(x), int(y + BALL_RADIUS))  # cut to whole pixels, as pygame cuts a circle's centre
        pygame.draw.ellipse(surface, PLAYER_COLOURS[seat], body)
        if seat == MARKED_SEAT:
            dot = self._dot_box
            dot.size = (round(2.0 * DOT_RADIUS * wide), round(2.0 * DOT_RADIUS / wide))
            dot.center = body.center
            pygame.draw.ellipse(surface, DOT_COLOUR, dot)

    def _draw_body(self, surface: pygame.Surface, seat: int, x: float, y: float) -> None:
        """A ball in its seat's colour, with a dot in the middle on MARKED_SEAT's."""
        pygame.draw.circle(surface, PLAYER_COLOURS[seat], (x, y), BALL_RADIUS)
        if seat == MARKED_SEAT:
            pygame.draw.circle(surface, DOT_COLOUR, (x, y), DOT_RADIUS)

    def _draw_aim(self, surface: pygame.Surface, state: PetanqueState) -> None:
        colour = PLAYER_COLOURS[state.thrower]
        tip = (CIRCLE_X + AIM_LENGTH * math.cos(state.aim), CIRCLE_Y + AIM_LENGTH * math.sin(state.aim))
        pygame.draw.line(surface, colour, (CIRCLE_X, CIRCLE_Y), tip, AIM_WIDTH)
        self._draw_body(surface, state.thrower, CIRCLE_X, CIRCLE_Y)  # the ball in hand, the aim coming out of it
        if state.charge > 0.0 or self.debug:
            target = landing_point(state.aim, state.charge)
            pygame.draw.circle(surface, colour, target, TARGET_RADIUS, TARGET_WIDTH)
            if state.charge >= CHARGE_MAX:
                pygame.draw.circle(surface, FULL_DOT_EDGE_COLOUR, target, FULL_DOT_RADIUS + FULL_DOT_EDGE)
                pygame.draw.circle(surface, FULL_DOT_COLOUR, target, FULL_DOT_RADIUS)

    def _draw_round_over(self, surface: pygame.Surface, jack: JackState, balls: tuple[BallState, ...]) -> None:
        """The ring through the best ball of the seat without the point. With no holder (a void
        round, or no ball in play) the round gives nothing, and the words say so, on a dark backdrop
        that hides whatever lies under them. With a seat with no ball in play, there is no ring:
        every ball of the holder counts."""
        holder = score_round(jack, balls)[0]
        if holder is None:
            surface.fill(NO_POINTS_BACKDROP_COLOUR, self._no_points_box)
            surface.blit(self._no_points, self._no_points_at)
            return
        distances = [math.hypot(ball.x - jack.x, ball.y - jack.y) for ball in balls if ball.seat != holder]
        if distances:
            pygame.draw.circle(surface, POINT_RING_COLOUR, (jack.x, jack.y), min(distances), POINT_RING_WIDTH)
