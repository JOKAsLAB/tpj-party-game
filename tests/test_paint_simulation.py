import math
import subprocess
import sys
import unittest
from pathlib import Path

from party.core.commands import PlayerIntent
from party.core.loop import TICK_RATE
from party.core.minigame import PLAYERS
from party.core.state import PERCENT_MAX, Outcome
from party.minigames.paint.simulation import (
    ARENA_HEIGHT,
    ARENA_WIDTH,
    CELL_SIZE,
    DROP_FLIGHT_SECONDS,
    DROP_REACH,
    DROP_SPLAT_RADIUS,
    MATCH_TICKS,
    MAX_RANGE,
    MIN_RANGE,
    PICKUP_REACH,
    START,
    PaintSimulation,
    cell_at,
    landing_point,
    shot_range,
)
from party.minigames.paint.arena import OPEN_SEED, generate_arena
from party.minigames.paint.player import AIM_SPEED, PLAYER_RADIUS, PLAYER_SPEED, SHOT_COOLDOWN
from party.minigames.paint.shots import SHOTS
from party.minigames.paint.state import (
    CELLS,
    COLUMNS,
    MAX_BALLS_PER_SEAT,
    MAX_DROPS,
    NO_PAINT,
    ROWS,
    PaintEvent,
    PaintState,
    PickupState,
    paint_of,
)

DT: float = 1 / TICK_RATE
USUAL, FAST, WIDE = SHOTS.prototypes  # the shot every player starts with, then the two to pick up
FLIGHT_SECONDS: float = USUAL.flight_seconds
SPLAT_RADIUS: float = USUAL.splat_radius
DROPS_PER_SPLASH: int = len(USUAL.directions)
PICKUP_TICKS: int = round(SHOTS.every_seconds * TICK_RATE)  # the first pick-up shows on this tick
LASTS_TICKS: int = round(SHOTS.lasts_seconds * TICK_RATE)
FLIGHT_TICKS: int = math.ceil(FLIGHT_SECONDS * TICK_RATE)  # a ball shot in tick 1 lands in this tick
DROP_FLIGHT_TICKS: int = math.ceil(DROP_FLIGHT_SECONDS * TICK_RATE)  # drops made in a tick land this many ticks later
COOLDOWN_TICKS: int = math.ceil(SHOT_COOLDOWN * TICK_RATE)
TO_THE_TOP_TICKS: int = 2 * TICK_RATE  # walking up this long takes a player from the middle to the top edge
TO_THE_LEFT_TICKS: int = TICK_RATE  # walking left this long takes seat 0 from its start to the left edge
QUARTER_TURN_TICKS: int = round(math.pi / 2 / (AIM_SPEED * DT))  # turning this long takes the aim from the right to down
THREE_QUARTERS_TICKS: int = TICK_RATE * 3 // 4  # a charge of 0.75: seat 1 then reaches MIN_RANGE in front of seat 0


def _intents(
    move_x: float = 0.0, move_y: float = 0.0, turn: float = 0.0, charging: bool = False, released: bool = False
) -> tuple[PlayerIntent, PlayerIntent]:
    """Seat 0 does what the arguments say; seat 1 stands still."""
    return PlayerIntent(move_x, move_y, turn, charging, released), PlayerIntent()


TAP: tuple[PlayerIntent, PlayerIntent] = _intents(released=True)  # a Charge and a Release in the same tick
IDLE: tuple[PlayerIntent, PlayerIntent] = _intents()


class Match:
    """A Pinta and the tick it is at, so a test reads as what the players do."""

    def __init__(self, seed: int = OPEN_SEED) -> None:
        self.simulation: PaintSimulation = PaintSimulation(seed)
        self.state: PaintState = self.simulation.initial_state()

    def play(self, intents: tuple[PlayerIntent, PlayerIntent], ticks: int = 1) -> PaintState:
        for _ in range(ticks):
            self.state = self.simulation.update(self.state.tick + 1, intents, DT)
        return self.state

    def charge(self, ticks: int) -> PaintState:
        """Seat 0 holds the charge for `ticks` and lets it go on the next one."""
        self.play(_intents(charging=True), ticks)
        return self.play(TAP)


