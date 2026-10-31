# `tests/test_app.py`

Testa a reação da janela aos eventos (`handle_event`, em `party/app.py`): sair, pausar e retomar. O resto da `app.py` precisa de uma janela e cobre-o o smoke test.

## O código, bloco a bloco

### O auxiliar

```python
def _loop() -> GameLoop[HockeyState]:
    return GameLoop(HockeySimulation(), (IdleController(), IdleController()), FixedStep())
```

- Monta o jogo como a `app.py`: o hóquei, dois controladores inativos e o `FixedStep`.

### Sair e continuar

```python
    def test_closing_the_window_or_esc_quits(self) -> None:
        loop = _loop()
        self.assertFalse(handle_event(pygame.event.Event(pygame.QUIT), loop))
        self.assertFalse(handle_event(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_ESCAPE), loop))

    def test_other_keys_keep_playing(self) -> None:
        self.assertTrue(handle_event(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_SPACE), _loop()))
```

- `pygame.event.Event(tipo, campos…)` cria um evento igual aos que o SDL entrega. Não precisa de janela nem de `pygame.init()`.
- Fechar a janela e o Esc devolvem `False`, que para o `run`. Outra tecla não.

### Foco

```python
    def test_losing_focus_pauses_and_regaining_it_resumes(self) -> None:
        loop = _loop()
        self.assertTrue(handle_event(pygame.event.Event(pygame.WINDOWFOCUSLOST), loop))
        self.assertTrue(loop.paused)
        self.assertEqual(loop.advance(NANOSECONDS_PER_SECOND), 0)
        self.assertTrue(handle_event(pygame.event.Event(pygame.WINDOWFOCUSGAINED), loop))
        self.assertFalse(loop.paused)

    def test_focus_gained_without_a_loss_changes_nothing(self) -> None:
        loop = _loop()
        handle_event(pygame.event.Event(pygame.WINDOWFOCUSGAINED), loop)
        self.assertFalse(loop.paused)
```

- Perder o foco pausa: um segundo inteiro não corre nenhum tick. Recuperá-lo retoma. Nenhum dos dois sai do jogo.
- Um `WINDOWFOCUSGAINED` sem perda antes não muda nada. O que ele não faz ao acumulador e aos buffers testa-se no `test_loop.py`.

## Matéria usada

| Tópico | Slides | No código |
|---|---|---|
| Game Loop: o input entra sem bloquear e decide o que o loop faz | P4 p.24 | `handle_event` |

Fora dos slides: eventos sintéticos do pygame para testar sem janela.

## Perguntas que o docente pode fazer

1. **Como testam a pausa sem fazer alt-tab?** Criam o evento de foco à mão, com `pygame.event.Event(pygame.WINDOWFOCUSLOST)`, e dão-no ao `handle_event`, que é o que o `run` chama para cada evento.
2. **Porque é que o `handle_event` saiu do `run`?** Para se testar. Dentro do ciclo do `run`, só se testava com uma janela real e alt-tabs à mão.
