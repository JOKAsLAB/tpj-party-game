# `tests/test_app.py`

Testa a reação da janela aos eventos (`handle_event`, em `party/app.py`): sair, passar as teclas ao teclado, pausar e retomar. Quatro testes vão do evento aos tacos, pelo caminho todo: evento, teclado, comando, intenção, simulação e estado. O resto da `app.py` precisa de uma janela e cobre-o o smoke test.

## O código, bloco a bloco

### Os auxiliares

```python
FOCUS_LOST: pygame.event.Event = pygame.event.Event(pygame.WINDOWFOCUSLOST)
FOCUS_GAINED: pygame.event.Event = pygame.event.Event(pygame.WINDOWFOCUSGAINED)
WATCHED_TICKS: int = 10  # the AI sees each state a tick late; ten ticks leave it time to answer


def _game() -> tuple[GameLoop[HockeyState], KeyboardController, HockeyRenderer]:
    keyboard = KeyboardController()
    return hockey_against_ai(keyboard), keyboard, HockeyRenderer()


def _key(event_type: int, key: int) -> pygame.event.Event:
    return pygame.event.Event(event_type, key=key)


def _left_x(loop: GameLoop[HockeyState]) -> float:
    return loop.current.paddles[0].x
```

- `pygame.event.Event(tipo, campos…)` cria um evento igual aos que o SDL entrega. Não precisa de janela nem de `pygame.init()`.
- `_game` monta a partida com a mesma função que a `app.py` usa (`hockey_against_ai`), e devolve também o teclado e o desenho, porque o `handle_event` precisa deles: o teclado para as teclas, o desenho para o F3. O `HockeyRenderer` cria-se sem janela.
- `_left_x` lê onde está o taco do teclado (lugar 0) no último estado.
- `WATCHED_TICKS` é quanto tempo o teste da IA observa. A IA vê cada estado com um tick de atraso, e dez ticks chegam e sobram para ela reagir, se fosse reagir.

### Sair e continuar

```python
    def test_closing_the_window_or_esc_quits(self) -> None:
        loop, keyboard, renderer = _game()
        self.assertFalse(handle_event(pygame.event.Event(pygame.QUIT), loop, keyboard, renderer))
        self.assertFalse(handle_event(_key(pygame.KEYDOWN, pygame.K_ESCAPE), loop, keyboard, renderer))

    def test_other_keys_keep_playing(self) -> None:
        loop, keyboard, renderer = _game()
        self.assertTrue(handle_event(_key(pygame.KEYDOWN, pygame.K_SPACE), loop, keyboard, renderer))
        self.assertTrue(handle_event(_key(pygame.KEYUP, pygame.K_SPACE), loop, keyboard, renderer))
```

- Fechar a janela e o Esc devolvem `False`, que para o `run`. Outra tecla, a descer ou a subir, não.

```python
    def test_f3_switches_the_debug_drawing_and_keeps_playing(self) -> None:
        loop, keyboard, renderer = _game()
        self.assertFalse(renderer.debug)
        self.assertTrue(handle_event(_key(pygame.KEYDOWN, DEBUG_KEY), loop, keyboard, renderer))
        self.assertTrue(renderer.debug)
        handle_event(_key(pygame.KEYUP, DEBUG_KEY), loop, keyboard, renderer)
        handle_event(_key(pygame.KEYDOWN, DEBUG_KEY), loop, keyboard, renderer)
        self.assertFalse(renderer.debug)
```

- O F3 liga o modo de debug sem sair do jogo (devolve `True`), e carregar outra vez desliga-o. Largar a tecla (`KEYUP`) não muda nada: só conta a descida.

### Do teclado ao taco

```python
    def test_keys_reach_the_left_paddle_through_the_keyboard(self) -> None:
        loop, keyboard, renderer = _game()
        start = _left_x(loop)
        handle_event(_key(pygame.KEYDOWN, pygame.K_d), loop, keyboard, renderer)
        loop.advance(TICK_NS)
        self.assertGreater(_left_x(loop), start)
```

- Um `KEYDOWN` do D e um tick depois, o taco da esquerda está mais à direita. Prova o caminho inteiro: o `handle_event` passa a tecla ao teclado, o loop pede-lhe comandos, o `Move` escreve a intenção e a simulação move o taco.

```python
    def test_letting_go_of_a_key_stops_the_paddle(self) -> None:
        loop, keyboard, renderer = _game()
        handle_event(_key(pygame.KEYDOWN, pygame.K_d), loop, keyboard, renderer)
        loop.advance(TICK_NS)
        moved_to = _left_x(loop)
        handle_event(_key(pygame.KEYUP, pygame.K_d), loop, keyboard, renderer)
        loop.advance(TICK_NS)
        self.assertEqual(_left_x(loop), moved_to)

    def test_the_ai_plays_the_right_paddle_whatever_the_left_one_does(self) -> None:
        loop, keyboard, renderer = _game()
        left_start, right_start = _left_x(loop), loop.current.paddles[1]
        handle_event(_key(pygame.KEYDOWN, pygame.K_d), loop, keyboard, renderer)
        for _ in range(WATCHED_TICKS):
            loop.advance(TICK_NS)
        self.assertGreater(_left_x(loop), left_start)  # the left paddle did move
        self.assertEqual(loop.current.paddles[1], right_start)  # on its spot, level with the puck
```

