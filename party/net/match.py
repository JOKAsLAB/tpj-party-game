"""The match number that starts every datagram, the guest's commands and the host's states (ADR 0026, ADR 0027)."""

import struct

MATCH_HEADER: struct.Struct = struct.Struct("!B")  # the match number, first in every datagram
MATCH_NUMBERS: int = 256**MATCH_HEADER.size  # all that the header holds: 0 to 255 in one byte


def match_header(match_number: int) -> bytes:
    """The match number in bytes, to start every datagram of that match, both ways. After a
    rematch, ticks start again from 0, so the tick alone cannot tell a late datagram from the match
    before. The lobby must give each match a number different from the one before, in a new room too."""
    if not 0 <= match_number < MATCH_NUMBERS:
        raise ValueError(f"match number must be in [0, {MATCH_NUMBERS - 1}], got {match_number}")
    return MATCH_HEADER.pack(match_number)
