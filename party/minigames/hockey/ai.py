"""The hockey AI as a controller: a finite state machine that defends, attacks and recovers."""

import math
from collections.abc import Iterable, Iterator
from enum import Enum

from party.core.commands import AXIS_MAX, Command, Move
from party.core.loop import TICK_RATE
from party.core.minigame import PLAYERS
from party.core.services import Sound, services
from party.minigames.hockey.simulation import (
    ARENA_HEIGHT,
    ARENA_WIDTH,
    DEAD_PUCK_SPEED,
    GOAL_TOP,
    GOAL_WIDTH,
    PADDLE_RADIUS,
    PADDLE_REACH,
    PADDLE_START_INSET,
    PUCK_RADIUS,
    add_arena,
    new_puck,
)
from party.minigames.hockey.state import HockeyEvent, HockeyState, PuckState
from party.physics.body import Body
from party.physics.collision import time_of_impact
from party.physics.world import PhysicsWorld

EASE_DISTANCE: float = 40.0  # world units; above PADDLE_SPEED * dt (6.7), or the paddle overshoots
ARRIVED_DISTANCE: float = 1.0  # world units; closer than this on an axis, the AI lets go of it
COMING_SPEED: float = 150.0  # world units per second towards the AI's goal: a shot to defend against
AWAY_SPEED: float = 100.0  # world units per second away from it: the puck has gone, back to the spot
HOME_RADIUS: float = 20.0  # world units from the guard spot that count as being home
STRIKE_THROUGH: float = 40.0  # how far past the touch spot an attack aims, so the paddle arrives at speed
TOUCH: float = PUCK_RADIUS + PADDLE_RADIUS  # centre to centre when paddle and puck touch
LINE_UP_GAP: float = 10.0  # world units left between paddle and puck while lining up, so it does not touch
GET_BEHIND: float = TOUCH + LINE_UP_GAP  # centre to centre, behind the puck
STRIKE_CONE: float = math.radians(20.0)  # lined up: the paddle within this angle of the shot line
PATH_GAP: float = 6.0  # world units a way to the lined-up spot keeps off the puck; under LINE_UP_GAP
PATH_CLEARANCE: float = TOUCH + PATH_GAP  # centre to centre; nearer, the way hits it
ORBIT_GAP: float = 20.0  # world units left between paddle and puck while going round it
ORBIT_RADIUS: float = TOUCH + ORBIT_GAP  # centre to centre
ORBIT_STEP: float = math.radians(60.0)  # how far round the puck, ahead of the paddle, it aims on each tick
ARC_SAMPLE: float = math.radians(15.0)  # how often a way round the puck is checked for room
LEAD_SECONDS: float = 0.1  # how far ahead an attack sees a sliding puck, so it does not walk into the paddle
POST_MARGIN: float = 10.0  # world units a shot keeps inside a post, so one a little off still goes in
POST_AIMS: tuple[float, float] = (  # the heights a shot aims at on the rival's goal line, one by each post
    GOAL_TOP + PUCK_RADIUS + POST_MARGIN,
    GOAL_TOP + GOAL_WIDTH - PUCK_RADIUS - POST_MARGIN,
)
LOOK_AHEAD_SECONDS: float = 1.5  # how far ahead the AI runs the physics to see where a shot goes
LOOK_AHEAD_STEPS: int = round(LOOK_AHEAD_SECONDS * TICK_RATE)
STEP: float = 1 / TICK_RATE  # the match's own step, so the look ahead moves like the real puck
SHOT_CHECK_STEP: float = 1.0  # seconds; any length will do: the check moves the puck the whole line in one
REBOUND_DISTANCE: float = 100.0  # world units: an obstacle this near on the shot line sends the puck straight back
TRAJECTORY_EVENTS: HockeyEvent = (  # after any of these the puck goes another way, or is elsewhere: look again
    HockeyEvent.PUCK_HIT_PADDLE | HockeyEvent.PUCK_HIT_WALL | HockeyEvent.POWERUP_TAKEN | HockeyEvent.SERVE
)


