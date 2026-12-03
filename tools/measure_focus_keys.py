"""What the system sends to the game's window when it loses the focus with keys held, as in an
alt-tab: whether each key's KEYUP comes, in which frame and on which side of the focus loss. It
answers the question ADR 0010 left open (#48): the game's let_go drops a release queued in the
frame of the focus loss, but a KEYUP in an earlier frame would reach a tick first, and a charge
held through the alt-tab would throw.

Method. The game's window (open_window: the same vsync and frame cap) takes the events once a
frame, as party.app.run does, and logs every key going down or up and every focus loss and gain,
with the frame and the time that frame began. With nothing to simulate or draw, its frames are as
short as the game's can be; a game frame lasts as long or longer and takes in at least as many
events at once, so a KEYUP and its focus loss have more chances here to fall in different frames.
At a focus gain it also logs which of the player's keys pygame.key.get_pressed says are down. At
the end, for each focus loss, every key held at it, or let go up to LOOKBACK_MS before it, says in
which frame its KEYUP came, counted from the loss's frame, and whether it came before or after the
loss in the queue. It needs a real screen and someone at the keyboard: with SDL_VIDEODRIVER=dummy
the window never loses the focus.

Run from the repository root: python -m tools.measure_focus_keys
"""

import platform
import time
from collections.abc import Sequence
from dataclasses import astuple, dataclass
from enum import Enum

import pygame

from party.app import open_window
from party.core.keyboard import DEFAULT_BINDINGS

LOOKBACK_MS: float = 100.0  # a KEYUP this close before a focus loss is reported with it; a hand lets go earlier
END_KEY: int = pygame.K_ESCAPE
NO_KEY: int = pygame.K_UNKNOWN  # the key of a focus event, which has none
GAME_KEYS: tuple[int, ...] = astuple(DEFAULT_BINDINGS)  # the player's eight; hold_pressed asks about six of them
NS_PER_MS: int = 1_000_000
MS_PER_SECOND: int = 1_000
CAPTION: str = "measure_focus_keys: hold keys, switch window, come back; Esc ends"
INSTRUCTIONS: str = """Each try: hold the keys, leave the window, come back. Try:
  1. hold Space, alt-tab away, let go there, alt-tab back;
  2. hold D, alt-tab away and back still holding it, wait a second, then let go;
  3. hold W, click another window, click back here still holding it, wait a second, then let go;
  4. hold Space and D, click another window, click back here;
  5. hold Space, press the Windows key, click back here.
Esc on this window, or closing it, ends and prints the summary."""
NO_LOSS: str = "No focus loss seen: hold keys and leave the window before Esc."
EARLY: str = ("A KEYUP came in a frame before its focus loss. If the hand did not let go there, a charge "
              "held through the switch throws (ADR 0010).")
ON_TIME: str = ("No KEYUP came in a frame before its focus loss: let_go drops the release of a charge held "
                "through the switch, or no release reaches the keyboard (ADR 0010).")


class Kind(Enum):
    """The window events the probe logs, by the names pygame gives them."""

    DOWN = "KEYDOWN"
    UP = "KEYUP"
    FOCUS_LOST = "WINDOWFOCUSLOST"
    FOCUS_GAINED = "WINDOWFOCUSGAINED"


@dataclass(frozen=True, slots=True)
class Seen:
    """One event as the window took it: the frame, the milliseconds from the start to that frame,
    the key (NO_KEY for a focus event) and, for a focus gain, the game's keys that were down."""

    frame: int
    ms: float
    kind: Kind
    key: int = NO_KEY
    down: tuple[int, ...] = ()


@dataclass(frozen=True, slots=True)
class KeyUp:
    """Where the KEYUP of a key held at a focus loss came: `frames` after the loss's frame (0 in
    the same frame, negative before it, None if it never came), and whether it came before the
    loss in the queue."""

    key: int
    frames: int | None
    before_loss: bool


@dataclass(frozen=True, slots=True)
class FocusLoss:
    """A focus loss: its frame and the KEYUPs of the keys held at it."""

    frame: int
    key_ups: tuple[KeyUp, ...]


def focus_losses(log: Sequence[Seen], lookback_ms: float = LOOKBACK_MS) -> list[FocusLoss]:
    """For each focus loss in `log`, the keys held at it, or let go up to `lookback_ms` before it,
    and where each one's KEYUP came. The log is read in the order the window took it."""
    losses: list[FocusLoss] = []
    held: dict[int, None] = {}  # the keys down, in the order they went down
    let_go: dict[int, Seen] = {}  # the last KEYUP of each key
    for at, seen in enumerate(log):
        if seen.kind is Kind.DOWN:
            held[seen.key] = None
        elif seen.kind is Kind.UP:
            held.pop(seen.key, None)
            let_go[seen.key] = seen
        elif seen.kind is Kind.FOCUS_LOST:
            before = tuple(
                KeyUp(key, up.frame - seen.frame, True)
                for key, up in let_go.items()
                if key not in held and seen.ms - up.ms <= lookback_ms
            )
            after = tuple(_key_up_after(log, at, key) for key in held)
            losses.append(FocusLoss(seen.frame, before + after))
        elif seen.kind is Kind.FOCUS_GAINED:
            let_go.clear()  # every KEYUP so far belongs to the loss before, even with the next one close
    return losses


