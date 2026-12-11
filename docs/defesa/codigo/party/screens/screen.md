# `party/screens/screen.py`

**Em resumo:** cada ecrã do jogo (o menu, a escolha, as salas, o lobby, o jogo, a pausa, o fim, e a partida em rede com o menu por cima e o fim dela) é um objeto, e este ficheiro tem a base de todos, a classe `Screen`. A janela passa as teclas, o tempo e o desenho ao ecrã que está aberto, sem perguntar qual é, e por isso a mesma tecla faz coisas diferentes em cada ecrã: o Esc recua num menu, abre a pausa no jogo contra a IA e, em rede, abre um menu sem parar a partida. Aqui fica também o que os ecrãs partilham: as teclas dos menus, o fundo dos menus e o som da interface.

Os ecrãs estão no pacote `party/screens/`, um ficheiro por grupo: [`menu_panel.md`](menu_panel.md) (o painel de todos os menus), [`menus.md`](menus.md) (os menus), [`rooms.md`](rooms.md) (as salas antes da partida), [`match.md`](match.md) (a partida contra a IA), [`room_match.md`](room_match.md) (a partida em rede) e [`texts.md`](texts.md) (as palavras que os ecrãs mostram).

## A ideia, sem código

Pensa num leitor de música com um só botão. Com a música a tocar, o botão pausa; em pausa, o botão toca. Quem carrega não muda de botão: o que o botão faz depende do estado em que o leitor está. Se o leitor tivesse de perguntar «estou a tocar? estou em pausa? estou desligado?» de cada vez que se carrega, cada estado novo obrigava a mexer em todas as perguntas.

Aqui, cada estado é um objeto com os mesmos métodos: `key_down` (uma tecla desceu), `update` (passou um frame), `draw` (desenha-te), `enter` e `exit`. A janela chama sempre os mesmos métodos no ecrã aberto, e cada ecrã responde à sua maneira.

Na matéria, é o padrão **State** (P4 pp.20–22) e os **objetos de estado** da P5 (pp.19–24). O mapa de qual ecrã vem a seguir não está aqui: está na tabela de [`flow.md`](../core/flow.md). Os ecrãs dizem *o que aconteceu* (um `FlowEvent`), e a tabela diz *para onde se vai*. A decisão está no [ADR 0024](../../../../decisoes/adr_0024_fluxo_do_jogo.md). Uma exceção, desde a #15: o fim da partida não sai do `update` do ecrã. O ecrã publica-o como evento de jogo, e quem o ouve diz à tabela ([ADR 0033](../../../../decisoes/adr_0033_eventos_de_jogo.md)).

## O código, bloco a bloco

### Importações e constantes

**Problema:** os menus, as salas e a partida em rede precisam das mesmas teclas, e os menus fora da partida do mesmo fundo; cada número precisa de um nome que diga o que é.

```python
UP_KEYS: frozenset[int] = frozenset({pygame.K_UP, pygame.K_w})
DOWN_KEYS: frozenset[int] = frozenset({pygame.K_DOWN, pygame.K_s})
CONFIRM_KEYS: frozenset[int] = frozenset({pygame.K_RETURN, pygame.K_KP_ENTER, pygame.K_SPACE})
MENU_BACKGROUND: Colour = (20, 24, 32)  # behind the menus outside a match
```

- **As teclas dos menus:** as setas ou o W e o S mexem a escolha; o Enter, o Enter do teclado numérico ou o Espaço confirmam. Assim, a mão esquerda chega a tudo (WASD, Espaço e Esc), o que ajuda quem joga só com uma mão. São `frozenset`, conjuntos que não mudam, e perguntar se uma tecla está num conjunto é rápido.
- **O `MENU_BACKGROUND`** é a cor lisa por trás dos menus fora da partida. Desde a #49, só se pinta quando não há a imagem do fundo: nos testes e nas ferramentas, com o serviço de imagens nulo ([`draw_menu_background`](#o-fundo-dos-menus-draw_menu_background), abaixo).
- **Porque estão aqui:** as teclas usam-nas os menus ([`menus.md`](menus.md)), as salas ([`rooms.md`](rooms.md)) e a partida em rede ([`room_match.md`](room_match.md)), e todos já importam deste ficheiro a base `Screen`. O tipo `Colour` vem do HUD ([`hud.md`](../core/hud.md)).

### O som da interface: `interface_sound`

**Problema:** cada tecla que mexe num menu tem de ter resposta no ouvido, não só no ecrã. Mas os ecrãs não podem saber que classe faz o som, nem precisar de uma placa de som nos testes.

```python
def interface_sound(sound: Sound) -> None:
    """Play a sound of the interface through the Service Locator (P4 pp.36-37): the screens never
    know which provider makes it, and the null service keeps the tests silent."""
    services.get_audio().play(sound)
```

- **Service Locator (P4 pp.36–37):** o ecrã pede o áudio ao `services` e toca. No jogo, responde o `MixerAudio`; nos testes, o `NullAudio`, que não faz nada, ou o `RecordingAudio`, que anota ([`services.md`](../core/services.md)). Os ecrãs não mudam entre os dois.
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

- **Service Locator (P4 pp.36–37), como o som:** o ecrã pede a imagem ao `services`. No jogo, responde o `LoadedImages`, com o PNG já convertido para o formato da janela ([`images.md`](../core/images.md)); nos testes, o `NullImages`, que não tem imagem ([`services.md`](../core/services.md)).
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

