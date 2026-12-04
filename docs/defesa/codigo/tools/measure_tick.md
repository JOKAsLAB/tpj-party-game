# `tools/measure_tick.py`

**Em resumo:** este script mede quanto tempo e quanta memória custam um tick do hóquei e o desenho de um frame. Serve para provar com números que o jogo tem folga a 60 imagens por segundo, antes de se mexer no desempenho.

O script que mede quanto custa um tick do hóquei e um frame desenhado: o tempo, onde se gasta e a memória. A regra do `CLAUDE.md` é otimizar só com medição antes e depois. Este script dá a medição de base, que mostrou que não há nada a otimizar (ver Números). Corre-se na raiz do repositório com `python -m tools.measure_tick`.

## O código, bloco a bloco

### Constantes e montagem

**Problema:** para as medições serem comparáveis, todas têm de medir o mesmo jogo e o mesmo número de ticks, e repetir-se, para o resto do PC não estragar uma medida isolada.

```python
TICKS: int = 10_000
REPEATS: int = 5  # the fastest repeat is the one least disturbed by the rest of the PC
FRAMES: int = 2_000
PROFILE_LINES: int = 8
FRAME_BUDGET_NS: int = TICK_NS  # at 60 FPS a frame lasts one tick
NS_PER_US: int = 1_000
BYTES_PER_KIB: int = 1024


def _loop() -> GameLoop[HockeyState]:
    """The match the game runs, with nobody at the keys."""
    return hockey_against_ai(KeyboardController())
```

- 10 000 ticks são quase 3 minutos de jogo: chega para a média não depender de um tick lento.
- Mede-se 5 vezes, e conta sobretudo a mais rápida: as outras foram perturbadas pelo resto do PC (o antivírus, o browser). A mediana mostra-se ao lado.
- O jogo monta-se com a mesma função da `app.py` (`hockey_against_ai`): o teclado à esquerda, sem ninguém a carregar em teclas, e a IA à direita. Mede-se assim o jogo que corre, e não uma versão de laboratório. Com ninguém ao teclado, o que a partida faz depende das regras. Até às balizas, o disco ficava parado ao centro para sempre, porque a IA não vai a um disco em cima da linha do meio, e media-se um mundo quase parado. Com a regra do disco parado (ADR 0022), ao fim de 3 s o disco é servido à IA, que passa a jogar: remata e corre a previsão a cada remate. Por isso o tick medido subiu com as balizas (ver Números).

### O tempo de um tick

**Problema:** um tick é rápido demais para se medir com o relógio, por isso medem-se muitos seguidos e divide-se.

```python
def _tick_us() -> list[float]:
    """Microseconds per tick in each repeat; one advance per tick, as at 60 FPS."""
    results: list[float] = []
    for _ in range(REPEATS):
        loop = _loop()
        started = time.perf_counter_ns()
        for _ in range(TICKS):
            loop.advance(TICK_NS)
        results.append((time.perf_counter_ns() - started) / TICKS / NS_PER_US)
    return results
```

- Cada `advance(TICK_NS)` corre exatamente um tick, como a 60 FPS. O tempo total a dividir por 10 000 dá o tempo de um tick, com o loop, a simulação, a física e o `State`.

### A memória

**Problema:** um tick que cria objetos a mais, ou que guarda memória sem querer, faz o jogo ficar lento ao fim de uns minutos, e só se vê medindo a memória.

```python
def _memory() -> tuple[float, float]:
    """Bytes alive at the busiest moment of a tick, above what was alive before it (the
    temporary objects), and bytes still held after all the ticks (a leak would grow this).
    The peaks go into an array made before tracing starts: a growing list would be measured too."""
    loop = _loop()
    loop.advance(TICK_NS)
    peaks = array("q", bytes(TICKS * array("q").itemsize))
    tracemalloc.start()
    start_bytes, _ = tracemalloc.get_traced_memory()
    for i in range(TICKS):
        before, _ = tracemalloc.get_traced_memory()
        tracemalloc.reset_peak()
        loop.advance(TICK_NS)
        _, peak = tracemalloc.get_traced_memory()
        peaks[i] = peak - before
    end_bytes, _ = tracemalloc.get_traced_memory()
    tracemalloc.stop()
    return statistics.median(peaks), end_bytes - start_bytes
```

