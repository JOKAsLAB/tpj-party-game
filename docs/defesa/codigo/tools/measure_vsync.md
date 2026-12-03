# `tools/measure_vsync.py`

**Em resumo:** um script que mede de quanto em quanto tempo uma imagem nova chega à janela do jogo, e se chega a ritmo certo, com e sem vsync. Abre a janela verdadeira, põe o computador a jogar contra si próprio nos três minijogos e cronometra cada imagem. Foi com estes números que se decidiu ligar o vsync (ADR 0059). Corre-se com `python -m tools.measure_vsync`, na raiz do repositório, num PC com ecrã.

## A ideia, sem código

Um ecrã não mostra imagens quando o jogo quer: refresca-se a um ritmo fixo, 60, 144 ou 240 vezes por segundo, como um comboio que passa sempre à mesma hora. Uma imagem que fica pronta entre dois comboios espera pelo seguinte.

Sem vsync, o jogo acabava uma imagem a cada ~8,5 ms (até 120 por segundo) e o ecrã de 240 Hz passava a cada 4,17 ms. Umas imagens apanhavam o segundo comboio, outras o terceiro: ficavam no ecrã tempos diferentes, e o disco andava aos solavancos. Com **vsync** (sincronização vertical), o jogo espera pelo comboio: entrega uma imagem a cada passagem, sempre ao mesmo ritmo.

O script mede o lado do jogo: o instante em que cada imagem fica entregue. O momento exato em que o ecrã a mostra não se mede daqui, porque o pygame não o dá.

O vsync e o tearing não vêm nos slides. O que vem é a última parte do game loop, «desenhar o estado, mostrar a imagem e limitar o ritmo dos frames» (P7 p.6), e o Double Buffer (P4 p.23).

## O código, bloco a bloco

### O método, na docstring

**Problema:** quem lê um número no README tem de saber como foi medido, ou não o pode comparar com outro.

```python
"""How often and how evenly a frame reaches a real window, with and without vsync, while the three
minigames play the AI against the AI: the vsync line of the README's Measurements.
```

- A docstring do módulo escreve o método todo: que janela, quanto tempo, o que fica de fora e o que se calcula. É a mesma regra do [`measure_minigames`](measure_minigames.md).
- Avisa também quando os números não valem: com `SDL_VIDEODRIVER=dummy` (o driver sem ecrã dos testes) o vsync é aceite e nada espera.

### As importações

**Problema:** a medição tem de usar a janela, os limites e os minijogos do jogo, e não cópias que se desatualizam.

```python
from party.app import MAX_FPS, VSYNC_GUARD_FPS, WINDOW_SIZE
from party.core.hud import Hud
from party.core.loop import NANOSECONDS_PER_SECOND, FixedStep, GameLoop
from party.core.state import Outcome
from party.minigames.hockey.ai import HockeyAI
from party.minigames.hockey.renderer import HockeyRenderer
from party.minigames.hockey.simulation import HockeySimulation
from party.minigames.hockey.state import HockeyState
from tools.measure_minigames import MINIGAMES, Measured
```

- `MAX_FPS` e `VSYNC_GUARD_FPS` vêm da [`app.py`](../party/app.md): se alguém mudar um limite no jogo, a medição mede o novo.
- A Pinta e a petanca vêm prontas do `measure_minigames` (`MINIGAMES`, com a mesma semente e os mesmos NPC). Aqui só se junta o hóquei.

### As constantes

**Problema:** os números do método têm de ter nome, para se lerem e mudarem num sítio só.

```python
WARMUP_SECONDS: float = 1.0  # the first frames of a new window are left out
SECONDS: float = 5.0  # measured, after the warm-up
RUNS: int = 3  # rounds of every minigame and mode
LATE_REFRESHES: float = 1.5  # a frame longer than this stayed on the screen for two refreshes or more
NO_CAP: int = 0  # Clock.tick(0) waits for nothing
PERCENTILES: int = 100
LOW_PERCENTILE: int = 1  # the frame faster than all but 1% of the others
HIGH_PERCENTILE: int = 99  # the frame slower than 99% of the others
NS_PER_MS: int = 1_000_000
MS_PER_SECOND: int = 1_000
```

