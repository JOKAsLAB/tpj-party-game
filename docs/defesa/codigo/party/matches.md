# `party/matches.py`

**Em resumo:** o que muda de minijogo para minijogo: como se monta cada partida, contra a IA e entre dois PCs, que minijogo e que nível o jogador escolheu, e que desenho e que sons servem cada estado. A `app.py` monta o jogo com estas peças ([`app.md`](app.md)), e os ecrãs pedem uma partida, um desenho e uns sons sem saber de que minijogo são.

## A ideia, sem código

Pensa na ementa de um restaurante. Cada prato tem a sua receita, e a cozinha segue a receita do prato que se pediu; quem leva o pedido não precisa de saber cozinhar. Aqui, a ementa são os dicionários `AGAINST_AI` e `ROOM_MATCHES`, com uma linha por minijogo e a função que monta a partida dele. O `MinigameChoice` é o pedido: o minijogo e o nível escolhidos no menu. Os ecrãs levam o pedido: chamam a função e recebem a partida pronta.

Para acrescentar um minijogo, é aqui que entram as suas partidas, além do pacote dele em `party/minigames/`, do id no `MinigameId` ([`state.md`](core/state.md)) e do nome no `MINIGAME_NAMES` ([`texts.md`](screens/texts.md)). O renderer dele entra no `run` da `app.py` ([`app.md`](app.md)).

## O código, bloco a bloco

### `hockey_against_ai`: montar a partida

**Problema:** o jogo, os testes e a medição têm de montar exatamente a mesma partida.

```python
def hockey_against_ai(keyboard: KeyboardController) -> GameLoop[HockeyState]:
    """The M1 match: this PC's keyboard plays the left paddle (seat 0), the AI the right (seat 1)."""
    return GameLoop(HockeySimulation(), (keyboard, HockeyAI(seat=1)), FixedStep())
```

- A partida do M1: o hóquei, o teclado deste PC no taco da esquerda e a IA no da direita. A ordem do tuplo é a ordem dos lugares, e o `seat=1` da IA tem de bater com a posição dela no tuplo.
- O teclado vem de fora porque quem o cria também lhe passa as teclas (o ecrã do jogo). O loop não sabe nada de teclas.
- Está numa função para o jogo, os testes (`tests/test_app.py`) e a medição (`tools/measure_tick.py`) montarem exatamente a mesma partida. Antes, cada um repetia a linha do `GameLoop`.
- Com o fluxo, quem a chama é o ecrã do jogo, quando o jogador escolhe «Contra a IA» ou «Revanche». O ecrã recebe-a como a função que cria uma partida (bloco seguinte).
- Até aqui, os dois lugares eram ocupados por um `IdleController`, que nunca dava comandos. Saiu, porque já não o usava ninguém.

### `paint_against_ai`, `petanque_against_ai`, `AIOption`, `petanque_levels`, `AGAINST_AI` e `clearing_targets`: os minijogos que há

**Problema:** o menu tem de saber que minijogos existem, e como se monta a partida de cada um contra a IA (na petanca, em três níveis).

