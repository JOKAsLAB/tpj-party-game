"""The menu's key codes as an NDFA (P5 pp.11-13): words typed on the main menu, some with a
prefix in common, recognised by simulating the automaton with the set of the states it can be in.
Pure Python, so the automaton is tested without pygame; the main menu's screen hands it the keys."""

import string
from collections.abc import Iterable
from typing import NamedTuple

OTHER_KEY: str = "?"  # the symbol of every key that is not a letter: Esc, the arrows, Enter
ALPHABET: frozenset[str] = frozenset(string.ascii_lowercase) | {OTHER_KEY}  # Σ (P5 p.7)


class CodeState(NamedTuple):
    """A state of the NDFA: `matched` letters of `code` typed in a row. Each code has a branch of
    its own, so two codes with a prefix in common have two states for it, one in each branch."""

    code: str
    matched: int


START: CodeState = CodeState("", 0)  # q0: no letter of any code typed yet


def build_transitions(codes: Iterable[str]) -> dict[tuple[CodeState, str], frozenset[CodeState]]:
    """δ as a table whose cells are sets of states (P5 p.12). q0 goes back to itself on every
    symbol, so a code can start on any key; on a code's first letter it also starts that code's
    branch, so the cell of a first letter holds q0 and one state per code that starts with it:
    zero, one or several next states for the same pair is what makes the automaton
    nondeterministic (P5 p.11). Inside a branch only the code's next letter goes on; the pairs not
    in the table lead to no state, and that path dies."""
    words = tuple(codes)
    table: dict[tuple[CodeState, str], frozenset[CodeState]] = {
        (START, symbol): frozenset({START} | {CodeState(code, 1) for code in words if code[0] == symbol})
        for symbol in ALPHABET
    }
    for code in words:
        for matched in range(1, len(code)):
            table[(CodeState(code, matched), code[matched])] = frozenset({CodeState(code, matched + 1)})
    return table


def check_codes(codes: Iterable[str]) -> tuple[str, ...]:
    """The codes, if each is a word of small letters and none repeats; raises ValueError if not."""
    words = tuple(codes)
    for code in words:
        if not code or not set(code) <= set(string.ascii_lowercase):
            raise ValueError(f"a code is a word of small letters a to z; got {code!r}")
    if len(set(words)) != len(words):
        raise ValueError(f"every code once; got {words}")
    return words


class CodeRecogniser:
    """NDFA (P5 pp.11-13), simulated with the set of states it can be in, as the worked trace of
    p.13 does: each symbol takes every active state through δ, and the union of where they go is
    the new set. A code is recognised when its accepting state, all its letters typed, is in the
    set (F, P5 p.7). The set always holds q0, so a wrong letter never needs a reset: the codes
    still possible stay, and a new one may start on the same key."""

    __slots__ = ("_codes", "_table", "_active")

    def __init__(self, codes: Iterable[str]) -> None:
        self._codes: tuple[str, ...] = check_codes(codes)
        self._table: dict[tuple[CodeState, str], frozenset[CodeState]] = build_transitions(self._codes)
        self._active: frozenset[CodeState] = frozenset({START})

    @property
    def codes(self) -> tuple[str, ...]:
        return self._codes

    @property
    def active(self) -> frozenset[CodeState]:
        """The states the NDFA can be in after the symbols read so far."""
        return self._active

    def reset(self) -> None:
        """Back to {q0}, as if no key had been typed."""
        self._active = frozenset({START})

    def read(self, symbol: str) -> tuple[str, ...]:
        """Read one symbol of Σ and return the codes it completed, usually none and at most one
        unless a code ends another. A complete code's state has no way on, so it leaves the set on
        the next symbol, and the code is recognised once per time it is typed."""
        if symbol not in ALPHABET:
            raise ValueError(f"{symbol!r} is not in the alphabet: a small letter, or {OTHER_KEY!r} for any other key")
        self._active = frozenset().union(*(self._table.get((state, symbol), frozenset()) for state in self._active))
        return tuple(code for code in self._codes if CodeState(code, len(code)) in self._active)
