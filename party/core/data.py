"""What the JSON data files share: fields that must be there, and colours. The hockey and the Pinta read them."""

from typing import Any

COLOUR_CHANNELS: int = 3  # red, green, blue
COLOUR_MAX: int = 255

Colour = tuple[int, int, int]


def field(fields: dict[str, Any], key: str) -> Any:
    """The value of `key`, or a ValueError that names it, instead of a bare KeyError."""
    if key not in fields:
        raise ValueError(f"missing field {key!r}")
    return fields[key]


def colour(name: str, value: Any) -> Colour:
    """Three numbers from 0 to 255, or a ValueError that names the kind it belongs to."""
    channels = tuple(int(channel) for channel in value)
    if len(channels) != COLOUR_CHANNELS or not all(0 <= channel <= COLOUR_MAX for channel in channels):
        raise ValueError(
            f"{name}: colour must be {COLOUR_CHANNELS} numbers in [0, {COLOUR_MAX}], got {channels}"
        )
    return channels[0], channels[1], channels[2]