- `WARMUP_SECONDS`: no primeiro segundo de uma janela nova, o Windows e o driver ainda se estão a acertar, e os frames saem irregulares por razões que não são do jogo. Fica de fora.
- `SECONDS = 5.0`: 5 s a 240 FPS são 1200 frames, que chegam para o percentil 99 se apoiar em 12 frames, e não num só.
- `RUNS = 3`: cada modo corre três vezes. Uma corrida só pode apanhar o PC ocupado com outra coisa (a revisão independente mediu números piores numa corrida dela), e três mostram se o número se repete.
- `LATE_REFRESHES = 1.5`: um frame mais longo do que 1,5 refreshes ficou no ecrã dois refreshes ou mais. Com vsync, é um refresh perdido. Sem vsync, a 120 FPS num ecrã de 240 Hz, todos os frames passam deste valor, porque cada um fica no ecrã dois refreshes de propósito: aí o número que conta é o desvio.
- `NO_CAP = 0`: o `Clock.tick(0)` não espera nada. Serve para o modo «vsync sem limite».
- Os **percentis** 1 e 99: o valor abaixo do qual fica 1% (ou 99%) dos frames. Juntos dão a faixa onde cai quase tudo, sem depender do único frame mais lento, que pode ser azar (fora dos slides).

### Os modos

**Problema:** comparar quatro maneiras de marcar o ritmo, com o mesmo código, sem `if` espalhados.

```python
@dataclass(frozen=True, slots=True)
class Mode:
    """One way to pace the frames: whether the window asks for vsync, and the cap of Clock.tick."""

    name: str
    vsync: bool
    cap: int


MODES: tuple[Mode, ...] = (
    Mode(f"no vsync, Clock.tick({MAX_FPS}): before ADR 0059, now the fallback", False, MAX_FPS),
    Mode(f"vsync, Clock.tick({VSYNC_GUARD_FPS}): the game's since ADR 0059", True, VSYNC_GUARD_FPS),
    Mode("vsync, no cap", True, NO_CAP),
    Mode(f"vsync and Clock.tick({MAX_FPS}): the option left aside", True, MAX_FPS),
)
```

- Um modo são dois dados: pede-se o vsync ou não, e quanto vale o limite do `Clock.tick`. A `@dataclass(frozen=True, slots=True)` faz a classe com esses campos, imutável ([`bases.md`](../../bases.md), dataclasses).
- Os quatro modos são as opções do ADR 0059: o que o jogo fazia antes (e faz agora quando o PC não dá vsync), o que faz agora, o vsync sem guarda (para provar que a guarda não estraga nada) e a opção que ficou de lado.
- É **dados em vez de código**: acrescentar um modo é acrescentar uma linha, e o resto do script não muda.

### O que um modo deu

**Problema:** devolver de uma vez os três resultados de uma corrida.

```python
@dataclass(frozen=True, slots=True)
class Pacing:
    """What one mode gave: the milliseconds between the ends of two frames, the share of a core
    the process used, and whether the driver said the vsync was on."""

    frames_ms: list[float]
    cpu_share: float
    vsync_on: bool
```

- `frames_ms`: o tempo entre o fim de um frame e o fim do seguinte, em milissegundos.
- `cpu_share`: a fatia de um núcleo do processador que o jogo usou (0,25 é um quarto de um núcleo).
- `vsync_on`: o que o driver diz. Se se pediu vsync e ele diz que não, o relatório avisa.

### O hóquei

**Problema:** o `measure_minigames` só tem a Pinta e a petanca; falta o hóquei, com a IA dos dois lados.

```python
def _hockey_match() -> GameLoop[HockeyState]:
    """The hockey, the AI against the AI. It ends when a seat reaches the goals to win."""
    return GameLoop(HockeySimulation(), (HockeyAI(seat=0), HockeyAI(seat=1)), FixedStep())


ALL_MINIGAMES: tuple[Measured, ...] = (
    Measured("hockey, the AI against the AI", _hockey_match, HockeyRenderer),
    *MINIGAMES,
)
```

