# `party/screens.py`

**Em resumo:** cada ecrã do jogo (o menu, a escolha, criar e procurar sala, o jogo, a pausa, o fim) é um objeto. A janela passa as teclas, o tempo e o desenho ao ecrã que está aberto, sem perguntar qual é. A mesma tecla faz coisas diferentes em cada ecrã: o Esc recua num menu e abre a pausa no jogo.

## A ideia, sem código

Pensa num leitor de música com um só botão. Com a música a tocar, o botão pausa; em pausa, o botão toca. Quem carrega não muda de botão: o que o botão faz depende do estado em que o leitor está. Se o leitor tivesse de perguntar «estou a tocar? estou em pausa? estou desligado?» de cada vez que se carrega, cada estado novo obrigava a mexer em todas as perguntas.

Aqui, cada estado é um objeto com os mesmos métodos: `key_down` (uma tecla desceu), `update` (passou um frame), `draw` (desenha-te), `enter` e `exit`. A janela chama sempre os mesmos métodos no ecrã aberto, e cada ecrã responde à sua maneira.

Na matéria, é o padrão **State** (P4 pp.20–22) e os **objetos de estado** da P5 (pp.19–24). O mapa de qual ecrã vem a seguir não está aqui: está na tabela de [`flow.md`](core/flow.md). Os ecrãs dizem *o que aconteceu* (um `FlowEvent`), e a tabela diz *para onde se vai*. A decisão está no [ADR 0024](../../../decisoes/adr_0024_fluxo_do_jogo.md).

## O código, bloco a bloco

### Importações e constantes

**Problema:** os menus precisam de teclas, tamanhos, cores e tempos, e cada número precisa de um nome que diga o que é.

```python
UP_KEYS: frozenset[int] = frozenset({pygame.K_UP, pygame.K_w})
DOWN_KEYS: frozenset[int] = frozenset({pygame.K_DOWN, pygame.K_s})
CONFIRM_KEYS: frozenset[int] = frozenset({pygame.K_RETURN, pygame.K_KP_ENTER, pygame.K_SPACE})
TITLE_SIZE: int = 72  # pixels: the default font's height for a menu's title
ITEM_SIZE: int = 48  # pixels: the default font's height for each option, readable from the sofa
LINE_GAP: int = 12  # pixels between two lines of a menu
MARKER: str = ">"  # on the left of the chosen option, so the choice does not rest on colour alone
MARKER_GAP: int = 16  # pixels between the marker and its option
PANEL_PADDING: int = 32  # pixels of backdrop around a menu's lines
CHOSEN_COLOUR: Colour = (255, 210, 90)
MENU_BACKGROUND: Colour = (20, 24, 32)  # behind the menus outside a match
DIM_ALPHA: int = 150  # of 255: how much the pause darkens the stopped match under it
END_MENU_OFFSET: int = 110  # pixels below the centre: the end's options go under the HUD's result
END_INPUT_DELAY_NS: int = NANOSECONDS_PER_SECOND // 2  # how long the end of a match ignores keys
GAME_TITLE: str = "PARTY GAME"
MINIGAME_NAMES: dict[MinigameId, str] = {MinigameId.HOCKEY: "Hóquei"}
HOST_TITLE: str = "CRIAR SALA"
FIND_TITLE: str = "PROCURAR SALA"
WAITING: str = "À espera de outro jogador…"
SEARCHING: str = "À procura de salas…"
NO_NETWORK: tuple[str, ...] = ("Sem rede.", "Liga o Wi-Fi e volta a entrar.")
BACK_HINT: str = "Esc: voltar"  # on the screens with no options, where nothing else says how to leave
MAX_ROOMS_SHOWN: int = 6  # rooms listed at most; with more, a line says how many are left out
MAX_ADDRESSES_SHOWN: int = 3  # this PC's IPs on the host's screen, one per line: Wi-Fi and a few virtual
```

