# `party/screens/menu_panel.py`

**Em resumo:** o aspeto de todos os menus: o título e as linhas sobre um fundo escuro, com a linha escolhida noutra cor e um «>» à esquerda. O painel é um ramo da árvore de desenho do jogo (o scene graph da P9): faz-se uma vez e, quando a escolha muda, o marcador muda de pai, sem se escrever texto novo.

## O código, bloco a bloco

### Importações e constantes

**Problema:** o painel precisa de tamanhos e de cores, e cada número precisa de um nome que diga o que é.

```python
TITLE_SIZE: int = 72  # pixels: the default font's height for a menu's title
ITEM_SIZE: int = 48  # pixels: the default font's height for each option, readable from the sofa
LINE_GAP: int = 12  # pixels between two lines of a menu
MARKER: str = ">"  # on the left of the chosen option, so the choice does not rest on colour alone
MARKER_GAP: int = 16  # pixels between the marker and its option
PANEL_PADDING: int = 32  # pixels of backdrop around a menu's lines
CHOSEN_COLOUR: Colour = (255, 210, 90)
```

- **O marcador:** a opção escolhida tem outra cor *e* um `>` à esquerda. A escolha nunca depende só da cor, para quem não distingue cores (regra de acessibilidade do `CLAUDE.md` partilhado e das lentes do projeto).
- **Os tamanhos de letra** são grandes por defeito, em constantes. Um tamanho ajustável fica para as Opções, quando existirem.
- A cor do texto e a do fundo dos painéis vêm do HUD (`TEXT_COLOUR`, `BACKDROP_COLOUR`), para os menus e o marcador terem o mesmo aspeto ([`hud.md`](../core/hud.md)).

### O painel de texto: `MenuPanel` e `draw_panel`

**Problema:** o painel tem de mostrar o título e as linhas, com a escolhida bem marcada. Os ecrãs das salas querem o mesmo aspeto, uns sem linha escolhida e outro com as primeiras linhas a poderem escolher-se e as últimas não. E mudar a escolha não pode escrever texto.

```python
class MenuPanel:
    """The look of every menu, as a branch of the scene graph (P9 p.16): the title and the lines
    stacked on a dark backdrop, which is the branch's root. The first `choices` lines can be
    chosen: all of them with None, none with 0. Each of those has two images, rendered once, one
    plain and one in the chosen colour. The chosen line shows the second and holds the marker as
    its child, on its left, so choosing another line swaps two images and moves the marker to
    another parent, and the tree places it: nothing is rendered. The backdrop leaves room for the
    marker on both sides of the widest line, so the lines stay centred and the choice moves nothing
    else. pygame makes a new surface for every text it renders, so a panel is made once per menu,
    or when a screen's lines change, never on every frame."""

    __slots__ = ("_node", "_lines", "_plain", "_lit", "_marker", "_chosen")

    def __init__(self, title: str | None, lines: Sequence[str], choices: int | None = None) -> None:
        count = len(lines) if choices is None else choices
        if not lines or not 0 <= count <= len(lines):
            raise ValueError(f"a panel needs a line, and 0 to {len(lines)} of them to choose; got {choices}")
        pygame.font.init()  # safe to call again; the menu may be made before pygame.init()
        title_font = pygame.font.Font(None, TITLE_SIZE)
        item_font = pygame.font.Font(None, ITEM_SIZE)
        self._plain: tuple[pygame.Surface, ...] = tuple(item_font.render(line, True, TEXT_COLOUR) for line in lines)
        self._lit: tuple[pygame.Surface, ...] = tuple(
            item_font.render(line, True, CHOSEN_COLOUR) for line in lines[:count]
        )
        self._lines: tuple[ImageNode, ...] = tuple(ImageNode(image) for image in self._plain)
        marker = item_font.render(MARKER, True, CHOSEN_COLOUR)
        self._marker: ImageNode = ImageNode(marker, (-MARKER_GAP - marker.get_width(), 0))  # left of its line
        heading = () if title is None else (ImageNode(title_font.render(title, True, TEXT_COLOUR)),)
        lines_width = max(image.get_width() for image in self._plain) + 2 * (marker.get_width() + MARKER_GAP)
        self._node: BoxNode = column((*heading, *self._lines), LINE_GAP, PANEL_PADDING, BACKDROP_COLOUR, lines_width)
        self._chosen: int | None = None  # None while no line is chosen
        if count:
            self.choose(0)
```