```python
def paint_against_ai(keyboard: KeyboardController, paths: AIPaths | None = None) -> GameLoop[PaintState]:
    """The Pinta against the AI: this PC's keyboard plays the left seat, the AI the right one, in an
    arena from a seed drawn at random, never the open one (ADR 0046). The AI writes the path it
    plans into `paths`, for the debug view (ADR 0047)."""
    seed = random.randint(OPEN_SEED + 1, MAX_SEED)
    return GameLoop(PaintSimulation(seed), (keyboard, PaintAI(1, paths)), FixedStep())


def petanque_against_ai(keyboard: KeyboardController, planner: Callable[[], ThrowPlanner]) -> GameLoop[PetanqueState]:
    """The petanque against the AI: this PC's keyboard plays the left seat, which throws first, and
    the AI the right one, with the planner `planner` makes: MINIMAX (ADR 0050) or MCTS (ADR 0051),
    each aiming with the neural network (ADR 0052). The keyboard's seat may undo its last throw
    with U (ADR 0053)."""
    return GameLoop(PetanqueSimulation(undo_seat=0), (keyboard, PetanqueAI(1, planner())), FixedStep())


MatchMaker = Callable[[KeyboardController], GameLoop[Any]]  # makes a match against the AI


@dataclass(frozen=True, slots=True)
class AIOption:
    label: str
    make: MatchMaker


AGAINST_AI_LABEL: str = "Contra a IA"
EASY_PLANNER: partial[MctsPlanner] = partial(MctsPlanner, inverse=NET_INVERSE)  # a partial: the debug view adds its targets
MEDIUM_PLANNER: Callable[[], ThrowPlanner] = partial(MinimaxPlanner, MEDIUM_DEPTH, inverse=NET_INVERSE)
HARD_PLANNER: Callable[[], ThrowPlanner] = partial(MinimaxPlanner, HARD_DEPTH, inverse=NET_INVERSE)


def petanque_levels(targets: MctsTargets | None = None) -> tuple[AIOption, ...]:
    """The petanque's levels in the mode menu, the easiest first, by how they fared against each
    other (ADR 0066). The easy AI, MCTS, writes its last search into `targets`, for the debug view."""
    easy: Callable[[], ThrowPlanner] = partial(EASY_PLANNER, targets=targets)
    return (
        AIOption(f"{AGAINST_AI_LABEL}: fácil", partial(petanque_against_ai, planner=easy)),
        AIOption(f"{AGAINST_AI_LABEL}: médio", partial(petanque_against_ai, planner=MEDIUM_PLANNER)),
        AIOption(f"{AGAINST_AI_LABEL}: difícil", partial(petanque_against_ai, planner=HARD_PLANNER)),
    )


# In the menu's order. Each minigame's first option is the one the smoke test plays (SMOKE_RUNS).
AGAINST_AI: dict[MinigameId, tuple[AIOption, ...]] = {
    MinigameId.HOCKEY: (AIOption(AGAINST_AI_LABEL, hockey_against_ai),),
    MinigameId.PAINT: (AIOption(AGAINST_AI_LABEL, paint_against_ai),),
    MinigameId.PETANQUE: petanque_levels(),
}


def clearing_targets[**P, M](targets: MctsTargets, make: Callable[P, M]) -> Callable[P, M]:
    """`make`, which first empties `targets`: every match starts with no search in the debug view,
    whatever its level or room, and a rematch shows none before the easy AI's first search."""
    def make_clear(*args: P.args, **kwargs: P.kwargs) -> M:
        targets.clear()
        return make(*args, **kwargs)
    return make_clear
```

