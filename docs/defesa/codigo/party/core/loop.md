# `party/core/loop.py`

**Em resumo:** este é o coração do motor, o **game loop** (ciclo de jogo). Mede quanto tempo real passou, corta-o em fatias iguais de 1/60 s (os ticks) e, em cada fatia, pede comandos aos jogadores, avança o minijogo e guarda a fotografia que resulta. Guarda sempre as duas últimas fotografias, para o desenho mostrar movimento suave entre elas. Não usa pygame: a janela e o desenho estão em `party/app.py`, e esta parte testa-se sem janela.

## A ideia, sem código

Pensa num comboio que tem de passar numa estação a cada 16,7 milissegundos, faça o tempo que fizer lá fora. O ecrã do PC não é certinho: às vezes um frame demora 7 ms, outras vezes 33 ms. Se o jogo avançasse "um passo por frame", andava mais depressa num PC rápido e mais devagar num lento.

A solução é um **mealheiro de tempo** (o acumulador). Cada frame mete lá o tempo que demorou; o jogo tira moedas de 16,7 ms enquanto houver, e cada moeda é um tick. O que sobra fica para o frame seguinte. Assim, o jogo dá exatamente 60 ticks por segundo, com o ecrã a 30, a 60 ou a 144 imagens por segundo.

Na matéria, junta três padrões da P4: **Game Loop** (p.24), **Update Method** (pp.25–26) e **Double Buffer** (p.23). As decisões estão no ADR 0009.

## O código, bloco a bloco

### Importações e constantes

**Problema:** o loop precisa de falar com os jogadores e com o minijogo, e de saber quanto dura um tick.

```python
from collections.abc import Sequence
from typing import Any, Protocol

from party.core.commands import PlayerIntent
from party.core.controller import Controller
from party.core.state import State

NANOSECONDS_PER_SECOND: int = 1_000_000_000
TICK_RATE: int = 60  # simulation ticks per second (design.md)
TICK_NS: int = NANOSECONDS_PER_SECOND // TICK_RATE
MAX_FRAME_NS: int = 250_000_000  # a longer frame (alt-tab, dragging the window) counts as this
```