class Mode(Enum):
    """The states of the FSM (P5 p.2): one named mode of behaviour at a time."""

    DEFEND = "defend"
    ATTACK = "attack"
    RECOVER = "recover"


class Cue(Enum):
    """The events of the FSM (P5 p.2), read from each snapshot."""

    PUCK_COMING = "puck coming"
    PUCK_AWAY = "puck away"
    PUCK_IN_REACH = "puck in reach"
    AT_HOME = "at home"


TRANSITIONS: dict[tuple[Mode, Cue], Mode] = {  # the transition function, as a table (P5 p.17)
    (Mode.DEFEND, Cue.PUCK_COMING): Mode.DEFEND,  # a self-loop (P5 p.8): a shot outranks the rest
    (Mode.DEFEND, Cue.PUCK_IN_REACH): Mode.ATTACK,
    (Mode.ATTACK, Cue.PUCK_AWAY): Mode.RECOVER,
    (Mode.ATTACK, Cue.PUCK_COMING): Mode.DEFEND,
    (Mode.RECOVER, Cue.PUCK_COMING): Mode.DEFEND,
    (Mode.RECOVER, Cue.PUCK_IN_REACH): Mode.ATTACK,
    (Mode.RECOVER, Cue.AT_HOME): Mode.DEFEND,
}


OUTPUTS: dict[tuple[Mode, Cue], Sound] = {  # the output function λ of a Mealy machine, as a table (P5 pp.14-15)
    (Mode.DEFEND, Cue.PUCK_IN_REACH): Sound.AI_ATTACK,
    (Mode.RECOVER, Cue.PUCK_IN_REACH): Sound.AI_ATTACK,
    (Mode.ATTACK, Cue.PUCK_COMING): Sound.AI_ALARM,
    (Mode.RECOVER, Cue.PUCK_COMING): Sound.AI_ALARM,
    # the other rules say nothing: (RECOVER, AT_HOME) enters DEFEND as (RECOVER, PUCK_COMING) does,
    # in silence, so the sound depends on the cue too, not on the mode alone
}


def step(mode: Mode, cues: Iterable[Cue]) -> tuple[Mode, Sound | None]:
    """One move of the Mealy machine (P5 pp.14-15): the first cue, in priority order, that has a
    rule for this mode gives the next mode, δ (P5 pp.7, 17), and the output of that transition, λ,
    which may be none. With no rule, the mode stays and says nothing. One decision per tick (P5 p.26)."""
    for cue in cues:
        target = TRANSITIONS.get((mode, cue))
        if target is not None:
            return target, OUTPUTS.get((mode, cue))
    return mode, None


def next_mode(mode: Mode, cues: Iterable[Cue]) -> Mode:
    """The transition function δ alone (P5 pp.7, 17), without the output."""
    return step(mode, cues)[0]


