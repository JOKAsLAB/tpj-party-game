# `party/app.py`

O lado pygame do game loop: monta o jogo, abre a janela, lê os eventos, passa as teclas ao controlador de teclado, mede o tempo de cada frame, avança o `GameLoop` e desenha. Quase tudo precisa de uma janela, e cobre-o o smoke test (`python -m party --smoke 3`, ver `__main__.md`). A reação aos eventos (`handle_event`) testa-se à parte, com eventos feitos à mão (`tests/test_app.py`). A lógica do loop está em `party/core/loop.py` e testa-se lá.

## O código, bloco a bloco

### Constantes

```python
WINDOW_TITLE: str = "Party game"
WINDOW_SIZE: tuple[int, int] = (int(ARENA_WIDTH), int(ARENA_HEIGHT))  # one world unit per pixel
MAX_FPS: int = 120  # cap on drawing only; the simulation keeps its own tick rate
```

- A janela tem o tamanho da arena, com uma unidade do mundo por píxel. Se um dia a janela mudar de tamanho, a escala entra no desenho, e a física não muda.
- `MAX_FPS` limita só o desenho: sem ele, o loop desenhava milhares de frames por segundo e gastava um núcleo do processador para nada. A simulação corre a 60 ticks por segundo seja qual for este valor, por causa do acumulador.

### `hockey_against_ai`: montar a partida

```python
def hockey_against_ai(keyboard: KeyboardController) -> GameLoop[HockeyState]:
    """The M1 match: this PC's keyboard plays the left paddle (seat 0), the AI the right (seat 1)."""
    return GameLoop(HockeySimulation(), (keyboard, HockeyAI(seat=1)), FixedStep())
```

- A partida do M1: o hóquei, o teclado deste PC no taco da esquerda e a IA no da direita. A ordem do tuplo é a ordem dos lugares, e o `seat=1` da IA tem de bater com a posição dela no tuplo.
- O teclado vem de fora porque quem o cria também lhe passa as teclas (o `run`). O loop não sabe nada de teclas.
- Está numa função para o jogo, os testes (`tests/test_app.py`) e a medição (`tools/measure_tick.py`) montarem exatamente a mesma partida. Antes, cada um repetia a linha do `GameLoop`. Quando houver menu, é o fluxo do jogo (DFA) que escolhe o minijogo e o modo, e esta função dá lugar a essa escolha.
- Até aqui, os dois lugares eram ocupados por um `IdleController`, que nunca dava comandos. Saiu, porque já não o usava ninguém.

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
        keyboard = KeyboardController()
        loop = hockey_against_ai(keyboard)
        renderer = HockeyRenderer()
        hud = Hud()
        max_ns = None if max_seconds is None else int(max_seconds * NANOSECONDS_PER_SECOND)
        started = last = time.perf_counter_ns()
        running = True
```

- O `try … finally` garante o `pygame.quit()` mesmo que alguma coisa rebente a meio: a janela fecha sempre.
- O desenho é feito por dois objetos: o `HockeyRenderer`, que desenha o hóquei, e o `Hud`, que põe por cima o marcador e, no fim, quem ganhou (`hud.md`). O HUD é do `core` e serve qualquer minijogo.
- É aqui que o jogo se monta: o teclado, com as teclas por omissão (WASD, Q e E, espaço), e a partida contra a IA. O `GameLoop` recebe a simulação, os controladores e o `FixedStep` prontos (injeção de dependências, ver `loop.md`). O `run` guarda o teclado para lhe passar as teclas.
- `max_seconds` é para o smoke test: corre esse tempo e sai. Sem ele, joga-se até fechar.
- `time.perf_counter_ns()` é o relógio de maior resolução do Python, em nanossegundos inteiros, e nunca anda para trás. O `Clock` do pygame dá milissegundos, que eram grosseiros demais para frames de 8 ms (120 FPS).

### `handle_event`: a reação a um evento

```python
def handle_event(
    event: pygame.event.Event, loop: GameLoop[Any], keyboard: KeyboardController, renderer: HockeyRenderer
) -> bool:
    """React to one window event; returns False when the player asked to quit. F3 switches the
    debug drawing on this PC only, so it never becomes a command (ADR 0016)."""
    if event.type == pygame.QUIT:
        return False
    if event.type == pygame.KEYDOWN:
        if event.key == QUIT_KEY:
            return False
        if event.key == DEBUG_KEY:
            renderer.debug = not renderer.debug
        else:
            keyboard.press(event.key)
    elif event.type == pygame.KEYUP:
        keyboard.release(event.key)
    elif event.type == pygame.WINDOWFOCUSLOST:
        loop.pause()
        keyboard.let_go()
    elif event.type == pygame.WINDOWFOCUSGAINED:
        loop.resume()
    return True
