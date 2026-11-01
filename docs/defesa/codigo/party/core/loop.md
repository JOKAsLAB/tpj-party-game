# `party/core/loop.py`

O game loop sem pygame: transforma tempo real em ticks de duração fixa, pede comandos aos controladores, avança a simulação e guarda os dois últimos estados para o desenho. Junta três padrões da P4: Game Loop (p.24), Update Method (pp.25–26) e Double Buffer (p.23). A janela, os eventos do pygame e o desenho estão em `party/app.py`; aqui fica só a parte que se testa sem janela. Decisões no ADR 0009.

## O código, bloco a bloco

### Importações e constantes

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

- O módulo não importa o pygame. As regras do `CLAUDE.md` pedem lógica em Python puro, com testes, e o loop é lógica: decide quantos ticks correr e por que ordem.
- O tempo conta-se em nanossegundos inteiros. Um tick dura `1_000_000_000 // 60 = 16 666 666` ns. A divisão inteira corta 0,67 ns a cada tick (1/60 s são 16 666 666,67 ns), o que dá 40 ns por segundo de jogo: nada que se veja. O relógio e a física usam o mesmo tick cortado, por isso o tempo de jogo e o tempo real não se afastam.
- `MAX_FRAME_NS` é 0,25 s, o mesmo valor do artigo de onde vem a técnica (ver o `FixedStep`). Um frame mais longo conta como 0,25 s.

### `FixedStep`: o acumulador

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