- Uma partida é um `GameLoop` com a simulação, um controlador por lugar e o passo fixo (P4 p.24; [`loop.md`](../party/core/loop.md)). Os dois controladores são a `HockeyAI`, um em cada lugar (Command, P4 pp.3–7).
- O `*MINIGAMES` desembrulha o tuplo do outro script dentro deste: fica hóquei, Pinta, petanca.

### Uma corrida: a janela e o loop

**Problema:** medir o loop do jogo como ele é, e não uma versão simplificada que esconde custos.

```python
    pygame.display.init()
    try:
        window = pygame.display.set_mode(WINDOW_SIZE, vsync=int(mode.vsync))
        renderer = minigame.renderer()
        hud = Hud()
        clock = pygame.time.Clock()
        loop = minigame.match()
```

- Cada corrida abre a sua janela, porque o vsync escolhe-se quando a janela abre. O `finally` no fim do bloco fecha-a, mesmo que algo rebente.
- `vsync=int(mode.vsync)`: o pygame quer 1 ou 0, e não `True` ou `False`.

```python
        while not ends or ends[-1] - started < total_ns:
            pygame.event.pump()  # as the loop takes the events: the window keeps answering the system
            now = time.perf_counter_ns()
            loop.advance(now - last)
            last = now
            if loop.current.outcome != Outcome.PLAYING:
                loop = minigame.match()
            renderer.draw(window, loop.previous, loop.current, loop.alpha)
            hud.draw(window, loop.current)
            pygame.display.flip()
            clock.tick(mode.cap)
            end = time.perf_counter_ns()
```

- É o frame do `run` da [`app.py`](../party/app.md), pela mesma ordem: os eventos, o avanço pelo tempo real, o desenho com a interpolação, o `flip` e o limite.
- `pygame.event.pump()`: sem ler os eventos, o Windows acha que a janela deixou de responder.
- `loop.advance(now - last)`: o acumulador corre os ticks que o tempo real pede (Game Loop, P4 p.24). Entre dois ticks, o desenho mistura os dois últimos estados com o `alpha` (Double Buffer, P4 p.23).
- Uma partida que acaba dá lugar a outra, para todos os frames desenharem jogo a decorrer e não um ecrã parado.
- `pygame.display.flip()` põe o frame no ecrã. Com vsync, espera pelo fim de um refresh: é aqui que o jogo «espera pelo comboio».
- `clock.tick(mode.cap)`: o limite do modo.

```python
            if end - started >= warmup_ns:
                if not ends:
                    cpu_at_start = time.process_time_ns()
                ends.append(end)
        cpu_share = (time.process_time_ns() - cpu_at_start) / (ends[-1] - ends[0])
        frames_ms = [(after - before) / NS_PER_MS for before, after in zip(ends, ends[1:])]
        return Pacing(frames_ms, cpu_share, pygame.display.is_vsync())
```

- Depois do aquecimento guarda-se o instante em que cada frame acabou. O primeiro frame guardado marca também o relógio do processador.
- `time.process_time_ns()` conta só o tempo em que o processador trabalhou para este processo, e não o tempo que passou. A divisão pelos nanossegundos reais dá a fatia de um núcleo: 0,25 quer dizer que, em cada segundo, o jogo ocupou o processador um quarto de segundo.
- `zip(ends, ends[1:])` junta cada fim ao seguinte; a diferença é o intervalo entre dois frames.

### O relatório

**Problema:** cada modo numa linha, com os números que decidem: o ritmo, a regularidade e o custo.

```python
    cuts = statistics.quantiles(frames, n=PERCENTILES)
    late = sum(frame > LATE_REFRESHES * refresh_ms for frame in frames) / len(frames)
    refused = ", the vsync refused" if mode.vsync and not pacing.vsync_on else ""
```

