"""Lines centred on a backdrop, as a branch of the scene graph: the look of the menus and of the
HUD's result."""

from collections.abc import Sequence

from party.ui.node import BoxNode, Colour, ImageNode


def centred(outer: int, inner: int) -> int:
    """How far from the start of `outer` pixels a thing of `inner` pixels starts, to sit in the
    middle. Integer division rounds down, as pygame does with a positive fraction of a pixel (a
    negative one it cuts toward zero)."""
    return (outer - inner) // 2


def column(lines: Sequence[ImageNode], gap: int, padding: int, colour: Colour, min_width: int = 0) -> BoxNode:
    """Scene graph (P9 p.16): `lines` stacked top to bottom, `gap` pixels apart, each centred
    across a backdrop with `padding` pixels around them. The backdrop is as wide as the widest
    line, or `min_width` if wider (room for a menu's marker). The lines become the backdrop's
    children, placed relative to it, so moving the backdrop moves them all."""
    if not lines:
        raise ValueError("a column needs at least one line")
    width = max(min_width, *(line.size[0] for line in lines)) + 2 * padding
    height = sum(line.size[1] for line in lines) + gap * (len(lines) - 1) + 2 * padding
    box = BoxNode((width, height), colour)
    top = padding
    for line in lines:
        line.offset = (centred(width, line.size[0]), top)
        box.add(line)
        top += line.size[1] + gap
    return box
