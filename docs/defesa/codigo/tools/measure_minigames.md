# `tools/measure_minigames.py`

**Em resumo:** um script que mede quanto custam a Pinta e a petanca: quanto tempo leva cada passo do jogo e cada imagem desenhada. Joga partidas inteiras, com o computador dos dois lados, e cronometra-as. Os números da tabela das Medições do README saem daqui, e qualquer um os repete com um comando: `python -m tools.measure_minigames`, na raiz do repositório.

## A ideia, sem código

Para saber quanto demora uma jogada de xadrez, não chega cronometrar uma: a abertura é rápida, o meio-jogo é lento. Cronometra-se o jogo inteiro e divide-se pelo número de jogadas. Repete-se o jogo cinco vezes e fica o mais rápido, porque nos outros alguém interrompeu.

O script faz isso com a Pinta e com a petanca. A petanca é o caso do xadrez: enquanto se aponta, o tick é barato; com as bolas a rolar e a bater, é caro. Por isso mede-se um jogo inteiro, e não um número fixo de ticks.

O hóquei continua no [`measure_tick`](measure_tick.md), sem mudanças, para os números de lá se poderem comparar com os de novembro.

## O código, bloco a bloco

### O método, na docstring

**Problema:** quem lê um número no README tem de saber como foi medido, ou não o pode comparar com outro.

```python
"""Cost of one tick and one frame drawn in the Pinta and the petanque, the AI against the AI, over
whole matches: the Pinta's and the petanque's lines of the README's Measurements.
```

- A docstring do módulo (o texto entre aspas triplas no topo) escreve o método todo: quantas repetições, se conta a mais rápida ou a média, e se é uma partida inteira ou N ticks. A issue #90 pedia-o assim.
- Um **tick** é um passo da simulação: 1/60 s de jogo. O **game loop** é o ciclo que, a cada frame, corre os ticks que faltam e desenha (P4 p.24; explicado em [`loop.md`](../party/core/loop.md)).

### As constantes

**Problema:** os números do método (quantas repetições, que arena, quando desistir) têm de ter nome, para se lerem e mudarem num sítio só.

```python
PAINT_SEED: int = 5  # an arena with 6 blocks, the one tools.measure_paint_network measures
REPEATS: int = 5  # the fastest repeat is the one least disturbed by the rest of the PC
DRAW_REPEATS: int = 3  # a drawn match takes longer: fewer repeats
MAX_MATCH_TICKS: int = 20 * 60 * TICK_RATE  # 20 minutes of play: a match this long would never end
SLOW_FRAME_PERCENTILE: int = 99  # the frame slower than 99% of the others
FRAME_BUDGET_NS: int = TICK_NS  # at 60 FPS a frame lasts one tick
NS_PER_US: int = 1_000
```

- `PAINT_SEED = 5`: a arena da Pinta gera-se a partir de uma semente (ADR 0046). A 5 tem 6 blocos, e é a mesma que o `measure_paint_network` usa. Contra a IA, o jogo tira uma semente ao calhas; aqui fixa-se, para todas as corridas jogarem a mesma arena.
- `REPEATS = 5`: cinco partidas, e conta a mais rápida, como no `measure_tick`. As outras foram perturbadas pelo resto do PC (o antivírus, o browser). A mediana mostra-se ao lado.
- `DRAW_REPEATS = 3`: desenhar uma partida inteira leva mais tempo, por isso repete-se menos.
- `MAX_MATCH_TICKS`: 20 minutos de jogo. Se uma alteração futura fizer as IAs nunca acabarem, o script para com um erro, em vez de ficar a correr para sempre.
- `SLOW_FRAME_PERCENTILE = 99`: o **percentil 99** é o valor abaixo do qual ficam 99% dos frames. Mostra os frames mais caros sem depender do único frame mais lento de todos, que pode ser azar (fora dos slides).
- `FRAME_BUDGET_NS = TICK_NS`: a 60 FPS, um frame dura 16,6 ms, o mesmo que um tick. É o **orçamento do frame**: tudo o que o jogo faz num frame tem de caber lá (fora dos slides; o Game Loop da P4 p.24 é o ciclo que o gasta).