- **`paint_against_ai`** é o par do `hockey_against_ai`: o teclado no lugar 0 e a IA da Pinta no lugar 1 ([`ai.md`](minigames/paint/ai.md)). A arena sai de uma semente sorteada com `random.randint`, de 1 a 2³²−1: nunca a 0, que é o chão sem blocos (#30; [`arena.md`](minigames/paint/arena.md)). Cada partida, e cada revanche, tem outra arena. O `paths` é onde a IA escreve o caminho que planeia (#31); sem ele, a IA guarda-o só para si.
- **`petanque_against_ai`** faz o mesmo para a petanca, com a IA que procura. O `planner` é uma função que cria o planeador do nível: o MINIMAX com 1 ou 2 lançamentos de profundidade ([`search.md`](minigames/petanque/search.md)) ou o MCTS ([`mcts.md`](minigames/petanque/mcts.md)). Contra a IA, o teclado pode desfazer o seu último lançamento com U (`undo_seat=0`, #38). Recebe-se a função, e não o planeador feito, porque cada partida, e cada revanche, precisa de um planeador novo, com a sua semente e a sua memória de quem começou a ronda. O lugar 0, o teclado, lança primeiro na 1.ª ronda (`FIRST_STARTER`).
- **`AIOption`** é uma opção do menu dos modos contra a IA: as palavras e a função que monta a partida. O hóquei e a Pinta têm uma; a petanca tem uma por nível (#35). Uma dataclass congelada não se muda depois de criada ([bases: Dataclasses](../../bases.md#dataclasses)).
- **`partial(petanque_against_ai, planner=…)`** faz uma função nova que só recebe o teclado, com o planeador já escolhido. Assim os três níveis têm a forma de um `MatchMaker`, como as outras partidas. `EASY_PLANNER`, `MEDIUM_PLANNER` e `HARD_PLANNER` são, da mesma maneira, funções que criam o planeador de cada nível: o MCTS no fácil, o MINIMAX com 1 lançamento de profundidade no médio e com 2 no difícil. A ordem é a da força medida em partidas IA contra IA: o MCTS perde aos dois MINIMAX, e a profundidade 2 ganha 8–2 à 1 (ADR 0066). Os três apontam com a rede neuronal (`inverse=NET_INVERSE`, [`net.md`](minigames/petanque/net.md), #37): a procura escolhe onde pôr a bola, e a rede diz com que mira e força.
- **`petanque_levels`** monta os três níveis da petanca. O `targets` é um quadro onde o MCTS do fácil escreve a sua última procura: os alvos que experimentou e quantas vezes visitou cada um ([`mcts.md`](minigames/petanque/mcts.md), `MctsTargets`). O renderer da petanca lê o mesmo quadro e desenha-o com o F3 (#141, [`renderer.md`](minigames/petanque/renderer.md)). O `EASY_PLANNER` é um `partial`, e não um `Callable` qualquer, porque aqui se lhe junta mais um argumento, o `targets`. No `AGAINST_AI`, os níveis vêm sem quadro (`None`): a IA procura na mesma, só não escreve. O `run` troca as opções da petanca por outras com o quadro que o renderer lê, como já fazia com as da Pinta e o caminho da IA.
- **`clearing_targets`** embrulha uma função que monta partidas: antes de cada uma, limpa o quadro. Assim uma partida nova, ou uma revanche, não mostra no F3 a procura da partida anterior. É um *decorator* escrito à mão: devolve uma função nova, `make_clear`, que faz uma coisa antes e depois chama a original (fora dos slides). O `[**P, M]` diz ao verificador de tipos que a função nova recebe os mesmos argumentos (`P`) e devolve o mesmo (`M`) que a original, seja ela qual for (PEP 695 e PEP 612; fora dos slides).
- **`AGAINST_AI`** liga cada minijogo às suas opções. Um dicionário guarda a ordem de entrada, e é essa a ordem do menu: o hóquei primeiro, para os três Enter do smoke test continuarem a dar o hóquei; a petanca em terceiro. A primeira opção de cada minijogo é a que o smoke test joga, por isso o fácil vem antes do médio.
- `MatchMaker` é só um nome para o tipo "função que recebe o teclado e devolve uma partida", para não o repetir.

### `MinigameChoice`: o minijogo escolhido

**Problema:** o menu dos minijogos escolhe, e o menu dos modos e a partida contra a IA precisam de saber o que foi escolhido, e com que nível. O fluxo é um DFA, e um DFA só se lembra do estado em que está.

```python
    def choose(self, minigame: MinigameId) -> None:
        """Pick `minigame`, with its first option against the AI until another is picked."""
        if minigame not in self._against_ai:
            raise ValueError(f"no minigame {minigame!r} to choose")
        self._chosen = minigame
        self._level = 0

    def against_ai(self, keyboard: KeyboardController) -> GameLoop[Any]:
        """A new match of the chosen minigame against the AI, with the chosen option: a rematch
        keeps it."""
        return self._against_ai[self._chosen][self._level].make(keyboard)
```

- **Fica fora do DFA**, como a partida do ecrã do jogo: o estado do fluxo é «a escolher o modo», e não «a escolher o modo do hóquei». Com um estado por minijogo, a tabela de transições duplicava a cada minijogo novo (P5 p.7; ADR 0024). O nível também fica aqui, pela mesma razão: «a jogar a petanca no médio» não é um estado do fluxo.
- **`choose`** é a ação de cada opção do menu dos minijogos, e volta ao primeiro nível; **`choose_level`** escolhe uma das opções contra a IA; **`options`** dá as opções de um minijogo, para o menu dos modos; **`against_ai`** monta a partida do escolhido com o nível escolhido. É a função que o ecrã do jogo chama no «Contra a IA» e na «Revanche», por isso a revanche joga no mesmo nível.
- Um minijogo sem nenhuma opção contra a IA é recusado ao criar: o menu dos modos ficava sem a primeira opção.

### `Debuggable`, `DebugRenderer` e `MinigameRenderers`: um desenho por minijogo

**Problema:** o ecrã do jogo tem um só objeto que desenha, mas cada minijogo se desenha de maneira diferente, e o F3 tem de ligar o debug de todos.

```python
class MinigameRenderers:
    """Draws each state with its own minigame's renderer, picked by the id the state carries
    (`MINIGAME`), so a match screen holds one renderer whatever the minigame. F3 switches the
    debug view of all of them at once: it stays on from one minigame to the next."""

    def draw(self, surface: pygame.Surface, previous: State[Any], current: State[Any], alpha: float) -> None:
        self._renderers[current.MINIGAME].draw(surface, previous, current, alpha)
```

- **Escolhe pelo id do estado:** cada estado diz de que minijogo é (`MINIGAME`, [`state.md`](core/state.md)), e o desenho certo é o desse id. Os ecrãs não mudam: continuam a ter um objeto com `draw`.
- **`debug`** é uma propriedade: lê-la dá o valor; mudá-la muda o de todos os desenhos ([bases: property](../../bases.md#da-classe-e-não-do-objeto-classvar-classmethod-property-self)). Assim o debug ligado no hóquei continua ligado na Pinta.
- **`Debuggable`** e **`DebugRenderer`** são `Protocol`: dizem o que um objeto tem de ter (um `debug`, e um `draw`), sem herança ([bases: Protocol](../../bases.md#protocol-contrato-sem-herança)). O `HockeyRenderer` e o `PaintRenderer` servem sem dizerem nada.

### `MinigameSounds`: os sons de cada minijogo

**Problema:** o ecrã da partida tem um só objeto de sons, mas cada minijogo soa à sua maneira.

```python
class MinigameSounds:
    """Plays each match with its own minigame's sounds, picked by the id the states carry
    (`MINIGAME`), as MinigameRenderers draws it, so a match screen holds one whatever the minigame.
    A minigame with none of its own (ADR 0062) plays only what sounds from the game events (ADR
    0056): the petanque, the goal (a round's points) and the end; the Pinta, only the end."""

    __slots__ = ("_sounds",)

    def __init__(self, sounds: Mapping[MinigameId, MatchSounds[Any]]) -> None:
        self._sounds: dict[MinigameId, MatchSounds[Any]] = dict(sounds)

    def start(self, first: State[Any]) -> None:
        sounds = self._sounds.get(first.MINIGAME)
        if sounds is not None:
            sounds.start(first)

    def hear(self, states: Sequence[State[Any]]) -> None:
        if not states:  # a frame that ran no tick
            return
        sounds = self._sounds.get(states[0].MINIGAME)
        if sounds is not None:
            sounds.hear(states)
```

- **É o `MinigameRenderers` dos sons.** Escolhe pelo id que cada estado traz, e os ecrãs continuam a ter um só objeto com `start` e `hear`, o contrato `MatchSounds` ([`match.md`](screens/match.md)).
- **Um minijogo sem sons próprios não está no dicionário.** O `get` devolve `None`, e não soa nada além do golo e do fim, que vêm dos eventos de jogo. O desenho usa `[...]`, que rebenta com um id que falta, porque todo o minijogo tem desenho. Só o hóquei tem sons próprios: os da Pinta e da petanca saíram na Simplificação (#150, ADR 0062), e as duas ficam com o golo e o fim, que vêm dos eventos. A Pinta não publica golos, por isso só soa no fim.
- **Um frame sem ticks** dá uma lista vazia, e não há estado de onde ler o id. Sai logo.
- O dicionário copia-se (`dict(sounds)`) para quem o deu não o mudar por fora.

### `match_in_room`, `hockey_in_room`, `paint_in_room` e `petanque_in_room`: montar a partida em rede

**Problema:** quando o lobby começa uma partida, cada PC tem de montar a sua ponta: o anfitrião corre o jogo, e o convidado só manda as teclas e desenha. Os testes precisam de montar a mesma coisa com um minijogo que acaba logo.

```python
def match_in_room[S: State[Any]](
    make_simulation: Callable[[], Simulation[S]], session: RoomSession, number: int, keyboard: Controller[S],
    make_codec: Callable[[], StateCodec[S]] | None = None,
) -> RoomMatch[S]:
    port = session.port
    if port is None:
        raise RuntimeError("no room: a match starts only in one")
    simulation = make_simulation()
    codec = None if make_codec is None else make_codec()
    if session.hosting:
        return HostMatch(simulation, keyboard, port, number, codec)
    return GuestMatch(keyboard, simulation.initial_state(), port, number, codec)


def hockey_in_room(session: RoomSession, number: int, keyboard: KeyboardController) -> RoomMatch[HockeyState]:
    """The M2 match: the hockey between two PCs, this one's keyboard on its side."""
    return match_in_room(HockeySimulation, session, number, keyboard)


def paint_in_room(session: RoomSession, number: int, keyboard: KeyboardController) -> RoomMatch[PaintState]:
    lobby = session.lobby
    if lobby is None or lobby.match_seed is None:
        raise RuntimeError("no match started: its seed comes in the lobby's Start")
    return match_in_room(partial(PaintSimulation, lobby.match_seed), session, number, keyboard, PaintCodec)


def petanque_in_room(session: RoomSession, number: int, keyboard: KeyboardController) -> RoomMatch[PetanqueState]:
    lobby = session.lobby
    if isinstance(lobby, HostLobby):
        simulation = partial(PetanqueSimulation, remote_seat=GUEST_SEAT, throws=lobby.throws)
        return match_in_room(simulation, session, number, keyboard)
    if isinstance(lobby, GuestLobby):
        return match_in_room(PetanqueSimulation, session, number, ThrowSender(keyboard, lobby.throw, GUEST_SEAT))
    raise RuntimeError("no room: a match starts only in one")
```

- **O anfitrião é a autoridade** (P8 Expanded p.30): é o único que corre o minijogo. O `HostMatch` recebe a simulação, o teclado deste PC (lugar 0), a porta UDP da sala e o número da partida, e o jogador do outro PC entra como mais um controlador ([`remote_match.md`](net/remote_match.md)).
- **O convidado não corre o minijogo.** O `GuestMatch` recebe o teclado, o estado do tick 0 e a porta. Até chegar o primeiro estado do anfitrião, desenha esse estado inicial, que é igual nos dois PCs. Por isso a simulação também se cria no convidado: só para dar o estado inicial.
- **A porta vem da sala**, já apontada ao outro PC pelo lobby ([`session.md`](net/session.md)). Sem sala não há porta, e criar uma partida assim é um erro de programação: o `RuntimeError` diz porquê.
- **O número da partida** vem do lobby. Vai à frente de cada datagrama, para os de uma partida anterior não entrarem nesta ([`match.md`](net/match.md)).
- **`make_codec`** faz o codec deste lado: o que escreve ou lê os estados nos datagramas ([`remote_state.md`](net/remote_state.md)). Sem ele, o estado vai inteiro, como no hóquei. Cada lado faz o seu, porque o da Pinta se lembra do que mandou ou leu.
- **`paint_in_room`** é a Pinta em rede (#32). A semente da arena vem do `Start` do lobby, que o anfitrião sorteou ([`lobby.md`](net/lobby.md)): os dois PCs montam a `PaintSimulation` com a mesma semente, e por isso o estado do tick 0, e a arena, são iguais nos dois. O `partial` faz uma função sem argumentos que cria a simulação com essa semente. Os estados vão pelo `PaintCodec`: só as casas que mudaram ([`codec.md`](minigames/paint/codec.md)).
- **`petanque_in_room`** é a petanca em rede (#39, ADR 0054). O estado vai inteiro por UDP, como no hóquei, e o lançamento do convidado vai por TCP. No anfitrião, a simulação recebe o lugar do convidado como remoto, e a caixa dos lançamentos do lobby (`lobby.throws`). No convidado, o teclado vai embrulhado num `ThrowSender`, que manda o lançamento pelo `lobby.throw` ([`room.md`](minigames/petanque/room.md)). O `isinstance` diz de que lado está este PC, e dá ao verificador de tipos o lobby certo. Sem desfazer em rede (ADR 0053).
- **O teclado é um `Controller`**, e não só o `KeyboardController`: o convidado da petanca dá o `ThrowSender`, que embrulha o teclado.
- **Duas funções, e não uma.** O `match_in_room` serve qualquer minijogo, e recebe a função que o cria (`make_simulation`). O `hockey_in_room` é a partida do M2, com o hóquei. Os testes usam o `match_in_room` com um hóquei que a esquerda ganha no primeiro tick, e montam assim exatamente o caminho do jogo (`tests/test_app.py`).
- `match_in_room[S: State[Any]]` é uma função genérica: o `S` é o tipo do estado do minijogo, e o verificador de tipos confirma que a simulação e a partida falam do mesmo estado ([bases: Genéricos](../../bases.md#genéricos)).
- O ecrã da partida em rede chama o `room_match` (a seguir) quando o lobby começa uma partida ([`room_match.md`](screens/room_match.md)). Tem a mesma forma que o ecrã espera: sala, número e teclado.

### `ROOM_MATCHES` e `room_match`: a partida do minijogo da sala

**Problema:** o ecrã da partida em rede é um só, mas a sala pode ser do hóquei, da Pinta ou da petanca.

```python
RoomFactory = Callable[[RoomSession, int, KeyboardController], RoomMatch[Any]]
ROOM_MATCHES: dict[MinigameId, RoomFactory] = {  # one per minigame: the mode menu offers a room for each
    MinigameId.HOCKEY: hockey_in_room,
    MinigameId.PAINT: paint_in_room,
    MinigameId.PETANQUE: petanque_in_room,
}


def room_match(session: RoomSession, number: int, keyboard: KeyboardController) -> RoomMatch[Any]:
    lobby = session.lobby
    if lobby is None or lobby.minigame is None:
        raise RuntimeError("no room: a match starts only in one")
    return ROOM_MATCHES[lobby.minigame](session, number, keyboard)
```

- **O minijogo vem do lobby:** o anfitrião escolheu-o no menu, e o convidado soube-o no `Welcome` ([`lobby.md`](net/lobby.md)). Assim, o convidado joga o que a sala joga, seja qual for o minijogo que ele tinha escolhido no seu menu.
- **`ROOM_MATCHES`** liga cada minijogo à sua montagem, como o `AGAINST_AI` faz contra a IA. Tem os três, porque o menu dos modos oferece uma sala a todos ([`app.md`](app.md), `build_flow`).

### `paint_codes`: o que cada código do menu faz

**Problema:** o menu principal reconhece os códigos, mas não deve saber o que eles fazem; e o que fazem (trocar as cores da Pinta) tem de chegar ao renderer da Pinta que o jogo usa.

```python
def paint_codes(renderer: PaintRenderer) -> dict[str, Callable[[], None]]:
    """The main menu's codes (#40): each is the name of a palette of the Pinta, and typing it makes
    `renderer` draw with that palette, on this PC only and for as long as the game is open. Against
    the AI or in a room, the same renderer draws the Pinta, so the palette holds for both."""
    return {code: partial(renderer.use_palette, palette) for code, palette in PALETTES.items()}
```

- **Os códigos são os nomes das paletas** do `PALETTES` da Pinta: `coral`, `cobre` e `ciano` ([`renderer.md`](minigames/paint/renderer.md)). Uma paleta nova no `PALETTES` é um código novo, sem mexer aqui nem no menu.
- **Cada valor é uma função sem argumentos**: `partial(renderer.use_palette, palette)` guarda o renderer e a paleta, e chamá-la troca a paleta. O menu só chama a função; não sabe de paletas nem de Pinta.
- **O mesmo renderer nos dois modos:** o `run` faz um só `PaintRenderer` e dá-o ao `MinigameRenderers`, que os ecrãs da partida contra a IA e em rede partilham. Por isso a paleta vale nos dois.
- **Só o desenho deste PC muda.** O estado e a rede ficam iguais, e o outro PC desenha com a sua paleta (ADR 0061).
- A matéria, o NDFA que reconhece os códigos, está em [`p05_fsm.md`](../../p05_fsm.md#os-códigos-do-menu-um-ndfa-simulado-com-um-conjunto-de-estados-pp1113).

## Matéria usada

| Tópico | Slides | No código |
|---|---|---|
| O DFA só se lembra do estado | P5 p.7 | o minijogo escolhido vive no `MinigameChoice`, fora de Q |
| Estado imutável lido por quem precisa | P4 p.24 (Game Loop), ADR 0008 | o `MinigameSounds` passa os estados de cada frame aos sons do minijogo, como o `MinigameRenderers` os passa ao desenho |
| Cliente e servidor: o anfitrião é a autoridade | P8 Expanded p.30 | `match_in_room`: o anfitrião monta o `HostMatch`, o convidado o `GuestMatch` |
| NDFA: o que fazer quando um código é reconhecido | P5 pp.11–13 | o `paint_codes`, entregue ao menu principal pelo `build_flow` |

Fora dos slides: a função genérica `match_in_room` (ADR 0032), o *decorator* escrito à mão `clearing_targets` (PEP 695 e PEP 612) e os `Protocol` `Debuggable` e `DebugRenderer`.

## O que dizer na defesa

- **Um sítio para o que muda:** "O que muda de minijogo para minijogo está quase todo no `matches.py`: as partidas contra a IA e em rede e o minijogo escolhido. Os renderers e os sons de cada um dá-os o `run`, da `app.py`. Os ecrãs recebem uma função que monta a partida e um objeto que desenha, e o desenho e os sons escolhem pelo id que cada estado traz (`MINIGAME`), sem `if` sobre o minijogo."
- **Fora do DFA:** "O minijogo e o nível escolhidos ficam no `MinigameChoice`, fora dos estados do fluxo: um DFA só se lembra do estado (P5 p.7), e com um estado por minijogo a tabela duplicava a cada minijogo novo."

## Perguntas que o docente pode fazer

1. **Como jogariam IA contra IA, ou dois jogadores?** Mudando os controladores na `hockey_against_ai`: `(HockeyAI(0), HockeyAI(1))` para IA contra IA. Em rede, o lugar do outro jogador é um controlador da rede, que o `HostMatch` monta ([`remote_match.md`](net/remote_match.md)). O minijogo não muda.
2. **Porque é que o convidado cria uma simulação, se não a corre?** Só para ter o estado do tick 0, que é igual nos dois PCs. O convidado desenha-o até chegar o primeiro estado do anfitrião, e assim o ecrã nunca fica vazio no início da partida.
3. **Porque não há um estado do fluxo para cada minijogo?** Porque o DFA só se lembra do estado em que está (P5 p.7), e o minijogo é uma escolha do jogador, não um passo do fluxo. Com um estado por minijogo, a tabela duplicava a cada minijogo novo. O escolhido fica no `MinigameChoice`, fora do DFA, e o menu dos modos e o ecrã do jogo leem-no.
4. **Como é que o mesmo ecrã do jogo desenha os três minijogos?** Recebe um `MinigameRenderers`, que olha para o id que cada estado traz (`MINIGAME`) e chama o desenho desse minijogo. O ecrã continua a só conhecer um objeto com `draw`.
5. **Como é que o convidado sabe que a sala é da Pinta?** Pelo lobby: o anfitrião escolheu a Pinta no menu, e o «Criar sala» guardou-a na sessão; o `Welcome` leva-a ao convidado. O `room_match` monta a partida do minijogo do lobby, e não do que o convidado tinha escolhido.
6. **E a arena da Pinta em rede?** A semente vem no `Start` do lobby, a mesma para os dois. Cada PC monta a simulação com ela, por isso o estado do tick 0 e a arena são iguais nos dois, antes de chegar o primeiro estado.
7. **Como é que o mesmo ecrã toca os sons de cada minijogo?** O ecrã tem um `MinigameSounds`, que escolhe pelo id do estado, como o desenho. Só o hóquei tem sons próprios, o `HockeySounds`; a Pinta e a petanca não estão no dicionário, e o `get` devolve `None`. O golo e o fim não estão em nenhum deles: vêm dos eventos de jogo, iguais nos três.
8. **Porque é que a Pinta e a petanca não têm sons próprios?** Tiveram, e saíram na Simplificação (#150, ADR 0062). Tocar um som quando o estado diz que algo aconteceu já se mostra no hóquei; repeti-lo em mais dois minijogos não acrescentava matéria e era mais código a defender.
9. **Porque é que os sons do minijogo chegam por parâmetro, e o áudio pelo locator?** O objeto dos sons só serve aos dois ecrãs da partida, que lhe dão os estados: passa-se a quem o usa, como o desenho. O áudio pede-se de muitos sítios longe uns dos outros (menus, eventos, IA, sons do minijogo), e é aí que o Service Locator compensa (P4 pp.36–37).
10. **Como é que um código escrito no menu chega à Pinta?** O `run` faz um só `PaintRenderer` e dá-o a dois sítios: ao `MinigameRenderers`, que desenha as partidas, e ao `paint_codes`, que faz uma função por código para o menu principal. Quando o menu chama uma, o mesmo renderer passa a usar a paleta nova (ADR 0061).
11. **Um código muda alguma coisa no outro PC?** Não. Só muda o renderer deste PC; o estado da Pinta, que vai pela rede, não tem cores, só o byte de quem pintou cada casa.
12. **Se eu quiser acrescentar um quarto minijogo, o que mudo aqui?** A partida contra a IA, no `AGAINST_AI`, e a partida em rede, no `ROOM_MATCHES`: o menu dos modos oferece as duas a todos os minijogos. O desenho entra no `MinigameRenderers` que o `run` da `app.py` monta, e os sons, se os tiver, no `MinigameSounds`. Os ecrãs não mudam: o desenho e os sons escolhem pelo id do estado.
