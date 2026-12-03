import unittest
from dataclasses import replace

import pygame

from party.minigames.paint.ai import AIPaths
from party.minigames.paint.arena import generate_arena
from party.minigames.paint.renderer import (
    BLOCK_COLOUR,
    BALL_LIFT,
    CLOCK_BOTTOM,
    CLOCK_SIZE,
    DEFAULT_PALETTE,
    FLOOR_COLOUR,
    FULL_DOT_COLOUR,
    PAINT_COLOURS,
    PALETTES,
    PLAYER_COLOURS,
    SHOT_RING_GAP,
    SHADOW_COLOUR,
    PaintPalette,
    PaintRenderer,
)
from party.minigames.paint.simulation import (
    ARENA_HEIGHT,
    ARENA_WIDTH,
    CELL_SIZE,
    PICKUP_RADIUS,
    START,
    PaintSimulation,
    landing_point,
)
from party.minigames.paint.player import PLAYER_RADIUS
from party.minigames.paint.shots import SHOTS
from party.minigames.paint.state import (
    CELLS,
    COLUMNS,
    FULL_CHARGE,
    NO_PAINT,
    BallState,
    DropState,
    PaintState,
    PickupState,
    paint_of,
)

WIDTH: int = int(ARENA_WIDTH)
HEIGHT: int = int(ARENA_HEIGHT)
PAINTED_CELL: int = 3 * COLUMNS + 5  # row 3, column 5: away from the players, the clock and the score
HALFWAY: float = 0.5  # alpha: a frame drawn halfway between two ticks
START_STATE: PaintState = PaintSimulation().initial_state()
GRAPHICS_CONTRAST: float = 3.0  # WCAG 2.x, 1.4.11: the least contrast for a graphic the player needs


def _linear(channel: int) -> float:
    """An sRGB channel, 0 to 255, back to linear light (WCAG 2.x, relative luminance)."""
    share = channel / 255
    return share / 12.92 if share <= 0.03928 else ((share + 0.055) / 1.055) ** 2.4


def _contrast(first: tuple[int, ...], second: tuple[int, ...]) -> float:
    """The WCAG 2.x contrast ratio of two colours, from 1:1 to 21:1."""
    lighter, darker = sorted(
        (0.2126 * _linear(r) + 0.7152 * _linear(g) + 0.0722 * _linear(b) for r, g, b, *_ in (first, second)),
        reverse=True,
    )
    return (lighter + 0.05) / (darker + 0.05)