### O que se mede: `Measured` e as duas partidas

**Problema:** as duas medições (o tick e o desenho) fazem-se da mesma maneira nos dois minijogos; só mudam a partida e o desenho.

```python
@dataclass(frozen=True, slots=True)
class Measured:
    """One minigame as this script plays it: its name, a new match, and a new renderer for it."""

    name: str
    match: Callable[[], GameLoop[Any]]
    renderer: Callable[[], MatchRenderer[Any]]


def _paint_match() -> GameLoop[Any]:
    """The Pinta, the AI against the AI, in the arena of PAINT_SEED. It ends on time."""
    return GameLoop(PaintSimulation(PAINT_SEED), (PaintAI(0), PaintAI(1)), FixedStep())


def _petanque_match() -> GameLoop[Any]:
    """The petanque, the simple NPC against itself. It ends when a seat reaches the points to win."""
    return GameLoop(PetanqueSimulation(), (PetanqueAI(0), PetanqueAI(1)), FixedStep())


MINIGAMES: tuple[Measured, ...] = (
    Measured(f"Pinta, seed {PAINT_SEED}, the AI against the AI", _paint_match, PaintRenderer),
    Measured("petanque, the simple NPC against itself", _petanque_match, PetanqueRenderer),
)
```

- `Measured` é uma dataclass imutável ([bases: Dataclasses](../../bases.md#dataclasses)) com três campos: o nome que se escreve, uma função que cria uma partida nova e uma função que cria um desenho novo. `Callable[[], X]` lê-se «uma função sem argumentos que devolve um X» ([bases: Funções](../../bases.md#funções)). `GameLoop[Any]` é um game loop de um estado qualquer ([bases: Genéricos](../../bases.md#genéricos)).
- Guardam-se funções, e não partidas já feitas, porque cada repetição precisa de uma partida nova, do início.
- `MatchRenderer` é o contrato do desenho de um minijogo, um `Protocol` do `screens.py` ([bases: Protocol](../../bases.md#protocol-contrato-sem-herança)): qualquer objeto com o método `draw(surface, previous, current, alpha)` serve. As duas classes de desenho passam-se como funções, porque chamar `PaintRenderer()` cria um.
- As partidas montam-se como na `app.py`: um `GameLoop` com a simulação, um controlador por lugar e o passo fixo (ADR 0009). As diferenças: aqui os dois lugares são do computador, para a partida se jogar sozinha até ao fim; a semente da Pinta é fixa; e a petanca não tem quem desfaça lançamentos (`undo_seat`), porque ninguém joga ao teclado.
- Os controladores são Commands (P4 pp.3–7): a IA da Pinta (`PaintAI`, com o A*, ADR 0047) e o NPC simples da petanca (`PetanqueAI` sem planeador, que só aponta, P10 pp.4–5). A petanca não usa os níveis com MINIMAX ou MCTS: esses pensam até segundos por jogada, e o custo deles já o mede o `measure_petanque_ai`. Assim, os números continuam comparáveis com os de 30 nov, que também usavam o NPC simples.

### Uma partida que nunca acaba

**Problema:** o script joga «até ao fim»; se um erro fizer a partida nunca acabar, ficava preso.

```python
def _check_length(ticks: int) -> None:
    if ticks > MAX_MATCH_TICKS:
        raise RuntimeError(f"no end after {MAX_MATCH_TICKS} ticks: the match would never end")
```

- Depois de cada tick, as duas medições perguntam se a partida já passou dos 20 minutos. Se passou, `raise` para o script com uma mensagem que diz porquê ([bases: Erros](../../bases.md#erros-raise-try-e-with)).

### O tempo de um tick

**Problema:** saber quanto custa, em média, um tick de uma partida real, do primeiro ao último.

```python
def _tick_us(match: Callable[[], GameLoop[Any]]) -> tuple[list[float], int]:
    """The mean microseconds per tick of each repeat, a whole match each, and the ticks a match lasts.
    The check for the end runs inside the timing: about 50 ns a tick, measured, 0.1% of the cheapest."""
    results: list[float] = []
    lengths: set[int] = set()
    ticks = 0
    for _ in range(REPEATS):
        loop = match()
        ticks = 0
        started = time.perf_counter_ns()
        while loop.current.outcome == Outcome.PLAYING:
            loop.advance(TICK_NS)
            ticks += 1
            _check_length(ticks)
        results.append((time.perf_counter_ns() - started) / ticks / NS_PER_US)
        lengths.add(ticks)
    if len(lengths) > 1:
        raise RuntimeError(f"the repeats lasted {sorted(lengths)} ticks: the same match should repeat")
    return results, ticks
```

- `lengths` guarda quantos ticks durou cada repetição. As partidas são deterministas: as IAs e as simulações não usam `random` nem o relógio, por isso as cinco jogam exatamente o mesmo. Se um dia deixarem de o ser, as repetições compararam partidas diferentes; o `raise` para o script em vez de dar números enganadores.

- `for _ in range(REPEATS)`: cinco partidas, cada uma nova (`match()`).
- `time.perf_counter_ns()` lê o relógio mais preciso do sistema, em nanossegundos inteiros ([bases: Tempo em nanossegundos](../../bases.md#tempo-em-nanossegundos)). Lê-se antes e depois da partida; a diferença é o tempo dela.
- `while loop.current.outcome == Outcome.PLAYING`: o estado de cada tick diz se a partida ainda está a ser jogada (`Outcome`, um `IntEnum`, [bases: Enum](../../bases.md#enum-intenum-e-intflag)). É a mesma informação que o fim da partida usa no jogo e na rede.
- `loop.advance(TICK_NS)`: avança exatamente um tick, como a 60 FPS. Dentro dele correm os controladores, a simulação, a física e a criação do `State`, como no jogo (P4 p.24).
- O tempo total a dividir pelos ticks dá a média de um tick nessa partida. Os resultados ficam em microssegundos (µs, milésimos de milissegundo).
- A pergunta do fim corre dentro do cronómetro. Medido à parte com o `timeit`: cerca de 50 ns por tick, 0,1% do tick da petanca, o mais barato. Por isso não se tirou de dentro.
- Devolve também quantos ticks durou a partida: a Pinta acaba sempre aos 3600 (60 s); a petanca acaba quando alguém chega aos pontos, e o número mostra se as regras mudaram o jogo.

### O desenho

**Problema:** saber quanto custa desenhar cada frame de uma partida real, sem contar o tempo dos ticks.

```python
def _draw_us(minigame: Measured) -> list[float]:
    """Microseconds to draw each frame of a whole match, the minigame and the HUD over it, on an
    off-screen surface; only the drawing is timed, not the ticks between the frames."""
    surface = pygame.Surface(WINDOW_SIZE)
    renderer = minigame.renderer()
    hud = Hud()
    loop = minigame.match()
    frames: list[float] = []
    while loop.current.outcome == Outcome.PLAYING:
        loop.advance(TICK_NS)
        started = time.perf_counter_ns()
        renderer.draw(surface, loop.previous, loop.current, loop.alpha)
        hud.draw(surface, loop.current)
        frames.append((time.perf_counter_ns() - started) / NS_PER_US)
        _check_length(len(frames))
    return frames


def _fastest_draw(minigame: Measured) -> list[float]:
    """The frames of the repeat with the fastest mean."""
    pygame.init()
    try:
        return min((_draw_us(minigame) for _ in range(DRAW_REPEATS)), key=statistics.mean)
    finally:
        pygame.quit()
```

- `pygame.Surface(WINDOW_SIZE)`: uma imagem em memória, do tamanho da janela. Desenha-se nela sem abrir janela nem fazer `flip`, por isso mede-se o nosso desenho, e não a placa gráfica nem a espera pelo monitor.
- O desenho lê o estado anterior e o atual (`previous`, `current`) e mistura-os com `alpha`, como no jogo: é a ideia do Double Buffer (P4 p.23), dois estados prontos e nunca um a meio. Aqui cada `advance` corre um tick certo, por isso o `alpha` fica sempre a 0; o custo de desenhar é o mesmo. O HUD (o marcador) desenha-se por cima, para o número ser o de um frame inteiro.
- O cronómetro liga-se depois do `advance` e desliga-se depois do HUD: conta só o desenho.
- Guarda-se o tempo de cada frame, e não só o total, para se poder calcular a média e o percentil 99.
- Na Pinta, cada frame é diferente: o chão fica numa imagem guardada, e só as casas que mudaram se pintam outra vez (ADR 0039). Desenhar 2000 vezes o mesmo frame, como o `measure_tick` faz no hóquei e o `measure_drops` na Pinta, mediria só o caso sem mudanças. Por isso o `measure_drops` dá menos (62,6 µs no tick e 67,1 µs no frame, na arena aberta e sem HUD, na corrida do `qa`) e não serve para a tabela.
- `_fastest_draw` liga o pygame, desenha três partidas e devolve a de média mais baixa: `min(..., key=statistics.mean)` compara as listas pela média. O `(_draw_us(minigame) for _ in range(DRAW_REPEATS))` é uma expressão geradora: faz as três partidas uma a uma, à medida que o `min` as pede. O `try`/`finally` desliga o pygame mesmo que algo falhe.

### O que se escreve

**Problema:** mostrar os números com o método ao lado, para se copiarem para o README sem perder o contexto.

```python
def main() -> None:
    for minigame in MINIGAMES:
        ticks, length = _tick_us(minigame.match)
        frames = _fastest_draw(minigame)
        fastest = min(ticks)
        slow = statistics.quantiles(frames, n=100)[SLOW_FRAME_PERCENTILE - 1]
```

- Para cada minijogo: o tick (cinco partidas) e o desenho (três partidas).
- `statistics.quantiles(frames, n=100)` corta os tempos em 100 partes iguais e devolve as 99 fronteiras; a 99.ª (índice 98) é o percentil 99 (fora dos slides). É interpolado entre os dois frames vizinhos; o `measure_petanque_ai` tira o frame da lista ordenada. Com milhares de frames, a diferença é pequena, mas os dois «percentil 99» do README não são o mesmo cálculo.
- O resto do `main` escreve três linhas por minijogo: quantos ticks dura uma partida; o tick mais rápido, a mediana e a parte do orçamento do frame; e a média do desenho com o percentil 99.

## Números

No portátil do Joaquim, com Python 3.14.7 e pygame-ce 2.5.8, a 2026-12-02, três corridas seguidas do script (cerca de 9 s cada).

| Medida | Pinta, semente 5, IA contra IA | Petanca, dois NPC simples |
|---|---|---|
| Ticks de uma partida | 3600 | 6315 |
| Tick, média da partida, a mais rápida de 5 | 87,8 a 89,0 µs (0,53% do frame) | 44,9 a 46,2 µs (0,27% do frame) |
| Frame desenhado, com o HUD, média da partida | 122 a 127 µs | 71,3 a 71,8 µs |
| Frame no percentil 99 | 295 a 328 µs | 154 a 165 µs |

- Tudo cabe com folga no orçamento: um tick da Pinta mais um frame do percentil 99 somam cerca de 0,4 ms, de 16,6 ms.
- Os números antigos do README não se comparam com estes sem cuidado. A 30 nov, a Pinta deu 68 a 70 µs, mas era a arena aberta, sem blocos, e antes das gotas, dos protótipos e do A*. A 1 dez, o colega mediu a semente 5 noutro PC: 167 a 176 µs. Só se comparam números medidos lado a lado, no mesmo PC.
- A petanca passou de 22,6–24,5 µs (30 nov) para 44,9–46,2 µs: as quatro pedras dobram o tick, como o ADR 0049 mediu no PC do colega (de 42–45 para 86–91 µs).
- Não se mediu de onde vêm os frames do percentil 99; mesmo esses ficam perto de 2% do frame (2,6% na corrida do `qa`, com o PC ocupado).
- O ruído entre corridas é grande. Uma 4.ª corrida, logo a seguir à suite de testes, deu na Pinta 95,9 µs por tick e 158 µs por frame (339 µs no percentil 99), e na petanca 47,2 µs e 77,2 µs (173 µs). A tabela fica com as três corridas seguidas, nas mesmas condições.

## Matéria usada

| Tópico | Slides | No código |
|---|---|---|
| Game Loop: o ciclo que corre os ticks e desenha | P4 p.24 | `loop.advance(TICK_NS)`; o tick comparado com 1/60 s |
| Double Buffer: dois estados prontos | P4 p.23 | `renderer.draw(surface, loop.previous, loop.current, loop.alpha)` |
| Command: os controladores | P4 pp.3–7 | `PaintAI` e `PetanqueAI` nos dois lugares |
| NPC simples: só aponta | P10 pp.4–5 | `PetanqueAI(0)` sem planeador |

Fora dos slides: o orçamento de 16,6 ms por frame, o percentil, `statistics.quantiles`, `time.perf_counter_ns`, `timeit`.

## O que dizer na defesa

Medimos a Pinta e a petanca com partidas inteiras IA contra IA, porque o custo da petanca muda com a fase da vez; conta a mais rápida de cinco, com a mediana ao lado. O desenho mede-se frame a frame, porque a Pinta só pinta as casas que mudaram. Um tick fica abaixo de 0,6% do orçamento de 16,6 ms do game loop (P4 p.24), e só se comparam números medidos lado a lado no mesmo PC.

## Perguntas que o docente pode fazer

1. **Porque medem uma partida inteira, e não 10 000 ticks como no hóquei?** Porque a petanca muda de custo com a fase da vez: a apontar é barato, com bolas a rolar é caro. N ticks mediriam o pedaço de jogo que calhasse. A partida inteira dá a média do jogo real. No hóquei também muda (com o disco a voar, o tick sobe de 92 para 110 µs, ADR 0015), mas mantém-se o método antigo para a série continuar comparável.
2. **Porque contam a repetição mais rápida?** Porque as outras foram perturbadas pelo resto do PC. A mediana mostra-se ao lado: nas três corridas ficou 0,3 a 2,3 µs acima.
3. **Porque é que a petanca usa o NPC simples e não os níveis do menu?** O MINIMAX e o MCTS pensam até segundos por jogada, e isso mede-se à parte, no `measure_petanque_ai`. Aqui interessa o custo das regras e da física, comparável com a medição de 30 nov.
4. **O README tinha 167 a 176 µs para a Pinta com a semente 5. Porque dá aqui 88?** Foram medidos noutro PC, noutro dia. Um número sozinho não se compara com outro de outra máquina; antes e depois mede-se lado a lado, no mesmo PC.
5. **O desenho custa mais do que o tick. É um problema?** Não: 122 µs são 0,7% do frame, e o percentil 99, 0,3 ms, são 2%. Só se otimiza com uma medição que mostre que é preciso.
6. **Porque não desenham o mesmo frame muitas vezes, como no hóquei?** Porque a Pinta só pinta outra vez as casas que mudaram. O mesmo frame repetido mediria só o caso barato.
7. **A pergunta «a partida acabou?» dentro do cronómetro não estraga a medição?** Mediu-se com o `timeit`: cerca de 50 ns por tick, 0,1% do tick mais barato.
