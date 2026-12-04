"""Draws the hockey states with pygame. It reads states and never changes them."""

import math

import pygame

from party.core.images import SPARK_FRAME_SECONDS, frame_at
from party.core.interpolation import lerp
from party.core.loop import TICK_RATE
from party.core.services import Spark, services
from party.core.state import Outcome
from party.core.data import Colour
from party.minigames.hockey.debug import HockeyDebugView
from party.minigames.hockey.obstacles import ARENA_OBSTACLES
from party.minigames.hockey.powerups import POWERUPS
from party.minigames.hockey.simulation import (
    ARENA_HEIGHT,
    ARENA_WIDTH,
    GOAL_TOP,
    GOAL_WIDTH,
    PADDLE_SHAPE,
    POWERUP_RADIUS,
    PUCK_RADIUS,
    goal_holding_puck,
    waiting_server,
)
from party.minigames.hockey.state import NO_POWERUP, HockeyEvent, HockeyState, PaddleState
from party.physics.outline import Corner, place


BACKGROUND: Colour = (20, 24, 32)
CENTRE_LINE: Colour = (90, 100, 120)
CENTRE_LINE_WIDTH: int = 2
PUCK_COLOUR: Colour = (235, 235, 235)
PLAYER_COLOURS: tuple[Colour, Colour] = ((230, 80, 80), (80, 150, 230))
GOAL_MARK_WIDTH: int = 6  # pixels of each goal's mouth painted along its edge, in its defender's colour
GOAL_TEXT: str = "GOLO"
GOAL_TEXT_SIZE: int = 120  # pixels: the default font's height, big enough to read from the sofa
GOAL_TEXT_COLOUR: Colour = (245, 245, 245)
SERVE_RING_GAP: float = 4.0  # pixels between the puck's edge and the ring as it starts
SERVE_RING_REACH: float = 3 * PUCK_RADIUS  # pixels from the puck's centre where the ring ends, before the paddle
SERVE_RING_SECONDS: float = 0.8  # from the puck to the reach: 1.25 rings a second, far under 3 flashes (WCAG 2.3.1)
SERVE_RING_WIDTHS: tuple[int, int] = (4, 1)  # pixels of line as it starts and as it ends: it thins as it spreads
GOAL_SHAKE_PIXELS: float = 6.0  # how far a goal pushes the arena, sideways, towards the goal it went in
GOAL_SHAKE_SECONDS: float = 0.3  # how long the arena takes to stand still again
GOAL_SHAKE_TICKS: int = round(GOAL_SHAKE_SECONDS * TICK_RATE)  # 18
GOAL_SHAKE_HZ: float = 7.5  # swings there and back a second
GOAL_SHAKE_PERIOD: float = TICK_RATE / GOAL_SHAKE_HZ  # 8 ticks a swing
GOAL_SIDES: tuple[int, int] = (1, -1)  # the way each seat's goal pushes the arena: seat 0 scores in the right goal


def goal_shake(age: float) -> float:
    """How many pixels the arena is pushed towards the goal `age` ticks after it: all of
    GOAL_SHAKE_PIXELS as it goes in, then back and forth, a swing every GOAL_SHAKE_PERIOD ticks,
    less and less, fast at first and slower near the end (an ease-out, the square of the time
    left), and still from GOAL_SHAKE_TICKS on. Below zero, it swings away from the goal. Before a
    goal, not at all."""
    if not 0.0 <= age < GOAL_SHAKE_TICKS:
        return 0.0
    left = 1.0 - age / GOAL_SHAKE_TICKS
    return GOAL_SHAKE_PIXELS * left * left * math.cos(math.tau * age / GOAL_SHAKE_PERIOD)


class SparkSprite(pygame.sprite.Sprite):
    """A spark where the puck hit something: a Sprite (PyGame 101 pp.6-7), whose `image` and `rect`
    say what to draw and where, in a Group that updates and draws them all (pp.8-9). It is an
    animation (ficha da UC): `update` picks the frame of the moment from the game's time, and the
    spark leaves its group once its last frame is over. pygame's Sprite keeps its fields in a
    dictionary, so `__slots__` here would save nothing."""

    def __init__(self, frames: tuple[pygame.Surface, ...], centre: tuple[float, float], born_tick: int) -> None:
        super().__init__()
        self._frames: tuple[pygame.Surface, ...] = frames
        self._born_tick: int = born_tick  # the tick of the state with the hit
        self.image: pygame.Surface = frames[0]
        self.rect: pygame.Rect = self.image.get_rect(center=(round(centre[0]), round(centre[1])))

    def update(self, shown_tick: float) -> None:
        """Show the frame of `shown_tick`, the moment the frame draws in ticks, between two states.
        The hit's state arrives a tick before the puck is drawn there, as its sound plays: the spark
        starts with the sound, so its time counts from 0 until then."""
        seconds = max(shown_tick - self._born_tick, 0.0) / TICK_RATE
        index = frame_at(seconds, SPARK_FRAME_SECONDS, len(self._frames))
        if index is None:
            self.kill()
        else:
            self.image = self._frames[index]


