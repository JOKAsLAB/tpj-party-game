"""The scene graph of the interface: a tree of nodes, each placed relative to its parent."""

import pygame

Colour = tuple[int, int, int]
Position = tuple[int, int]
Size = tuple[int, int]

ORIGIN: Position = (0, 0)


class Node:
    """Scene graph (P9 p.16): a node of a tree that says where each thing of the interface is.
    Its `offset` is in whole pixels from its parent, not from the screen, so moving a node moves
    everything under it and the children never need to know where they ended up. A plain Node
    draws nothing: it groups. Drawing walks the tree from the root, each node before its children
    and the children in the order they were added, so what is added later goes on top (the
    painter's algorithm). The positions relative to the parent are not in the slide: they are how
    engines use the tree (Godot's Node2D, for one). Whole pixels, so a child always sits the same
    number of pixels from its parent: pygame drops the fraction of each position it draws, and a
    child half a pixel from its parent would land on its pixel or the next, as the parent moved."""

    __slots__ = ("offset", "visible", "_parent", "_children")

    def __init__(self, offset: Position = ORIGIN) -> None:
        self.offset: Position = offset
        self.visible: bool = True  # a hidden node hides everything under it too
        self._parent: Node | None = None
        self._children: list[Node] = []

    @property
    def parent(self) -> Node | None:
        return self._parent

    @property
    def children(self) -> tuple[Node, ...]:
        """The children, in the order they draw: the last one on top."""
        return tuple(self._children)

    def add[N: Node](self, child: N) -> N:
        """Puts `child` under this node, after the children it already has, so it draws over them.
        A node has one parent: a child that had another leaves it. Returns the child."""
        node: Node | None = self
        while node is not None:
            if node is child:
                raise ValueError("a node cannot go under itself or under a node below it: the tree would loop")
            node = node._parent
        if child._parent is not None:
            child._parent._children.remove(child)
        child._parent = self
        self._children.append(child)
        return child

    def remove(self, child: Node) -> None:
        """Takes `child`, and everything under it, out of the tree; it is no longer drawn."""
        if child._parent is not self:
            raise ValueError("only a child of this node can be removed from it")
        self._children.remove(child)
        child._parent = None

    @property
    def global_position(self) -> Position:
        """Where the node is on the screen: its offset plus the offsets of all its parents."""
        x, y = self.offset
        node = self._parent
        while node is not None:
            x += node.offset[0]
            y += node.offset[1]
            node = node._parent
        return x, y

    def draw(self, surface: pygame.Surface, parent_x: int = 0, parent_y: int = 0) -> None:
        """Draws this node and every node under it on `surface`; `parent_x` and `parent_y` are where
        its parent is on it, so the walk down the tree adds the offsets as it goes."""
        if not self.visible:
            return
        x = parent_x + self.offset[0]
        y = parent_y + self.offset[1]
        self._draw_self(surface, x, y)
        for child in self._children:
            child.draw(surface, x, y)

    def _draw_self(self, surface: pygame.Surface, x: int, y: int) -> None:
        """What the node itself draws, with its top-left corner at (x, y): nothing, for a group."""


class ImageNode(Node):
    """A node that shows an image, such as a text rendered once, with its top-left corner on the
    node's position. Changing `image` changes what shows, and nothing is rendered."""

    __slots__ = ("image",)

    def __init__(self, image: pygame.Surface, offset: Position = ORIGIN) -> None:
        super().__init__(offset)
        self.image: pygame.Surface = image

    @property
    def size(self) -> Size:
        return self.image.get_size()

    def _draw_self(self, surface: pygame.Surface, x: int, y: int) -> None:
        surface.blit(self.image, (x, y))


class BoxNode(Node):
    """A node that fills a rectangle with one colour: the backdrop of a panel, under its children."""

    __slots__ = ("size", "colour")

    def __init__(self, size: Size, colour: Colour, offset: Position = ORIGIN) -> None:
        super().__init__(offset)
        self.size: Size = size
        self.colour: Colour = colour

    def _draw_self(self, surface: pygame.Surface, x: int, y: int) -> None:
        surface.fill(self.colour, (x, y, *self.size))