class LookAhead:
    """The AI's look ahead (an NPC that predicts, P10): the puck alone in the arena, run forward
    with the match's own physics and step, until it crosses the guard line. Built once; each look
    ahead only puts the one puck where the snapshot says."""

    __slots__ = ("_world", "_puck", "_arena")

    def __init__(self) -> None:
        self._world: PhysicsWorld = PhysicsWorld()
        self._puck: Body = new_puck(0.0, 0.0)
        self._world.add(self._puck)
        add_arena(self._world.add)
        self._arena: tuple[Body, ...] = tuple(body for body in self._world.bodies if body.is_static)

    def shot_is_clear(self, x: float, y: float, to_x: float, to_y: float) -> bool:
        """Whether the puck, sent in a straight line from (x, y) towards (to_x, to_y), covers the
        first REBOUND_DISTANCE of it without touching the walls or the obstacles: the time of
        impact of the physics' continuous collision detection (P6 pp.17-18), with the puck
        covering that stretch in one step of SHOT_CHECK_STEP. A line to a post stays clear of the
        walls, so it is the obstacles that can stop it. One farther away is left out: the puck
        comes back from it as a shot, which Defend meets; from one this near, it comes back
        before the paddle that struck it is out of its way."""
        dx, dy = to_x - x, to_y - y
        scale = min(REBOUND_DISTANCE / math.hypot(dx, dy), 1.0) / SHOT_CHECK_STEP
        body = self._puck
        body.x, body.y, body.vx, body.vy = x, y, dx * scale, dy * scale
        return all(time_of_impact(body, PUCK_RADIUS, other, SHOT_CHECK_STEP) is None for other in self._arena)

    def crossing_y(self, puck: PuckState, line_x: float, toward: float) -> float | None:
        """The height at which the puck crosses x = `line_x` going the `toward` way, bounces and
        friction included; None if it does not get there in LOOK_AHEAD_SECONDS. The paddles are
        left out: where they will be is what the AI is deciding."""
        body = self._puck
        body.x, body.y, body.vx, body.vy = puck.x, puck.y, puck.vx, puck.vy
        for _ in range(LOOK_AHEAD_STEPS):
            self._world.step(STEP)
            if (body.x - line_x) * toward >= 0:
                return body.y
        return None