def _key_up_after(log: Sequence[Seen], at: int, key: int) -> KeyUp:
    """Where the first KEYUP of `key` after the focus loss at `at` came, if one did."""
    loss = log[at]
    for seen in log[at + 1:]:
        if seen.kind is Kind.UP and seen.key == key:
            return KeyUp(key, seen.frame - loss.frame, False)
    return KeyUp(key, None, False)


def early_key_ups(losses: Sequence[FocusLoss]) -> list[KeyUp]:
    """The KEYUPs that came in a frame before their focus loss: each one can reach a tick before
    the let_go does."""
    return [up for loss in losses for up in loss.key_ups if up.frames is not None and up.frames < 0]


def summary(losses: Sequence[FocusLoss]) -> str:
    """Each focus loss with its keys, then the verdict for the question of ADR 0010."""
    if not losses:
        return NO_LOSS
    lines: list[str] = []
    for loss in losses:
        lines.append(f"Focus lost in frame {loss.frame}:")
        lines.extend(f"  {line}" for line in [_describe(up) for up in loss.key_ups] or ["no key held"])
    lines.append(EARLY if early_key_ups(losses) else ON_TIME)
    return "\n".join(lines)


def _describe(up: KeyUp) -> str:
    """A key's KEYUP in words: which key, which side of the loss, and how many frames away."""
    name = pygame.key.name(up.key)
    if up.frames is None:
        return f"{name}: no KEYUP until the end"
    side = "before" if up.before_loss else "after"
    if up.frames == 0:
        return f"{name}: KEYUP {side} the loss, in the same frame"
    distance = "earlier" if up.frames < 0 else "later"
    return f"{name}: KEYUP {side} the loss, {abs(up.frames)} frame(s) {distance}"


def _seen(event: pygame.event.Event, frame: int, ms: float) -> Seen | None:
    """The event as the log keeps it; None for the events the probe does not log."""
    if event.type == pygame.KEYDOWN:
        return Seen(frame, ms, Kind.DOWN, event.key)
    if event.type == pygame.KEYUP:
        return Seen(frame, ms, Kind.UP, event.key)
    if event.type == pygame.WINDOWFOCUSLOST:
        return Seen(frame, ms, Kind.FOCUS_LOST)
    if event.type == pygame.WINDOWFOCUSGAINED:
        pressed = pygame.key.get_pressed()
        return Seen(frame, ms, Kind.FOCUS_GAINED, down=tuple(key for key in GAME_KEYS if pressed[key]))
    return None


def _line(seen: Seen) -> str:
    """One logged event as a console line, in columns: frame, seconds, kind, then the key or, at
    a focus gain, the player's keys that are down."""
    when = f"frame {seen.frame:>6}  {seen.ms / MS_PER_SECOND:8.3f} s  {seen.kind.value:<17}"
    if seen.kind is Kind.FOCUS_GAINED:
        return f"{when} game keys down: {', '.join(pygame.key.name(key) for key in seen.down) or 'none'}"
    if seen.kind is Kind.FOCUS_LOST:
        return when.rstrip()
    return f"{when} {pygame.key.name(seen.key)}"


def watch(frame_cap: int) -> list[Seen]:
    """The frames of party.app.run with nothing to play: the events taken at the start of each
    frame (P7 p.13), in pygame's order, then the flip and the cap (P7 p.6). In the game, the ticks
    run in the update between the two, after the frame's events. Each event logged is printed at
    once, so the console shows it while the window is away. Esc or closing ends."""
    clock = pygame.time.Clock()
    log: list[Seen] = []
    started = time.perf_counter_ns()
    frame = 0
    while True:
        frame += 1
        ms = (time.perf_counter_ns() - started) / NS_PER_MS
        for event in pygame.event.get():
            if event.type == pygame.QUIT or (event.type == pygame.KEYDOWN and event.key == END_KEY):
                return log
            seen = _seen(event, frame, ms)
            if seen is not None:
                log.append(seen)
                print(_line(seen), flush=True)
        pygame.display.flip()
        clock.tick(frame_cap)


def main() -> None:
    pygame.init()
    try:
        _, frame_cap = open_window()
        pygame.display.set_caption(CAPTION)
        sdl = ".".join(str(part) for part in pygame.get_sdl_version())
        print(f"pygame-ce {pygame.version.ver}, SDL {sdl}, {platform.platform()}, "
              f"video driver {pygame.display.get_driver()}, frame cap {frame_cap}")
        print(INSTRUCTIONS, flush=True)
        print(summary(focus_losses(watch(frame_cap))))
    finally:
        pygame.quit()


if __name__ == "__main__":
    main()
