"""Draws the game's pictures and saves them as PNG in party/assets/images/, where load_images reads
them (ADR 0060): the menus' background, one avatar per seat and the sheet of a hit's spark. They are
drawn by code, with no image from anyone else, and come out the same on every run: the random
choices come from a fixed seed. The smooth scaling uses pygame's plain C version and not the one for
the processor's vector instructions, which might round differently on another processor; on PC 1
the two gave the same bytes, so this is a precaution, checked on that PC only. A test checks the
saved files against what this draws.

Each picture is drawn SUPERSAMPLE times bigger and scaled down with `smoothscale`, which averages
each block of pixels into one: a pixel that an edge crosses comes out partly covered, so the edges
are soft and, on the transparent pictures, half see-through (antialiasing by supersampling). The
average takes the colour of the transparent pixels too, so they hold the colour of what is drawn on
them, at alpha 0, and the edges do not darken.

Run from the repository root: python -m tools.make_images
"""

import math
import random
from collections.abc import Callable
from pathlib import Path
from typing import Literal

import pygame

from party.app import WINDOW_SIZE
from party.core.data import Colour
from party.core.images import (
    AVATAR_FILES,
    IMAGES_DIR,
    MENU_BACKGROUND_FILE,
    SPARK_FRAME_COUNT,
    SPARK_FRAME_SIZE,
    SPARK_SHEET_FILE,
)
from party.minigames.hockey.renderer import PLAYER_COLOURS

type Point = tuple[float, float]
type Rgba = tuple[int, int, int, int]

SEED: int = 49  # any fixed number gives the same pictures on every run: this is the issue's
SUPERSAMPLE: int = 4  # each picture is drawn this many times bigger, then scaled down
SCALE_BACKEND: Literal["GENERIC"] = "GENERIC"  # smoothscale's plain C version, the same on every processor

BACKGROUND_TOP: Colour = (30, 36, 48)
BACKGROUND_BOTTOM: Colour = (12, 14, 20)  # the menus' plain colour, (20, 24, 32), sits between the two
BACKGROUND_RING: Rgba = (255, 255, 255, 16)  # white at 16 of 255 over the gradient: seen, never read
BACKGROUND_RINGS: int = 28
BACKGROUND_RING_RADII: tuple[int, int] = (8, 56)  # pixels: the smallest ring and the biggest
BACKGROUND_RING_WIDTH: int = 2  # pixels

AVATAR_SIZE: int = 48  # pixels, square: two thirds of the score's height (SCORE_SIZE, 72)
AVATAR_RADIUS: float = 20.0  # pixels from the centre to the shape's edge, leaving room for the shadow
AVATAR_OUTLINE: Colour = (10, 12, 16)  # the HUD's backdrop colour: the mark reads over ice, paint and sand
AVATAR_OUTLINE_WIDTH: float = 3.0  # pixels
AVATAR_SHADOW: Rgba = (0, 0, 0, 90)
AVATAR_SHADOW_OFFSET: float = 2.0  # pixels down and to the right
AVATAR_MARK: Colour = (245, 245, 245)  # the HUD's text colour
AVATAR_MARK_SCALE: float = 0.35  # the inner mark's size, of the shape's
SQUARE_CORNERS: int = 4  # the diamond is a square on its corner

SPARK_CORE: Colour = (255, 255, 255)
SPARK_STREAK: Colour = (255, 214, 120)  # pale gold: stands out on the dark ice and is neither player's colour
SPARK_CLEAR: Rgba = (255, 234, 187, 0)  # the sheet's transparent pixels: between the core and the streaks
STAR_TIPS: int = 4  # each of the flash's two stars
SPARK_FLASH_TIP: float = 27.0  # pixels from the centre to the tips of the flash's star
SPARK_FLASH_WAIST: float = 7.0  # pixels from the centre to the star's waist, between two tips
SPARK_FLASH_INNER: float = 0.55  # the second star, turned 45 degrees, at this share of the first
SPARK_FLASH_CORE: float = 7.0  # pixels: the white disc at the flash's centre
SPARK_STREAKS: int = 8
SPARK_JITTER: float = math.radians(18.0)  # each streak turns up to this much off the even spread
SPARK_STREAK_SPREAD: float = 0.35  # and is up to this share longer or shorter than the others
SPARK_STREAK_START: tuple[float, float] = (6.0, 20.0)  # pixels from the centre to a streak's base: after the flash, at the end
SPARK_STREAK_LENGTH: tuple[float, float] = (18.0, 6.0)  # pixels from the base to the tip
SPARK_STREAK_WIDTH: tuple[float, float] = (3.0, 1.0)  # pixels across the base
SPARK_STREAK_ALPHA: tuple[int, int] = (255, 60)
SPARK_RING_RADIUS: tuple[float, float] = (16.0, 30.0)  # pixels: outside the streaks' bases, so it never reads as their hub
SPARK_RING_WIDTH: float = 1.5  # pixels
SPARK_RING_ALPHA: tuple[int, int] = (140, 0)
SPARK_CORE_RADIUS: tuple[float, float] = (5.0, 0.0)  # pixels: the core shrinks to nothing
MIN_RADIUS: float = 0.5  # pixels: a shape smaller than this is not drawn