class HockeyAI:
    """Controller (Command, P4 pp.3-7) for a hockey seat the computer plays, an NPC (P10 pp.4-5)
    run by a finite state machine (P5). It reads only the HockeyState, the same the screen shows
    (ADR 0008), and gives the same commands as the keyboard. Each mode stands for one behaviour,
    its Moore output (P5 pp.14-15), which belongs to the mode and lasts while it does: Defend waits
    where the puck will cross the guard line, Attack shoots at the free post, Recover goes back to
    the guard spot. The spot a behaviour aims at, and the commands that take the paddle there, also
    read the snapshot, but not the cue: they are that Moore output, worked out from the world's data.
    The commands go out only when they change. Some transitions also sound (OUTPUTS): the Mealy
    output, a response to a mode and cue pair, played through the Service Locator (P4 pp.36-37;
    #42, ADR 0056)."""

    __slots__ = (
        "_seat", "_home", "_toward_goal", "_deepest_x", "_front_x", "_rival_goal_x", "_mode", "_target",
        "_look_ahead", "_crossing", "_looked", "_post_y", "_chose_post", "_commands", "_move_x", "_move_y",
    )

    def __init__(self, seat: int, look_ahead: LookAhead | None = None) -> None:
        if not 0 <= seat < PLAYERS:
            raise ValueError(f"seat must be in [0, {PLAYERS - 1}], got {seat}")
        guard_x = PADDLE_START_INSET if seat == 0 else ARENA_WIDTH - PADDLE_START_INSET
        self._seat: int = seat
        self._home: tuple[float, float] = (guard_x, ARENA_HEIGHT / 2)
        self._toward_goal: float = -1.0 if seat == 0 else 1.0  # the sign of x towards this seat's goal
        self._deepest_x: float = PADDLE_REACH if seat == 0 else ARENA_WIDTH - PADDLE_REACH  # paddle centre
        half = ARENA_WIDTH / 2
        self._front_x: float = half - PADDLE_REACH if seat == 0 else half + PADDLE_REACH  # by the centre line
        self._rival_goal_x: float = ARENA_WIDTH if seat == 0 else 0.0  # the goal line its shots aim at
        self._mode: Mode = Mode.DEFEND
        self._target: tuple[float, float] = self._home
        self._look_ahead: LookAhead = look_ahead or LookAhead()  # a test may pass one that counts
        self._crossing: float | None = None  # where the current shot crosses the guard line, if it does
        self._looked: bool = False  # whether _crossing already answers for this shot, even with None
        self._post_y: float | None = None  # the height this attack shoots at; None: no clear line to either
        self._chose_post: bool = False  # whether _post_y already answers for this attack, even with None
        self._commands: list[Command] = []  # reused by every poll
        self._move_x: float = 0.0  # the stick last sent, which the intent still holds
        self._move_y: float = 0.0

    @property
    def mode(self) -> Mode:
        return self._mode

    @property
    def target(self) -> tuple[float, float]:
        """Where the current mode wants the paddle, as worked out on the last poll."""
        return self._target

    def poll(self, tick: int, state: HockeyState) -> list[Command]:
        """One tick of the FSM (P5 p.23): the cues pick a transition, then the mode aims the paddle.
        A Move goes out when the stick has to change, else nothing. The list is reused on the next
        poll: copy it to keep it."""
        commands = self._commands
        commands.clear()
        mode, sound = step(self._mode, self._cues(state))
        if sound is not None:  # the Mealy output, on the transition, through the Service Locator (P4 pp.36-37)
            services.get_audio().play(sound)
        if mode is not self._mode or state.events & TRAJECTORY_EVENTS:  # what is worked out once per shot
            self._looked = False
            self._chose_post = False
        self._mode = mode
        self._target = self._aim(state)
        paddle = state.paddles[self._seat]
        move_x, move_y = _stick(self._target[0] - paddle.x, self._target[1] - paddle.y)
        if move_x != self._move_x or move_y != self._move_y:
            self._move_x, self._move_y = move_x, move_y
            commands.append(Move(tick, move_x, move_y))
        return commands

    def _cues(self, state: HockeyState) -> Iterator[Cue]:
        """The events that hold this tick, in priority order (P5 p.26): a shot at the goal first,
        then the puck going away, then the puck within reach, then being home. Going away and
        within reach never hold together. Were both to hold, Attack would end on going away,
        Recover would start it again on within reach, and the mode would swap on every tick. A
        puck that leaves fast is gone once it is past the paddle, even before it leaves this half.
        Still behind the paddle, it has to come past it: Defend and Recover would wait on the guard
        line, right in its way, while Attack moves the paddle round it. A fast puck can still run
        into the paddle there."""
        puck, paddle = state.puck, state.paddles[self._seat]
        approach = puck.vx * self._toward_goal  # above 0 when the puck comes at this seat's goal
        in_my_half = (puck.x - ARENA_WIDTH / 2) * self._toward_goal > 0
        past_the_paddle = (puck.x - paddle.x) * self._toward_goal < 0  # nearer the rival's goal
        if approach > COMING_SPEED:
            yield Cue.PUCK_COMING
        if not in_my_half or (approach < -AWAY_SPEED and past_the_paddle):
            yield Cue.PUCK_AWAY
        else:
            yield Cue.PUCK_IN_REACH
        if math.hypot(paddle.x - self._home[0], paddle.y - self._home[1]) < HOME_RADIUS:
            yield Cue.AT_HOME

    def _aim(self, state: HockeyState) -> tuple[float, float]:
        """The spot the paddle goes to. The mode alone picks the behaviour that works it out, the
        Moore output (P5 pp.14-15). The spot also reads the snapshot, but not the cue, the FSM's
        input: it stays the mode's output, not a response to a mode and cue pair (Mealy)."""
        match self._mode:
            case Mode.DEFEND:
                return self._guard(state)
            case Mode.ATTACK:
                return self._strike_point(state)
            case Mode.RECOVER:
                return self._home

    def _guard(self, state: HockeyState) -> tuple[float, float]:
        """Defend's aim: on the guard line, where the shot will cross it. A shot that has got past
        the paddle cannot be met there: going straight to the line, the paddle would catch the
        puck up from behind and push it in. So, while the puck is nearer the goal than the paddle,
        the paddle overtakes it instead (not in the slides): first out of its way, ORBIT_RADIUS to
        one side, then on beside it, as deep as it reaches. The paddle is faster than most shots,
        and once in front it meets the puck where it crosses the line, as before. Too late for
        that, it keeps out of the way, and the goal is the rival's, not an own goal. The puck is
        taken where it will be in LEAD_SECONDS: one going sideways too would otherwise stay
        ahead of a paddle that eases off as it nears its spot."""
        puck, paddle = state.puck, state.paddles[self._seat]
        if (paddle.x - puck.x) * self._toward_goal > 0.0:  # still in front of the puck
            return self._home[0], self._guard_y(puck)
        puck_y = _lead(puck)[1]
        beside = abs(paddle.y - puck_y)
        side = 1.0 if paddle.y >= puck_y else -1.0  # stay on the side the paddle is on
        side_y = puck_y + side * ORBIT_RADIUS
        if not PADDLE_REACH <= side_y <= ARENA_HEIGHT - PADDLE_REACH:  # a wall there: the other side
            side_y = puck_y - side * ORBIT_RADIUS
        if beside < PATH_CLEARANCE:  # still in the puck's lane: out of it before going on
            return paddle.x, side_y
        return self._deepest_x, side_y

    def _guard_y(self, puck: PuckState) -> float:
        """Where to wait on the guard line: where a shot will cross it, seen by running the physics
        ahead once per shot; with no shot coming, level with the puck."""
        y = puck.y
        if puck.vx * self._toward_goal > 0:
            if not self._looked:
                self._crossing = self._look_ahead.crossing_y(puck, self._home[0], self._toward_goal)
                self._looked = True
            if self._crossing is not None:
                y = self._crossing
        return min(max(y, PADDLE_REACH), ARENA_HEIGHT - PADDLE_REACH)

    def _strike_point(self, state: HockeyState) -> tuple[float, float]:
        """Attack's aim: get behind the puck, as seen from the post it shoots at, without going
        through it, then strike it from the touch spot, so the hit sends it at that post. Checked
        in order: a puck deeper than the paddle's centre reaches can only be touched from in front,
        which pushes it in, so the paddle leaves it alone, and so it does when obstacles stand
        between the puck and both posts; lined up behind the puck, it strikes; with a clear way to
        the lined-up spot, it goes there; with the puck in the way, round it, unless there is no
        room either way, and then it leaves the puck alone too. All of it around where the puck
        will be in LEAD_SECONDS: a puck that slides on while the paddle goes round it would
        otherwise walk into the paddle."""
        paddle = state.paddles[self._seat]
        puck_x, puck_y = _lead(state.puck)
        post_y = self._post(state)
        if (puck_x - self._deepest_x) * self._toward_goal > 0 or post_y is None:
            return self._retreat(paddle.x, paddle.y, state.puck)
        dx, dy = puck_x - self._rival_goal_x, puck_y - post_y
        length = math.hypot(dx, dy)  # never 0: a puck in this half is far from the rival's goal
        ux, uy = self._within_reach(puck_y, dx / length, dy / length)  # from the post through the puck
        px, py = paddle.x - puck_x, paddle.y - puck_y  # from the puck to the paddle
        if px * ux + py * uy > math.hypot(px, py) * math.cos(STRIKE_CONE):
            return _strike(paddle.x, paddle.y, puck_x + ux * TOUCH, puck_y + uy * TOUCH, ux, uy)
        behind_x, behind_y = puck_x + ux * GET_BEHIND, puck_y + uy * GET_BEHIND
        if _segment_distance(puck_x, puck_y, paddle.x, paddle.y, behind_x, behind_y) >= PATH_CLEARANCE:
            return behind_x, behind_y
        way_round = self._round_the_puck(puck_x, puck_y, paddle.x, paddle.y, math.atan2(uy, ux))
        if way_round is None:  # no room either way
            return self._retreat(paddle.x, paddle.y, state.puck)
        return way_round

    def _within_reach(self, puck_y: float, ux: float, uy: float) -> tuple[float, float]:
        """The shot line, from the post through the puck, turned if need be so that the lined-up
        spot on it, GET_BEHIND from the puck, is one the paddle's centre reaches (not in the
        slides). Against a side wall that spot is beyond the wall, and the paddle would wait
        beside the puck until the serve. Turned as little as it takes, the line keeps pointing
        at the rival's half, and the shot runs along the wall instead of at the post."""
        behind_y = puck_y + uy * GET_BEHIND
        reach_y = min(max(behind_y, PADDLE_REACH), ARENA_HEIGHT - PADDLE_REACH)
        if reach_y == behind_y:
            return ux, uy
        uy = (reach_y - puck_y) / GET_BEHIND  # under 1: the puck is never that far from the reach
        return self._toward_goal * math.sqrt(1.0 - uy * uy), uy

    def _round_the_puck(
        self, puck_x: float, puck_y: float, paddle_x: float, paddle_y: float, behind_angle: float
    ) -> tuple[float, float] | None:
        """With the puck in the way, a spot on a circle round it, ORBIT_STEP ahead of the paddle
        (not in the slides). The angles are seen from the puck. It goes the shorter way to the
        lined-up side if the paddle fits along it, else the longer way; with no room either way,
        None. A way once taken stays the one with room, so the paddle does not swap sides from one
        tick to the next."""
        paddle_angle = math.atan2(paddle_y - puck_y, paddle_x - puck_x)
        shorter = (behind_angle - paddle_angle + math.pi) % math.tau - math.pi  # between -pi and pi
        for turn in (shorter, shorter - math.copysign(math.tau, shorter)):
            if self._has_room(puck_x, puck_y, paddle_angle, turn):
                angle = paddle_angle + math.copysign(ORBIT_STEP, turn)
                return puck_x + math.cos(angle) * ORBIT_RADIUS, puck_y + math.sin(angle) * ORBIT_RADIUS
        return None

    def _has_room(self, puck_x: float, puck_y: float, start: float, turn: float) -> bool:
        """Whether the paddle fits along the circle round the puck, from the first spot it aims
        at, ORBIT_STEP round from angle `start`, to `turn` radians round, checked every
        ARC_SAMPLE. Up to that first spot the paddle cuts across, inside the circle and inside the
        rectangle it keeps to, so the circle there does not count. The side walls and the centre
        line stop the paddle. The back wall does not count: against it, the paddle is still
        behind the puck, and a touch pushes a stopped puck away from the goal."""
        ahead = max(abs(turn), ORBIT_STEP)  # to the lined-up side, or at least to the first spot
        samples = math.ceil((ahead - ORBIT_STEP) / ARC_SAMPLE)
        for sample in range(samples + 1):
            along = ORBIT_STEP + (ahead - ORBIT_STEP) * sample / max(samples, 1)
            angle = start + math.copysign(along, turn)
            x, y = puck_x + math.cos(angle) * ORBIT_RADIUS, puck_y + math.sin(angle) * ORBIT_RADIUS
            between_walls = PADDLE_REACH <= y <= ARENA_HEIGHT - PADDLE_REACH
            if not between_walls or (x - self._front_x) * self._toward_goal < 0:
                return False
        return True

    def _retreat(self, paddle_x: float, paddle_y: float, puck: PuckState) -> tuple[float, float]:
        """Where the paddle goes when it cannot play the puck: back to its spot, unless the puck
        has stopped and the straight way there passes it. Brushing past it would push it towards
        the goal, so then the paddle stays where it is, and the match serves a stopped puck again
        after DEAD_PUCK_SECONDS. A sliding puck could run into a paddle that stays: it goes home."""
        home_x, home_y = self._home
        stopped = math.hypot(puck.vx, puck.vy) < DEAD_PUCK_SPEED  # the match's own test
        if stopped and _segment_distance(puck.x, puck.y, paddle_x, paddle_y, home_x, home_y) < PATH_CLEARANCE:
            return paddle_x, paddle_y
        return self._home

    def _post(self, state: HockeyState) -> float | None:
        """The height the attack shoots at: of the two by the posts, the one whose line from the
        puck passes farther from the rival's paddle; if an obstacle stands on that line, the
        other; if on both, None: a shot would come back off the obstacle. Chosen once per attack,
        and again after a hit, a bounce or a serve, like the look ahead: chosen on every tick, it
        flips while the two are about even, and the paddle shakes in front of the puck instead of
        going round it."""
        if not self._chose_post:
            puck, rival, goal_x = state.puck, state.paddles[1 - self._seat], self._rival_goal_x
            high, low = POST_AIMS
            high_gap = _segment_distance(rival.x, rival.y, puck.x, puck.y, goal_x, high)
            low_gap = _segment_distance(rival.x, rival.y, puck.x, puck.y, goal_x, low)
            self._post_y = None
            for post_y in (high, low) if high_gap >= low_gap else (low, high):
                if self._look_ahead.shot_is_clear(puck.x, puck.y, goal_x, post_y):
                    self._post_y = post_y
                    break
            self._chose_post = True
        return self._post_y