```

- Fechar a janela ou carregar no Esc sai do jogo: a função devolve `False`, e o `run` para. O Esc (`QUIT_KEY`, que vem de `keyboard.py`) é verificado antes de a tecla ir para o teclado, por isso fica reservado, e o `KeyBindings` recusa-o: nenhuma ação o pode usar.
- O F3 (`DEBUG_KEY`, também de `keyboard.py`) liga e desliga o modo de debug do desenho (`codigo/party/minigames/hockey/debug.md`): o `not` troca `True` por `False` e vice-versa. Não vai para o teclado, por isso nunca vira comando: o debug é só deste PC e não passa pela rede. Tal como o Esc, o `KeyBindings` recusa-o.
- Qualquer outra tecla, a descer (`KEYDOWN`) ou a subir (`KEYUP`), vai para o controlador de teclado, que decide se é dele e o que quer dizer (ver `codigo/party/core/keyboard.md`). A `app.py` só traduz os eventos do pygame em chamadas: é o único sítio que conhece os tipos de evento.
- Quando a janela perde o foco (alt-tab, clicar noutra janela), o jogo pausa e o teclado larga tudo: esquece as teclas premidas e manda um `Neutral` no tick seguinte (ADR 0009). No regresso, retoma. Um `WINDOWFOCUSGAINED` sem perda de foco antes (ao abrir a janela, por exemplo) não faz nada, porque o `resume` do loop só atua depois de uma pausa (ver `loop.md`).
- Está numa função à parte para se testar sem janela: os testes criam os eventos com `pygame.event.Event(pygame.WINDOWFOCUSLOST)` e veem o loop pausar e o taco parar. Dentro do `run`, só se testava com alt-tabs à mão.
- `GameLoop[Any]`: a função serve qualquer minijogo, por isso não fixa o tipo do estado.

### Os eventos no loop

```python
        while running:
            for event in pygame.event.get():  # never waits: the game keeps moving without input
                if not handle_event(event, loop, keyboard, renderer):
                    running = False
```

- A primeira exigência do game loop é não bloquear à espera de input. Não está escrita no slide (a P4 p.24 só tem o diagrama do ciclo): vem do livro que a P4 diz seguir (p.2), em que o loop "processes user input, but doesn't wait for it" (Nystrom, *Game Programming Patterns*, capítulo "Game Loop", https://gameprogrammingpatterns.com/game-loop.html). O `pygame.event.get()` devolve os eventos que houver, mesmo nenhum, e o jogo continua. O `event.wait()` ficaria parado até chegar um.
- As teclas lidas aqui ainda não mexem em nada: ficam no controlador de teclado até ao próximo tick (Event Queue, P4 pp.34–35). Os eventos chegam uma vez por frame, e os comandos aplicam-se uma vez por tick.
- A intenção neutra no alt-tab é a outra metade disto. Durante a pausa ninguém consulta o teclado, e a intenção tem de recomeçar limpa, faça o sistema o que fizer às teclas largadas fora da janela (ADR 0009). Pelo código do SDL2, a perda de foco parece gerar `KEYUP` para as teclas premidas, mas não o confirmámos a correr. O `Neutral` não depende disso: se esses `KEYUP` chegarem antes da perda de foco, no mesmo frame, o `let_go` tira-os da fila; se chegarem depois, o teclado ignora-os.

### Um frame: update e render

```python
            now = time.perf_counter_ns()
            loop.advance(now - last)
            last = now
            renderer.draw(screen, loop.previous, loop.current, loop.alpha)
            hud.draw(screen, loop.current)  # over the minigame: the score, and who won at the end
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
- O HUD desenha-se depois, por cima, e só precisa do estado atual: o marcador não se interpola, muda de um tick para o outro.
- `pygame.display.flip()` é o Double Buffer do ecrã (P4 p.23): o desenho foi feito numa superfície que não se vê (o buffer de trás), e o `flip` mostra-a de uma vez. Sem isto, o monitor podia mostrar um frame a meio de ser desenhado.
- `clock.tick(MAX_FPS)` espera o que falta para o frame durar pelo menos 1/120 s. É a segunda exigência do game loop: controlar o ritmo.
- O tempo da espera conta no frame seguinte, porque o `now` se mede antes do `advance`. Assim nada do tempo real se perde.
- `run` devolve o último tick, para o smoke test verificar que o loop andou.