- Largar o D para o taco no tick seguinte. Sem este teste, um `handle_event` que esquecesse os `KEYUP` passava em todos os outros, e no jogo o taco nunca mais parava.
- A IA joga no taco da direita. Com o D premido durante dez ticks, o taco da esquerda anda e o da direita não sai do sítio, porque já está na sua linha, à altura do disco parado. Se a IA fosse montada com o lugar errado (`HockeyAI(seat=0)` na posição 1 do tuplo), leria o taco da esquerda a afastar-se da baliza "dela" e mexeria o da direita, e o teste falhava.
- Os dois nasceram de um teste de mutação: trocar `keyboard.release(event.key)` por `pass`, ou `seat=1` por `seat=0`, deixava os testes todos a passar. Agora cada uma dessas mudanças faz falhar um teste (verificado numa cópia do código).

### Foco

```python
    def test_losing_focus_pauses_and_regaining_it_resumes(self) -> None:
        loop, keyboard, renderer = _game()
        self.assertTrue(handle_event(FOCUS_LOST, loop, keyboard, renderer))
        self.assertTrue(loop.paused)
        self.assertEqual(loop.advance(NANOSECONDS_PER_SECOND), 0)
        self.assertTrue(handle_event(FOCUS_GAINED, loop, keyboard, renderer))
        self.assertFalse(loop.paused)

    def test_focus_gained_without_a_loss_changes_nothing(self) -> None:
        loop, keyboard, renderer = _game()
        handle_event(FOCUS_GAINED, loop, keyboard, renderer)
        self.assertFalse(loop.paused)
```

- Perder o foco pausa: um segundo inteiro não corre nenhum tick. Recuperá-lo retoma. Nenhum dos dois sai do jogo.
- Um `WINDOWFOCUSGAINED` sem perda antes não muda nada. O que ele não faz ao acumulador e aos buffers testa-se no `test_loop.py`.

### O alt-tab com uma tecla premida

```python
    def test_a_key_held_through_an_alt_tab_stops_on_the_first_tick_back(self) -> None:
        """The key goes up in another window, so its release never arrives; the Neutral stops it."""
        loop, keyboard, renderer = _game()
        handle_event(_key(pygame.KEYDOWN, pygame.K_d), loop, keyboard, renderer)
        loop.advance(TICK_NS)
        moved_to = _left_x(loop)
        handle_event(FOCUS_LOST, loop, keyboard, renderer)
        handle_event(FOCUS_GAINED, loop, keyboard, renderer)
        loop.advance(TICK_NS)
        self.assertEqual(_left_x(loop), moved_to)
```

- O caso que motivou o `Neutral` (ADR 0009): o jogador tem o D premido, faz alt-tab e larga a tecla noutra janela. O `KEYUP` nunca chega ao jogo. Ao voltar, o primeiro tick já não move o taco.
- Confirmou-se que o teste tem dentes: com a pausa e o regresso feitos sem o `let_go`, o taco anda nesse tick, e o teste falharia.

## Matéria usada

| Tópico | Slides | No código |
|---|---|---|
| Game Loop: o input é a primeira fase do ciclo | P4 p.24 | `handle_event` |
| Command: a tecla chega ao taco como comando | P4 pp.3–4 | `test_keys_reach_the_left_paddle_through_the_keyboard` |

Fora dos slides: eventos sintéticos do pygame para testar sem janela.

## Perguntas que o docente pode fazer

1. **Como testam a pausa sem fazer alt-tab?** Criam o evento de foco à mão, com `pygame.event.Event(pygame.WINDOWFOCUSLOST)`, e dão-no ao `handle_event`, que é o que o `run` chama para cada evento.
2. **Porque é que o `handle_event` saiu do `run`?** Para se testar. Dentro do ciclo do `run`, só se testava com uma janela real e alt-tabs à mão.
3. **Como sabem que uma tecla presa no alt-tab não deixa o taco a andar?** Pelo `test_a_key_held_through_an_alt_tab_stops_on_the_first_tick_back`: o D é premido, o foco perde-se e volta sem `KEYUP`, e o taco não anda no tick seguinte.
4. **Como sabem que a IA está no taco certo?** Pelo `test_the_ai_plays_the_right_paddle_whatever_the_left_one_does`: com o lugar trocado, o taco da direita mexia-se quando o da esquerda anda, e o teste falha.
