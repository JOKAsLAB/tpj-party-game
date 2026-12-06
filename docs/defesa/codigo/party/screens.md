# `party/screens.py`

**Em resumo:** cada ecrã do jogo (o menu, a escolha, criar e procurar sala, entrar numa sala, o lobby, o jogo, a pausa, o fim, e a partida em rede com o menu por cima e o fim dela) é um objeto. A janela passa as teclas, o tempo e o desenho ao ecrã que está aberto, sem perguntar qual é, e por isso a mesma tecla faz coisas diferentes em cada ecrã: o Esc recua num menu, abre a pausa no jogo contra a IA e, em rede, abre um menu sem parar a partida. Os menus fora da partida desenham-se por cima do fundo do jogo, uma imagem que pedem ao mesmo balcão de onde vem o som.

## A ideia, sem código

Pensa num leitor de música com um só botão. Com a música a tocar, o botão pausa; em pausa, o botão toca. Quem carrega não muda de botão: o que o botão faz depende do estado em que o leitor está. Se o leitor tivesse de perguntar «estou a tocar? estou em pausa? estou desligado?» de cada vez que se carrega, cada estado novo obrigava a mexer em todas as perguntas.

Aqui, cada estado é um objeto com os mesmos métodos: `key_down` (uma tecla desceu), `update` (passou um frame), `draw` (desenha-te), `enter` e `exit`. A janela chama sempre os mesmos métodos no ecrã aberto, e cada ecrã responde à sua maneira.

Na matéria, é o padrão **State** (P4 pp.20–22) e os **objetos de estado** da P5 (pp.19–24). O mapa de qual ecrã vem a seguir não está aqui: está na tabela de [`flow.md`](core/flow.md). Os ecrãs dizem *o que aconteceu* (um `FlowEvent`), e a tabela diz *para onde se vai*. A decisão está no [ADR 0024](../../../decisoes/adr_0024_fluxo_do_jogo.md). Uma exceção, desde a #15: o fim da partida não sai do `update` do ecrã. O ecrã publica-o como evento de jogo, e quem o ouve diz à tabela ([ADR 0033](../../../decisoes/adr_0033_eventos_de_jogo.md)).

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
CODE_NOTICE: str = "Tinta {} desbloqueada"  # under the main menu, with the code that was typed
MINIGAME_NAMES: dict[MinigameId, str] = {
    MinigameId.HOCKEY: "Hóquei", MinigameId.PAINT: "Pinta a arena", MinigameId.PETANQUE: "Petanca",
}
HOST_TITLE: str = "CRIAR SALA"
FIND_TITLE: str = "PROCURAR SALA"
WAITING: str = "À espera de outro jogador…"
SEARCHING: str = "À procura de salas…"
NO_NETWORK: tuple[str, ...] = ("Sem rede.", "Liga o Wi-Fi e volta a entrar.")
ROOM_TAKEN: tuple[str, ...] = ("Este PC já tem uma sala.", "Fecha o outro jogo e volta.")
JOIN_TITLE: str = "A ENTRAR"
JOINING: str = "A ligar à sala…"
JOIN_FAILED: tuple[str, ...] = ("Não deu para entrar.", "A sala fechou ou está cheia.")
LOBBY_TITLE: str = "SALA"
YOU_WAITING: str = "Tu: Enter para começar"
YOU_READY: str = "Tu: a postos"
OTHER_WAITING: str = "Outro jogador: a decidir"
OTHER_READY: str = "Outro jogador: a postos"
OTHER_LEFT: str = "O outro jogador saiu."
CONNECTION_LOST: str = "A ligação caiu."
BACK_HINT: str = "Esc: voltar"  # on the screens with no options, where nothing else says how to leave
LOBBY_HINT: str = "Esc: sair da sala"
ROOM_MENU_TITLE: str = "A PARTIDA CONTINUA"  # not "PAUSA": a room's match never stops (ADR 0031)
LEAVE_ROOM: str = "Sair da sala"
ROOM_END_OPTIONS: tuple[str, ...] = ("Revanche", LEAVE_ROOM)  # at the end of a room's match, before this yes
REMATCH_OPTION: int = 0  # "Revanche" is first, the choice most often wanted
MAX_ROOMS_SHOWN: int = 6  # rooms listed at most; with more, a line says how many are left out
MAX_ADDRESSES_SHOWN: int = 3  # this PC's IPs on the host's screen, one per line: Wi-Fi and a few virtual
```

- **As teclas dos menus:** as setas ou o W e o S mexem a escolha; o Enter, o Enter do teclado numérico ou o Espaço confirmam. Assim, a mão esquerda chega a tudo (WASD, Espaço e Esc), o que ajuda quem joga só com uma mão. São `frozenset`, conjuntos que não mudam, e perguntar se uma tecla está num conjunto é rápido.
- **O marcador:** a opção escolhida tem outra cor *e* um `>` à esquerda. A escolha nunca depende só da cor, para quem não distingue cores (regra de acessibilidade do `CLAUDE.md` partilhado e das lentes do projeto).
- **Os tamanhos de letra** são grandes por defeito, em constantes. Um tamanho ajustável fica para as Opções, quando existirem.
- **O `END_INPUT_DELAY_NS`:** meio segundo, em nanossegundos, como o resto do tempo do jogo ([bases: Tempo em nanossegundos](../../bases.md#tempo-em-nanossegundos)). Explica-se no ecrã do fim.
- A cor do texto e a do fundo dos painéis vêm do HUD (`TEXT_COLOUR`, `BACKDROP_COLOUR`), para os menus e o marcador terem o mesmo aspeto ([`hud.md`](core/hud.md)).
- **O `MENU_BACKGROUND`** é a cor lisa por trás dos menus fora da partida. Desde a #49, só se pinta quando não há a imagem do fundo: nos testes e nas ferramentas, com o serviço de imagens nulo ([`draw_menu_background`](#o-fundo-dos-menus-draw_menu_background), abaixo).
- **O nome de cada minijogo** vive num só sítio, o `MINIGAME_NAMES`: o menu da escolha e as salas mostram o mesmo. Tem os três: a Pinta e a petanca ganharam o seu nome com o seu id (`MinigameId.PAINT`, ADR 0037; `MinigameId.PETANQUE`, #33). Ter o nome não põe o minijogo no menu: o menu mostra só os que têm partida contra a IA (`AGAINST_AI`, na `app.py`). Cada minijogo novo acrescenta uma linha, e o teste `test_every_minigame_has_a_name_to_show` falha se faltar.
- **Os textos das salas:** os dois títulos, a espera, a procura e o «Sem rede», que diz também o que fazer. O `BACK_HINT` só aparece nos ecrãs das salas: não têm opções, e sem ele nada dizia como sair. Nos menus, o Esc volta atrás por convenção.
- **Os textos do lobby (#19).** Cada falha diz o que aconteceu e, quando há alguma coisa a fazer, o quê: «Este PC já tem uma sala. Fecha o outro jogo e volta.» O «sim» de cada jogador lê-se nas palavras («a postos», «a decidir»), e não numa cor. No lobby, a dica do Esc é outra, «Esc: sair da sala», porque aí o Esc acaba a sala para os dois.
- **Os textos da partida em rede (passo 3b da #19, ADR 0032).** O título do menu por cima da partida é «A PARTIDA CONTINUA», e não «PAUSA», porque a partida não para: o título diz o que acontece. «Sair da sala» substitui «Menu principal» no fim, porque sair do fim em rede acaba a sala para os dois. A revanche é a primeira opção (`REMATCH_OPTION`), como contra a IA.
- Os textos são constantes, e não estão espalhados pelo código, para os testes compararem com os mesmos nomes e para uma tradução mexer num só sítio.
- Do pacote da rede, o ficheiro importa só o que os ecrãs leem: o `LobbyEvent` ([`lobby.md`](net/lobby.md)), a `Room` e as duas redes das salas ([`rooms.md`](net/rooms.md)), o `Listener` e a `RoomSession` ([`session.md`](net/session.md)), e os lugares do anfitrião e do convidado, `HOST_SEAT` e `GUEST_SEAT` ([`remote_match.md`](net/remote_match.md)). Nenhum ecrã toca num socket.
- **Os dois limites** (6 salas e 3 IPs) guardam o painel dentro da janela, com a letra de 48 px. Um teste confirma que cabe ([`test_screens.md`](../tests/test_screens.md)).
- **O `CODE_NOTICE`** é a linha que aparece debaixo do menu principal quando se escreve um código (#40). O `{}` é onde o `format` põe o nome do código em maiúsculas: «Tinta CORAL desbloqueada». Do NDFA dos códigos, o ficheiro importa o alfabeto, o símbolo das outras teclas e o `CodeRecogniser` ([`codes.md`](core/codes.md)).

### O som da interface: `interface_sound`

**Problema:** cada tecla que mexe num menu tem de ter resposta no ouvido, não só no ecrã. Mas os ecrãs não podem saber que classe faz o som, nem precisar de uma placa de som nos testes.

```python
def interface_sound(sound: Sound) -> None:
    """Play a sound of the interface through the Service Locator (P4 pp.36-37): the screens never
    know which provider makes it, and the null service keeps the tests silent."""
    services.get_audio().play(sound)
```

- **Service Locator (P4 pp.36–37):** o ecrã pede o áudio ao `services` e toca. No jogo, responde o `MixerAudio`; nos testes, o `NullAudio`, que não faz nada, ou o `RecordingAudio`, que anota ([`services.md`](core/services.md)). Os ecrãs não mudam entre os dois.
- **Porque não pelo construtor:** os sons vêm de todos os ecrãs, porque os menus e os painéis os herdam do `MenuScreen` e do `PanelScreen`. Pelo construtor, o áudio tinha de passar por todos, e pelos testes de todos, só para tocar um clique (ADR 0034).
- **Três sons para a interface toda** (#41): `MENU_MOVE` quando a escolha mexe, `MENU_CONFIRM` quando se escolhe ou se diz «sim», `MENU_BACK` no Esc que volta atrás, sai de uma sala ou abre a pausa. Uma tecla que não faz nada não soa: o som diz que a tecla fez alguma coisa. Desde a #40 há um quarto, o `CODE_ACCEPTED`, quando um código entra no menu principal.
- A função é uma linha, mas tem nome: lê-se `interface_sound(Sound.MENU_MOVE)` em vez de `services.get_audio().play(…)` em cada sítio, e a docstring diz o padrão uma vez.

### O fundo dos menus: `draw_menu_background`

**Problema:** os menus fora da partida passaram a ter uma imagem de fundo (#49, ADR 0060). Os ecrãs não sabem ler ficheiros, e nos testes não há imagens.

```python
def draw_menu_background(surface: pygame.Surface) -> None:
    """What the menus outside a match go over: the picture from the images service, asked for on
    each frame as the sounds are (P4 pp.36-37; ADR 0060), or the plain colour with the null
    service. A blit at the corner and no scaling: the picture is made at the window's size."""
    picture = services.get_images().menu_background()
    if picture is None:
        surface.fill(MENU_BACKGROUND)
    else:
        surface.blit(picture, (0, 0))
```

- **Service Locator (P4 pp.36–37), como o som:** o ecrã pede a imagem ao `services`. No jogo, responde o `LoadedImages`, com o PNG já convertido para o formato da janela ([`images.md`](core/images.md)); nos testes, o `NullImages`, que não tem imagem ([`services.md`](core/services.md)).
- **Sem imagem, a cor lisa de antes.** Assim, os testes que já existiam continuam a ver o `MENU_BACKGROUND`, e nenhum mudou.
- **Com imagem, um `blit` no canto** (PyGame 101 p.5): copia os píxeis do fundo para a janela. Não se escala, porque o script fez o fundo do tamanho da janela, e escalar em cada frame custava tempo.
- **Pede em cada frame**, e não guarda a imagem: pedir é ler um campo, e assim o ecrã segue o provider que estiver no locator, como o `interface_sound`.
- **Só os menus fora da partida** a usam: o menu principal, a escolha, as salas e o lobby. A pausa e o fim desenham-se por cima da partida, e um fundo tapava-a.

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
    behave differently are subclasses. A menu makes its panel once, the first time it is drawn,
    and every frame after that draws the same tree; moving the choice renders nothing."""

    __slots__ = ("_title", "_items", "_chosen", "_panel")

    def __init__(self, title: str | None, items: Sequence[MenuItem]) -> None:
        if not items:
            raise ValueError("a menu needs at least one option")
        self._title: str | None = title
        self._items: tuple[MenuItem, ...] = tuple(items)
        self._chosen: int = 0
        self._panel: MenuPanel | None = None  # made on the first draw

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

- O menu de escolha do minijogo é um **objeto desta classe com os seus dados**, criado na `app.py`; o dos modos é um `ChangingMenuScreen`, mais abaixo. Só os ecrãs que se comportam de outra maneira (o menu principal, o menu dos modos, o jogo, a pausa, o fim) são subclasses. Um estado que só difere nos dados não precisa de uma classe própria.
- Um menu sem opções é recusado logo, com `ValueError`.
- O `_chosen` é o número da opção escolhida. O `chosen` (sem `_`) devolve a opção, para os testes e para quem precisar de ler.
- O `items` dá as opções por ordem. É um tuplo, que não se pode mudar. Um teste da `app.py` usa-o para confirmar que cada opção de cada menu tem regra na tabela.
- **O `enter` põe a escolha na primeira opção.** É a ação de entrada da P5 p.19: corre uma vez ao entrar, venha o jogador de onde vier. A primeira opção é a mais pedida (Jogar, Continuar, Revanche).

**Problema:** cada tecla tem de mexer a escolha, confirmá-la ou voltar atrás.

```python
    def key_down(self, key: int) -> FlowEvent | None:
        if key in UP_KEYS:
            self._move(-1)
        elif key in DOWN_KEYS:
            self._move(1)
        elif key in CONFIRM_KEYS:
            interface_sound(Sound.MENU_CONFIRM)
            item = self._items[self._chosen]
            if item.action is not None:
                item.action()
            return item.event
        elif key == BACK_KEY:
            return self.back()
        return None

    def _move(self, step: int) -> None:
        """Move the choice `step` options, wrapping around. With one option nothing moves, so
        nothing sounds: a sound says something changed."""
        if len(self._items) > 1:
            self._chosen = (self._chosen + step) % len(self._items)
            interface_sound(Sound.MENU_MOVE)

    def back(self) -> FlowEvent | None:
        """What Esc means on this menu, and how it sounds: going back, unless a subclass says otherwise."""
        interface_sound(Sound.MENU_BACK)
        return FlowEvent.BACK
