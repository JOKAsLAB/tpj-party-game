"""The game's services, which code anywhere asks for without knowing who provides them: the audio
and the images. The AI asks for the audio too, and the rules and the AI never import pygame, so this
module names pygame's Surface only for the type checker: Python 3.14 reads an annotation only when
something asks for it (PEP 649)."""

from abc import ABC, abstractmethod
from enum import Enum, auto
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from pygame import Surface


class Sound(Enum):
    """The sounds the game asks for, one per fact that has one: the menus', the goal and the end,
    and the hockey's. The petanque plays only the goal and the end, the Pinta only the end (ADR
    0062)."""

    GOAL = auto()
    MATCH_OVER = auto()
    MENU_MOVE = auto()  # the choice moved, in any menu or list
    MENU_CONFIRM = auto()  # an option chosen, or a yes said
    MENU_BACK = auto()  # Esc: back, out of a room, or the pause opened
    CODE_ACCEPTED = auto()  # a code typed on the main menu unlocked something (#40)
    PUCK_HIT_PADDLE = auto()  # hockey: the puck hit a paddle
    PUCK_HIT_WALL = auto()  # hockey: the puck hit a wall or an obstacle
    POWERUP_TAKEN = auto()  # hockey: the puck took a power-up
    PUCK_SERVED = auto()  # hockey: the puck waits for a serve
    AI_ATTACK = auto()  # hockey AI: it went for the puck (a Mealy output of its FSM, P5 pp.14-15)
    AI_ALARM = auto()  # hockey AI: a shot sent it back to defend (the same)


class Audio(ABC):
    """The audio service's interface (P4 p.36): the operations the game can ask for. Whoever plays
    a sound knows only this, never the class that makes it."""

    __slots__ = ()

    @abstractmethod
    def play(self, sound: Sound) -> None:
        """Start `sound` and return at once: the frame never waits for a sound."""


class NullAudio(Audio):
    """The null service: a provider that does nothing, for when there is no real one (the tests, a
    PC with no mixer to give, and a sound file missing or broken). Asking for the audio thus never gives None, and no caller checks
    for it. From the Service Locator chapter of the book P4 follows (Nystrom), not from the slides."""

    __slots__ = ()

    def play(self, sound: Sound) -> None:
        """Nothing to play."""


class Spark(Enum):
    """The hits that show a spark, each with its own size (ADR 0060)."""

    PADDLE = auto()  # hockey: the puck hit a paddle, the player's own action
    WALL = auto()  # hockey: the puck hit a wall or an obstacle, smaller


class Images(ABC):
    """The images service's interface: the pictures the game draws from files (ADR 0060). Whoever
    draws one knows only this, never where it came from. A picture the provider lacks is None, or
    no frames, and whoever asked draws what it drew before the images existed."""

    __slots__ = ()

    @abstractmethod
    def menu_background(self) -> Surface | None:
        """What the menus outside a match go over, as big as the window."""

    @abstractmethod
    def spark_frames(self, spark: Spark) -> tuple[Surface, ...]:
        """The frames of `spark`'s animation, in the order they show."""


class NullImages(Images):
    """The null images service, as NullAudio is the audio's: no pictures, so the tests and the
    tools that open no window draw as before."""

    __slots__ = ()

    def menu_background(self) -> Surface | None:
        return None

    def spark_frames(self, spark: Spark) -> tuple[Surface, ...]:
        return ()


class ServiceLocator:
    """Service Locator (P4 pp.36-37): a global point of access to the services, which hides the
    class of each provider and how it was chosen. It is no Singleton (P4 pp.18-19): the class does
    not forbid a second locator, and what it hands out is an interface, whose provider can be
    swapped while the game runs. The game's locator is still global state, with the cost P9 p.5
    puts on Singletons (a hidden dependency, tests that must put it back), so it holds only the
    audio and the images, which the menus and the renderers draw from (ADR 0060). It
    starts with the null services, so code that provides nothing, as the tests, runs silent and
    draws with no pictures."""

    __slots__ = ("_audio", "_images")

    def __init__(self) -> None:
        self._audio: Audio = NullAudio()
        self._images: Images = NullImages()

    def provide_audio(self, audio: Audio | None) -> None:
        """Make `audio` the provider; None puts the null service back."""
        self._audio = NullAudio() if audio is None else audio

    def get_audio(self) -> Audio:
        """The provider of the audio, never None."""
        return self._audio

    def provide_images(self, images: Images | None) -> None:
        """Make `images` the provider; None puts the null service back."""
        self._images = NullImages() if images is None else images

    def get_images(self) -> Images:
        """The provider of the images, never None."""
        return self._images


services: ServiceLocator = ServiceLocator()  # the game's: whoever plays a sound asks this one