def _lerp(ends: tuple[float, float], t: float) -> float:
    return ends[0] + (ends[1] - ends[0]) * t


def _towards(centre: Point, angle: float, distance: float) -> Point:
    return centre[0] + math.cos(angle) * distance, centre[1] + math.sin(angle) * distance


def _shrunk(big: pygame.Surface, size: tuple[int, int]) -> pygame.Surface:
    """`big` scaled down to `size` with SCALE_BACKEND; the backend before is put back after."""
    before = pygame.transform.get_smoothscale_backend()
    pygame.transform.set_smoothscale_backend(SCALE_BACKEND)
    try:
        return pygame.transform.smoothscale(big, size)
    finally:
        pygame.transform.set_smoothscale_backend(before)


def draw_menu_background() -> pygame.Surface:
    """The menus' background, as big as the window and with no transparency: a gradient, dark at the
    bottom, with faint rings, the circle being the shape the three minigames share (the puck, the
    paint balls, the petanque balls). The panels' text stays on its own backdrop."""
    rng = random.Random(SEED)
    width, height = WINDOW_SIZE[0] * SUPERSAMPLE, WINDOW_SIZE[1] * SUPERSAMPLE
    big = pygame.Surface((width, height))
    for y in range(height):
        t = y / (height - 1)
        colour = tuple(round(top + (bottom - top) * t) for top, bottom in zip(BACKGROUND_TOP, BACKGROUND_BOTTOM))
        pygame.draw.line(big, colour, (0, y), (width - 1, y))
    rings = pygame.Surface((width, height), pygame.SRCALPHA)
    rings.fill((*BACKGROUND_RING[:3], 0))
    for _ in range(BACKGROUND_RINGS):
        radius = rng.randint(*BACKGROUND_RING_RADII) * SUPERSAMPLE
        centre = rng.randint(0, width), rng.randint(0, height)
        pygame.draw.circle(rings, BACKGROUND_RING, centre, radius, BACKGROUND_RING_WIDTH * SUPERSAMPLE)
    big.blit(rings, (0, 0))
    return _shrunk(big, WINDOW_SIZE)


def _circle(surface: pygame.Surface, colour: Colour | Rgba, centre: Point, radius: float) -> None:
    pygame.draw.circle(surface, colour, centre, radius)


def _diamond(surface: pygame.Surface, colour: Colour | Rgba, centre: Point, radius: float) -> None:
    """A square on its corner, `radius` from the centre to each corner. Its edges are nearer the
    centre than a circle's, by a factor of the square root of 2, so it is drawn that much bigger to
    weigh as much as the circle."""
    reach = radius * math.sqrt(2)
    corners = [_towards(centre, math.tau / SQUARE_CORNERS * corner, reach) for corner in range(SQUARE_CORNERS)]
    pygame.draw.polygon(surface, colour, corners)


AVATAR_SHAPES: tuple[Callable[[pygame.Surface, Colour | Rgba, Point, float], None], ...] = (  # one per seat
    _circle, _diamond,
)


def draw_avatar(seat: int) -> pygame.Surface:
    """The mark of the player in `seat`: a shape of its own, so the colour is never the only sign,
    with a shadow, a dark outline, the player's colour and a white mark in the middle of the same
    shape. Transparent around it, with alpha per pixel: the shadow is half see-through."""
    shape = AVATAR_SHAPES[seat]
    size = AVATAR_SIZE * SUPERSAMPLE
    big = pygame.Surface((size, size), pygame.SRCALPHA)
    big.fill((*AVATAR_OUTLINE, 0))
    centre = size / 2 - AVATAR_SHADOW_OFFSET * SUPERSAMPLE / 2, size / 2 - AVATAR_SHADOW_OFFSET * SUPERSAMPLE / 2
    radius = AVATAR_RADIUS * SUPERSAMPLE
    shadow = centre[0] + AVATAR_SHADOW_OFFSET * SUPERSAMPLE, centre[1] + AVATAR_SHADOW_OFFSET * SUPERSAMPLE
    shape(big, AVATAR_SHADOW, shadow, radius)
    shape(big, AVATAR_OUTLINE, centre, radius)
    shape(big, PLAYER_COLOURS[seat], centre, radius - AVATAR_OUTLINE_WIDTH * SUPERSAMPLE)
    shape(big, AVATAR_MARK, centre, radius * AVATAR_MARK_SCALE)
    return _shrunk(big, (AVATAR_SIZE, AVATAR_SIZE))