```

- Para cima e para baixo, o `_move` mexe a escolha, e ela dá a volta: o `%` é o resto da divisão, e `(0 - 1) % 3` dá 2. Da primeira opção, para cima, vai-se à última. Num menu de uma só opção, as setas não mexem nada, e por isso não soam. Hoje nenhum menu do jogo tem uma só opção; a regra fica no sítio onde se mexe a escolha, para valer em todos.
- Confirmar corre a ação da opção, se tiver, e devolve o símbolo dela ao fluxo. A ação corre antes de o fluxo mudar de ecrã, e é por isso que a partida já existe quando o ecrã do jogo entra.
- O Esc (`BACK_KEY`, de [`keyboard.md`](core/keyboard.md)) chama o `back`, que por omissão devolve `BACK`. Está num método à parte para o menu principal o poder redefinir.
- Outras teclas não fazem nada, devolvem `None` e não soam.
- **Os sons** ([`interface_sound`](#o-som-da-interface-interface_sound)): mexer soa a `MENU_MOVE`, confirmar a `MENU_CONFIRM`. O som do Esc está no `back`, e não no `key_down`, porque é o `back` que sabe o que o Esc fez: aqui volta atrás e soa a `MENU_BACK`; no menu principal só mexe a escolha, e soa a `MENU_MOVE`. A pausa e o fim contra a IA são menus, e herdam estes sons sem uma linha a mais.

**Problema:** desenhar o menu em cada frame não pode criar imagens novas em cada frame.

```python
    def draw(self, surface: pygame.Surface) -> None:
        self._draw_under(surface)
        if self._panel is None:
            self._panel = MenuPanel(self._title, [item.label for item in self._items])
        self._panel.choose(self._chosen)
        draw_panel(surface, self._panel, self._panel_top(surface, self._panel.node.size[1]))

    def _draw_under(self, surface: pygame.Surface) -> None:
        """What the menu goes over: the menus' background, unless a subclass says otherwise."""
        draw_menu_background(surface)

    def _panel_top(self, surface: pygame.Surface, height: int) -> int:
        """Where the menu's panel, `height` pixels tall, starts: centred, unless a subclass says otherwise."""
        return centred(surface.get_height(), height)
```

- O pygame cria uma imagem nova (uma `Surface`) de cada vez que escreve um texto. Escrever as opções em cada frame criava dezenas de imagens por segundo, e o `CLAUDE.md` partilhado proíbe criar objetos a cada frame nos caminhos quentes. Por isso, no primeiro desenho, o menu monta o seu painel, um ramo da árvore da interface com todo o texto já escrito (o `MenuPanel`, no bloco seguinte). Os frames seguintes desenham a mesma árvore.
- **Mudar a escolha não escreve texto.** O `choose` passa a escolha do menu ao painel em cada frame, e o painel só mexe em alguma coisa quando ela mudou: troca duas imagens e muda o marcador de linha.
- **O `draw_panel` põe o painel no sítio e desenha-o:** centrado na horizontal, à altura que o `_panel_top` disser. O ecrã só põe a raiz do painel; a árvore põe o resto.
- O `draw` segue sempre os mesmos passos e deixa duas perguntas às subclasses: o que fica por baixo do menu (`_draw_under`) e a que altura fica o painel (`_panel_top`). A pausa e o fim respondem de outra maneira. Esta forma de organizar, um método da base com passos fixos e pontos que as filhas redefinem, é o padrão *Template Method*, que não está nos slides.
- O `_panel_top` recebe a altura do painel, um inteiro, e devolve um inteiro: as posições da árvore são píxeis inteiros, e o `centred` arredonda como o pygame ([`panel.md`](ui/panel.md)).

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

- **Desde a #17, o painel é um ramo do scene graph da P9 p.16** ([`node.md`](ui/node.md), ADR 0035). Antes, uma função (`render_panels`) fazia uma imagem pronta para cada linha escolhida, e o ecrã colava a certa. Agora há um só painel, feito de nós: o fundo é a raiz, e o título e as linhas são filhos dele.
- O ficheiro importa, do `party/ui/`, o `BoxNode` e o `ImageNode` ([`node.md`](ui/node.md)) e o `centred` e a `column` ([`panel.md`](ui/panel.md)).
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

- `node`, `lines` e `marker` deixam os testes ver a árvore ([`test_screens.md`](../tests/test_screens.md)).
- **O `choose` não faz nada** quando não há linhas para escolher, ou quando a linha já é a escolhida. Como os ecrãs o chamam em cada frame, este segundo caso é o de quase todos os frames.
- **Mudar a escolha:** a linha que estava escolhida volta à imagem normal, a nova recebe a da cor da escolha, e o marcador passa a ser filho da nova. O `add` tira-o da linha antiga ([`node.md`](ui/node.md)). O marcador nunca muda de deslocamento: é a árvore que o põe à esquerda da linha nova. Nenhum texto se escreve.
- **O `draw_panel`** é uma função do módulo, para os menus e os ecrãs que não são menus a usarem da mesma maneira. Põe a raiz centrada na horizontal, à altura `top`, e desenha a árvore.
- **Custo:** o desenho do menu principal passou de 70 para 90 µs por frame com a árvore, porque cada linha se mistura com o fundo em cada frame, em vez de se colar uma imagem já composta. É 0,54% de um frame a 60 FPS, e não se otimiza ([`measure_draw.md`](../tools/measure_draw.md)).
- Ao píxel, os menus e os painéis ficaram iguais aos de antes da árvore, comparados em 64 estados e 3 tamanhos de janela.

### O menu que muda com uma escolha anterior: `ChangingMenuScreen`

**Problema:** as opções do menu dos modos dependem do minijogo escolhido no ecrã antes. A petanca tem três níveis contra a IA, o hóquei e a Pinta um, e só os minijogos do `NETWORKED` oferecem «Criar sala» e «Procurar sala».

```python
class ChangingMenuScreen(MenuScreen):
    """A menu whose options hang on a choice made on an earlier screen, as the modes hang on the
    minigame: a minigame not yet played over the network offers no rooms. `options` gives them, and
    each visit reads them again; the panel is made again only when they changed."""

    __slots__ = ("_options",)

    def __init__(self, title: str | None, options: Callable[[], Sequence[MenuItem]]) -> None:
        super().__init__(title, options())
        self._options: Callable[[], Sequence[MenuItem]] = options

    def enter(self) -> None:
        items = tuple(self._options())
        if not items:
            raise ValueError("a menu needs at least one option")
        if items != self._items:
            self._items = items
            self._panel = None  # made again on the next draw, with these options
        super().enter()
```

- **Recebe uma função, e não as opções:** `options` é uma função sem argumentos que devolve as opções de agora. Na `app.py` é a `modes`, que pergunta ao `MinigameChoice` se o minijogo escolhido já se joga em rede ([`app.md`](app.md)).
- **Lê as opções em cada visita, no `enter`**, a ação de entrada da P5 p.19. Entre visitas, o menu não muda: nunca muda debaixo dos olhos do jogador.
- **Refaz o painel só se as opções mudaram.** Pôr o `_panel` a `None` faz o `draw` seguinte fazê-lo outra vez, com as opções novas; se forem as mesmas, fica o painel que já existe e não se escreve texto novo. Dois `MenuItem` com os mesmos campos são iguais (`==`), porque são uma dataclass.
- **O `super().enter()` vem no fim**, e põe a escolha na primeira opção. Assim, a escolha nunca aponta para uma opção que deixou de existir: vinda da petanca com «Procurar sala» (a 5.ª opção) escolhida, o hóquei tem só três.
- **É uma subclasse, e não um `MenuScreen` com mais um parâmetro**, porque se comporta de outra maneira (relê as opções), como a regra deste ficheiro diz: os menus que só mudam nos dados são objetos do `MenuScreen`; os que mudam no comportamento são subclasses.
- **Alternativa que ficou de lado:** um estado do DFA por minijogo («modos do hóquei», «modos da Pinta»). Duplicava as regras do fluxo a cada minijogo novo, e o minijogo é uma escolha do jogador, não um estado do fluxo (P5 p.7; ADR 0024 e 0039).

### A letra de uma tecla: `key_symbol`

**Problema:** o NDFA dos códigos lê letras, e o pygame dá números de teclas.

```python
def key_symbol(key: int) -> str:
    """The symbol of the codes' alphabet a key stands for: its letter, or one symbol for any other
    key. pygame names a letter key by the letter the keyboard's layout puts on it."""
    name = pygame.key.name(key)
    return name if len(name) == 1 and name in ALPHABET else OTHER_KEY
```

- `pygame.key.name` dá o nome de uma tecla: `"c"` para o C, `"return"` para o Enter, `"up"` para a seta.
- **Uma letra fica a letra; tudo o resto é `?`** (`OTHER_KEY`), o símbolo de «outra tecla» do alfabeto Σ dos códigos ([`codes.md`](core/codes.md)). O `len(name) == 1` deixa de fora nomes como `"return"`; o `in ALPHABET` deixa de fora números e sinais, como `"1"`.
- **O nome vem da disposição do teclado.** Num teclado francês (AZERTY), a tecla onde está o A dá `"a"`. Por isso os códigos escrevem-se como se leem nas teclas, seja qual for o teclado.
- Esta tradução está aqui, e não no `codes.py`, porque usa o pygame. O autómato fica em Python puro, e testa-se sem janela.

### O menu principal: `MainMenuScreen`

**Problema:** se o Esc saísse do jogo no menu principal, dois Esc seguidos num submenu fechavam o jogo sem querer. E é aqui que se escrevem os códigos secretos (#40), sem estragar o menu.

```python
class MainMenuScreen(MenuScreen):
    """The first screen, q0. Esc does not close the game from here: it moves the choice to "Sair",
    which Enter then confirms, so two quick presses of Esc never close the game by mistake.
    Every key also goes to the NDFA of the codes (P5 pp.11-13; #40), and the menu still does what
    the key does: no code has W or S, the letters that move the choice. A code recognised does what
    `codes` says for it, sounds, and a line under the menu says which one it was, until the menu is
    left. Each visit starts with no code typed (P5 p.19)."""

    __slots__ = ("_codes", "_unlock", "_notice")

    def __init__(self, codes: Mapping[str, Callable[[], None]] | None = None) -> None:
        super().__init__(GAME_TITLE, (MenuItem("Jogar", FlowEvent.PLAY), MenuItem("Sair", FlowEvent.QUIT)))
        self._unlock: dict[str, Callable[[], None]] = dict(codes or {})
        self._codes: CodeRecogniser = CodeRecogniser(self._unlock)
        self._notice: MenuPanel | None = None  # the line of the last code recognised on this visit

    @property
    def notice(self) -> MenuPanel | None:
        """The line under the menu that says the last code recognised on this visit, if any."""
        return self._notice

    def enter(self) -> None:
        super().enter()
        self._codes.reset()
        self._notice = None

    def key_down(self, key: int) -> FlowEvent | None:
        for code in self._codes.read(key_symbol(key)):
            self._unlock[code]()
            interface_sound(Sound.CODE_ACCEPTED)
            self._notice = MenuPanel(None, (CODE_NOTICE.format(code.upper()),), choices=0)
        return super().key_down(key)

    def draw(self, surface: pygame.Surface) -> None:
        super().draw(surface)
        if self._notice is not None and self._panel is not None:
            menu = self._panel.node
            draw_panel(surface, self._notice, menu.offset[1] + menu.size[1] + LINE_GAP)

    def back(self) -> FlowEvent | None:
        quit_line = len(self._items) - 1  # "Sair", the last option
        if self._chosen != quit_line:
            self._chosen = quit_line
            interface_sound(Sound.MENU_MOVE)  # the choice moved; nothing went back
        return None
```

- É o q₀ do DFA, o ecrã onde o jogo abre.
- Redefine só o `back`: o Esc leva a escolha para «Sair» e devolve `None`, ou seja, o fluxo não muda. Sair pede um Enter a seguir. É o padrão State num caso pequeno: o Esc faz uma coisa num submenu e outra aqui.
- **O som segue o que aconteceu:** aqui o Esc só mexeu a escolha, por isso soa a `MENU_MOVE`, e não a `MENU_BACK`. Um som de «voltar» num ecrã que não voltou a lado nenhum enganava. Com «Sair» já escolhido, o Esc não mexe nada, e fica calado.
- Por isso a tabela do fluxo não tem regra para (menu principal, voltar).
- O `super().__init__` chama o construtor do `MenuScreen` com o título e as duas opções.

Os códigos (#40, ADR 0061; a matéria em [`p05_fsm.md`](../../p05_fsm.md#os-códigos-do-menu-um-ndfa-simulado-com-um-conjunto-de-estados-pp1113)):

- **O que recebe:** `codes` é um dicionário de cada código para uma função sem argumentos, a que desbloqueia. O ecrã não sabe o que ela faz; quem decide é a `app.py`, que troca a paleta da Pinta ([`app.md`](app.md), `paint_codes`). Sem `codes`, o menu é o de sempre, e os testes que já existiam não mudaram.
- **O autómato:** `CodeRecogniser(self._unlock)` faz o NDFA com as chaves do dicionário, os nomes dos códigos ([`codes.md`](core/codes.md)).
- **Cada tecla vai ao autómato e ao menu.** O `key_down` traduz a tecla com o `key_symbol` e dá-a ao `read`. Se um código acabou, chama a função dele, toca o `CODE_ACCEPTED` e faz o painel da linha de aviso. Depois, a tecla segue para o `key_down` do `MenuScreen`, como sempre: o Enter confirma, as setas mexem. Nenhum código tem W nem S, as letras que mexem a escolha, por isso escrever um código não mexe no menu (há um teste na `test_app.py`).
- **O aviso faz-se uma vez**, quando o código entra: é um `MenuPanel` de uma linha sem escolha (`choices=0`), com o fundo escuro dos painéis, para se ler sobre a imagem do fundo. Desenhá-lo em cada frame não escreve texto nenhum.
- **Onde aparece:** o `draw` desenha o menu como sempre e, por baixo, o aviso, a `LINE_GAP` píxeis do fundo do painel. O painel do menu já foi posto no sítio pelo `super().draw`, por isso o `offset` e o `size` dele dizem onde acaba.
- **O `enter` põe tudo a zero** (P5 p.19): o autómato volta a {q₀} e o aviso desaparece. Letras escritas noutra visita não contam, e o aviso não fica para sempre.
- **O som:** um tom que sobe de 660 para 1760 Hz, mais longo do que o do Enter, para se distinguir dele. É um dos WAV que o `MixerAudio` lê ([`mixer_audio.md`](core/mixer_audio.md)).

### O painel sem menu: `PanelScreen`

**Problema:** quatro ecrãs não são menus: mostram um título, umas linhas e a dica de como sair, e só redesenham quando o texto muda. Sem uma base comum, cada um repetia o desenho e a tecla Esc.

```python
class PanelScreen(Screen, ABC):
    """A screen with no menu: a title, a few lines, and a last one that says how to leave, on the
    menus' panel. Esc goes back. Each subclass says what the lines are (`_text`) and when they
    changed (`_version`); the panel is made again only then. A subclass whose first lines can be
    chosen says how many (`_choices`) and which one is (`_chosen_line`); the panel has those lines
    in both colours, so moving the choice renders nothing."""

    __slots__ = ("_title", "_hint", "_panel", "_shown")

    def __init__(self, title: str, hint: str = BACK_HINT) -> None:
        self._title: str = title
        self._hint: str = hint
        self._panel: MenuPanel | None = None  # made on the first draw, and on each change
        self._shown: int = 0  # the `_version` the panel shows

    def enter(self) -> None:
        self._panel = None

    def key_down(self, key: int) -> FlowEvent | None:
        if key == BACK_KEY:
            interface_sound(Sound.MENU_BACK)
            return FlowEvent.BACK
        return None

    def draw(self, surface: pygame.Surface) -> None:
        draw_menu_background(surface)
        version = self._version()
        if self._panel is None or version != self._shown:
            self._panel = MenuPanel(self._title, (*self._text(), self._hint), self._choices())
            self._shown = version
        self._panel.choose(self._chosen_line())
        draw_panel(surface, self._panel, centred(surface.get_height(), self._panel.node.size[1]))
