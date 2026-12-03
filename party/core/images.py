"""The pictures the game draws from files, read once after the window opens, and the time of an
animation's frames (ADR 0060)."""

from pathlib import Path

import pygame

from party.core.services import Images, Spark

IMAGES_DIR: Path = Path(__file__).resolve().parent.parent / "assets" / "images"
MENU_BACKGROUND_FILE: str = "menu_background.png"
AVATAR_FILES: tuple[str, str] = ("avatar_0.png", "avatar_1.png")  # one per seat, in seat order
SPARK_SHEET_FILE: str = "spark_sheet.png"
SPARK_FRAME_SIZE: int = 64  # pixels: each frame of the sheet is a square this wide, side by side
SPARK_FRAME_COUNT: int = 6
SPARK_FRAME_SECONDS: float = 0.025  # each frame shows this long, so a spark lasts 0.15 s
SPARK_SCALES: dict[Spark, float] = {  # of the sheet's size: the player's hit is the bigger
    Spark.PADDLE: 1.25,  # 80 px: the paddle covers the side of it it hit from
    Spark.WALL: 1.0,  # 64 px: any smaller and the streaks hide under the 24 px puck
}


def slice_sheet(sheet: pygame.Surface, frame_width: int) -> tuple[pygame.Surface, ...]:
    """The frames of a sprite sheet laid side by side, each `frame_width` wide and as tall as the
    sheet. Each is a subsurface, which shares the sheet's pixels: cutting copies nothing."""
    height = sheet.get_height()
    count = sheet.get_width() // frame_width
    return tuple(sheet.subsurface((index * frame_width, 0, frame_width, height)) for index in range(count))


def frame_at(seconds: float, frame_seconds: float, count: int) -> int | None:
    """The frame of an animation of `count` frames, each shown `frame_seconds`, that shows `seconds`
    after it started; None before it starts and once it is over. Animation by time and not by the
    frames drawn: on a screen of 60 Hz or of 240 Hz it lasts the same."""
    if seconds < 0:
        return None
    index = int(seconds / frame_seconds)
    return index if index < count else None


class LoadedImages(Images):
    """The images service with the game's pictures, read from the PNG files: the provider that
    `run` hands to the Service Locator (P4 pp.36-37)."""

    __slots__ = ("_menu_background", "_avatars", "_sparks")

    def __init__(
        self, menu_background: pygame.Surface, avatars: tuple[pygame.Surface, pygame.Surface],
        sparks: dict[Spark, tuple[pygame.Surface, ...]],
    ) -> None:
        self._menu_background: pygame.Surface = menu_background
        self._avatars: tuple[pygame.Surface, pygame.Surface] = avatars
        self._sparks: dict[Spark, tuple[pygame.Surface, ...]] = sparks

    def menu_background(self) -> pygame.Surface | None:
        return self._menu_background

    def avatar(self, seat: int) -> pygame.Surface | None:
        return self._avatars[seat]

    def spark_frames(self, spark: Spark) -> tuple[pygame.Surface, ...]:
        return self._sparks[spark]


def _scaled(frames: tuple[pygame.Surface, ...], scale: float) -> tuple[pygame.Surface, ...]:
    """`frames` at `scale` of their size, scaled here, once, and never while the game draws."""
    if scale == 1.0:
        return frames
    size = round(frames[0].get_width() * scale), round(frames[0].get_height() * scale)
    return tuple(pygame.transform.smoothscale(frame, size) for frame in frames)


def load_images(directory: Path = IMAGES_DIR) -> LoadedImages:
    """Read the game's pictures, once, after `pygame.display.set_mode`. `convert` and
    `convert_alpha` turn each into the window's pixel format, so a blit copies with no conversion
    (PyGame 101 p.7). The background covers the whole window and has nothing to see through, so
    `convert`; the avatars and the sheet are transparent around their shapes, with alpha per pixel,
    so `convert_alpha` (ficha da UC: transparência)."""
    menu_background = pygame.image.load(directory / MENU_BACKGROUND_FILE).convert()
    first, second = (pygame.image.load(directory / name).convert_alpha() for name in AVATAR_FILES)
    sheet = pygame.image.load(directory / SPARK_SHEET_FILE).convert_alpha()
    frames = slice_sheet(sheet, SPARK_FRAME_SIZE)
    sparks = {spark: _scaled(frames, scale) for spark, scale in SPARK_SCALES.items()}
    return LoadedImages(menu_background, (first, second), sparks)
