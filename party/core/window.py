"""The size of the game's window, written in this one place. The window shows the world at one unit
per pixel, so every minigame's field is this size in world units: the app opens the window with it,
and the hockey, the Pinta and the petanque take their fields from it."""

WINDOW_WIDTH: int = 800  # pixels, and world units across every minigame's field
WINDOW_HEIGHT: int = 600