```

- Entrou com a #19. Até aí, este desenho vivia no `RoomScreen`, a base dos dois ecrãs das salas. Os dois ecrãs novos (a entrar e o lobby) mostram o mesmo painel sem abrirem rede nenhuma. O desenho subiu para uma base própria, e o `RoomScreen` ficou só com a rede.
- Herda do `Screen` e do `ABC`: é uma classe abstrata, um molde incompleto de que não se cria nenhum objeto, só das filhas ([bases: Herança e classes abstratas](../../bases.md#herança-e-classes-abstratas)).
- `hint` é a última linha, a que diz como sair. Por omissão é «Esc: voltar»; o lobby passa a sua.
- O `enter` apaga o painel, e cada visita monta-o de novo.
- Sem opções, só o Esc faz alguma coisa: soa a `MENU_BACK`, devolve `BACK`, e a tabela diz para onde se volta.
- **O painel só se refaz quando o texto muda:** na primeira vez (`_panel` a `None`) ou quando a `_version` deixa de ser a que o painel mostra (`_shown`). Escrever texto cria imagens novas, como nos menus.
- O `(*self._text(), self._hint)` faz um tuplo com as linhas e a dica no fim: o `*` espalha as linhas lá dentro, como espalha os argumentos de uma função ([bases: Funções](../../bases.md#funções)).
- O `_choices()` diz ao painel quantas das primeiras linhas se escolhem. O `choose(self._chosen_line())`, em cada frame, passa-lhe a escolhida; sem linhas para escolher, não faz nada.
- O painel fica centrado na janela: o `centred` dá a altura, e o `draw_panel` centra na horizontal.
- Por baixo do painel fica o fundo dos menus, como no `MenuScreen` ([`draw_menu_background`](#o-fundo-dos-menus-draw_menu_background)). Os dois desenham o fundo cada um à sua maneira (o menu no `_draw_under`, o painel no `draw`), e por isso um teste confirma o fundo nos dois.

**Problema:** o `draw` precisa de saber, de cada ecrã, o texto, se mudou, quantas linhas se escolhem e qual está escolhida, e a maior parte dos ecrãs só tem texto.

```python
    @abstractmethod
    def _text(self) -> Sequence[str]:
        """The lines, above the one that says how to leave."""

    def _version(self) -> int:
        """A number that changes when `_text` or `_choices` would; they never change, unless a
        subclass says otherwise."""
        return 0

    def _choices(self) -> int:
        """How many of the first lines can be chosen: none, unless a subclass says otherwise."""
        return 0

    def _chosen_line(self) -> int:
        """Which of the lines that can be chosen is; always below `_choices`, or 0 with none."""
        return 0
```

- São os quatro ganchos que as filhas preenchem. O `_text` é obrigatório (`@abstractmethod`). Os outros três têm resposta por omissão: o texto nunca muda, e nenhuma linha se escolhe.
- É o *Template Method* do menu outra vez (fora dos slides): o `draw` tem os passos fixos, e cada filha diz só o que é seu. O ecrã «A entrar» e o lobby preenchem o `_text` e o `_version`. Na lista de salas, o `_text` vem do `RoomScreen`, e a lista preenche os outros três.

### A base das salas: `RoomNetwork` e `RoomScreen`

**Problema:** os dois ecrãs das salas abrem a rede ao entrar, fecham-na ao sair e dizem «Sem rede» quando ela falha. Só diferem no que mostram.

```python
class RoomNetwork(Protocol):
    """What a room's screen needs from its part of the network: the frame's time, and the end."""

    def update(self, frame_ns: int) -> None: ...

    def close(self) -> None: ...

...

class RoomScreen[N: RoomNetwork](PanelScreen):
    """A screen with the network on only while it is on: `enter` opens it and `exit` closes it (P5
    p.19), so leaving by Esc or by closing the window never leaves a socket open. If the network
    does not open, or fails later, the screen says there is none. Each subclass says what the
    network shows (`_lines`)."""

    __slots__ = ("_open", "_network")

    def __init__(self, title: str, open_network: Callable[[], N]) -> None:
        super().__init__(title)
        self._open: Callable[[], N] = open_network
        self._network: N | None = None  # None off this screen, or with no network

    @property
    def network(self) -> N | None:
        """The open part of the network, or None off this screen or with no network."""
        return self._network

    def enter(self) -> None:
        super().enter()
        try:
            self._network = self._open()
        except OSError:
            self._network = None

    def exit(self) -> None:
        if self._network is not None:
            self._network.close()
            self._network = None
```

- No ficheiro, o `PanelScreen` fica entre o `RoomNetwork` e o `RoomScreen`; o `...` marca o corte.
- O `RoomNetwork` é um contrato (`Protocol`): o ecrã só precisa de dar o tempo do frame à rede (`update`) e de a fechar (`close`). O `RoomAnnouncer` e o `RoomFinder` de [`rooms.md`](net/rooms.md) cumprem-no sem herdar dele ([bases: Protocol](../../bases.md#protocol-contrato-sem-herança)). O ecrã depende do contrato, e não das classes da rede.
- `RoomScreen[N: RoomNetwork]` é genérica ([bases: Genéricos](../../bases.md#genéricos)). O `N` é o tipo da rede de cada ecrã: no anfitrião é o `RoomAnnouncer`, em quem procura é o `RoomFinder`. Assim, cada filha lê os atributos da sua rede (os IPs, as salas) sem perguntar que rede é.
- Herda do `PanelScreen`, que lhe dá o painel, a dica e o Esc. Continua abstrata: falta-lhe o `_lines`, que cada filha escreve. O `super().__init__(title)` e o `super().enter()` correm primeiro a parte da base.
- **Recebe a função que abre a rede, e não a rede aberta.** Um socket só se abre quando o jogador entra no ecrã. Na `app.py`, a função cria um socket verdadeiro; nos testes, cria um com o `FakeSocket` ([`doubles.md`](../tests/doubles.md)).
- **O `enter` abre e o `exit` fecha**, as ações de entrada e de saída da P5 p.19. O fluxo corre o `exit` em qualquer saída: no Esc e também ao fechar a janela, que é o `QUIT` para o EXIT ([`flow.md`](core/flow.md)). Assim nunca fica um socket aberto, nem um anfitrião a anunciar uma sala que já não existe. Cada visita abre um socket novo, e as placas de rede leem-se outra vez.
- Um `OSError` ao abrir (por exemplo, nenhuma placa de rede ligada) deixa a rede a `None`, e o painel diz «Sem rede». O jogo não rebenta.
- O `network` deixa os testes ver a rede aberta. É só de leitura.

**Problema:** a rede pode falhar a meio, com o ecrã aberto (o Wi-Fi desliga-se), e o ecrã tem de o dizer sem rebentar.

```python
    def update(self, frame_ns: int) -> FlowEvent | None:
        if self._network is not None:
            try:
                self._network.update(frame_ns)
            except OSError:
                self._fail()
        return None

    def _fail(self) -> None:
        """The network failed: all this screen opened is closed, and the panel says so."""
        self.exit()
        self._panel = None

    def _text(self) -> Sequence[str]:
        return NO_NETWORK if self._network is None else self._lines(self._network)

    @abstractmethod
    def _lines(self, network: N) -> Sequence[str]:
        """What the open network shows, above the line that says how to leave."""
```

- O `update` passa o tempo do frame à rede, que anuncia ou lê. Um `OSError` aqui quer dizer que a rede caiu a meio, e o ecrã chama o `_fail`.
- **`_fail` fecha tudo o que o ecrã abriu**, com o seu próprio `exit`, e apaga o painel, que se volta a fazer com «Sem rede». Chama o `exit` da filha, e não só o desta classe: no anfitrião, isso fecha também quem escuta e a sala. Para tentar outra vez, sai-se e volta-se a entrar. Quando o fluxo sair do ecrã, o `exit` corre outra vez e não faz nada, porque já está tudo fechado.
- `_text` é o gancho que o `PanelScreen` pede. Sem rede, as duas linhas do «Sem rede». Com rede, o que a filha disser em `_lines`.
- O `@abstractmethod` obriga cada filha a dizer o que mostra. Uma filha sem `_lines` não se deixa criar: o Python dá `TypeError`.
- O `_lines` recebe a rede já aberta, com o tipo certo (`N`). Assim, nenhuma filha tem de perguntar se a rede é `None`.

### Criar sala: `HostRoomScreen`

**Problema:** enquanto o anfitrião espera, o ecrã tem de dizer que a sala existe, receber o convidado que ligar e só passar ao lobby quando ele disser quem é. Um programa qualquer que ligue e fique calado não pode prender a sala.

```python
class HostRoomScreen(RoomScreen[RoomAnnouncer]):
    """The "Criar sala" screen: this PC announces its room while the screen is on (ADR 0028), and
    listens for the guest (ADR 0029). It shows the minigame and this PC's IP, which the other
    player sees next to the room in their list. The accept is read once per frame. The guest that
    connects has the lobby's deadline to say who it is: if it does, the flow moves to the lobby,
    and one that stays silent, or is not this game, is dropped, and the room listens again. Leaving
    the screen closes the listener, and a room that is full is no longer announced."""

    __slots__ = ("_listen", "_listener", "_session", "_taken")

    def __init__(
        self, open_announcer: Callable[[], RoomAnnouncer], listen: Callable[[], Listener], session: RoomSession
    ) -> None:
        super().__init__(HOST_TITLE, open_announcer)
        self._listen: Callable[[], Listener] = listen
        self._listener: Listener | None = None  # None off this screen, and while a guest is joining
        self._session: RoomSession = session
        self._taken: bool = False  # the lobby's port is in use: another game on this PC has a room

    def enter(self) -> None:
        super().enter()
        self._taken = False
        if self.network is not None:
            self._start_listening()

    def exit(self) -> None:
        super().exit()
        if self._listener is not None:
            self._listener.close()
            self._listener = None
        if not self._session.joined:
            self._session.leave()  # a guest that never said who it is; a joined one goes on to the lobby
```

- A rede deste ecrã é o `RoomAnnouncer`, que manda o anúncio a cada meio segundo enquanto o ecrã está aberto ([ADR 0028](../../../decisoes/adr_0028_salas_por_multicast.md)).
- Com a #19, o ecrã recebe mais duas coisas. `listen` é a função que abre quem espera pelo convidado: no jogo, o socket TCP que escuta na porta 50001 ([`link.md`](net/link.md)); nos testes, um de mentira. `session` é a sala deste PC, a mesma que os outros ecrãs recebem ([`session.md`](net/session.md)).
- `_listener` é quem escuta agora. Fica a `None` fora do ecrã e enquanto um convidado está a entrar, porque quem escuta fecha-se depois do primeiro `accept`: uma sala tem um convidado.
- **O `enter`** abre o anúncio (a parte da base) e, se a rede abriu, começa a escutar. Sem rede, não escuta: ninguém encontrava a sala.
- **O `exit` fecha três coisas:** o anúncio, quem escuta e, se o convidado ainda não disse quem é, a sala. Um convidado que já entrou segue para o lobby com a sala aberta, e por isso o `exit` não a fecha nesse caso.
- O `exit` corre em todas as saídas, o Esc e o fecho da janela. É o contrato do lobby: toda a saída de uma sala chama o `leave` ([`lobby.md`](net/lobby.md), limites).
- Ao passar para o lobby, o anúncio também fecha. Uma sala cheia deixa de aparecer na lista dos outros PCs, ao fim dos 5 s em que uma sala calada sai da lista.

**Problema:** em cada frame, o anfitrião tem de ver se chegou alguém e, se já há alguém ligado, dar-lhe o tempo para dizer quem é, sem deixar o frame do `accept` comer esse tempo.

```python
    def update(self, frame_ns: int) -> FlowEvent | None:
        super().update(frame_ns)
        if self._session.lobby is not None:
            return self._greet(frame_ns)
        if self._listener is not None:
            link = self._listener.accept()
            if link is not None:
                self._listener = None  # it closed on the accept: one guest per room
                try:
                    # The lobby's first update is the next frame's: most of this frame went by
                    # before the connection was there, and must not count for the guest's deadline.
                    self._session.host(link)
                except OSError:  # no UDP port to give the guest: this PC's network is gone
                    self._fail()
        return None

    def _greet(self, frame_ns: int) -> FlowEvent | None:
        """A guest is connected: one frame of its deadline to say who it is. One that is gone by the
        end of the frame, even if it said who it was, never opens the lobby."""
        self._session.update(frame_ns)
        if self._session.joined:
            return FlowEvent.JOINED
        if self._session.ended is not None:  # silent, gone, or not this game: the room takes another guest
            self._session.leave()
            self._start_listening()
        return None
```

- **Cada frame faz uma de duas coisas.** Se já há um convidado ligado (`session.lobby` existe), o ecrã recebe-o (`_greet`). Se não, vê se chegou alguém (`accept`).
- O `accept` lê-se uma vez por frame e não espera: devolve a ligação que chegou, ou `None`. É a forma da P8 Expanded p.28, sockets que não bloqueiam lidos uma vez por tick ([`link.md`](net/link.md)).
- `session.host(link)` cria o lado do anfitrião do lobby, com a porta UDP deste PC. A partir daqui, o convidado tem 5 s para mandar o `Join`.
- **No frame do `accept`, o lobby não recebe `update`.** Esse frame passou quase todo antes de a ligação existir, e o tempo dele não pode contar para o prazo do convidado. O primeiro `update` é o do frame seguinte, pelo `_greet`. É um dos pontos do contrato que o passo 1 deixou aos ecrãs ([`lobby.md`](net/lobby.md), «O contrato, e onde os ecrãs o cumprem»).
- Se este PC não tiver porta UDP para dar, o `host` dá `OSError`, e o ecrã mostra «Sem rede».
- **`_greet`** dá um frame ao lobby e olha para o resultado. Se os dois já se conhecem (`joined`), devolve `JOINED`, e a tabela leva ao lobby. Se a sala acabou (`ended`), o convidado ficou calado 5 s, saiu, ou não era este jogo: o ecrã larga-o e volta a escutar. A sala continua anunciada, à espera de outro.
- **Um convidado que entra e sai no mesmo frame não abre o lobby.** O `joined` da sala só é verdadeiro se o lobby ainda estiver aberto no fim do frame ([`session.md`](net/session.md)). Nesse caso, o `ended` está posto, e o ecrã volta a escutar.
- Enquanto um convidado está a entrar, ninguém escuta. Um segundo convidado que ligue nesse intervalo é recusado, e o ecrã dele diz «Não deu para entrar».

**Problema:** a porta do lobby pode já estar ocupada por outro jogo neste PC, e o ecrã tem de o dizer em vez de anunciar uma sala onde ninguém entra.

```python
    def _start_listening(self) -> None:
        try:
            self._listener = self._listen()
        except OSError:  # the lobby's port is taken (ADR 0029: one host per PC)
            self._fail()  # nobody could join, so the room is not announced either
            self._taken = True

    def _text(self) -> Sequence[str]:
        return ROOM_TAKEN if self._taken else super()._text()

    def _lines(self, network: RoomAnnouncer) -> Sequence[str]:
        addresses = network.addresses[:MAX_ADDRESSES_SHOWN]
        return [MINIGAME_NAMES[network.minigame], WAITING, *(f"Este PC: {ip}" for ip in addresses)]
