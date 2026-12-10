"""The look of every menu: its title and lines on a dark backdrop, as a branch of the scene graph
(P9 p.16), with the chosen line lit and marked."""

from collections.abc import Sequence

import pygame

from party.core.hud import BACKDROP_COLOUR, TEXT_COLOUR, Colour
from party.ui.node import BoxNode, ImageNode
from party.ui.panel import centred, column

TITLE_SIZE: int = 72  # pixels: the default font's height for a menu's title
ITEM_SIZE: int = 48  # pixels: the default font's height for each option, readable from the sofa
LINE_GAP: int = 12  # pixels between two lines of a menu
MARKER: str = ">"  # on the left of the chosen option, so the choice does not rest on colour alone
MARKER_GAP: int = 16  # pixels between the marker and its option
PANEL_PADDING: int = 32  # pixels of backdrop around a menu's lines
CHOSEN_COLOUR: Colour = (255, 210, 90)


class MenuPanel:
    """The look of every menu, as a branch of the scene graph (P9 p.16): the title and the lines
    stacked on a dark backdrop, which is the branch's root. The first `choices` lines can be
    chosen: all of them with None, none with 0. Each of those has two images, rendered once, one
    plain and one in the chosen colour. The chosen line shows the second and holds the marker as
    its child, on its left, so choosing another line swaps two images and moves the marker to
    another parent, and the tree places it: nothing is rendered. The backdrop leaves room for the
    marker on both sides of the widest line, so the lines stay centred and the choice moves nothing
    else. pygame makes a new surface for every text it renders, so a panel is made once per menu,
    or when a screen's lines change, never on every frame."""

    __slots__ = ("_node", "_lines", "_plain", "_lit", "_marker", "_chosen")

    def __init__(self, title: str | None, lines: Sequence[str], choices: int | None = None) -> None:
        count = len(lines) if choices is None else choices
        if not lines or not 0 <= count <= len(lines):
            raise ValueError(f"a panel needs a line, and 0 to {len(lines)} of them to choose; got {choices}")
        pygame.font.init()  # safe to call again; the menu may be made before pygame.init()
        title_font = pygame.font.Font(None, TITLE_SIZE)
        item_font = pygame.font.Font(None, ITEM_SIZE)
        self._plain: tuple[pygame.Surface, ...] = tuple(item_font.render(line, True, TEXT_COLOUR) for line in lines)
        self._lit: tuple[pygame.Surface, ...] = tuple(
            item_font.render(line, True, CHOSEN_COLOUR) for line in lines[:count]
        )
        self._lines: tuple[ImageNode, ...] = tuple(ImageNode(image) for image in self._plain)
        marker = item_font.render(MARKER, True, CHOSEN_COLOUR)
        self._marker: ImageNode = ImageNode(marker, (-MARKER_GAP - marker.get_width(), 0))  # left of its line
        heading = () if title is None else (ImageNode(title_font.render(title, True, TEXT_COLOUR)),)
        lines_width = max(image.get_width() for image in self._plain) + 2 * (marker.get_width() + MARKER_GAP)
        self._node: BoxNode = column((*heading, *self._lines), LINE_GAP, PANEL_PADDING, BACKDROP_COLOUR, lines_width)
        self._chosen: int | None = None  # None while no line is chosen
        if count:
            self.choose(0)

    @property
    def node(self) -> BoxNode:
        """The branch's root, the backdrop: placing it places the whole panel."""
        return self._node

    @property
    def lines(self) -> tuple[ImageNode, ...]:
        """The nodes of the lines, top to bottom, without the title."""
        return self._lines

    @property
    def marker(self) -> ImageNode:
        return self._marker

    def choose(self, index: int) -> None:
        """Makes line `index` the chosen one. With no line to choose, there is none to make, and
        this does nothing."""
        if not self._lit or index == self._chosen:
            return
        if not 0 <= index < len(self._lit):
            raise ValueError(f"only lines 0 to {len(self._lit) - 1} can be chosen; got {index}")
        if self._chosen is not None:
            self._lines[self._chosen].image = self._plain[self._chosen]
        line = self._lines[index]
        line.image = self._lit[index]
        line.add(self._marker)  # leaves the line it was on
        self._chosen = index


def draw_panel(surface: pygame.Surface, panel: MenuPanel, top: int) -> None:
    """Draws `panel` centred across `surface`, `top` pixels down: the screen places the panel's
    root, and the tree places the rest."""
    node = panel.node
    node.offset = (centred(surface.get_width(), node.size[0]), top)
    node.draw(surface)