- `tracemalloc` (biblioteca padrão) segue a memória que o Python reserva. Dá dois números: quanto está reservado agora e o máximo desde o último `reset_peak`.
- Por tick: o pico durante o tick menos o que havia antes é a memória temporária desse tick, os objetos que nascem e morrem nele (o `State` novo, as listas do `poll`…).
- No fim: o que ficou reservado a mais depois de 10 000 ticks. Se houvesse uma fuga (objetos guardados sem querer), este número crescia com os ticks.
- Os picos guardam-se num `array` de inteiros de 64 bits, criado antes de a medição começar. **A primeira versão usava uma lista**, e o script dizia que ficavam 395 KiB retidos: era a própria lista dos picos a crescer dentro da medição (10 000 inteiros acima da cache de inteiros pequenos do Python, de 28 a 32 bytes cada, mais a lista). Com o `array`, os números ficam guardados em bruto, sem objetos, e o retido desceu para 0,5 KiB.
- Limitação: o `tracemalloc` mede bytes, não conta objetos. O Python não tem um contador barato de "objetos criados". O inventário por tick sai da leitura do código: 1 `HockeyState`, 1 `PuckState`, 2 `PaddleState`, 1 tuplo dos tacos e 2 `zip`. Até 2026-10-31 havia também 2 listas vazias, uma por `poll`; o teclado e a IA reutilizam a sua, e só criam um comando quando um eixo muda.

### Onde vai o tempo

**Problema:** saber que o tick custa uns microssegundos não diz que função gasta mais, e sem isso não se sabe o que otimizar.

```python
def _profile() -> None:
    loop = _loop()
    profiler = cProfile.Profile()
    profiler.enable()
    for _ in range(TICKS):
        loop.advance(TICK_NS)
    profiler.disable()
    pstats.Stats(profiler).sort_stats("tottime").print_stats(PROFILE_LINES)
```

- O `cProfile` (biblioteca padrão) conta as chamadas a cada função e o tempo gasto em cada uma. Ordenado por `tottime`, o tempo dentro da própria função, mostra as 8 que mais gastam.
- O profiler torna tudo mais lento (cada chamada é registada), por isso os tempos absolutos vêm do `_tick_us`, sem profiler. Daqui tiram-se as proporções.

### O desenho

**Problema:** o desenho também gasta tempo em cada frame, e tem de se medir sem janela nem espera pelo monitor, para o número ser do nosso código.

```python
def _draw_us() -> float:
    """Microseconds to draw one frame, the minigame and the HUD over it, on an off-screen surface
    (no window, no flip)."""
    pygame.init()
    try:
        surface = pygame.Surface(WINDOW_SIZE)
        renderer = HockeyRenderer()
        hud = Hud()
        loop = _loop()
        loop.advance(2 * TICK_NS)
        started = time.perf_counter_ns()
        for _ in range(FRAMES):
            renderer.draw(surface, loop.previous, loop.current, loop.alpha)
            hud.draw(surface, loop.current)
        return (time.perf_counter_ns() - started) / FRAMES / NS_PER_US
    finally:
        pygame.quit()
```

- Desenha-se numa superfície em memória, do tamanho da janela, sem abrir janela nem fazer `flip`. Mede o custo do nosso desenho, não o da placa gráfica nem a espera pelo monitor.
- O HUD desenha-se por cima, como na `app.py`, para o número ser o de um frame inteiro. Desde 2026-11-11; antes, media-se só o hóquei.

## Números

No portátil do Joaquim, com Python 3.14.7 e pygame-ce 2.5.8. A coluna "antes" tem os dois tacos com controladores que nunca davam comandos; a "com o teclado e a IA", a partida do M1 (ADR 0010). O "antes" mediu-se a 2026-10-31 e repetiu-se a 2026-11-01, antes de mexer no código, para comparar no mesmo dia (3,9 e 4,1 µs).

| Medida | Antes | Com o teclado e a IA (2026-11-01) |
|---|---|---|
| Tick do hóquei (loop, controladores, simulação, física e `State`), o mais rápido de 5 × 10 000 | 4,0 µs | 4,4 µs (4,3 a 4,5 em seis corridas) |
| Parte do orçamento de um frame a 60 FPS (16,6 ms) | 0,02% | 0,03% |
| Memória temporária por tick | 648 bytes (mediana) | 648 bytes |
| Memória retida depois de 10 000 ticks | 0,5 KiB (sem fuga) | 0,5 KiB (sem fuga) |
| Desenho de um frame, fora do ecrã | 54,7 µs | 50 a 52,5 µs (não mudou: é ruído) |

O `cProfile` mostra que a função que mais gasta é a validação do `State` (`__post_init__`, com um `isfinite` por número): perto de um terço do tick, medido dentro do profiler. Os dois `poll` novos custam, dentro do profiler, 1,2 µs (teclado) e 1,6 µs (IA) por tick, de cerca de 20 µs do tick inteiro. O profiler aumenta todos os tempos, por isso vale a proporção e não os valores. Com 4,4 µs por tick, não vale a pena mexer. Se a Pinta (centenas de gotas) apertar, é pela validação do `State` que se começa.

A memória temporária não mudou porque é o pico de cada tick, e o pico é a criação do `State`. As listas vazias que os controladores antigos criavam nasciam e morriam antes dele.