```

- **A porta ocupada.** A porta do lobby é fixa, a 50001, e só um programa de cada vez a pode ter (ADR 0029: um anfitrião por PC). Se outro jogo neste PC já tem uma sala, abrir quem escuta dá `OSError`. O ecrã fecha o anúncio, porque ninguém conseguia entrar numa sala assim, e diz «Este PC já tem uma sala. Fecha o outro jogo e volta.»
- O `_taken` põe-se depois do `_fail`, e o `enter` volta a pô-lo a falso: cada visita tenta outra vez.
- `_text` escolhe: a mensagem da porta ocupada, ou o texto da base, que é o «Sem rede» ou as linhas de baixo.
- `_lines` mostra o minijogo, a espera e os IPs deste PC, um por linha e no máximo três. Quem procura vê o mesmo IP ao lado da sala, e assim sabe qual é a vossa se houver outras na rede. Um PC com placas virtuais (WSL, Hyper-V) tem mais de um IP.
- O `*(... for ip in addresses)` espalha uma linha por IP dentro da lista. O `[:MAX_ADDRESSES_SHOWN]` fica com os três primeiros.

### Procurar sala: `FindRoomScreen`

**Problema:** quem procura tem de ver as salas que ouve, escolher uma com as setas e entrar com o Enter. A lista muda sozinha, e a escolha não pode saltar para outra sala quando isso acontece.

```python
class FindRoomScreen(RoomScreen[RoomFinder]):
    """The "Procurar sala" screen: the rooms heard, each with its minigame and its host's IP, in
    the order they were first heard. Up and down move the choice among the rooms shown, and Enter
    joins the chosen one: the connection starts, and the flow moves on to wait for it (ADR 0029).
    The choice is kept as the room's IP, so it stays on its room when another leaves the list."""

    __slots__ = ("_session", "_chosen_ip")

    def __init__(self, open_finder: Callable[[], RoomFinder], session: RoomSession) -> None:
        super().__init__(FIND_TITLE, open_finder)
        self._session: RoomSession = session
        self._chosen_ip: str | None = None  # None, or a room no longer shown: the first room is chosen

    def key_down(self, key: int) -> FlowEvent | None:
        if self._choices():
            if key in UP_KEYS or key in DOWN_KEYS:
                if self._choices() > 1:  # with one room the choice stays, so it says nothing
                    self._choose(self._chosen_line() + (-1 if key in UP_KEYS else 1))
                    interface_sound(Sound.MENU_MOVE)
            elif key in CONFIRM_KEYS:
                interface_sound(Sound.MENU_CONFIRM)
                return self._join()
        return super().key_down(key)

    def _choose(self, line: int) -> None:
        self._chosen_ip = self._rooms()[line % self._choices()].ip

    def _join(self) -> FlowEvent | None:
        try:
            self._session.join(self._rooms()[self._chosen_line()].ip)
        except OSError:  # no UDP port, or no socket to connect with: this PC's network is gone
            self._fail()
            return None
        return FlowEvent.JOIN
```

- **A escolha guarda-se como o IP da sala, e não como o número da linha.** A lista muda sozinha: se a sala de cima fechar, as outras sobem uma linha. Um número de linha passava a apontar para outra sala, e um Enter nesse instante entrava na sala errada. Um IP aponta sempre para a mesma sala.
- `_chosen_ip` a `None`, ou com o IP de uma sala que já saiu da lista, quer dizer «a primeira sala».
- **`key_down`** só olha para as setas e para o Enter se houver salas para escolher. As setas mexem a escolha (`MENU_MOVE`); o Enter entra na sala escolhida (`MENU_CONFIRM`). Tudo o resto vai para a base, onde o Esc volta atrás. Sem salas, as setas e o Enter não fazem nada e não soam; com uma só sala, as setas também não, porque a escolha fica onde estava.
- `_choose` guarda o IP da sala da linha pedida. O `% self._choices()` dá a volta: acima da primeira está a última.
- **`_join`** pede à sala para começar a ligação ao IP escolhido e devolve `JOIN`; a tabela leva ao ecrã «A entrar». O `session.join` volta logo, sem esperar pela rede ([`session.md`](net/session.md)).
- Se este PC não tiver porta UDP ou socket para ligar, o `join` dá `OSError`: o ecrã mostra «Sem rede» e fica onde está.
- Ao passar para «A entrar», o fluxo corre o `exit` deste ecrã, e o socket da procura fecha. Quem desistir volta com um socket novo e a lista vazia, que se enche de novo com os anúncios seguintes. A escolha fica guardada entre visitas.

**Problema:** o painel tem de mostrar as salas ouvidas, marcar a escolhida e redesenhar só quando a lista muda, com a escolha guardada pelo IP e não pela linha.

```python
    def _rooms(self) -> tuple[Room, ...]:
        return () if self._network is None else self._network.rooms

    def _choices(self) -> int:
        return min(len(self._rooms()), MAX_ROOMS_SHOWN)

    def _chosen_line(self) -> int:
        rooms = self._rooms()
        for line in range(self._choices()):
            if rooms[line].ip == self._chosen_ip:
                return line
        return 0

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
- `_rooms` são as salas que a procura ouviu, ou nenhuma sem rede.
- `_choices` diz ao painel quantas linhas se podem escolher: as salas mostradas, no máximo seis. A linha «e mais N» e a dica do Esc não se escolhem.
- `_chosen_line` procura, entre as salas mostradas, a que tem o IP guardado. Se não a encontrar, é a linha 0, a primeira sala.
- **Mexer a escolha não escreve texto.** Quando a lista muda, o painel refaz-se uma vez, com duas imagens por sala, a normal e a da escolha. As setas só trocam essas imagens e passam o marcador para a linha nova.
- A sala escolhida tem outra cor e o `>` à esquerda, como nos menus.

### A entrar numa sala: `JoiningScreen`

**Problema:** entre escolher a sala e estar nela, a ligação faz-se e os dois PCs dizem quem são. Pode levar segundos e pode falhar. O jogador tem de ver o que se passa e de poder desistir.

```python
class JoiningScreen(PanelScreen):
    """Guest side, between picking a room and its lobby: the link connects and the two PCs say who
    they are, each step with its deadline (ADR 0029). If the room cannot be joined, the screen says
    so. Esc gives up and goes back to the list; leaving before the two know each other ends the
    connection under way."""

    __slots__ = ("_session",)

    def __init__(self, session: RoomSession) -> None:
        super().__init__(JOIN_TITLE)
        self._session: RoomSession = session

    def exit(self) -> None:
        if not self._session.joined:
            self._session.leave()

    def update(self, frame_ns: int) -> FlowEvent | None:
        self._session.update(frame_ns)
        return FlowEvent.JOINED if self._session.joined else None

    def _text(self) -> Sequence[str]:
        return (JOINING,) if self._session.ended is None else JOIN_FAILED

    def _version(self) -> int:
        return 0 if self._session.ended is None else 1
```

- É o ecrã do estado `JOINING` do fluxo ([`flow.md`](core/flow.md) explica porque é um estado).
- **Não abre rede nenhuma**, por isso herda do `PanelScreen` e não do `RoomScreen`. A ligação começou no ecrã anterior e vive na sala.
- **`update`** dá o frame à sala, que o passa ao lobby. Há dois prazos, contados em sítios diferentes. A ligação tem 5 s para se fazer, e quem os conta é o socket, na thread do `connect` ([`link.md`](net/link.md)). Depois, o anfitrião tem 5 s para responder, e esses conta-os o lobby, com o tempo dos frames que este `update` lhe dá ([`lobby.md`](net/lobby.md)). Quando os dois se conhecem, o ecrã devolve `JOINED`, e a tabela leva ao lobby.
- **`_text`** mostra «A ligar à sala…» enquanto nada acabou. Se a sala acabou (`ended`), mostra «Não deu para entrar.» e as duas causas mais prováveis: a sala fechou ou está cheia.
- O ecrã não volta sozinho à lista depois de falhar. O jogador lê a mensagem e sai com o Esc.
- `_version` passa de 0 a 1 quando a sala acaba, e o painel refaz-se uma vez.
- **`exit` sai da sala se os dois ainda não se conhecem:** desistir com o Esc, ou fechar a janela, acaba a ligação que estava a meio. Se já se conhecem, a sala segue aberta para o lobby. O `leave` também limpa o motivo da falha, e a tentativa seguinte começa limpa.
- `("_session",)` tem uma vírgula porque um tuplo de um só elemento se escreve assim.

### O lobby: `LobbyScreen`

**Problema:** na sala, cada jogador tem de ver se o outro já disse «sim», dar o seu, ir para a partida quando o anfitrião a começa, e saber porque é que a sala acabou, se acabar. Um Enter a mais no instante em que a partida começa não pode contar.

```python
class LobbyScreen(PanelScreen):
    """The room, once the two PCs know each other (ADR 0029): the minigame, and whether each player
    said yes. Enter is this player's yes, and it is not taken back; the host starts the match once
    it has both, and the flow goes to it. Esc leaves the room, and the other side is told. If the
    other player leaves, or the connection falls, here or later in a match, the screen says which:
    a room that ends lands here, wherever it ends (ADR 0032). Once a match starts, no more keys of
    the lobby are read: a second yes in the same frame would already be the yes to the rematch."""

    __slots__ = ("_session", "_match", "_changes")

    def __init__(self, session: RoomSession, match: RoomMatchScreen[Any]) -> None:
        super().__init__(LOBBY_TITLE, LOBBY_HINT)
        self._session: RoomSession = session
        self._match: RoomMatchScreen[Any] = match  # makes the match the lobby starts
        self._changes: int = 0  # goes up when the lines may have changed

    def key_down(self, key: int) -> FlowEvent | None:
        if key == BACK_KEY:
            interface_sound(Sound.MENU_BACK)
            self._session.leave()  # every way out of a room leaves it, or the link stays open
            return FlowEvent.BACK
        if key in CONFIRM_KEYS and not self._match.start_pending():
            lobby = self._session.lobby
            if self._session.joined and lobby is not None and not lobby.local_ready:
                interface_sound(Sound.MENU_CONFIRM)  # a new yes; a second one, or one to a room that ended, says nothing
            self._session.ready()
            self._changes += 1
        return None

    def update(self, frame_ns: int) -> FlowEvent | None:
        """The host's own yes may start the match inside `ready`, the guest's start comes here, and
        either way the match is made before the flow moves to it (ADR 0024)."""
        if self._session.update(frame_ns):
            self._changes += 1
        return FlowEvent.STARTED if self._match.follow_lobby() else None
```

- O anfitrião e o convidado veem o mesmo ecrã. A diferença entre os dois está no lobby de cada um ([`lobby.md`](net/lobby.md)), e o ecrã só lê a sala.
- **O som do «sim» toca uma vez.** O «sim» não se desdiz, e um segundo Enter não muda nada; por isso só soa se este jogador ainda não tinha dito «sim». Numa sala que já acabou (o outro saiu, ou a ligação caiu), o Enter também não faz nada, e o `joined` da sala, falso, cala-o. Pergunta-se antes do `ready`, e não depois, porque o «sim» do anfitrião que começa a partida põe os dois «sim» a zero dentro do `ready`, para a revanche: depois dele, o ecrã já não saberia que houve um «sim» novo.
- **O lobby recebe o ecrã da partida em rede** (`match`). Não o desenha: pede-lhe que veja se a partida começou e que a crie. Assim, a partida é criada antes de o fluxo mudar de ecrã, como contra a IA, onde a opção cria a partida antes de entrar (ADR 0024).
- `_changes` é um contador que sobe sempre que as linhas podem ter mudado: uma tecla que conta, ou um frame em que o lobby disse alguma coisa. É a `_version` deste ecrã.
- **O Esc sai da sala e volta atrás.** O `leave` avisa o outro PC e fecha a ligação e a porta. A tabela leva à escolha do modo.
- **O `leave` está no Esc, e não no `exit`.** O fluxo sai deste ecrã para a partida com a sala aberta, e um `leave` no `exit` fechava-a nesse momento. O fecho da janela também não fica esquecido: o `run` da `app.py` chama o `leave` à saída ([`app.md`](app.md)).
- **O Enter é o «sim» deste jogador.** Não se retira: um segundo Enter não muda nada, e quem se arrepende sai da sala (ADR 0029). No anfitrião, o `ready` que junta os dois «sim» começa a partida.
- **Com a partida começada, o Enter deixa de contar** (`start_pending`). O anfitrião começa a partida dentro do seu `ready`, a meio do tratamento das teclas, e o fluxo só muda de ecrã no `update` desse frame. Se o jogador carregar duas vezes no mesmo frame, o segundo Enter ainda chega ao lobby. Para o lobby, esse «sim» já era o da revanche seguinte, e por isso não conta.
- `if self._session.update(frame_ns):` é verdadeiro quando a lista de acontecimentos não vem vazia. Uma lista vazia conta como falso.
- **O `update` devolve `STARTED` quando a partida começou** e o ecrã da partida já a criou (`follow_lobby`). A tabela leva a `ROOM_MATCH` ([`flow.md`](core/flow.md)). O começo vê-se no estado do lobby, e não nos acontecimentos: o do anfitrião acontece no `ready`, cujos acontecimentos o ecrã não lê, e o do convidado chega num `update`. Ver o estado apanha os dois da mesma maneira.
- **Uma sala que acaba noutro ecrã volta aqui** (`ROOM_ENDED`, ADR 0032). O lobby já sabe dizer «O outro jogador saiu.» ou «A ligação caiu.» e sair com o Esc, por isso não foi preciso outro ecrã.

**Problema:** o painel do lobby tem de dizer, numa só leitura, se a sala acabou e porquê, ou quem já disse que sim.

```python
    def _text(self) -> Sequence[str]:
        lobby = self._session.lobby
        if self._session.ended is LobbyEvent.OTHER_LEFT:
            return (OTHER_LEFT,)
        if lobby is None or lobby.minigame is None or self._session.ended is not None:
            return (CONNECTION_LOST,)  # no room that is open and joined: there is nobody on the other side
        name = MINIGAME_NAMES[lobby.minigame]
        return (
            name,
            YOU_READY if lobby.local_ready else YOU_WAITING,
            OTHER_READY if lobby.remote_ready else OTHER_WAITING,
        )

    def _version(self) -> int:
        return self._changes
```

- As perguntas fazem-se por ordem, e a primeira que acerta decide o texto.
- **O outro saiu:** «O outro jogador saiu.» Chegou um `Leave`, por isso foi uma saída a sério.
- **Qualquer outro fim, ou nenhuma sala:** «A ligação caiu.» A ligação acabou sem aviso, ou o outro lado partiu as regras. As duas frases são diferentes porque o jogador faz coisas diferentes com cada uma: numa, o amigo saiu; na outra, vale a pena ver o Wi-Fi.
- `lobby.minigame is None` só acontece num convidado antes do `Welcome`, e a este ecrã só se chega depois. A pergunta fica para o verificador de tipos e para um caso que não devia acontecer não rebentar o jogo.
- **À espera:** o minijogo, o estado deste jogador e o do outro. «Tu: Enter para começar» diz também a tecla. O estado lê-se nas palavras, e não numa cor.
- Depois de a sala acabar, o ecrã fica com a mensagem e a dica «Esc: sair da sala». Só sair do ecrã limpa a sala: o Esc, aqui, ou o fechar da janela, no `finally` do `run` ([`app.md`](app.md)).

### O desenho e os sons de um minijogo, e o estado das teclas

**Problema:** o ecrã do jogo tem de desenhar qualquer minijogo, de tocar os sons dele e de saber que teclas estão premidas quando o jogo começa ou volta da pausa.

