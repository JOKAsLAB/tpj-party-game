# `party/app.py`

O lado pygame do game loop: abre a janela, lê os eventos, mede o tempo de cada frame, avança o `GameLoop` e desenha. Quase tudo precisa de uma janela, e cobre-o o smoke test (`python -m party --smoke 3`, ver `__main__.md`). A reação aos eventos (`handle_event`) testa-se à parte, com eventos feitos à mão (`tests/test_app.py`). A lógica do loop está em `party/core/loop.py` e testa-se lá.

## O código, bloco a bloco

### Constantes

```python
WINDOW_TITLE: str = "Party game"
WINDOW_SIZE: tuple[int, int] = (int(ARENA_WIDTH), int(ARENA_HEIGHT))  # one world unit per pixel
MAX_FPS: int = 120  # cap on drawing only; the simulation keeps its own tick rate
```

- A janela tem o tamanho da arena, com uma unidade do mundo por píxel. Se um dia a janela mudar de tamanho, a escala entra no desenho, e a física não muda.
- `MAX_FPS` limita só o desenho: sem ele, o loop desenhava milhares de frames por segundo e gastava um núcleo do processador para nada. A simulação corre a 60 ticks por segundo seja qual for este valor, por causa do acumulador.

### `IdleController`

```python
class IdleController:
    """Gives no commands. Stands in for both players until the keyboard and AI controllers exist."""

    def poll(self, tick: int, state: HockeyState) -> list[Command]:
        return []
```

- Um controlador que nunca dá comandos: cumpre o contrato `Controller` sem herdar dele. Ocupa o lugar dos dois jogadores até existirem o teclado e a IA, que são as tarefas seguintes do M1. Por isso, por agora, a janela mostra os tacos parados.

### `run`: abrir e preparar

```python
def run(max_seconds: float | None = None) -> int:
    """Open the window and play until it is closed, Esc is pressed or `max_seconds` pass.
    Returns the last tick simulated."""
    pygame.init()
    try:
        screen = pygame.display.set_mode(WINDOW_SIZE)
        pygame.display.set_caption(WINDOW_TITLE)
        clock = pygame.time.Clock()
        loop = GameLoop(HockeySimulation(), (IdleController(), IdleController()), FixedStep())
        renderer = HockeyRenderer()
        max_ns = None if max_seconds is None else int(max_seconds * NANOSECONDS_PER_SECOND)
        started = last = time.perf_counter_ns()
        running = True
```

- O `try … finally` garante o `pygame.quit()` mesmo que alguma coisa rebente a meio: a janela fecha sempre.
- É aqui que o jogo se monta: a simulação do hóquei, dois controladores e o `FixedStep`. O `GameLoop` recebe-os prontos (injeção de dependências, ver `loop.md`).
- `max_seconds` é para o smoke test: corre esse tempo e sai. Sem ele, joga-se até fechar.
- `time.perf_counter_ns()` é o relógio de maior resolução do Python, em nanossegundos inteiros, e nunca anda para trás. O `Clock` do pygame dá milissegundos, que eram grosseiros demais para frames de 8 ms (120 FPS).

### `handle_event`: a reação a um evento

```python
def handle_event(event: pygame.event.Event, loop: GameLoop[Any]) -> bool:
    """React to one window event; returns False when the player asked to quit."""
    if event.type == pygame.QUIT:
        return False
    if event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE:
        return False
    if event.type == pygame.WINDOWFOCUSLOST:
        loop.pause()
    elif event.type == pygame.WINDOWFOCUSGAINED:
        loop.resume()
    return True
```

- Fechar a janela ou carregar no Esc sai do jogo: a função devolve `False`, e o `run` para.
- Quando a janela perde o foco (alt-tab, clicar noutra janela), o jogo pausa. No regresso, retoma. Um `WINDOWFOCUSGAINED` sem perda de foco antes (ao abrir a janela, por exemplo) não faz nada, porque o `resume` do loop só atua depois de uma pausa (ver `loop.md`).
- Está numa função à parte para se testar sem janela: os testes criam os eventos com `pygame.event.Event(pygame.WINDOWFOCUSLOST)` e veem o loop pausar. Dentro do `run`, a pausa só se testava com alt-tabs à mão. Foi o `qa` que apontou a falta deste teste.
- `GameLoop[Any]`: a função serve qualquer minijogo, por isso não fixa o tipo do estado.

