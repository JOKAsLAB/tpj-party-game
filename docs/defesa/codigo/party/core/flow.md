# `party/core/flow.py`

**Em resumo:** o jogo passa por vários ecrãs: o menu, a escolha do minijogo e do modo, criar ou procurar uma sala, entrar nela, o lobby, o jogo, a pausa e o fim, e em rede a partida, o menu por cima dela e o fim dela. Este ficheiro diz, numa tabela, para que ecrã leva cada escolha em cada ecrã. É a máquina de estados do jogo inteiro, e testa-se sem abrir janela.

## A ideia, sem código

Pensa nas placas de um edifício. Em cada sala há placas que dizem para onde leva cada porta: «Jogar» leva à sala onde se escolhe o minijogo, «Voltar» à sala de onde vieste. Se numa sala não houver placa para uma porta, essa porta não abre e ficas onde estás. O edifício inteiro cabe numa folha, com a lista de todas as placas.

Aqui, as salas são os ecrãs (`ScreenId`), as portas são os acontecimentos (`FlowEvent`) e a folha das placas é a tabela `TRANSITIONS`. Quem anda pelo edifício é o `Flow`: sabe em que sala está e, a cada acontecimento, lê a folha e muda de sala.

Na matéria, é um **DFA**, um autómato finito determinístico (P5 pp.7–10): um conjunto de estados Q, um alfabeto de entrada Σ, uma função de transição δ, um estado inicial q₀ e um conjunto F de estados de aceitação. O `Flow` junta-lhe **objetos de estado**, um por ecrã, como nas pp.20–24 da P5 e no padrão **State** da P4 (pp.20–22). A decisão está no [ADR 0024](../../../../decisoes/adr_0024_fluxo_do_jogo.md). Os objetos de cada ecrã explicam-se nos ficheiros de `screens/`, a começar pela base, em [`screen.md`](../screens/screen.md).

## O código, bloco a bloco

### Importações

**Problema:** a tabela e o executor só precisam de enumerações, de um contrato e de um dicionário, e nada do pygame.

```python
from collections.abc import Mapping
from enum import Enum, auto
from typing import Protocol
```