class StartTest(unittest.TestCase):
    def test_the_match_starts_bare_level_and_with_all_its_time(self) -> None:
        state = PaintSimulation().initial_state()
        self.assertEqual(
            (state.tick, state.score, state.outcome, state.ticks_left, state.balls, state.drops, state.floor),
            (0, (0, 0), Outcome.PLAYING, MATCH_TICKS, (), (), bytes(CELLS)),
        )

    def test_the_players_start_apart_facing_each_other(self) -> None:
        state = PaintSimulation().initial_state()
        left, right = state.players
        self.assertEqual((left.x, left.y, right.x, right.y), (*START[0][:2], *START[1][:2]))
        self.assertLess(left.x, right.x)
        self.assertAlmostEqual(math.cos(left.aim), 1.0)  # to the right
        self.assertAlmostEqual(math.cos(right.aim), -1.0)  # to the left

    def test_a_pick_up_spot_off_the_floor_stops_the_game_while_it_loads(self) -> None:
        """In a Python of its own, so that the bad file never reaches the modules the other tests use."""
        code = (
            "import dataclasses\n"
            "from party.minigames.paint import shots\n"
            "shots.SHOTS = dataclasses.replace(shots.SHOTS, spots=((-1.0, 300.0),))\n"
            "import party.minigames.paint.simulation\n"
        )
        root = Path(__file__).resolve().parent.parent  # where `party` imports from
        result = subprocess.run([sys.executable, "-c", code], cwd=root, capture_output=True, text=True, check=False)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("ValueError: pick-up spot (-1.0, 300.0) is off", result.stderr)

    def test_the_arena_is_the_grid_of_cells(self) -> None:
        self.assertEqual((ARENA_WIDTH, ARENA_HEIGHT), (COLUMNS * CELL_SIZE, CELLS // COLUMNS * CELL_SIZE))

    def test_the_cells_are_counted_row_by_row_from_the_top_left(self) -> None:
        self.assertEqual(cell_at(0.0, 0.0), 0)
        self.assertEqual(cell_at(CELL_SIZE, 0.0), 1)
        self.assertEqual(cell_at(CELL_SIZE / 2, CELL_SIZE), COLUMNS)
        self.assertEqual(cell_at(ARENA_WIDTH - 1, ARENA_HEIGHT - 1), CELLS - 1)


class MoveAndAimTest(unittest.TestCase):
    def test_a_player_moves_with_its_intent(self) -> None:
        match = Match()
        state = match.play(_intents(move_x=1.0), TICK_RATE)
        self.assertAlmostEqual(state.players[0].x - START[0][0], PLAYER_SPEED, delta=1.0)

    def test_a_player_stays_inside_the_arena(self) -> None:
        match = Match()
        state = match.play(_intents(move_x=-1.0, move_y=-1.0), 5 * TICK_RATE)
        self.assertGreaterEqual(state.players[0].x, PLAYER_RADIUS)
        self.assertGreaterEqual(state.players[0].y, PLAYER_RADIUS)

    def test_a_player_stops_at_the_far_corner_of_the_arena(self) -> None:
        """The right and bottom edges: a width and a height swapped would stop it at the wrong one."""
        state = Match().play(_intents(move_x=1.0, move_y=1.0), 5 * TICK_RATE)
        self.assertAlmostEqual(state.players[0].x, ARENA_WIDTH - PLAYER_RADIUS)
        self.assertAlmostEqual(state.players[0].y, ARENA_HEIGHT - PLAYER_RADIUS)

    def test_turning_turns_the_aim_clockwise_on_screen(self) -> None:
        state = Match().play(_intents(turn=1.0), 10)
        self.assertGreater(state.players[0].aim, START[0][2])


class ShotTest(unittest.TestCase):
    def test_a_tap_shoots_a_ball_that_flies(self) -> None:
        state = Match().play(TAP)
        self.assertIn(PaintEvent.SHOT, state.events)
        self.assertEqual(len(state.balls), 1)
        ball = state.balls[0]
        self.assertEqual(ball.seat, 0)
        self.assertGreater(ball.z, 0.0)

    def test_the_ball_lands_where_the_charge_says_and_paints_round_it(self) -> None:
        match = Match()
        match.play(TAP)
        landed = match.play(IDLE, FLIGHT_TICKS - 1)
        self.assertIn(PaintEvent.SPLAT, landed.events)
        self.assertEqual(landed.balls, ())
        x, y = START[0][0] + MIN_RANGE, START[0][1]  # a tap reaches MIN_RANGE, along the aim
        self.assertEqual(landed.floor[cell_at(x, y)], paint_of(0))
        self.assertEqual(landed.floor[cell_at(x + SPLAT_RADIUS + CELL_SIZE, y)], NO_PAINT)
        self.assertEqual(landed.floor[cell_at(START[0][0], START[0][1])], NO_PAINT)  # not where it left

    def test_a_ball_that_lands_splashes_drops_round_the_spot(self) -> None:
        match = Match()
        match.play(TAP)
        landed = match.play(IDLE, FLIGHT_TICKS - 1)
        x, y = START[0][0] + MIN_RANGE, START[0][1]
        self.assertEqual(len(landed.drops), DROPS_PER_SPLASH)
        for drop in landed.drops:
            self.assertEqual((drop.seat, drop.x, drop.y, drop.z), (0, x, y, 0))
        flying = match.play(IDLE)
        self.assertTrue(all(drop.z > 0 for drop in flying.drops))
        self.assertEqual(len({(drop.x, drop.y) for drop in flying.drops}), DROPS_PER_SPLASH)  # each its own way

    def test_the_drops_land_round_the_splat_and_paint_there(self) -> None:
        match = Match()
        match.play(TAP)
        match.play(IDLE, FLIGHT_TICKS - 1)
        x, y = START[0][0] + MIN_RANGE, START[0][1]
        drop_cell = cell_at(x + DROP_REACH, y)  # the drop that flies along the aim
        flying = match.play(IDLE, DROP_FLIGHT_TICKS - 1)
        self.assertEqual(len(flying.drops), DROPS_PER_SPLASH)
        self.assertEqual(flying.floor[drop_cell], NO_PAINT)
        dripped = match.play(IDLE)
        self.assertIn(PaintEvent.DRIP, dripped.events)
        self.assertEqual(dripped.drops, ())
        self.assertEqual(dripped.floor[drop_cell], paint_of(0))
        self.assertEqual(dripped.floor[cell_at(x + DROP_REACH + DROP_SPLAT_RADIUS + CELL_SIZE, y)], NO_PAINT)
        self.assertEqual(dripped.score, (dripped.floor.count(paint_of(0)) * PERCENT_MAX // CELLS, 0))

    def test_a_drop_that_would_land_outside_the_arena_is_not_made(self) -> None:
        """At the top edge, the two drops that fly up and away would land off the floor."""
        match = Match()
        match.play(_intents(move_y=-1.0), TO_THE_TOP_TICKS)
        self.assertEqual(match.state.players[0].y, PLAYER_RADIUS)
        match.play(TAP)
        landed = match.play(IDLE, FLIGHT_TICKS - 1)
        self.assertEqual(len(landed.drops), DROPS_PER_SPLASH - 2)

    def test_a_splat_at_the_top_edge_paints_nothing_at_the_bottom(self) -> None:
        """Part of the splat is above the top edge: those rows are off the floor, not the last rows."""
        match = Match()
        match.play(_intents(move_y=-1.0), TO_THE_TOP_TICKS)
        match.play(TAP)
        landed = match.play(IDLE, FLIGHT_TICKS - 1)
        self.assertEqual(landed.floor[cell_at(START[0][0] + MIN_RANGE, PLAYER_RADIUS)], paint_of(0))
        self.assertEqual(landed.floor[CELLS // 2:], bytes(CELLS - CELLS // 2))

    def test_a_splat_at_the_left_edge_paints_nothing_at_the_right(self) -> None:
        """Part of the splat is left of the left edge: those columns are off the floor, not the ends
        of the rows above."""
        match = Match()
        match.play(_intents(move_x=-1.0), TO_THE_LEFT_TICKS)
        match.play(_intents(turn=1.0), QUARTER_TURN_TICKS)
        match.play(TAP)
        landed = match.play(IDLE, FLIGHT_TICKS - 1)
        self.assertEqual(landed.floor[cell_at(PLAYER_RADIUS, START[0][1] + MIN_RANGE)], paint_of(0))
        rows = [landed.floor[row * COLUMNS:(row + 1) * COLUMNS] for row in range(ROWS)]
        self.assertEqual([row[COLUMNS // 2:] for row in rows], [bytes(COLUMNS - COLUMNS // 2)] * ROWS)

    def test_the_drops_in_the_air_never_pass_their_slots(self) -> None:
        """Both seats shoot as fast as they can: the splashes come faster than their drops land,
        and the drops that find no room are not made."""
        match = Match()
        both = (PlayerIntent(released=True), PlayerIntent(released=True))
        most = 0
        for _ in range(3 * TICK_RATE):
            most = max(most, len(match.play(both).drops))
        self.assertEqual(most, MAX_DROPS)

    def test_a_longer_charge_shoots_farther(self) -> None:
        self.assertEqual(shot_range(0.0), MIN_RANGE)
        self.assertEqual(shot_range(1.0), MAX_RANGE)
        self.assertLess(shot_range(0.25), shot_range(0.5))
        match = Match()
        full = TICK_RATE  # a second of charge is a full charge
        state = match.charge(full)
        self.assertEqual(state.players[0].charge, 0.0)  # spent on the shot
        landed = match.play(IDLE, FLIGHT_TICKS - 1)
        self.assertEqual(landed.floor[cell_at(START[0][0] + MAX_RANGE, START[0][1])], paint_of(0))

    def test_the_charge_shows_while_it_grows_and_stops_at_full(self) -> None:
        match = Match()
        half = match.play(_intents(charging=True), TICK_RATE // 2)
        self.assertAlmostEqual(half.players[0].charge, 0.5, delta=1 / TICK_RATE)
        full = match.play(_intents(charging=True), TICK_RATE)
        self.assertEqual(full.players[0].charge, 1.0)

    def test_the_landing_point_is_where_the_ball_lands(self) -> None:
        player = Match().play(_intents(charging=True), 20).players[0]
        x, y = landing_point(player)
        self.assertAlmostEqual(math.hypot(x - player.x, y - player.y), shot_range(player.charge))

    def test_a_second_shot_waits_for_the_cooldown(self) -> None:
        match = Match()
        match.play(TAP)
        self.assertEqual(len(match.play(TAP).balls), 1)  # too soon: lost
        match.play(IDLE, COOLDOWN_TICKS)
        self.assertEqual(len(match.play(TAP).balls), 2)

    def test_the_cooldown_keeps_a_seats_balls_within_its_slots(self) -> None:
        """A ball lands before the next one past MAX_BALLS_PER_SEAT can leave, so the state's slots
        always suffice, and the simulation needs no count of its own."""
        self.assertLess(FLIGHT_SECONDS, MAX_BALLS_PER_SEAT * SHOT_COOLDOWN)
        match = Match()
        most = 0
        for _ in range(FLIGHT_TICKS * 2):
            most = max(most, len(match.play(TAP).balls))
        self.assertLessEqual(most, MAX_BALLS_PER_SEAT)


class ScoreTest(unittest.TestCase):
    def test_the_score_is_each_seats_share_of_the_floor_in_percent(self) -> None:
        match = Match()
        match.play(TAP)
        landed = match.play(IDLE, FLIGHT_TICKS - 1)
        painted = landed.floor.count(paint_of(0))
        self.assertGreater(painted, 0)
        self.assertEqual(landed.score, (painted * PERCENT_MAX // CELLS, 0))

    def test_paint_over_the_other_seats_takes_its_cells(self) -> None:
        """Seat 1 charges three quarters (320 world units) and lands where a tap of seat 0 lands next.
        Seat 0's splat takes every cell it covers; seat 1 keeps the cells its drops painted, which
        are past the splat's edge. Seat 0's own drops are still in the air."""
        match = Match()
        x, y = START[0][0] + MIN_RANGE, START[0][1]
        match.play((PlayerIntent(), PlayerIntent(charging=True)), THREE_QUARTERS_TICKS)
        match.play((PlayerIntent(), PlayerIntent(released=True)))
        match.play(IDLE, FLIGHT_TICKS - 1)
        right_painted = match.play(IDLE, DROP_FLIGHT_TICKS)  # the splat and its drops
        self.assertEqual(right_painted.floor[cell_at(x, y)], paint_of(1))
        match.play(TAP)
        left_painted = match.play(IDLE, FLIGHT_TICKS - 1)
        for cell, (before, after) in enumerate(zip(right_painted.floor, left_painted.floor)):
            row, column = divmod(cell, COLUMNS)
            covered = math.hypot((column + 0.5) * CELL_SIZE - x, (row + 0.5) * CELL_SIZE - y) <= SPLAT_RADIUS
            self.assertEqual(after, paint_of(0) if covered else before, cell)
        kept = left_painted.floor.count(paint_of(1))
        self.assertGreater(kept, 0)
        self.assertEqual(
            left_painted.score, (left_painted.floor.count(paint_of(0)) * PERCENT_MAX // CELLS, kept * PERCENT_MAX // CELLS)
        )


class EndTest(unittest.TestCase):
    def test_the_time_runs_down_one_tick_at_a_time(self) -> None:
        self.assertEqual(Match().play(IDLE, 3).ticks_left, MATCH_TICKS - 3)

    def test_the_match_lasts_sixty_seconds(self) -> None:
        self.assertEqual(MATCH_TICKS, 60 * TICK_RATE)

    def test_at_the_end_the_larger_area_wins(self) -> None:
        match = Match()
        match.play(TAP)
        state = match.play(IDLE, MATCH_TICKS - 1)
        self.assertEqual((state.ticks_left, state.outcome), (0, Outcome.SEAT_0_WON))

    def test_at_the_end_a_bare_floor_is_a_draw(self) -> None:
        self.assertIs(Match().play(IDLE, MATCH_TICKS).outcome, Outcome.DRAW)

    def test_after_the_end_nothing_moves(self) -> None:
        match = Match()
        ended = match.play(IDLE, MATCH_TICKS)
        later = match.play(_intents(move_x=1.0, released=True), 10)
        self.assertEqual(
            (later.players, later.balls, later.floor, later.ticks_left), (ended.players, ended.balls, ended.floor, 0)
        )

    def test_one_intent_per_seat(self) -> None:
        with self.assertRaises(ValueError):
            PaintSimulation().update(1, tuple(PlayerIntent() for _ in range(PLAYERS + 1)), DT)



class PickupTest(unittest.TestCase):
    def _take(self, match: Match, towards: tuple[float, float]) -> PaintState:
        """Seat 0 walks straight to `towards` until the pick-up there is taken."""
        for _ in range(3 * TICK_RATE):
            player = match.state.players[0]
            dx, dy = towards[0] - player.x, towards[1] - player.y
            reach = math.hypot(dx, dy) or 1.0
            state = match.play(_intents(move_x=dx / reach, move_y=dy / reach))
            if state.pickup is None:
                return state
        raise AssertionError("the pick-up was never taken")

    def test_a_pick_up_shows_at_the_first_spot_when_its_time_comes(self) -> None:
        match = Match()
        self.assertIsNone(match.play(IDLE, PICKUP_TICKS - 1).pickup)
        x, y = SHOTS.spots[0]
        self.assertEqual(match.play(IDLE).pickup, PickupState(FAST.kind, round(x), round(y)))

    def test_walking_over_it_gives_its_shot_for_a_while(self) -> None:
        match = Match()
        match.play(IDLE, PICKUP_TICKS)
        taken = self._take(match, SHOTS.spots[0])
        player = taken.players[0]
        self.assertLessEqual(math.hypot(player.x - SHOTS.spots[0][0], player.y - SHOTS.spots[0][1]), PICKUP_REACH)
        self.assertEqual(player.shot, FAST.kind)
        self.assertEqual(taken.players[1].shot, USUAL.kind)
        self.assertEqual(match.play(IDLE, LASTS_TICKS - 1).players[0].shot, FAST.kind)
        self.assertEqual(match.play(IDLE, 2).players[0].shot, USUAL.kind)

    def test_the_next_pick_up_is_the_next_kind_at_the_next_spot(self) -> None:
        match = Match()
        match.play(IDLE, PICKUP_TICKS)
        self._take(match, SHOTS.spots[0])
        x, y = SHOTS.spots[1]
        self.assertEqual(match.play(IDLE, PICKUP_TICKS).pickup, PickupState(WIDE.kind, round(x), round(y)))

    def test_a_fast_shot_lands_sooner_and_paints_less(self) -> None:
        match = Match()
        match.play(IDLE, PICKUP_TICKS)
        self._take(match, SHOTS.spots[0])
        shot = match.play(TAP)
        self.assertEqual(shot.balls[0].kind, FAST.kind)
        landed = match.play(IDLE, math.ceil(FAST.flight_seconds * TICK_RATE) - 1)
        self.assertIn(PaintEvent.SPLAT, landed.events)
        self.assertLess(FAST.flight_seconds, USUAL.flight_seconds)
        self.assertEqual(len(landed.drops), len(FAST.directions))

    def test_a_wide_shot_paints_more_than_the_usual_one(self) -> None:
        usual = Match()
        usual.play(TAP)
        usual_cells = usual.play(IDLE, FLIGHT_TICKS - 1).floor.count(paint_of(0))
        match = Match()
        match.play(IDLE, PICKUP_TICKS)
        self._take(match, SHOTS.spots[0])
        match.play(IDLE, PICKUP_TICKS)
        self._take(match, SHOTS.spots[1])
        self.assertEqual(match.state.players[0].shot, WIDE.kind)
        before = match.state.floor.count(paint_of(0))
        match.play(TAP)
        landed = match.play(IDLE, math.ceil(WIDE.flight_seconds * TICK_RATE) - 1)
        self.assertIn(PaintEvent.SPLAT, landed.events)
        self.assertGreater(landed.floor.count(paint_of(0)) - before, usual_cells)


BLOCKED_SEED: int = 5  # a block from x 260 to 340 and y 260 to 320: in front of seat 0, where a tap lands
BLOCK_LEFT: float = 260.0


class ArenaTest(unittest.TestCase):
    def test_the_state_carries_the_seed(self) -> None:
        self.assertEqual(Match().state.seed, OPEN_SEED)
        self.assertEqual(Match(BLOCKED_SEED).state.seed, BLOCKED_SEED)

    def test_the_test_seed_has_its_block_where_the_tests_need_it(self) -> None:
        arena = generate_arena(BLOCKED_SEED)
        self.assertTrue(arena.blocked[cell_at(START[0][0] + MIN_RANGE, START[0][1])])
        self.assertFalse(any(arena.blocked[cell_at(x, START[0][1])] for x in range(0, int(BLOCK_LEFT), 10)))

    def test_a_player_stops_against_a_block(self) -> None:
        walked = Match(BLOCKED_SEED).play(_intents(move_x=1.0), TICK_RATE)
        self.assertLessEqual(walked.players[0].x, BLOCK_LEFT - PLAYER_RADIUS + 1.0)
        self.assertGreater(Match().play(_intents(move_x=1.0), TICK_RATE).players[0].x, BLOCK_LEFT)  # open arena

    def test_paint_never_covers_a_block(self) -> None:
        arena = generate_arena(BLOCKED_SEED)
        match = Match(BLOCKED_SEED)
        match.play(TAP)
        landed = match.play(IDLE, FLIGHT_TICKS - 1)
        self.assertIn(PaintEvent.SPLAT, landed.events)
        dripped = match.play(IDLE, DROP_FLIGHT_TICKS)
        for state in (landed, dripped):
            self.assertGreater(state.floor.count(paint_of(0)), 0)
            for cell, blocked in enumerate(arena.blocked):
                if blocked:
                    self.assertEqual(state.floor[cell], NO_PAINT, cell)

    def test_the_share_counts_only_the_floor_that_can_be_painted(self) -> None:
        arena = generate_arena(BLOCKED_SEED)
        self.assertLess(arena.paintable, CELLS)
        match = Match(BLOCKED_SEED)
        match.play(TAP)
        landed = match.play(IDLE, FLIGHT_TICKS - 1)
        self.assertEqual(landed.score, (landed.floor.count(paint_of(0)) * PERCENT_MAX // arena.paintable, 0))

if __name__ == "__main__":
    unittest.main()
