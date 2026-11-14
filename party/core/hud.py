"""What every minigame shows over its own drawing: the score and, at the end, who won."""

from typing import Any

import pygame

from party.core.state import Outcome, State

Colour = tuple[int, int, int]

SCORE_SIZE: int = 72  # pixels: the default font's height for the score
SCORE_GAP: int = 24  # pixels between the centre line and each player's number
SCORE_TOP: int = 8  # pixels from the top of the screen
SCORE_ALPHA: int = 160  # of 255: the puck shows through the numbers, which stand out 7:1 on the ice
RESULT_SIZE: int = 80  # pixels: the default font's height for the result
RESULT_PADDING: int = 24  # pixels of backdrop around the result's lines
TEXT_COLOUR: Colour = (245, 245, 245)
BACKDROP_COLOUR: Colour = (10, 12, 16)  # behind the result, so it reads over anything on the ice
WINNER_TEXT: dict[Outcome, str] = {Outcome.SEAT_0_WON: "GANHA A ESQUERDA", Outcome.SEAT_1_WON: "GANHA A DIREITA"}


class Hud:
    """The score, always, and the result once a seat has won, read from the header that every
    state has (ADR 0021). Each number sits on its player's side of the centre line, so the place
    says whose it is without relying on colour, and the numbers are see-through, so the puck shows
    under them. pygame makes a new surface each time it renders text, so the HUD renders only when
    the score or the outcome changes, and the frames in between reuse the surfaces (a cache; not
    in the slides). The words name the hockey's sides: a minigame whose seats have none, or the
    draw that ADR 0021 plans for the Pinta, will need words of its own."""

    __slots__ = ("_score_font", "_result_font", "_score", "_outcome", "_numbers", "_result")

    def __init__(self) -> None:
        pygame.font.init()  # safe to call again; the HUD may be made before pygame.init()
        self._score_font: pygame.font.Font = pygame.font.Font(None, SCORE_SIZE)
        self._result_font: pygame.font.Font = pygame.font.Font(None, RESULT_SIZE)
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
        surface.blit(left, (centre_x - SCORE_GAP - left.get_width(), SCORE_TOP))
        surface.blit(right, (centre_x + SCORE_GAP, SCORE_TOP))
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
        """The winner and the final score, one line each, centred on a dark backdrop."""
        first, second = state.score
        texts = (WINNER_TEXT[state.outcome], f"{first}-{second}")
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