def _stick(dx: float, dy: float) -> tuple[float, float]:
    """The stick that takes the paddle `dx`, `dy` further, a proportional controller (not in the
    slides): all the way when far, less and less on the way in, so the paddle slows down and stops
    on its spot instead of shaking around it. The two axes keep their ratio, so the paddle goes
    in a straight line, the way the attack checks for the puck; an axis nearer than
    ARRIVED_DISTANCE is let go."""
    if abs(dx) < ARRIVED_DISTANCE:
        dx = 0.0
    if abs(dy) < ARRIVED_DISTANCE:
        dy = 0.0
    distance = math.hypot(dx, dy)
    if distance == 0.0:
        return 0.0, 0.0
    push = min(distance / EASE_DISTANCE, AXIS_MAX) / distance
    return dx * push, dy * push


def _segment_distance(px: float, py: float, ax: float, ay: float, bx: float, by: float) -> float:
    """How near the segment from (ax, ay) to (bx, by) comes to the point (px, py) (not in the
    slides): the point is projected on the segment's line, the projection is held between the two
    ends, and the distance is taken to it."""
    dx, dy = bx - ax, by - ay
    squared_length = dx * dx + dy * dy
    along = 0.0 if squared_length == 0.0 else ((px - ax) * dx + (py - ay) * dy) / squared_length
    along = min(max(along, 0.0), 1.0)
    return math.hypot(ax + along * dx - px, ay + along * dy - py)