- **Sem pygame.** As regras do `CLAUDE.md` pedem a lógica em Python puro, com testes, e o loop é lógica: decide quantos ticks correr e por que ordem.
- **O tempo conta-se em nanossegundos inteiros** ([bases: Tempo em nanossegundos](../../../bases.md#tempo-em-nanossegundos)). Um tick dura `1_000_000_000 // 60 = 16 666 666` ns.
  - A divisão inteira (`//`) corta 0,67 ns a cada tick (1/60 s são 16 666 666,67 ns). Dá 40 ns por segundo de jogo: nada que se veja.
  - O relógio e a física usam o mesmo tick cortado, por isso o tempo de jogo e o tempo real não se afastam.
- **`MAX_FRAME_NS`** é 0,25 s, o mesmo valor do artigo de onde vem a técnica (ver o `FixedStep`). Um frame mais longo do que isso conta como 0,25 s.
- O `_` dentro dos números (`1_000_000_000`) é só para se ler melhor; o Python ignora-o.

### `FixedStep`: o mealheiro de tempo (acumulador)

**Problema:** o ecrã produz frames de duração irregular, mas a simulação precisa de passos todos iguais.

```python
class FixedStep:
    """Fixed timestep with an accumulator (not in the slides): real time goes in, whole ticks come
    out, and the remainder waits for the next frame. Time is counted in integer nanoseconds,
    so the sum never drifts the way a float sum does."""

    __slots__ = ("_tick_ns", "_max_frame_ns", "_accumulator_ns", "_paused")

    def __init__(self, tick_ns: int = TICK_NS, max_frame_ns: int = MAX_FRAME_NS) -> None:
        if tick_ns <= 0:
            raise ValueError(f"tick_ns must be positive, got {tick_ns}")
        if max_frame_ns < tick_ns:
            raise ValueError(f"max_frame_ns must be at least one tick, got {max_frame_ns}")
        self._tick_ns: int = tick_ns
        self._max_frame_ns: int = max_frame_ns
        self._accumulator_ns: int = 0
        self._paused: bool = False
```

- **O que a P4 diz:** o diagrama da p.24 mostra o ciclo: ler o input, atualizar o jogo, desenhar, e um relógio antes de recomeçar.
- **O que vem do livro que a P4 segue** (p.2: Robert Nystrom, *Game Programming Patterns*, capítulo "Game Loop", https://gameprogrammingpatterns.com/game-loop.html): as três exigências de um game loop.
  1. Processar o input sem esperar por ele.
  2. Controlar o ritmo pelo tempo que passa.
  3. Separar o avanço do tempo de jogo do input e da velocidade do processador.
- **O que não está nos slides:** como se faz a terceira com a física em passo fixo. A técnica usada é a do **acumulador**, que está no mesmo capítulo do Nystrom (secção "Play catch up") e em Glenn Fiedler, "Fix Your Timestep!" (2004), https://gafferongames.com/post/fix_your_timestep/.
- **A ideia:** o ecrã produz tempo (cada frame demora o que demora) e a simulação consome-o em fatias iguais. O que sobra de um frame fica no acumulador para o seguinte.
- **Porquê inteiros e não `float`:** somar 1/60 em `float` milhares de vezes acumula erros de arredondamento, e um tick podia "escorregar" para o frame seguinte sem razão. Com inteiros, a soma é exata. O teste `test_fast_display_runs_zero_or_one_tick_and_loses_no_time` mostra que, ao fim de 1440 frames, nenhum tempo se perdeu nem se inventou. Não prova que os inteiros são melhores: um acumulador em `float` também podia passar nele.
- **`__slots__`** fixa os atributos da classe, como o `slots=True` das dataclasses ([bases: Dataclasses](../../../bases.md#dataclasses)): menos memória e erro se alguém escrever um nome errado.
- Um tick de 0 ns, ou um limite menor do que um tick, não fazem sentido e dão `ValueError`.

### `dt`, `alpha` e `paused`

**Problema:** a física precisa de saber quanto tempo dura um passo, e o desenho precisa de saber "onde estamos" entre dois ticks.

```python
    @property
    def dt(self) -> float:
        """Seconds per tick, the dt the physics steps with."""
        return self._tick_ns / NANOSECONDS_PER_SECOND

    @property
    def alpha(self) -> float:
        """How far real time is between the last tick and the next one, in [0, 1)."""
        return self._accumulator_ns / self._tick_ns
```

- `@property` faz um método ler-se como um campo: `step.dt`, sem parênteses ([bases: property](../../../bases.md#da-classe-e-não-do-objeto-classvar-classmethod-property-self)).
- **`dt`** ("delta time", o intervalo de tempo) é o que a física recebe: sempre o mesmo valor, 0,016666666 s.
- **`alpha`** é o que sobra no mealheiro, em frações de tick. Se sobraram 4 ms de um tick de 16,7 ms, `alpha` é 0,25: o tempo real vai a um quarto do caminho entre o último tick e o próximo. O desenho usa-o para interpolar (ver `GameLoop.alpha`, mais abaixo).

### `advance`: meter um frame no mealheiro

**Problema:** a cada frame, é preciso saber quantos ticks correr agora.

```python
    def advance(self, frame_ns: int) -> int:
        """Add one frame of real time; returns how many ticks to run now."""
        if frame_ns < 0:
            raise ValueError(f"frame_ns must not be negative, got {frame_ns}")
        if self._paused:
            return 0
        self._accumulator_ns += min(frame_ns, self._max_frame_ns)
        ticks, self._accumulator_ns = divmod(self._accumulator_ns, self._tick_ns)
        return ticks
```

- O tempo do frame entra no acumulador. O `divmod` faz duas contas de uma vez: quantos ticks inteiros cabem (a divisão inteira) e o que sobra (o resto).
- **Exemplos:** a 60 Hz, cada frame dá 1 tick. A 144 Hz, uns frames dão 0 e outros 1. A 30 Hz, cada frame dá 2. O resultado do jogo é o mesmo nos três casos, porque cada tick tem o mesmo `dt`.
- **O `min` com `MAX_FRAME_NS`** limita o tempo que um frame pode trazer. Serve para duas coisas:
  - **Janela parada.** Arrastar a janela, um breakpoint ou um engasgo de 5 s do PC davam, sem limite, 300 ticks de uma vez: o jogo saltava 5 s num só frame. Com o limite, entram no máximo 0,25 s: 15 ticks, ou 16 se já houver quase um tick no acumulador. O jogo fica um pouco atrás do relógio, o que não se nota.
  - **Espiral da morte.** Se um tick custasse mais tempo real do que os 16,7 ms que simula, cada frame deixava mais tempo por simular do que o anterior, e o loop nunca recuperava: o jogo congelava. Com o limite, a dívida não cresce sem fim e o jogo abranda em vez de congelar. Com 4 µs por tick, estamos muito longe disso.
- **Um frame negativo** quereria dizer um relógio que andou para trás. O `perf_counter_ns` não deixa que isso aconteça, mas um erro nosso podia, e diz-se com um erro.

### `pause` e `resume`

**Problema:** quando o jogo pausa (alt-tab), o tempo que passa em pausa não pode ser simulado depois de uma vez.

```python
    def pause(self) -> None:
        self._paused = True

    def resume(self) -> None:
        """Start again from a whole tick: time spent paused is never simulated. Without a pause
        before it, it does nothing."""
        if not self._paused:
            return
        self._paused = False
        self._accumulator_ns = 0
```

- **Em pausa**, o `advance` devolve sempre 0: o jogo congela, mas o desenho continua.
- **No regresso, o mealheiro vai a zero.** Sem isso, a primeira chamada depois da pausa traria o tempo todo da pausa (cortado a 0,25 s, mas mesmo assim uma rajada de 15 ou 16 ticks).
- **Um `resume` sem pausa antes não faz nada.** Sem esta guarda, apagava o resto do acumulador. E acontece: o ecrã do jogo chama o `resume` sempre que entra, também numa partida nova, que nunca esteve em pausa ([`match.md`](../screens/match.md)). Assim, o `enter` do jogo faz sempre o mesmo, venha de onde vier. A proteção fica no próprio loop, e não em quem o chama.

### `Simulation`: o contrato do Update Method

**Problema:** o loop tem de avançar qualquer minijogo (hóquei, Pinta, petanca) sem saber o que cada um faz.

```python
class Simulation[S: State[Any]](Protocol):
    """A minigame as the loop sees it (Update Method, P4 pp.25-26): the loop does not know what
    the minigame does, only that `update` simulates one tick."""

    def initial_state(self) -> S:
        """The tick-0 state, made before the first update."""
        ...

    def update(self, tick: int, intents: Sequence[PlayerIntent], dt: float) -> S:
        """Simulate `tick` with each player's intent, in seat order, and return its state."""
        ...
```

- **Update Method (P4 p.25):** cada objeto tem um `update` que simula um passo do seu comportamento, e o loop chama-o em todos sem saber o que cada um faz. Como um maestro que dá a entrada a cada músico sem saber tocar os instrumentos.
- **Dois níveis do mesmo padrão:** o loop chama o `update` do minijogo, e o minijogo chama o `update` de cada taco (ver `../minigames/hockey/simulation.md`).
- **O que entra e o que sai:** o `update` recebe o tick, as intenções dos jogadores (uma por lugar, pela ordem dos controladores) e o `dt`, e devolve o `State` desse tick. Os dados entram por argumento e o estado sai pelo retorno. Pela P3 p.9, é **stamp coupling**: o minijogo recebe as intenções inteiras e usa só uma parte (o hóquei lê 2 dos 6 campos), e o loop, do `State` que volta, só lê o `tick` para o conferir. O slide não ordena os tipos; na ordem clássica, o stamp vem logo a seguir ao data coupling, ainda entre os mais fracos. O loop é dono das intenções; o minijogo só as lê.
- **`initial_state`** dá a fotografia do tick 0, para os controladores terem um estado no primeiro `poll`, como promete o `Controller`.
- **`[S: State[Any]]`** torna o contrato genérico ([bases: Genéricos](../../../bases.md#genéricos)): o `HockeySimulation` é um `Simulation[HockeyState]`, e o loop sabe que lhe sai um `HockeyState`.
- É um **`Protocol`**, como o `Controller`: o minijogo cumpre-o sem herdar de nada ([bases: Protocol](../../../bases.md#protocol-contrato-sem-herança)).

### `GameLoop`: o loop

**Problema:** alguém tem de juntar as peças (o mealheiro, os jogadores, o minijogo) e guardar as duas últimas fotografias para o desenho.

```python
class GameLoop[S: State[Any]]:
    """Game Loop (P4 p.24): each tick asks the controllers for commands, applies them and updates
    the simulation. The last two states are a Double Buffer (P4 p.23): readers see `previous` and
    `current`, finished and immutable, while the next one is made; the swap is a reference."""

    __slots__ = (
        "_simulation", "_controllers", "_step", "_intents", "_previous", "_current", "_frame_states",
    )

    def __init__(
        self, simulation: Simulation[S], controllers: Sequence[Controller[S]], step: FixedStep
    ) -> None:
        self._simulation: Simulation[S] = simulation
        self._controllers: tuple[Controller[S], ...] = tuple(controllers)
        self._step: FixedStep = step
        self._intents: tuple[PlayerIntent, ...] = tuple(PlayerIntent() for _ in self._controllers)
        self._current: S = simulation.initial_state()
        self._previous: S = self._current
        self._frame_states: list[S] = []
```

- **O loop recebe as peças de fora:** a simulação, um controlador por jogador e o `FixedStep`. Não cria nenhuma delas: quem monta o jogo escolhe (teclado, IA ou rede; hóquei ou outro minijogo).
  - Chama-se **injeção de dependências** e não vem dos slides. Em palavras simples: em vez de o loop ir buscar as peças, entregam-lhas.
  - É o que deixa os testes usar uma simulação e controladores falsos.
- **Cada controlador ganha a sua `PlayerIntent`**, criada uma vez e reutilizada em todos os ticks (sem criar objetos novos a cada tick).
- **`_previous` e `_current`** começam iguais, na fotografia do tick 0.
- **Double Buffer (P4 p.23):** no slide há dois buffers: escreve-se no de trás enquanto o da frente é lido, e no fim trocam. Aqui, os "buffers" são as duas últimas fotografias.
  - Como cada `State` é imutável, quem lê `previous` e `current` nunca vê uma a meio.
  - A troca é só mudar duas referências (duas setas a apontar para objetos diferentes).
  - A diferença para o slide: o buffer de trás não se reutiliza; cada tick faz um `State` novo. O custo está medido no fim.

### As propriedades: o que o desenho e o som leem

**Problema:** o desenho e o som precisam de ler as fotografias sem poderem mexer no loop.

```python
    @property
    def previous(self) -> S:
        return self._previous

    @property
    def current(self) -> S:
        return self._current

    @property
    def alpha(self) -> float:
        """Where to draw between `previous` (0) and `current` (1)."""
        return self._step.alpha

    @property
    def paused(self) -> bool:
        return self._step.paused

    @property
    def frame_states(self) -> Sequence[S]:
        """Every state made in the last frame, oldest first, so no tick's events are missed. The
        list is reused on the next frame: copy it to keep it."""
        return self._frame_states
```

- **Interpolação:** o desenho lê `previous`, `current` e `alpha`, e desenha cada coisa em `previous + (current − previous) × alpha`. Em palavras simples: se o disco estava em 100 e está em 110, e já vamos a um quarto do caminho para o próximo tick, desenha-se em 102,5.
  - Com isto, a 144 Hz o disco anda um bocadinho em cada frame, mesmo nos frames sem tick. Sem interpolação, ficava parado num frame e saltava no seguinte (micro-solavancos).
  - **O preço:** o que se vê está sempre entre o penúltimo e o último tick, ou seja, até 16,7 ms atrás da simulação. Num jogo local não se nota. Em rede, o PC que não é anfitrião interpola da mesma maneira os estados que recebe, mas desenha 3 ticks atrás do mais recente, para um estado perdido não se notar (ADR 0027, [explicação](../net/remote_state.md)).
- **`frame_states`** resolve um problema que a interpolação traz. Se num frame correrem 2 ticks e o golo acontecer no primeiro, o `current` já é o segundo, sem o bit do golo, e o som perdia o golo. Por isso o loop guarda todas as fotografias do frame, e quem toca sons percorre-as todas.
  - A lista é a mesma em todos os frames (esvazia-se e volta a encher), para não criar uma lista nova por frame, como os contactos do `PhysicsWorld.step`.
- **Porque não juntar os eventos com `|` no loop, como a rede faz?** Porque o loop teria de conhecer o tipo dos eventos (`HockeyEvent`) e o tipo do estado ao mesmo tempo, presos um ao outro (`GameLoop[E, S: State[E]]`). As regras de tipos do Python não deixam que um parâmetro de tipo seja limitado por outro, e o Pyright recusa. Com a lista, o tipo mantém-se e nenhum evento se perde (ADR 0009).

### `advance`, `pause` e `resume` do loop

**Problema:** a `app.py` precisa de um só botão por frame: "passou este tempo, faz o que tens a fazer".

```python
    def advance(self, frame_ns: int) -> int:
        """Run the ticks one frame of real time is worth; returns how many ran."""
        ticks = self._step.advance(frame_ns)
        self._frame_states.clear()
        for _ in range(ticks):
            self._run_tick()
        return ticks

    def pause(self) -> None:
        self._step.pause()

    def resume(self) -> None:
        """With the accumulator back at 0, drawing restarts at `current`, not a tick behind it.
        Without a pause before it, it does nothing."""
        if not self._step.paused:
            return
        self._step.resume()
        self._previous = self._current
```

- **`advance`** é chamado uma vez por frame pela `app.py`: pergunta ao `FixedStep` quantos ticks cabem e corre-os, um a um.
- **No `resume`, o `alpha` volta a 0** (o mealheiro foi a zero). Se `previous` ficasse no tick anterior, o desenho recuava um tick no primeiro frame depois da pausa. Pôr `previous = current` faz o desenho recomeçar onde parou. Sem pausa antes, não faz nada, como o `FixedStep`.

### `_run_tick`: um tick, passo a passo

**Problema:** é aqui que um tick acontece de verdade: input, atualização e troca de fotografias.

```python
    def _run_tick(self) -> None:
        tick = self._current.tick + 1
        for controller, intent in zip(self._controllers, self._intents):
            for command in controller.poll(tick, self._current):
                command.execute(intent)
        state = self._simulation.update(tick, self._intents, self._step.dt)
        if state.tick != tick:
            raise RuntimeError(f"simulation returned tick {state.tick} for tick {tick}")
        self._previous, self._current = self._current, state
        self._frame_states.append(state)
        for intent in self._intents:
            intent.clear_edges()
```

É o "process input → update game" da P4 p.24, tick a tick. O "render" fica de fora, uma vez por frame, na `app.py`.

1. **Que tick é este:** o da última fotografia mais um.
2. **Input:** o `zip` anda pelos controladores e pelas intenções aos pares (o primeiro controlador com a primeira intenção, e assim por diante). Cada controlador recebe o número do tick e a última fotografia, e devolve comandos. Cada comando escreve na intenção do seu jogador (Command, P4 pp.3–7).
3. **Update:** o minijogo lê as intenções e devolve a fotografia nova.
4. **Verificação:** o tick da fotografia tem de ser o que se pediu. Uma simulação que se enganasse dessincronizava o tick dos comandos e o da fotografia, o que no M2 estragava a rede sem dar erro. Assim falha logo (teste `test_simulation_with_the_wrong_tick_is_caught`).
5. **Troca:** a atual passa a anterior e a nova passa a atual. É o swap do Double Buffer, numa linha (`a, b = b, c` troca as duas ao mesmo tempo).
6. **A fotografia entra na lista do frame**, para o som não perder eventos.
7. **`clear_edges`** apaga o `released` de cada intenção: um lançamento vale para um tick, não para todos.

O `zip` e as listas que o `poll` devolve são objetos novos por tick. Estão medidos abaixo e não pesam.

## Números

Com `python -m tools.measure_tick`, no portátil do Joaquim, sem pygame, a 1 nov, com o hóquei de então:

- Um tick do hóquei, com o loop, os controladores (teclado e IA), a simulação e o `State`, demorava **4,4 µs** (microssegundos, milionésimos de segundo). Era 0,03% dos 16,6 ms de um frame a 60 FPS. A 2026-10-31, antes dos controladores, eram 4,0 µs.
- O pico de memória temporária era de **648 bytes** por tick.
- Depois de 10 000 ticks ficavam retidos **0,5 KiB**: não há fuga de memória.
- Hoje, com os três minijogos completos, os números estão na tabela do README («O jogo hoje»): o tick do hóquei leva 139,6 a 143,2 µs (até 0,86% do frame), com 712 bytes temporários, e ficam retidos 15,2 KiB, que não crescem com o número de ticks.
- Conclusão: a cópia de um `State` por tick não precisa de ser otimizada.

## Matéria usada

| Tópico | Slides | No código |
|---|---|---|
| Game Loop: o ciclo input, update, render | P4 p.24 | `GameLoop.advance`, `_run_tick`, `FixedStep` |
| Update Method | P4 pp.25–26 | `Simulation.update`, chamado uma vez por tick |
| Double Buffer | P4 p.23 | `previous` e `current`, trocados por referência |
| Command | P4 pp.3–7 | `poll` e `execute` em cada tick |
| Stamp coupling | P3 p.9 | as intenções inteiras por argumento, e o minijogo usa uma parte |

Fora dos slides: as três exigências do game loop (não bloquear, ritmo, tempo de jogo separado do real), o acumulador e a interpolação, do livro que a P4 segue (Nystrom, capítulo "Game Loop") e de Fiedler ("Fix Your Timestep!", 2004); a espiral da morte, o tempo em inteiros, a injeção de dependências, os genéricos (PEP 695) e o `Protocol` (PEP 544).

## O que dizer na defesa

- **Game Loop com passo fixo:** "O loop mede o tempo real de cada frame e mete-o num acumulador. Tira fatias de 1/60 s enquanto houver, e cada fatia é um tick com o mesmo dt. Assim, o jogo dá o mesmo resultado a 30 ou a 144 FPS. O ciclo é o da P4 p.24; o acumulador vem do livro que a P4 segue, o Nystrom, e do Fiedler."
- **Proteções:** "Um frame conta no máximo 0,25 s. Isso evita a espiral da morte e uma rajada de ticks depois de a janela parar. Na pausa os ticks param, e no regresso o acumulador volta a zero."
- **Update Method e Double Buffer:** "O loop chama o `update` do minijogo sem saber o que ele faz: é o Update Method. Guarda as duas últimas fotografias, imutáveis, e troca-as por referência: é o Double Buffer. O desenho interpola entre as duas para não haver solavancos, à custa de ver o jogo até um tick atrás."

## Perguntas que o docente pode fazer

1. **Porque passo fixo, e não multiplicar a velocidade pelo dt de cada frame?** Com passo variável, um PC lento dava passos maiores: o disco atravessava paredes mais vezes e os dois PCs, em rede, simulavam coisas diferentes. Com passo fixo, a física dá o mesmo resultado a 30 ou a 144 FPS, e a deteção contínua (P6 pp.17–18) trabalha sempre com o mesmo intervalo.
2. **O que é o acumulador?** Uma conta do tempo real que ainda não foi simulado. Cada frame junta o seu tempo, e o loop tira fatias de 1/60 s enquanto houver. O que sobra espera pelo frame seguinte.
3. **E se o PC for lento demais e não conseguir 60 ticks por segundo?** Isso é a espiral da morte: se um tick custasse mais do que os 16,7 ms que simula, a dívida de tempo crescia a cada frame. O limite de 0,25 s por frame corta-a (15 ou 16 ticks por frame, no máximo), e o jogo abranda em vez de congelar. Com 4 µs por tick isso não nos acontece; o que acontece é a janela parar (arrastada, num breakpoint), e aí o limite evita uma rajada de centenas de ticks.
4. **Porque é que o desenho interpola, e o que custa?** Para não haver solavancos quando o ecrã não vai a 60 Hz. O custo é ver o jogo até um tick atrás, cerca de 17 ms.
5. **Onde está o Double Buffer?** Em dois sítios. No loop, as duas últimas fotografias: a simulação faz a próxima enquanto o desenho lê as duas anteriores, imutáveis, e a troca é uma referência. No ecrã, o `pygame.display.flip()` da `app.py` (ver `app.md`).
6. **Onde está o Update Method?** No `Simulation.update`, que o loop chama uma vez por tick sem saber o que o minijogo faz. Dentro do hóquei, o minijogo chama o `update` de cada taco.
7. **Porque é que o tempo está em nanossegundos inteiros?** Porque somar `float`s acumula erro de arredondamento. Com inteiros, ao fim de 10 s a 144 Hz o número de ticks é exatamente o que o tempo vale (há um teste para isso).
8. **Como é que um golo não se perde quando correm dois ticks num frame?** O loop guarda as fotografias de todos os ticks do frame em `frame_states`, e o som percorre-as todas.
9. **O que acontece na pausa?** Os ticks param, o desenho continua, e no regresso o acumulador volta a zero para não haver uma rajada de ticks.
10. **Porque é que o loop recebe a simulação e os controladores em vez de os criar?** É injeção de dependências: quem monta o jogo escolhe as peças (teclado ou rede, hóquei ou Pinta), e os testes usam peças falsas sem janela nem rede.
