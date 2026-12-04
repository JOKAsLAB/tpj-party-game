# `party/core/hud.py`

**Em resumo:** o HUD é o que aparece por cima do jogo: o marcador no topo e, quando alguém ganha, uma frase a dizer quem foi. Lê só o marcador e o resultado, que todos os minijogos têm. Cada número fica do lado do seu jogador, por isso percebe-se de quem é sem olhar para a cor, e os números são meio transparentes, para o disco se ver quando passa por baixo. Em rede, a palavra «TU» fica por baixo do número de quem joga neste PC, e o fim diz «GANHASTE» ou «PERDESTE». Quando alguém marca, o número dele cresce e volta ao tamanho normal, para o olho ir ao lado que marcou. Ao lado de cada número, por fora, está o avatar do jogador: um círculo ou um losango na cor dele, também meio transparente.

HUD quer dizer *heads-up display*: a informação desenhada por cima da cena. Este lê só o cabeçalho do estado (o marcador e o resultado, ADR 0021, [`state.md`](state.md)) e nunca o muda. O golo chega-lhe de outra maneira: como um evento, um aviso de que algo aconteceu, que o ecrã da partida lhe entrega ([`events.md`](events.md), [P7](../../../p07_eventos.md)). Por isso mora em `core/`, junto da base dos minijogos, e não dentro do hóquei. O desenho do minijogo vem primeiro (`renderer.md`), o HUD por cima, e a `app.py` mostra os dois de uma vez com o `flip` ([`app.md`](../app.md)). Desde a #17, o que o HUD mostra é um ramo da árvore da interface, o scene graph da P9 p.16: cada peça diz onde está em relação a outra, e a árvore põe-nas no ecrã ([`node.md`](../ui/node.md), ADR 0035).

## O código, bloco a bloco

### Importações e constantes

**Problema:** o HUD precisa de tamanhos, cores, frases e da duração do pulso, e a regra do `CLAUDE.md` não deixa números soltos no código.

```python
import time
from collections.abc import Callable
from typing import Any

import pygame

from party.core.minigame import PLAYERS
from party.core.services import services
from party.core.state import WON_BY, Outcome, ScoreKind, State
from party.ui.node import BoxNode, ImageNode, Node
from party.ui.panel import centred, column

Colour = tuple[int, int, int]

SCORE_SIZE: int = 72  # pixels: the default font's height for the score
SCORE_GAP: int = 24  # pixels between the centre line and each player's number
SCORE_TOP: int = 8  # pixels from the top of the screen
SCORE_ALPHA: int = 160  # of 255: the puck shows through the numbers, which stand out 7:1 on the ice
YOU_SIZE: int = 40  # pixels: the default font's height for the word under this PC's number
AVATAR_GAP: int = 16  # pixels between a number and its player's avatar, on the outer side: the pulse fits in it
LEFT_SEAT: int = 0  # the seat whose number sits left of the centre line
LEFT_SIDE: int = 0  # where a number sits: left of the centre line
RIGHT_SIDE: int = 1  # or right of it
SIDES: tuple[int, int] = (LEFT_SIDE, RIGHT_SIDE)
RESULT_SIZE: int = 80  # pixels: the default font's height for the result
RESULT_PADDING: int = 24  # pixels of backdrop around the result's lines
RESULT_LINE_GAP: int = 0  # pixels between the result's two lines: the font's own spacing is enough
TEXT_COLOUR: Colour = (245, 245, 245)
BACKDROP_COLOUR: Colour = (10, 12, 16)  # behind the result, so it reads over anything on the ice
DRAW_TEXT: str = "EMPATE"  # the same words on both PCs: nobody won
WINNER_TEXT: dict[Outcome, str] = {
    Outcome.SEAT_0_WON: "GANHA A ESQUERDA", Outcome.SEAT_1_WON: "GANHA A DIREITA", Outcome.DRAW: DRAW_TEXT,
}
YOU_TEXT: str = "TU"  # in a room, under this PC's player's number
YOU_WON: str = "GANHASTE"
YOU_LOST: str = "PERDESTE"
PULSE_PEAK: float = 1.5  # the scorer's number grows to this many times its size at the goal
PULSE_NS: int = 400_000_000  # and is back to its size after this long
PULSE_STEPS: int = 12  # sizes rendered at each goal; each frame shows the one its moment falls in
PULSE_EASE_POWER: int = 2  # the shrink's curve: 2 slows it down as a square near the end; higher, sooner
```