- É a classe `State` da P5 p.20: todos os métodos existem e não fazem nada. Cada ecrã redefine só os que precisa. É herança usada para o que ela faz bem: uma interface comum, com um comportamento por omissão ([bases: Herança](../../../bases.md#herança-e-classes-abstratas)).
- Um método só com a docstring é válido em Python e não faz nada, como o `pass` do slide.
- **Polimorfismo:** a janela chama `flow.screen.key_down(tecla)` e não sabe que ecrã está aberto. A mesma chamada faz coisas diferentes consoante o estado, que é a frase do fundo da P5 p.21. Não há um `if ecrã == ...` em lado nenhum.
- O `key_down` e o `update` devolvem um `FlowEvent` ou `None` (nada aconteceu). O ecrã não muda de ecrã sozinho: diz o que aconteceu, e é a tabela do `flow.py` que decide.
- O ecrã de saída (EXIT) é um objeto desta classe tal como está: não faz nada, e o jogo fecha.

## Matéria usada

| Tópico | Slides | No código |
|---|---|---|
| State: um objeto por estado, a mesma chamada faz coisas diferentes | P4 pp.20–22 | `Screen` e as subclasses; o Esc em cada ecrã |
| Objetos de estado: a base com os métodos vazios | P5 p.20 | `Screen` |
| Comportamentos diferentes, sem `if` sobre o estado | P5 p.21 | `key_down`, `update` e `draw` de cada ecrã |
| Herança para uma interface comum | P3, P5 p.20 | `Screen`, `MenuScreen`, `PanelScreen`, `RoomScreen` |
| Service Locator: o ecrã pede o áudio sem saber quem o faz | P4 pp.36–37 | `interface_sound`, chamado nas teclas dos menus, das salas e do Esc das partidas |
| Som no PyGame | PyGame 101 p.14 | os quatro sons da interface, tocados pelo `MixerAudio` ([`mixer_audio.md`](../core/mixer_audio.md)) |
| Service Locator: o ecrã pede a imagem sem saber quem a tem | P4 pp.36–37 | `draw_menu_background` |
| Surface e `blit` | PyGame 101 p.5 | o fundo dos menus colado no canto da janela |
| Coesão: juntar o que serve uma só tarefa | P3 pp.5–7 | os ecrãs repartidos por sete ficheiros, um por grupo (#165) |

## O que dizer na defesa

- **State:** "Cada ecrã é um objeto com os mesmos métodos: `key_down`, `update`, `draw`, `enter` e `exit`. A janela chama-os no ecrã aberto sem perguntar qual é, e por isso o Esc recua num menu e abre a pausa no jogo: é o State da P4 pp.20–22. Os ecrãs só devolvem o que aconteceu, e a tabela do `flow.py` decide a transição, para todas as transições ficarem num sítio (P5 p.16)."
- **Desacoplar:** "Os ecrãs pedem o som e o fundo ao Service Locator (P4 pp.36–37), sem saber quem os tem: no jogo, o mixer e as imagens carregadas; nos testes, um serviço nulo."

## Perguntas que o docente pode fazer

1. **Onde está o padrão State?** Cada ecrã é um objeto com os mesmos métodos. A janela chama `flow.screen.key_down(tecla)` sem saber qual é, e cada ecrã responde à sua maneira. O Esc recua num menu, abre a pausa no jogo e leva a escolha para Sair no menu principal.
2. **No livro, cada estado devolve o estado seguinte. Porque é que os vossos não?** Os nossos devolvem só o que aconteceu (um `FlowEvent`), e a tabela do `flow.py` decide o resto. Assim, todas as transições estão num sítio, como pede a P5 p.16, e testam-se sem pygame. A P5 pp.20–24 junta as duas formas desta maneira.
3. **Como é que os ecrãs tocam sons sem conhecer o pygame do som?** Pelo Service Locator (P4 pp.36–37): o `interface_sound` pede o áudio ao `services` e chama `play`. No jogo responde o `MixerAudio`; nos testes, o `NullAudio` ou um que anota os sons. Os ecrãs são os mesmos nos dois casos.
4. **Uma tecla que não faz nada soa?** Não. O som diz que a tecla fez alguma coisa: as setas sem salas ou com uma só, o Esc com «Sair» já escolhido, o fim antes do meio segundo, as teclas depois do «sim», o segundo «sim» no lobby e o «sim» a uma sala que já acabou ficam calados. Os testes de cada ecrã confirmam-no (`tests/test_screens_*.py`).
5. **Porque é que a pausa e o fim não têm o fundo dos menus?** Porque se desenham por cima da partida, e o jogador continua a ver o campo por baixo. Um fundo tapava-o.
6. **Como chega a imagem do fundo aos menus, sem passar pelos construtores?** Pelo Service Locator, como o som: o `draw_menu_background` pede-a ao `services` em cada frame. Com o serviço nulo, pinta a cor lisa de antes, e os testes dos menus não mudaram.
7. **Porque é que os ecrãs estão em sete ficheiros, e não num só?** Até à #165, estavam todos no `screens.py`: 1200 linhas e 25 classes, juntas só por serem ecrãs, e quem escolhe qual corre é o fluxo. É a coesão *logical* da P3 p.7, a segunda pior das seis. Agora cada ficheiro junta o que partilha dados e código e muda junto: os menus, as salas, a partida contra a IA, a partida em rede. Quem procura a pausa abre o `match.py`, e uma mudança nas salas não toca nos menus (ADR 0063).