def _star(surface: pygame.Surface, centre: Point, tip: float, waist: float, turn: float) -> None:
    """A white star of STAR_TIPS tips, `tip` from the centre, with its waist `waist` from it: the
    outline goes from a tip to a waist and on, so it has twice as many points as tips."""
    points = [
        _towards(centre, turn + math.pi / STAR_TIPS * step, tip if step % 2 == 0 else waist)
        for step in range(2 * STAR_TIPS)
    ]
    pygame.draw.polygon(surface, SPARK_CORE, points)


def _flash(surface: pygame.Surface, centre: Point) -> None:
    """The first frame: a white star, a smaller one turned half the way between two tips (45
    degrees) and a white disc."""
    tip, waist = SPARK_FLASH_TIP * SUPERSAMPLE, SPARK_FLASH_WAIST * SUPERSAMPLE
    _star(surface, centre, tip, waist, 0.0)
    _star(surface, centre, tip * SPARK_FLASH_INNER, waist, math.pi / STAR_TIPS)
    pygame.draw.circle(surface, SPARK_CORE, centre, SPARK_FLASH_CORE * SUPERSAMPLE)


def _burst(surface: pygame.Surface, centre: Point, t: float, streaks: list[tuple[float, float]]) -> None:
    """A frame after the flash, `t` from 0 (the first) to 1 (the last): a thin ring spreads and
    fades, the streaks fly out, shorten and fade, and the white core shrinks."""
    ring_alpha = round(_lerp(SPARK_RING_ALPHA, t))
    if ring_alpha > 0:
        ring_width = max(1, round(SPARK_RING_WIDTH * SUPERSAMPLE))
        pygame.draw.circle(
            surface, (*SPARK_CORE, ring_alpha), centre, _lerp(SPARK_RING_RADIUS, t) * SUPERSAMPLE, ring_width,
        )
    start = _lerp(SPARK_STREAK_START, t) * SUPERSAMPLE
    half_width = _lerp(SPARK_STREAK_WIDTH, t) * SUPERSAMPLE / 2
    colour = (*SPARK_STREAK, round(_lerp(SPARK_STREAK_ALPHA, t)))
    for angle, length in streaks:
        base = _towards(centre, angle, start)
        tip = _towards(centre, angle, start + _lerp(SPARK_STREAK_LENGTH, t) * length * SUPERSAMPLE)
        side = angle + math.pi / 2
        pygame.draw.polygon(surface, colour, [_towards(base, side, half_width), tip, _towards(base, side, -half_width)])
    core = _lerp(SPARK_CORE_RADIUS, t) * SUPERSAMPLE
    if core >= MIN_RADIUS * SUPERSAMPLE:
        pygame.draw.circle(surface, SPARK_CORE, centre, core)


def draw_spark_sheet() -> pygame.Surface:
    """The sheet of a hit's spark: SPARK_FRAME_COUNT square frames side by side, the flash first and
    then the burst. The streaks keep their directions and lengths from frame to frame, so each one
    flies straight out."""
    rng = random.Random(SEED)
    streaks = [
        (math.tau / SPARK_STREAKS * index + rng.uniform(-SPARK_JITTER, SPARK_JITTER),
         1.0 + rng.uniform(-SPARK_STREAK_SPREAD, SPARK_STREAK_SPREAD))
        for index in range(SPARK_STREAKS)
    ]
    frame = SPARK_FRAME_SIZE * SUPERSAMPLE
    big = pygame.Surface((frame * SPARK_FRAME_COUNT, frame), pygame.SRCALPHA)
    big.fill(SPARK_CLEAR)
    for index in range(SPARK_FRAME_COUNT):
        centre = index * frame + frame / 2, frame / 2
        if index == 0:
            _flash(big, centre)
        else:
            _burst(big, centre, (index - 1) / (SPARK_FRAME_COUNT - 2), streaks)
    return _shrunk(big, (SPARK_FRAME_SIZE * SPARK_FRAME_COUNT, SPARK_FRAME_SIZE))


def draw_pictures() -> dict[str, pygame.Surface]:
    """Every picture, by the name of its file."""
    pictures = {MENU_BACKGROUND_FILE: draw_menu_background(), SPARK_SHEET_FILE: draw_spark_sheet()}
    for seat, name in enumerate(AVATAR_FILES):
        pictures[name] = draw_avatar(seat)
    return pictures


def make_images(directory: Path) -> tuple[Path, ...]:
    """Draw every picture and save it as PNG in `directory`; the paths saved."""
    directory.mkdir(parents=True, exist_ok=True)
    saved: list[Path] = []
    for name, picture in draw_pictures().items():
        path = directory / name
        pygame.image.save(picture, path)
        saved.append(path)
    return tuple(saved)


def main() -> None:
    for path in make_images(IMAGES_DIR):
        width, height = pygame.image.load(path).get_size()
        print(f"{path.name}: {width}x{height}, {path.stat().st_size} bytes")


if __name__ == "__main__":
    main()