- **Desde a #17, o painel é um ramo do scene graph da P9 p.16** ([`node.md`](../ui/node.md), ADR 0035). Antes, uma função (`render_panels`) fazia uma imagem pronta para cada linha escolhida, e o ecrã colava a certa. Agora há um só painel, feito de nós: o fundo é a raiz, e o título e as linhas são filhos dele.
- O ficheiro importa, do `party/ui/`, o `BoxNode` e o `ImageNode` ([`node.md`](../ui/node.md)) e o `centred` e a `column` ([`panel.md`](../ui/panel.md)).
- **`count` é quantas linhas se podem escolher.** Com `choices` a `None`, todas: é o caso dos menus. Com um número, só as primeiras: na lista de salas, as salas escolhem-se, e a linha «e mais N» e a dica do Esc não. Com 0, nenhuma. Uma lista vazia, ou um `choices` fora de 0 a `len(lines)`, é um erro de quem chama e dá `ValueError`.
- `pygame.font.Font(None, tamanho)` é a letra que vem com o pygame, com a altura em píxeis. O `render` escreve um texto numa imagem nova; o `True` suaviza as bordas das letras.
- **Cada linha que se pode escolher tem duas imagens**, escritas uma vez: a normal (`_plain`) e a da cor da escolha (`_lit`). As que não se escolhem só têm a normal (`lines[:count]` são as primeiras `count`). Cada linha é um nó (`_lines`) que começa com a imagem normal.
- **O marcador «>» é um nó com deslocamento negativo:** fica à esquerda do pai, a `MARKER_GAP` píxeis, à mesma altura. Ainda não tem pai: o `choose` dá-lhe a linha escolhida.
- O título é opcional: o fim da partida não tem, porque o HUD já mostra quem ganhou. Chama-se `heading` lá dentro para não se confundir com o texto `title` que entra. É um tuplo com um nó, ou vazio, para se poder espalhar à frente das linhas (`(*heading, *self._lines)`).
- **A `column` monta o ramo:** empilha o título e as linhas, centrados, num fundo escuro. A largura mínima (`lines_width`) é a da linha mais larga mais o marcador e a folga dos dois lados. Assim a linha mais larga, com o marcador à esquerda, cabe centrada, e mudar a escolha não muda o tamanho do painel.
- No fim, se há linhas para escolher, a primeira fica escolhida.

**Problema:** escolher outra linha tem de mudar a cor e o marcador sem escrever texto, e o painel tem de ir para o sítio que o ecrã quiser.

```python
    @property
    def node(self) -> BoxNode:
        """The branch's root, the backdrop: placing it places the whole panel."""
        return self._node

    @property
    def lines(self) -> tuple[ImageNode, ...]:
        """The nodes of the lines, top to bottom, without the title."""
        return self._lines

    @property
    def marker(self) -> ImageNode:
        return self._marker

    def choose(self, index: int) -> None:
        """Makes line `index` the chosen one. With no line to choose, there is none to make, and
        this does nothing."""
        if not self._lit or index == self._chosen:
            return
        if not 0 <= index < len(self._lit):
            raise ValueError(f"only lines 0 to {len(self._lit) - 1} can be chosen; got {index}")
        if self._chosen is not None:
            self._lines[self._chosen].image = self._plain[self._chosen]
        line = self._lines[index]
        line.image = self._lit[index]
        line.add(self._marker)  # leaves the line it was on
        self._chosen = index


def draw_panel(surface: pygame.Surface, panel: MenuPanel, top: int) -> None:
    """Draws `panel` centred across `surface`, `top` pixels down: the screen places the panel's
    root, and the tree places the rest."""
    node = panel.node
    node.offset = (centred(surface.get_width(), node.size[0]), top)
    node.draw(surface)
```

- `node`, `lines` e `marker` deixam os testes ver a árvore (`tests/test_screens_menu_panel.py`).
- **O `choose` não faz nada** quando não há linhas para escolher, ou quando a linha já é a escolhida. Como os ecrãs o chamam em cada frame, este segundo caso é o de quase todos os frames.
- **Mudar a escolha:** a linha que estava escolhida volta à imagem normal, a nova recebe a da cor da escolha, e o marcador passa a ser filho da nova. O `add` tira-o da linha antiga ([`node.md`](../ui/node.md)). O marcador nunca muda de deslocamento: é a árvore que o põe à esquerda da linha nova. Nenhum texto se escreve.
- **O `draw_panel`** é uma função do módulo, para os menus e os ecrãs que não são menus a usarem da mesma maneira. Põe a raiz centrada na horizontal, à altura `top`, e desenha a árvore.
- **Custo:** o desenho do menu principal passou de 70 para 90 µs por frame com a árvore, porque cada linha se mistura com o fundo em cada frame, em vez de se colar uma imagem já composta. É 0,54% de um frame a 60 FPS, e não se otimiza (`tools/measure_draw.py`).
- Ao píxel, os menus e os painéis ficaram iguais aos de antes da árvore, comparados em 64 estados e 3 tamanhos de janela.

## Matéria usada

| Tópico | Slides | No código |
|---|---|---|
| Scene graph | P9 p.16 | o `MenuPanel` é um ramo da árvore: o fundo é o pai das linhas, e a linha escolhida é o pai do marcador |

Fora dos slides: as posições relativas ao pai no painel e o marcador além da cor (acessibilidade).

## O que dizer na defesa

- **Scene graph:** "O painel dos menus é um ramo do scene graph (P9 p.16): o marcador «>» é filho da linha escolhida, e escolher outra linha muda-o de pai."

## Perguntas que o docente pode fazer

1. **Porque é que os menus não escrevem o texto em cada frame?** Porque o pygame cria uma imagem nova de cada vez que escreve um texto. O painel faz-se uma vez, com duas imagens de cada linha que se pode escolher, e os frames seguintes desenham a mesma árvore. Mudar a escolha troca duas imagens e muda o marcador de pai.
2. **Como é que o marcador «>» segue a escolha sem ninguém lhe calcular a posição?** É filho da linha escolhida, com um deslocamento fixo à esquerda dela (P9 p.16). Escolher outra linha muda-o de pai, e a árvore soma os deslocamentos ao desenhar. Antes da #17 havia um painel inteiro por cada linha escolhida.