### Os eventos no loop

```python
        while running:
            for event in pygame.event.get():  # never waits: the game keeps moving without input
                if not handle_event(event, loop):
                    running = False
```

- A primeira exigência do game loop (P4 p.24) é não bloquear à espera de input. O `pygame.event.get()` devolve os eventos que houver, mesmo nenhum, e o jogo continua. O `event.wait()` ficaria parado até chegar um.
- A intenção neutra no alt-tab é a outra metade disto: o controlador de teclado vai mandar um `Neutral` quando vir a perda de foco. Durante a pausa ninguém o consulta, e a intenção tem de recomeçar limpa, faça o sistema o que fizer às teclas largadas fora da janela (ADR 0009). Pelo código do SDL2, a perda de foco parece gerar `KEYUP` para as teclas premidas, mas não o confirmámos a correr, e o `Neutral` não depende disso. Entra com o teclado, na tarefa seguinte.

### Um frame: update e render

```python
            now = time.perf_counter_ns()
            loop.advance(now - last)
            last = now
            renderer.draw(screen, loop.previous, loop.current, loop.alpha)
            pygame.display.flip()  # Double Buffer (P4 p.23): the finished frame goes on screen at once
            clock.tick(MAX_FPS)
            if max_ns is not None and now - started >= max_ns:
                running = False
        return loop.current.tick
    finally:
        pygame.quit()
```

- Mede-se quanto tempo passou desde o frame anterior, e o loop corre os ticks que esse tempo vale (0, 1 ou mais).
- O desenho recebe os dois últimos estados e o `alpha`, e desenha entre eles.
- `pygame.display.flip()` é o Double Buffer do ecrã (P4 p.23): o desenho foi feito numa superfície que não se vê (o buffer de trás), e o `flip` mostra-a de uma vez. Sem isto, o monitor podia mostrar um frame a meio de ser desenhado.
- `clock.tick(MAX_FPS)` espera o que falta para o frame durar pelo menos 1/120 s. É a segunda exigência do game loop: controlar o ritmo.
- O tempo da espera conta no frame seguinte, porque o `now` se mede antes do `advance`. Assim nada do tempo real se perde.
- `run` devolve o último tick, para o smoke test verificar que o loop andou.

## Matéria usada

| Tópico | Slides | No código |
|---|---|---|
| Game Loop: não bloquear, controlar o ritmo, input/update/render | P4 p.24 | `event.get()`, `clock.tick`, `advance` e `draw` |
| Double Buffer | P4 p.23 | `pygame.display.flip()` |
| Event loop | P7 | o `for event in pygame.event.get()` (a matéria da P7 explica-se com os eventos, numa tarefa seguinte) |

Fora dos slides: `perf_counter_ns`, os eventos de foco do pygame-ce (`WINDOWFOCUSLOST`, `WINDOWFOCUSGAINED`), o `try … finally`.

## Perguntas que o docente pode fazer

1. **O que faz o loop se o jogador não carregar em nada?** Continua: o `event.get()` não espera. Os ticks correm e o desenho continua.
2. **Para que serve o `clock.tick(120)`, se a simulação tem o seu próprio ritmo?** Para não desenhar milhares de frames por segundo e gastar o processador. A simulação continua a 60 ticks por segundo graças ao acumulador.
3. **Onde está o Double Buffer no ecrã?** No `pygame.display.flip()`: desenha-se na superfície de trás e mostra-se de uma vez.
4. **O que acontece no alt-tab?** O jogo pausa ao perder o foco e retoma ao voltar, sem uma rajada de ticks (o acumulador volta a zero). O controlador de teclado vai juntar o `Neutral`.
5. **Como testam a pausa sem fazer alt-tab?** A reação aos eventos está no `handle_event`, e os testes dão-lhe eventos de foco criados com `pygame.event.Event`.
6. **Porque `perf_counter_ns` e não o tempo que o `clock.tick` devolve?** O `clock.tick` dá milissegundos inteiros, grosseiros para frames de 8 ms; o `perf_counter_ns` dá nanossegundos e nunca anda para trás.
