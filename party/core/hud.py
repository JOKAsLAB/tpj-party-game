"""What every minigame shows over its own drawing: the score and, at the end, who won."""

from typing import Any

import pygame

from party.core.state import WON_BY, Outcome, State

Colour = tuple[int, int, int]

SCORE_SIZE: int = 72  # pixels: the default font's height for the score
SCORE_GAP: int = 24  # pixels between the centre line and each player's number
SCORE_TOP: int = 8  # pixels from the top of the screen
SCORE_ALPHA: int = 160  # of 255: the puck shows through the numbers, which stand out 7:1 on the ice
YOU_SIZE: int = 40  # pixels: the default font's height for the word under this PC's number
LEFT_SEAT: int = 0  # the seat whose number sits left of the centre line
RESULT_SIZE: int = 80  # pixels: the default font's height for the result
RESULT_PADDING: int = 24  # pixels of backdrop around the result's lines
TEXT_COLOUR: Colour = (245, 245, 245)
BACKDROP_COLOUR: Colour = (10, 12, 16)  # behind the result, so it reads over anything on the ice
WINNER_TEXT: dict[Outcome, str] = {Outcome.SEAT_0_WON: "GANHA A ESQUERDA", Outcome.SEAT_1_WON: "GANHA A DIREITA"}
YOU_TEXT: str = "TU"  # in a room, under this PC's player's number
YOU_WON: str = "GANHASTE"
YOU_LOST: str = "PERDESTE"


def result_text(outcome: Outcome, local_seat: int | None) -> str:
    """The result's first line, once a seat has won: against the AI, the winning side; in a room,
    whether this PC's player won, since "left" and "right" make the guest work out which is theirs."""
    if local_seat is None:
        return WINNER_TEXT[outcome]
    return YOU_WON if outcome is WON_BY[local_seat] else YOU_LOST


class Hud:
    """The score, always, and the result once a seat has won, read from the header that every
    state has (ADR 0021). Each number sits on its player's side of the centre line, so the place
    says whose it is without relying on colour, and the numbers are see-through, so the puck shows
    under them. In a room, `local_seat` is this PC's player: "TU" under that number says which one
    is theirs, as nothing else tells the guest that it plays on the right (ADR 0032). pygame makes
    a new surface each time it renders text, so the HUD renders only when the score or the outcome
    changes, and the frames in between reuse the surfaces (a cache; not in the slides). The words
    name the hockey's sides: a minigame whose seats have none, or the draw that ADR 0021 plans for
    the Pinta, will need words of its own."""

    __slots__ = ("_score_font", "_result_font", "_local_seat", "_you", "_score", "_outcome", "_numbers", "_result")

    def __init__(self, local_seat: int | None = None) -> None:
        if local_seat is not None and not 0 <= local_seat < len(WON_BY):
            raise ValueError(f"local_seat must be a seat, 0 to {len(WON_BY) - 1}, or None; got {local_seat}")
        pygame.font.init()  # safe to call again; the HUD may be made before pygame.init()
        self._score_font: pygame.font.Font = pygame.font.Font(None, SCORE_SIZE)
        self._result_font: pygame.font.Font = pygame.font.Font(None, RESULT_SIZE)
        self._local_seat: int | None = local_seat  # None against the AI
        self._you: pygame.Surface | None = None  # the word never changes, so it is rendered once
        if local_seat is not None:
            self._you = pygame.font.Font(None, YOU_SIZE).render(YOU_TEXT, True, TEXT_COLOUR)
            self._you.set_alpha(SCORE_ALPHA)
        self._score: tuple[int, int] = (0, 0)  # what the surfaces below show
        self._outcome: Outcome = Outcome.PLAYING
        self._numbers: tuple[pygame.Surface, pygame.Surface] = self._render_numbers(self._score)
        self._result: pygame.Surface | None = None

    def draw(self, surface: pygame.Surface, state: State[Any]) -> None:
        """Draw over `surface`, which already holds the minigame's frame."""
        if state.score != self._score or state.outcome is not self._outcome:
            self._score, self._outcome = state.score, state.outcome
            self._numbers = self._render_numbers(state.score)
            self._result = None if state.outcome is Outcome.PLAYING else self._render_result(state)
        centre_x = surface.get_width() / 2
        left, right = self._numbers
        left_x, right_x = centre_x - SCORE_GAP - left.get_width(), centre_x + SCORE_GAP
        surface.blit(left, (left_x, SCORE_TOP))
        surface.blit(right, (right_x, SCORE_TOP))
        you = self._you
        if you is not None:  # centred under this PC's number
            number, number_x = (left, left_x) if self._local_seat == LEFT_SEAT else (right, right_x)
            surface.blit(you, (number_x + (number.get_width() - you.get_width()) / 2, SCORE_TOP + number.get_height()))
        result = self._result
        if result is not None:
            top = (surface.get_height() - result.get_height()) / 2
            surface.blit(result, (centre_x - result.get_width() / 2, top))

    def _render_numbers(self, score: tuple[int, int]) -> tuple[pygame.Surface, pygame.Surface]:
        left, right = (self._score_font.render(str(points), True, TEXT_COLOUR) for points in score)
        left.set_alpha(SCORE_ALPHA)
        right.set_alpha(SCORE_ALPHA)
        return left, right

    def _render_result(self, state: State[Any]) -> pygame.Surface:
        """Who won and the final score, one line each, centred on a dark backdrop."""
        first, second = state.score
        texts = (result_text(state.outcome, self._local_seat), f"{first}-{second}")
        lines = [self._result_font.render(text, True, TEXT_COLOUR) for text in texts]
        width = max(line.get_width() for line in lines) + 2 * RESULT_PADDING
        height = sum(line.get_height() for line in lines) + 2 * RESULT_PADDING
        panel = pygame.Surface((width, height))
        panel.fill(BACKDROP_COLOUR)
        top = RESULT_PADDING
        for line in lines:
            panel.blit(line, ((width - line.get_width()) / 2, top))
            top += line.get_height()
        return panel
