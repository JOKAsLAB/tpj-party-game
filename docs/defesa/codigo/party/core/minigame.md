# `party/core/minigame.py`

**Em resumo:** os três minijogos precisam das mesmas coisas: a física, os eventos de cada tick, o marcador e uma forma de acabar a partida. Este ficheiro é a base de que todos herdam. Guarda essas coisas e dá-as a cada minijogo como ferramentas, e cada minijogo escreve só as suas regras.

## A ideia, sem código

Pensa num pavilhão onde se jogam vários desportos. O pavilhão dá a todos o mesmo campo, o mesmo marcador e o mesmo locutor. Cada desporto tem as suas regras, mas para somar um ponto pede-o ao marcador: nunca sobe à mesa para mexer nos números. Se o marcador mudar, muda-se uma vez, e nenhum desporto dá por isso.

Aqui, o pavilhão é a classe `Minigame`. O campo é a física (`_add_body`, `_remove_body`, `_step_physics`, `_landings`), o locutor são os eventos (`_emit`) e o marcador é o marcador (`_award_point`, `_set_score`). O apito final também é do pavilhão (`_end_match`): no hóquei, a partida acaba quando alguém chega aos 5 golos; na Pinta, quando o relógio chega aos 60 s. Cada desporto é um minijogo: o hóquei escreve as suas regras no método `_play`.

Na matéria, é o **Subclass Sandbox** (P4 pp.28–29). Uma classe base dá operações *protegidas* (só para as filhas) e um método abstrato, o *sandbox*, a "caixa de areia" onde a filha brinca. Cada filha escreve o sandbox só com essas operações. A decisão está no [ADR 0021](../../../../decisoes/adr_0021_base_dos_minijogos.md).

## O código, bloco a bloco

### Importações e o número de jogadores

**Problema:** a base fala com os comandos, com o estado e com a física, e tem de saber quantos jogadores há.

```python
from abc import ABC, abstractmethod
from collections.abc import Sequence
from enum import IntFlag
from typing import Any, final

from party.core.commands import PlayerIntent
from party.core.state import SCORE_MAX, WON_BY, Outcome, State
from party.physics.body import Body
from party.physics.world import Contact, PhysicsWorld

PLAYERS: int = 2  # one seat each; a minigame takes one intent per seat, in seat order
```