def _strike(
    paddle_x: float, paddle_y: float, touch_x: float, touch_y: float, ux: float, uy: float
) -> tuple[float, float]:
    """The strike's aim: STRIKE_THROUGH past the touch spot, on the straight line from the paddle
    through it (not in the slides). Going that way, the paddle first meets the puck on the touch
    spot, where the line between the two centres is the shot line, and a hit pushes the puck
    along the line between the centres: it goes at the post from anywhere in the strike cone, for
    a puck at rest and a paddle 4 or more clear of it. Closer, the paddle meets the puck before
    the touch spot; a sliding puck keeps some of its own speed. Aimed through the puck's centre
    instead, a paddle a little off the line would touch the puck on the wrong side. Already on the
    touch spot, it drives on along the shot line (-ux, -uy)."""
    run_x, run_y = touch_x - paddle_x, touch_y - paddle_y
    run = math.hypot(run_x, run_y)
    if run < ARRIVED_DISTANCE:
        return touch_x - ux * STRIKE_THROUGH, touch_y - uy * STRIKE_THROUGH
    return touch_x + run_x / run * STRIKE_THROUGH, touch_y + run_y / run * STRIKE_THROUGH


def _lead(puck: PuckState) -> tuple[float, float]:
    """Where the puck will be in LEAD_SECONDS at its speed now, kept inside the arena (not in the
    slides). Friction and bounces are left out: they change little in that time."""
    x = min(max(puck.x + puck.vx * LEAD_SECONDS, PUCK_RADIUS), ARENA_WIDTH - PUCK_RADIUS)
    y = min(max(puck.y + puck.vy * LEAD_SECONDS, PUCK_RADIUS), ARENA_HEIGHT - PUCK_RADIUS)
    return x, y