Depois de uma revisão, os eixos do teclado passaram a inteiros, para um tick sem mudanças não criar objetos (ver `codigo/party/core/keyboard.md`). Mediu-se outra vez, em três corridas: 4,3 a 4,4 µs no tick, 648 bytes e 50,8 a 52,0 µs no desenho. Nada mudou que se veja; as seis corridas da tabela são as três de antes e estas três.

Decisão: não se otimiza nada no M1. O "é barato" do ADR 0008 passou a ter número.

### As balizas (2026-11-11)

No mesmo portátil e no mesmo dia, antes e depois das balizas, dos golos e do HUD (ADR 0022). O "antes" já tem a física completa, os obstáculos, os power-ups e a IA com FSM, que levaram o tick dos 4,4 µs para perto de 70 (`collision.md`).

| Medida | Antes das balizas | Depois |
|---|---|---|
| Tick, o mais rápido de 5 × 10 000 | 68,7 µs | 109,5 µs |
| Parte do orçamento de um frame a 60 FPS | 0,41% | 0,66% |
| Memória temporária por tick | 680 bytes | 680 bytes |
| Memória retida depois de 10 000 ticks | 0,8 KiB | 0,9 KiB |
| Desenho de um frame, fora do ecrã | 58,5 µs (só o hóquei) | 68,9 µs (com as bocas e o HUD) |

O tick subiu por duas razões, que se separaram correndo a medição com a regra do disco parado desligada (`DEAD_PUCK_SECONDS` infinito, só nessa corrida). Sem ela, o disco fica parado ao centro como antes, e o tick deu 81,8 µs: são as duas paredes novas (seis em vez de quatro, mais pares para a narrow phase) e as verificações do golo, cerca de 13 µs. O resto vem de a partida medida ter passado a ter jogo: a IA recebe o disco, remata, e cada remate corre a previsão. Na mesma corrida, em 10 000 ticks, a IA tocou 194 vezes no disco e não marcou nenhum golo ao teclado parado, porque aponta ao centro da baliza, onde o taco parado está.

Decisão: continua sem otimização. 0,66% do frame não pede nada; a broad phase do M3 vai cortar os pares da narrow phase.

## Matéria usada

| Tópico | Slides | No código |
|---|---|---|
| Game Loop: o ciclo que corre a cada frame | P4 p.24 | o tick comparado com 1/60 s |

Fora dos slides: o orçamento de 16,6 ms por frame, `tracemalloc`, `cProfile`, `pstats`, `array`, a cache de inteiros pequenos do Python.

## O que dizer na defesa

- "Antes de mexer no desempenho, medimos. O `measure_tick` dá o tempo de um tick do hóquei e a memória que cada tick cria e deixa, e o `cProfile` diz onde se gasta. É a regra do projeto: otimizar só com uma medição antes e outra depois."
- "A 11 nov, com a física completa, a IA e as balizas, um tick demorava 110 µs: 0,66% dos 16,6 ms de um frame a 60 FPS, o ciclo do Game Loop da P4 p.24. Cada tick criava 680 bytes temporários, sem fuga. Por isso não otimizámos; se fosse preciso, começávamos pela validação do `State`, a maior fatia no profiler do M1."

## Perguntas que o docente pode fazer

1. **Criar um `State` novo a cada tick não é caro?** Medido: o tick inteiro, já com o teclado e a IA, demora 4,4 µs e usa 648 bytes temporários, que o Python liberta logo. É 0,03% de um frame.
2. **Como mediram a memória?** Com o `tracemalloc`: o pico durante cada tick menos o que havia antes dá os objetos temporários; o que fica no fim mostra se há fuga.
3. **Que erro tiveram na medição?** A lista onde se guardavam os picos estava a ser medida e parecia uma fuga de 395 KiB. Passou para um `array` criado antes da medição.
4. **Porque mediram 5 vezes e usaram a mais rápida?** Porque as outras foram perturbadas pelo resto do PC. A mediana mostra-se ao lado e fica uns 0,2 µs acima (4,5 a 4,6 µs contra 4,3 a 4,4 nas últimas corridas).
5. **O que otimizariam primeiro, se fosse preciso?** A validação do `State`, que é a maior fatia no `cProfile`. Só com uma medição que mostre que é preciso.
6. **Quanto custaram o teclado e a IA?** 0,4 µs por tick (de 4,0 para 4,4), medido antes e depois no mesmo dia. A memória temporária não mudou.
7. **Porque é que o tick subiu de 69 para 110 µs com as balizas?** Por duas razões, que se separaram com uma corrida sem a regra do disco parado. As paredes novas e as verificações do golo custam uns 13 µs. O resto vem de a medição passar a ter jogo: antes, o disco ficava parado no centro, e agora a regra serve-o à IA, que remata e corre a previsão. Continua a ser 0,66% de um frame.