- O diagrama da P4 p.24 mostra o ciclo: ler o input, atualizar o jogo, desenhar, e um relógio antes de recomeçar. As três exigências de um game loop vêm do livro que a P4 diz seguir (p.2), Robert Nystrom, *Game Programming Patterns*, capítulo "Game Loop" (https://gameprogrammingpatterns.com/game-loop.html): processar o input sem esperar por ele, controlar o ritmo pelo tempo que passa, e separar o avanço do tempo de jogo do input e da velocidade do processador. O slide não diz como se faz a terceira com a física em passo fixo. A técnica usada aqui é a do acumulador, que está no mesmo capítulo do Nystrom (secção "Play catch up") e em Glenn Fiedler, "Fix Your Timestep!" (2004), https://gafferongames.com/post/fix_your_timestep/. Está fora dos slides.
- A ideia: o ecrã produz tempo (cada frame demora o que demora) e a simulação consome-o em fatias iguais. O que sobra de um frame fica no acumulador para o seguinte.
- Porquê inteiros e não `float`: somar 1/60 em `float` milhares de vezes acumula erro de arredondamento, e um tick podia "escorregar" para o frame seguinte sem razão. Com inteiros a soma é exata. O teste `test_fast_display_runs_zero_or_one_tick_and_loses_no_time` prova que, ao fim de 1440 frames, nenhum tempo se perdeu nem se inventou. Não prova que os inteiros são melhores: um acumulador em `float` também podia passar nele.
- Um tick de 0 ns ou um limite menor do que um tick não fazem sentido e dão `ValueError`.

### `dt`, `alpha` e `paused`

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

- `dt` é o que a física recebe: sempre o mesmo valor, 0,016666666 s.
- `alpha` é o resto do acumulador em frações de tick. Se sobraram 4 ms de um tick de 16,7 ms, `alpha` é 0,25: o tempo real vai a um quarto do caminho entre o último tick e o próximo. O desenho usa-o para interpolar (ver `GameLoop.alpha`).

### `advance`: um frame de tempo real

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

- O frame entra no acumulador, e o `divmod` dá ao mesmo tempo quantos ticks inteiros cabem e o que sobra.
- A 60 Hz, cada frame dá 1 tick. A 144 Hz, uns frames dão 0 e outros 1. A 30 Hz, cada frame dá 2. O resultado do jogo é o mesmo nos três casos, porque cada tick tem o mesmo `dt`.
- O `min` com `MAX_FRAME_NS` limita o tempo que um frame pode trazer. Serve para duas coisas:
  - **Janela parada.** Arrastar a janela, um breakpoint ou um engasgo do PC de 5 s davam, sem limite, 300 ticks de uma vez: o jogo saltava 5 s num só frame. Com o limite entram no máximo 0,25 s, ou seja 15 ticks, ou 16 se já houver quase um tick no acumulador. O jogo fica um pouco atrás do relógio, o que não se nota.
  - **Espiral da morte.** Se um tick custasse mais tempo real do que os 16,7 ms que simula, cada frame deixava mais tempo por simular do que o anterior, e o loop nunca recuperava. Com o limite, a dívida não cresce sem fim e o jogo abranda em vez de congelar. Com 4 µs por tick estamos longe disso.
- Um frame negativo quer dizer um relógio que andou para trás. O `perf_counter_ns` não deixa que isso aconteça, mas um erro nosso podia, e diz-se.

### `pause` e `resume`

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

- Em pausa, o `advance` devolve sempre 0: o jogo congela, mas o desenho continua.
- Um `resume` sem pausa antes não faz nada. Sem esta guarda, apagava o resto do acumulador a meio do jogo. Pode acontecer: o sistema manda um `WINDOWFOCUSGAINED` ao abrir a janela, sem ter havido perda de foco. O contrato fica protegido no próprio loop, e não em quem o chama.
- No regresso, o acumulador vai a zero. Sem isso, a primeira chamada depois da pausa traria o tempo todo da pausa (cortado a 0,25 s, mas mesmo assim 15 ou 16 ticks de rajada).

### `Simulation`: o contrato do Update Method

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

- Update Method (P4 p.25): cada objeto tem um `update` que simula um frame do seu comportamento, e o loop chama-o em todos sem saber o que cada um faz. Aqui o loop chama o `update` do minijogo, e o minijogo chama o `update` de cada taco (ver `party/minigames/hockey/simulation.md`). São dois níveis do mesmo padrão.
- O `update` recebe o tick, as intenções dos jogadores (uma por lugar, pela ordem dos controladores) e o `dt`, e devolve o `State` desse tick. Os dados entram por argumento e o estado sai pelo retorno: é data coupling (P3 p.9), o mais fraco. O loop é dono das intenções; o minijogo só as lê.
- `initial_state` dá o estado do tick 0, para os controladores terem um estado no primeiro `poll`, como promete o `Controller`.
- `[S: State[Any]]` faz o contrato genérico no estado: o `HockeySimulation` é um `Simulation[HockeyState]`, e o loop sabe que lhe sai um `HockeyState`.
- É um `Protocol`, como o `Controller`: o minijogo cumpre-o sem herdar de nada.

### `GameLoop`: o loop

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

- O loop recebe a simulação, um controlador por jogador e o `FixedStep`. Não cria nenhum deles: quem monta o jogo escolhe (teclado, IA ou rede; hóquei ou outro minijogo). Isto é injeção de dependências, fora dos slides, e é o que deixa os testes usar uma simulação e controladores falsos.
- Cada controlador ganha a sua `PlayerIntent`, criada uma vez e reutilizada em todos os ticks.
- `_previous` e `_current` começam iguais, no estado do tick 0.
- O Double Buffer da P4 p.23 tem dois buffers: escreve-se no de trás enquanto o da frente é lido, e no fim trocam. Aqui, os "buffers" são os dois últimos estados. Como cada `State` é imutável, quem lê `previous` e `current` nunca vê um a meio, e a troca é só mudar duas referências. A diferença para o slide é que o buffer de trás não se reutiliza: cada tick faz um `State` novo (o custo está medido no fim).

### As propriedades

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

- O desenho lê `previous`, `current` e `alpha`, e desenha `previous + (current − previous) × alpha`. Com isto, a 144 Hz o disco anda um bocadinho em cada frame, mesmo nos frames sem tick. Sem interpolação, ficava parado num frame e saltava no seguinte (micro-solavancos).
- O preço: o que se vê está sempre entre o penúltimo e o último tick, ou seja, até 16,7 ms atrás da simulação. Num jogo local não se nota. No M2, o PC que não é anfitrião recebe estados a 30 por segundo e interpola entre eles da mesma maneira.
- `frame_states` resolve um problema que a interpolação traz. Se num frame correrem 2 ticks e o golo acontecer no primeiro, o `current` já é o segundo, sem o bit do golo. O som perdia o golo. Por isso o loop guarda todos os estados do frame, e quem toca sons percorre-os todos. A lista é a mesma em todos os frames (esvazia-se e volta a encher), como os contactos do `PhysicsWorld.step`.
- Porque não juntar os eventos com `|` no loop, como a rede faz? Porque o loop teria de conhecer o tipo dos eventos (`HockeyEvent`) e o tipo do estado ao mesmo tempo, preso um ao outro (`GameLoop[E, S: State[E]]`). As regras de tipos do Python não deixam que um parâmetro de tipo seja limitado por outro, e o pyright recusa. Com a lista, o tipo mantém-se e nenhum evento se perde (ADR 0009).

### `advance`, `pause` e `resume`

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

- `advance` é chamado uma vez por frame pela `app.py`: pergunta ao `FixedStep` quantos ticks cabem e corre-os.
- No `resume`, o `alpha` volta a 0. Se `previous` ficasse no tick anterior, o desenho recuava um tick no primeiro frame depois da pausa. Pôr `previous = current` faz o desenho recomeçar onde parou. Sem pausa antes, não faz nada, como o `FixedStep`.

### `_run_tick`: um tick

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

- É o "process input → update game" da P4 p.24, tick a tick. O "render" fica fora, uma vez por frame, na `app.py`.
- **Input:** cada controlador recebe o número do tick e o último estado, e devolve comandos. Cada comando escreve na intenção do seu jogador (Command, P4 pp.3–7).
- **Update:** a simulação lê as intenções e devolve o estado novo.
- O tick do estado tem de ser o que se pediu. Uma simulação que se enganasse dessincronizava o tick dos comandos e o do estado, o que no M2 estragava a rede sem dar erro. Assim falha logo (`test_simulation_with_the_wrong_tick_is_caught`).
- **Troca:** o atual passa a anterior e o novo passa a atual, o swap do Double Buffer.
- Por fim, o `clear_edges` apaga o `released` de cada intenção: um disparo vale para um tick, não para todos.
- O `zip` e as listas que o `poll` devolve são objetos novos por tick. Estão medidos abaixo e não pesam.

## Números

Com `python -m tools.measure_tick` (ver `tools/measure_tick.md`), no portátil do Joaquim, sem pygame: um tick do hóquei, com o loop, os controladores (teclado e IA), a simulação e o `State`, demora **4,4 µs**, que é 0,03% dos 16,6 ms de um frame a 60 FPS (4,0 µs a 2026-10-31, antes dos controladores). O pico de memória temporária é de **648 bytes** por tick, e depois de 10 000 ticks ficam retidos **0,5 KiB** (não há fuga). Com estes números, a cópia de um `State` por tick não precisa de ser otimizada.

## Matéria usada

| Tópico | Slides | No código |
|---|---|---|
| Game Loop: o ciclo input, update, render | P4 p.24 | `GameLoop.advance`, `_run_tick`, `FixedStep` |
| Update Method | P4 pp.25–26 | `Simulation.update`, chamado uma vez por tick |
| Double Buffer | P4 p.23 | `previous` e `current`, trocados por referência |
| Command | P4 pp.3–7 | `poll` e `execute` em cada tick |
| Data coupling | P3 p.9 | intenções por argumento, estado por retorno |

Fora dos slides: as três exigências do game loop (não bloquear, ritmo, tempo de jogo separado do real), o acumulador e a interpolação, do livro que a P4 segue (Nystrom, capítulo "Game Loop") e de Fiedler ("Fix Your Timestep!", 2004); a espiral da morte, o tempo em inteiros, a injeção de dependências, os genéricos (PEP 695) e o `Protocol` (PEP 544).

## Perguntas que o docente pode fazer

1. **Porque passo fixo, e não multiplicar a velocidade pelo dt de cada frame?** Com passo variável, um PC lento dava passos maiores: o disco atravessava paredes mais vezes e os dois PCs, em rede, simulavam coisas diferentes. Com passo fixo, a física dá o mesmo resultado a 30 ou a 144 FPS, e a deteção contínua (P6 pp.17–18) trabalha sempre com o mesmo intervalo.
2. **O que é o acumulador?** Uma conta do tempo real que ainda não foi simulado. Cada frame junta o seu tempo, e o loop tira fatias de 1/60 s enquanto houver. O que sobra espera pelo frame seguinte.
3. **E se o PC for lento demais e não conseguir 60 ticks por segundo?** Isso é a espiral da morte: se um tick custasse mais do que os 16,7 ms que simula, a dívida de tempo crescia a cada frame. O limite de 0,25 s por frame corta-a (15 ou 16 ticks por frame, no máximo), e o jogo abranda em vez de congelar. Com 4 µs por tick isso não nos acontece; o que acontece é a janela parar (arrastada, num breakpoint), e aí o limite evita uma rajada de centenas de ticks.
4. **Porque é que o desenho interpola, e o que custa?** Para não haver solavancos quando o ecrã não vai a 60 Hz. O custo é ver o jogo até um tick atrás, cerca de 17 ms.
5. **Onde está o Double Buffer?** Em dois sítios. No loop, os dois últimos estados: a simulação faz o próximo enquanto o desenho lê os dois anteriores, imutáveis, e a troca é uma referência. No ecrã, o `pygame.display.flip()` da `app.py` (ver `app.md`).
6. **Onde está o Update Method?** No `Simulation.update`, que o loop chama uma vez por tick sem saber o que o minijogo faz. Dentro do hóquei, o minijogo chama o `update` de cada taco.
7. **Porque é que o tempo está em nanossegundos inteiros?** Porque somar `float`s acumula erro de arredondamento. Com inteiros, ao fim de 10 s a 144 Hz o número de ticks é exatamente o que o tempo vale (há um teste para isso).
8. **Como é que um golo não se perde quando correm dois ticks num frame?** O loop guarda os estados de todos os ticks do frame em `frame_states`, e o som percorre-os todos.
9. **O que acontece na pausa?** Os ticks param, o desenho continua, e no regresso o acumulador volta a zero para não haver uma rajada de ticks.