class HockeyRenderer:
    """Draws between the last two states (the Double Buffer of the game loop, P4 p.23): `alpha` 0
    is the previous tick, 1 the current one, so motion is smooth at any frame rate. One world
    unit is one pixel; the paddles are drawn from the physics shape, so what you see is the hitbox.
    The window is the arena, so a puck in a goal is off the screen: each goal's mouth is painted
    on its edge, and while the puck is in a goal and the match goes on, which is the pause after
    a goal, GOAL_TEXT says what happened. A serve puts the bodies back in one jump, so on its tick
    they are drawn where they are: sliding there would show a puck where it never was. The guest
    may lose that tick's state by UDP, so a puck that waits for a serve now and did not before is
    a jump too. While the puck waits for a serve (`waiting_server`), a ring in the server's colour
    spreads from it, again and again: the picture of the serve's sound (#42, ADR 0056). Each hit
    of the puck starts a spark under it, the picture of the hit's sound (ADR 0060). A goal shakes
    the arena sideways towards the goal it went in, less and less until it stands still
    (`goal_shake`): a translation only, with no turn and no flash, and GOAL_TEXT and the HUD, drawn
    after it, stay still to be read. It shakes only while the match goes on, as GOAL_TEXT shows:
    the end screen against the AI draws the winning goal's frame again and again, with time
    standing still, and a shake there would never end. With `debug` on, the debug view draws the
    physics on top."""

    __slots__ = (
        "debug", "_obstacles", "_debug_view", "_goal_marks", "_goal_text", "_goal_text_at", "_waiting_since",
        "_sparks", "_last_seen", "_goal_tick", "_goal_side", "_strip",
    )

    def __init__(self) -> None:
        self.debug: bool = False  # debug mode, switched by a key in app.py
        self._obstacles: list[tuple[Colour, list[Corner]]] = []  # they never move: placed once
        for obstacle in ARENA_OBSTACLES:
            outline = [[0.0, 0.0] for _ in obstacle.kind.outline]
            place(obstacle.kind.outline, obstacle.x, obstacle.y, obstacle.angle, outline)
            self._obstacles.append((obstacle.kind.colour, outline))
        self._debug_view: HockeyDebugView = HockeyDebugView()
        self._goal_marks: tuple[tuple[Colour, pygame.Rect], ...] = tuple(  # the mouths never move either
            (colour, pygame.Rect(int(x), int(GOAL_TOP), GOAL_MARK_WIDTH, int(GOAL_WIDTH)))
            for colour, x in zip(PLAYER_COLOURS, (0, ARENA_WIDTH - GOAL_MARK_WIDTH))
        )
        pygame.font.init()  # safe to call again; the renderer may be made before pygame.init()
        text = pygame.font.Font(None, GOAL_TEXT_SIZE).render(GOAL_TEXT, True, GOAL_TEXT_COLOUR)
        self._goal_text: pygame.Surface = text  # rendered once: pygame makes a new surface per render
        self._goal_text_at: tuple[float, float] = (
            (ARENA_WIDTH - text.get_width()) / 2, (ARENA_HEIGHT - text.get_height()) / 2,
        )
        self._waiting_since: int | None = None  # the tick of the first state drawn in this wait for a serve
        self._sparks: pygame.sprite.Group[SparkSprite] = pygame.sprite.Group()
        self._last_seen: HockeyState | None = None  # the newest state drawn, to tell which ones are new
        self._goal_tick: float = -math.inf  # the tick of the last goal seen; -inf: none to shake for
        self._goal_side: int = 0  # its entry in GOAL_SIDES
        self._strip: pygame.Rect = pygame.Rect(0, 0, 0, 0)  # the edge a shake leaves bare, reused: none made per frame

    def draw(
        self, surface: pygame.Surface, previous: HockeyState, current: HockeyState, alpha: float
    ) -> None:
        self._watch_new_states(previous, current)
        server = waiting_server(current.puck)
        if HockeyEvent.SERVE in current.events or (server is not None and waiting_server(previous.puck) is None):
            previous = current  # a jump, not a motion: nothing to draw between the two
        surface.fill(BACKGROUND)
        centre_x = ARENA_WIDTH / 2
        pygame.draw.line(surface, CENTRE_LINE, (centre_x, 0), (centre_x, ARENA_HEIGHT), CENTRE_LINE_WIDTH)
        for colour, mouth in self._goal_marks:
            pygame.draw.rect(surface, colour, mouth)
        for colour, outline in self._obstacles:
            pygame.draw.polygon(surface, colour, outline)
        if self.debug:
            self._debug_view.draw_broad_phase(surface, current)
            self._debug_view.draw_static(surface)
        powerup = current.powerup
        if powerup.kind != NO_POWERUP:
            centre = (powerup.x, powerup.y)
            pygame.draw.circle(surface, POWERUPS.kinds[powerup.kind - 1].colour, centre, POWERUP_RADIUS)
            if self.debug:
                self._debug_view.draw_powerup(surface, centre)
        self._draw_serve_ring(surface, current, server)
        shown = lerp(previous.tick, current.tick, alpha)  # the moment this frame shows, in ticks
        self._sparks.update(shown)
        self._sparks.draw(surface)
        puck_x = lerp(previous.puck.x, current.puck.x, alpha)
        puck_y = lerp(previous.puck.y, current.puck.y, alpha)
        pygame.draw.circle(surface, PUCK_COLOUR, (puck_x, puck_y), PUCK_RADIUS)
        if self.debug:
            self._debug_view.draw_puck(surface, puck_x, puck_y, current.puck.vx, current.puck.vy)
        for before, after, colour in zip(previous.paddles, current.paddles, PLAYER_COLOURS):
            self._draw_paddle(surface, before, after, alpha, colour)
        if current.outcome is Outcome.PLAYING:
            self._shake(surface, shown)
            if goal_holding_puck(current.puck.x) is not None:
                surface.blit(self._goal_text, self._goal_text_at)

    def _watch_new_states(self, previous: HockeyState, current: HockeyState) -> None:
        """Start what the states not drawn before bring. A spark for each hit that starts in one, as
        the hit's sound: on the first tick of a contact, so a paddle pushing the puck along makes
        one. A frame that ran two ticks hands both states, and neither hit is lost; with three or
        more, the middle ones are. A hit on a paddle and on a wall in one tick shows the paddle's
        spark, the bigger one: it is the player's hit. And a goal's shake, when a seat's score in a
        new state is higher than in the last one seen: the score is in every state, so no goal is
        lost, not in the middle ticks of a frame nor in a state the guest lost by UDP; it shakes from
        the first state that shows it. A tick older than the last one seen is a new match, whose
        first state says nothing new and which takes no spark nor shake of the old one with it."""
        last = self._last_seen
        if last is None or current.tick < last.tick:
            self._sparks.empty()
            self._goal_tick = -math.inf
            last = previous
        for state in (previous, current):
            if state.tick <= last.tick:
                continue
            started = state.events & ~last.events
            if started & HockeyEvent.PUCK_HIT_PADDLE:
                self._start_spark(Spark.PADDLE, state)
            elif started & HockeyEvent.PUCK_HIT_WALL:
                self._start_spark(Spark.WALL, state)
            for seat, side in enumerate(GOAL_SIDES):
                if state.score[seat] > last.score[seat]:
                    self._goal_tick = state.tick
                    self._goal_side = side
            last = state
        self._last_seen = last

    def _shake(self, surface: pygame.Surface, shown_tick: float) -> None:
        """Move all drawn so far sideways by the last goal's shake at `shown_tick`. The goal's state
        arrives a tick before it is drawn, as its sound plays: the shake starts with the sound, so
        its time counts from 0 until then, as a spark's. `scroll` keeps the pixels of the edge it
        uncovers, so that strip gets the ice's colour."""
        dx = round(self._goal_side * goal_shake(max(shown_tick - self._goal_tick, 0.0)))
        if dx == 0:
            return
        surface.scroll(dx, 0)
        strip = self._strip
        strip.size = (abs(dx), surface.get_height())
        strip.left = 0 if dx > 0 else surface.get_width() + dx
        surface.fill(BACKGROUND, strip)

    def _start_spark(self, spark: Spark, state: HockeyState) -> None:
        """A spark on the puck of `state`, the tick of the hit, if the images service has its
        frames; with the null service the hockey draws as it did before the images."""
        frames = services.get_images().spark_frames(spark)
        if frames:
            self._sparks.add(SparkSprite(frames, (state.puck.x, state.puck.y), state.tick))

    def _draw_serve_ring(self, surface: pygame.Surface, current: HockeyState, server: int | None) -> None:
        """The serve's ring, under the puck, while it waits for `server`'s serve. It starts at the
        puck on the first state of a wait, so it comes from where the puck jumped to, and spreads to
        SERVE_RING_REACH, thinning, in SERVE_RING_SECONDS; then it starts again. Its time counts in
        ticks from the start of the wait: a tick spreads it by less than half a pixel, so it needs no
        alpha to move smoothly. A line of the server's colour and not a flash: the side the puck
        waits on says whose serve it is too, so the colour is never the only sign."""
        if server is None:
            self._waiting_since = None
            return
        if self._waiting_since is None:
            self._waiting_since = current.tick
        period = SERVE_RING_SECONDS * TICK_RATE  # in ticks
        phase = ((current.tick - self._waiting_since) / period) % 1.0  # 0 at the puck, 1 at the reach
        start = PUCK_RADIUS + SERVE_RING_GAP
        radius = start + (SERVE_RING_REACH - start) * phase
        thickest, thinnest = SERVE_RING_WIDTHS
        width = round(thickest + (thinnest - thickest) * phase)
        pygame.draw.circle(surface, PLAYER_COLOURS[server], (current.puck.x, current.puck.y), radius, width)

    def _draw_paddle(
        self, surface: pygame.Surface, before: PaddleState, after: PaddleState, alpha: float,
        colour: Colour,
    ) -> None:
        x = lerp(before.x, after.x, alpha)
        y = lerp(before.y, after.y, alpha)
        pygame.draw.circle(surface, colour, (x, y), PADDLE_SHAPE.radius)
        if self.debug:
            self._debug_view.draw_paddle(surface, x, y)