```python
class MatchRenderer[S](Protocol):
    """How a minigame draws a frame between its last two states (interpolation, ADR 0009)."""

    def draw(self, surface: pygame.Surface, previous: S, current: S, alpha: float) -> None: ...


class MatchSounds[S](Protocol):
    """How a minigame plays what happens in a match: it follows each match from its first state and
    hears every state of each frame, oldest first, so a frame that ran two ticks misses neither
    (ADR 0056)."""

    def start(self, first: S) -> None: ...

    def hear(self, states: Sequence[S]) -> None: ...


class Silent:
    """The sounds of a match screen built without any, as the tests that do not listen: nothing to
    follow, nothing to play. A Null Object, as the null audio service: from the Service Locator
    chapter of the book P4 follows (Nystrom), not from the slides. The goal and the end still
    sound, from the game events."""

    __slots__ = ()

    def start(self, first: object) -> None:
        """Nothing to follow."""

    def hear(self, states: Sequence[object]) -> None:
        """Nothing to play."""


SILENT: Silent = Silent()


def is_key_down(key: int) -> bool:
    """Whether `key` is down now. SDL keeps the state of every key, even of the presses a menu
    took, so the answer is right as play comes back from the pause."""
    return pygame.key.get_pressed()[key]
```

- O `MatchRenderer` é um contrato: qualquer objeto com este `draw` serve. O do hóquei é o `HockeyRenderer`. O ecrã do jogo não sabe que minijogo desenha.
- **O `MatchSounds` é o contrato dos sons (#42, ADR 0056).** O `start` recebe o primeiro estado de cada partida, para o minijogo saber de onde parte. O `hear` recebe todos os estados de um frame, do mais velho ao mais novo. Um frame lento pode correr dois ticks, e um toque no primeiro não se perde. O do hóquei é o `HockeySounds` ([`sounds.md`](minigames/hockey/sounds.md)); a `app.py` escolhe o de cada minijogo ([`app.md`](app.md)).
- **Porque os sons leem os estados, como o desenho.** O estado é imutável (ADR 0008), e quem precisa dele lê-o. A simulação não sabe que há som. No convidado em rede, que não corre a simulação, os estados chegam por UDP, e os sons ouvem-se com o mesmo código.
- **O `Silent` é um objeto que não faz nada**, com os mesmos dois métodos. Os ecrãs que ninguém montou com sons (a maior parte dos testes) recebem-no por defeito, e o ecrã chama `start` e `hear` sem perguntar se há sons. Chama-se Null Object. Não vem dos slides: vem do capítulo do Service Locator do livro que a P4 segue (Nystrom, *Game Programming Patterns*), onde o serviço de áudio nulo faz o mesmo. O nosso `NullAudio` é outro exemplo ([`services.md`](core/services.md)).
- O `SILENT` é o único que se cria: não guarda nada, e por isso um chega para todos os ecrãs. O golo e o fim continuam a soar sem ele, porque esses vêm dos eventos de jogo (ADR 0033).
- O `is_key_down` pergunta ao SDL, a biblioteca por baixo do pygame, se uma tecla está em baixo agora. O SDL guarda o estado de todas as teclas, mesmo das que um menu usou. Por isso, quando o jogador carrega em «Continuar» com o D premido, a resposta para o D é «sim».
- Fica numa função à parte para os testes a trocarem por outra (o conjunto de teclas que querem), sem teclado de verdade.

### O jogo: `PlayingScreen`

**Problema:** a partida tem de continuar igual depois de uma pausa, mas um DFA só se lembra do estado em que está.

```python
class PlayingScreen[S: State[Any]](Screen):
    """The match. The keys go to the keyboard controller, except Esc, which goes back: to the
    pause. The match lives in this object, outside Q: a DFA remembers only its state (P5 p.7), and
    the match has to outlive a pause. `enter` and `exit` do the same whatever the way in or out (P5
    p.19), so a new match is made by the option that asks for one, before the flow moves here. The
    match's goals and end go out as game events (ADR 0033): the end moves the flow, through whoever
    hears it, and the HUD hears the goals while the match is on screen, from `enter` to `exit`. The
    rest of what happens in it, the minigame's `sounds` hear from the states of each frame."""

    __slots__ = (
        "_keyboard", "_make_match", "_renderer", "_hud", "_events", "_match_events", "_is_down", "_sounds", "_match",
    )

    def __init__(
        self,
        keyboard: KeyboardController,
        make_match: Callable[[KeyboardController], GameLoop[S]],
        renderer: MatchRenderer[S],
        hud: Hud,
        events: GameEvents,
        is_down: Callable[[int], bool] = is_key_down,
        sounds: MatchSounds[S] = SILENT,
    ) -> None:
        self._keyboard: KeyboardController = keyboard
        self._make_match: Callable[[KeyboardController], GameLoop[S]] = make_match
        self._renderer: MatchRenderer[S] = renderer
        self._hud: Hud = hud
        self._events: GameEvents = events
        self._match_events: MatchEvents = MatchEvents(events)  # the producer: what changed in each frame
        self._is_down: Callable[[int], bool] = is_down
        self._sounds: MatchSounds[S] = sounds
        self._match: GameLoop[S] | None = None
```

- **A partida vive neste objeto, fora de Q.** O DFA lembra-se só do ecrã em que está (o estado); o resto (o marcador, as posições, o relógio) é outro tipo de memória. Se a partida fosse um estado, sair para a pausa e voltar perdia-a. Assim, a pausa sai do Jogo e volta a ele, e a partida está onde ficou.
- O ecrã recebe tudo de fora: o teclado, uma função que cria a partida, o desenho do minijogo, o HUD, os eventos de jogo e a pergunta das teclas. É genérico no tipo do estado (`S`), como o `GameLoop` ([bases: Genéricos](../../bases.md#genéricos)), e serve qualquer minijogo.
- **Os eventos de jogo (#15, ADR 0033).** O `events` é o `GameEvents` do jogo, o mesmo para todos: quem publica e quem ouve encontram-se nele ([`events.md`](core/events.md)). O `_match_events` é o produtor da P7 p.3: em cada frame compara o estado da partida com o anterior e publica o golo e o fim. O ecrã cria o seu, porque o produtor guarda o último estado desta partida.
- **Os sons do minijogo (#42).** O `sounds` é o último parâmetro e tem valor por defeito, o `SILENT`. Os testes que já existiam continuam a criar o ecrã como antes, sem sons. A `app.py` passa o seu.
- O `_match` começa a `None`: antes da primeira escolha, não há partida.

**Problema:** começar uma partida nova e retomar uma pausada entram no mesmo ecrã, mas não podem fazer o mesmo.

```python
    @property
    def match(self) -> GameLoop[S] | None:
        """The match being played or paused, or None before the first one."""
        return self._match

    def new_match(self) -> None:
        """Make a new match, which starts when the flow enters this screen; the old one is dropped."""
        match = self._make_match(self._keyboard)
        self._match = match
        self._match_events.start(match.current)
        self._sounds.start(match.current)

    def enter(self) -> None:
        """Start or resume the match, with the movement keys that are already down (ADR 0024), and
        have the HUD hear the goals. Whoever subscribes unsubscribes (P7 p.25): `exit` does."""
        self._loop().resume()  # a new match was never paused, and resume leaves it as it is
        self._keyboard.hold_pressed(self._is_down)
        self._events.subscribe(GOAL_SCORED, self._hud.goal)

    def exit(self) -> None:
        """Stop the clock, let go of every key and stop the HUD hearing goals, whether to the
        pause, to the end or out."""
        self._loop().pause()
        self._keyboard.let_go()
        self._events.unsubscribe(GOAL_SCORED, self._hud.goal)
```

- **O `new_match` é a ação das opções «Contra a IA» e «Revanche».** Corre antes de o fluxo entrar aqui. Retomar a pausa («Continuar» ou Esc) não tem ação, e a partida fica a mesma.
- **O `new_match` também recomeça o produtor** com o primeiro estado da partida nova (`start`). Na revanche, isto é o que faz o produtor comparar com o 0-0, e não com o fim da partida anterior; sem isso, o fim da revanche nunca se publicava.
- **E recomeça os sons**, pela mesma razão: o `HockeySounds` compara cada estado com o anterior, e o anterior da revanche é o primeiro estado dela, não o último da partida velha.
- Porque não decidir no `enter` se a partida é nova? Porque o `enter` teria de saber de onde se veio, e a P5 p.19 diz que a ação de entrada faz o mesmo seja qual for o caminho. Assim, cada `enter` e cada `exit` fazem sempre o mesmo, e quem pede uma partida nova é a opção que o diz.
- **O `enter`** retoma o relógio da partida. Numa partida nova, que nunca pausou, o `resume` não faz nada ([`loop.md`](core/loop.md)). Depois, passa ao teclado as teclas de movimento que já estão premidas, que contam logo ([`keyboard.md`](core/keyboard.md), ADR 0024).
- **O `exit`** para o relógio e o teclado larga tudo. Corre ao ir para a pausa, ao acabar a partida e ao fechar a janela a meio. As teclas largadas durante a pausa nunca chegam ao teclado, porque é o menu que as recebe, e o `let_go` resolve isso: manda um `Neutral` no tick seguinte.
- **A vida do handler do HUD (P7 p.25).** O slide diz: inscrever quando o objeto fica ativo, tirar quando fica inativo. O `enter` inscreve o `hud.goal` no `GOAL_SCORED` e o `exit` tira-o. Com a pausa aberta, o HUD não ouve golos, e não há golos, porque a partida está parada. Ir à pausa e voltar inscreve e tira o mesmo handler muitas vezes, e o `GameEvents` dá erro se alguma vez ficar inscrito duas vezes. Um teste faz esse caminho ([`test_screens.md`](../tests/test_screens.md)).
- **`self._hud.goal` é um método usado como handler** (a forma funcional do Observer, P4 p.14). Cada vez que se escreve, o Python cria um objeto novo, mas dois são iguais (`==`) quando são o mesmo método do mesmo objeto. Por isso o `unsubscribe` do `exit` encontra o que o `enter` inscreveu.
- O `_loop` devolve a partida ou rebenta, se não houver (último bloco).

**Problema:** no jogo, as teclas vão para o controlador de teclado, menos a que abre a pausa.

```python
    def key_down(self, key: int) -> FlowEvent | None:
        if key == BACK_KEY:
            interface_sound(Sound.MENU_BACK)
            return FlowEvent.BACK
        self._keyboard.press(key)
        return None

    def key_up(self, key: int) -> None:
        self._keyboard.release(key)
```

- O Esc soa a `MENU_BACK`, devolve `BACK`, e a tabela leva à pausa. As teclas do jogo não fazem som: o que soa é o que acontece na partida, pelos sons do minijogo (no hóquei, desde a #42). O Esc nunca chega ao teclado, e por isso o `KeyBindings` recusa-o como tecla de uma ação ([`keyboard.md`](core/keyboard.md)).
- As outras teclas vão para o controlador, que as põe na fila até ao próximo tick (Command e Event Queue, P4).
- Nos menus, as teclas não chegam ao teclado: cada ecrã trata as suas. É isto que a issue pedia: com a pausa aberta, as teclas não vão para a fila do teclado.

**Problema:** a partida tem de avançar a cada frame, quem precisa de saber de um golo ou do fim (o HUD, o fluxo, o som) tem de ser avisado sem que o ecrã os conheça, e os sons do minijogo têm de ouvir cada tick.

```python
    def update(self, frame_ns: int) -> FlowEvent | None:
        """The match's frame, then what changed in it goes out as game events (P7 p.3), and its
        states to the sounds. The screen says nothing to the flow: the end reaches it as an event,
        at the start of the next frame."""
        loop = self._loop()
        loop.advance(frame_ns)
        self._match_events.watch(loop.current)
        self._sounds.hear(loop.frame_states)
        return None

    def draw(self, surface: pygame.Surface) -> None:
        loop = self._loop()
        self._renderer.draw(surface, loop.previous, loop.current, loop.alpha)
        self._hud.draw(surface, loop.current)  # over the minigame: the score, and who won at the end

    def _loop(self) -> GameLoop[S]:
        if self._match is None:
            raise RuntimeError("no match: the option that leads here must call new_match first")
        return self._match
```

- O `update` avança o game loop com o tempo do frame ([`loop.md`](core/loop.md)). Depois, o produtor olha para o estado novo (`watch`) e publica o que mudou: um `GOAL_SCORED` por golo e, quando alguém ganhou, um `MATCH_OVER` ([`events.md`](core/events.md)).
- **Depois, os sons ouvem os estados do frame** (`frame_states`). O produtor só precisa do último, porque o placar não volta atrás. Um toque no taco dura às vezes um só tick, e num frame de dois ticks o último estado já não o tem. Por isso os sons recebem todos ([`sounds.md`](minigames/hockey/sounds.md)).
- **O `update` devolve sempre `None`.** Até à #15, devolvia `MATCH_ENDED` quando via o resultado no estado. Agora, o fim chega ao fluxo como evento: a `app.py` inscreve no `MATCH_OVER` um handler que dispara o `MATCH_ENDED` ([`app.md`](app.md)). O fim tem um só caminho, contra a IA e em rede (ADR 0033, opção B).
- **O ecrã de fim aparece um frame depois.** O evento vai para a fila e é entregue no início do frame seguinte (P7 pp.12–13). Esse frame ainda desenha a partida, com o resultado do HUD já por cima; a 60 FPS, são 17 ms.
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

    def _panel_top(self, surface: pygame.Surface, height: int) -> int:
        return surface.get_height() // 2 + END_MENU_OFFSET
```

- Duas opções, Revanche e Menu principal, sem título: o HUD, desenhado pelo ecrã do jogo por baixo, já mostra quem ganhou e o resultado.
- **A revanche** recebe a função que cria a partida nova (`rematch`, que na `app.py` é o `new_match` do ecrã do jogo). O fim não conhece o ecrã do jogo para isso: recebe só a função.
- **Meio segundo sem teclas:** o `enter` põe o contador a zero, o `update` soma o tempo de cada frame, e o `key_down` ignora tudo até passar o meio segundo (o `_ready`). Sem isto, um Espaço ou um Enter carregado no último instante da partida escolhia logo a revanche. Os outros ecrãs não precisam disto, porque o jogador chega lá por escolha sua.
- **Nesse meio segundo, as opções não aparecem:** o `draw` mostra só o último frame do jogo, com o resultado. Se as opções aparecessem logo, um Enter carregado nesse instante perdia-se sem o jogador perceber porquê. Assim, tudo o que está no ecrã responde às teclas. O mesmo `_ready` decide as duas coisas, e por isso não se desencontram.
- A seleção começa na Revanche (o `enter` da base), que é o que mais se escolhe a seguir a uma partida.
- O Esc devolve `BACK`, e a tabela leva ao menu principal.
- O painel fica abaixo do centro do ecrã (`END_MENU_OFFSET`), por baixo do resultado do HUD, que está centrado.

### O que o ecrã usa de uma partida em rede: `RoomMatch`

**Problema:** o mesmo ecrã tem de desenhar a partida do anfitrião e a do convidado, que são objetos diferentes.

```python
class RoomMatch[S](Protocol):
    """What a screen uses of a match between two PCs, the host's or the guest's (ADR 0031):
    the two read the same, so the screen does not know which one it has."""

    @property
    def previous(self) -> S: ...

    @property
    def current(self) -> S: ...

    @property
    def alpha(self) -> float: ...

    @property
    def peer_silent(self) -> bool: ...

    @property
    def frame_states(self) -> Sequence[S]: ...

    def advance(self, frame_ns: int) -> int: ...
```

- É um contrato, como o `MatchRenderer`: qualquer objeto com estas leituras e este `advance` serve. O `HostMatch` e o `GuestMatch` cumprem-no ([`remote_match.md`](net/remote_match.md)), sem herdarem desta classe ([bases: Protocol](../../bases.md#protocol-contrato-sem-herança)).
- `previous`, `current` e `alpha` são o que o desenho precisa para interpolar entre os dois últimos estados, como no `GameLoop` ([`loop.md`](core/loop.md)).
- `peer_silent` diz se o outro PC deixou de mandar datagramas durante 3 s. Só a rede tem esta pergunta, e por isso o contrato é outro, e não o do `PlayingScreen`.
- **`frame_states` entrou com a #42**: os estados do último frame, para os sons. As duas partidas já os tinham: o anfitrião dá os do seu game loop, e o convidado os estados do anfitrião por que o momento desenhado passou nesse frame, cada um uma vez ([`remote_match.md`](net/remote_match.md)). O contrato só passou a pedi-los.

### A partida em rede: `RoomMatchScreen`

**Problema:** em rede, a partida tem de se jogar com as mesmas teclas de contra a IA, mas sem parar nunca, porque o relógio do outro PC não para. E tem de saber quando a sala acaba, a meio.

```python
class RoomMatchScreen[S: State[Any]](Screen):
    """A match between two PCs (ADR 0032). The keys are those of a match against the AI, Esc
    included, but the match never stops, since the other PC's clock does not (ADR 0031): leaving
    the screen lets go of the keys, so this player's paddle stands still, and the match goes on.
    It is a class of its own, not a subclass of `PlayingScreen`: a subclass would not stop the
    clock that the parent's `exit` promises (Liskov, the L of SOLID). Each frame reads the room,
    then runs the match; the menu over it and the end call the same `update`, so the room and the
    match go on there too. The match is made where the lobby says it started, before the flow
    moves here (ADR 0024), and the HUD says which player is this PC's. As against the AI, the goals
    and the end go out as game events (ADR 0033), and the HUD hears the goals from `enter` to
    `exit`; the minigame's `sounds` hear the states of each frame, the menu over it included.
    `make_hud` makes the HUD of each side; a test gives one that notes what it hears. While
    `debug_on` says F3 is on, the guest's screen shows its playout counters over the HUD; the menu
    and the end draw this screen under them, so the counters read there too."""

    __slots__ = (
        "_session", "_keyboard", "_make_match", "_renderer", "_events", "_match_events", "_huds", "_is_down",
        "_sounds", "_debug_on", "_counts", "_match", "_lobby", "_number", "_hud",
    )

    def __init__(
        self,
        session: RoomSession,
        keyboard: KeyboardController,
        make_match: Callable[[RoomSession, int, KeyboardController], RoomMatch[S]],
        renderer: MatchRenderer[S],
        events: GameEvents,
        is_down: Callable[[int], bool] = is_key_down,
        make_hud: Callable[[int], Hud] = Hud,
        sounds: MatchSounds[S] = SILENT,
        debug_on: Callable[[], bool] = debug_off,
    ) -> None:
        self._session: RoomSession = session
        self._keyboard: KeyboardController = keyboard
        self._make_match: Callable[[RoomSession, int, KeyboardController], RoomMatch[S]] = make_match
        self._renderer: MatchRenderer[S] = renderer
        self._events: GameEvents = events
        self._match_events: MatchEvents = MatchEvents(events)  # the producer: what changed in each frame
        self._huds: tuple[Hud, Hud] = (make_hud(HOST_SEAT), make_hud(GUEST_SEAT))  # one per side this PC may play
        self._is_down: Callable[[int], bool] = is_down
        self._sounds: MatchSounds[S] = sounds
        self._debug_on: Callable[[], bool] = debug_on
        self._counts: PlayoutCountsPanel = PlayoutCountsPanel()
        self._match: RoomMatch[S] | None = None
        self._lobby: Lobby | None = None  # the lobby that started the match above: one per room
        self._number: int | None = None  # the number of the match above
        self._hud: Hud = self._huds[HOST_SEAT]
```

- **Uma classe própria, e não uma subclasse do `PlayingScreen`.** O `PlayingScreen` promete que sair do ecrã para o relógio da partida (o `exit`). Uma subclasse que não o parasse partia essa promessa: quem usasse um `PlayingScreen` sem saber qual tinha podia contar com a pausa e não a ter. É o princípio de substituição de Liskov, o L de SOLID: uma subclasse tem de poder entrar onde entra a mãe, sem surpresas.
- **O que recebe:** a sala, o teclado deste PC, a função que cria a partida (`make_match`), o desenho do minijogo, os eventos de jogo e a pergunta pelas teclas em baixo. Na `app.py`, o teclado, o desenho e os eventos são os mesmos do jogo contra a IA ([`app.md`](app.md)).
- **Os eventos e o produtor**, como no `PlayingScreen`: o mesmo `GameEvents` do jogo e um `MatchEvents` próprio. O produtor olha para os estados que este PC mostra. No anfitrião, são os da simulação; no convidado, os que chegam por UDP. Por isso o golo e o fim publicam-se nos dois PCs, com o mesmo código ([`events.md`](core/events.md)).
- **Os sons (#42)**, como no `PlayingScreen`: por defeito o `SILENT`, e na `app.py` os mesmos do jogo contra a IA. Também ouvem os estados que este PC mostra. O convidado pode perder um estado por UDP, e o serviço do hóquei lê-se do disco parado, e não de um bit desse estado, para se ouvir na mesma (ADR 0056).
- **`make_hud` faz cada HUD.** Por defeito é a própria classe `Hud`: chamar `Hud(HOST_SEAT)` faz um HUD. Os testes dão uma função que faz um HUD que também anota os golos que ouve, para verem qual dos dois os ouviu ([`test_screens.md`](../tests/test_screens.md)).
- **A função que cria a partida** recebe a sala, o número da partida e o teclado, e devolve um `HostMatch` ou um `GuestMatch`, conforme este PC seja o anfitrião. O ecrã não sabe qual recebe. Os testes dão-lhe uma função que cria uma partida de mentira.
- **Dois HUD feitos uma vez**, um para cada lugar. O anfitrião joga no lugar 0, à esquerda; o convidado no lugar 1, à direita. O ecrã escolhe um quando a partida começa, e o «TU» fica por baixo do número certo ([`hud.md`](core/hud.md)).
- `_match`, `_lobby` e `_number` são a partida que este ecrã tem, o lobby que a começou e o número dela. Comparar o lobby e o número com os da sala diz se começou outra.
- **`debug_on` e `_counts`** (#146): a pergunta pelo F3, que a `app.py` liga ao `debug` do desenho ([`app.md`](app.md)), e o painel dos contadores do convidado (`PlayoutCountsPanel`). O painel sai com a #152 (ADR 0062), e por isso não se explica aqui. Por defeito, `debug_off`, que diz sempre que não: os testes que não olham para o painel não precisam de o dar.

**Problema:** o ecrã tem de ver se o lobby começou uma partida que ele ainda não tem, seja a primeira, seja a revanche, e de a criar.

```python
    @property
    def match(self) -> RoomMatch[S] | None:
        """The match being played, or the last one, or None before the first."""
        return self._match

    def start_pending(self) -> bool:
        """Whether the lobby started a match that this screen does not hold yet: the first of a
        room, or a rematch. Read from the lobby's state, not its events, so a start is seen
        whichever call made it: the host's own yes starts the match inside `ready`, and the
        guest's start comes in an `update`."""
        return self._pending_number() is not None

    def follow_lobby(self) -> bool:
        """Make the match the lobby started, if there is one this screen does not hold yet; the old
        one is dropped. Returns whether it made one."""
        number = self._pending_number()
        if number is None:
            return False
        self._lobby = self._session.lobby
        self._number = number
        match = self._make_match(self._session, number, self._keyboard)
        self._match = match
        self._match_events.start(match.current)
        self._sounds.start(match.current)
        self._hud = self._huds[HOST_SEAT if self._session.hosting else GUEST_SEAT]
        return True

    def _pending_number(self) -> int | None:
        """The number of the match the lobby started and this screen does not hold, if any. A
        number counts as held only in the lobby that started it: each PC draws its first number at
        random, so the next room may start a match with the number of the last one."""
        lobby = self._session.lobby
        if lobby is None or lobby.closed or (lobby is self._lobby and lobby.match_number == self._number):
            return None
        return lobby.match_number
```

- **Cada partida tem um número**, que o anfitrião dá e o `Start` leva ao convidado ([`lobby.md`](net/lobby.md)). Cada PC sorteia o primeiro número quando o jogo arranca, e depois sobe de um em um.
- **O número só vale dentro do lobby que o deu.** Cada sala tem um lobby novo, e o `is` compara objetos, não valores: diz se é o mesmo lobby. Na mesma sala, um número diferente quer dizer revanche. Numa sala nova, qualquer partida é nova, mesmo com o número da última: o anfitrião da sala nova pode ter sorteado o mesmo número, ou ter outro contador que calhou nele. Sem esta regra, o convidado não via o início, ficava no lobby, e ao fim de 3 s de silêncio os dois liam «A ligação caiu.», o que era falso. A revisão independente encontrou o caso com três PCs, e o teste `test_a_match_in_another_room_with_the_same_number_is_a_new_one` falhou antes da correção.
- **Lê-se o estado, e não os acontecimentos.** O anfitrião começa a partida dentro do `ready`, quando junta o segundo «sim», e esse `ready` corre a meio do tratamento das teclas. O convidado só sabe pelo `Start`, que chega num `update`. Perguntar ao lobby «que número tens?» apanha os dois casos com o mesmo código.
- `start_pending` só pergunta; `follow_lobby` pergunta e cria. O lobby e o ecrã de fim usam o primeiro para ignorar um Enter a mais, e o segundo para mudar de ecrã.
- **A partida velha cai** quando se cria a nova: na revanche, o `_match` passa a apontar para a nova, e a velha deixa de ser usada.
- **O produtor e os sons recomeçam com a partida nova** (`start`), pela mesma razão do `new_match` contra a IA: a revanche compara-se com o seu 0-0, e não com o fim da anterior.
- Numa sala fechada (`lobby.closed`) não há partida nova, mesmo que o número tenha mudado antes do fecho.

**Problema:** as teclas da partida têm de ir para o teclado, o Esc tem de abrir o menu, e nada pode parar a partida.

```python
    def enter(self) -> None:
        """Take the movement keys that are already down, as after the pause (ADR 0024), and hear
        the goals for the HUD until `exit` (P7 p.25)."""
        self._keyboard.hold_pressed(self._is_down)
        self._events.subscribe(GOAL_SCORED, self._goal)

    def exit(self) -> None:
        """Let go of every key and stop hearing goals, to the menu, to the end or out; the match is
        not stopped."""
        self._keyboard.let_go()
        self._events.unsubscribe(GOAL_SCORED, self._goal)

    def _goal(self, event: pygame.event.Event) -> None:
        """Handler of GOAL_SCORED (Observer, P4 p.14): the HUD of this PC's side hears it. The
        screen subscribes this method and not that HUD's own: `follow_lobby` picks the HUD, and
        what `exit` unsubscribes must be what `enter` subscribed, whichever HUD is on by then."""
        self._hud.goal(event)

    def key_down(self, key: int) -> FlowEvent | None:
        if key == BACK_KEY:
            interface_sound(Sound.MENU_BACK)
            return FlowEvent.BACK
        self._keyboard.press(key)
        return None

    def key_up(self, key: int) -> None:
        self._keyboard.release(key)
```

- **O `enter` apanha as teclas que já estão em baixo**, como ao voltar da pausa contra a IA: quem volta do menu com o D premido anda logo.
- **O `exit` larga as teclas, e não para o relógio.** É a diferença para o `PlayingScreen`. Com o menu aberto, a raquete deste jogador fica parada, porque o teclado manda um `Neutral`, e a partida continua para os dois.
- O Esc devolve `BACK`, e a tabela leva ao menu por cima da partida. Perder o foco da janela dá `FOCUS_LOST`, que leva ao mesmo menu ([`flow.md`](core/flow.md)).
- **O HUD ouve os golos do `enter` ao `exit`** (P7 p.25), como contra a IA.
- **Porque um `_goal` e não o `hud.goal` direto.** Aqui há dois HUD, e o `follow_lobby` escolhe um quando a partida começa. Se o `enter` inscrevesse o `goal` do HUD que estava ativo, e o HUD mudasse antes do `exit` (uma revanche com o fim aberto, por exemplo), o `exit` tentava tirar outro handler e dava erro. O ecrã inscreve sempre o seu próprio `_goal`, que passa o evento ao HUD ativo nesse momento. O que o `enter` inscreve é sempre o que o `exit` tira.
- **Com o menu aberto, o HUD não ouve golos.** A partida continua por baixo e o marcador muda, mas o número não pulsa. É a dívida aceite no ADR 0033: o menu cobre a partida, e o handler segue a regra da P7 p.25.

**Problema:** em cada frame, o ecrã tem de ver primeiro a sala (acabou? começou outra partida?) e só depois correr a partida, ver se o outro PC ficou calado e publicar o que mudou.

```python
    def update(self, frame_ns: int) -> FlowEvent | None:
        """The room first: its end, then a match it started; then the match's frame, its silence
        and what changed in it, as game events (P7 p.3), the end among them, and its states to the
        sounds. Silence ends the room as a fall, on both PCs (ADR 0031), so a fallen room publishes
        nothing more."""
        session = self._session
        session.update(frame_ns)
        if session.ended is not None:
            return FlowEvent.ROOM_ENDED
        if self.follow_lobby():
            return FlowEvent.STARTED
        match = self._room_match()
        match.advance(frame_ns)
        if match.peer_silent:
            session.lose()
            return FlowEvent.ROOM_ENDED
        self._match_events.watch(match.current)
        self._sounds.hear(match.frame_states)
        return None

    def draw(self, surface: pygame.Surface) -> None:
        match = self._room_match()
        self._renderer.draw(surface, match.previous, match.current, match.alpha)
        self._hud.draw(surface, match.current)
        counters = match.counters
        if counters is not None and self._debug_on():
            self._counts.draw(surface, counters)

    def _room_match(self) -> RoomMatch[S]:
        if self._match is None:
            raise RuntimeError("no match: the lobby must start one first")
        return self._match
```

- **A sala primeiro.** O `session.update` lê o TCP do lobby. Se a sala acabou (o outro saiu, ou a ligação caiu), devolve `ROOM_ENDED`, e a tabela leva ao lobby, que diz porquê.
- **Depois, uma partida nova.** No ecrã de fim, este mesmo `update` corre por baixo; quando o anfitrião começa a revanche, devolve `STARTED`, e a tabela volta à partida.
- **Depois, o frame da partida.** O `advance` lê a porta UDP, corre os ticks e manda o que tem a mandar ([`remote_match.md`](net/remote_match.md)).
- **O silêncio acaba a sala como uma queda.** 3 s sem datagramas do outro PC e a partida diz `peer_silent`. O `lose` fecha a ligação sem `Leave`, e o outro PC, se ainda lá estiver, lê o fim da ligação e diz «A ligação caiu.», e não «O outro jogador saiu.» ([`session.md`](net/session.md)).
- **O golo e o fim são eventos**, como contra a IA: o produtor olha para o estado novo e publica-os. O fim chega ao fluxo no início do frame seguinte, e a tabela leva ao ecrã de fim em rede.
- **Uma sala que caiu não publica mais nada.** O silêncio e o fim da sala saem antes do `watch`. Se a sala acabou, o fluxo vai para o lobby, e um fim da partida que chegasse nesse frame não tinha para onde ir.
- **Os sons ouvem depois do produtor**, com todos os estados do frame, como contra a IA. Com o menu da sala aberto, este `update` continua a correr, e os toques continuam a ouvir-se: a partida não parou.
- **O menu e o fim chamam este `update`.** Assim, com o menu aberto ou no fim, a sala continua a ser lida e a partida continua a correr, sem código repetido.
- O `draw` desenha o minijogo e, por cima, o HUD do lado deste PC. No convidado, com o F3 ligado, junta os contadores do desenho por cima de tudo; o anfitrião não os tem (`counters` é `None`). Saem com a #152. O `_room_match` existe para o verificador de tipos: sem partida, o fluxo nunca chega aqui, e se chegasse o erro dizia porquê.

### O menu por cima da partida em rede: `RoomMenuScreen`

**Problema:** o Esc e perder o foco têm de dar ao jogador uma forma de sair, sem parar a partida do outro, e o ecrã tem de deixar claro que a partida continua.

```python
class RoomMenuScreen(MenuScreen):
    """The menu over a room's match, which goes on under it (ADR 0032). Its title says so, because
    against the AI the same Esc pauses, and the match is not darkened: the panel is opaque, so the
    text keeps its contrast, and the puck moving behind says the match goes on. "Continuar" is
    first, the safe choice for an Enter after coming back to the window, and Esc goes back to the
    match too. "Sair da sala" leaves the room, and the other side is told. The match's frame goes on
    here: its end opens the end screen, and the room's end the lobby."""

    __slots__ = ("_under",)

    def __init__(self, under: RoomMatchScreen[Any], session: RoomSession) -> None:
        super().__init__(ROOM_MENU_TITLE, (
            MenuItem("Continuar", FlowEvent.RESUME),
            MenuItem(LEAVE_ROOM, FlowEvent.LEAVE, session.leave),
        ))
        self._under: RoomMatchScreen[Any] = under

    def update(self, frame_ns: int) -> FlowEvent | None:
        return self._under.update(frame_ns)

    def _draw_under(self, surface: pygame.Surface) -> None:
        self._under.draw(surface)
```

- **É um menu como os outros**, com duas opções: «Continuar» volta à partida, «Sair da sala» sai (o `leave` avisa o outro PC) e a tabela leva à escolha do modo. O Esc também volta à partida.
- **O título é «A PARTIDA CONTINUA».** Contra a IA, o mesmo Esc pausa. Sem o título, quem joga das duas maneiras podia pensar que estava em pausa e largar o teclado à espera.
- **A partida não escurece.** A pausa contra a IA escurece o jogo parado (`DIM_ALPHA`). Aqui, o painel já é opaco e o texto tem o mesmo contraste, e ver o disco a mexer por trás confirma que a partida continua.
- **«Continuar» vem primeiro.** Quem volta à janela e carrega em Enter, sem ler, volta ao jogo, e não sai da sala.
- **O `update` passa ao ecrã da partida.** É por isso que a partida continua com o menu aberto. Se a partida acabar, ou a sala acabar, o `update` devolve esse acontecimento, e a tabela fecha o menu e leva ao fim ou ao lobby.
- O `_draw_under` desenha a partida por baixo do painel, sem escurecer (Template Method, como na pausa).

### O fim da partida em rede: `RoomMatchOverScreen`

**Problema:** no fim em rede, a revanche precisa do «sim» dos dois, e cada um tem de saber se o outro já disse que sim. Um segundo Enter não pode sair da sala por engano, e sair tem de avisar o outro.

```python
class RoomMatchOverScreen(Screen):
    """The end of a room's match, over its last frame, where the HUD says who won (ADR 0032).
    "Revanche" is this player's yes, as Enter in the lobby, and is not taken back (ADR 0029). Then
    the screen waits as the lobby does, with no deadline and no options, only Esc to leave, so a
    second Enter cannot leave the room by mistake; the host starts the rematch once it has both
    yeses. A line says whether the other player said yes, before this one does too, so neither
    waits without knowing why. "Sair da sala" and Esc leave the room, as the lobby's Esc does. As at
    the end against the AI, it ignores the keys for a moment and shows no options until then. The
    match's frame goes on under it, through the match's screen: the host keeps sending the last
    state, so the end reaches the guest even if some states were lost (ADR 0031)."""

    __slots__ = ("_under", "_session", "_shown_ns", "_chosen", "_panel", "_shown")

    def __init__(self, under: RoomMatchScreen[Any], session: RoomSession) -> None:
        self._under: RoomMatchScreen[Any] = under
        self._session: RoomSession = session
        self._shown_ns: int = 0
        self._chosen: int = REMATCH_OPTION
        self._panel: MenuPanel | None = None  # made on the first draw, and on each change
        self._shown: int = 0  # the `_version` the panel shows

    def enter(self) -> None:
        self._shown_ns = 0
        self._chosen = REMATCH_OPTION
        self._panel = None
```

- **Não é um `MenuScreen`.** Depois do «sim», as opções desaparecem e o ecrã espera como o lobby. Um menu tem sempre opções, e por isso este ecrã faz a escolha ele próprio, com as mesmas teclas e o mesmo painel (`MenuPanel`).
- `_shown_ns` conta o tempo desde que o fim apareceu, como no fim contra a IA. `_chosen` é a opção escolhida, a começar na revanche. `_panel` e `_shown` são a cache do painel e a versão que ele mostra.
- O `enter` repõe tudo: cada fim começa do zero.

**Problema:** cada tecla tem de fazer a coisa certa conforme o momento: cedo demais, depois do «sim», ou com a revanche já começada.

```python
    def key_down(self, key: int) -> FlowEvent | None:
        if not self._ready() or self._under.start_pending():
            return None  # too soon, or the rematch already started: a second yes would be for the next one
        if key == BACK_KEY:
            interface_sound(Sound.MENU_BACK)
            self._session.leave()
            return FlowEvent.BACK
        if self._said_yes():
            return None  # waiting for the other player: only Esc
        if key in UP_KEYS:
            self._chosen = (self._chosen - 1) % len(ROOM_END_OPTIONS)
            interface_sound(Sound.MENU_MOVE)
        elif key in DOWN_KEYS:
            self._chosen = (self._chosen + 1) % len(ROOM_END_OPTIONS)
            interface_sound(Sound.MENU_MOVE)
        elif key in CONFIRM_KEYS:
            interface_sound(Sound.MENU_CONFIRM)
            if self._chosen == REMATCH_OPTION:
                self._session.ready()
                return FlowEvent.REMATCH  # the lobby changes, not the screen: the host's start moves the flow
            self._session.leave()
            return FlowEvent.LEAVE
        return None

    def update(self, frame_ns: int) -> FlowEvent | None:
        self._shown_ns += frame_ns
        return self._under.update(frame_ns)
```

- **Meio segundo sem teclas**, como no fim contra a IA: uma tecla carregada para o jogo no último instante não escolhe por ninguém.
- **Com a revanche já começada, nada conta.** No anfitrião, o segundo «sim» começa a revanche dentro do `ready`, e o fluxo só muda no `update`. Um segundo Enter nesse frame seria o «sim» à partida a seguir.
- **O Esc sai sempre**, mesmo depois do «sim»: avisa o outro PC, e a tabela leva à escolha do modo.
- **Depois do «sim», só o Esc.** As setas e o Enter já não fazem nada, e o painel deixa de mostrar opções. Sem isto, um segundo Enter com a escolha em «Sair da sala» acabava a sala.
- **Os sons** são os dos menus: mexer, confirmar e o Esc. Como as teclas cedo demais e as depois do «sim» saem antes de chegar aos sons, nenhuma tecla que não faz nada soa.
- **A revanche é o «sim» deste jogador**, como o Enter do lobby. Devolve `REMATCH`, que na tabela não tem regra a partir deste estado: o ecrã fica. Quem muda o ecrã é o `STARTED`, quando o anfitrião junta os dois «sim».
- **«Sair da sala»** sai e devolve `LEAVE`; a tabela leva à escolha do modo.
- O `update` conta o tempo e passa ao ecrã da partida: a sala continua a ser lida, e é dali que vêm o `STARTED` da revanche e o `ROOM_ENDED` se o outro sair.

**Problema:** o painel tem de dizer o que este jogador pode fazer e o que o outro já decidiu, por baixo do resultado e dentro da janela, sem refazer o texto em cada frame.

```python
    def draw(self, surface: pygame.Surface) -> None:
        self._under.draw(surface)
        if not self._ready():
            return  # the result alone, until the options take keys
        version = self._version()
        if self._panel is None or version != self._shown:
            self._panel = self._render()
            self._shown = version
        self._panel.choose(self._chosen)  # nothing to choose once this player said yes
        height = surface.get_height()
        draw_panel(surface, self._panel, min(height // 2 + END_MENU_OFFSET, height - self._panel.node.size[1]))

    def _render(self) -> MenuPanel:
        lobby = self._session.lobby
        other = OTHER_READY if lobby is not None and lobby.remote_ready else OTHER_WAITING
        if self._said_yes():
            return MenuPanel(None, (YOU_READY, other, LOBBY_HINT), choices=0)
        return MenuPanel(None, (*ROOM_END_OPTIONS, other), choices=len(ROOM_END_OPTIONS))

    def _said_yes(self) -> bool:
        lobby = self._session.lobby
        return lobby is not None and lobby.local_ready

    def _version(self) -> int:
        """Which of the four sets of lines is on: whether each player said yes."""
        lobby = self._session.lobby
        return 0 if lobby is None else 2 * lobby.local_ready + lobby.remote_ready

    def _ready(self) -> bool:
        """Whether the moment that ignores the keys is over."""
        return self._shown_ns >= END_INPUT_DELAY_NS
```

- **Antes do «sim»:** «Revanche», «Sair da sala» e uma linha com o estado do outro («Outro jogador: a decidir» ou «a postos»). Só as duas primeiras se escolhem (`choices=2`). Assim, quem ainda não decidiu sabe se o outro já está à espera.
- **Depois do «sim»:** «Tu: a postos», o estado do outro e «Esc: sair da sala», as mesmas linhas do lobby, sem marcador (`choices=0`). O `choose` desse painel não faz nada, por isso o `draw` pode chamá-lo sempre, sem perguntar se o jogador já disse que sim.
- **A cache:** o painel faz-se uma vez e refaz-se só quando a versão muda. Há quatro conjuntos de linhas, um por cada combinação dos dois «sim»: `2 * local_ready + remote_ready` dá 0, 1, 2 ou 3. Em Python, numa conta, `True` vale 1 e `False` vale 0, porque o `bool` é um tipo especial de `int`.
- **O sítio do painel:** abaixo do resultado do HUD, como contra a IA, mas nunca a sair da janela. O painel em rede tem uma linha a mais, e o `min` sobe-o o que for preciso. Há um teste que confirma as duas coisas.

## Matéria usada

| Tópico | Slides | No código |
|---|---|---|
| State: um objeto por estado, a mesma chamada faz coisas diferentes | P4 pp.20–22 | `Screen` e as subclasses; o Esc em cada ecrã |
| Objetos de estado: a base com os métodos vazios | P5 p.20 | `Screen` |
| Comportamentos diferentes, sem `if` sobre o estado | P5 p.21 | `key_down`, `update` e `draw` de cada ecrã |
| Ciclo de vida: enter e exit fazem o mesmo venha-se de onde vier | P5 p.19 | o `enter` dos menus e do jogo; a partida nova é ação da opção |
| O DFA só se lembra do estado | P5 p.7 | a partida vive no `PlayingScreen`, fora de Q |
| O DFA só se lembra do estado | P5 p.7 | o minijogo escolhido vive fora de Q; o `ChangingMenuScreen` lê as opções dele no `enter` |
| Command e Event Queue: as teclas viram comandos na fila | P4 pp.3–7 e 34–35 | o `PlayingScreen` passa as teclas ao `KeyboardController` |
| Game Loop | P4 p.24 | o `update` do jogo avança o `GameLoop` |
| Herança para uma interface comum | P3, P5 p.20 | `Screen`, `MenuScreen`, `PanelScreen`, `RoomScreen` |
| Ciclo de vida: o enter abre a rede e o exit fecha-a | P5 p.19 | `RoomScreen`; o `exit` de criar sala e de «A entrar» também sai da sala |
| Sockets UDP e multicast | P8 pp.14 e 18–19 | os ecrãs das salas abrem-nos e fecham-nos ([`rooms.md`](net/rooms.md)) |
| Sockets que não bloqueiam, lidos uma vez por tick | P8 Expanded p.28 | o `accept` do ecrã de criar sala, uma vez por frame |
| Um timeout é uma decisão de política | P8 Expanded p.43 | o frame do `accept` não conta para o prazo do convidado |
| Singleton: não se usa | P4 pp.18–19 | os ecrãs de uma sala recebem a mesma `RoomSession` no construtor ([`session.md`](net/session.md)) |
| Cliente e servidor: o anfitrião decide, o convidado propõe e desenha | P8 Expanded p.30 | o `RoomMatchScreen` desenha um `HostMatch` ou um `GuestMatch` sem saber qual |
| Um timeout é uma decisão de política | P8 Expanded p.43 | 3 s de silêncio acabam a sala como uma queda (`peer_silent`, `lose`) |
| O DFA só se lembra do estado | P5 p.7 | a partida em rede vive no `RoomMatchScreen`, fora de Q, e o menu e o fim leem-na por ele |
| Produtor de eventos | P7 p.3 | o `MatchEvents` de cada ecrã da partida, com `start` na partida nova e `watch` em cada frame |
| Vida de um listener: inscrever ao ativar, tirar ao desativar | P7 p.25 | o `enter` e o `exit` dos dois ecrãs da partida inscrevem e tiram o handler do HUD |
| Observer, na forma funcional | P4 p.14 | o `hud.goal` e o `_goal` como handlers do `GOAL_SCORED` |
| O fim chega ao fluxo como evento, no frame seguinte | P7 pp.12–13 | o `update` dos ecrãs da partida devolve `None`; o `MATCH_ENDED` vem do handler da `app.py` |
| Scene graph | P9 p.16 | o `MenuPanel` é um ramo da árvore: o fundo é o pai das linhas, e a linha escolhida é o pai do marcador |
| Service Locator: o ecrã pede o áudio sem saber quem o faz | P4 pp.36–37 | `interface_sound`, chamado nas teclas dos menus, das salas e do Esc das partidas |
| Estado imutável lido por quem precisa | P4 p.24 (Game Loop), ADR 0008 | os sons do minijogo ouvem os `frame_states` dos dois ecrãs da partida, como o desenho lê o `previous` e o `current` |
| Som no PyGame | PyGame 101 p.14 | os quatro sons da interface, tocados pelo `MixerAudio` ([`mixer_audio.md`](core/mixer_audio.md)) |
| Service Locator: o ecrã pede a imagem sem saber quem a tem | P4 pp.36–37 | `draw_menu_background` |
| Surface e `blit` | PyGame 101 p.5 | o fundo dos menus colado no canto da janela |
| NDFA, simulado com o conjunto dos estados ativos | P5 pp.11–13 | o `MainMenuScreen` dá cada tecla ao `CodeRecogniser` ([`codes.md`](core/codes.md)) |
| Ciclo de vida: o enter põe a zero | P5 p.19 | o `enter` do menu principal volta o autómato a {q₀} e apaga o aviso |

Fora dos slides: o *Template Method* (`_draw_under` e `_panel_top`; `_text`, `_version`, `_choices` e `_chosen_line`; `_lines`), o `Protocol` genérico, a classe abstrata genérica `RoomScreen`, as posições relativas ao pai no painel, o painel feito uma vez (uma cache, como no HUD) e refeito só quando a versão muda, o meio segundo sem teclas no fim, o marcador além da cor (acessibilidade), o princípio de substituição de Liskov (o L de SOLID) no `RoomMatchScreen`, o começo da partida lido do estado do lobby e não dos acontecimentos, o `Silent` (Null Object, do capítulo do Service Locator do livro que a P4 segue, Nystrom, *Game Programming Patterns*).

## O que dizer na defesa

- **State:** "Cada ecrã é um objeto com os mesmos métodos: `key_down`, `update`, `draw`, `enter` e `exit`. A janela chama-os no ecrã aberto sem perguntar qual é, e por isso o Esc recua num menu e abre a pausa no jogo: é o State da P4 pp.20–22. Os ecrãs só devolvem o que aconteceu, e a tabela do `flow.py` decide a transição, para todas as transições ficarem num sítio (P5 p.16)."
- **Ciclo de vida:** "O `enter` e o `exit` fazem sempre o mesmo, venha-se de onde vier (P5 p.19). O jogo para o relógio no `exit` e retoma-o no `enter` sem perder a partida; os ecrãs de criar e procurar sala abrem o socket no `enter` e fecham-no no `exit`; o HUD ouve os golos só enquanto o ecrã da partida está ativo (P7 p.25)."
- **Rede:** "A partida em rede não é uma subclasse do jogo: o `PlayingScreen` promete parar o relógio, e em rede o relógio não pode parar, por isso uma subclasse partia o princípio de substituição de Liskov. Os sete ecrãs de uma sala recebem a mesma `RoomSession` no construtor, sem Singleton (P4 pp.18–19)."
- **Desacoplar:** "Os ecrãs pedem o som e o fundo ao Service Locator (P4 pp.36–37), sem saber quem os tem: no jogo, o mixer e as imagens carregadas; nos testes, um serviço nulo. O painel dos menus é um ramo do scene graph (P9 p.16): o marcador «>» é filho da linha escolhida, e escolher outra linha muda-o de pai."

## Perguntas que o docente pode fazer

1. **Onde está o padrão State?** Cada ecrã é um objeto com os mesmos métodos. A janela chama `flow.screen.key_down(tecla)` sem saber qual é, e cada ecrã responde à sua maneira. O Esc recua num menu, abre a pausa no jogo e leva a escolha para Sair no menu principal.
2. **No livro, cada estado devolve o estado seguinte. Porque é que os vossos não?** Os nossos devolvem só o que aconteceu (um `FlowEvent`), e a tabela do `flow.py` decide o resto. Assim, todas as transições estão num sítio, como pede a P5 p.16, e testam-se sem pygame. A P5 pp.20–24 junta as duas formas desta maneira.
3. **Como é que a partida sobrevive à pausa?** A partida vive no objeto do ecrã do jogo. Ir para a pausa corre o `exit` do jogo, que para o relógio sem apagar a partida, e voltar corre o `enter`, que o retoma.
4. **Como sabe o ecrã do jogo se a partida é nova ou retomada?** Não sabe, nem precisa. A partida nova é criada pela opção que a pede, antes de entrar. O `enter` faz sempre o mesmo (P5 p.19).
5. **Porque é que o ecrã de fim ignora as teclas durante meio segundo?** Porque aparece sem o jogador o pedir. Uma tecla carregada para o jogo no último instante escolheria a revanche sem querer. Nesse meio segundo, as opções não aparecem, para nada no ecrã ignorar teclas.
6. **Porque é que os menus não escrevem o texto em cada frame?** Porque o pygame cria uma imagem nova de cada vez que escreve um texto. O painel faz-se uma vez, com duas imagens de cada linha que se pode escolher, e os frames seguintes desenham a mesma árvore. Mudar a escolha troca duas imagens e muda o marcador de pai.
7. **Como é que a pausa desenha o jogo por baixo sem conhecer a partida?** Recebe o ecrã do jogo como um `Screen` e pede-lhe que se desenhe. Depois, escurece-o.
8. **O Esc no menu principal sai do jogo?** Não. Leva a escolha para «Sair», e é preciso um Enter. Assim, dois Esc seguidos num submenu nunca fecham o jogo por engano.
9. **Porque abrem o socket ao entrar no ecrã e não no arranque do jogo?** Porque só esse ecrã precisa dele. O `enter` abre e o `exit` fecha (P5 p.19), e o fluxo corre o `exit` em qualquer saída, até ao fechar a janela. Um anfitrião que saiu nunca fica a anunciar uma sala vazia, e cada visita lê outra vez as placas de rede.
10. **O que acontece se a rede cair a meio?** O `update` da rede dá `OSError`. O ecrã fecha o socket e mostra «Sem rede», com o que fazer. O jogo continua, e o Esc volta ao modo.
11. **A lista de salas muda sozinha. Como é que a escolha não salta para outra sala?** A escolha guarda-se como o IP da sala, e não como o número da linha. Se a sala de cima fechar, as outras sobem, e a escolha continua na mesma sala. Se a sala escolhida sair da lista, a escolha passa para a primeira.
12. **Porque é que o `RoomScreen` é abstrato e o `MenuScreen` não?** Os menus que só mudam nos dados são objetos do `MenuScreen`. Os dois ecrãs das salas mudam no código: cada um diz o que mostra (`_lines`), e o `@abstractmethod` obriga-os a isso.
13. **Como sabe o ecrã de procura quando redesenhar?** Pela versão da lista de salas, que só sobe quando uma sala entra ou sai. Os anúncios que repetem uma sala conhecida não mudam a versão, e o painel fica.
14. **Como é que sete ecrãs partilham a mesma sala sem uma variável global?** A `app.py` cria uma `RoomSession` e entrega-a aos sete no construtor. O fluxo é um DFA e só se lembra do estado (P5 p.7), por isso o que dura de um ecrã para o seguinte vive fora dele. Não é um Singleton (P4 pp.18–19): não há acesso global, e cada teste cria a sua.
15. **O que acontece se um programa que não é o jogo ligar à sala?** O anfitrião aceita a ligação e dá-lhe 5 s para dizer quem é. Se ficar calado ou mandar outra coisa, o ecrã larga-o e volta a escutar. A sala continua anunciada, e o jogador nem dá por isso.
16. **Porque é que o lobby do anfitrião não recebe `update` no frame em que aceita a ligação?** Porque esse frame passou quase todo antes de a ligação existir. Se contasse, o convidado perdia esse tempo do prazo sem ter culpa. O primeiro `update` é o do frame seguinte, e há um teste.
17. **Porque é que o `LobbyScreen` sai da sala no Esc, e não no `exit`, como os outros?** Porque o fluxo sai do lobby para a partida com a sala aberta. Um `leave` no `exit` fechava-a nesse momento. O fecho da janela está coberto pelo `run` da `app.py`, que chama o `leave` à saída.
18. **Porque é que o Enter deixa de contar depois de a partida começar?** Para o lobby, cada partida precisa dos dois «sim», e a seguir à primeira o «sim» seguinte é o da revanche. O anfitrião começa a partida a meio das teclas, e o fluxo só muda de ecrã no `update`: um segundo Enter no mesmo frame dizia «sim» à revanche sem o jogador querer. Há um teste para isso.
19. **E se dois jogos no mesmo PC criarem sala?** A porta do lobby é fixa, e só um a pode ter. O segundo não anuncia a sala, porque ninguém conseguia entrar, e diz «Este PC já tem uma sala. Fecha o outro jogo e volta.»
20. **Como distingue o jogador «o outro saiu» de «a ligação caiu»?** Pelo texto. Se chegou um `Leave`, o outro saiu por vontade. Se a ligação acabou sem `Leave`, caiu. O lobby dá dois acontecimentos diferentes, e o ecrã mostra uma frase para cada um.
21. **Porque é que a partida em rede não é uma subclasse do `PlayingScreen`?** Porque o `PlayingScreen` promete parar o relógio quando se sai dele, e em rede o relógio não pode parar. Uma subclasse que não cumprisse a promessa da mãe partia o princípio de substituição de Liskov, o L de SOLID: quem tivesse um `PlayingScreen` contava com a pausa e não a tinha. Duas classes pequenas, cada uma com a sua promessa, ficam mais claras.
22. **Porque não há pausa em rede?** Porque o relógio do outro PC não para. Uma pausa só de um lado deixava o outro jogador a jogar sozinho, ou à espera sem saber porquê. O Esc abre um menu com «Continuar» e «Sair da sala», e o título «A PARTIDA CONTINUA» diz que não é uma pausa. A raquete deste jogador fica parada enquanto o menu está aberto (ADR 0032).
23. **Como sabe o ecrã que a partida começou?** Compara o número de partida do lobby com o da partida que tem. Lê o estado, e não os acontecimentos, porque o anfitrião começa a partida dentro do seu `ready`, cujos acontecimentos nenhum ecrã lê, e o convidado sabe-o num `update`. Assim, o mesmo código serve aos dois e à revanche.
24. **O que acontece se o outro sair com o menu aberto, ou no fim?** O menu e o fim chamam o `update` da partida, que lê a sala primeiro. A sala acabou, e o `update` devolve `ROOM_ENDED`. A tabela leva ao lobby, que diz «O outro jogador saiu.» ou «A ligação caiu.».
25. **Porque é que, no fim em rede, depois da revanche só o Esc funciona?** Porque o «sim» não se retira, como no lobby. Se as opções ficassem, um segundo Enter com a escolha em «Sair da sala» acabava a sala para os dois. Sem opções, o painel mostra o mesmo que o lobby: «Tu: a postos», o estado do outro e «Esc: sair da sala».
26. **Porque é que o ecrã da partida deixou de devolver `MATCH_ENDED`?** Porque o fim passou a ser um evento de jogo (ADR 0033). O ecrã publica-o, e quem quiser ouve-o: o fluxo e o som. Se o ecrã continuasse a devolver `MATCH_ENDED`, o fim tinha dois caminhos, e um ouvinte novo obrigava a mexer no ecrã.
27. **Porque é que o HUD se inscreve no `enter` e não no construtor?** Porque a P7 p.25 diz que um listener se inscreve quando fica ativo e sai quando fica inativo. Inscrito no construtor, o HUD ouvia golos com o ecrã fechado, e ninguém o tirava. Inscrever e tirar em cada entrada e saída é seguro porque o `GameEvents` recusa a mesma inscrição duas vezes: um erro no par `enter`/`exit` aparece nos testes.
28. **Em rede, porque inscrevem um `_goal` e não o `goal` do HUD?** Porque há dois HUD e o ecrã escolhe um quando a partida começa. O `exit` tem de tirar exatamente o que o `enter` inscreveu. O `_goal` é sempre o mesmo método do mesmo ecrã, e passa o golo ao HUD que estiver ativo.
29. **Um golo com o menu da sala aberto não pulsa. É um bug?** É uma escolha registada no ADR 0033. Com o menu aberto, o ecrã da partida saiu (`exit`), e o HUD deixou de ouvir. O marcador muda na mesma, porque o menu chama o mesmo `update`. Pulsar por baixo de um painel opaco quase não se via.
30. **Como é que o marcador «>» segue a escolha sem ninguém lhe calcular a posição?** É filho da linha escolhida, com um deslocamento fixo à esquerda dela (P9 p.16). Escolher outra linha muda-o de pai, e a árvore soma os deslocamentos ao desenhar. Antes da #17 havia um painel inteiro por cada linha escolhida.
31. **Porque é que o menu dos modos é um `ChangingMenuScreen`, se os três minijogos se jogam em rede?** Porque as opções mudam com o minijogo escolhido: a petanca tem três níveis contra a IA, o hóquei e a Pinta um. Em cada visita, o menu pergunta que opções há, e só mostra as salas aos minijogos do `NETWORKED` da `app.py`, que hoje são os três.
32. **Como é que os ecrãs tocam sons sem conhecer o pygame do som?** Pelo Service Locator (P4 pp.36–37): o `interface_sound` pede o áudio ao `services` e chama `play`. No jogo responde o `MixerAudio`; nos testes, o `NullAudio` ou um que anota os sons. Os ecrãs são os mesmos nos dois casos.
33. **Porque é que o Esc do menu principal soa a «mexer» e não a «voltar»?** Porque ali o Esc só leva a escolha para «Sair», não volta a lado nenhum. O som está no `back` de cada menu, que é quem sabe o que o Esc fez, e diz o que aconteceu.
34. **Uma tecla que não faz nada soa?** Não. O som diz que a tecla fez alguma coisa: as setas sem salas ou com uma só, o Esc com «Sair» já escolhido, o fim antes do meio segundo, as teclas depois do «sim», o segundo «sim» no lobby e o «sim» a uma sala que já acabou ficam calados. Os testes de cada ecrã confirmam-no ([`test_screens.md`](../tests/test_screens.md)).
35. **Como é que o ecrã da partida toca os sons do hóquei sem saber que é hóquei?** Recebe um `MatchSounds`, um contrato com `start` e `hear`. Chama `start` com o primeiro estado de cada partida e `hear` com os estados de cada frame. A `app.py` dá-lhe o objeto que escolhe o minijogo; o do hóquei decide o que soa ([`sounds.md`](minigames/hockey/sounds.md)).
36. **Porque é que os sons recebem todos os estados do frame, e o produtor do golo só o último?** Porque um toque pode durar um só tick, e um frame lento corre dois. O placar não volta atrás, e por isso o último estado basta para o golo. Um toque que só existiu no primeiro tick perdia-se.
37. **Para que serve o `Silent`?** É o valor por defeito dos sons: um objeto com os mesmos métodos, que não faz nada (Null Object). O ecrã chama-o sempre, sem `if` para ver se há sons, e os testes que não ouvem nada criam o ecrã como antes. Não vem dos slides; vem do livro que a P4 segue, onde o serviço de áudio nulo faz o mesmo.
38. **Porque é que a pausa e o fim não têm o fundo dos menus?** Porque se desenham por cima da partida, e o jogador continua a ver o campo por baixo. Um fundo tapava-o.
39. **Como chega a imagem do fundo aos menus, sem passar pelos construtores?** Pelo Service Locator, como o som: o `draw_menu_background` pede-a ao `services` em cada frame. Com o serviço nulo, pinta a cor lisa de antes, e os testes dos menus não mudaram.
40. **Onde se escrevem os códigos, e porque só aí?** No menu principal. Lá, as letras não fazem nada, menos o W e o S, que nenhum código tem. Nos outros ecrãs, as letras já querem dizer outra coisa: no jogo, o A e o D movem o jogador.
41. **Escrever um código mexe no menu?** Não. Cada tecla vai ao autómato e depois ao menu, como sempre. As letras dos códigos não são teclas do menu; uma seta ou o Enter a meio fazem o que fazem e partem o código, porque são o símbolo `?`.
42. **Porque é que o ecrã não sabe o que o código faz?** Recebe uma função por código, e a `app.py` decide o que ela faz. Assim, o ecrã não depende da Pinta, e os testes dão-lhe funções que só apontam o código numa lista.