- `ABC` e `abstractmethod`: o `Minigame` é um molde incompleto. Não se cria um `Minigame` sozinho, só um minijogo concreto ([bases: Herança e classes abstratas](../../../bases.md#herança-e-classes-abstratas)).
- `final` marca os métodos que os minijogos usam mas não podem redefinir (explicado na secção seguinte).
- `PlayerIntent` é o que cada jogador quer neste tick, escrito pelos comandos ([`commands.md`](commands.md)).
- `State`, `Outcome`, `WON_BY` e `SCORE_MAX` vêm do formato do estado ([`state.md`](state.md)).
- `Body`, `Contact` e `PhysicsWorld` vêm da física. **Entre os minijogos, só este ficheiro cria um `PhysicsWorld`**: é isso que o padrão pede. A IA do hóquei tem o seu, para a previsão, mas a IA não é um minijogo.
- **`PLAYERS`**: dois jogadores, cada um no seu lugar (*seat*), 0 ou 1. No hóquei, o 0 é o taco da esquerda. Estava no hóquei e passou para aqui porque vale para os três minijogos; o hóquei e a IA importam-no daqui.

### A classe e o padrão

**Problema:** se cada minijogo criasse e avançasse o seu mundo da física e guardasse o seu marcador, uma mudança num deles obrigava a mexer nos três minijogos.

```python
class Minigame[S: State[Any], E: IntFlag](ABC):
    """Subclass Sandbox (P4 pp.28-29). Each minigame writes its rules in `_play`, the sandbox
    method, with the operations this base gives it: `_add_body`, `_remove_body`, `_step_physics`
    and `_landings` for the physics world, `_emit` for the tick's events, and `_award_point` or
    `_set_score` for the score.
    A match ends in one of two ways: on points, when a seat reaches `points_to_win` (the hockey), or
    when the minigame calls `_end_match` (the Pinta, on time; ADR 0037). Only the base holds the
    world, the events, the score and the outcome, so changing one of them changes a method here,
    not every minigame; the bodies stay the minigame's own (ADR 0008).
    To the game loop a minigame is a `Simulation` (Update Method, P4 pp.25-26): `update` runs
    one tick, and stops calling `_play` once the match is over. The `@final` methods are the
    contract: a minigame calls them and never overrides them."""

    __slots__ = ("_world", "_no_events", "_events", "_score", "_outcome", "_points_to_win")
```

- **Subclass Sandbox (P4 p.28):** no slide (p.29), a base é `Superpower`, o método sandbox é `activate()` e as operações são `move()` e `play_sound()`. Aqui, a base é `Minigame`, o sandbox é `_play()` e as operações são `_add_body`, `_remove_body`, `_step_physics`, `_landings`, `_emit`, `_award_point`, `_set_score` e `_end_match`.
- **Protegido:** em Python, escreve-se com `_` no início do nome. É um aviso a quem lê ("isto é para as filhas"), não uma proibição do Python ([bases: Classes e objetos](../../../bases.md#classes-e-objetos)).
- **`[S: State[Any], E: IntFlag]`**: a classe é genérica em duas coisas ([bases: Genéricos](../../../bases.md#genéricos)), o estado que o minijogo publica (`S`) e a sua lista de eventos (`E`). O hóquei declara-se `HockeySimulation(Minigame[HockeyState, HockeyEvent])`. Assim, o `_emit` do hóquei só aceita eventos do hóquei, e o Pyright apanha um engano antes de o programa correr.
- **`__slots__`** é a lista fechada dos atributos do objeto. Gasta menos memória do que o dicionário que o Python usaria, e um nome mal escrito (`self._scroe = ...`) dá erro em vez de criar um atributo novo. Não vem dos slides.
- **`@final`** (do módulo `typing`) está no `initial_state`, no `update` e nas oito operações. Um minijogo chama-os, mas não os pode redefinir: se o fizer, o Pyright recusa antes de o programa correr ("cannot override final method"). É o que segura o sandbox. Sem ele, um minijogo podia reescrever o `update` e saltar a regra do fim da partida. A correr não custa nada, porque o Python não o verifica. Não vem dos slides.

### `__init__`: o que a base guarda

**Problema:** cada partida precisa do seu mundo da física, do marcador a zero e de saber se acaba por pontos, e com quantos.

```python
    def __init__(self, no_events: E, points_to_win: int | None = None) -> None:
        """`points_to_win` None: no score wins the match, which goes on until `_end_match`."""
        if points_to_win is not None and not 0 < points_to_win <= SCORE_MAX:
            raise ValueError(f"points_to_win must be in [1, {SCORE_MAX}], got {points_to_win}")
        self._world: PhysicsWorld = PhysicsWorld()
        self._no_events: E = no_events  # this minigame's empty set of events
        self._events: E = no_events
        self._score: tuple[int, int] = (0, 0)
        self._outcome: Outcome = Outcome.PLAYING
        self._points_to_win: int | None = points_to_win
```

- Cada minijogo chama-o no seu `__init__`, antes de tudo: o hóquei faz `super().__init__(HockeyEvent(0), GOALS_TO_WIN)` ([bases: Herança](../../../bases.md#herança-e-classes-abstratas)).
- **`no_events`** é o "nenhum evento" do minijogo (`HockeyEvent(0)`). A base não o consegue criar sozinha, porque não sabe qual é a lista de eventos do minijogo; por isso recebe-o.
- **`points_to_win`** diz quantos pontos ganham a partida: 5 no hóquei (`design.md`). Tem de caber no marcador, de 1 a 255; fora disso, `ValueError` logo ao criar o minijogo, e não a meio de uma partida.
- **`None`** (o valor por omissão) quer dizer "nenhum marcador ganha": a partida só acaba quando o minijogo chama `_end_match`. É o caso da Pinta, que acaba aos 60 s, com a maior área pintada. `int | None` lê-se "um inteiro ou nada" ([bases: Variáveis e type hints](../../../bases.md#variáveis-e-type-hints)).
- **`_world`** é o mundo da física, um por partida. É da base, e os minijogos só lhe chegam pelas operações. Os corpos, esses, são do minijogo: o hóquei cria o disco e os tacos e muda-lhes a velocidade e a posição pela API dos corpos (ADR 0008). A base guarda o mundo que os junta e os faz andar.
- **`_score` e `_outcome`** são o marcador e o resultado. A base guarda-os e muda-os; o minijogo só os copia para cada estado.

### `initial_state` e `update`: o lado do game loop

**Problema:** o game loop não sabe que minijogo está a correr. Precisa de uma forma única de pedir o estado inicial e de avançar um tick.

```python
    @final
    def initial_state(self) -> S:
        """The tick-0 state, before anything has been played."""
        return self._snapshot(0, self._no_events)

    @final
    def update(self, tick: int, intents: Sequence[PlayerIntent], dt: float) -> S:
        """One tick: the minigame plays it, unless the match is already over, and the tick's
        state comes out with the events raised while it was played."""
        if len(intents) != PLAYERS:
            raise ValueError(f"a minigame takes {PLAYERS} intents, got {len(intents)}")
        self._events = self._no_events
        if self._outcome is Outcome.PLAYING:
            self._play(intents, dt)
        return self._snapshot(tick, self._events)
```

- **Para o game loop, um minijogo é um `Simulation`** ([`loop.md`](loop.md)): tem `initial_state` e `update`. O `Minigame` tem os dois, por isso qualquer minijogo serve ao loop sem código novo. É o **Update Method** (P4 pp.25–26): o loop chama `update` uma vez por tick e não sabe o que se passa lá dentro.
- O `update` faz quatro coisas:
  1. confirma que chegou uma intenção por jogador;
  2. apaga os eventos do tick anterior, porque um evento só vale no tick em que aconteceu;
  3. chama o `_play` do minijogo, se a partida ainda não acabou;
  4. devolve o estado do tick.
- **Depois de a partida acabar, o `_play` deixa de correr**, quer alguém tenha ganho por pontos, quer o minijogo a tenha acabado com `_end_match`. O mundo fica parado, mas o loop continua a receber estados, com o resultado lá dentro, e é disso que o fluxo de ecrãs precisa para mostrar o fim. A revanche é uma partida nova: um minijogo novo, e não "limpar" este.
- É o `update` da base que decide se o `_play` corre. Por isso, a regra do fim da partida está num só sítio, e nenhum minijogo a pode esquecer.
- `is` compara pela identidade: cada valor de um `Enum` existe uma só vez, por isso `is Outcome.PLAYING` é seguro ([bases: Enum](../../../bases.md#enum-intenum-e-intflag)).

### `_play` e `_snapshot`: o que cada minijogo escreve

**Problema:** só o minijogo sabe as suas regras e os seus campos. A base tem de lhe dar lugar para os escrever.

```python
    @abstractmethod
    def _play(self, intents: Sequence[PlayerIntent], dt: float) -> None:
        """The sandbox method: one tick of this minigame's rules, written with the operations below."""

    @abstractmethod
    def _snapshot(self, tick: int, events: E) -> S:
        """This minigame's state for `tick`, passing on the `_score` and `_outcome` the base keeps."""
```

- **`_play` é o método sandbox:** um tick das regras do minijogo. Chega ao mundo da física, aos eventos e ao marcador só pelas operações; o resto são objetos seus. No hóquei: mexer os tacos, avançar a física, manter os tacos na sua metade e tratar do power-up ([`simulation.md`](../minigames/hockey/simulation.md)).
- **`_snapshot`** faz o estado do tick. Cada minijogo sabe que campos tem; o marcador e o resultado vêm da base (`self._score`, `self._outcome`).
- **Sandbox ou Template Method?** O `update` da base chama o `_play` da filha. Isso, sozinho, seria um *Template Method*: a base tem o algoritmo e a filha preenche um passo (Gang of Four, fora dos slides). O que faz disto um Sandbox é o resto: dentro do `_play`, o minijogo só chega ao mundo da física, aos eventos e ao marcador pelas operações da base. No `state.py` está o caso contrário, um Template Method sem sandbox ([`state.md`](state.md)).

### As operações: `_add_body`, `_step_physics`, `_emit` e `_award_point`

**Problema:** o minijogo precisa de pôr corpos no mundo e de o avançar, de anunciar o que aconteceu e de marcar pontos, sem tocar no mundo, nos eventos nem no marcador.

```python
    @final
    def _add_body(self, body: Body) -> None:
        """Put a body in the physics world, where `_step_physics` moves it."""
        self._world.add(body)

    @final
    def _step_physics(self, dt: float) -> Sequence[Contact]:
        """Move every body one step and resolve the hits (P6). Returns the step's contacts, in a
        list the next step reuses."""
        return self._world.step(dt)

    @final
    def _emit(self, events: E) -> None:
        """Raise events in this tick's state, for the screen, the sound and the AI to react to."""
        self._events |= events

    @final
    def _award_point(self, seat: int) -> None:
        """One point to `seat`. The first seat to reach `points_to_win` wins, and the match ends
        on that point: any point after it, even in the same tick, is not counted."""
        if not 0 <= seat < PLAYERS:
            raise ValueError(f"seat must be in [0, {PLAYERS - 1}], got {seat}")
        if self._outcome is not Outcome.PLAYING:
            return
        first, second = self._score
        self._score = (first + 1, second) if seat == 0 else (first, second + 1)
        if self._points_to_win is not None and self._score[seat] >= self._points_to_win:
            self._outcome = WON_BY[seat]
```

- **`_add_body` e `_step_physics`** são a física, sem o minijogo ver o `PhysicsWorld`. O hóquei põe o disco, os tacos, as paredes e os obstáculos com `_add_body` e avança um passo com `_step_physics` (P6). O passo devolve os contactos, que o hóquei usa para saber em que bateu o disco.
- As outras duas operações da física, `_remove_body` e `_landings`, vêm na secção seguinte: entraram com a Pinta.
- **`_emit`** liga eventos no estado deste tick. O `|` é o "ou" dos bits: junta os eventos novos aos que já lá estavam ([bases: Enum](../../../bases.md#enum-intenum-e-intflag)). Quem reage é quem lê o estado: o desenho, a IA e, mais tarde, o som. Medido: juntar eventos não cria objetos, porque o Python guarda as combinações já feitas.
- **`_award_point`** dá um ponto a um lugar. Um lugar que não existe dá `ValueError`. O marcador é um tuplo, que não se muda: faz-se um novo ([bases: Variáveis e type hints](../../../bases.md#variáveis-e-type-hints)).
- **O primeiro a chegar a `points_to_win` ganha, e a partida acaba nesse ponto.** Os pontos que vierem depois, mesmo no mesmo tick, já não contam. Assim, o vencedor é sempre o do primeiro ponto da vitória, e o marcador nunca passa de `points_to_win`, que cabe num byte.
- Numa primeira versão, os pontos seguintes contavam. Com `points_to_win` a 255, dois pontos no tick da vitória davam 256, que não cabe no byte, e o erro só aparecia mais tarde, ao fazer o estado. O teste `test_points_after_the_win_do_not_count` reproduz esse caso.
- **Sem `points_to_win`** (`None`), os pontos contam, mas nenhum acaba a partida.
- **Dois pontos de vitória no mesmo tick:** ganha o que o minijogo marcou primeiro, e a ordem é do minijogo. No hóquei não acontece, porque há um disco e no máximo um golo por tick. Um minijogo que percorresse os lugares sempre pela mesma ordem dava esses empates sempre ao lugar 0. Quando um minijogo puder ter pontos ao mesmo tempo, decide-os pelas suas regras.
- **Porque é que o `_award_point` entrou na base um PR antes das balizas?** Porque é contrato, e um contrato muda num PR à parte, lido pelos dois (ADR 0011, regra que o ADR 0023 mantém). A regra do ADR 0021 é que uma operação só entra na base quando um minijogo a usa: o primeiro uso é o `_score_goal` do hóquei, que veio no PR das balizas (`simulation.md`).

### `_remove_body` e `_landings`: bolas que caem e saem do mundo

**Problema:** na Pinta, cada disparo é uma bola que voa em arco e rebenta onde cai. O minijogo tem de saber que bolas chegaram ao chão neste passo, e de as tirar do mundo depois, sem ver o `PhysicsWorld`.

```python
    @final
    def _remove_body(self, body: Body) -> None:
        """Take a body out of the physics world, as the Pinta does with a ball once it has landed."""
        self._world.remove(body)

    @final
    def _landings(self) -> Sequence[Body]:
        """The bodies that reached the ground in the last `_step_physics` (ballistics, ficha; ADR
        0036), in a list the next step reuses. The minigame decides what a landing does."""
        return self._world.landings
```

- **`_landings`** dá as bolas que aterraram no último passo. O voo é da física: a altura muda com z'' = −g, e a bola aterra no instante certo ([`world.md`](../physics/world.md), ADR 0036). O que a aterragem faz é do minijogo: a Pinta pinta o chão, a petanca vai deixar a bola rolar.
- A lista é a do mundo, e o passo seguinte reutiliza-a: quem a quiser guardar copia-a. É a mesma regra dos contactos.
- **`_remove_body`** tira um corpo do mundo. Uma bola da Pinta que já pintou não serve para mais nada; se ficasse no mundo, chocava com os jogadores e pesava no teste de pares, que é O(n²) (P6 p.4).
- Sem estas duas, a Pinta tinha de ler o `_world` da base, que é privado, e o sandbox deixava de o ser. Entraram no mesmo PR de contrato que as do fim por tempo (ADR 0038).

### `_set_score` e `_end_match`: um marcador que desce e um fim por tempo

**Problema:** na Pinta não há golos. O marcador é a parte da arena que cada um pintou, e desce quando o outro pinta por cima. A partida não acaba quando alguém chega a um número: acaba quando o tempo chega aos 60 s, e pode acabar empatada.

```python
    @final
    def _set_score(self, first: int, second: int) -> None:
        """The score is now (`first`, `second`), for a score that is not counted point by point
        and may go down, like the Pinta's share of the area painted. It never ends the match.
        Once the match is over the score stays as it ended."""
        if not (0 <= first <= SCORE_MAX and 0 <= second <= SCORE_MAX):
            raise ValueError(f"scores must be in [0, {SCORE_MAX}], got {(first, second)}")
        if self._outcome is Outcome.PLAYING:
            self._score = (first, second)

    @final
    def _end_match(self) -> None:
        """End the match now, as the Pinta does when its time is up: the higher score wins, and
        level scores are a draw. From the next tick `_play` is not called. A match already over
        keeps its outcome."""
        if self._outcome is not Outcome.PLAYING:
            return
        first, second = self._score
        if first == second:
            self._outcome = Outcome.DRAW
        else:
            self._outcome = WON_BY[0] if first > second else WON_BY[1]
```

- **`_set_score`** substitui o marcador de uma vez, em vez de somar um ponto. Serve um marcador que é uma medida, e não uma contagem: a percentagem da arena pintada por cada um. Pode descer, e nunca acaba a partida.
- Fora do byte do marcador, dá `ValueError` logo ali, como o `_award_point`. Depois de a partida acabar, já não muda nada: o marcador fica como estava no fim, e é esse que o ecrã do fim mostra.
- **`_end_match`** é o apito final. Ganha quem tem mais; com o marcador igual, é **empate** (`Outcome.DRAW`, que entrou no `state.md` com esta operação). A partir do tick seguinte, o `update` já não chama o `_play`, como depois de uma vitória por pontos.
- **Quem conta o tempo é o minijogo**, e não a base. A Pinta conta os seus ticks e chama `_end_match` no último. A base não sabe que o fim é por tempo: só sabe acabar a partida pelo marcador. Assim, a mesma operação serve outro fim que não seja por tempo, e a base não ganha um relógio que só um minijogo usa.
- **Decide-se pelo marcador que se vê**, em percentagem inteira, e não pelo número exato de casas pintadas. Se o ecrã mostra 40% contra 40%, é empate, mesmo que um tenha mais duas casas. O ecrã nunca diz uma coisa e o resultado outra (ADR 0037).
- **Uma partida que já acabou fica como acabou.** Chamar `_end_match` depois de uma vitória por pontos não a muda para empate. O teste `test_ending_a_won_match_keeps_the_win` confirma-o.
- Estas duas operações entraram num PR de contrato só com elas, antes da Pinta, como manda o roadmap. O ADR 0021 já as tinha previsto.

## Números

Medido com o `measure_tick` a 2026-11-11, lado a lado com a versão anterior, no mesmo PC (mediana de 5 × 10 000 ticks, duas rondas):

| | Antes | Depois |
|---|---|---|
| Tick do hóquei | 64,9–66,3 µs | 64,9–65,9 µs |
| Memória temporária por tick | 664 bytes | 680 bytes |

- O tick ficou igual, dentro do ruído: 0,39% do frame de 60 FPS.
- O estado do hóquei ganhou um campo, o resultado. O marcador já lá estava, no corpo, e só mudou de lugar. Com o campo novo, cada estado passou de 80 para 88 bytes (`sys.getsizeof`). O resto dos 16 bytes vem de objetos temporários do tick, que não medimos um a um.
- A primeira versão tinha o marcador e o resultado como campos só por nome (`kw_only`), e dava 736 bytes por tick, contra os 680 da versão por posição. Ficou a por posição ([`state.md`](state.md)).
- O `@final` não entra nestas contas: o Python não o verifica a correr.

## Matéria usada

| Tópico | Slides | No código |
|---|---|---|
| Subclass Sandbox | P4 pp.28–29 | `Minigame`, o sandbox `_play` e as oito operações |
| Update Method | P4 pp.25–26 | `update`, chamado pelo game loop uma vez por tick |
| Herança contra componentes | P9 pp.7–8 | herança numa só camada; os componentes ficam para a Pinta |
| Física: passo e contactos | P6 | `_add_body` e `_step_physics` |
| Balística: aterragens | ficha da UC; ADR 0036 | `_landings` e `_remove_body` |

Fora dos slides: Template Method (comparado), genéricos (PEP 695), `__slots__`, `@final`.

## O que dizer na defesa

- **Subclass Sandbox:** "O `Minigame` é o Subclass Sandbox da P4. Dá a cada minijogo operações para o mundo da física, os eventos e o marcador, e cada minijogo escreve as regras no `_play` com elas. Só a base guarda o mundo, os eventos e o marcador, por isso uma mudança num deles muda um método, e não três minijogos. O `@final` impede um minijogo de redefinir esse contrato."
- **Fim da partida:** "A partida acaba de duas maneiras: por pontos, quando alguém chega aos pontos da vitória, como no hóquei; ou quando o minijogo chama o `_end_match`, como a Pinta aos 60 s, e aí ganha o maior marcador ou é empate. Depois disso o `_play` deixa de correr e o resultado vai no estado. É isso que o outro PC e o fluxo de ecrãs leem, e a revanche é um minijogo novo."
- **Herança:** "A herança fica numa só camada, uma base e os minijogos. A P9 avisa contra as cadeias de herança; os componentes ficam para o jogador da Pinta, que junta corpo, movimento, pintura e pontaria."

## Perguntas que o docente pode fazer

1. **Onde está o Subclass Sandbox?** No `Minigame`. O método sandbox é o `_play`, e as operações protegidas são `_add_body`, `_remove_body`, `_step_physics`, `_landings`, `_emit`, `_award_point`, `_set_score` e `_end_match`. O `HockeySimulation` escreve as regras do hóquei no `_play` só com elas.
2. **Qual é a diferença para o Template Method?** No Template Method, a base tem o algoritmo e a filha preenche passos. No Sandbox, é a filha que escreve o algoritmo, com as peças que a base lhe dá. O nosso `update` chama o `_play` como um Template Method, mas o que importa é que, dentro do `_play`, o minijogo só usa as operações da base.
3. **Porquê herança e não composição?** As duas resolvem o problema. Com composição, cada minijogo teria um objeto de partida (marcador, eventos) e um mundo da física, e falaria com os dois. Com a base, é o `update` da base que decide se o `_play` corre, por isso a regra do fim da partida está num só sítio; com composição, cada minijogo teria de a verificar. Além disso, é o padrão da matéria. O custo é cada minijogo ficar preso à base, por isso a herança fica numa só camada (ADR 0021).
4. **A base não vai crescer demais?** É o risco do padrão (fora dos slides: a P4 só dá a definição e o código). A regra é que uma operação só entra quando um minijogo a usa. Hoje há oito: quatro servem o hóquei, e o `_remove_body`, o `_landings`, o `_set_score` e o `_end_match` entraram para a Pinta.
5. **Porque é que a base não desenha nem toca sons, como o `play_sound` do slide?** Porque o minijogo é uma simulação pura (ADR 0008). Em rede, o outro PC não corre a simulação, mas tem de desenhar e tocar os mesmos sons. Por isso o desenho e o som saem do estado: o desenho lê-o, e o som vai reagir aos eventos.
6. **O que acontece depois de alguém ganhar?** O `_play` deixa de ser chamado e o mundo fica parado. Os estados continuam a sair, com o resultado, até o fluxo de ecrãs mudar para o fim. A revanche cria um minijogo novo.
7. **E se os dois chegarem à vitória no mesmo tick?** Ganha o primeiro ponto da vitória, pela ordem em que o minijogo os marca, e o outro já não conta. O teste `test_two_wins_in_one_tick_go_to_the_seat_that_scored_first` confirma-o nas duas ordens. No hóquei não acontece: há um disco, e no máximo um golo por tick.
8. **Porque é que um ponto depois da vitória não conta?** Porque a partida acaba no ponto da vitória. Assim, o marcador nunca passa dos pontos para ganhar e cabe sempre no seu byte. Quando contava, um marcador de 256 só dava erro mais tarde, ao fazer o estado.
9. **Porque é que o marcador está na base e não no hóquei?** Porque os três minijogos têm marcador e vencedor, e o outro PC tem de saber pelo estado que a partida acabou; por isso vai no cabeçalho (`state.md`). O hóquei e a petanca acabam por pontos (5 cada, `design.md`). A Pinta acaba aos 60 s, com a maior área pintada: usa o `_set_score`, um marcador que também desce (a percentagem cabe num byte), e o `_end_match`, que acaba a partida e pode dar empate (ADR 0037).
10. **Porque é que é a Pinta que conta o tempo, e não a base?** Porque a base só precisa de saber acabar a partida; quando, é uma regra do minijogo. Com um relógio na base, o hóquei e a petanca levavam um campo que não usam. A Pinta conta os ticks e chama o `_end_match` no último.
11. **Com 40% contra 40% e casas diferentes, quem ganha?** Ninguém: é empate. O `_end_match` decide pelo marcador, que é o que os dois jogadores veem. Decidir pelas casas escondidas dava um vencedor que o ecrã não explica (ADR 0037).
12. **Quanto custou?** Nada no tempo do tick, medido lado a lado: ~65 µs antes e depois. Na memória temporária, 16 bytes por tick (680 contra 664). O estado ganhou um campo, o resultado: 8 bytes por estado.
13. **O que impede um minijogo de redefinir o `update`, ou de pôr o marcador a zeros no `_snapshot`?** O `update` e as operações são `@final`, e o Pyright recusa quem os redefinir. O `_snapshot` tem de ser escrito por cada minijogo; no hóquei, o teste `test_the_state_shows_the_score_and_the_end_of_the_match` confirma que o marcador e o resultado da base chegam ao estado.
14. **O hóquei muda a velocidade dos tacos e a posição no `confine`. Isso não fura o sandbox?** Não. A base guarda o mundo da física e é ela que o avança. Os corpos são dados do hóquei, com a API do ADR 0008; mudar-lhes a velocidade é uma regra do hóquei.

Testes: [`tests/test_minigame.py`](../../tests/test_minigame.md).
