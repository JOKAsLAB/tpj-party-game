# `party/app.py`

**Em resumo:** é aqui que o jogo se monta e corre. Este ficheiro abre a janela e cria um objeto para cada ecrã. Depois, entrega cada tecla ao ecrã que está aberto, menos o F3 do modo de debug, que trata ele mesmo, e, a cada frame, manda esse ecrã avançar e desenhar-se. Os avisos da partida (um golo, o fim) chegam pela mesma fila das teclas e são entregues primeiro, a quem se inscreveu para os ouvir; o do fim muda de ecrã, e os dois pedem o seu som. Não sabe o que cada ecrã faz (isso está em [`screens.md`](screens.md)) nem para onde se vai a seguir (isso está na tabela de [`flow.md`](core/flow.md)).

## A ideia, sem código

Pensa no contrarregra de um teatro. Não representa nenhuma cena: monta o palco, abre o pano, passa as deixas ao ator que está em cena e fecha o pano no fim. Quem decide a cena seguinte é o guião, e quem a representa é o ator.

Aqui, o contrarregra é a `app.py`, o guião é a tabela do fluxo e os atores são os ecrãs. A janela, o relógio e o ecrã precisam de uma janela a sério, e cobre-os o smoke test (`python -m party --smoke 5`, ver [`__main__.md`](__main__.md)). A montagem dos ecrãs, a reação aos eventos e o passo de cada frame testam-se sem janela, com eventos feitos à mão ([`test_app.md`](../tests/test_app.md)).

## O código, bloco a bloco

### Constantes

**Problema:** a janela precisa de um título, de um tamanho e de um limite para os frames por segundo.

```python
WINDOW_TITLE: str = "Party game"
WINDOW_SIZE: tuple[int, int] = (int(ARENA_WIDTH), int(ARENA_HEIGHT))  # one world unit per pixel
MAX_FPS: int = 120  # cap on drawing without vsync; the simulation keeps its own tick rate
VSYNC_GUARD_FPS: int = 500  # with vsync, above common screens (up to 360 Hz): it only stops a driver that never waits
NO_FAST_RENDERER: str = "no fast renderer available"  # pygame's warning when SDL draws without a graphics card
IMAGES_NOT_LOADED: str = (
    "The game's pictures did not load, so it draws without them; python -m tools.make_images makes them again"
)
```

- A janela tem o tamanho da arena, com uma unidade do mundo por píxel. A arena da Pinta tem o mesmo tamanho (800 × 600), e um teste confirma-o. Se um dia a janela mudar de tamanho, a escala entra no desenho, e a física não muda.
- `MAX_FPS` limita o desenho quando não há vsync: sem ele, o loop desenhava milhares de frames por segundo e gastava um núcleo do processador para nada. A simulação corre a 60 ticks por segundo seja qual for este valor, por causa do acumulador.
- `VSYNC_GUARD_FPS` é o limite quando há vsync. Aí quem marca o ritmo é o ecrã; os 500 só travam um driver que aceita o vsync e não espera (o bloco seguinte).
- `NO_FAST_RENDERER` é o texto do aviso que o pygame dá quando o SDL desenha sem placa gráfica. Tem nome porque o `open_window` o procura.
- `IMAGES_NOT_LOADED` é o aviso que o `start_images` escreve no terminal quando as imagens não carregam: diz o que aconteceu e o comando que as refaz. Os parênteses só partem a linha; o texto é um só.

### `open_window`: a janela e o ritmo do desenho

**Problema:** um ecrã refresca a um ritmo fixo (60, 144, 240 vezes por segundo). Se o jogo acabar os frames fora desse ritmo, uns ficam no ecrã mais tempo do que outros, e o movimento sai aos solavancos.

```python
def open_window() -> tuple[pygame.Surface, int]:
    try:
        with warnings.catch_warnings():
            warnings.filterwarnings("error", message=NO_FAST_RENDERER)
            return pygame.display.set_mode(WINDOW_SIZE, vsync=1), VSYNC_GUARD_FPS
    except (pygame.error, Warning):
        return pygame.display.set_mode(WINDOW_SIZE), MAX_FPS
```