## Matéria usada

| Tópico | Slides | No código |
|---|---|---|
| Game Loop: o ciclo input, update, render | P4 p.24 | `event.get()`, `clock.tick`, `advance` e `draw` |
| Double Buffer | P4 p.23 | `pygame.display.flip()` |
| Command: quem pede separado de quem executa | P4 pp.3–4 | as teclas vão para o `KeyboardController`, e o minijogo só vê comandos |
| Event Queue: as teclas esperam pelo tick | P4 pp.34–35 | `keyboard.press` e `keyboard.release` só põem na fila |
| Event loop | P7 | o `for event in pygame.event.get()` (a matéria da P7 explica-se com os eventos, numa tarefa seguinte) |

Fora dos slides: não bloquear à espera de input e controlar o ritmo, que vêm do livro que a P4 segue (Nystrom, capítulo "Game Loop"); `perf_counter_ns`, os eventos de foco do pygame-ce (`WINDOWFOCUSLOST`, `WINDOWFOCUSGAINED`), o `try … finally`.

## Perguntas que o docente pode fazer

1. **O que faz o loop se o jogador não carregar em nada?** Continua: o `event.get()` não espera. Os ticks correm e o desenho continua.
2. **Para que serve o `clock.tick(120)`, se a simulação tem o seu próprio ritmo?** Para não desenhar milhares de frames por segundo e gastar o processador. A simulação continua a 60 ticks por segundo graças ao acumulador.
3. **Onde está o Double Buffer no ecrã?** No `pygame.display.flip()`: desenha-se na superfície de trás e mostra-se de uma vez.
4. **O que acontece no alt-tab?** O jogo pausa ao perder o foco e retoma ao voltar, sem uma rajada de ticks (o acumulador volta a zero). O teclado larga tudo e, no primeiro tick depois de voltar, o `Neutral` para o taco, mesmo que a tecla tenha sido largada noutra janela.
5. **Como testam a pausa sem fazer alt-tab?** A reação aos eventos está no `handle_event`, e os testes dão-lhe eventos de foco criados com `pygame.event.Event`.
6. **Porque `perf_counter_ns` e não o tempo que o `clock.tick` devolve?** O `clock.tick` dá milissegundos inteiros, grosseiros para frames de 8 ms; o `perf_counter_ns` dá nanossegundos e nunca anda para trás.
7. **Porque é que a `app.py` não traduz as teclas em comandos ela própria?** Porque isso juntava os eventos do pygame com as regras das teclas (eixos, toques curtos, alt-tab) num sítio que precisa de janela para ser testado. A `app.py` só encaminha. O `KeyboardController` decide, e testa-se sem janela.
8. **Como jogariam IA contra IA, ou dois jogadores?** Mudando os controladores na `hockey_against_ai`: `(HockeyAI(0), HockeyAI(1))` para IA contra IA. Em rede, o lugar do outro jogador vai ser um controlador da rede. O minijogo não muda.