- `time` dá o relógio do pulso, e `Callable` é o tipo de "uma coisa que se chama", aqui o relógio que o HUD recebe ([bases: Funções](../../../bases.md#funções)).
- Importa o pygame porque é desenho. As regras do jogo não o conhecem (regra do `CLAUDE.md`).
- Do `state.py` vem o `Outcome`, que diz se a partida continua, quem a ganhou ou se foi empate, o `ScoreKind`, que diz se o marcador conta pontos ou é uma percentagem, o `State`, o tipo de qualquer estado de qualquer minijogo, e o `WON_BY`, que diz que `Outcome` quer dizer «ganhou o lugar 0» e qual quer dizer «ganhou o lugar 1» ([`state.md`](state.md)).
- Do `minigame.py` vem o `PLAYERS`, o número de lugares de uma partida (2), a constante que os minijogos já usam ([`minigame.md`](minigame.md)). O `services` é o Service Locator, de onde vêm os avatares ([`services.md`](services.md)).
- **Desde a #17, o HUD é um ramo da árvore da interface**, o scene graph da P9 p.16 ([`p09_engines.md`](../../../p09_engines.md), ADR 0035). Do `party/ui/` vêm os nós (`Node` agrupa, `ImageNode` mostra uma imagem, `BoxNode` pinta um fundo, [`node.md`](../ui/node.md)), o `centred`, que centra em píxeis inteiros, e a `column`, que empilha linhas num fundo, a mesma dos menus ([`panel.md`](../ui/panel.md)).
- `SIDES` são os dois lados por ordem, para o `_show_pulse` os percorrer. `RESULT_LINE_GAP` é a folga entre as duas linhas do resultado: 0, porque a letra já traz o seu espaço, e era assim antes da árvore.
- `Colour` é o tipo "três inteiros RGB". O `core/data.py`, o `ui/node.py` e os desenhos da Pinta e da petanca têm um igual: cada módulo escreve o seu, em vez de o importar de outro.
- Os tamanhos estão em píxeis, porque o HUD é do ecrã e não do mundo. `SCORE_SIZE` e `RESULT_SIZE` são a altura das letras da fonte por omissão do pygame, que vem com a biblioteca. Assim não há ficheiro de fonte para juntar ao jogo nem créditos a dar.
- `WINNER_TEXT` dá a frase de cada fim contra a IA. Diz o lado («esquerda», «direita»), ou «EMPATE» (`DRAW_TEXT`) quando a partida acaba com o marcador igual, o que só a Pinta faz (ADR 0037). O texto está em português porque é o que os jogadores leem; o código continua em inglês.
- **Os textos da rede (ADR 0032):** «TU» por baixo do número de quem joga neste PC, e no fim «GANHASTE» ou «PERDESTE». Em rede, «ganha a direita» obrigava o convidado a lembrar-se de que lado joga. O «TU» tem letra mais pequena (`YOU_SIZE`, 40 px) do que os números, porque é uma etiqueta e não pode competir com o marcador.
- Do `services.py` vem o `services`, o Service Locator do jogo (P4 pp.36–37), a quem o HUD pede os avatares ([`services.md`](services.md)).
- **`AVATAR_GAP`** é a folga entre um número e o seu avatar, 16 px (#49, ADR 0060). O pulso do golo cresce 1,5 vezes à volta do número, e tem de caber nela. Medido com a fonte do jogo: um «9» tem 27 px de largura e pulsa até 41, 7 px para cada lado; um «10» tem 54 e pulsa até 82, 14 px para cada lado. Só os marcadores de pontos pulsam (a percentagem da Pinta não, [`events.md`](events.md)), e nenhum passa dos dois algarismos, por isso o pulso nunca chega ao avatar.
- `BACKDROP_COLOUR` é um painel escuro por trás do resultado. Com ele, a frase lê-se bem por cima de qualquer coisa que esteja no gelo nesse momento.
- **`SCORE_ALPHA` é a opacidade dos números**, de 0 (invisível) a 255 (opaco). Opacos, os números tapavam o disco quando ele passava por baixo, na faixa de cima, por cima da peça em L. A 160 (63%), o disco vê-se através deles, e um número sobre o gelo fica com a cor (161, 163, 166). O contraste com o gelo é de 7,0 para 1, calculado com a fórmula de luminância do WCAG 2.1 sobre os píxeis desenhados. O critério 1.4.3 pede 4,5 para 1 ao texto normal e 3 para 1 ao texto grande ([WCAG 2.1, 1.4.3](https://www.w3.org/TR/WCAG21/#contrast-minimum)). Com 128, o contraste baixava para 4,9 para 1.
- **O pulso do golo:** o número de quem marcou cresce até 1,5 vezes o tamanho (`PULSE_PEAK`) e volta ao normal em 400 ms (`PULSE_NS`, em nanossegundos, milésimos de milionésimo de segundo, a unidade do relógio do jogo). O `_` em `400_000_000` só separa os milhares, para se ler; o Python ignora-o. `PULSE_STEPS` diz quantos tamanhos se preparam por golo: 12 em 400 ms dá um tamanho novo a cada 33 ms, o que a 60 FPS são 2 frames. O pulso usa o lugar e o tamanho, sem piscar e sem cor, por isso não incomoda quem é sensível a luzes que piscam e não depende de distinguir cores.

### `pulse_scale`: o tamanho em cada momento do pulso

**Problema:** o número tem de saltar logo para o tamanho máximo, para o golo se notar no frame em que chega, e voltar devagar, para o fim não dar um salto.

```python
def pulse_scale(progress: float) -> float:
    """How big the scorer's number is, `progress` (0 to 1) into the pulse: at its peak at once,
    then back to its size, slower as it gets there, so the end does not jump (ease-out)."""
    return 1 + (PULSE_PEAK - 1) * (1 - progress) ** PULSE_EASE_POWER
```

- `progress` vai de 0 (o golo) a 1 (o fim do pulso). Em 0, a conta dá `1 + 0,5 × 1 = 1,5`, o tamanho máximo. Em 1, dá `1 + 0,5 × 0 = 1`, o tamanho normal.
- O `**` é a potência, e `PULSE_EASE_POWER` vale 2: o quadrado faz a descida abrandar perto do fim. A meio do pulso, o número ainda está a 1,125, e não a 1,25. Chama-se *ease-out*, uma curva que chega devagar ao destino. Com 3, o número voltava mais depressa ao tamanho normal e abrandava mais no fim. Não vem dos slides; é uma prática comum de animação de interfaces.
- É uma função pura, sem pygame, para se testar com números ([`test_hud.md`](../../tests/test_hud.md)).

### `result_text`: a frase do fim

**Problema:** a primeira linha do fim depende de quem a lê: contra a IA, diz o lado que ganhou; em rede, diz a este jogador se ganhou.

```python
def result_text(outcome: Outcome, local_seat: int | None) -> str:
    """The result's first line, once the match is over: against the AI, the winning side; in a
    room, whether this PC's player won, since "left" and "right" make the guest work out which is
    theirs. A draw reads the same everywhere."""
    if local_seat is None or outcome is Outcome.DRAW:
        return WINNER_TEXT[outcome]
    return YOU_WON if outcome is WON_BY[local_seat] else YOU_LOST


def score_text(points: int, kind: ScoreKind) -> str:
    """How a score reads: a share with its percent sign, so "37%" is not taken for 37 goals."""
    return f"{points}%" if kind is ScoreKind.PERCENT else str(points)
```

- `local_seat` é o lugar de quem joga neste PC: 0 no anfitrião, 1 no convidado. Contra a IA é `None`, e a frase é a do lado.
- `WON_BY[local_seat]` é o `Outcome` da vitória desse lugar. Se for o resultado da partida, este jogador ganhou.
- **O empate lê-se igual em todo o lado.** Sem o `or outcome is Outcome.DRAW`, um empate em rede dava «PERDESTE» aos dois, porque não é a vitória de nenhum lugar.
- **`score_text`** escreve um número do marcador: com «%» quando é uma percentagem (a Pinta), sem nada quando são pontos (o hóquei). «37» na Pinta parecia 37 golos.
- Está numa função à parte, sem pygame, para se testar com os quatro casos sem desenhar nada ([`test_hud.md`](../../tests/test_hud.md)).

### `side_of`: de que lado fica o número de um lugar

**Problema:** o «TU» e o pulso precisam de saber se o número de um lugar está à esquerda ou à direita, e a mesma pergunta não deve ter duas respostas escritas em sítios diferentes.

```python
def side_of(seat: int) -> int:
    """Where a seat's number sits: on the left side of the centre line or on the right one."""
    return LEFT_SIDE if seat == LEFT_SEAT else RIGHT_SIDE
```

- Devolve `LEFT_SIDE` (0) ou `RIGHT_SIDE` (1), a mesma ordem dos dois números e dos dois lados da árvore. O lugar 0 joga à esquerda (`LEFT_SEAT`).
- Lugar e lado são coisas diferentes, com constantes diferentes, mesmo valendo hoje o mesmo: o lugar é de quem joga, o lado é onde o número fica no ecrã. Com nomes, o código lê-se `self._numbers[LEFT_SIDE]` em vez de `self._numbers[0]`.

### `Hud`: montar a árvore uma vez

**Problema:** carregar uma fonte e desenhar texto custa, e não se pode fazer em cada frame. E cada peça do HUD tem de saber onde fica em relação às outras: o número ao lado da linha do meio, o «TU» por baixo do número, o pulso no lugar do número.

```python
class Hud:
    """The score, always, and the result once a seat has won, read from the header that every
    state has (ADR 0021). Each number sits on its player's side of the centre line, so the place
    says whose it is without relying on colour, and the numbers are see-through, so the puck shows
    under them. In a room, `local_seat` is this PC's player: "TU" under that number says which one
    is theirs, as nothing else tells the guest that it plays on the right (ADR 0032). Beside each
    number, on the outer side, is its player's avatar, a shape of its own, so not even the
    avatars rely on colour (ADR 0060); the HUD asks the images service for them once, as it is
    made, and with the null service shows none. pygame makes
    a new surface each time it renders text, so the HUD renders only when the score or the outcome
    changes, and the frames in between reuse the surfaces (a cache; not in the slides). The words
    name the seats' sides, and a draw has its own (ADR 0037); a score that is a share reads with
    its percent sign (`score_text`). The score is state, so the HUD reads it from the state;
    a goal is something that happens, so the HUD hears it as an event (`goal`, P7 p.4). `now`
    gives the time in nanoseconds; a test gives a clock it moves by hand.

    What it shows is a branch of the scene graph (P9 p.16). Under the root, a group sits on the
    centre line at the top, with one group per side; each side holds its number, the number's
    pulse, the avatar and, in a room, "TU" under this PC's number. The result hangs from the root, centred.
    Each node is placed relative to its parent: a side relative to the centre line, "TU" relative
    to its side. Only the places that hang on a size are worked out again, when the score, the
    outcome or the screen's size changes; the tree adds the parents' offsets as it draws."""

    __slots__ = (
        "_score_font", "_result_font", "_pulse_font", "_local_seat", "_now", "_score", "_outcome",
        "_root", "_centre", "_sides", "_numbers", "_glows", "_you", "_result", "_placed_for",
        "_pulse", "_pulse_seat", "_pulse_started", "_score_kind", "_avatars",
    )

    def __init__(self, local_seat: int | None = None, now: Callable[[], int] = time.perf_counter_ns) -> None:
        if local_seat is not None and not 0 <= local_seat < len(WON_BY):
            raise ValueError(f"local_seat must be a seat, 0 to {len(WON_BY) - 1}, or None; got {local_seat}")
        pygame.font.init()  # safe to call again; the HUD may be made before pygame.init()
        self._score_font: pygame.font.Font = pygame.font.Font(None, SCORE_SIZE)
        self._result_font: pygame.font.Font = pygame.font.Font(None, RESULT_SIZE)
        self._pulse_font: pygame.font.Font = pygame.font.Font(None, round(SCORE_SIZE * PULSE_PEAK))
        self._now: Callable[[], int] = now
        self._local_seat: int | None = local_seat  # None against the AI
        self._score: tuple[int, int] = (0, 0)  # what the nodes below show
        self._outcome: Outcome = Outcome.PLAYING
        self._score_kind: ScoreKind = ScoreKind.POINTS  # how the numbers read; the state says
        self._root: Node = Node()
        self._centre: Node = self._root.add(Node())  # on the centre line, at the top of the screen
        left_side, right_side = self._centre.add(Node()), self._centre.add(Node((SCORE_GAP, 0)))
        self._sides: tuple[Node, Node] = (left_side, right_side)  # in the order of SIDES
        left, right = self._render_numbers(self._score)
        self._numbers: tuple[ImageNode, ImageNode] = (left_side.add(ImageNode(left)), right_side.add(ImageNode(right)))
        self._glows: tuple[ImageNode, ImageNode] = (left_side.add(ImageNode(left)), right_side.add(ImageNode(right)))
        for glow in self._glows:
            glow.visible = False  # the pulse, which shows in place of its side's number after a goal
        self._avatars: tuple[ImageNode, ...] = self._add_avatars()  # in seat order; none with no pictures
        self._you: ImageNode | None = None  # the word never changes, so it is rendered once
        if local_seat is not None:
            you = pygame.font.Font(None, YOU_SIZE).render(YOU_TEXT, True, TEXT_COLOUR)
            you.set_alpha(SCORE_ALPHA)
            self._you = self._sides[side_of(local_seat)].add(ImageNode(you))  # last, so over the pulse
        self._result: BoxNode | None = None  # hangs from the root once a seat has won
        self._placed_for: tuple[int, int] | None = None  # the screen size the nodes are placed for
        self._pulse: tuple[pygame.Surface, ...] = ()  # the scorer's number at each size of the pulse
        self._pulse_seat: int | None = None  # whose number pulses; None before the first goal
        self._pulse_started: int = 0  # when, in `now`'s nanoseconds
```

**A árvore do HUD**, montada aqui uma vez (cada seta vai do pai para o filho; o deslocamento de cada nó está entre parênteses):

```text
_root (0, 0)
├── _centre (meio do ecrã, SCORE_TOP)        posto pelo _place
│   ├── lado esquerdo (−24 − largura do número, 0)
│   │   ├── número da esquerda (0, 0)
│   │   ├── pulso da esquerda (escondido)
│   │   ├── avatar do lugar 0 (à esquerda do número), se houver imagens
│   │   └── «TU» (centrado por baixo do número), se este PC joga à esquerda
│   └── lado direito (24, 0)
│       ├── número da direita (0, 0)
│       ├── pulso da direita (escondido)
│       ├── avatar do lugar 1 (à direita do número), se houver imagens
│       └── «TU», se este PC joga à direita
└── resultado (centrado no ecrã), só depois de alguém ganhar
```

- **Estado e evento (P7 p.4):** o marcador é estado, um valor que continua verdadeiro até mudar outra vez, por isso o HUD lê-o do estado em cada frame. O golo é um evento, um facto que acontece num momento, por isso o HUD ouve-o pelo `goal`, mais abaixo. Ler o golo do estado obrigava o HUD a comparar o marcador com o do frame anterior, que é o trabalho do produtor de eventos ([`events.md`](events.md)).
- **O relógio (`now`)** é uma função que devolve a hora em nanossegundos. Por omissão é o `time.perf_counter_ns`, o relógio do jogo. Um teste passa um relógio que avança à mão, para ver o pulso num momento exato sem esperar ([`test_hud.md`](../../tests/test_hud.md)). É a mesma ideia do `is_down` e do `post` noutros ficheiros: o que depende do mundo de fora entra por parâmetro.
- **A fonte do pulso** tem 1,5 vezes o tamanho da do marcador (`round` arredonda para inteiro, porque a fonte quer píxeis inteiros). O texto desenha-se no tamanho máximo e encolhe-se, em vez de se ampliar um texto pequeno, que ficaria desfocado.
- **Os três atributos do pulso:** as imagens de cada tamanho (`_pulse`, um tuplo vazio antes do primeiro golo), o lugar de quem marcou (`_pulse_seat`, `None` antes do primeiro golo) e a hora a que o pulso começou (`_pulse_started`).
- **O lugar deste PC** (`local_seat`) é opcional: contra a IA não se passa, e o HUD fica como era. Um lugar que não existe (2, por exemplo) dá `ValueError` logo ao criar o HUD, em vez de um erro estranho no fim da partida. O número de lugares vem do `WON_BY`, para não haver um 2 solto no código.
- **A raiz e a linha do meio:** a `_root` é um nó vazio no canto do ecrã, de onde tudo pende. A `_centre` é outro nó vazio, um grupo, que o `_place` põe no meio do ecrã, à altura `SCORE_TOP`. Os dois lados do marcador são filhos dele, por isso basta mudar o `_centre` para os dois números irem com ele.
- **Os lados:** o direito começa 24 px depois da linha do meio (`SCORE_GAP`), e isso nunca muda. O esquerdo tem de acabar 24 px antes da linha, e por isso o seu deslocamento depende da largura do número: fica a cargo do `_place`. Cada número fica em (0, 0) do seu lado.
- **Os pulsos (`_glows`):** cada lado tem um segundo nó de imagem, escondido, para o pulso. Quando há pulso, o número normal esconde-se e o pulso aparece no lugar dele ([`_show_pulse`](#_show_pulse-o-pulso-no-lugar-do-número)). É um nó à parte, e não a imagem do número trocada, porque o pulso é maior e centra-se no número: o tamanho do número continua a ser preciso para essa conta e para o «TU».
- **Os avatares (#49, ADR 0060)** penduram-se cada um no lado do seu lugar, pelo `_add_avatars`, mais abaixo. Com o serviço de imagens nulo, o dos testes e das ferramentas, não há avatares, e o tuplo fica vazio.
- **A ordem dos filhos é a ordem do desenho** (o algoritmo do pintor, [`node.md`](../ui/node.md)). Em cada lado, o «TU» entra por último, por isso fica por cima do pulso, que é mais alto do que o número e pode chegar até ele.
- **O «TU» desenha-se uma vez**, porque nunca muda, e fica no lado de quem joga neste PC (o `side_of`). Tem a mesma transparência dos números (`SCORE_ALPHA`), para o disco se ver também através dele e o contraste com o gelo ser o mesmo, 7 para 1. Contra a IA, não há «TU»: o nó nem existe.
- **O resultado** só existe depois de alguém ganhar; até lá é `None`. O `_placed_for` guarda o tamanho do ecrã para que as posições estão calculadas, ou `None` quando é preciso calculá-las de novo ([`draw`](#draw-por-cima-do-frame)).
- `__slots__` fixa a lista de atributos do objeto, como nas outras classes do projeto: gasta menos memória, e um nome trocado dá erro em vez de criar um atributo novo ([bases: Classes e objetos](../../../bases.md#classes-e-objetos)).
- `pygame.font.init()` liga o módulo das fontes. Pode chamar-se várias vezes sem problema. Está aqui para o HUD funcionar mesmo quando é criado antes do `pygame.init()`, como acontece nos testes.
- As duas fontes carregam-se uma vez: `Font(None, tamanho)` lê a fonte por omissão do pygame.
- `_score` e `_outcome` guardam o que os nós mostram neste momento. Começam em 0-0, com a partida a decorrer, e os números «0» e «0» já ficam desenhados nos seus nós.
- `_numbers` são os nós dos dois números, e `_result` é o nó do painel do fim. Os testes leem-nos pelas propriedades `numbers`, `you` e `result`, mais abaixo.
- Guardar as imagens e só as refazer quando o marcador muda é uma cache, que não vem dos slides. As palavras do fim dizem os lados dos lugares, e o empate da Pinta tem as suas («EMPATE», ADR 0037). O teste `test_every_end_of_a_match_has_words_that_name_the_winning_side` falha quando entra um resultado sem frase: foi o que aconteceu quando o `DRAW` entrou no `Outcome`, antes de ter a sua.

### `goal`: ouvir o golo

**Problema:** quando alguém marca, o número dele tem de pulsar, escrito como o número parado, e as imagens desse pulso não se podem criar em cada frame.

```python
    def goal(self, event: pygame.event.Event) -> None:
        """Handler of GOAL_SCORED (Observer, P4 p.14): the scorer's number grows and shrinks back,
        so the eye goes to the side that scored, by place and size, with no flash and no colour.
        It reads as the plain number does (`score_text`), with the kind the last `draw` read from
        the state: the goal's own frame is drawn before its event comes, on the next frame.
        The sizes are rendered here, once per goal, shrunk from text rendered at the peak so they
        stay sharp, and each frame only picks one: no surface is made per frame."""
        seat: int = event.seat
        peak = self._pulse_font.render(score_text(event.score[seat], self._score_kind), True, TEXT_COLOUR)
        width, height = peak.get_size()
        frames: list[pygame.Surface] = []
        for step in range(PULSE_STEPS):
            shrink = pulse_scale(step / PULSE_STEPS) / PULSE_PEAK
            frame = pygame.transform.smoothscale(peak, (round(width * shrink), round(height * shrink)))
            frame.set_alpha(SCORE_ALPHA)
            frames.append(frame)
        self._pulse, self._pulse_seat, self._pulse_started = tuple(frames), seat, self._now()
```

- **Um handler** é o código que reage quando um evento lhe chega (P7 p.3). Este reage ao `GOAL_SCORED`, o evento do golo, que traz o lugar de quem marcou (`seat`), o marcador novo (`score`) e o tick ([`events.md`](events.md)).
- **Observer (P4 pp.12–14), na forma funcional da p.14:** o HUD não pergunta a ninguém se houve golo. O ecrã da partida inscreve este método na lista de quem ouve o golo quando o jogador entra na partida, e tira-o quando sai ([`screens.md`](../screens.md)). Quem publica o golo não sabe que o HUD existe.
- `peak` é o número de quem marcou, desenhado no tamanho máximo. `event.score[seat]` é o golo já contado: o 3 do 3-2, por exemplo.
- **O pulso escreve o número como o marcador o escreve:** passa pelo `score_text`, com o tipo de marcador (`_score_kind`) que o `draw` leu do estado. Num marcador em percentagem, pulsa «37%» e não «37». Até à #109 escrevia `str(...)`, sem o «%»: no golo, o «%» desaparecia durante os 400 ms, e o «37» do pico, com os algarismos 1,5 vezes maiores, ficava mais alto e mais estreito do que o «37%» parado (82 px contra 98 px de largura). Não se via, porque o `MatchEvents` só publica golos quando o marcador é de pontos ([`events.md`](events.md)), mas ficava errado no dia em que um minijogo de percentagem os publicasse.
- **O tipo já é conhecido quando o golo chega.** O `publish` põe o golo na fila, e o loop só a esvazia no início do frame seguinte (P7 p.13, [`p07_eventos.md`](../../../p07_eventos.md#entrega-em-fila-e-em-que-frame-pp67-1213)). Por isso, o `draw` do frame em que o marcador mudou corre antes do `goal`, e o tipo vem desse `draw`. É acoplamento temporal: o `goal` conta com um `draw` antes dele, e quem o garante é a ordem do loop (eventos, `update`, `draw`). As alternativas estão na pergunta 23.
- **O ciclo prepara os 12 tamanhos de uma vez.** No passo `step`, o momento do pulso é `step / 12` (0, 1/12, 2/12…), e o tamanho é o do `pulse_scale` nesse momento. Como a imagem já está no tamanho máximo, divide-se por `PULSE_PEAK` para saber quanto encolher: no passo 0 fica igual (1,5 / 1,5 = 1), no fim fica a dois terços.
- `pygame.transform.smoothscale` muda o tamanho de uma imagem e suaviza os píxeis, sem o efeito de escada do `scale` simples. Cada tamanho leva a mesma transparência dos números (`SCORE_ALPHA`).
- A última linha guarda tudo de uma vez: as imagens, num tuplo (uma lista que não muda), o lugar e a hora do golo, lida do relógio.
- **Custo:** cerca de 40 µs por golo (ver Números), uma vez. Nos frames do pulso, o `draw` só escolhe uma imagem já feita.

### `numbers`, `glows`, `avatars`, `you` e `result`: os nós vistos de fora

**Problema:** os testes precisam de ver onde ficou cada peça e se as imagens se reaproveitaram, sem lerem campos privados.

```python
    @property
    def numbers(self) -> tuple[ImageNode, ImageNode]:
        """The nodes of the two numbers, left side first."""
        return self._numbers

    @property
    def glows(self) -> tuple[ImageNode, ImageNode]:
        """The nodes of the two pulses, left side first: each hidden unless its number pulses."""
        return self._glows

    @property
    def avatars(self) -> tuple[ImageNode, ...]:
        """The nodes of the avatars, in seat order; none when the images service has no pictures."""
        return self._avatars

    @property
    def you(self) -> ImageNode | None:
        """The node of "TU", in a room; None against the AI."""
        return self._you

    @property
    def result(self) -> BoxNode | None:
        """The node of the result, once a seat has won; None while the match is on."""
        return self._result
```

- Cinco propriedades só de leitura ([bases: property](../../../bases.md#da-classe-e-não-do-objeto-classvar-classmethod-property-self)). Dão os nós, e de cada nó lê-se a posição no ecrã (`global_position`), o tamanho e a imagem ([`node.md`](../ui/node.md)).
- Entraram com a #17, para os testes das posições e do pulso ([`test_hud.md`](../../tests/test_hud.md)). O `glows` serve para o teste ver que, a meio do pulso, o pulso está visível e centrado no número, e o número escondido. O teste da cache, que antes lia o `_numbers` e o `_result` privados, passou a usá-las. O `avatars` entrou com a #49, para os testes verem onde fica cada avatar e que, sem imagens, não há nenhum.

### `draw`: por cima do frame

**Problema:** em cada frame, o marcador e o resultado têm de aparecer por cima do jogo, com o número de quem marcou a pulsar, sem escrever texto nem refazer contas quando nada mudou.

```python
    def draw(self, surface: pygame.Surface, state: State[Any]) -> None:
        """Draw over `surface`, which already holds the minigame's frame."""
        kind = state.SCORE_KIND
        if state.score != self._score or state.outcome is not self._outcome or kind is not self._score_kind:
            self._score, self._outcome, self._score_kind = state.score, state.outcome, kind
            for number, image in zip(self._numbers, self._render_numbers(state.score), strict=True):
                number.image = image
            self._show_result(state)
            self._placed_for = None  # the sizes changed, so the places hanging on them too
        size = surface.get_size()
        if size != self._placed_for:
            self._place(size)
            self._placed_for = size
        self._show_pulse()
        self._root.draw(surface)
```

- Recebe o estado de qualquer minijogo (`State[Any]`) e só lê o cabeçalho, o marcador e o resultado, e o tipo de marcador da classe do estado (`SCORE_KIND`). O tipo entra na comparação porque o mesmo HUD serve o hóquei e a Pinta: um 0 do hóquei e um 0% da Pinta são o mesmo número, mas escrevem-se de maneira diferente.
- **Só escreve texto quando algo muda.** O `font.render` do pygame cria uma superfície nova em cada chamada. Em cada frame, isso seriam objetos novos e lixo para o Python recolher, e a regra do `CLAUDE.md` não os deixa nos caminhos quentes. Por isso o HUD compara o marcador e o resultado com os que já tem, e só escreve quando são diferentes: no máximo uma vez por golo. Nessa altura, cada nó de número recebe a sua imagem nova (o `zip` junta os dois nós com as duas imagens, par a par; o `strict=True` dá erro se as contagens não baterem), e o resultado aparece ou sai da árvore (`_show_result`).
- **As posições também só se calculam quando é preciso.** Um número novo pode ser mais largo («10» contra «9»), e o lado esquerdo, o «TU» e o resultado dependem das larguras. Por isso, quando o texto muda, o `_placed_for` passa a `None`. O `_place` corre quando o `_placed_for` não é o tamanho atual do ecrã: na primeira vez, depois de um texto novo, ou se a janela mudar de tamanho. Nos outros frames, nenhuma conta de posição se repete. É a mesma ideia da cache do texto, que não vem dos slides.
- **O pulso** decide-se em cada frame (`_show_pulse`), porque muda com o tempo.
- **Depois, a árvore desenha-se toda** a partir da raiz (`self._root.draw(surface)`), e soma os deslocamentos dos pais enquanto desce ([`node.md`](../ui/node.md)). O HUD não calcula nenhuma posição no ecrã: só os deslocamentos de cada nó em relação ao pai.
- **Objetos por frame:** nenhuma imagem e nenhum nó. Ficam os pequenos: o tuplo do tamanho do ecrã, as posições que o `blit` e o `fill` recebem e os iteradores dos ciclos `for`, que o Python liberta logo. O custo de cada frame está em Números.
- No fim, o painel aparece ao centro do ecrã, por cima do mundo parado (a base deixou de correr o `_play`, `minigame.md`).
- O HUD desenha na superfície da janela, que ainda é o buffer de trás. O ecrã só a mostra no `flip` da `app.py`, com o jogo e o HUD de uma vez: o Double Buffer da P4 p.23.

### `_place`: os deslocamentos que dependem de um tamanho

**Problema:** a linha do meio depende da largura do ecrã, o lado esquerdo da largura do seu número, o «TU» do tamanho do número que marca, e o resultado do tamanho do ecrã. Estes deslocamentos têm de se refazer quando um destes tamanhos muda.

```python
    def _place(self, size: tuple[int, int]) -> None:
        """Places the nodes whose offsets hang on the screen's size or on the numbers' sizes."""
        width, height = size
        self._centre.offset = (width // 2, SCORE_TOP)
        self._sides[LEFT_SIDE].offset = (-SCORE_GAP - self._numbers[LEFT_SIDE].size[0], 0)  # ends a gap before
        you = self._you
        if you is not None and self._local_seat is not None:  # centred under this PC's number
            number = self._numbers[side_of(self._local_seat)]
            you.offset = (centred(number.size[0], you.size[0]), number.size[1])
        for seat, avatar in enumerate(self._avatars):  # outside its number, centred on its height
            number_width, number_height = self._numbers[side_of(seat)].size
            avatar_width, avatar_height = avatar.size
            x = -AVATAR_GAP - avatar_width if side_of(seat) == LEFT_SIDE else number_width + AVATAR_GAP
            avatar.offset = (x, centred(number_height, avatar_height))
        result = self._result
        if result is not None:
            result.offset = (centred(width, result.size[0]), centred(height, result.size[1]))
```

- **A linha do meio** fica a meio da largura, à altura `SCORE_TOP`. O `//` é a divisão inteira: as posições da árvore são píxeis inteiros ([`node.md`](../ui/node.md)).
- **A posição diz de quem é cada número.** O lado esquerdo começa à esquerda da linha do meio, a 24 px mais a largura do número, por isso o número acaba 24 px antes da linha. O direito começa 24 px depois, desde o construtor. Assim, quem não distingue o vermelho do azul sabe na mesma qual é o seu.
- **O «TU», em rede, fica centrado por baixo do número deste PC:** o deslocamento é em relação ao lado, que é o pai dele. Na horizontal, centra-se na largura do número; na vertical, começa onde o número acaba. O `side_of` escolheu o lado no construtor: o esquerdo no lugar 0 e o direito no lugar 1. Também aqui é a posição que diz de quem é, e não uma cor. Como o «TU» se centra no número normal e não no pulso, não salta quando o número deste PC pulsa.
- **Quando o número da esquerda passa de «9» a «10»**, o lado esquerdo recua, e o «TU» desse lado vai com ele, porque é filho do lado: é a vantagem das posições relativas ao pai. Um teste prova-o ([`test_hud.md`](../../tests/test_hud.md)).
- **Os avatares ficam por fora do seu número**, a 16 px (`AVATAR_GAP`), e centrados na altura dele. À esquerda, o avatar acaba 16 px antes do número: o deslocamento é menos a folga e menos a largura do avatar. À direita, começa 16 px depois do fim do número. Por fora, e não entre o número e a linha do meio, para os dois números continuarem perto um do outro, a ler-se juntos.
- **Quando o número da direita passa de «9» a «10»**, fica mais largo, e o avatar desse lado afasta-se o mesmo. Por isso a conta do avatar está aqui, no `_place`, que corre quando um tamanho muda. Um teste prova-o.
- **O resultado** fica centrado no ecrã, com o `centred` dos menus ([`panel.md`](../ui/panel.md)).
- O `if ... is not None` antes do «TU» e do resultado deixa o verificador de tipos saber que, lá dentro, o nó existe.

### `_show_pulse`: o pulso no lugar do número

**Problema:** enquanto pulsa, o número de quem marcou tem de dar o lugar à imagem do pulso deste momento, centrada nele, e o outro número tem de continuar normal.

```python
    def _show_pulse(self) -> None:
        """Shows the pulse's size of this moment in place of the scorer's number, centred on it,
        and each plain number everywhere else."""
        frame = self._pulse_frame()
        pulsing = None if frame is None or self._pulse_seat is None else side_of(self._pulse_seat)
        for side in SIDES:
            self._numbers[side].visible = side != pulsing
            self._glows[side].visible = side == pulsing
        if frame is not None and pulsing is not None:
            width, height = self._numbers[pulsing].size
            glow = self._glows[pulsing]
            glow.image = frame
            glow.offset = (centred(width, frame.get_width()), centred(height, frame.get_height()))
```

- `_pulse_frame` dá a imagem deste momento do pulso, ou `None` se não há pulso. `pulsing` é o lado que pulsa (pelo `side_of`), ou `None`.
- **Em cada lado, um dos dois nós aparece:** o número normal, se esse lado não pulsa, ou o pulso, se pulsa. Sem pulso, `pulsing` é `None`, nenhum lado é igual a `None`, e os dois números aparecem.
- **O pulso centra-se no número.** A imagem do pulso é maior do que o número, por isso o `centred` dá um deslocamento negativo: o pulso começa antes do canto do número, à esquerda e acima, e cresce à volta do centro dele.
- **Não escreve texto:** troca a imagem do nó por uma das 12 que o `goal` preparou.
- **A diferença de 1 píxel.** Quando o pulso sai pelo topo do ecrã, o deslocamento negativo arredonda para baixo (−4,5 dá −5), e antes da árvore o pygame cortava para o zero (−4). Na janela do jogo, fixa em 800×600, isto acontece nos 3 primeiros dos 12 tamanhos do pulso (os primeiros 100 ms), que ficam 1 px acima; tudo o resto do HUD ficou igual, comparado ao píxel com a versão anterior em 64 estados e 3 tamanhos de janela. Noutros tamanhos de janela, que o jogo não usa, o pulso e o «TU» podem ficar também 1 px à esquerda: antes, o meio do ecrã e a centragem eram duas metades com decimais, que somadas davam um píxel inteiro antes do corte; a árvore arredonda cada uma para baixo. Igualar o antigo obrigava a guardar meios píxeis nos nós, e o filho deixava de ficar a uma distância fixa do pai ([`node.md`](../ui/node.md)).

### `_pulse_frame`: que tamanho mostrar agora

**Problema:** em cada frame, o `draw` tem de saber se há pulso e qual dos 12 tamanhos corresponde a este momento.

```python
    def _pulse_frame(self) -> pygame.Surface | None:
        """The scorer's number at this moment of the pulse, or None when no pulse is on."""
        if self._pulse_seat is None:
            return None
        elapsed = self._now() - self._pulse_started
        if not 0 <= elapsed < PULSE_NS:
            return None
        return self._pulse[elapsed * PULSE_STEPS // PULSE_NS]
```

- Antes do primeiro golo não há pulso.
- `elapsed` é o tempo desde o golo. Fora dos 400 ms, o pulso acabou. O `0 <=` protege de um relógio que volte atrás, como o de um teste.
- `elapsed * PULSE_STEPS // PULSE_NS` diz em que doze avos do pulso estamos: com 100 ms passados, `100 × 12 // 400 = 3`, a quarta imagem. O `//` é a divisão inteira, que deita fora a parte decimal; assim a conta fica em inteiros, como os nanossegundos ([bases: Tempo em nanossegundos](../../../bases.md#tempo-em-nanossegundos)).
- **O pulso conta tempo real, não ticks.** É desenho, como a interpolação: a física não sabe dele. Se o jogador abrir a pausa a meio do pulso, o pulso acaba na mesma enquanto a pausa está aberta.

### `_add_avatars`: os avatares, pedidos uma vez

**Problema:** cada número precisa do avatar do seu jogador, que vem de um ficheiro. O HUD não sabe ler ficheiros nem deve saber, e o avatar tem de deixar o disco ver-se por baixo, como os números.

```python
    def _add_avatars(self) -> tuple[ImageNode, ...]:
        """Hangs each seat's avatar on its side and returns their nodes, in seat order; none when
        the images service has no pictures. Each is the HUD's own copy, see-through as the numbers
        (SCORE_ALPHA), which leaves the service's picture as it was."""
        images = services.get_images()
        marks: list[pygame.Surface] = []
        for seat in range(PLAYERS):
            picture = images.avatar(seat)
            if picture is None:
                return ()
            mark = picture.copy()
            mark.set_alpha(SCORE_ALPHA)
            marks.append(mark)
        return tuple(self._sides[side_of(seat)].add(ImageNode(mark)) for seat, mark in enumerate(marks))
```

- **Pede ao Service Locator** (P4 pp.36–37): o HUD não sabe se as imagens vêm de PNG, de memória ou de lado nenhum ([`services.md`](services.md)). Pede uma vez, quando nasce, e não em cada frame.
- Um avatar por lugar; o número de lugares é o `PLAYERS`, o mesmo que os minijogos usam para os comandos de cada tick. O construtor conta os lugares pelo `WON_BY`, porque lá a pergunta é outra: que lugares podem ganhar.
- **Sem imagem, nenhum avatar.** O serviço nulo devolve `None`, e o HUD devolve um tuplo vazio: desenha como antes da #49. Se faltasse só um dos dois, também não punha nenhum: um avatar sozinho dizia menos do que nenhum.
- **Uma cópia, meio transparente.** O `copy()` faz uma imagem nova, com os mesmos píxeis. O `set_alpha(160)` dá à cópia o alfa da surface inteira (fora dos slides; ficha da UC: transparência), o mesmo dos números: o disco vê-se através do avatar. O avatar já tem alfa por píxel, transparente à volta da forma; o pygame junta os dois, e cada píxel fica com o seu alfa vezes 160/255.
- **Porquê uma cópia:** o serviço dá a mesma imagem a todos os HUD. Mudar o alfa dela mudava-a para todos, e um teste confirma que a imagem do serviço fica como estava.
- No fim, cada cópia entra num `ImageNode`, pendurado no lado do seu lugar. O `add` devolve o nó, e o tuplo guarda-os pela ordem dos lugares. A posição de cada um é do `_place`.

### `_render_numbers` e `_show_result`: o texto

**Problema:** o marcador e o resultado são texto, e o pygame só os desenha como imagens: alguém tem de as fazer, meio transparentes, e de pendurar o painel do fim na árvore quando alguém ganha.

```python
    def _render_numbers(self, score: tuple[int, int]) -> tuple[pygame.Surface, pygame.Surface]:
        left, right = (
            self._score_font.render(score_text(points, self._score_kind), True, TEXT_COLOUR) for points in score
        )
        left.set_alpha(SCORE_ALPHA)
        right.set_alpha(SCORE_ALPHA)
        return left, right

    def _show_result(self, state: State[Any]) -> None:
        """Hangs who won and the final score, one line each, centred on a dark backdrop, from the
        root, in place of any result before; while the match is on, there is none."""
        if self._result is not None:
            self._root.remove(self._result)
            self._result = None
        if state.outcome is Outcome.PLAYING:
            return
        first, second = state.score
        kind = self._score_kind
        texts = (result_text(state.outcome, self._local_seat), f"{score_text(first, kind)}-{score_text(second, kind)}")
        lines = [ImageNode(self._result_font.render(text, True, TEXT_COLOUR)) for text in texts]
        self._result = self._root.add(column(lines, RESULT_LINE_GAP, RESULT_PADDING, BACKDROP_COLOUR))
```

- `font.render(texto, True, cor)` desenha o texto numa superfície nova. O `True` liga o antialiasing, que suaviza as bordas das letras.
- Os dois números desenham-se com a mesma expressão, uma vez por lugar, e desembrulham-se em `left` e `right`. O `set_alpha` dá a cada imagem a opacidade `SCORE_ALPHA`: no `blit`, o pygame mistura-a com o que já está no ecrã. O painel do fim não leva transparência, porque aparece com o mundo parado e tem o seu próprio fundo.
- **O resultado entra e sai da árvore.** Corre quando o marcador ou o resultado mudam. Primeiro tira o resultado antigo, se houver: numa revanche, o HUD passa para a partida nova, e o painel da anterior tem de sair. Com a partida a decorrer, fica assim, sem painel.
- **Com um vencedor, monta o painel:** duas linhas, quem ganhou («GANHA A ESQUERDA» contra a IA, «GANHASTE» ou «PERDESTE» em rede, pelo `result_text`) e o resultado («5-3»). Cada linha é um `ImageNode`, e a `column` empilha-as num fundo escuro, centradas, com 24 px de margem. É a mesma `column` do painel dos menus ([`panel.md`](../ui/panel.md)): antes da árvore, o HUD tinha a sua cópia desta conta.
- O painel pende da raiz, e o `_place` centra-o no ecrã. Faz-se uma vez, quando a partida acaba.
- `f"{first}-{second}"` é uma f-string: põe os valores dentro do texto ([bases: Erros](../../../bases.md#erros-raise-try-e-with), onde a f-string aparece pela primeira vez).

## Números

Um frame inteiro (o desenho do hóquei com as bocas das balizas e o HUD por cima), numa superfície de 800×600 fora do ecrã e sem o `flip`, demora **68,9 µs** (média de 2000 frames, `python -m tools.measure_tick`, 2026-11-11, PC do Joaquim). Antes das balizas e do HUD eram 58,5 µs, no mesmo PC e no mesmo dia. Num frame de 16,6 ms, a 60 FPS, isto é 0,4%. Com os números transparentes, duas corridas deram 68,1 e 75,5 µs: entre corridas, o valor varia mais do que custa a transparência.

O pulso (2026-11-28, PC do Joaquim, superfície de 800×600 fora do ecrã, duas corridas): o `goal` demora **40,3 a 41,7 µs**, a média de 300 golos, e corre uma vez por golo. O `draw` do HUD sozinho demora 2,1 a 2,7 µs, a média de 2000 frames, com ou sem pulso: a diferença fica dentro do que varia entre corridas. Mede-se assim, na raiz do repositório, com o `.venv` ativo (`python -` lê o código do teclado):

**Problema:** medir quanto custam o `goal` e o `draw` do HUD, com e sem pulso, sem abrir uma janela.

```python
import timeit

import pygame

from party.core.events import GOAL_SCORED
from party.core.hud import PULSE_NS, Hud
from party.minigames.hockey.simulation import ARENA_HEIGHT, ARENA_WIDTH, HockeySimulation

surface = pygame.Surface((int(ARENA_WIDTH), int(ARENA_HEIGHT)))  # off screen, as measure_tick
state = HockeySimulation().initial_state()
goal = pygame.event.Event(GOAL_SCORED, seat=0, score=(1, 0), tick=1)
clock_ns = [0]  # the HUD's clock, moved by hand
hud = Hud(now=lambda: clock_ns[0])
hud.draw(surface, state)  # the numbers rendered once, as on the first frame
print(f"goal: {timeit.timeit(lambda: hud.goal(goal), number=300) / 300 * 1e6:.1f} µs")
clock_ns[0] = 10 * PULSE_NS  # long after that goal: no pulse on
print(f"draw, no pulse: {timeit.timeit(lambda: hud.draw(surface, state), number=2000) / 2000 * 1e6:.1f} µs")
hud.goal(goal)
clock_ns[0] += PULSE_NS // 2  # halfway through the pulse, where the clock stays
print(f"draw, pulse on: {timeit.timeit(lambda: hud.draw(surface, state), number=2000) / 2000 * 1e6:.1f} µs")
```

O `timeit` corre a função muitas vezes e devolve o tempo total; a divisão dá a média de uma chamada, em microssegundos. O relógio do HUD é uma lista com um número, mudada à mão, para o pulso ficar parado a meio enquanto se mede.

A árvore (#17, ADR 0035), medida a 2026-11-28 com `python -m tools.measure_draw`, antes e depois no mesmo portátil (o mais rápido de 5 × 2000 frames, três corridas de cada lado, fora do ecrã): o HUD só com o marcador passou de 2,0 para 2,7 µs, com o «TU» de 2,7 para 3,5 µs e com o resultado de 25 para 86 µs. O resultado é o que mais sobe: antes era uma imagem opaca, colada de uma vez; agora são o fundo e duas linhas de letra grande, cujas bordas suaves se misturam com o fundo em cada frame. São 0,52% de um frame a 60 FPS, só no fim da partida, e não se otimiza ([`measure_draw.md`](../../tools/measure_draw.md)).

Os avatares (#49, ADR 0060), medidos a 2026-12-03 com o mesmo script, sem e com imagens na mesma corrida (três corridas): o HUD só com o marcador passou de 2,9–3,0 para 5,4–5,5 µs, e com o «TU» de 3,7 para 6,2–6,4 µs. São dois `blit` a mais, de imagens com alfa. Com o resultado, a diferença fica no que varia entre corridas (89–90 e 90–91 µs). Menos de 0,04% de um frame: não se otimiza.

## Matéria usada

| Tópico | Slides | No código |
|---|---|---|
| Scene graph | P9 p.16 | o HUD é um ramo da árvore: a linha do meio, os lados, os números, os pulsos, os avatares, o «TU» e o resultado, cada um em relação ao pai |
| Service Locator | P4 pp.36–37 | `_add_avatars` pede os avatares ao `services`; com o serviço nulo, não há |
| Transparência | ficha da UC | o avatar tem alfa por píxel, e a cópia do HUD ganha o alfa da surface inteira, 160 |
| Double Buffer | P4 p.23 | o HUD só lê o estado, desenha no buffer de trás, e o ecrã mostra tudo no `flip` |
| Game Loop: o render | P4 p.24 | `draw`, uma vez por frame, depois do desenho do minijogo |
| Observer, na forma funcional | P4 pp.12–14 | `goal` é um handler do `GOAL_SCORED`, inscrito pelo ecrã da partida |
| Evento, comando e estado | P7 p.4 | o marcador lê-se do estado; o golo ouve-se como evento |
| Handler | P7 p.3 | `goal` reage ao evento quando ele lhe chega |

Fora dos slides: desenhar o texto e calcular as posições só quando o que eles mostram muda (é a ideia do padrão Dirty Flag, que não está na P4); as posições relativas ao pai, que são dos engines e não do slide; a informação dada pela posição e não só pela cor (acessibilidade); o contraste do texto, medido com a fórmula do WCAG; a curva *ease-out* do pulso.

## O que dizer na defesa

- "O HUD lê o marcador e o resultado do cabeçalho do estado, que todos os minijogos têm, e desenha-os por cima do frame antes do `flip`. Nunca muda o estado: é o Double Buffer da P4."
- "O pygame cria uma superfície nova sempre que desenha texto, por isso o HUD só o faz quando o marcador ou o resultado mudam. Nos outros frames reaproveita as imagens que já tem."
- "Cada número está do lado do seu jogador: a posição diz de quem é, sem depender da cor. Em rede, o «TU» por baixo de um dos números diz qual é o deste PC, e o fim diz «GANHASTE» ou «PERDESTE»."
- "O marcador é estado, e o HUD lê-o do estado. O golo é um evento, P7 p.4, e o HUD ouve-o com um handler, o Observer da P4: quando chega, prepara os 12 tamanhos do pulso de uma vez, e cada frame só escolhe um."
- "O HUD é um ramo do scene graph da P9: a linha do meio é o pai dos dois lados, cada lado é o pai do seu número, do pulso e do «TU». Cada nó guarda só a posição em relação ao pai, e a árvore soma-as ao desenhar."

## Perguntas que o docente pode fazer

1. **Porque é que o HUD está em `core/` e não no hóquei?** Porque só usa o marcador e o resultado, que estão no cabeçalho de todos os estados (ADR 0021). Assim, nenhum minijogo tem de o repetir. Só as palavras do fim são do hóquei, porque dizem os lados.
2. **Porque não desenhar o texto em cada frame?** Porque o `font.render` cria uma superfície nova em cada chamada. A 120 frames por segundo, ou ao ritmo do ecrã com vsync (240 num ecrã de 240 Hz), isso era lixo constante. O HUD compara o que vai mostrar com o que já tem e só redesenha quando muda.
3. **Como sabe o jogador de quem é cada número?** Pela posição: o da esquerda é de quem joga à esquerda, e o da direita de quem joga à direita. A cor não é precisa, o que conta para quem não distingue cores.
4. **O que aparece no fim?** A frase de quem ganhou e o resultado, num painel escuro ao centro, por cima do mundo parado. A revanche e o sair são do ecrã de fim, no fluxo do jogo (o DFA do ADR 0024, `flow.md`).
5. **E o empate, na Pinta?** O `Outcome` ganhou o `DRAW` com a Pinta (ADR 0037), e o `WINNER_TEXT` a frase dele, «EMPATE». Quando o `DRAW` entrou sem frase, o teste `test_every_end_of_a_match_has_words_that_name_the_winning_side` falhou antes de o jogo dar erro. Em rede, o `result_text` tem um caso para o empate: sem ele, um resultado que não é a vitória deste lugar dava «PERDESTE» aos dois.
6. **Quanto custa?** O frame inteiro, com o hóquei e o HUD, demora 68,9 µs fora do ecrã; antes das balizas e do HUD eram 58,5 µs. É 0,4% de um frame a 60 FPS. O HUD sozinho, já com a árvore, demora 2,7 µs só com o marcador e 86 µs com o resultado ([`measure_draw.md`](../../tools/measure_draw.md)).
7. **Porque é que os números são transparentes?** Porque, opacos, tapavam o disco quando ele passava por baixo deles. A 63% de opacidade, o disco vê-se através, e os números ficam com um contraste de 7 para 1 sobre o gelo, acima dos 4,5 para 1 que o WCAG 2.1 pede ao texto normal.
8. **Em rede, como sabe cada jogador qual é o seu lado?** O «TU» fica por baixo do número de quem joga neste PC: à esquerda no anfitrião, à direita no convidado. É a posição que o diz, e não uma cor. No fim, a frase fala com o jogador («GANHASTE»), em vez de o obrigar a lembrar-se de que lado jogava (ADR 0032).
9. **Porque é que o HUD não pergunta se está em rede?** Não precisa: recebe o lugar deste PC, ou nada. O ecrã da partida em rede cria dois HUD, um por lugar, e usa o do lado deste PC ([`screens.md`](../screens.md)). O jogo contra a IA cria um sem lugar.
10. **Porque é que o golo chega como evento e o marcador não?** Porque o marcador é estado: continua verdadeiro de frame para frame, e lê-se quando é preciso. O golo é um facto de um momento (P7 p.4). Se o HUD o tirasse do estado, teria de guardar o marcador do frame anterior e comparar, e o som do golo (M4) teria de fazer o mesmo. Assim, a comparação faz-se uma vez, no produtor (`MatchEvents`, [`events.md`](events.md)), e quem precisa ouve.
11. **Porque não usar o bit `GOAL` do estado?** Porque só o estado do tick do golo o tem, e o convidado recebe os estados por UDP e pode perder esse (ADR 0027). O marcador está em todos os estados que vêm depois.
12. **O pulso cria imagens em cada frame?** Não. O `goal` desenha os 12 tamanhos uma vez, quando o golo chega (cerca de 40 µs). Em cada frame, o `draw` só escolhe um deles pela hora. É a regra do `CLAUDE.md` para os caminhos quentes. Por frame, só ficam objetos pequenos: o tamanho do ecrã, as posições que o `blit` recebe e os iteradores dos ciclos da árvore.
13. **E se o jogador estiver no menu da sala quando o golo acontece?** O ecrã da partida só inscreve o HUD enquanto a partida está no ecrã (P7 p.25), por isso esse golo não pulsa. O marcador muda na mesma, porque é lido do estado.
14. **O pulso pode aparecer na partida seguinte?** Não. O HUD passa de uma partida para a outra, mas o ecrã de fim ignora as teclas durante 500 ms, mais do que os 400 ms do pulso, por isso a revanche nunca começa com o número antigo a pulsar sobre o 0-0. Um teste prende essa relação (`test_the_winning_goals_pulse_is_over_before_a_rematch_can_start`, em `test_screens.py`).
15. **Porque é que o «TU» é filho do lado e não do ecrã?** Porque fica sempre por baixo do seu número. Quando o número da esquerda passa de «9» a «10», fica mais largo e o lado recua; o «TU» vai com o lado sem ninguém lhe mexer na posição em relação ao ecrã. Só o centramento por baixo do número se refaz no `_place` (P9 p.16, ADR 0035).
16. **Porque é que o pulso é outro nó e não a imagem do número trocada?** Porque o pulso é maior e centra-se no número: a conta precisa do tamanho do número normal, e o «TU» também. Com dois nós, o número normal fica com o seu tamanho, e só a visibilidade de cada um muda.
17. **A árvore mudou o que se vê?** Comparámos ao píxel com a versão anterior, em 64 estados e 3 tamanhos de janela. Na janela do jogo (800×600), só os primeiros 100 ms do pulso ficam 1 px acima, porque o pulso sai pelo topo, a árvore arredonda para baixo e o pygame cortava para o zero. Noutros tamanhos de janela, que o jogo não usa, o pulso e o «TU» podem ficar 1 px ao lado.
18. **Como é que o HUD sabe que o marcador da Pinta é uma percentagem?** Pela classe do estado: o `PaintState` diz `SCORE_KIND = ScoreKind.PERCENT`, e o `score_text` junta-lhe o «%». O HUD não pergunta que minijogo é, por isso um minijogo novo com percentagem não mexe aqui.
19. **Para que servem os avatares, se a posição já diz de quem é cada número?** Ligam o número ao jogador: o avatar tem a cor do jogador, a mesma nos três minijogos (`PLAYER_COLOURS`: vermelho à esquerda, azul à direita), a do taco, da personagem da Pinta e das bolas da petanca. A tinta da Pinta é essa cor mais escura. E têm formas diferentes, círculo e losango, por isso nem eles dependem só da cor (ADR 0060).
20. **Porque é que o HUD faz uma cópia do avatar?** Para lhe dar o alfa de 160 sem mexer na imagem do serviço, que é a mesma para todos os HUD. Um teste confirma que a do serviço fica opaca.
21. **E nos testes, sem imagens?** O serviço nulo não tem avatares, e o HUD fica como antes da #49. Os testes dos avatares dão ao locator um serviço com quadrados de cores conhecidas, e põem o nulo de volta no fim.
22. **O pulso e o número parado podiam escrever coisas diferentes?** Podiam, e escreviam: o número parado passava pelo `score_text` e o pulso não, por isso a Pinta pulsaria «37» em vez de «37%». Não se via, porque a Pinta não publica golos. A revisão independente da #49 deu por isso, e a correção seguiu a regra dos bugs: primeiro um teste que falhava (os dois pulsos com 82 px), depois a linha que o corrige. Agora as duas imagens saem da mesma função.
23. **Porque é que o tipo do marcador não vem no evento do golo?** Porque não é um facto do golo: é uma constante da classe do estado (`SCORE_KIND`), igual durante a partida toda, e o `draw` já a lê em cada frame. E hoje só há golos em marcadores de pontos, por isso esse campo valeria sempre `POINTS`. O preço é acoplamento temporal: o `goal` conta com um `draw` antes dele, garantido pela ordem do loop (P7 p.13). A outra alternativa era o `goal` guardar só o lugar e o `draw` seguinte, que recebe o estado, preparar os tamanhos. Não dependia da ordem, mas partia o trabalho do golo em dois sítios e pedia mais um campo para o golo pendente.