- **As teclas dos menus:** as setas ou o W e o S mexem a escolha; o Enter, o Enter do teclado numérico ou o Espaço confirmam. Assim, a mão esquerda chega a tudo (WASD, Espaço e Esc), o que ajuda quem joga só com uma mão. São `frozenset`, conjuntos que não mudam, e perguntar se uma tecla está num conjunto é rápido.
- **O marcador:** a opção escolhida tem outra cor *e* um `>` à esquerda. A escolha nunca depende só da cor, para quem não distingue cores (regra de acessibilidade do `CLAUDE.md` partilhado e das lentes do projeto).
- **Os tamanhos de letra** são grandes por defeito, em constantes. Um tamanho ajustável fica para as Opções, quando existirem.
- **O `END_INPUT_DELAY_NS`:** meio segundo, em nanossegundos, como o resto do tempo do jogo ([bases: Tempo em nanossegundos](../../bases.md#tempo-em-nanossegundos)). Explica-se no ecrã do fim.
- A cor do texto e a do fundo dos painéis vêm do HUD (`TEXT_COLOUR`, `BACKDROP_COLOUR`), para os menus e o marcador terem o mesmo aspeto ([`hud.md`](core/hud.md)).
- **O nome de cada minijogo** vive num só sítio, o `MINIGAME_NAMES`: o menu da escolha e as salas mostram o mesmo. Hoje só tem o hóquei; cada minijogo novo acrescenta uma linha.
- **Os textos das salas:** os dois títulos, a espera, a procura e o «Sem rede», que diz também o que fazer. O `BACK_HINT` só aparece nos ecrãs das salas: não têm opções, e sem ele nada dizia como sair. Nos menus, o Esc volta atrás por convenção.
- **Os dois limites** (6 salas e 3 IPs) guardam o painel dentro da janela, com a letra de 48 px. Um teste confirma que cabe ([`test_screens.md`](../tests/test_screens.md)).

### A base: `Screen`

**Problema:** a janela quer chamar sempre os mesmos métodos, seja qual for o ecrã aberto, e a maior parte dos ecrãs só precisa de alguns.

```python
class Screen:
    """State (P4 pp.20-22; P5 p.20): one object per screen of the flow. Here every call does
    nothing, and each screen redefines only what it needs, so the window loop makes the same calls
    whatever the screen, with no `if` on which one is on (P5 p.21). The flow calls `enter` and
    `exit` (P5 p.19); the window loop calls the rest. The EXIT screen is an object of this class."""

    __slots__ = ()

    def enter(self) -> None:
        """Runs once, when the flow moves to this screen."""

    def exit(self) -> None:
        """Runs once, when the flow leaves this screen."""

    def key_down(self, key: int) -> FlowEvent | None:
        """A key went down; returns the input symbol it means for the flow, if any."""
        return None

    def key_up(self, key: int) -> None:
        """A key went up."""

    def update(self, frame_ns: int) -> FlowEvent | None:
        """One frame of real time went by; returns what happened, for the flow, if anything."""
        return None

    def draw(self, surface: pygame.Surface) -> None:
        """Draw the screen on `surface`."""
```

- É a classe `State` da P5 p.20: todos os métodos existem e não fazem nada. Cada ecrã redefine só os que precisa. É herança usada para o que ela faz bem: uma interface comum, com um comportamento por omissão ([bases: Herança](../../bases.md#herança-e-classes-abstratas)).
- Um método só com a docstring é válido em Python e não faz nada, como o `pass` do slide.
- **Polimorfismo:** a janela chama `flow.screen.key_down(tecla)` e não sabe que ecrã está aberto. A mesma chamada faz coisas diferentes consoante o estado, que é a frase do fundo da P5 p.21. Não há um `if ecrã == ...` em lado nenhum.
- O `key_down` e o `update` devolvem um `FlowEvent` ou `None` (nada aconteceu). O ecrã não muda de ecrã sozinho: diz o que aconteceu, e é a tabela do `flow.py` que decide.
- O ecrã de saída (EXIT) é um objeto desta classe tal como está: não faz nada, e o jogo fecha.

### Uma opção de menu: `MenuItem`

**Problema:** uma opção tem palavras, um símbolo para o fluxo e, às vezes, uma ação, e os menus que só diferem nas opções não deviam precisar de classes próprias.

```python
@dataclass(frozen=True, slots=True)
class MenuItem:
    """One option of a menu: its words, the input symbol it gives the flow, and what it does just
    before that, if anything (a new match, for instance)."""

    label: str
    event: FlowEvent
    action: Callable[[], None] | None = None
```

- Uma `dataclass` imutável com três campos ([bases: Dataclasses](../../bases.md#dataclasses)).
- O `action` é uma função sem argumentos que corre antes de o fluxo mudar. É o que a opção «Contra a IA» e a «Revanche» usam para criar a partida nova (ver o ecrã do jogo, mais abaixo). As outras opções não têm ação.
- `Callable[[], None]` é o tipo de uma função sem argumentos que não devolve nada ([bases: Funções](../../bases.md#funções)).

### O menu: `MenuScreen`

**Problema:** todos os menus fazem o mesmo (mexer a escolha, confirmar, voltar e desenhar a lista), e só mudam o título e as opções.

```python
class MenuScreen(Screen):
    """A list of options: up and down move the choice, Enter or Space confirms it, and Esc goes
    back. The menus that differ only in their options are objects of this class; the screens that
    behave differently are subclasses. A menu renders its panels once, the first time it is drawn,
    one per chosen option, and every frame after that reuses them (as the HUD does)."""

    __slots__ = ("_title", "_items", "_chosen", "_panels")

    def __init__(self, title: str | None, items: Sequence[MenuItem]) -> None:
        if not items:
            raise ValueError("a menu needs at least one option")
        self._title: str | None = title
        self._items: tuple[MenuItem, ...] = tuple(items)
        self._chosen: int = 0
        self._panels: tuple[pygame.Surface, ...] = ()  # one per option, rendered on the first draw

    @property
    def chosen(self) -> MenuItem:
        return self._items[self._chosen]

    @property
    def items(self) -> tuple[MenuItem, ...]:
        """The options, top to bottom."""
        return self._items

    def enter(self) -> None:
        """Each visit starts on the first option, the one most often wanted."""
        self._chosen = 0
```

- Os dois menus de escolha (minijogo e modo) são **objetos desta classe com dados diferentes**, criados na `app.py`. Só os ecrãs que se comportam de outra maneira (o menu principal, o jogo, a pausa, o fim) são subclasses. Um estado que só difere nos dados não precisa de uma classe própria.
- Um menu sem opções é recusado logo, com `ValueError`.
- O `_chosen` é o número da opção escolhida. O `chosen` (sem `_`) devolve a opção, para os testes e para quem precisar de ler.
- O `items` dá as opções por ordem. É um tuplo, que não se pode mudar. Um teste da `app.py` usa-o para confirmar que cada opção de cada menu tem regra na tabela.
- **O `enter` põe a escolha na primeira opção.** É a ação de entrada da P5 p.19: corre uma vez ao entrar, venha o jogador de onde vier. A primeira opção é a mais pedida (Jogar, Continuar, Revanche).

**Problema:** cada tecla tem de mexer a escolha, confirmá-la ou voltar atrás.

```python
    def key_down(self, key: int) -> FlowEvent | None:
        if key in UP_KEYS:
            self._chosen = (self._chosen - 1) % len(self._items)
        elif key in DOWN_KEYS:
            self._chosen = (self._chosen + 1) % len(self._items)
        elif key in CONFIRM_KEYS:
            item = self._items[self._chosen]
            if item.action is not None:
                item.action()
            return item.event
        elif key == BACK_KEY:
            return self.back()
        return None

    def back(self) -> FlowEvent | None:
        """What Esc means on this menu: going back, unless a subclass says otherwise."""
        return FlowEvent.BACK
```

- Para cima e para baixo, a escolha dá a volta: o `%` é o resto da divisão, e `(0 - 1) % 3` dá 2. Da primeira opção, para cima, vai-se à última.
- Confirmar corre a ação da opção, se tiver, e devolve o símbolo dela ao fluxo. A ação corre antes de o fluxo mudar de ecrã, e é por isso que a partida já existe quando o ecrã do jogo entra.
- O Esc (`BACK_KEY`, de [`keyboard.md`](core/keyboard.md)) chama o `back`, que por omissão devolve `BACK`. Está num método à parte para o menu principal o poder redefinir.
- Outras teclas não fazem nada e devolvem `None`.

**Problema:** desenhar o menu em cada frame não pode criar imagens novas em cada frame.

```python
    def draw(self, surface: pygame.Surface) -> None:
        self._draw_under(surface)
        if not self._panels:
            self._panels = render_panels(self._title, [item.label for item in self._items])
        panel = self._panels[self._chosen]
        left = (surface.get_width() - panel.get_width()) / 2
        surface.blit(panel, (left, self._panel_top(surface, panel)))

    def _draw_under(self, surface: pygame.Surface) -> None:
        """What the menu goes over: a plain background, unless a subclass says otherwise."""
        surface.fill(MENU_BACKGROUND)

    def _panel_top(self, surface: pygame.Surface, panel: pygame.Surface) -> float:
        """Where the menu's panel starts: centred, unless a subclass says otherwise."""
        return (surface.get_height() - panel.get_height()) / 2
```

- O pygame cria uma imagem nova (uma `Surface`) de cada vez que escreve um texto. Escrever as opções em cada frame criava dezenas de imagens por segundo, e o `CLAUDE.md` partilhado proíbe criar objetos a cada frame nos caminhos quentes. Por isso, no primeiro desenho, o menu faz um painel pronto para cada opção escolhida, e os frames seguintes só escolhem o painel certo. Mudar a escolha é trocar de painel. O HUD faz o mesmo ([`hud.md`](core/hud.md)).
- O `blit` cola uma imagem noutra, na posição dada. O painel fica centrado na horizontal.
- O `draw` segue sempre os mesmos passos e deixa duas perguntas às subclasses: o que fica por baixo do menu (`_draw_under`) e a que altura fica o painel (`_panel_top`). A pausa e o fim respondem de outra maneira. Esta forma de organizar, um método da base com passos fixos e pontos que as filhas redefinem, é o padrão *Template Method*, que não está nos slides.

### O painel de texto: `render_panels`

**Problema:** o painel tem de mostrar o título e as linhas, com a escolhida bem marcada. Os ecrãs das salas querem o mesmo aspeto, mas sem linha escolhida.

```python
def render_panels(title: str | None, lines: Sequence[str], choosable: bool = True) -> tuple[pygame.Surface, ...]:
    """The title and the lines on a dark backdrop: the look of every menu. With `choosable`, one
    panel for each line that can be chosen, that line in another colour and with the marker on its
    left; without, one panel with no line chosen. pygame makes a new surface for every text it
    renders, so this runs once per menu, or when a screen's lines change, never on every frame."""
    pygame.font.init()  # safe to call again; the menu may be made before pygame.init()
    title_font = pygame.font.Font(None, TITLE_SIZE)
    item_font = pygame.font.Font(None, ITEM_SIZE)
    heading = None if title is None else title_font.render(title, True, TEXT_COLOUR)
    marker = item_font.render(MARKER, True, CHOSEN_COLOUR)
    plain = [item_font.render(line, True, TEXT_COLOUR) for line in lines]
    lit = [item_font.render(line, True, CHOSEN_COLOUR) for line in lines] if choosable else plain
    lines_width = max(line.get_width() for line in plain) + 2 * (marker.get_width() + MARKER_GAP)
    width = max(lines_width, 0 if heading is None else heading.get_width()) + 2 * PANEL_PADDING
    heading_height = 0 if heading is None else heading.get_height() + LINE_GAP
    lines_height = sum(line.get_height() for line in plain) + LINE_GAP * (len(plain) - 1)
    height = heading_height + lines_height + 2 * PANEL_PADDING
    panels: list[pygame.Surface] = []
    for chosen in range(len(lines)) if choosable else (None,):
        panel = pygame.Surface((width, height))
        panel.fill(BACKDROP_COLOUR)
        top = PANEL_PADDING
        if heading is not None:
            panel.blit(heading, ((width - heading.get_width()) / 2, top))
            top += heading_height
        for index, (normal, highlighted) in enumerate(zip(plain, lit)):
            line = highlighted if index == chosen else normal
            left = (width - line.get_width()) / 2
            panel.blit(line, (left, top))
            if index == chosen:
                panel.blit(marker, (left - MARKER_GAP - marker.get_width(), top))
            top += line.get_height() + LINE_GAP
        panels.append(panel)
    return tuple(panels)
```

- É uma função do módulo, não um método: no ficheiro, fica antes do `MenuItem`. Era um método do `MenuScreen` até à #18. Os ecrãs das salas precisavam do mesmo painel e não são menus, por isso saiu da classe. Recebe o título e os textos, e não sabe quem a chama.
- `pygame.font.Font(None, tamanho)` é a letra que vem com o pygame, com a altura em píxeis. O `render` escreve um texto numa imagem nova; o `True` suaviza as bordas das letras.
- Cada linha é escrita duas vezes, uma em cada cor (`plain` e `lit`). O marcador é escrito uma vez. Sem `choosable`, o `lit` é a própria lista `plain`, e nada se escreve duas vezes.
- A largura dá espaço ao marcador dos dois lados, para a linha mais larga ficar centrada com o marcador à esquerda. A altura soma o título, as linhas e os espaços entre elas.
- O ciclo de fora faz um painel por cada linha que pode estar escolhida. O de dentro escreve as linhas de cima para baixo e, na escolhida, usa a outra cor e põe o marcador à esquerda.
- **Sem `choosable`**, o ciclo de fora corre uma vez, com `chosen` a `None`. Nenhum número é igual a `None`, por isso nenhuma linha fica acesa, e sai um painel só.
- Com dois ou três itens, são dois ou três painéis por menu, feitos uma vez.
- O título é opcional: o fim da partida não tem, porque o HUD já mostra quem ganhou. Chama-se `heading` lá dentro para não se confundir com o texto `title` que entra.

### O menu principal: `MainMenuScreen`

**Problema:** se o Esc saísse do jogo no menu principal, dois Esc seguidos num submenu fechavam o jogo sem querer.

```python
class MainMenuScreen(MenuScreen):
    """The first screen, q0. Esc does not close the game from here: it moves the choice to "Sair",
    which Enter then confirms, so two quick presses of Esc never close the game by mistake."""

    __slots__ = ()

    def __init__(self) -> None:
        super().__init__(GAME_TITLE, (MenuItem("Jogar", FlowEvent.PLAY), MenuItem("Sair", FlowEvent.QUIT)))

    def back(self) -> FlowEvent | None:
        self._chosen = len(self._items) - 1  # "Sair", the last option
        return None
```

- É o q₀ do DFA, o ecrã onde o jogo abre.
- Redefine só o `back`: o Esc leva a escolha para «Sair» e devolve `None`, ou seja, o fluxo não muda. Sair pede um Enter a seguir. É o padrão State num caso pequeno: o Esc faz uma coisa num submenu e outra aqui.
- Por isso a tabela do fluxo não tem regra para (menu principal, voltar).
- O `super().__init__` chama o construtor do `MenuScreen` com o título e as duas opções.

### A base das salas: `RoomNetwork` e `RoomScreen`

**Problema:** os dois ecrãs das salas abrem a rede ao entrar, fecham-na ao sair, dizem «Sem rede» quando ela falha e só redesenham quando a lista muda. Só diferem no que mostram.

```python
class RoomNetwork(Protocol):
    """What a room's screen needs from its part of the network: the frame's time, and the end."""

    def update(self, frame_ns: int) -> None: ...

    def close(self) -> None: ...


class RoomScreen[N: RoomNetwork](Screen, ABC):
    """A screen with the network on only while it is on: `enter` opens it and `exit` closes it (P5
    p.19), so leaving by Esc or by closing the window never leaves a socket open. It has no
    options: Esc goes back, to the mode, and a line says so. If the network does not open, or fails
    later, the screen says there is none. Each subclass says what the network shows (`_lines`) and
    when that changed (`_version`); the panel is rendered again only then."""

    __slots__ = ("_title", "_open", "_network", "_panel", "_shown")

    def __init__(self, title: str, open_network: Callable[[], N]) -> None:
        self._title: str = title
        self._open: Callable[[], N] = open_network
        self._network: N | None = None  # None off this screen, or with no network
        self._panel: pygame.Surface | None = None  # rendered on the first draw, and on each change
        self._shown: int = 0  # the `_version` the panel shows

    @property
    def network(self) -> N | None:
        """The open part of the network, or None off this screen or with no network."""
        return self._network

    def enter(self) -> None:
        self._panel = None
        try:
            self._network = self._open()
        except OSError:
            self._network = None

    def exit(self) -> None:
        if self._network is not None:
            self._network.close()
            self._network = None
```

- O `RoomNetwork` é um contrato (`Protocol`): o ecrã só precisa de dar o tempo do frame à rede (`update`) e de a fechar (`close`). O `RoomAnnouncer` e o `RoomFinder` de [`rooms.md`](net/rooms.md) cumprem-no sem herdar dele ([bases: Protocol](../../bases.md#protocol-contrato-sem-herança)). O ecrã depende do contrato, e não das classes da rede.
- `RoomScreen[N: RoomNetwork]` é genérica ([bases: Genéricos](../../bases.md#genéricos)). O `N` é o tipo da rede de cada ecrã: no anfitrião é o `RoomAnnouncer`, em quem procura é o `RoomFinder`. Assim, cada filha lê os atributos da sua rede (os IPs, as salas) sem perguntar que rede é.
- Herda do `Screen` e do `ABC`: é uma classe abstrata, um molde incompleto de que não se cria nenhum objeto, só das filhas ([bases: Herança e classes abstratas](../../bases.md#herança-e-classes-abstratas)).
- **Recebe a função que abre a rede, e não a rede aberta.** Um socket só se abre quando o jogador entra no ecrã. Na `app.py`, a função cria um socket verdadeiro; nos testes, cria um com o `FakeSocket` ([`doubles.md`](../tests/doubles.md)).
- **O `enter` abre e o `exit` fecha**, as ações de entrada e de saída da P5 p.19. O fluxo corre o `exit` em qualquer saída: no Esc e também ao fechar a janela, que é o `QUIT` para o EXIT ([`flow.md`](core/flow.md)). Assim nunca fica um socket aberto, nem um anfitrião a anunciar uma sala que já não existe. Cada visita abre um socket novo, e as placas de rede leem-se outra vez.
- Um `OSError` ao abrir (por exemplo, nenhuma placa de rede ligada) deixa a rede a `None`, e o painel diz «Sem rede». O jogo não rebenta.
- O `network` deixa os testes ver a rede aberta. É só de leitura.

```python
    def key_down(self, key: int) -> FlowEvent | None:
        return FlowEvent.BACK if key == BACK_KEY else None

    def update(self, frame_ns: int) -> FlowEvent | None:
        if self._network is not None:
            try:
                self._network.update(frame_ns)
            except OSError:
                self.exit()  # closed, and the panel says there is no network
                self._panel = None
        return None

    def draw(self, surface: pygame.Surface) -> None:
        surface.fill(MENU_BACKGROUND)
        version = self._version()
        if self._panel is None or version != self._shown:
            lines = NO_NETWORK if self._network is None else self._lines(self._network)
            self._panel = render_panels(self._title, (*lines, BACK_HINT), choosable=False)[0]
            self._shown = version
        left = (surface.get_width() - self._panel.get_width()) / 2
        top = (surface.get_height() - self._panel.get_height()) / 2
        surface.blit(self._panel, (left, top))
```

- Sem opções, só o Esc faz alguma coisa: devolve `BACK`, e a tabela leva de volta à escolha do modo.
- O `update` passa o tempo do frame à rede, que anuncia ou lê. Um `OSError` aqui quer dizer que a rede caiu a meio: o ecrã fecha o socket com o seu próprio `exit` e apaga o painel, que se volta a fazer com «Sem rede». Para tentar outra vez, sai-se e volta-se a entrar. Quando o fluxo sair do ecrã, o `exit` corre outra vez e não faz nada, porque a rede já é `None`.
- **O painel só se refaz quando muda:** na primeira vez (`_panel` a `None`) ou quando a `_version` deixa de ser a que o painel mostra (`_shown`). Escrever texto cria imagens novas, como nos menus, e a lista de salas só muda quando uma sala entra ou sai.
- O painel é o dos menus, com `choosable=False`: o mesmo aspeto, nenhuma linha acesa, e por baixo a dica «Esc: voltar». O `(*lines, BACK_HINT)` faz um tuplo com as linhas e a dica no fim: o `*` espalha as linhas lá dentro, como espalha os argumentos de uma função ([bases: Funções](../../bases.md#funções)).

```python
    @abstractmethod
    def _lines(self, network: N) -> Sequence[str]:
        """What the open network shows, above the line that says how to leave."""

    def _version(self) -> int:
        """A number that changes when `_lines` would; the lines never change, unless a subclass
        says otherwise."""
        return 0
```

- O `@abstractmethod` obriga cada filha a dizer o que mostra. Uma filha sem `_lines` não se deixa criar: o Python dá `TypeError`.
- O `_version` tem uma resposta por omissão, 0: as linhas nunca mudam. O anfitrião fica com ela; quem procura redefine-a. É o *Template Method* do menu outra vez: o `draw` tem os passos fixos, e as filhas preenchem dois.

### Criar sala: `HostRoomScreen`

**Problema:** enquanto o anfitrião espera, o ecrã tem de dizer que a sala existe e como o outro jogador a reconhece.

```python
class HostRoomScreen(RoomScreen[RoomAnnouncer]):
    """The "Criar sala" screen: this PC announces its room while the screen is on (ADR 0028). It
    shows the minigame and this PC's IP, which the other player sees next to the room in their
    list. Nobody can join yet: the lobby comes with #19."""

    __slots__ = ()

    def __init__(self, open_announcer: Callable[[], RoomAnnouncer]) -> None:
        super().__init__(HOST_TITLE, open_announcer)

    def _lines(self, network: RoomAnnouncer) -> Sequence[str]:
        addresses = network.addresses[:MAX_ADDRESSES_SHOWN]
        return [MINIGAME_NAMES[network.minigame], WAITING, *(f"Este PC: {ip}" for ip in addresses)]
```

- A rede deste ecrã é o `RoomAnnouncer`, que manda o anúncio a cada meio segundo enquanto o ecrã está aberto ([ADR 0028](../../../decisoes/adr_0028_salas_por_multicast.md)).
- Mostra o minijogo, a espera e os IPs deste PC, um por linha e no máximo três. Quem procura vê o mesmo IP ao lado da sala, e assim sabe qual é a vossa se houver outras na rede. Um PC com placas virtuais (WSL, Hyper-V) tem mais de um IP.
- O `*(... for ip in addresses)` espalha uma linha por IP dentro da lista. O `[:MAX_ADDRESSES_SHOWN]` fica com os três primeiros.
- Ainda ninguém entra na sala: o lobby é a #19.

### Procurar sala: `FindRoomScreen`

**Problema:** quem procura tem de ver as salas que ouve, com o minijogo e o anfitrião, e o painel não pode refazer-se a cada anúncio.

```python
class FindRoomScreen(RoomScreen[RoomFinder]):
    """The "Procurar sala" screen: the rooms heard, each with its minigame and its host's IP,
    in the order they were first heard. The list has no chosen line yet, because Enter does not
    join a room until the lobby (#19)."""

    __slots__ = ()

    def __init__(self, open_finder: Callable[[], RoomFinder]) -> None:
        super().__init__(FIND_TITLE, open_finder)

    def _lines(self, network: RoomFinder) -> Sequence[str]:
        rooms = network.rooms
        if not rooms:
            return (SEARCHING,)
        lines = [f"{MINIGAME_NAMES[room.minigame]} · {room.ip}" for room in rooms[:MAX_ROOMS_SHOWN]]
        if len(rooms) > MAX_ROOMS_SHOWN:
            lines.append(f"e mais {len(rooms) - MAX_ROOMS_SHOWN}")
        return lines

    def _version(self) -> int:
        return 0 if self._network is None else self._network.version
```

- Sem salas, diz que está à procura. Com salas, uma linha por sala, com o minijogo e o IP do anfitrião, pela ordem em que se ouviram: uma sala não salta de lugar quando chega um anúncio.
- No máximo seis linhas de salas; as outras contam-se numa linha «e mais N».
- **O `_version` é a versão da lista de salas**, que só sobe quando uma sala entra ou sai ([`rooms.md`](net/rooms.md)). Cada sala anuncia-se duas vezes por segundo; sem a versão, o painel refazia-se a cada anúncio. Sem rede, é 0.
- **Nenhuma linha está escolhida.** Entrar numa sala só chega com a #19, e uma linha marcada prometia ao Enter uma ação que ainda não existe.

### O desenho de um minijogo e o estado das teclas

**Problema:** o ecrã do jogo tem de desenhar qualquer minijogo e de saber que teclas estão premidas quando o jogo começa ou volta da pausa.

```python
class MatchRenderer[S](Protocol):
    """How a minigame draws a frame between its last two states (interpolation, ADR 0009)."""

    def draw(self, surface: pygame.Surface, previous: S, current: S, alpha: float) -> None: ...


def is_key_down(key: int) -> bool:
    """Whether `key` is down now. SDL keeps the state of every key, even of the presses a menu
    took, so the answer is right as play comes back from the pause."""
    return pygame.key.get_pressed()[key]
```

- O `MatchRenderer` é um contrato: qualquer objeto com este `draw` serve. O do hóquei é o `HockeyRenderer`. O ecrã do jogo não sabe que minijogo desenha.
- O `is_key_down` pergunta ao SDL, a biblioteca por baixo do pygame, se uma tecla está em baixo agora. O SDL guarda o estado de todas as teclas, mesmo das que um menu usou. Por isso, quando o jogador carrega em «Continuar» com o D premido, a resposta para o D é «sim».
- Fica numa função à parte para os testes a trocarem por outra (o conjunto de teclas que querem), sem teclado de verdade.

### O jogo: `PlayingScreen`

**Problema:** a partida tem de continuar igual depois de uma pausa, mas um DFA só se lembra do estado em que está.

```python
class PlayingScreen[S: State[Any]](Screen):
    """The match. The keys go to the keyboard controller, except Esc, which goes back: to the
    pause. The match lives in this object, outside Q: a DFA remembers only its state (P5 p.7), and
    the match has to outlive a pause. `enter` and `exit` do the same whatever the way in or out (P5
    p.19), so a new match is made by the option that asks for one, before the flow moves here."""

    __slots__ = ("_keyboard", "_make_match", "_renderer", "_hud", "_is_down", "_match")

    def __init__(
        self,
        keyboard: KeyboardController,
        make_match: Callable[[KeyboardController], GameLoop[S]],
        renderer: MatchRenderer[S],
        hud: Hud,
        is_down: Callable[[int], bool] = is_key_down,
    ) -> None:
        self._keyboard: KeyboardController = keyboard
        self._make_match: Callable[[KeyboardController], GameLoop[S]] = make_match
        self._renderer: MatchRenderer[S] = renderer
        self._hud: Hud = hud
        self._is_down: Callable[[int], bool] = is_down
        self._match: GameLoop[S] | None = None
```

- **A partida vive neste objeto, fora de Q.** O DFA lembra-se só do ecrã em que está (o estado); o resto (o marcador, as posições, o relógio) é outro tipo de memória. Se a partida fosse um estado, sair para a pausa e voltar perdia-a. Assim, a pausa sai do Jogo e volta a ele, e a partida está onde ficou.
- O ecrã recebe tudo de fora: o teclado, uma função que cria a partida, o desenho do minijogo, o HUD e a pergunta das teclas. É genérico no tipo do estado (`S`), como o `GameLoop` ([bases: Genéricos](../../bases.md#genéricos)), e serve qualquer minijogo.
- O `_match` começa a `None`: antes da primeira escolha, não há partida.

**Problema:** começar uma partida nova e retomar uma pausada entram no mesmo ecrã, mas não podem fazer o mesmo.

```python
    @property
    def match(self) -> GameLoop[S] | None:
        """The match being played or paused, or None before the first one."""
        return self._match

    def new_match(self) -> None:
        """Make a new match, which starts when the flow enters this screen; the old one is dropped."""
        self._match = self._make_match(self._keyboard)

    def enter(self) -> None:
        """Start or resume the match, with the movement keys that are already down (ADR 0024)."""
        self._loop().resume()  # a new match was never paused, and resume leaves it as it is
        self._keyboard.hold_pressed(self._is_down)

    def exit(self) -> None:
        """Stop the clock and let go of every key, whether to the pause, to the end or out."""
        self._loop().pause()
        self._keyboard.let_go()
```

- **O `new_match` é a ação das opções «Contra a IA» e «Revanche».** Corre antes de o fluxo entrar aqui. Retomar a pausa («Continuar» ou Esc) não tem ação, e a partida fica a mesma.
- Porque não decidir no `enter` se a partida é nova? Porque o `enter` teria de saber de onde se veio, e a P5 p.19 diz que a ação de entrada faz o mesmo seja qual for o caminho. Assim, cada `enter` e cada `exit` fazem sempre o mesmo, e quem pede uma partida nova é a opção que o diz.
- **O `enter`** retoma o relógio da partida. Numa partida nova, que nunca pausou, o `resume` não faz nada ([`loop.md`](core/loop.md)). Depois, passa ao teclado as teclas de movimento que já estão premidas, que contam logo ([`keyboard.md`](core/keyboard.md), ADR 0024).
- **O `exit`** para o relógio e o teclado larga tudo. Corre ao ir para a pausa, ao acabar a partida e ao fechar a janela a meio. As teclas largadas durante a pausa nunca chegam ao teclado, porque é o menu que as recebe, e o `let_go` resolve isso: manda um `Neutral` no tick seguinte.
- O `_loop` devolve a partida ou rebenta, se não houver (último bloco).

**Problema:** no jogo, as teclas vão para o controlador de teclado, menos a que abre a pausa.

```python
    def key_down(self, key: int) -> FlowEvent | None:
        if key == BACK_KEY:
            return FlowEvent.BACK
        self._keyboard.press(key)
        return None

    def key_up(self, key: int) -> None:
        self._keyboard.release(key)
```

- O Esc devolve `BACK`, e a tabela leva à pausa. O Esc nunca chega ao teclado, e por isso o `KeyBindings` recusa-o como tecla de uma ação ([`keyboard.md`](core/keyboard.md)).
- As outras teclas vão para o controlador, que as põe na fila até ao próximo tick (Command e Event Queue, P4).
- Nos menus, as teclas não chegam ao teclado: cada ecrã trata as suas. É isto que a issue pedia: com a pausa aberta, as teclas não vão para a fila do teclado.

**Problema:** a partida tem de avançar a cada frame e o fluxo tem de saber quando ela acaba.

```python
    def update(self, frame_ns: int) -> FlowEvent | None:
        loop = self._loop()
        loop.advance(frame_ns)
        return None if loop.current.outcome is Outcome.PLAYING else FlowEvent.MATCH_ENDED

    def draw(self, surface: pygame.Surface) -> None:
        loop = self._loop()
        self._renderer.draw(surface, loop.previous, loop.current, loop.alpha)
        self._hud.draw(surface, loop.current)  # over the minigame: the score, and who won at the end

    def _loop(self) -> GameLoop[S]:
        if self._match is None:
            raise RuntimeError("no match: the option that leads here must call new_match first")
        return self._match
```

- O `update` avança o game loop com o tempo do frame ([`loop.md`](core/loop.md)). Se o estado disser que alguém ganhou (`outcome` diferente de `PLAYING`, ADR 0021), devolve `MATCH_ENDED`, e a tabela leva ao fim.
- Só o ecrã do jogo avança a partida. Nos outros ecrãs, o relógio da partida está parado.
- O `draw` desenha o minijogo entre os dois últimos estados e põe o HUD por cima, como a `app.py` fazia antes.
- O `_loop` rebenta com uma mensagem clara se alguém entrar no jogo sem ter criado a partida: é um erro de quem montou os ecrãs, e é melhor vê-lo logo.

### A pausa: `PauseScreen`

**Problema:** a pausa tem de mostrar a partida parada por baixo, mais escura, para o jogador saber onde está.

```python
class PauseScreen(MenuScreen):
    """The pause, over the stopped match, darkened. It has only the options that do something in
    M1: "Opções" comes in when there is something in it. Esc goes back, that is, to the match."""

    __slots__ = ("_under", "_dim")

    def __init__(self, under: Screen) -> None:
        super().__init__("PAUSA", (
            MenuItem("Continuar", FlowEvent.RESUME),
            MenuItem("Menu principal", FlowEvent.TO_MENU),
            MenuItem("Sair", FlowEvent.QUIT),
        ))
        self._under: Screen = under
        self._dim: pygame.Surface | None = None  # made on the first draw, at the window's size

    def _draw_under(self, surface: pygame.Surface) -> None:
        self._under.draw(surface)
        if self._dim is None or self._dim.get_size() != surface.get_size():
            self._dim = pygame.Surface(surface.get_size())  # black, as every new surface
            self._dim.set_alpha(DIM_ALPHA)
        surface.blit(self._dim, (0, 0))
```

- Três opções: Continuar, Menu principal e Sair. As Opções da decisão de 1 nov não aparecem enquanto não tiverem nada (ADR 0024).
- O Esc usa o `back` da base e devolve `BACK`. Na tabela, (pausa, voltar) leva ao jogo: o Esc abre e fecha a pausa.
- **O que fica por baixo** é o ecrã do jogo, que a pausa recebe no construtor (`under`). A pausa pede-lhe que se desenhe e escurece-o com uma imagem preta meio transparente (o `set_alpha`, 150 em 255). A imagem preta faz-se uma vez e reaproveita-se.
- A pausa não conhece a partida, só um `Screen` que se sabe desenhar. Os testes dão-lhe um ecrã que pinta tudo de uma cor.

### O fim da partida: `MatchOverScreen`

**Problema:** o fim aparece sem o jogador o pedir, e uma tecla carregada para o jogo nesse instante não pode escolher a revanche por ele.

```python
class MatchOverScreen(MenuScreen):
    """The end of a match, over its last frame, where the HUD shows who won. It comes without the
    player asking for it, so for a moment it ignores the keys: a key meant for the match must not
    choose for the player. Until then it shows no options either, so every option on screen takes
    keys. Esc goes back, to the main menu."""

    __slots__ = ("_under", "_shown_ns")

    def __init__(self, under: Screen, rematch: Callable[[], None]) -> None:
        super().__init__(None, (
            MenuItem("Revanche", FlowEvent.REMATCH, rematch),
            MenuItem("Menu principal", FlowEvent.TO_MENU),
        ))
        self._under: Screen = under
        self._shown_ns: int = 0

    def enter(self) -> None:
        super().enter()
        self._shown_ns = 0

    def update(self, frame_ns: int) -> FlowEvent | None:
        self._shown_ns += frame_ns
        return None

    def key_down(self, key: int) -> FlowEvent | None:
        return super().key_down(key) if self._ready() else None

    def draw(self, surface: pygame.Surface) -> None:
        if self._ready():
            super().draw(surface)
        else:
            self._draw_under(surface)  # the result alone, until the options take keys

    def _ready(self) -> bool:
        """Whether the moment that ignores the keys is over."""
        return self._shown_ns >= END_INPUT_DELAY_NS

    def _draw_under(self, surface: pygame.Surface) -> None:
        self._under.draw(surface)

    def _panel_top(self, surface: pygame.Surface, panel: pygame.Surface) -> float:
        return surface.get_height() / 2 + END_MENU_OFFSET
```

- Duas opções, Revanche e Menu principal, sem título: o HUD, desenhado pelo ecrã do jogo por baixo, já mostra quem ganhou e o resultado.
- **A revanche** recebe a função que cria a partida nova (`rematch`, que na `app.py` é o `new_match` do ecrã do jogo). O fim não conhece o ecrã do jogo para isso: recebe só a função.
- **Meio segundo sem teclas:** o `enter` põe o contador a zero, o `update` soma o tempo de cada frame, e o `key_down` ignora tudo até passar o meio segundo (o `_ready`). Sem isto, um Espaço ou um Enter carregado no último instante da partida escolhia logo a revanche. Os outros ecrãs não precisam disto, porque o jogador chega lá por escolha sua.
- **Nesse meio segundo, as opções não aparecem:** o `draw` mostra só o último frame do jogo, com o resultado. Se as opções aparecessem logo, um Enter carregado nesse instante perdia-se sem o jogador perceber porquê. Assim, tudo o que está no ecrã responde às teclas. O mesmo `_ready` decide as duas coisas, e por isso não se desencontram.
- A seleção começa na Revanche (o `enter` da base), que é o que mais se escolhe a seguir a uma partida.
- O Esc devolve `BACK`, e a tabela leva ao menu principal.
- O painel fica abaixo do centro do ecrã (`END_MENU_OFFSET`), por baixo do resultado do HUD, que está centrado.

## Matéria usada

| Tópico | Slides | No código |
|---|---|---|
| State: um objeto por estado, a mesma chamada faz coisas diferentes | P4 pp.20–22 | `Screen` e as subclasses; o Esc em cada ecrã |
| Objetos de estado: a base com os métodos vazios | P5 p.20 | `Screen` |
| Comportamentos diferentes, sem `if` sobre o estado | P5 p.21 | `key_down`, `update` e `draw` de cada ecrã |
| Ciclo de vida: enter e exit fazem o mesmo venha-se de onde vier | P5 p.19 | o `enter` dos menus e do jogo; a partida nova é ação da opção |
| O DFA só se lembra do estado | P5 p.7 | a partida vive no `PlayingScreen`, fora de Q |
| Command e Event Queue: as teclas viram comandos na fila | P4 pp.3–7 e 34–35 | o `PlayingScreen` passa as teclas ao `KeyboardController` |
| Game Loop | P4 p.24 | o `update` do jogo avança o `GameLoop` |
| Herança para uma interface comum | P3, P5 p.20 | `Screen`, `MenuScreen`, `RoomScreen` |
| Ciclo de vida: o enter abre a rede e o exit fecha-a | P5 p.19 | `RoomScreen` |
| Sockets UDP e multicast | P8 pp.14 e 18–19 | os ecrãs das salas abrem-nos e fecham-nos ([`rooms.md`](net/rooms.md)) |

Fora dos slides: o *Template Method* (`_draw_under` e `_panel_top`; `_lines` e `_version`), o `Protocol` genérico, a classe abstrata genérica `RoomScreen`, os painéis feitos uma vez (uma cache, como no HUD) e refeitos só quando a versão muda, o meio segundo sem teclas no fim, o marcador além da cor (acessibilidade).

## Perguntas que o docente pode fazer

1. **Onde está o padrão State?** Cada ecrã é um objeto com os mesmos métodos. A janela chama `flow.screen.key_down(tecla)` sem saber qual é, e cada ecrã responde à sua maneira. O Esc recua num menu, abre a pausa no jogo e leva a escolha para Sair no menu principal.
2. **No livro, cada estado devolve o estado seguinte. Porque é que os vossos não?** Os nossos devolvem só o que aconteceu (um `FlowEvent`), e a tabela do `flow.py` decide o resto. Assim, todas as transições estão num sítio, como pede a P5 p.16, e testam-se sem pygame. A P5 pp.20–24 junta as duas formas desta maneira.
3. **Como é que a partida sobrevive à pausa?** A partida vive no objeto do ecrã do jogo. Ir para a pausa corre o `exit` do jogo, que para o relógio sem apagar a partida, e voltar corre o `enter`, que o retoma.
4. **Como sabe o ecrã do jogo se a partida é nova ou retomada?** Não sabe, nem precisa. A partida nova é criada pela opção que a pede, antes de entrar. O `enter` faz sempre o mesmo (P5 p.19).
5. **Porque é que o ecrã de fim ignora as teclas durante meio segundo?** Porque aparece sem o jogador o pedir. Uma tecla carregada para o jogo no último instante escolheria a revanche sem querer. Nesse meio segundo, as opções não aparecem, para nada no ecrã ignorar teclas.
6. **Porque é que os menus não escrevem o texto em cada frame?** Porque o pygame cria uma imagem nova de cada vez que escreve um texto. Os painéis fazem-se uma vez, um por cada opção escolhida, e os frames seguintes reaproveitam-nos.
7. **Como é que a pausa desenha o jogo por baixo sem conhecer a partida?** Recebe o ecrã do jogo como um `Screen` e pede-lhe que se desenhe. Depois, escurece-o.
8. **O Esc no menu principal sai do jogo?** Não. Leva a escolha para «Sair», e é preciso um Enter. Assim, dois Esc seguidos num submenu nunca fecham o jogo por engano.
9. **Porque abrem o socket ao entrar no ecrã e não no arranque do jogo?** Porque só esse ecrã precisa dele. O `enter` abre e o `exit` fecha (P5 p.19), e o fluxo corre o `exit` em qualquer saída, até ao fechar a janela. Um anfitrião que saiu nunca fica a anunciar uma sala vazia, e cada visita lê outra vez as placas de rede.
10. **O que acontece se a rede cair a meio?** O `update` da rede dá `OSError`. O ecrã fecha o socket e mostra «Sem rede», com o que fazer. O jogo continua, e o Esc volta ao modo.
11. **Porque é que a lista de salas não tem uma linha escolhida?** Porque escolher uma sala para entrar só chega com o lobby (#19). Uma linha marcada prometia ao Enter uma ação que ainda não existe.
12. **Porque é que o `RoomScreen` é abstrato e o `MenuScreen` não?** Os menus que só mudam nos dados são objetos do `MenuScreen`. Os dois ecrãs das salas mudam no código: cada um diz o que mostra (`_lines`), e o `@abstractmethod` obriga-os a isso.
13. **Como sabe o ecrã de procura quando redesenhar?** Pela versão da lista de salas, que só sobe quando uma sala entra ou sai. Os anúncios que repetem uma sala conhecida não mudam a versão, e o painel fica.
