"""WCAG 2.x contrast, for the tests that check a sign stands out against what it is drawn on."""

GRAPHICS_CONTRAST: float = 3.0  # WCAG 2.x, 1.4.11: the least contrast for a graphic the player needs


def _linear(channel: int) -> float:
    """An sRGB channel, 0 to 255, back to linear light (WCAG 2.x, relative luminance)."""
    share = channel / 255
    return share / 12.92 if share <= 0.03928 else ((share + 0.055) / 1.055) ** 2.4


def contrast(first: tuple[int, ...], second: tuple[int, ...]) -> float:
    """The WCAG 2.x contrast ratio of two colours, from 1:1 to 21:1; an alpha after RGB is ignored."""
    lighter, darker = sorted(
        (0.2126 * _linear(r) + 0.7152 * _linear(g) + 0.0722 * _linear(b) for r, g, b, *_ in (first, second)),
        reverse=True,
    )
    return (lighter + 0.05) / (darker + 0.05)