- `statistics.quantiles(frames, n=100)` devolve os 99 pontos de corte dos percentis; o 1 está na posição 0 e o 99 na 98.
- `late`: a fração dos frames mais longos do que 1,5 refreshes. Cada comparação dá `True` ou `False`, e numa soma o Python conta o `True` como 1 e o `False` como 0: o `sum` dá quantos frames passaram da marca.
- O **desvio padrão** (`statistics.pstdev`) diz quanto os intervalos se afastam da média. Mistura duas coisas: um ritmo certo com um ou outro refresh perdido e um ritmo sempre torto podem dar o mesmo desvio. Por isso o relatório junta o `late`, que separa as duas.
- O FPS sai da média dos intervalos: 1000 ms a dividir por ela.

### `main`

**Problema:** os números só se comparam com o ecrã onde foram medidos, e uma corrida sozinha pode apanhar o PC ocupado.

```python
        rates = pygame.display.get_desktop_refresh_rates()
        print(f"video driver {pygame.display.get_driver()}, displays at {rates} Hz")
        refresh_ms = MS_PER_SECOND / rates[0]  # the window opens on the first display
        runs: dict[tuple[str, str], list[Pacing]] = {}
        for _round in range(RUNS):
            for minigame in ALL_MINIGAMES:
                for mode in MODES:
                    runs.setdefault((minigame.name, mode.name), []).append(_pace(minigame, mode))
```

- A primeira linha diz o driver e o ritmo de cada ecrã. Um número sem o ecrã onde foi medido não se compara com nada: a 60 Hz, o vsync prende o jogo a 60 FPS, e não a 240.
- `refresh_ms`: quanto dura um refresh do primeiro ecrã, onde a janela abre (4,17 ms a 240 Hz). É a régua do `late`.
- As três rondas correm uma depois da outra, cada uma com todos os minijogos e modos. Se o PC estiver ocupado durante um bocado, isso cai em modos diferentes de cada vez, e não nas três corridas do mesmo modo.
- `runs` guarda as corridas de cada par (minijogo, modo) num dicionário; o `setdefault` cria a lista na primeira vez. No fim, o relatório escreve-as por minijogo e por modo, uma linha por corrida.

## Números

Medido a 2026-12-03 num portátil com dois ecrãs de 240 Hz (um refresh a cada 4,17 ms), janela de 800×600, Python 3.14.7 e pygame-ce 2.5.8. Três rondas: nove corridas por modo, três por minijogo.

| Modo | FPS | Intervalo, percentis 1 a 99 | Desvio | Frames com mais de 1,5 refreshes | Processador |
|---|---|---|---|---|---|
| Sem vsync, `Clock.tick(120)` (antes; agora o recurso) | 117,9 a 119,1 | 7,38 a 9,88 ms | 0,56 a 0,61 ms | 100% (dois refreshes por frame, de propósito) | 4 a 9% de um núcleo |
| Vsync, `Clock.tick(500)` (o jogo agora) | 239,7 a 240,0 | 2,57 a 5,35 ms | 0,21 a 0,44 ms | 0,0 a 0,6% | 22 a 27% |
| Vsync, sem limite | 239,2 a 240,0 | 3,00 a 5,50 ms | 0,19 a 0,48 ms | 0,0 a 0,6% | 20 a 28% |
| Vsync e `Clock.tick(120)` (posto de lado) | 117,2 a 118,5 | 7,19 a 9,98 ms | 0,46 a 0,57 ms | 100% | 12 a 18% |

Os valores são o mais baixo e o mais alto das nove corridas. Com vsync, a mediana ficou sempre entre 4,15 e 4,17 ms, um refresh, e no máximo 0,6% dos frames perderam um refresh (cerca de 7 em 1200). A guarda e o vsync sem limite deram o mesmo, dentro do ruído: a guarda não estraga nada.

Uma corrida da revisão independente, no mesmo dia e no mesmo PC, deu 229 a 231 FPS com vsync e percentil 99 de 8,5 ms (dois refreshes). O PC podia estar ocupado com outra coisa. As nove corridas daqui não o repetiram, e é por isso que a ferramenta corre três rondas.

O processador por frame passa de 0,3 a 0,8 ms sem vsync para 0,9 a 1,1 ms com ele (a fatia de um núcleo a dividir pelos FPS). Sobe por haver o dobro dos frames e por cada `flip` com vsync custar mais. Em que parte do `flip` se gasta, não se mediu.