- O **vsync** (sincronização vertical) faz o `flip` esperar que o ecrã acabe um refresh antes de trocar a imagem. Pense-se num comboio que passa a horas certas: o jogo deixa de chegar à estação a horas quaisquer e passa a apanhar cada comboio, e cada frame fica no ecrã o mesmo tempo. Em geral, o vsync também evita o **tearing**: o ecrã ler meia imagem velha e meia nova. No nosso jogo, numa janela do Windows, esse não era o problema. Desde o Windows 8 o sistema compõe sempre as janelas ([DwmEnableComposition](https://learn.microsoft.com/en-us/windows/win32/api/dwmapi/nf-dwmapi-dwmenablecomposition)), e uma janela só faz tearing se o pedir com flags próprias do DXGI ([Variable refresh rate displays](https://learn.microsoft.com/en-us/windows/win32/direct3ddxgi/variable-refresh-rate-displays)). Não medimos tearing antes do vsync: o ganho medido é o ritmo dos frames. O vsync e o tearing não vêm nos slides; o que vem é o Double Buffer (P4 p.23), que o vsync completa do lado do ecrã, e o «limitar o ritmo dos frames» do game loop (P7 p.6).
- A função devolve dois valores, a janela e o limite do `Clock.tick` que vai com ela, num **tuplo** ([`bases.md`](../../bases.md)). O `run` desembrulha-os: `window, frame_cap = open_window()`.
- `pygame.display.set_mode(WINDOW_SIZE, vsync=1)` pede o vsync. A documentação do pygame-ce diz que o pedido pode falhar com `pygame.error` num PC sem aceleração gráfica, e que o resultado depende do driver.
- **O recurso**, no `except`: a janela abre sem vsync e com o limite de 120, como antes. Apanha duas coisas. Uma é o `pygame.error` de um PC que recusa o vsync. A outra é o aviso «no fast renderer available»: o SDL não tem placa gráfica para desenhar (é o caso do driver `dummy` dos testes) e aceita o vsync sem esperar por nada.
- `warnings.catch_warnings()` com `filterwarnings("error", message=...)` transforma **só esse aviso** numa exceção, e só dentro do `with`. Os outros avisos continuam avisos. Sem isto, o driver `dummy` dizia que o vsync estava ligado (`is_vsync()` dá `True`) e o loop ficava só com a guarda de 500, sem nada que esperasse pelo ecrã.
- **A guarda de 500:** o `Clock.tick(500)` só espera quando um frame durou menos de 2 ms. Com vsync, um frame dura um refresh inteiro: 4,17 ms a 240 Hz, 2,78 ms a 360 Hz. Por isso a guarda nunca espera num PC com vsync a funcionar, e as duas esperas não se cruzam. Há ecrãs de 500 Hz ou mais, raros: aí as duas esperas podem cruzar-se (ADR 0059). A documentação do pygame-ce avisa que, juntas, saltam frames, e a medição confirmou-o com o limite de 120 (ADR 0059).
- Medido com o [`measure_vsync`](../../tools/measure_vsync.md), num ecrã de 240 Hz, 9 corridas por modo: sem vsync, frames de 7,4 a 9,9 ms (percentis 1 a 99); com vsync, de 2,6 a 5,4 ms, a 240 FPS, com no máximo 0,6% dos frames a perder um refresh. O preço é o processador, de 4–9% para 22–27% de um núcleo.

### `hockey_against_ai`: montar a partida

**Problema:** o jogo, os testes e a medição têm de montar exatamente a mesma partida.

```python
def hockey_against_ai(keyboard: KeyboardController) -> GameLoop[HockeyState]:
    """The M1 match: this PC's keyboard plays the left paddle (seat 0), the AI the right (seat 1)."""
    return GameLoop(HockeySimulation(), (keyboard, HockeyAI(seat=1)), FixedStep())
```

- A partida do M1: o hóquei, o teclado deste PC no taco da esquerda e a IA no da direita. A ordem do tuplo é a ordem dos lugares, e o `seat=1` da IA tem de bater com a posição dela no tuplo.
- O teclado vem de fora porque quem o cria também lhe passa as teclas (o ecrã do jogo). O loop não sabe nada de teclas.
- Está numa função para o jogo, os testes ([`test_app.md`](../tests/test_app.md)) e a medição (`tools/measure_tick.py`) montarem exatamente a mesma partida. Antes, cada um repetia a linha do `GameLoop`.
- Com o fluxo, quem a chama é o ecrã do jogo, quando o jogador escolhe «Contra a IA» ou «Revanche». O ecrã recebe-a como a função que cria uma partida (bloco seguinte).
- Até aqui, os dois lugares eram ocupados por um `IdleController`, que nunca dava comandos. Saiu, porque já não o usava ninguém.

### `paint_against_ai`, `petanque_against_ai`, `AIOption`, `petanque_levels`, `AGAINST_AI`, `NETWORKED` e `clearing_targets`: os minijogos que há

**Problema:** o menu tem de saber que minijogos existem, como se monta a partida de cada um contra a IA (na petanca, em dois níveis), e quais já se jogam numa sala.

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
EASY_PLANNER: Callable[[], ThrowPlanner] = partial(MinimaxPlanner, EASY_DEPTH, inverse=NET_INVERSE)
MEDIUM_PLANNER: Callable[[], ThrowPlanner] = partial(MinimaxPlanner, MEDIUM_DEPTH, inverse=NET_INVERSE)
HARD_PLANNER: partial[MctsPlanner] = partial(MctsPlanner, inverse=NET_INVERSE)  # a partial: the debug view adds its targets


def petanque_levels(targets: MctsTargets | None = None) -> tuple[AIOption, ...]:
    """The petanque's levels in the mode menu, the easiest first. The hard AI writes its last search
    into `targets`, for the debug view."""
    hard: Callable[[], ThrowPlanner] = partial(HARD_PLANNER, targets=targets)
    return (
        AIOption(f"{AGAINST_AI_LABEL}: fácil", partial(petanque_against_ai, planner=EASY_PLANNER)),
        AIOption(f"{AGAINST_AI_LABEL}: médio", partial(petanque_against_ai, planner=MEDIUM_PLANNER)),
        AIOption(f"{AGAINST_AI_LABEL}: difícil", partial(petanque_against_ai, planner=hard)),
    )


# In the menu's order. Each minigame's first option is the one the smoke test plays (SMOKE_RUNS).
AGAINST_AI: dict[MinigameId, tuple[AIOption, ...]] = {
    MinigameId.HOCKEY: (AIOption(AGAINST_AI_LABEL, hockey_against_ai),),
    MinigameId.PAINT: (AIOption(AGAINST_AI_LABEL, paint_against_ai),),
    MinigameId.PETANQUE: petanque_levels(),
}
NETWORKED: frozenset[MinigameId] = frozenset({MinigameId.HOCKEY, MinigameId.PAINT, MinigameId.PETANQUE})


def clearing_targets[**P, M](targets: MctsTargets, make: Callable[P, M]) -> Callable[P, M]:
    """`make`, which first empties `targets`: every match starts with no search in the debug view,
    whatever its level or room, and a rematch shows none before the hard AI's first search."""
    def make_clear(*args: P.args, **kwargs: P.kwargs) -> M:
        targets.clear()
        return make(*args, **kwargs)
    return make_clear
```

- **`paint_against_ai`** é o par do `hockey_against_ai`: o teclado no lugar 0 e a IA da Pinta no lugar 1 ([`ai.md`](minigames/paint/ai.md)). A arena sai de uma semente sorteada com `random.randint`, de 1 a 2³²−1: nunca a 0, que é o chão sem blocos (#30; [`arena.md`](minigames/paint/arena.md)). Cada partida, e cada revanche, tem outra arena. O `paths` é onde a IA escreve o caminho que planeia (#31); sem ele, a IA guarda-o só para si.
- **`petanque_against_ai`** faz o mesmo para a petanca, com a IA que procura. O `planner` é uma função que cria o planeador do nível: o MINIMAX com 1 ou 2 lançamentos de profundidade ([`search.md`](minigames/petanque/search.md)) ou o MCTS ([`mcts.md`](minigames/petanque/mcts.md)). Contra a IA, o teclado pode desfazer o seu último lançamento com U (`undo_seat=0`, #38). Recebe-se a função, e não o planeador feito, porque cada partida, e cada revanche, precisa de um planeador novo, com a sua semente e a sua memória de quem começou a ronda. O lugar 0, o teclado, lança primeiro na 1.ª ronda (`FIRST_STARTER`).
- **`AIOption`** é uma opção do menu dos modos contra a IA: as palavras e a função que monta a partida. O hóquei e a Pinta têm uma; a petanca tem uma por nível (#35). Uma dataclass congelada não se muda depois de criada ([bases: Dataclasses](../../bases.md#dataclasses)).
- **`partial(petanque_against_ai, planner=…)`** faz uma função nova que só recebe o teclado, com o planeador já escolhido. Assim os três níveis têm a forma de um `MatchMaker`, como as outras partidas. `EASY_PLANNER`, `MEDIUM_PLANNER` e `HARD_PLANNER` são, da mesma maneira, funções que criam o planeador de cada nível. Os três apontam com a rede neuronal (`inverse=NET_INVERSE`, [`net.md`](minigames/petanque/net.md), #37): a procura escolhe onde pôr a bola, e a rede diz com que mira e força.
- **`petanque_levels`** monta os três níveis da petanca. O `targets` é um quadro onde o MCTS do difícil escreve a sua última procura: os alvos que experimentou e quantas vezes visitou cada um ([`mcts.md`](minigames/petanque/mcts.md), `MctsTargets`). O renderer da petanca lê o mesmo quadro e desenha-o com o F3 (#141, [`renderer.md`](minigames/petanque/renderer.md)). O `HARD_PLANNER` é um `partial`, e não um `Callable` qualquer, porque aqui se lhe junta mais um argumento, o `targets`. No `AGAINST_AI`, os níveis vêm sem quadro (`None`): a IA procura na mesma, só não escreve. O `run` troca as opções da petanca por outras com o quadro que o renderer lê, como já fazia com as da Pinta e o caminho da IA.
- **`clearing_targets`** embrulha uma função que monta partidas: antes de cada uma, limpa o quadro. Assim uma partida nova, ou uma revanche, não mostra no F3 a procura da partida anterior. É um *decorator* escrito à mão: devolve uma função nova, `make_clear`, que faz uma coisa antes e depois chama a original (fora dos slides). O `[**P, M]` diz ao verificador de tipos que a função nova recebe os mesmos argumentos (`P`) e devolve o mesmo (`M`) que a original, seja ela qual for (PEP 695 e PEP 612; fora dos slides).
- **`AGAINST_AI`** liga cada minijogo às suas opções. Um dicionário guarda a ordem de entrada, e é essa a ordem do menu: o hóquei primeiro, para os três Enter do smoke test continuarem a dar o hóquei; a petanca em terceiro. A primeira opção de cada minijogo é a que o smoke test joga, por isso o fácil vem antes do médio.
- **`NETWORKED`** são os minijogos que já se jogam numa sala: o hóquei, a Pinta (#32) e a petanca (#39). São os três. Um `frozenset` é um conjunto que não se muda.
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
- **`choose`** é a ação de cada opção do menu dos minijogos, e volta ao primeiro nível; **`choose_level`** escolhe uma das opções contra a IA; **`options`** dá as opções de um minijogo, para o menu dos modos; **`networked`** diz se o escolhido já se joga numa sala; **`against_ai`** monta a partida do escolhido com o nível escolhido. É a função que o ecrã do jogo chama no «Contra a IA» e na «Revanche», por isso a revanche joga no mesmo nível.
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

- **É o `MinigameRenderers` dos sons.** Escolhe pelo id que cada estado traz, e os ecrãs continuam a ter um só objeto com `start` e `hear`, o contrato `MatchSounds` ([`screens.md`](screens.md)).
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
- **Duas funções, e não uma.** O `match_in_room` serve qualquer minijogo, e recebe a função que o cria (`make_simulation`). O `hockey_in_room` é a partida do M2, com o hóquei. Os testes usam o `match_in_room` com um hóquei que a esquerda ganha no primeiro tick, e montam assim exatamente o caminho do jogo ([`test_app.md`](../tests/test_app.md)).
- `match_in_room[S: State[Any]]` é uma função genérica: o `S` é o tipo do estado do minijogo, e o verificador de tipos confirma que a simulação e a partida falam do mesmo estado ([bases: Genéricos](../../bases.md#genéricos)).
- O ecrã da partida em rede chama o `room_match` (a seguir) quando o lobby começa uma partida ([`screens.md`](screens.md)). Tem a mesma forma que o ecrã espera: sala, número e teclado.

### `ROOM_MATCHES` e `room_match`: a partida do minijogo da sala

**Problema:** o ecrã da partida em rede é um só, mas a sala pode ser do hóquei, da Pinta ou da petanca.

```python
RoomFactory = Callable[[RoomSession, int, KeyboardController], RoomMatch[Any]]
ROOM_MATCHES: dict[MinigameId, RoomFactory] = {  # every minigame in NETWORKED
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
- **`ROOM_MATCHES`** liga cada minijogo à sua montagem, como o `AGAINST_AI` faz contra a IA.

### `build_flow`: um objeto por ecrã

**Problema:** cada estado do DFA precisa do seu objeto, os ecrãs que mexem numa partida têm de partilhar a mesma, os de uma sala têm de partilhar a mesma sala, os das salas precisam de uma maneira de abrir a rede que os testes possam trocar, e o fim de uma partida, que chega como evento de jogo, tem de mudar o ecrã.

```python
def build_flow(
    playing: PlayingScreen[Any],
    room: RoomMatchScreen[Any],
    announce: Callable[[], RoomAnnouncer],
    find: Callable[[], RoomFinder],
    listen: Callable[[], Listener],
    session: RoomSession,
    events: GameEvents,
    choice: MinigameChoice,
    codes: Mapping[str, Callable[[], None]] | None = None,
) -> Flow[Screen]:
    """One object per state of the DFA (P5 pp.20-24). Each option of the minigame menu writes its
    minigame into `choice`, which the mode menu and `playing` read. `playing` is the match against
    the AI and `room` the match between two PCs, each with the screens over it. The mode menu has
    an option for each of the minigame's options against the AI (the petanque's levels), which
    writes it into `choice` too; rooms are offered
    only for a minigame already played over the network (NETWORKED). `announce`, `find` and
    `listen` open the network of the room screens, so the tests give them a network of their own.
    `session` is the room this PC is in, which the screens of a room share. "Contra a IA" stays
    first: it plays with no network. `events` carries the game events: the end of a match, which
    either match screen publishes, moves the flow (ADR 0033). `codes` are what each code typed on
    the main menu does (#40)."""
    def play_level(level: int) -> None:
        choice.choose_level(level)
        playing.new_match()

    against_ai = {  # made once, so the mode menu sees the same options on every visit
        minigame: tuple(
            MenuItem(option.label, FlowEvent.VS_AI, partial(play_level, level))
            for level, option in enumerate(choice.options(minigame))
        )
        for minigame in choice.minigames
    }
    # The room plays what was picked.
    host = MenuItem("Criar sala", FlowEvent.HOST, lambda: session.choose(choice.chosen))
    rooms = (host, MenuItem("Procurar sala", FlowEvent.FIND))

    def modes() -> tuple[MenuItem, ...]:
        options = against_ai[choice.chosen]
        return options + rooms if choice.networked else options

    flow: Flow[Screen] = Flow({
        ScreenId.MAIN_MENU: MainMenuScreen(codes),
        ScreenId.CHOOSE_MINIGAME: MenuScreen("ESCOLHE O MINIJOGO", tuple(
            MenuItem(MINIGAME_NAMES[minigame], FlowEvent.PICKED, partial(choice.choose, minigame))
            for minigame in choice.minigames
        )),
        ScreenId.CHOOSE_MODE: ChangingMenuScreen("ESCOLHE O MODO", modes),
        ScreenId.HOST_ROOM: HostRoomScreen(announce, listen, session),
        ScreenId.FIND_ROOM: FindRoomScreen(find, session),
        ScreenId.JOINING: JoiningScreen(session),
        ScreenId.LOBBY: LobbyScreen(session, room),
        ScreenId.PLAYING: playing,
        ScreenId.PAUSED: PauseScreen(playing),
        ScreenId.MATCH_OVER: MatchOverScreen(playing, playing.new_match),
        ScreenId.ROOM_MATCH: room,
        ScreenId.ROOM_MENU: RoomMenuScreen(room, session),
        ScreenId.ROOM_MATCH_OVER: RoomMatchOverScreen(room, session),
        ScreenId.EXIT: Screen(),  # terminal: nothing to do, and the window closes
    })

    def end_match(_event: pygame.event.Event) -> None:
        """Handler of MATCH_OVER (Observer, P4 p.14): the end becomes the flow's input symbol
        MATCH_ENDED (P5 p.23), whatever screen is on. The table says where it leads; a screen
        without that pair stays, as the DFA is complete (P5 p.8)."""
        flow.fire(FlowEvent.MATCH_ENDED)

    events.subscribe(MATCH_OVER, end_match)  # for the flow's whole life, which is the game's
    return flow
```

- É a lista dos objetos de estado da P5 pp.20–24: um por cada `ScreenId`. O `Flow` confirma que não falta nenhum ([`flow.md`](core/flow.md)).
- **O menu dos minijogos** tem uma opção por minijogo da `choice`, pela ordem dela, com o nome do `MINIGAME_NAMES`, o mesmo que as salas mostram. A ação de cada opção é `partial(choice.choose, minigame)`: o `partial` (do módulo `functools`) faz uma função nova, sem argumentos, que chama o `choose` com aquele minijogo. A Petanca entra quando existir, para nenhuma opção ser um beco sem saída (ADR 0024).
- **O menu dos modos muda com o minijogo** (`ChangingMenuScreen`, [`screens.md`](screens.md)). O hóquei tem as três opções: «Contra a IA» em primeiro, que se joga sem rede, e os três Enter do smoke test continuam a levar a uma partida; «Criar sala» e «Procurar sala» levam aos ecrãs das salas da #18. As salas só aparecem nos minijogos do `NETWORKED`, que hoje são os três: a Pinta entrou com a #32 e a petanca com a #39 (até lá, uma sala abria um jogo que ainda não sabia ir pela rede, ADR 0039). A petanca tem «Contra a IA: fácil», «médio» (#35) e «difícil» (#36). A função `modes`, dentro do `build_flow`, dá as opções do minijogo escolhido; o menu pergunta-lhe em cada visita.
- **Uma opção por nível.** A ação de cada opção contra a IA é `partial(play_level, level)`: escreve o nível na `choice` e começa a partida. As opções fazem-se uma vez, ao montar o fluxo, e guardam-se por minijogo. O `ChangingMenuScreen` só refaz o painel quando as opções mudam, e compara-as com `==`. Um `partial` novo nunca é igual a outro, por isso, se as opções se fizessem em cada visita, o painel refazia-se sempre.
- **Os quatro ecrãs de uma sala:** o anfitrião espera na sua sala (`HOST_ROOM`) até um convidado se ligar e dizer quem é, e passa ao lobby. O convidado escolhe uma sala da lista (`FIND_ROOM`), espera pela ligação (`JOINING`) e passa ao lobby (`LOBBY`) (ADR 0030).
- **Os três ecrãs da partida em rede** (ADR 0032): a partida (`ROOM_MATCH`), o menu por cima dela (`ROOM_MENU`) e o fim (`ROOM_MATCH_OVER`). O lobby recebe o ecrã da partida (`room`), porque é ele que cria a partida quando o lobby a começa. O menu e o fim desenham-no por baixo e chamam o `update` dele, e assim a partida continua com o menu aberto. Os dois recebem a sala, porque «Sair da sala» e a revanche falam com ela.
- **Os ecrãs das salas recebem uma função que abre a rede**, e não a rede aberta. O `announce`, o `find` e o `listen` vêm de fora, como o `playing`: o `run` dá-lhe as que abrem sockets verdadeiros, e os testes dão as que abrem um socket de mentira ([`test_app.md`](../tests/test_app.md)). `Callable[[], RoomAnnouncer]` é o tipo de uma função sem argumentos que devolve um `RoomAnnouncer` ([bases: Funções](../../bases.md#funções)). O `listen` abre a porta TCP onde o anfitrião espera a ligação do convidado ([`link.md`](net/link.md)).
- **A sala é um só objeto** (`session`), partilhado pelos quatro ecrãs: o anfitrião aceita a ligação na sua sala e o lobby continua com ela; o convidado começa a ligar-se na lista, e o ecrã de espera e o lobby leem a mesma ligação. É a mesma ideia do `playing`, que os ecrãs da partida partilham. Sem esse objeto, a ligação teria de passar de ecrã em ecrã ou viver numa global ([`session.md`](net/session.md)).
- **O ecrã do jogo é um só objeto** (`playing`), partilhado: a pausa e o fim desenham-no por baixo, e a opção «Contra a IA» e a «Revanche» recebem o `new_match` dele como ação. É assim que a partida criada por uma opção é a mesma que o jogo corre e a pausa mostra. O `room` faz o mesmo papel em rede.
- O `playing` e o `room` vêm de fora para o `run` e os testes os criarem como precisam. Os testes trocam-lhes a pergunta das teclas premidas por um conjunto deles, e ao `room` a função que cria a partida.
- O EXIT é um `Screen` tal como está, que não faz nada.
- **O handler do fim (#15, ADR 0033).** Os dois ecrãs da partida publicam o `MATCH_OVER` quando alguém ganha ([`screens.md`](screens.md)). O `end_match` ouve-o e transforma-o no símbolo `MATCH_ENDED` do DFA. Um evento de jogo vira assim uma entrada da máquina de estados, como uma tecla vira um `BACK`.
- **A tabela decide para onde vai.** O handler não pergunta que ecrã está aberto. Da partida contra a IA, a tabela leva ao fim; da partida em rede e do menu por cima dela, ao fim em rede. Num ecrã sem par para o `MATCH_ENDED`, o fluxo fica onde está, porque o DFA é completo: «sem regra, fica» (P5 p.8; [`flow.md`](core/flow.md)).
- **Uma função dentro de outra.** O `end_match` é definido dentro do `build_flow` e usa a variável `flow` de lá. O Python guarda essa ligação, e a função continua a ver o `flow` depois de o `build_flow` acabar (chama-se *closure*). Assim, o handler é a forma funcional do Observer da P4 p.14: uma função inscrita, sem classe nenhuma.
- **Inscreve-se uma vez e nunca sai.** O fluxo dura o jogo todo, por isso o handler também. A regra da P7 p.25 (inscrever ao ativar, tirar ao desativar) cumpre-se: o fluxo está ativo do arranque ao fecho. Os ecrãs, que entram e saem, tiram os seus handlers no `exit`.
- **Porque não fica num ecrã.** O handler muda de ecrã, e nenhum ecrã deve escolher o seguinte: isso é da tabela (ADR 0024). Quem tem o fluxo é a `app.py`, por isso o handler vive aqui.
- **Os códigos do menu principal** (#40) chegam pelo último parâmetro, `codes`, e vão direitos ao `MainMenuScreen` ([`screens.md`](screens.md)). Têm `None` por omissão, para os testes que não falam de códigos montarem o fluxo como antes. O `run` dá-lhe o `paint_codes`, abaixo.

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

### `play_goal`, `play_match_over` e `subscribe_sounds`: os sons do golo e do fim

**Problema:** o golo e o fim da partida têm som. Quem os ouve tem de pedir o som sem saber quem o faz: no jogo, o `MixerAudio`; nos testes, o silêncio ou um provider que anota.

```python
def play_goal(_event: pygame.event.Event) -> None:
    """Handler of GOAL_SCORED (Observer, P4 p.14): asks the Service Locator for the audio as it
    plays (P4 pp.36-37), so it never knows which provider makes the sound, and a provider swapped
    mid-game is heard from the next sound on (ADR 0034)."""
    services.get_audio().play(Sound.GOAL)


def play_match_over(_event: pygame.event.Event) -> None:
    """Handler of MATCH_OVER, as `play_goal`."""
    services.get_audio().play(Sound.MATCH_OVER)


def subscribe_sounds(events: GameEvents) -> None:
    """The sounds of the game events: the goal and the end of a match, on this PC, whatever screen
    is on, against the AI or in a room, where both PCs publish them (ADR 0033). The handlers are
    the module's, the same objects on every call, so subscribing twice raises (P7 p.25)."""
    events.subscribe(GOAL_SCORED, play_goal)  # for the game's whole life, as the flow's handler
    events.subscribe(MATCH_OVER, play_match_over)
```

- **Dois handlers, como o `end_match`:** funções inscritas no `GameEvents`, uma para o golo e outra para o fim (Observer, na forma funcional da P4 p.14).
- **Ficam ao nível do módulo, e não dentro do `subscribe_sounds`.** Uma função definida lá dentro seria um objeto novo a cada chamada, e um segundo `subscribe_sounds` inscrevia outra cópia sem erro: cada som tocava duas vezes. Ao nível do módulo, são sempre os mesmos objetos, e a guarda do `GameEvents.subscribe` (P7 p.25) recusa a segunda inscrição. O `end_match` fica dentro do `build_flow` porque precisa do `flow` de lá; estes não precisam de nada. O evento traz quem marcou e o marcador, mas o som não precisa disso, e por isso o parâmetro chama-se `_event`: o `_` diz que não se usa.
- **Pedem o áudio ao Service Locator** (P4 pp.36–37): `services.get_audio()` devolve o provider que estiver no locator, e o `play` toca o som pelo nome ([`services.md`](core/services.md)). O handler só conhece a interface `Audio` e o nome do som.
- **Pedem o provider a cada som, e não uma vez, ao inscrever.** Se o guardassem ao inscrever, um provider dado depois (o som verdadeiro, ou uma opção para o desligar) nunca chegava a eles. O teste `test_the_provider_is_asked_for_as_each_sound_plays` confirma-o: com o provider guardado ao inscrever, falha.
- **No jogo ouve-se o `MixerAudio`**, que o `run` dá ao locator no arranque (bloco seguinte). Estes handlers foram escritos com o nulo por trás e não mudaram quando o som verdadeiro entrou (#41): é o que o Service Locator promete (ADR 0034).
- **Em qualquer ecrã e nos dois modos.** O golo e o fim publicam-se contra a IA e em rede, nos dois PCs (ADR 0033), e estes handlers não dependem do ecrã aberto. Ao contrário do HUD, que só ouve com a partida no ecrã, o som de um golo com o menu da sala aberto ouve-se.
- **Inscrevem-se uma vez e nunca saem**, como o `end_match`: o jogo toca sons do arranque ao fecho.
- **Porque não ficam no `build_flow`.** O `build_flow` monta o DFA, e o som não muda de ecrã. Com uma função à parte, cada uma faz uma coisa, e os testes do som não precisam de montar os ecrãs.

### `start_audio`: o som verdadeiro, ou o silêncio

**Problema:** o jogo tem de arrancar com o som verdadeiro quando o PC o tem, e jogar em silêncio quando não o tem ou quando falta um ficheiro de som, em vez de rebentar.

```python
def start_audio(directory: Path = SOUNDS_DIR) -> Audio | None:
    """The real audio service, after pygame.init; None, which leaves the null service, when this PC
    has no mixer to give or a sound file is missing or broken: the game then runs silent instead
    of stopping (ADR 0055). A file that failed gets a warning in the terminal, with how to make the
    sounds again; a PC with no mixer, none."""
    if pygame.mixer.get_init() is None:
        return None
    try:
        return MixerAudio(directory)
    except (FileNotFoundError, pygame.error) as error:
        print(f"{SOUNDS_NOT_LOADED} ({error})", file=sys.stderr)
        return None
```

- **Cria o provider verdadeiro**, que lê os doze WAV de `party/assets/sounds/` ([`mixer_audio.md`](core/mixer_audio.md)). Leva menos de 1 ms; quando o jogo sintetizava os sons no arranque, levava cerca de 45 ms (PR #161).
- **Num PC sem placa de som**, o mixer não abriu, e o `get_init()` dá `None`. O `start_audio` devolve `None` sem aviso, porque não há nada a corrigir: o `provide_audio(None)` deixa o `NullAudio`, e o jogo joga igual, calado.
- **Com um ficheiro em falta ou estragado**, o `MixerAudio` levanta `FileNotFoundError` ou `pygame.error`. Aqui há algo a corrigir, por isso escreve um aviso no terminal (`SOUNDS_NOT_LOADED`), com o erro e o comando que refaz os sons (`python -m tools.make_sounds`). É a mesma forma do `start_images`, logo abaixo. O `print(..., file=sys.stderr)` escreve no canal de erros, e não no da saída normal.
- **Só apanha esses dois erros.** Um erro de outro tipo é um bug nosso, e deve rebentar à vista, não ficar escondido num silêncio.
- **O custo do nulo é o silêncio sem aviso** (Nystrom, capítulo «Service Locator»). Por isso, há testes para os três caminhos (com mixer e ficheiros, sem mixer, com um ficheiro em falta) e um que corre o `run` até à janela, para provar que o locator já tem o `MixerAudio` e que o `finally` repõe o nulo.

### `start_images`: as imagens, ou o desenho por código

**Problema:** se um PNG faltar ou estiver estragado, o jogo não deve fechar ao arrancar. Desenhava-se tudo por código antes das imagens, e esse desenho continua lá.

```python
def start_images(directory: Path = IMAGES_DIR) -> Images | None:
    """The real images service, after the window opens; None, which leaves the null service, when a
    picture is missing or broken: the game then draws by code, as it did before the images, instead
    of stopping (ADR 0060). All or none, so no screen shows half its pictures. The warning goes to
    the terminal, with what failed and how to make the pictures again."""
    try:
        return load_images(directory)
    except (FileNotFoundError, pygame.error) as error:
        print(f"{IMAGES_NOT_LOADED} ({error})", file=sys.stderr)
        return None
```

- **É o par do `start_audio`.** Tenta criar o provider verdadeiro, o `LoadedImages`, com o `load_images` ([`images.md`](core/images.md)). Se não der, devolve `None`, e o `provide_images(None)` deixa o serviço nulo. Com o nulo, cada desenho pergunta pela imagem, recebe `None` e desenha a forma por código, como antes da #49 ([`services.md`](core/services.md)).
- **Apanha dois erros.** O `FileNotFoundError` vem de um PNG que falta; o `pygame.error`, de um ficheiro que existe mas não é um PNG que o pygame leia. Um erro de outro tipo é um bug nosso e rebenta à vista, como no `start_audio`.
- **Tudo ou nada.** O `load_images` lê as quatro imagens antes de criar o serviço. Se a terceira falhar, não há serviço com duas: o jogo fica todo com o desenho por código. Assim nenhum ecrã mostra metade das imagens e metade das formas.
- **Avisa, ao contrário do som.** Um PC sem placa de som é normal, e o silêncio explica-se sozinho. Um PNG em falta é um problema da cópia do jogo, que o jogador pode resolver: o aviso vai para o `stderr` (a saída de erros do terminal), com o erro do pygame, que diz que ficheiro foi, e o comando que refaz as imagens. O custo do nulo sem aviso (Nystrom, capítulo «Service Locator») fica assim coberto.
- **O `directory` tem valor por defeito**, a pasta do jogo. Os testes dão-lhe uma cópia das imagens numa pasta temporária, apagam ou estragam um ficheiro, e veem o `None` e o aviso. As imagens do jogo não se tocam (`StartImagesTest`, [`test_app.md`](../tests/test_app.md)).

### `switch_debug`: o F3

**Problema:** o F3 liga e desliga o modo de debug em qualquer ecrã, também na pausa, e não pode chegar aos ecrãs nem virar comando.

```python
def switch_debug(event: pygame.event.Event, renderer: Debuggable) -> bool:
    """F3 is the game's, not a screen's: going down, it switches the debug drawing on this PC only,
    on any screen, the pause too. Neither its press nor its release reaches the flow, so it is
    never a symbol of it nor a command (ADR 0016, ADR 0024). Returns True when it took the event."""
    if event.type not in (pygame.KEYDOWN, pygame.KEYUP) or event.key != DEBUG_KEY:
        return False
    if event.type == pygame.KEYDOWN:
        renderer.debug = not renderer.debug
    return True
```

- O F3 (`DEBUG_KEY`, que vem de `keyboard.py`) liga e desliga o modo de debug do desenho: no hóquei, as hitboxes, o hull e as partes do L, as normais das arestas e a velocidade do disco ([`debug.md`](minigames/hockey/debug.md)); na Pinta, a grelha das casas e o alvo dos dois jogadores ([`renderer.md`](minigames/paint/renderer.md)). O `not` troca `True` por `False` e vice-versa. Recebe qualquer coisa com um `debug` (`Debuggable`): no jogo, os `MinigameRenderers`, que o passam aos dois desenhos.
- **Não é de nenhum ecrã.** Faz o mesmo no menu, no jogo e na pausa, com o jogo parado. Por isso fica fora do fluxo: se fosse um símbolo do DFA, cada estado precisava de uma regra para ele, e nenhuma mudava de ecrã (ADR 0024).
- **A primeira linha deixa passar o que não é dele:** um evento que não seja uma tecla a descer ou a subir, ou uma tecla que não seja o F3, devolve `False`. O `or` para no primeiro lado verdadeiro, por isso o `event.key` só se lê nos eventos de tecla, os únicos que o têm.
- **Fica com o F3 a descer e a subir.** Só a descida troca o debug. A subida também devolve `True`, para nunca chegar ao ecrã aberto, e assim o F3 nunca chega ao fluxo, sem exceções.
- **Devolve se ficou com o evento.** O `run` só passa o evento ao `handle_event` quando o `switch_debug` devolve `False` (bloco do ciclo).
- **Nunca vira comando.** Não passa pelo teclado, por isso não entra na intenção nem vai pela rede: o debug é só deste PC (ADR 0016). O `KeyBindings` recusa o F3, como recusa o Esc, e nenhuma ação o pode usar ([`keyboard.md`](core/keyboard.md)).
- Está numa função à parte do `handle_event` para este receber só o fluxo, sem precisar do desenho, e para se testar sem janela ([`test_app.md`](../tests/test_app.md)).

### `handle_event`: a reação a um evento

**Problema:** cada evento da janela tem de chegar ao fluxo como um símbolo ou ao ecrã aberto como uma tecla.

```python
def handle_event(event: pygame.event.Event, flow: Flow[Screen]) -> None:
    """Hand one window event to the flow. Closing the window and losing focus are input symbols of
    their own; a key goes to the screen that is on, which says what it means there (State, P4
    pp.20-22)."""
    if event.type == pygame.QUIT:
        flow.fire(FlowEvent.QUIT)
    elif event.type == pygame.WINDOWFOCUSLOST:
        flow.fire(FlowEvent.FOCUS_LOST)
    elif event.type == pygame.KEYDOWN:
        meaning = flow.screen.key_down(event.key)
        if meaning is not None:
            flow.fire(meaning)
    elif event.type == pygame.KEYUP:
        flow.screen.key_up(event.key)
```

- **Fechar a janela** é o símbolo `QUIT`, que leva à saída de qualquer ecrã.
- **Perder o foco** (alt-tab, clicar noutra janela) é o símbolo `FOCUS_LOST`. Só o jogo tem regra para ele: abre a pausa. Nos menus, não faz nada (a regra «sem regra, fica» da P5 p.8). O `exit` do jogo para o relógio e o teclado larga tudo (ADR 0009), e por isso a `app.py` já não mexe no loop nem no teclado.
- **Voltar à janela** (`WINDOWFOCUSGAINED`) já não faz nada: a pausa fica aberta até o jogador escolher Continuar (ADR 0024). Antes, o jogo retomava sozinho.
- **Uma tecla a descer** vai para o ecrã aberto, que diz o que ela quer dizer ali. Se disser alguma coisa, o símbolo vai para o fluxo. É o padrão State: a `app.py` não pergunta que ecrã está aberto.
- **Uma tecla a subir** vai para o ecrã aberto e nunca muda de ecrã. Só o jogo faz alguma coisa com ela: passa-a ao teclado.
- O F3 nunca chega aqui: o `switch_debug` fica com ele antes (bloco anterior).
- A `app.py` continua a ser o único sítio que conhece os tipos de evento do pygame. Está numa função à parte para se testar sem janela: os testes criam os eventos com `pygame.event.Event(...)`.

### `deliver_events`: o início de cada frame

**Problema:** no início de cada frame, cada evento tirado da fila do pygame tem de ir para o sítio certo, pela ordem da fila: os de jogo para quem os ouve, o F3 para o debug, o resto para o fluxo. E os testes têm de passar pelo mesmo código do `run`, para um erro aqui não passar despercebido.

```python
def deliver_events(
    pending: Iterable[pygame.event.Event], events: GameEvents, flow: Flow[Screen], renderer: Debuggable
) -> None:
    """The start of a frame (P7 p.13): the events taken from pygame's queue, in its order. A game
    event goes to its handlers, F3 to the debug drawing, and the rest to the flow. pygame reads the
    keys and the focus from the system when the loop takes the queue, so the game events the last
    frame published come out before them; one that came out after them still lands (ADR 0033)."""
    for event in pending:
        if not events.dispatch(event) and not switch_debug(event, renderer):
            handle_event(event, flow)
```

- `pending` são os eventos que o `run` tirou da fila com o `pygame.event.get()`. `Iterable` quer dizer «qualquer coisa que se percorre com um `for`»: no jogo, a lista do pygame; nos testes, a de uma fila de mentira ([bases: Funções](../../bases.md#funções)).
- **Cada evento passa primeiro pelo `events.dispatch`.** Se for um evento de jogo (um golo ou o fim), vai para os handlers inscritos, e o `dispatch` devolve `True`: o evento fica por ali ([`events.md`](core/events.md)). Se não for, devolve `False` e o evento segue.
- **Depois, pelo `switch_debug`.** Se for o F3, fica lá. Os outros seguem para o `handle_event`, que os dá ao fluxo. O `and` para no primeiro lado falso, por isso um evento de jogo nunca chega ao `switch_debug` nem ao `handle_event`.
- **A fila esvazia-se uma vez, no início do frame (P7 p.13).** É a política que o slide recomenda: todos os eventos que se juntaram desde o frame anterior tratam-se aqui, antes do `update`. Os golos e o fim publicados no `update` do frame anterior ouvem-se agora, e o ecrã de fim abre antes de o frame trabalhar.
- **O fim sai antes das teclas do frame seguinte.** O pygame lê as teclas e o foco do sistema quando o ciclo chama o `event.get()`. O fim foi publicado no frame anterior, por isso já lá estava e sai primeiro. É a resposta à pergunta da P7 p.15 sobre a ordem dentro de um frame: um Esc carregado nesse instante chega ao ecrã de fim.
- **E se um evento do sistema passar à frente?** O SDL mete alguns eventos na fila noutras alturas. Se o foco saísse antes do fim, abria a pausa, e o fim chegava com ela aberta. A tabela do fluxo tem o par (`PAUSED`, `MATCH_ENDED`) → `MATCH_OVER` para esse caso ([`flow.md`](core/flow.md), ADR 0033).
- **Está numa função à parte para se testar.** Antes, este `for` estava escrito dentro do `run`, e os testes tinham uma cópia dele. Se alguém tirasse o `dispatch` do `run`, os testes passavam e o jogo perdia o ecrã de fim. Agora o `run` e os testes chamam a mesma função, e um teste corre-a com a fila verdadeira do pygame, sem janela ([`test_app.md`](../tests/test_app.md)).

### `update_screen`: o passo de cada frame

**Problema:** em cada frame, o ecrã aberto trabalha com o tempo que passou e, se disser que aconteceu alguma coisa, o fluxo muda de ecrã. Este passo tem de ser o mesmo no jogo e nos testes.

```python
def update_screen(flow: Flow[Screen], frame_ns: int) -> None:
    """One frame of real time for the screen that is on, after the frame's events, as in the tick
    of P5 p.23: the transitions first, then the screen they left on works. What that screen says
    happened (the room ended, for one) moves the flow too."""
    meaning = flow.screen.update(frame_ns)
    if meaning is not None:
        flow.fire(meaning)
```

- **O update é do ecrã aberto.** No jogo, avança a partida com o tempo do frame e corre os ticks que esse tempo vale (0, 1 ou mais). Na pausa e nos menus, a partida não anda. O fim só conta o tempo, para ignorar as teclas durante meio segundo.
- Se o ecrã disser que aconteceu alguma coisa (em rede, que a sala acabou ou que começou a revanche), o símbolo vai para o fluxo, como o de uma tecla no `handle_event`.
- Segue a ordem do tick da P5 p.23: primeiro os eventos escolhem as transições, e depois o ecrã que ficou aberto trabalha. Até à #15, o `MATCH_ENDED` saía daqui, depois do `update`. Agora o fim é um evento de jogo: é publicado no `update` e entregue no início do frame seguinte, com os outros eventos (P7 p.13). Assim, a ordem da P5 p.23 vale também para ele.
- Está numa função à parte pela mesma razão do `handle_event`. Os testes correm frames com ela, sem janela, e passam pelo mesmo código do `run`: um deles joga uma partida até ao fim e pede a revanche ([`test_app.md`](../tests/test_app.md)).

### `run`: abrir e preparar

**Problema:** antes do primeiro frame, é preciso a sala (ainda vazia), a janela, os ecrãs e, no smoke test, as teclas que levam o jogo até uma partida.

```python
def run(max_seconds: float | None = None, keys: Sequence[int] = (), tap_to_charge: bool = False) -> int:
    """Open the window on the main menu and run until the flow reaches EXIT or `max_seconds` pass.
    `keys` are pressed and released, in order, before the first frame: the smoke test goes into a
    match with them. `tap_to_charge` makes the charge key work by two taps instead of being held
    (#80). Returns the last tick of the match being played, 0 if none was started."""
    # The first match number is drawn, so a game opened again does not repeat the last one's (ADR 0029).
    numbers = MatchNumbers(random.randrange(MATCH_NUMBERS))
    session = RoomSession(MinigameId.HOCKEY, numbers, open_port, connect)
    ask_for_mixer()
    pygame.init()
    try:
        services.provide_audio(start_audio())
        window, frame_cap = open_window()
        services.provide_images(start_images())  # after the window: convert needs its pixel format
        pygame.display.set_caption(WINDOW_TITLE)
        clock = pygame.time.Clock()
        # F3 switches their debug drawing, whatever screen is on
        paths = AIPaths()  # the Pinta AI's plan, which its renderer draws in debug
        paint_renderer = PaintRenderer(paths)
        targets = MctsTargets()  # the petanque's hard AI's last search, which its renderer draws in debug
        renderer = MinigameRenderers({
            MinigameId.HOCKEY: HockeyRenderer(), MinigameId.PAINT: paint_renderer,
            MinigameId.PETANQUE: PetanqueRenderer(targets=targets),
        })
        keyboard = KeyboardController(tap_to_charge=tap_to_charge)  # this PC's, for whichever match is on
        events = GameEvents()  # posts to pygame's queue, which the loop below empties every frame
        paint = (AIOption(AGAINST_AI_LABEL, partial(paint_against_ai, paths=paths)),)  # its path in F3
        choice = MinigameChoice(
            AGAINST_AI | {MinigameId.PAINT: paint, MinigameId.PETANQUE: petanque_levels(targets)}, NETWORKED
        )
        sounds = MinigameSounds({MinigameId.HOCKEY: HockeySounds()})
        playing: PlayingScreen[Any] = PlayingScreen(
            keyboard, clearing_targets(targets, choice.against_ai), renderer, Hud(), events, sounds=sounds
        )
        room: RoomMatchScreen[Any] = RoomMatchScreen(
            session, keyboard, clearing_targets(targets, room_match), renderer, events, sounds=sounds,
            debug_on=lambda: renderer.debug,  # F3 shows the guest's playout counters too
        )
        flow = build_flow(
            playing, room, lambda: open_announcer(choice.chosen), open_finder, open_listener, session, events,
            choice, paint_codes(paint_renderer),
        )
        subscribe_sounds(events)
        for key in keys:
            pygame.event.post(pygame.event.Event(pygame.KEYDOWN, key=key))
            pygame.event.post(pygame.event.Event(pygame.KEYUP, key=key))
        max_ns = None if max_seconds is None else int(max_seconds * NANOSECONDS_PER_SECOND)
        started = last = time.perf_counter_ns()
```

- **Os números das partidas:** cada partida em rede leva um número, que vai à frente de cada datagrama dela, para um datagrama atrasado da partida anterior não entrar na nova ([`match.md`](net/match.md)). O `MatchNumbers` dá o número seguinte a cada partida, e o primeiro sai ao calhas, com o `random.randrange`, entre 0 e 255. Se começasse sempre no 0, um jogo fechado e aberto outra vez repetia os números do anterior, e um datagrama atrasado dele podia passar (ADR 0029; [`lobby.md`](net/lobby.md)).
- **A sala:** o `RoomSession` nasce vazio, antes da janela, e dura o jogo todo. Recebe o minijogo, os números e duas funções que abrem a rede: o `open_port` abre a porta UDP da sala ([`datagrams.md`](net/datagrams.md)) e o `connect` liga o convidado ao anfitrião por TCP ([`link.md`](net/link.md)). Nenhuma delas corre aqui: correm quando o jogador cria uma sala ou escolhe uma ([`session.md`](net/session.md)). Não precisa do pygame, por isso fica antes do `pygame.init()`.
- O `try … finally` garante o `pygame.quit()` mesmo que alguma coisa rebente a meio: a janela fecha sempre ([bases: Erros](../../bases.md#erros-raise-try-e-with)). Também garante a saída da sala (bloco seguinte).
- **O caminho da IA da Pinta** (#31): um `AIPaths` criado aqui vai para o desenho da Pinta e, pelo `partial`, para cada partida da Pinta contra a IA. O `|` junta dois dicionários: o `AGAINST_AI` com a Pinta trocada pela versão que leva o `paths`. Assim, o F3 desenha o caminho que a IA da partida aberta planeia, sem nenhum objeto global ([`ai.md`](minigames/paint/ai.md)).
- **A procura do MCTS da petanca** (#141) segue o mesmo caminho: um `MctsTargets` criado aqui vai para o desenho da petanca e, pelo `petanque_levels(targets)`, para o planeador do nível difícil. As duas partidas, contra a IA e em rede, montam-se pelo `clearing_targets`, que limpa o quadro antes de cada uma: o F3 nunca mostra a procura de uma partida que já acabou.
- **O `debug_on` da partida em rede** (#146) é uma função que diz se o F3 está ligado, lida do mesmo `renderer`. Com ele ligado, o ecrã da partida em rede mostra também os contadores do convidado ([`screens.md`](screens.md)).
- **O desenho da Pinta numa variável sua** (#40): o `paint_renderer` vai para o `MinigameRenderers` e para o `paint_codes`, que dá ao menu principal os códigos que lhe trocam a paleta. É o mesmo objeto nos dois sítios, por isso um código escrito no menu muda a Pinta que se joga a seguir.
- **A montagem:** o ecrã do jogo recebe o teclado, com as teclas por omissão (WASD, Q e E, Espaço), a função que cria a partida do minijogo escolhido (`choice.against_ai`), o desenho de cada minijogo e o HUD. O ecrã da partida em rede recebe a sala, o mesmo teclado, a função que cria a partida em rede e o mesmo desenho; os seus dois HUD cria-os ele, um por lado ([`screens.md`](screens.md)). O `build_flow` faz os outros ecrãs à volta destes dois. Tudo chega pronto aos objetos (injeção de dependências, ver [`loop.md`](core/loop.md)).
- **Um só teclado para as duas partidas.** Este PC tem um jogador e um teclado, e só uma partida está aberta de cada vez. Partilhar o objeto também quer dizer que as teclas (`KeyBindings`) são as mesmas contra a IA e em rede.
- **Um só `GameEvents` para o jogo todo.** Os dois ecrãs da partida publicam nele e o `build_flow` inscreve nele o handler do fim. Sem argumentos, publica na fila do pygame (`pygame.event.post`), que o ciclo esvazia no início de cada frame ([`events.md`](core/events.md)). Não é um Singleton (P4 pp.18–19): é um objeto criado aqui e entregue a quem precisa, e cada teste cria o seu.
- **O mixer pede-se antes do `pygame.init()`.** O `pygame.init()` abre o mixer, e o `ask_for_mixer` diz-lhe antes o formato das nossas amostras: 22 050 por segundo, 16 bits, mono, blocos de 512 ([`mixer_audio.md`](core/mixer_audio.md)). Depois do `init`, já não se podia mudar sem fechar e reabrir.
- **O provider do áudio dá-se logo a seguir**, antes da janela e do primeiro frame: `services.provide_audio(start_audio())`. Com placa de som, o `MixerAudio`; sem ela, `None`, que deixa o nulo (bloco do `start_audio`). Está dentro do `try`, para o `finally` repor o nulo e fechar o pygame, aconteça o que acontecer.
- **As imagens dão-se logo depois da janela** (#49, ADR 0060): `services.provide_images(start_images())`. O `load_images`, que o `start_images` chama, lê os PNG e converte-os para o formato de píxeis da janela, com `convert` e `convert_alpha`, e por isso só pode correr depois do `open_window` (PyGame 101 p.7; [`images.md`](core/images.md)). A partir daqui, os menus têm o fundo e o hóquei as faíscas. Se faltar um PNG ou estiver estragado, o `start_images` avisa no terminal e devolve `None`, e o jogo desenha por código (bloco do `start_images`).
- **No fim, o `finally` repõe o nulo também nas imagens:** `services.provide_images(None)`. As surfaces convertidas pertencem a uma janela que o `pygame.quit()` vai fechar, e nenhuma deve ficar no locator para um desenho seguinte.
- **Os sons:** o `subscribe_sounds` inscreve no mesmo `GameEvents` os handlers do golo e do fim; os ecrãs tocam os da interface pelo mesmo locator ([`screens.md`](screens.md), `interface_sound`). O áudio não chega por parâmetro como a sala: é pedido de muito longe, dos menus, dos eventos e da IA do hóquei ([`services.md`](core/services.md)).
- **Os sons de cada minijogo (#42):** um `MinigameSounds`, só com o `HockeySounds` do hóquei, e o mesmo objeto para os dois ecrãs da partida, como o `renderer`. A Pinta e a petanca não têm sons próprios (#150, ADR 0062). Este chega por parâmetro, porque só os dois ecrãs da partida o usam e lhe passam os estados. Dentro dele, o som toca-se pelo locator, como os outros ([`sounds.md`](minigames/hockey/sounds.md)). Esta linha não tem teste: os testes montam os ecrãs pelo `_assemble`, sem sons (dívida registada).
- **A rede das salas:** o `open_finder` abre a procura tal como está. O anfitrião precisa de saber que minijogo anuncia, e o `lambda` faz uma função sem argumentos que abre o anúncio do hóquei. Um `lambda` é uma função de uma linha, sem nome. Nenhuma das duas corre aqui: correm quando o jogador entra no ecrã da sala ([`rooms.md`](net/rooms.md)).
- Os desenhos ficam numa variável, `renderer`, porque o `switch_debug` liga o debug neles, seja qual for o ecrã aberto. É o mesmo objeto que os dois ecrãs de partida usam para desenhar, e por isso o F3 também serve em rede, só neste PC. A sala é do minijogo escolhido no menu (#32): o «Criar sala» passa-o à sessão (`session.choose`), o anúncio leva-o (`open_announcer(choice.chosen)`), e o ecrã da partida em rede monta a partida dele (`room_match`).
- **As teclas do smoke test:** o `pygame.event.post` põe eventos na fila do pygame como se o jogador tivesse carregado. Para o hóquei, o smoke test passa três Enter (Jogar, Hóquei, Contra a IA); para a Pinta, Enter, seta para baixo, Enter e Enter ([`__main__.md`](__main__.md)). O primeiro frame já entra na partida. Sem `keys`, o jogo abre no menu e espera pelo jogador.
- O `max_seconds` é para o smoke test: corre esse tempo e sai. Sem ele, joga-se até fechar.
- O `tap_to_charge` vem do `--tap-to-charge` da linha de comandos ([`__main__.md`](__main__.md)) e só chega ao teclado deste PC: carregar com dois toques em vez de segurar o Espaço (#80, [`core/keyboard.md`](core/keyboard.md)). Os ecrãs e os minijogos não sabem dele, porque recebem os mesmos comandos.
- O `time.perf_counter_ns()` é o relógio de maior resolução do Python, em nanossegundos inteiros, e nunca anda para trás. O `Clock` do pygame dá milissegundos, que eram grosseiros demais para frames de 8 ms (120 FPS) ([bases: Tempo em nanossegundos](../../bases.md#tempo-em-nanossegundos)).

### O ciclo: eventos, update e render

**Problema:** em cada frame, é preciso ler os eventos sem esperar por eles, deixar o ecrã aberto avançar e desenhar, e mostrar o frame de uma vez.

```python
        while not flow.finished:
            deliver_events(pygame.event.get(), events, flow, renderer)  # never waits: the game moves without input
            now = time.perf_counter_ns()
            update_screen(flow, now - last)  # the match advances only on its own screen
            last = now
            flow.screen.draw(window)
            pygame.display.flip()  # Double Buffer (P4 p.23): the finished frame goes on screen at once
            clock.tick(frame_cap)
            if max_ns is not None and now - started >= max_ns:
                break
        return 0 if playing.match is None else playing.match.current.tick
    finally:
        session.leave()  # closing the window is a way out of a room too: the other side is told
        services.provide_audio(None)  # the null service back: no sound of a closed mixer is left to play
        services.provide_images(None)  # and no picture of a closed window is left to draw
        pygame.quit()
```

- O ciclo corre até o fluxo chegar ao EXIT (`flow.finished`).
- A primeira exigência do game loop é não bloquear à espera de input. Não está escrita no slide (a P4 p.24 só tem o diagrama do ciclo): vem do livro que a P4 diz seguir (p.2), em que o loop "processes user input, but doesn't wait for it" (Nystrom, *Game Programming Patterns*, capítulo "Game Loop", https://gameprogrammingpatterns.com/game-loop.html). O `pygame.event.get()` devolve os eventos que houver, mesmo nenhum, e o jogo continua. O `event.wait()` ficaria parado até chegar um.
- **Os eventos vão todos para o `deliver_events`** do bloco acima, uma vez por frame, antes do `update`.
- **O update é do ecrã aberto**, pelo `update_screen` do bloco anterior, com o tempo real do frame (`now - last`).
- **O desenho é do ecrã aberto:** o jogo desenha o hóquei e o HUD; a pausa e o fim desenham o jogo parado e o menu por cima; em rede, o menu e o fim desenham a partida, que continua a mexer, e o painel por cima ([`screens.md`](screens.md)).
- `pygame.display.flip()` é o Double Buffer do ecrã (P4 p.23): o desenho foi feito numa superfície que não se vê (o buffer de trás), e o `flip` mostra-a de uma vez. Sem isto, o monitor podia mostrar um frame a meio de ser desenhado. Com vsync, o `flip` também espera pelo fim do refresh do ecrã (bloco do `open_window`).
- `clock.tick(frame_cap)` espera o que falta para o frame durar pelo menos 1/`frame_cap` s: 1/120 s sem vsync; com vsync, quem espera é o `flip`, e a guarda de 500 não chega a esperar. É a segunda exigência do game loop: controlar o ritmo (P7 p.6). O tempo da espera conta no frame seguinte, porque o `now` se mede antes do `update`. Assim, nada do tempo real se perde.
- O `run` devolve o último tick da partida, ou 0 se nenhuma começou. Se o menu não levar o smoke test até à partida, o smoke falha com 0 ticks.
- **Fechar a janela no lobby, ou numa partida em rede, também é sair da sala.** Em «Criar sala» e «A entrar», o `exit` do ecrã já sai, e o fluxo corre o `exit` em qualquer saída, até ao fechar da janela. O lobby e os três ecrãs da partida em rede saem pelas suas opções e pelo Esc, e nenhum sai da sala no `exit`, porque o fluxo passa de um para o outro com a sala aberta: fechar a janela leva o fluxo ao EXIT sem passar por essas opções. Por isso o `finally` chama o `session.leave()`: o outro PC recebe o aviso de saída, se a ligação ainda servir, e a ligação e a porta UDP fecham. Fora de uma sala, ou numa sala que um `exit` já fechou, o `leave` não faz nada.
- **O nulo volta antes do `pygame.quit()`.** O `quit` fecha o mixer, e os sons do `MixerAudio` deixam de valer. O locator é global e dura mais do que o `run`: se ficasse com o `MixerAudio`, um `play` depois do fecho (um segundo `run` no mesmo processo, ou um teste a seguir) tocava num mixer fechado. O mesmo para as imagens: convertidas para o formato de uma janela fechada, não devem ficar no locator.
- Este caminho não tem teste, e a chamada do `subscribe_sounds` no `run` também não: tirá-la deixa a suite a passar, e o smoke test não ouve sons. O `provide_audio` e o `provide_images` do `run` têm: o `RunAudioTest` e o `RunImagesTest` veem o locator antes e depois da janela, e no fim ([`test_app.md`](../tests/test_app.md)). O `start_audio` tem os seus testes; o `run` só o liga ao locator. Os testes chamam o `subscribe_sounds` diretamente, um deles num jogo montado, com uma partida até ao fim ([`test_app.md`](../tests/test_app.md)). O `run` cria a sala com o `open_port` e o `connect` verdadeiros, escritos lá dentro, e um teste não os consegue trocar pelos de mentira, como faz com o `build_flow`. O smoke test corre o `run` sem janela real, mas não entra numa sala. O `leave` testa-se sozinho ([`test_session.md`](../tests/test_session.md)), e o fecho da janela nos outros ecrãs da sala testa-se pelo `build_flow` ([`test_app.md`](../tests/test_app.md)).
- Sobre o alt-tab, há um pormenor do SDL2: pelo código dele, a perda de foco parece gerar `KEYUP` para as teclas premidas, mas não o confirmámos a correr. O `Neutral` do teclado não depende disso: se esses `KEYUP` chegarem antes da perda de foco, no mesmo frame, o `let_go` tira-os da fila; se chegarem depois, já é a pausa que os recebe, e o teclado nunca os vê.

## Matéria usada

| Tópico | Slides | No código |
|---|---|---|
| Game Loop: o ciclo input, update, render | P4 p.24 | `event.get()`, `clock.tick`, o `update` e o `draw` do ecrã |
| Double Buffer | P4 p.23 | `pygame.display.flip()` |
| Limitar o ritmo dos frames | P7 p.6 | `clock.tick(frame_cap)`, com o limite que o `open_window` escolhe |
| State: a mesma chamada, no ecrã que estiver aberto | P4 pp.20–22 | `flow.screen.key_down`, `update` e `draw` |
| Objetos de estado, um por estado | P5 pp.20–24 | `build_flow` |
| O DFA só se lembra do estado | P5 p.7 | o minijogo escolhido vive no `MinigameChoice`, fora de Q |
| Os eventos da janela como símbolos do DFA; «sem regra, fica» | P5 pp.7–8 | `QUIT` e `FOCUS_LOST` no `handle_event` |
| Um tick: as transições e depois o trabalho do estado | P5 p.23 | os eventos, depois o `update_screen` |
| Command e Event Queue: as teclas esperam pelo tick | P4 pp.3–7 e 34–35 | no jogo, as teclas vão para o `KeyboardController` |
| Game loop com eventos: esvaziar a fila uma vez, no início do frame | P7 pp.6–7 e 13 | o `deliver_events`, com o `events.dispatch` primeiro, chamado pelo `run` e pelos testes |
| Ordem no mesmo frame: estado, evento e guarda | P7 p.15 | o fim publicado no frame anterior sai antes das teclas deste; se não sair, o par da pausa leva-o ao ecrã de fim |
| Observer, na forma funcional | P4 p.14 | o `end_match`, inscrito no `MATCH_OVER` |
| Um evento de jogo vira um símbolo do DFA | P5 p.23, P7 p.3 | o `end_match` dispara o `MATCH_ENDED` |
| Service Locator: pedir o serviço sem conhecer o provider | P4 pp.36–37 | o `play_goal` e o `play_match_over`: `services.get_audio().play(...)` a cada som |
| Service Locator: quem escolhe o provider | P4 pp.36–37 | o `run` dá o `start_audio()` e o `start_images()` ao locator no arranque e repõe os nulos no fecho |
| Carregar imagens depois da janela | PyGame 101 p.7 | o `start_images()` logo a seguir ao `open_window()` |
| Serviço nulo: o jogo continua sem o serviço | fora dos slides (Nystrom, «Service Locator») | o `start_audio` e o `start_images` devolvem `None` quando falham, e o locator fica com o nulo |
| Estado imutável lido por quem precisa | P4 p.24 (Game Loop), ADR 0008 | o `MinigameSounds` passa os estados de cada frame aos sons do minijogo, como o `MinigameRenderers` os passa ao desenho |
| Som no PyGame: abrir o mixer | PyGame 101 p.14 | `ask_for_mixer()` antes do `pygame.init()` |
| Vida de um listener: inscrever duas vezes é um bug | P7 p.25 | os handlers dos sons ao nível do módulo, e o segundo `subscribe_sounds` dá erro |
| TCP para o lobby, UDP para a partida | P8 pp.11 e 14–17 | o `connect` e o `open_listener` (TCP), o `open_port` (UDP), entregues à sala |
| Cliente e servidor: o anfitrião é a autoridade | P8 Expanded p.30 | `match_in_room`: o anfitrião monta o `HostMatch`, o convidado o `GuestMatch` |
| NDFA: o que fazer quando um código é reconhecido | P5 pp.11–13 | o `paint_codes`, entregue ao menu principal pelo `build_flow` |

Fora dos slides: não bloquear à espera de input e controlar o ritmo, que vêm do livro que a P4 segue (Nystrom, capítulo "Game Loop"); o vsync, o tearing e o recurso sem vsync, com o `warnings.catch_warnings` (ADR 0059); o `perf_counter_ns`, os eventos de foco do pygame-ce (`WINDOWFOCUSLOST`), o `pygame.event.post`, o `try … finally`, o `lambda` que abre o anúncio, o F3 do modo de debug fora do fluxo (ADR 0016 e 0024), o primeiro número de partida ao calhas (ADR 0029), a sala como um objeto partilhado pelos ecrãs (ADR 0030), a função genérica `match_in_room` e os três ecrãs da partida em rede (ADR 0032), o handler do fim como *closure* dentro do `build_flow` (ADR 0033), os handlers dos sons a pedir o provider a cada som (ADR 0034).

## Perguntas que o docente pode fazer

1. **O que faz o loop se o jogador não carregar em nada?** Continua: o `event.get()` não espera. No jogo, os ticks correm e o desenho continua.
2. **Para que serve o `clock.tick`, se a simulação tem o seu próprio ritmo?** Para não desenhar milhares de frames por segundo e gastar o processador. Sem vsync, limita a 120; com vsync, o ecrã já marca o ritmo e o limite de 500 é só uma guarda. A simulação continua a 60 ticks por segundo graças ao acumulador.
3. **Onde está o Double Buffer no ecrã?** No `pygame.display.flip()`: desenha-se na superfície de trás e mostra-se de uma vez.
4. **O que acontece no alt-tab?** A janela perde o foco e o fluxo recebe o `FOCUS_LOST`. No jogo, abre a pausa: o `exit` do jogo para o relógio e o teclado larga tudo. Ao voltar à janela, a pausa continua aberta até o jogador escolher Continuar. No primeiro tick depois disso, o `Neutral` para o taco, mesmo que a tecla tenha sido largada noutra janela. Numa partida em rede, abre o menu «Continuar / Sair da sala» e a partida continua, com o taco deste jogador parado. Num menu, perder o foco não faz nada.
5. **Como testam isto sem fazer alt-tab nem abrir janela?** A reação aos eventos está no `handle_event`, e os testes dão-lhe eventos criados com `pygame.event.Event`. Os frames correm pelo `update_screen`, o mesmo passo do `run`. O ecrã do jogo recebe a pergunta das teclas premidas de fora, e os testes dão-lhe um conjunto de teclas.
6. **Porque `perf_counter_ns` e não o tempo que o `clock.tick` devolve?** O `clock.tick` dá milissegundos inteiros, grosseiros para frames de 8 ms; o `perf_counter_ns` dá nanossegundos e nunca anda para trás.
7. **Porque é que a `app.py` não decide o que faz cada tecla?** Porque depende do ecrã: o Esc recua num menu e abre a pausa no jogo. Com um `if` por ecrã aqui, cada ecrã novo obrigava a mexer na `app.py`. Assim, cada ecrã decide (padrão State) e a `app.py` só encaminha.
8. **Como jogariam IA contra IA, ou dois jogadores?** Mudando os controladores na `hockey_against_ai`: `(HockeyAI(0), HockeyAI(1))` para IA contra IA. Em rede, o lugar do outro jogador é um controlador da rede, que o `HostMatch` monta ([`remote_match.md`](net/remote_match.md)). O minijogo não muda.
9. **Como é que o smoke test passa pelo menu sem ninguém carregar em teclas?** O `run` põe três Enter na fila de eventos do pygame antes do primeiro frame, com o `pygame.event.post`. Os ecrãs recebem-nos como se o jogador tivesse carregado.
10. **Como sabem que uma partida chega ao fim e à revanche, se o smoke test não joga até ao fim?** Um teste usa uma partida que a esquerda ganha no primeiro tick. No frame seguinte, a entrega dos eventos leva o fluxo ao fim, e um Enter, meio segundo depois, começa outra partida ([`test_app.md`](../tests/test_app.md)).
11. **Porque é que o F3 não passa pelo fluxo, como o Esc?** Porque não muda de ecrã nem quer dizer coisas diferentes em cada um: liga o debug em todos, também na pausa. Como símbolo do DFA, precisava de uma regra em cada estado, sempre para o mesmo estado. Fica no `switch_debug`, que o apanha antes do `handle_event`. Como nunca chega ao teclado, também nunca vira comando nem vai pela rede.
12. **Porque é que o `build_flow` recebe funções que abrem a rede, e não os sockets?** Para os ecrãs abrirem a rede só quando o jogador lá entra, e para os testes trocarem a rede verdadeira por uma de mentira. Os testes da `app.py` percorrem os ecrãs das salas sem tocar na rede.
13. **O que acontece ao outro PC se eu fechar a janela no lobby?** O fluxo vai para o EXIT, o ciclo acaba, e o `finally` do `run` chama o `session.leave()`. O lobby manda o aviso de saída pela ligação TCP e fecha-a, e a porta UDP fecha. O outro PC mostra que o outro jogador saiu. Se o jogo rebentar, o `finally` corre na mesma.
14. **Porque é que o primeiro número de partida é ao calhas?** Porque um jogo fechado e aberto outra vez começava no mesmo número, e um datagrama atrasado da sessão anterior podia entrar na partida nova. Ao calhas, a hipótese de repetir é de 1 em 256, e daí em diante cada partida soma 1 (ADR 0029).
15. **Porque é que o convidado cria uma simulação, se não a corre?** Só para ter o estado do tick 0, que é igual nos dois PCs. O convidado desenha-o até chegar o primeiro estado do anfitrião, e assim o ecrã nunca fica vazio no início da partida.
16. **Como testam uma partida em rede sem dois PCs?** Os testes montam dois jogos inteiros com o `build_flow`, cada um com a sua rede de mentira, e passam os datagramas de um para o outro em cada frame. Jogam assim do lobby ao fim e à revanche, saem a meio e cortam a rede durante 3 s, sem nenhum socket ([`test_app.md`](../tests/test_app.md)).
17. **Onde se tratam os eventos de jogo no ciclo?** No `deliver_events`, no mesmo `for` dos eventos da janela: o `events.dispatch` fica com os nossos e deixa passar os outros. A fila esvazia-se uma vez, no início do frame, como a P7 p.13 recomenda. Os testes chamam a mesma função, por isso tirar o `dispatch` faz falhar a suite.
18. **Porque é que o handler do fim está na `app.py` e não no ecrã da partida?** Porque muda de ecrã, e só a tabela do fluxo escolhe o ecrã seguinte. O handler só traduz o evento para o símbolo `MATCH_ENDED`; a tabela diz para onde se vai, conforme o ecrã aberto.
19. **E se o fim chegar com um ecrã que não tem regra para ele?** O fluxo fica onde está: o DFA é completo, e um par que falta é um laço no mesmo estado (P5 p.8). Por isso, todos os ecrãs onde o fim pode chegar têm regra: a partida contra a IA, a pausa por cima dela (se o foco sair antes de o fim ser entregue), a partida em rede e o menu por cima dela. Sem a regra da pausa, o fim, que só se publica uma vez, perdia-se.
20. **Porque é que os sons pedem o áudio a um locator, se a `app.py` monta tudo e podia entregá-lo?** Para estes dois handlers, podia. Mas os outros sons pedem-se da transição da FSM da IA do hóquei e dos menus, que estão longe da `app.py`. Entregar o áudio pelo construtor obrigava a passá-lo por objetos que não o usam. O locator dá-o a quem o pede, e a `app.py` só escolhe o provider (ADR 0034).
21. **Os handlers mudaram quando o som verdadeiro entrou?** Não. Antes do M4, o locator só tinha o `NullAudio`, e os testes provavam que os pedidos chegavam ao provider. Quando o `MixerAudio` entrou, e depois quando passou a ler WAV em vez de sintetizar, estes handlers ficaram iguais: é o que o Service Locator promete.
22. **Porque não há um estado do fluxo para cada minijogo?** Porque o DFA só se lembra do estado em que está (P5 p.7), e o minijogo é uma escolha do jogador, não um passo do fluxo. Com um estado por minijogo, a tabela duplicava a cada minijogo novo. O escolhido fica no `MinigameChoice`, fora do DFA, e o menu dos modos e o ecrã do jogo leem-no.
23. **Como é que o mesmo ecrã do jogo desenha os três minijogos?** Recebe um `MinigameRenderers`, que olha para o id que cada estado traz (`MINIGAME`) e chama o desenho desse minijogo. O ecrã continua a só conhecer um objeto com `draw`.
24. **Como é que o convidado sabe que a sala é da Pinta?** Pelo lobby: o anfitrião escolheu a Pinta no menu, e o «Criar sala» guardou-a na sessão; o `Welcome` leva-a ao convidado. O `room_match` monta a partida do minijogo do lobby, e não do que o convidado tinha escolhido.
25. **E a arena da Pinta em rede?** A semente vem no `Start` do lobby, a mesma para os dois. Cada PC monta a simulação com ela, por isso o estado do tick 0 e a arena são iguais nos dois, antes de chegar o primeiro estado.
26. **O que acontece num PC sem placa de som?** O mixer não abre, o `start_audio` vê-o pelo `pygame.mixer.get_init()` e devolve `None`, e o locator fica com o `NullAudio`. O jogo joga igual, em silêncio. Os testes provam os três caminhos: com som, sem mixer e com um ficheiro em falta.
27. **Porque é que o `start_audio` só apanha o `FileNotFoundError` e o `pygame.error`?** Porque são os erros de um ficheiro de som em falta ou estragado, que se corrige refazendo os sons. Um erro de outro tipo é um bug nosso, e esconder um bug num silêncio era pior do que rebentar.
28. **Como é que o mesmo ecrã toca os sons de cada minijogo?** O ecrã tem um `MinigameSounds`, que escolhe pelo id do estado, como o desenho. Só o hóquei tem sons próprios, o `HockeySounds`; a Pinta e a petanca não estão no dicionário, e o `get` devolve `None`. O golo e o fim não estão em nenhum deles: vêm dos eventos de jogo, iguais nos três.
29. **Porque é que a Pinta e a petanca não têm sons próprios?** Tiveram, e saíram na Simplificação (#150, ADR 0062). Tocar um som quando o estado diz que algo aconteceu já se mostra no hóquei; repeti-lo em mais dois minijogos não acrescentava matéria e era mais código a defender.
30. **Porque é que os sons do minijogo chegam por parâmetro, e o áudio pelo locator?** O objeto dos sons só serve aos dois ecrãs da partida, que lhe dão os estados: passa-se a quem o usa, como o desenho. O áudio pede-se de muitos sítios longe uns dos outros (menus, eventos, IA, sons do minijogo), e é aí que o Service Locator compensa (P4 pp.36–37).
31. **Porque ligaram o vsync, e o que acontece num PC que não o tem?** Porque, num ecrã de 240 Hz, os frames a 120 FPS chegavam com intervalos de 7,4 a 9,9 ms e ficavam no ecrã 2 ou 3 refreshes: o disco andava aos solavancos. Com vsync, chega um frame por refresh, e no máximo 0,6% perdem um (ADR 0059). Num PC que o recusa, ou sem placa gráfica para o SDL, a janela abre sem vsync e com o limite de 120, como antes.
32. **Porque não o `Clock.tick_busy_loop`, que a documentação do pygame-ce dá como mais exato?** Porque acerta a espera a gastar o processador enquanto espera, como a própria documentação avisa. E, mesmo exato, um limite de 120 continua sem saber quando o ecrã refresca: os frames ficavam fora do ritmo do ecrã na mesma. O vsync resolve as duas coisas, porque quem espera é o `flip`, preso ao refresh (ADR 0059).
33. **Porque é que o áudio se dá antes da janela e as imagens depois?** O áudio só precisa do mixer, que o `pygame.init()` já abriu. As imagens convertem-se para o formato de píxeis da janela, com `convert` e `convert_alpha`, e sem janela não há formato: o pygame dá erro (PyGame 101 p.7). O `RunImagesTest` confirma que, no `open_window`, o locator ainda tem o nulo, e no primeiro `flip` já tem as imagens.
34. **E se alguém apagar um PNG da pasta do jogo?** O `load_images` dá `FileNotFoundError`, o `start_images` apanha-o, escreve no terminal que ficheiro faltou e o comando que refaz as imagens, e devolve `None`. O locator fica com o serviço nulo e o jogo desenha tudo por código, como antes das imagens. Com um PNG estragado é igual, com um `pygame.error`. O `StartImagesTest` prova os três caminhos numa cópia das imagens.
35. **Porque é que um PC sem placa de som não dá aviso, e um ficheiro em falta dá?** Um PC sem placa de som é uma coisa normal, e o jogo calado explica-se sozinho. Um WAV ou um PNG em falta é uma cópia do jogo estragada, que se conserta com um comando: o aviso diz qual (`python -m tools.make_sounds` ou `python -m tools.make_images`).
36. **Como é que um código escrito no menu chega à Pinta?** O `run` faz um só `PaintRenderer` e dá-o a dois sítios: ao `MinigameRenderers`, que desenha as partidas, e ao `paint_codes`, que faz uma função por código para o menu principal. Quando o menu chama uma, o mesmo renderer passa a usar a paleta nova (ADR 0061).
37. **Um código muda alguma coisa no outro PC?** Não. Só muda o renderer deste PC; o estado da Pinta, que vai pela rede, não tem cores, só o byte de quem pintou cada casa.