def _centre(cell: int) -> tuple[int, int]:
    return int((cell % COLUMNS + 0.5) * CELL_SIZE), int((cell // COLUMNS + 0.5) * CELL_SIZE)


def _corner(cell: int) -> tuple[int, int]:
    return int(cell % COLUMNS * CELL_SIZE), int(cell // COLUMNS * CELL_SIZE)


def _floor(cell: int, paint: int) -> bytes:
    floor = bytearray(CELLS)
    floor[cell] = paint
    return bytes(floor)


def _frame(renderer: PaintRenderer, state: PaintState, previous: PaintState | None = None) -> pygame.Surface:
    surface = pygame.Surface((WIDTH, HEIGHT))
    renderer.draw(surface, state if previous is None else previous, state, HALFWAY)
    return surface


class PaintRendererTest(unittest.TestCase):
    def test_a_painted_cell_shows_its_seats_paint_and_a_bare_one_the_floor(self) -> None:
        state = replace(START_STATE, floor=_floor(PAINTED_CELL, paint_of(1)))
        frame = _frame(PaintRenderer(), state)
        self.assertEqual(frame.get_at(_centre(PAINTED_CELL))[:3], PAINT_COLOURS[paint_of(1)])
        self.assertEqual(frame.get_at(_centre(PAINTED_CELL + 1))[:3], FLOOR_COLOUR)

    def test_cells_of_one_ink_share_one_tile_with_its_speckles(self) -> None:
        floor = bytearray(_floor(PAINTED_CELL, paint_of(0)))
        floor[PAINTED_CELL + 2] = paint_of(0)
        frame = _frame(PaintRenderer(), replace(START_STATE, floor=bytes(floor)))
        size = int(CELL_SIZE)
        first, second = (
            frame.subsurface(pygame.Rect(_corner(cell), (size, size))) for cell in (PAINTED_CELL, PAINTED_CELL + 2)
        )
        self.assertEqual(pygame.image.tobytes(first, "RGB"), pygame.image.tobytes(second, "RGB"))
        colours = {first.get_at((x, y))[:3] for x in range(size) for y in range(size)}
        self.assertGreater(len(colours), 1)  # the ink's colour and its speckles

    def test_the_floor_follows_the_state_when_paint_changes_or_goes(self) -> None:
        renderer = PaintRenderer()
        _frame(renderer, replace(START_STATE, floor=_floor(PAINTED_CELL, paint_of(0))))
        taken = _frame(renderer, replace(START_STATE, tick=2, floor=_floor(PAINTED_CELL, paint_of(1))))
        self.assertEqual(taken.get_at(_centre(PAINTED_CELL))[:3], PAINT_COLOURS[paint_of(1)])
        rematch = _frame(renderer, START_STATE)  # a new match: the floor is bare again
        self.assertEqual(rematch.get_at(_centre(PAINTED_CELL))[:3], PAINT_COLOURS[NO_PAINT])

    def test_each_player_is_drawn_in_its_colour_where_it_stands(self) -> None:
        frame = _frame(PaintRenderer(), START_STATE)
        for seat, (x, y, _aim) in enumerate(START):
            with self.subTest(seat=seat):
                self.assertEqual(frame.get_at((int(x), int(y)))[:3], PLAYER_COLOURS[seat])

    def test_players_are_drawn_between_the_last_two_ticks(self) -> None:
        left, right = START_STATE.players
        moved = replace(START_STATE, tick=1, players=(replace(left, x=left.x + 2 * CELL_SIZE), right))
        frame = _frame(PaintRenderer(), moved, START_STATE)
        self.assertEqual(frame.get_at((int(left.x + CELL_SIZE), int(left.y)))[:3], PLAYER_COLOURS[0])

    def test_a_ball_in_the_air_casts_its_shadow_below_it(self) -> None:
        x, y, z = 400.0, 150.0, 60.0
        state = replace(START_STATE, balls=(BallState(0, x, y, z),))
        frame = _frame(PaintRenderer(), state)
        self.assertEqual(frame.get_at((int(x), int(y)))[:3], SHADOW_COLOUR)
        self.assertEqual(frame.get_at((int(x), int(y - z * BALL_LIFT)))[:3], PLAYER_COLOURS[0])

    def test_the_blocks_of_the_states_seed_are_drawn(self) -> None:
        seed = 5
        arena = generate_arena(seed)
        cell = next(cell for cell, blocked in enumerate(arena.blocked) if blocked)
        state = PaintSimulation(seed).initial_state()
        self.assertEqual(_frame(PaintRenderer(), state).get_at(_centre(cell))[:3], BLOCK_COLOUR)
        self.assertNotEqual(_frame(PaintRenderer(), START_STATE).get_at(_centre(cell))[:3], BLOCK_COLOUR)

    def test_a_drop_in_the_air_casts_its_shadow_below_it_too(self) -> None:
        x, y, z = 420, 130, 12
        state = replace(START_STATE, drops=(DropState(1, x, y, z),))
        frame = _frame(PaintRenderer(), state)
        self.assertEqual(frame.get_at((x, y))[:3], SHADOW_COLOUR)
        self.assertEqual(frame.get_at((x, int(y - z * BALL_LIFT)))[:3], PLAYER_COLOURS[1])

    def test_a_ball_is_as_big_as_its_kind_of_shot(self) -> None:
        usual, _fast, wide = SHOTS.prototypes
        x, y = 400, 150
        edge = round((usual.ball_radius + wide.ball_radius) / 2)  # outside the usual ball, inside the wide one
        for kind, colour in ((usual.kind, FLOOR_COLOUR), (wide.kind, PLAYER_COLOURS[0])):
            with self.subTest(kind=kind):
                frame = _frame(PaintRenderer(), replace(START_STATE, balls=(BallState(0, x, y, 0.0, kind),)))
                self.assertEqual(frame.get_at((x + edge, y))[:3], colour)

    def test_a_pick_up_shows_in_its_kinds_colour(self) -> None:
        fast = SHOTS.prototypes[1]
        frame = _frame(PaintRenderer(), replace(START_STATE, pickup=PickupState(fast.kind, 420, 130)))
        on_the_ring = 420 + round(PICKUP_RADIUS * 0.75), 130  # the middle is a hole of floor colour
        self.assertEqual(frame.get_at(on_the_ring)[:3], fast.colour)

    def test_a_player_holding_a_picked_up_shot_wears_its_colour(self) -> None:
        wide = SHOTS.prototypes[2]
        left, right = START_STATE.players
        x, y = int(left.x), int(left.y + PLAYER_RADIUS + SHOT_RING_GAP - 1)  # inside the ring, below: the aim points right
        plain = _frame(PaintRenderer(), START_STATE)
        holding = _frame(PaintRenderer(), replace(START_STATE, players=(replace(left, shot=wide.kind), right)))
        self.assertEqual(plain.get_at((x, y))[:3], FLOOR_COLOUR)
        self.assertEqual(holding.get_at((x, y))[:3], wide.colour)

    def test_a_full_charge_fills_the_middle_of_the_target_ring(self) -> None:
        left, right = START_STATE.players
        for charge, middle in ((FULL_CHARGE / 2, FLOOR_COLOUR), (FULL_CHARGE, FULL_DOT_COLOUR)):
            with self.subTest(charge=charge):
                player = replace(left, x=100.0, y=100.0, aim=0.0, charge=charge)  # aims along a bare row
                target_x, target_y = landing_point(player)
                frame = _frame(PaintRenderer(), replace(START_STATE, players=(player, right)))
                self.assertEqual(frame.get_at((round(target_x), round(target_y)))[:3], middle)

    def test_the_full_charge_dot_stands_out_on_every_paint_of_every_palette(self) -> None:
        left, right = START_STATE.players
        player = replace(left, x=100.0, y=100.0, aim=0.0, charge=FULL_CHARGE)
        target_x, target_y = landing_point(player)
        for name, palette in {"default": DEFAULT_PALETTE, **PALETTES}.items():
            renderer = PaintRenderer()
            renderer.use_palette(palette)
            for byte, paint in enumerate(palette.paints):
                with self.subTest(palette=name, byte=byte):
                    state = replace(START_STATE, players=(player, right), floor=bytes([byte]) * CELLS)
                    dot = _frame(renderer, state).get_at((round(target_x), round(target_y)))
                    self.assertGreaterEqual(_contrast(tuple(dot), paint), GRAPHICS_CONTRAST)

    def test_the_default_palette_is_the_usual_colours(self) -> None:
        self.assertEqual(PaintRenderer().palette, DEFAULT_PALETTE)
        self.assertEqual(DEFAULT_PALETTE, PaintPalette(PLAYER_COLOURS, PAINT_COLOURS))

    def test_every_palette_keeps_the_floor_and_tells_the_seats_apart(self) -> None:
        for name, palette in PALETTES.items():
            with self.subTest(palette=name):
                self.assertEqual(palette.paints[NO_PAINT], FLOOR_COLOUR)
                self.assertEqual(len(set(palette.paints)), len(palette.paints))
                self.assertEqual(len(set(palette.players)), len(palette.players))
                self.assertNotIn(SHOTS.prototypes[1].colour, palette.players)  # a pick-up ring stays its own
                self.assertNotIn(SHOTS.prototypes[2].colour, palette.players)

    def test_a_new_palette_paints_the_players_and_the_cells_already_painted(self) -> None:
        palette = PALETTES["coral"]
        renderer = PaintRenderer()
        state = replace(START_STATE, floor=_floor(PAINTED_CELL, paint_of(1)))
        _frame(renderer, state)  # the floor is drawn once with the usual paint
        renderer.use_palette(palette)
        frame = _frame(renderer, state)  # the same state: only the palette changed
        self.assertEqual(frame.get_at(_centre(PAINTED_CELL))[:3], palette.paints[paint_of(1)])
        self.assertEqual(frame.get_at(_centre(PAINTED_CELL + 1))[:3], FLOOR_COLOUR)
        for seat, (x, y, _aim) in enumerate(START):
            with self.subTest(seat=seat):
                self.assertEqual(frame.get_at((int(x), int(y)))[:3], palette.players[seat])

    def test_a_new_palette_paints_the_balls_too(self) -> None:
        x, y, z = 400.0, 150.0, 60.0
        renderer = PaintRenderer()
        renderer.use_palette(PALETTES["ciano"])
        frame = _frame(renderer, replace(START_STATE, balls=(BallState(1, x, y, z),)))
        self.assertEqual(frame.get_at((int(x), int(y - z * BALL_LIFT)))[:3], PALETTES["ciano"].players[1])

    def test_the_clock_shows_at_the_bottom(self) -> None:
        frame = _frame(PaintRenderer(), START_STATE)
        band = CLOCK_SIZE + CLOCK_BOTTOM  # the clock's height and its gap to the bottom
        bottom = frame.subsurface(pygame.Rect(WIDTH // 3, HEIGHT - band, WIDTH // 3, band))
        colours = {bottom.get_at((x, y))[:3] for x in range(bottom.get_width()) for y in range(bottom.get_height())}
        self.assertGreater(len(colours), 1)  # more than the bare floor

    def test_the_debug_view_draws_the_ais_path(self) -> None:
        paths = AIPaths()
        row = 3
        paths.cells[1] = [row * COLUMNS + column for column in range(5, 12)]
        between = (int(8.5 * CELL_SIZE), int((row + 0.5) * CELL_SIZE))  # on the line, between two centres
        renderer = PaintRenderer(paths)
        self.assertNotEqual(_frame(renderer, START_STATE).get_at(between)[:3], PLAYER_COLOURS[1])
        renderer.debug = True
        self.assertEqual(_frame(renderer, START_STATE).get_at(between)[:3], PLAYER_COLOURS[1])

    def test_the_debug_view_draws_more(self) -> None:
        renderer = PaintRenderer()
        plain = pygame.image.tobytes(_frame(renderer, START_STATE), "RGB")
        renderer.debug = True
        self.assertNotEqual(pygame.image.tobytes(_frame(renderer, START_STATE), "RGB"), plain)


if __name__ == "__main__":
    unittest.main()