- Não há `import pygame`. O fluxo decide para onde se vai e não desenha nada, por isso testa-se sem janela (`tests/test_flow.py`). O que precisa do pygame, os ecrãs, está no pacote `party/screens/`.
- `Enum` e `auto` dão nomes a um conjunto fechado de valores ([bases: Enum, IntEnum e IntFlag](../../../bases.md#enum-intenum-e-intflag)). O `auto()` dá a cada nome um número diferente, que nunca usamos: só importa o nome.
- `Protocol` é um contrato sem herança ([bases: Protocol](../../../bases.md#protocol-contrato-sem-herança)). `Mapping` é o tipo de qualquer dicionário que só se lê.

### Q: os estados

**Problema:** o jogo tem de saber em que ecrã está, e só pode estar num de cada vez.

```python
class ScreenId(Enum):
    """Q, the states (P5 p.7): one per screen. EXIT is terminal, since no rule leaves it; it is not
    an accepting state, because the flow is not a recogniser of words (P5 p.7)."""

    MAIN_MENU = auto()
    CHOOSE_MINIGAME = auto()
    CHOOSE_MODE = auto()
    HOST_ROOM = auto()  # this PC made a room and announces it
    FIND_ROOM = auto()  # this PC lists the rooms it hears
    JOINING = auto()  # this PC is connecting to the room it picked
    LOBBY = auto()  # the two PCs know each other, and each player says yes to the match
    PLAYING = auto()  # a match against the AI, which pauses
    PAUSED = auto()
    MATCH_OVER = auto()
    ROOM_MATCH = auto()  # a match between two PCs, which never pauses (ADR 0031)
    ROOM_MENU = auto()  # the menu over a room's match, which goes on under it
    ROOM_MATCH_OVER = auto()  # the end of a room's match, where each player says yes to the rematch
    EXIT = auto()
```

- Catorze estados: o menu principal, a escolha do minijogo, a escolha do modo, criar sala, procurar sala, a entrar numa sala, o lobby, o jogo, a pausa, o fim da partida, a partida em rede, o menu por cima dela, o fim dela e a saída. É o Q do 5-tuplo (P5 p.7).
- Um `Enum` garante que o estado atual é sempre um destes catorze. Com textos soltos, um erro de escrita («PAUSE» em vez de «PAUSED») criava um estado que não existe, sem aviso.
- **O EXIT é terminal:** nenhuma regra sai de lá, e o jogo fecha quando lá chega. Não é um estado de aceitação. O F do 5-tuplo só faz sentido num *reconhecedor*, uma máquina que lê uma palavra e diz «aceito» ou «rejeito». A P5 p.7 avisa que acabar o jogo não é o mesmo que aceitar uma palavra. No nosso fluxo, o F não se aplica.
- `HOST_ROOM` e `FIND_ROOM` entraram com a #18: no primeiro, este PC anuncia a sala; no segundo, mostra as salas que ouve ([`rooms.md`](../net/rooms.md)).
- `JOINING` e `LOBBY` entraram com a #19. No `LOBBY`, os dois PCs já se conhecem, e cada jogador diz «sim» à partida ([`lobby.md`](../net/lobby.md)).
- `ROOM_MATCH`, `ROOM_MENU` e `ROOM_MATCH_OVER` entraram com o passo 3b da #19 (ADR 0032). São a partida em rede, o menu que o Esc abre por cima dela e o fim dela.
- **A partida em rede tem estados próprios, e não usa o `PLAYING`.** Contra a IA, o Esc e perder o foco pausam; em rede, abrem um menu e a partida continua, porque o relógio do outro PC não para. Se os dois modos partilhassem o `PLAYING`, a regra (`PLAYING`, `FOCUS_LOST`) → `PAUSED` seria mentira em metade dos casos, e o ecrã teria de perguntar «estou em rede?» antes de cada coisa. Com estados próprios, cada regra diz o que acontece, e a tabela mostra que nenhum estado da rede leva à pausa.
- **O `JOINING` é um estado, e não uma espera escondida no ecrã de procurar.** Entre escolher uma sala e estar nela passa tempo: a ligação faz-se, e os dois PCs dizem quem são, cada passo com um prazo de 5 s. Nesse tempo, o Esc quer dizer outra coisa (desistir), o ecrã mostra outra coisa, e a procura de salas já não precisa de estar ligada. Com um estado próprio, isso lê-se na tabela, e o `exit` do ecrã de procurar fecha o socket da procura. A alternativa era uma variável «estou a entrar» dentro do ecrã de procurar, com um `if` em cada método: o que os objetos de estado existem para evitar (P5 p.21).

### Σ: o alfabeto de entrada

**Problema:** o fluxo precisa de uma lista fechada de tudo o que pode fazer mudar de ecrã.

```python
class FlowEvent(Enum):
    """Σ, the input alphabet (P5 p.7): what the player chooses, and what the window or the match
    reports. FOCUS_LOST is a symbol of its own, not BACK, so that losing focus on a menu does not
    go back a screen."""

    PLAY = auto()
    PICKED = auto()  # a minigame was chosen
    VS_AI = auto()  # the mode against the AI was chosen
    HOST = auto()  # "Criar sala"
    FIND = auto()  # "Procurar sala"
    JOIN = auto()  # a room was picked from the list
    JOINED = auto()  # the lobby reports that the two PCs know each other (ADR 0029)
    STARTED = auto()  # the lobby reports that both said yes and a match began, the first or a rematch
    ROOM_ENDED = auto()  # the other player left, or the connection fell
    LEAVE = auto()  # "Sair da sala"
    BACK = auto()  # Esc
    FOCUS_LOST = auto()  # the window lost focus, as with alt-tab
    MATCH_ENDED = auto()  # the match's state says a seat has won
    RESUME = auto()
    REMATCH = auto()
    TO_MENU = auto()
    QUIT = auto()  # "Sair", or the window was closed
```

- Cada símbolo é uma coisa que acontece. O jogador escolhe uma opção (`PLAY`, `PICKED`, `VS_AI`, `HOST`, `FIND`, `JOIN`, `LEAVE`, `RESUME`, `REMATCH`, `TO_MENU`, `QUIT`), carrega no Esc (`BACK`), a janela perde o foco (`FOCUS_LOST`), o lobby diz que os dois PCs já se conhecem (`JOINED`), que uma partida começou (`STARTED`) ou que a sala acabou (`ROOM_ENDED`), ou a partida acaba (`MATCH_ENDED`). São 17 símbolos, o Σ do 5-tuplo (P5 p.7).
- **Os três símbolos da partida em rede** (ADR 0032). O `STARTED` vem do lobby: os dois disseram que sim, e o anfitrião começou uma partida, a primeira ou uma revanche. O `ROOM_ENDED` também vem da rede: o outro saiu, a ligação caiu, ou o outro PC ficou 3 s calado. O `LEAVE` é a opção «Sair da sala». Não se usou o `TO_MENU`, porque sair da sala não leva ao menu principal, e sim à escolha do modo, como o Esc do lobby.
- **O `JOIN` e o `JOINED` são coisas diferentes.** O `JOIN` é do jogador: escolheu uma sala da lista. O `JOINED` vem da rede, como o `MATCH_ENDED` vem da partida: nenhuma tecla o dá. Quem o diz é o `update` do ecrã, quando o lobby confirma que os dois trocaram o `Join` e o `Welcome`.
- Os símbolos dizem o que aconteceu, e não que tecla foi. Quem traduz a tecla em símbolo é o ecrã que está aberto (o padrão State, em [`screen.md`](../screens/screen.md)), e a tabela só vê símbolos.
- **O `FOCUS_LOST` é um símbolo à parte,** e não o `BACK`. Se perder o foco fosse «voltar», um alt-tab no ecrã do modo levava-te ao ecrã anterior. Com um símbolo próprio, só o jogo tem regra para ele, e nos outros ecrãs não faz nada (bloco seguinte).
- O `QUIT` tem duas origens: a opção «Sair» e o fechar da janela.

### q₀ e δ: a tabela

**Problema:** é preciso saber onde o jogo começa e, para cada ecrã e cada acontecimento, para onde vai.

```python
START: ScreenId = ScreenId.MAIN_MENU  # q0 (P5 p.7)

TRANSITIONS: dict[tuple[ScreenId, FlowEvent], ScreenId] = {  # δ as a table (P5 pp.9 and 17)
    (ScreenId.MAIN_MENU, FlowEvent.PLAY): ScreenId.CHOOSE_MINIGAME,
    (ScreenId.CHOOSE_MINIGAME, FlowEvent.PICKED): ScreenId.CHOOSE_MODE,
    (ScreenId.CHOOSE_MINIGAME, FlowEvent.BACK): ScreenId.MAIN_MENU,
    (ScreenId.CHOOSE_MODE, FlowEvent.VS_AI): ScreenId.PLAYING,
    (ScreenId.CHOOSE_MODE, FlowEvent.BACK): ScreenId.CHOOSE_MINIGAME,
    (ScreenId.CHOOSE_MODE, FlowEvent.HOST): ScreenId.HOST_ROOM,
    (ScreenId.CHOOSE_MODE, FlowEvent.FIND): ScreenId.FIND_ROOM,
    (ScreenId.HOST_ROOM, FlowEvent.BACK): ScreenId.CHOOSE_MODE,
    (ScreenId.HOST_ROOM, FlowEvent.JOINED): ScreenId.LOBBY,
    (ScreenId.FIND_ROOM, FlowEvent.BACK): ScreenId.CHOOSE_MODE,
    (ScreenId.FIND_ROOM, FlowEvent.JOIN): ScreenId.JOINING,
    (ScreenId.JOINING, FlowEvent.BACK): ScreenId.FIND_ROOM,
    (ScreenId.JOINING, FlowEvent.JOINED): ScreenId.LOBBY,
    (ScreenId.LOBBY, FlowEvent.BACK): ScreenId.CHOOSE_MODE,  # leaving a room, host or guest
    (ScreenId.PLAYING, FlowEvent.BACK): ScreenId.PAUSED,  # in a match, going back is pausing
    (ScreenId.PLAYING, FlowEvent.FOCUS_LOST): ScreenId.PAUSED,
    (ScreenId.PLAYING, FlowEvent.MATCH_ENDED): ScreenId.MATCH_OVER,
    (ScreenId.PAUSED, FlowEvent.RESUME): ScreenId.PLAYING,
    (ScreenId.PAUSED, FlowEvent.BACK): ScreenId.PLAYING,
    (ScreenId.PAUSED, FlowEvent.TO_MENU): ScreenId.MAIN_MENU,
    # The pause makes no end, so one heard on it was played before it: it shows (ADR 0033).
    (ScreenId.PAUSED, FlowEvent.MATCH_ENDED): ScreenId.MATCH_OVER,
    (ScreenId.MATCH_OVER, FlowEvent.REMATCH): ScreenId.PLAYING,
    (ScreenId.MATCH_OVER, FlowEvent.TO_MENU): ScreenId.MAIN_MENU,
    (ScreenId.MATCH_OVER, FlowEvent.BACK): ScreenId.MAIN_MENU,
    # A room's match reacts to Esc, focus and the end otherwise than a match against the AI, so it
    # has states of its own (ADR 0032). A room that ends, wherever, lands on the lobby, which says
    # why; leaving it lands where the lobby's Esc does.
    (ScreenId.LOBBY, FlowEvent.STARTED): ScreenId.ROOM_MATCH,
    (ScreenId.ROOM_MATCH, FlowEvent.BACK): ScreenId.ROOM_MENU,  # no pause: the match goes on under the menu
    (ScreenId.ROOM_MATCH, FlowEvent.FOCUS_LOST): ScreenId.ROOM_MENU,
    (ScreenId.ROOM_MATCH, FlowEvent.MATCH_ENDED): ScreenId.ROOM_MATCH_OVER,
    (ScreenId.ROOM_MATCH, FlowEvent.ROOM_ENDED): ScreenId.LOBBY,
    (ScreenId.ROOM_MENU, FlowEvent.RESUME): ScreenId.ROOM_MATCH,
    (ScreenId.ROOM_MENU, FlowEvent.BACK): ScreenId.ROOM_MATCH,
    (ScreenId.ROOM_MENU, FlowEvent.LEAVE): ScreenId.CHOOSE_MODE,
    (ScreenId.ROOM_MENU, FlowEvent.MATCH_ENDED): ScreenId.ROOM_MATCH_OVER,
    (ScreenId.ROOM_MENU, FlowEvent.ROOM_ENDED): ScreenId.LOBBY,
    (ScreenId.ROOM_MATCH_OVER, FlowEvent.STARTED): ScreenId.ROOM_MATCH,  # the rematch: the host had both yeses
    (ScreenId.ROOM_MATCH_OVER, FlowEvent.LEAVE): ScreenId.CHOOSE_MODE,
    (ScreenId.ROOM_MATCH_OVER, FlowEvent.BACK): ScreenId.CHOOSE_MODE,
    (ScreenId.ROOM_MATCH_OVER, FlowEvent.ROOM_ENDED): ScreenId.LOBBY,
} | {  # quitting leads to EXIT from every other screen
    (screen, FlowEvent.QUIT): ScreenId.EXIT for screen in ScreenId if screen is not ScreenId.EXIT
}
```

- O `START` é o q₀: o jogo abre no menu principal.
- O `TRANSITIONS` é o δ em tabela, a primeira das duas formas de programar da P5 (p.16, com o código da p.17). A chave é o par (estado, evento) e o valor é o próximo estado, como na tabela do DFA da p.9. Em português:

| Estado | Evento | Próximo |
|---|---|---|
| Menu principal | jogar | Escolher minijogo |
| Escolher minijogo | escolheu | Escolher modo |
| Escolher minijogo | voltar | Menu principal |
| Escolher modo | contra a IA | Jogo |
| Escolher modo | voltar | Escolher minijogo |
| Escolher modo | criar sala | Criar sala |
| Escolher modo | procurar sala | Procurar sala |
| Criar sala | voltar | Escolher modo |
| Criar sala | os dois conhecem-se | Lobby |
| Procurar sala | voltar | Escolher modo |
| Procurar sala | escolheu uma sala | A entrar |
| A entrar | voltar | Procurar sala |
| A entrar | os dois conhecem-se | Lobby |
| Lobby | voltar | Escolher modo |
| Jogo | voltar (Esc) | Pausa |
| Jogo | perdeu o foco | Pausa |
| Jogo | a partida acabou | Fim |
| Pausa | continuar | Jogo |
| Pausa | voltar | Jogo |
| Pausa | menu principal | Menu principal |
| Pausa | a partida acabou | Fim |
| Fim | revanche | Jogo |
| Fim | menu principal | Menu principal |
| Fim | voltar | Menu principal |
| Lobby | a partida começou | Partida em rede |
| Partida em rede | voltar (Esc) | Menu por cima |
| Partida em rede | perdeu o foco | Menu por cima |
| Partida em rede | a partida acabou | Fim em rede |
| Partida em rede | a sala acabou | Lobby |
| Menu por cima | continuar | Partida em rede |
| Menu por cima | voltar | Partida em rede |
| Menu por cima | sair da sala | Escolher modo |
| Menu por cima | a partida acabou | Fim em rede |
| Menu por cima | a sala acabou | Lobby |
| Fim em rede | a partida começou (revanche) | Partida em rede |
| Fim em rede | sair da sala | Escolher modo |
| Fim em rede | voltar | Escolher modo |
| Fim em rede | a sala acabou | Lobby |
| todos menos a Saída | sair | Saída |

- A parte depois do `|` gera as treze regras de sair: de cada ecrã menos o EXIT, o `QUIT` leva ao EXIT. O `|` junta dois dicionários num novo. O `{... for screen in ScreenId if ...}` é um dicionário feito por compreensão: como uma lista por compreensão, mas com chave e valor. As treze linhas escritas à mão diziam o mesmo, mas um ecrã novo podia ficar sem a sua: os ecrãs das salas e os da partida em rede ganharam a deles sem ninguém a escrever.
- **As salas voltam ao modo:** de criar ou procurar sala, o Esc leva à escolha do modo, de onde se veio. Nenhum ecrã de uma sala tem regra para o `FOCUS_LOST`: um alt-tab deixa a sala aberta, a anunciar ou à espera.
- **Dois caminhos para o lobby, com o mesmo símbolo.** O anfitrião chega lá de «Criar sala», quando um convidado entra. O convidado chega de «A entrar», quando a sala o aceita. Nos dois, o símbolo é o `JOINED`: a mesma notícia, vinda de dois estados.
- **Desistir de entrar volta à lista,** para escolher outra sala. **Sair do lobby volta ao modo,** seja anfitrião ou convidado: a sala acabou para este PC, e daí escolhe-se criar outra ou procurar outra.
- **No jogo, voltar é pausar:** `(PLAYING, BACK)` leva à pausa. O mesmo Esc que recua um ecrã num menu abre a pausa no jogo.
- **Um fim ouvido na pausa leva ao fim** (ADR 0033). A pausa para a partida, por isso não produz fins; mas o fim é um evento entregue no início do frame seguinte, e, se o foco sair antes dessa entrega, a pausa abre primeiro. O fim só se publica uma vez: sem `(PAUSED, MATCH_ENDED)`, perdia-se no laço da pausa, e o «Continuar» voltava a uma partida acabada ([`events.md`](events.md)).
- **Em rede, voltar abre o menu, sem pausa** (ADR 0032). `(ROOM_MATCH, BACK)` e `(ROOM_MATCH, FOCUS_LOST)` levam ao `ROOM_MENU`, e a partida continua por baixo. Nenhum estado da rede tem regra para o `PAUSED`.
- **O fim da partida também chega com o menu aberto.** A partida corre por baixo do menu, e pode acabar lá: `(ROOM_MENU, MATCH_ENDED)` leva ao fim. Sem esta regra, o jogador ficava num menu de uma partida que já acabou.
- **A revanche em rede é um laço até o anfitrião a começar.** «Revanche» devolve `REMATCH`, e o fim em rede não tem regra para ele: o ecrã fica, à espera do «sim» do outro. Quem muda o ecrã é o `STARTED`, quando o anfitrião junta os dois «sim». Contra a IA, `(MATCH_OVER, REMATCH)` vai logo para o jogo, porque não há ninguém por quem esperar.
- **Uma sala que acaba, onde quer que acabe, vai para o lobby** (`ROOM_ENDED`). O lobby já sabe dizer «O outro jogador saiu.» ou «A ligação caiu.», e o Esc leva daí à escolha do modo. Assim, não foi preciso outro ecrã só para dar a notícia.
- **Sair da sala leva à escolha do modo,** tal como o Esc do lobby: «Sair da sala» (`LEAVE`) no menu ou no fim, e o Esc no fim. No menu por cima, o Esc volta à partida, como na pausa.
- O menu principal não tem regra para o `BACK`: lá, o Esc não sai do jogo (explicado em [`menus.md`](../screens/menus.md)).

### δ completa: o que falta na tabela

**Problema:** a tabela tem 51 regras, mas há 14 × 17 = 238 pares (estado, evento). Num DFA, cada par tem de ter um resultado.

```python
def next_screen(screen: ScreenId, event: FlowEvent) -> ScreenId:
    """δ(screen, event) (P5 p.8). A pair the table leaves out keeps the screen, as a self-loop
    would, so every pair has exactly one result and the DFA is complete (P5 p.8; the `dict.get`
    of p.17)."""
    return TRANSITIONS.get((screen, event), screen)
```

- O `get` de um dicionário devolve o valor da chave ou, se a chave não existir, o segundo argumento. Aqui, o segundo argumento é o próprio ecrã: um par que não está na tabela deixa o jogo onde está.
- É como se cada par em falta tivesse um **laço** (*self-loop*), uma regra que vai para o mesmo estado. A P5 p.8 diz que, num DFA, todos os pares têm resultado, nem que seja um laço, e que num jogo isso se escreve com a regra «evento não tratado → fica», que é o `dict.get` da p.17. Assim, a função δ dá resultado nos 238 pares, e o fluxo é um DFA.
- Exemplo: o `FOCUS_LOST` só tem regra nas duas partidas, contra a IA e em rede. No menu, perder o foco devolve o próprio menu.

### O contrato do ciclo de vida

**Problema:** quem muda de ecrã tem de avisar o ecrã que sai e o que entra, sem saber o que cada um faz.

```python
class Lifecycle(Protocol):
    """The two calls of a state's life cycle that the flow makes when it moves (P5 p.19)."""

    def enter(self) -> None: ...

    def exit(self) -> None: ...
```

- A P5 p.19 dá a cada estado três momentos: o `enter`, uma vez ao entrar; o `update`, em cada tick; e o `exit`, uma vez ao sair. O executor só faz o primeiro e o último. O `update` chama-o a janela, uma vez por frame ([`app.md`](../app.md)).
- Um `Protocol` diz que métodos um objeto tem de ter, sem o obrigar a herdar de nada. Qualquer objeto com `enter` e `exit` serve: os ecrãs a sério e os que os testes inventam.

### O executor: `Flow`

**Problema:** alguém tem de guardar o ecrã atual, ler a tabela a cada acontecimento e avisar os ecrãs quando o jogo muda.

```python
class Flow[S: Lifecycle]:
    """The DFA at run time, with one object per state (State, P4 pp.20-22; P5 pp.20-24): the table
    picks the next screen, and `_change` is the only place where the current one changes (P5
    p.16)."""

    __slots__ = ("_screens", "_current")

    def __init__(self, screens: Mapping[ScreenId, S]) -> None:
        missing = [screen.name for screen in ScreenId if screen not in screens]
        if missing:
            raise ValueError(f"every screen needs an object, missing {missing}")
        self._screens: dict[ScreenId, S] = dict(screens)
        self._current: ScreenId = START
        self._screens[START].enter()
```

- `Flow[S: Lifecycle]` é uma classe genérica ([bases: Genéricos](../../../bases.md#genéricos)). O `S` é o tipo dos objetos dos ecrãs e tem de cumprir o `Lifecycle`. No jogo, o `S` é o `Screen` de `screens/screen.py`, e por isso o `flow.screen` devolve um `Screen`, com todos os seus métodos.
- O construtor recebe um objeto para cada estado, num dicionário `ScreenId → objeto`. Se faltar algum, rebenta logo com `ValueError`, em vez de rebentar a meio do jogo, quando se chegasse a esse ecrã.
- Começa no q₀ e chama logo o `enter` do menu principal, como a FSM da P5 p.22 faz no construtor.
- O `__slots__` fixa os atributos do objeto ([bases: Classes e objetos](../../../bases.md#classes-e-objetos)).

### O que se lê de fora

**Problema:** a janela precisa de saber em que ecrã está, de falar com o objeto desse ecrã e de saber quando fechar.

```python
    @property
    def current(self) -> ScreenId:
        return self._current

    @property
    def screen(self) -> S:
        """The current screen's object, which the window loop hands the keys, the frames and the
        drawing to."""
        return self._screens[self._current]

    @property
    def screens(self) -> Mapping[ScreenId, S]:
        """The object of every state, read-only: to look at them all, as a test that walks every
        option of every menu does."""
        return self._screens

    @property
    def finished(self) -> bool:
        """True once the flow is at EXIT, which no rule leaves: the game closes."""
        return self._current is ScreenId.EXIT
```

- O `current` é o estado atual, o `screen` é o objeto desse estado e o `finished` diz se o jogo chegou ao EXIT. São propriedades: leem-se como atributos, mas ninguém de fora as pode mudar ([bases: property](../../../bases.md#da-classe-e-não-do-objeto-classvar-classmethod-property-self)).
- O ciclo da janela, na `app.py`, usa o `screen` para entregar as teclas, o tempo e o desenho ao ecrã aberto, e o `finished` para saber quando parar.
- O `screens` dá os objetos de todos os estados. O tipo `Mapping` só deixa ler, por isso quem o recebe não troca ecrãs. Usa-o um teste da `app.py` que percorre as opções de todos os menus e confirma que nenhuma fica sem regra (`tests/test_app.py`).

### Ler um símbolo e mudar de estado

**Problema:** cada acontecimento tem de passar pela tabela, e a mudança de ecrã tem de acontecer sempre da mesma maneira.

```python
    def fire(self, event: FlowEvent) -> None:
        """Read one input symbol (P5 p.23): look the pair up in the table and move there."""
        self._change(next_screen(self._current, event))

    def _change(self, target: ScreenId) -> None:
        """Exit the old screen, switch, enter the new one (P5 p.22). A self-loop runs neither, so an
        event that a screen ignores never restarts it."""
        if target is self._current:
            return
        self._screens[self._current].exit()
        self._current = target
        self._screens[target].enter()
```

- O `fire` lê um símbolo: procura o par na tabela e muda para lá. É o primeiro passo do tick da FSM da P5 p.23.
- O `_change` é o **único sítio que muda o estado atual** (P5 p.16). Faz três coisas por esta ordem, como o `change` da P5 p.22: o `exit` do ecrã que sai, a troca e o `enter` do que entra. O `_` no início do nome diz que é interno: de fora, só se muda de ecrã com o `fire`, ou seja, só pela tabela.
- **Um laço não faz nada:** se o alvo é o ecrã atual, não corre nem o `exit` nem o `enter`. Isto importa. Um alt-tab no menu dá um laço, e se o laço corresse o `enter`, o menu voltava à primeira opção sem o jogador perceber porquê. A P5 p.22 tem a mesma regra pelo mesmo motivo.

## Matéria usada

| Tópico | Slides | No código |
|---|---|---|
| Q, Σ, δ e q₀: o 5-tuplo | P5 p.7 | `ScreenId`, `FlowEvent`, `TRANSITIONS`, `START` |
| O F e o aviso sobre a aceitação | P5 p.7 | o EXIT é terminal, não de aceitação |
| DFA: um resultado por par, tabela completa com laços | P5 p.8 | `next_screen` e o `get(..., screen)` |
| A tabela de transição | P5 pp.9 e 17 | `TRANSITIONS` |
| Duas formas de programar; um só sítio muda o estado | P5 p.16 | a tabela mais os objetos; o `_change` |
| O ciclo de vida: enter, update, exit | P5 p.19 | `Lifecycle`; o `update` está nos ecrãs |
| Mudar de estado: exit, troca, enter; o laço não reentra | P5 p.22 | `_change` |
| Um tick: a tabela escolhe e depois o estado trabalha | P5 p.23 | o `fire`, e o `update` dos ecrãs na `app.py` |
| State: um objeto por estado | P4 pp.20–22 | o `Flow` guarda um objeto por `ScreenId` |

Fora dos slides: o `Protocol`, as classes genéricas, o `|` entre dicionários e o dicionário por compreensão.

## Perguntas que o docente pode fazer

1. **Qual é o 5-tuplo do vosso fluxo?** Q são os catorze `ScreenId`; Σ são os dezassete `FlowEvent`; δ é a tabela `TRANSITIONS`, com a regra «sem regra, fica»; q₀ é o menu principal. O F não se aplica: o fluxo não reconhece palavras, e o EXIT é terminal, não de aceitação (P5 p.7).
2. **É mesmo determinístico? E completo?** Sim. Cada par (estado, evento) tem um só resultado: o da tabela ou, se não estiver lá, o próprio estado. São 238 pares, 51 na tabela e 187 laços (P5 p.8). Um teste verifica os 187 laços e outro as 51 regras, e assim os 238 estão todos verificados.
3. **Porque é que perder o foco não é «voltar»?** Porque «voltar» num menu recua um ecrã, e um alt-tab não deve fazer isso. Com um símbolo próprio, só as partidas têm regra para ele: contra a IA pausa, em rede abre o menu.
4. **Se usam objetos de estado, para que querem a tabela?** A P5 p.16 apresenta as duas formas e as pp.20–24 juntam-nas. A tabela diz para onde se vai e os objetos dizem o que se faz em cada estado. Com a tabela, todas as transições leem-se num sítio e testam-se sem janela.
5. **Porque é que os estados são um `Enum` e não os próprios objetos, como na p.24?** Para a tabela ser só dados, sem pygame, e se testar sem janela. Cada `ScreenId` tem o seu objeto no `Flow`.
6. **O que acontece se um ecrã disparar um evento que não tem regra lá?** Nada: é um laço, e não corre nem o `exit` nem o `enter`.
7. **Onde fica a partida, se o DFA só se lembra do estado?** No objeto do ecrã do jogo, fora de Q ([`match.md`](../screens/match.md)). O DFA decide os ecrãs; os dados da partida são outra coisa e sobrevivem à pausa. Em rede, a partida fica no objeto do ecrã da partida em rede, e o menu e o fim leem-na por ele.
8. **Porque é que «a entrar numa sala» é um estado do fluxo?** Porque demora, e nesse tempo o jogo porta-se de outra maneira: o Esc desiste, o ecrã diz «A ligar à sala…», e a procura de salas já fechou. Com um estado próprio, isso está na tabela e testa-se sem janela. A alternativa era uma variável dentro do ecrã de procurar, com um `if` em cada método (P5 p.21).
9. **Quem dispara o `JOINED`, se nenhuma tecla o dá?** O `update` do ecrã que está aberto, quando o lobby confirma que os dois PCs se conhecem. É como o `MATCH_ENDED`, que vem da partida. O fluxo não distingue: lê símbolos, venham do jogador, da janela ou da rede.
10. **A IA do hóquei também é uma máquina de estados. Porque é que não usa objetos?** Porque os três estados dela só mudam o alvo do taco, e uma tabela chega (ADR 0019). Os ecrãs do fluxo fazem coisas muito diferentes (desenhar menus, correr a partida), e aí os objetos pagam-se.
11. **Porque é que a partida em rede tem três estados novos, em vez de usar os de contra a IA?** Porque o mesmo símbolo faz outra coisa: contra a IA, o Esc e perder o foco pausam; em rede, abrem um menu e a partida continua. Com os mesmos estados, a tabela dizia `PAUSED` e o jogo não pausava, ou cada ecrã perguntava «estou em rede?» com um `if` (P5 p.21). Com estados próprios, a tabela diz a verdade, e um teste confirma que nenhum estado da rede leva à pausa (ADR 0032).
12. **Porque é que uma sala que acaba vai sempre para o lobby?** Porque o lobby já diz «O outro jogador saiu.» ou «A ligação caiu.» e sai com o Esc. Um ecrã novo só para a notícia era um estado a mais, com as mesmas regras.
13. **Porque é que a «Revanche» em rede não muda de ecrã?** Porque é só o «sim» deste jogador. A partida nova precisa dos dois, e quem a começa é o anfitrião. O ecrã fica (um laço) até chegar o `STARTED`, que leva à partida nos dois PCs.