## Matéria usada

| Tópico | Slides | No código |
|---|---|---|
| Game Loop: avançar, desenhar, mostrar e limitar o ritmo | P4 p.24; P7 p.6 | o `while` de `_pace`, pela ordem do `run` |
| Double Buffer: desenhar atrás e trocar | P4 p.23 | `renderer.draw(window, loop.previous, loop.current, loop.alpha)` e `pygame.display.flip()` |
| Command: os controladores | P4 pp.3–7 | `HockeyAI` nos dois lugares |
| Vsync, percentis, desvio padrão, tempo de processador | fora dos slides | `vsync=int(mode.vsync)`, `statistics.quantiles`, `statistics.pstdev`, `time.process_time_ns` |

## O que dizer na defesa

Medimos o ritmo dos frames numa janela real, com e sem vsync, nos três minijogos, três vezes cada. Sem vsync, num ecrã de 240 Hz, os frames chegavam com intervalos de 7,4 a 9,9 ms, e cada um ficava no ecrã 2 ou 3 refreshes. Com vsync, chegam um por refresh, com mediana de 4,16 ms, e no máximo 0,6% perdem um refresh. O preço é o processador, de 4–9% para 22–27% de um núcleo, e decidimos que valia a pena (ADR 0059).

## Perguntas que o docente pode fazer

1. **O que é o vsync?** É o `flip` esperar que o ecrã acabe de refrescar antes de trocar a imagem. Assim, o jogo entrega um frame por refresh, e cada um fica no ecrã o mesmo tempo.
2. **Porque não chega o `Clock.tick(120)`?** Porque dorme com o `SDL_Delay`, que não é exato (a documentação do pygame-ce di-lo), e porque 120 não divide 144 nem bate certo com o refresh. Os frames acabam fora do ritmo do ecrã e ficam lá tempos diferentes.
3. **E vsync com o limite de 120?** Mediu-se: fica tão irregular como sem vsync (7,2 a 10,0 ms). As duas esperas somam-se e saltam frames, como a documentação do pygame-ce avisa.
4. **Para que serve o limite de 500, se o ecrã já marca o ritmo?** Para um driver que diz que sim ao vsync e depois não espera. O driver `dummy` dos testes faz isso, mas avisa, e o `open_window` apanha o aviso. A guarda é para um driver que o faça sem avisar: sem ela, o loop desenharia milhares de frames por segundo. A 500, o `Clock.tick` só espera num frame com menos de 2 ms, e um frame marcado por um ecrã até 360 Hz dura sempre mais: as duas esperas nunca se cruzam.
5. **Estes números medem o que o jogador vê?** Medem quando o jogo entrega cada frame. Quando o ecrã o mostra, o pygame não diz. Com vsync, a entrega é presa ao refresh, por isso as duas coisas andam juntas; sem vsync, não se sabe ao certo, e é por isso que a irregularidade conta.
6. **O processador sobe três a quatro vezes. Não é um problema?** A 240 Hz, sobe de 4–9% para 22–27% de um núcleo, e o portátil tem vários. Num ecrã de 60 Hz, o vsync deve prender o jogo a 60 frames por segundo, metade dos de antes, e o processador deve descer, mas não o medimos. Também fica por medir o atraso do input a 60 Hz, que o driver pode aumentar ao pôr frames em fila.
7. **Viram tearing antes do vsync?** Não o medimos, e numa janela do Windows não é de esperar. Desde o Windows 8 o sistema compõe sempre as janelas ([DwmEnableComposition](https://learn.microsoft.com/en-us/windows/win32/api/dwmapi/nf-dwmapi-dwmenablecomposition)), e uma janela só faz tearing se o pedir com flags próprias do DXGI ([Variable refresh rate displays](https://learn.microsoft.com/en-us/windows/win32/direct3ddxgi/variable-refresh-rate-displays)). O vsync evita o tearing em geral, mas aqui o ganho medido é o ritmo dos frames.
