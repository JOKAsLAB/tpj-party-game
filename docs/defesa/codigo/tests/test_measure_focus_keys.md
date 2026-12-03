# `tests/test_measure_focus_keys.py`

**Em resumo:** os testes do [`measure_focus_keys`](../tools/measure_focus_keys.md). A maior parte testa a parte que tira a conclusão: dado um registo de teclas e de perdas de foco, diz onde chegou cada «tecla largada» e se alguma chegou cedo demais. São quinze: dez com registos escritos à mão, três do resumo e dois do ciclo da janela, com a fila verdadeira do pygame e sem ecrã. A perda de foco verdadeira e a mão só se testam ao correr o script.

## O código, bloco a bloco

### O registo de mentira

**Problema:** cada teste precisa de um registo curto, em que só contam o frame, o tipo de aviso e a tecla.

```python
FRAME_MS: float = 4.0  # a frame at 240 FPS: the times of the log only matter for the lookback
SPACE: int = pygame.K_SPACE
D: int = pygame.K_d
FAST_CAP: int = 1_000  # frames per second for the window test: it only needs one frame
WINDOW: tuple[int, int] = (1, 1)  # the dummy driver's window: flip needs one, of any size


def _at(frame: int, kind: Kind, key: int = NO_KEY) -> Seen:
    return Seen(frame, frame * FRAME_MS, kind, key)
```

- O `_at` cria uma linha do registo no frame dado, com o tempo a 4 ms por frame, como num ecrã de 240 Hz. O tempo só conta para a janela dos 100 ms (`LOOKBACK_MS`).
- O `FAST_CAP` e o `WINDOW` são do teste do ciclo da janela, no fim.
- O `unittest` explica-se no [`bases.md`](../../bases.md#testes-com-unittest).

### No mesmo frame, antes da perda de foco: a tempo

**Problema:** é o caso que o jogo já trata. O teste prova que o script não o marca como perigoso.

```python
    def test_a_key_up_before_the_loss_in_its_frame_is_on_time(self) -> None:
        log = [_at(1, Kind.DOWN, SPACE), _at(9, Kind.UP, SPACE), _at(9, Kind.FOCUS_LOST)]
        losses = focus_losses(log)
        self.assertEqual(losses, [FocusLoss(9, (KeyUp(SPACE, 0, True),))])
        self.assertEqual(early_key_ups(losses), [])
```

- O Espaço desce no frame 1 e, no frame 9, sobe logo antes da perda de foco. É o que o SDL deve fazer se largar as teclas ao perder o foco.
- O resultado é `KeyUp(SPACE, 0, True)`: no mesmo frame (0) e antes da perda de foco (`True`). O `early_key_ups` não o apanha, porque no jogo o `let_go` deita fora esse lançamento antes de qualquer tick.

### Um frame antes: cedo demais

**Problema:** é o caso que o ADR 0010 deixou por verificar. O script tem de o apontar.

```python
    def test_a_key_up_a_frame_before_the_loss_is_early(self) -> None:
        log = [_at(1, Kind.DOWN, SPACE), _at(8, Kind.UP, SPACE), _at(9, Kind.FOCUS_LOST)]
        losses = focus_losses(log)
        self.assertEqual(losses, [FocusLoss(9, (KeyUp(SPACE, -1, True),))])
        self.assertEqual(early_key_ups(losses), [KeyUp(SPACE, -1, True)])
```

- O Espaço sobe no frame 8 e o foco perde-se no 9: a distância é -1. O `early_key_ups` devolve-o, e o resumo dá a conclusão `EARLY`.
- Sem este teste, um `early_key_ups` que devolvesse sempre uma lista vazia passava nos outros quatro, e o script dizia sempre que estava tudo bem.

### Premida na perda de foco: o `KEYUP` vem depois, ou nunca

**Problema:** uma tecla ainda em baixo quando o foco se perde pode subir depois, ainda no mesmo frame, mais tarde ou nunca.

```python
    def test_a_key_held_at_the_loss_gets_its_key_up_after_it_or_never(self) -> None:
        log = [
            _at(1, Kind.DOWN, SPACE), _at(2, Kind.DOWN, D), _at(9, Kind.FOCUS_LOST), _at(9, Kind.UP, D),
            _at(40, Kind.FOCUS_GAINED),
        ]
        losses = focus_losses(log)
        self.assertEqual(losses, [FocusLoss(9, (KeyUp(SPACE, None, False), KeyUp(D, 0, False)))])
        self.assertEqual(early_key_ups(losses), [])
```

- O D sobe no mesmo frame, mas depois da perda de foco: `KeyUp(D, 0, False)`. No jogo, esse `KEYUP` chega à pausa e não ao teclado.
- O Espaço nunca sobe: `KeyUp(SPACE, None, False)`.
- Nenhum dos dois é cedo demais. A ordem do resultado é a ordem em que as teclas desceram, porque o `held` é um dicionário.

### Largada há muito tempo: fica de fora

**Problema:** uma tecla que a mão largou bem antes do alt-tab não tem nada a ver com a perda de foco, e não pode aparecer como um `KEYUP` adiantado.

```python
    def test_a_key_let_go_longer_ago_than_the_lookback_is_left_out(self) -> None:
        loss_frame = 2 + int(LOOKBACK_MS / FRAME_MS) + 1
        log = [_at(1, Kind.DOWN, D), _at(2, Kind.UP, D), _at(loss_frame, Kind.FOCUS_LOST)]
        self.assertEqual(focus_losses(log), [FocusLoss(loss_frame, ())])
```

- O D sobe no frame 2, e o foco perde-se um frame depois de passarem os 100 ms (frame 28, a 104 ms). A perda de foco fica sem teclas.
- O frame vem do `LOOKBACK_MS`: se a constante mudar, o teste continua a pôr a tecla logo a seguir à fronteira.

### Duas perdas de foco: cada uma com as suas teclas

**Problema:** numa corrida fazem-se várias tentativas, e uma tecla de uma não pode aparecer na seguinte.

```python
    def test_each_loss_reports_its_own_keys(self) -> None:
        log = [
            _at(1, Kind.DOWN, SPACE), _at(5, Kind.UP, SPACE), _at(5, Kind.FOCUS_LOST), _at(60, Kind.FOCUS_GAINED),
            _at(70, Kind.DOWN, D), _at(80, Kind.FOCUS_LOST), _at(90, Kind.UP, D),
        ]
        self.assertEqual(
            focus_losses(log),
            [FocusLoss(5, (KeyUp(SPACE, 0, True),)), FocusLoss(80, (KeyUp(D, 10, False),))],
        )
```

- Na primeira perda de foco, o Espaço sobe no mesmo frame. Na segunda, o D estava em baixo e sobe 10 frames depois.
- O Espaço não volta a aparecer na segunda, porque subiu 300 ms antes dela, fora dos 100 ms.

### Duas perdas de foco seguidas: cada `KEYUP` conta uma vez

**Problema:** com duas perdas de foco a menos de 100 ms uma da outra, um `KEYUP` da primeira cabia também na janela da segunda e aparecia lá como adiantado.

```python
    def test_a_key_up_counts_for_its_own_loss_only_even_with_the_next_one_close(self) -> None:
        log = [
            _at(1, Kind.DOWN, SPACE), _at(5, Kind.UP, SPACE), _at(5, Kind.FOCUS_LOST), _at(7, Kind.FOCUS_GAINED),
            _at(10, Kind.FOCUS_LOST),
        ]
        losses = focus_losses(log)
        self.assertEqual(losses, [FocusLoss(5, (KeyUp(SPACE, 0, True),)), FocusLoss(10, ())])
        self.assertEqual(early_key_ups(losses), [])

    def test_a_key_up_that_came_after_a_loss_is_not_reported_again_at_the_next(self) -> None:
        log = [
            _at(1, Kind.DOWN, D), _at(5, Kind.FOCUS_LOST), _at(5, Kind.UP, D), _at(7, Kind.FOCUS_GAINED),
            _at(10, Kind.FOCUS_LOST),
        ]
        losses = focus_losses(log)
        self.assertEqual(losses, [FocusLoss(5, (KeyUp(D, 0, False),)), FocusLoss(10, ())])
        self.assertEqual(early_key_ups(losses), [])
```

- No primeiro, o Espaço sobe antes da primeira perda de foco, no frame 5. A segunda vem no frame 10, 20 ms depois. Antes da correção, o Espaço aparecia também na segunda, a 5 frames de distância, e o resumo dizia `EARLY`.
- No segundo, o D sobe depois da primeira perda de foco, com a janela fora. Esse `KEYUP` já conta para a primeira (`KeyUp(D, 0, False)`) e não pode voltar a contar para a segunda.
- Os dois testes falharam antes da correção, que é esvaziar o `let_go` quando a janela recupera o foco. É a regra da casa para um bug: primeiro o teste que o mostra, depois a correção.

### Uma tecla largada e premida outra vez

**Problema:** uma tecla pode subir e descer várias vezes antes do alt-tab, e só o último `KEYUP` diz alguma coisa.

```python
    def test_a_key_let_go_and_pressed_again_counts_as_held_and_not_as_early(self) -> None:
        log = [
            _at(1, Kind.DOWN, SPACE), _at(3, Kind.UP, SPACE), _at(5, Kind.DOWN, SPACE), _at(9, Kind.FOCUS_LOST),
            _at(9, Kind.UP, SPACE),
        ]
        self.assertEqual(focus_losses(log), [FocusLoss(9, (KeyUp(SPACE, 0, False),))])

    def test_a_key_let_go_twice_before_the_loss_reports_its_last_key_up(self) -> None:
        log = [
            _at(1, Kind.DOWN, SPACE), _at(3, Kind.UP, SPACE), _at(5, Kind.DOWN, SPACE), _at(9, Kind.UP, SPACE),
            _at(9, Kind.FOCUS_LOST),
        ]
        self.assertEqual(focus_losses(log), [FocusLoss(9, (KeyUp(SPACE, 0, True),))])
```

- No primeiro, o Espaço sobe no frame 3 e desce outra vez no 5: está em baixo na perda de foco. O `KEYUP` do frame 3 fica de fora, porque a tecla está no `held`. Sem o `key not in held`, aparecia como adiantado 6 frames.
- No segundo, o Espaço sobe duas vezes. Conta a do frame 9, a última. Se o script guardasse o primeiro `KEYUP`, dava -6 e um falso `EARLY`.

### Exatamente na fronteira dos 100 ms

**Problema:** a janela de 100 ms tem de incluir a própria fronteira, como diz a constante.

```python
    def test_a_key_up_exactly_the_lookback_before_the_loss_is_reported(self) -> None:
        log = [Seen(1, 0.0, Kind.DOWN, D), Seen(2, 0.0, Kind.UP, D), Seen(30, LOOKBACK_MS, Kind.FOCUS_LOST)]
        self.assertEqual(focus_losses(log), [FocusLoss(30, (KeyUp(D, -28, True),))])
```

- Aqui o tempo escreve-se à mão, sem o `_at`: o `KEYUP` aos 0 ms e a perda de foco aos 100 ms certos. O D entra, a 28 frames. Com `<` em vez de `<=`, ficava de fora.
- Com o teste da tecla largada há mais de 100 ms, fica fechada a fronteira dos dois lados.

### O resumo

**Problema:** o resumo é o que a pessoa ao teclado lê, e as frases têm de dizer o que o registo diz.

```python
    def test_with_no_loss_it_says_so(self) -> None:
        self.assertEqual(summary([]), NO_LOSS)

    def test_a_loss_with_no_key_says_so_and_is_on_time(self) -> None:
        self.assertEqual(summary([FocusLoss(5, ())]).splitlines(), ["Focus lost in frame 5:", "  no key held", ON_TIME])
```

- Sem perdas de foco, o resumo é só o aviso `NO_LOSS`. Uma perda de foco sem teclas dá a linha `no key held` e a conclusão `ON_TIME`.
- O `splitlines` parte o texto nas mudanças de linha, para comparar linha a linha.

**Problema:** cada uma das quatro frases do `_describe` tem de sair no caso certo, e um só `KEYUP` adiantado tem de mudar a conclusão.

```python
    def test_each_key_up_reads_as_where_it_came_and_one_frame_early_turns_the_verdict(self) -> None:
        losses = [
            FocusLoss(9, (KeyUp(SPACE, 0, True), KeyUp(D, 3, False))),
            FocusLoss(40, (KeyUp(SPACE, -1, True), KeyUp(D, None, False))),
        ]
        self.assertEqual(summary(losses).splitlines(), [
            "Focus lost in frame 9:",
            "  space: KEYUP before the loss, in the same frame",
            "  d: KEYUP after the loss, 3 frame(s) later",
            "Focus lost in frame 40:",
            "  space: KEYUP before the loss, 1 frame(s) earlier",
            "  d: no KEYUP until the end",
            EARLY,
        ])
```

- Os quatro `KeyUp` cobrem as quatro frases: no mesmo frame, mais tarde, mais cedo e nunca. O `_describe` é privado e testa-se pelo `summary`, que é quem o usa.
- Basta o Espaço adiantado um frame, na segunda perda de foco, para a conclusão passar a `EARLY`.

### O ciclo da janela, com a fila verdadeira do pygame

**Problema:** o `watch` e o `_seen` leem a fila do pygame, e testá-los pede uma fila verdadeira, sem ecrã e sem ninguém ao teclado.

```python
    def setUp(self) -> None:
        self.enterContext(mock.patch.dict(os.environ, {"SDL_VIDEODRIVER": "dummy"}))
        pygame.display.init()
        self.addCleanup(pygame.display.quit)
        pygame.display.set_mode(WINDOW)
        pygame.event.clear()
```

- O driver `dummy` do SDL faz uma janela que não aparece. O `mock.patch.dict` muda a variável de ambiente só durante o teste. O `flip` do `watch` precisa de uma janela, e qualquer tamanho serve.
- O `addCleanup` fecha o ecrã no fim, mesmo que o teste falhe, e o `clear` esvazia a fila, para não sobrarem eventos de outro teste.

**Problema:** o teste tem de pôr na fila o que o SDL mandou num alt-tab, mais um evento que o script ignora, e ver o que fica registado e o que sai na consola.

```python
    def test_the_window_logs_the_keys_and_the_focus_in_one_frame_and_esc_ends(self) -> None:
        pressed = defaultdict(bool, {D: True, pygame.K_RETURN: True, pygame.K_LALT: True})  # down at the focus gain
        self.enterContext(mock.patch("pygame.key.get_pressed", return_value=pressed))
        for event in (
            pygame.event.Event(pygame.KEYUP, key=SPACE), pygame.event.Event(pygame.WINDOWFOCUSLOST),
            pygame.event.Event(pygame.MOUSEMOTION), pygame.event.Event(pygame.WINDOWFOCUSGAINED),
            pygame.event.Event(pygame.KEYDOWN, key=pygame.K_ESCAPE),
        ):
            pygame.event.post(event)
        console = io.StringIO()
        with contextlib.redirect_stdout(console):
            log = watch(FAST_CAP)
        self.assertEqual(
            [(seen.frame, seen.kind, seen.key, seen.down) for seen in log],
            [(1, Kind.UP, SPACE, ()), (1, Kind.FOCUS_LOST, NO_KEY, ()), (1, Kind.FOCUS_GAINED, NO_KEY, (D,))],
        )  # the mouse is not logged, the Enter and the Alt are not a player's keys, and the Esc ends
        lines = console.getvalue().splitlines()
        self.assertEqual(len(lines), len(log))  # each event printed as it was logged
        self.assertTrue(lines[0].endswith("KEYUP             space"))
        self.assertTrue(lines[2].endswith("game keys down: d"))
```

- O `get_pressed` troca-se por um `mock` que diz que o D, o Enter e o Alt estão em baixo. Um `defaultdict(bool, ...)` dá `False` a qualquer outra tecla, como o SDL. O `_seen` só guarda o D, porque o Enter e o Alt não são teclas do jogador.
- Os cinco eventos entram na fila antes do `watch` e saem todos no frame 1, de uma vez, como no jogo. O movimento do rato não fica no registo, e o Esc acaba o ciclo sem linha.
- O `redirect_stdout` apanha o que o script escreve na consola. Há uma linha por evento registado, com o `_line` a acabar no nome da tecla ou nas teclas em baixo.

**Problema:** fechar a janela também tem de acabar o registo.

```python
    def test_closing_the_window_ends_too(self) -> None:
        pygame.event.post(pygame.event.Event(pygame.QUIT))
        self.assertEqual(watch(FAST_CAP), [])
```

- O `QUIT` é o evento de fechar a janela. O `watch` devolve o registo, aqui vazio.

## Matéria usada

| Tópico | Slides | No código |
|---|---|---|
| Esvaziar a fila de eventos uma vez, no início do frame | P7 p.13 | `test_the_window_logs_the_keys_and_the_focus_in_one_frame_and_esc_ends`: os cinco eventos saem no frame 1 |
| Testar o frame inteiro: os eventos na fila, a entrega e a reação | P7 p.28 | o `WatchTest`: eventos na fila verdadeira com o `pygame.event.post`, um frame do `watch` e o registo que sai dele |
| Event Queue: a fila guarda os eventos pela ordem em que chegaram | P4 pp.34–35 | os registos pela ordem da fila, e o `before_loss` |

Fora dos slides: o driver `dummy` do SDL, o `mock.patch` e o `mock.patch.dict`, o `defaultdict`, o `redirect_stdout`, os testes de mutação e a fronteira testada dos dois lados.

## O que dizer na defesa

Os testes provam que a ferramenta lê bem um registo: quando um `KEYUP` chega cedo demais, ela diz `EARLY`, e quando não chega, não diz. Dois testes nasceram de um bug que a revisão encontrou, e falhavam antes da correção. Para saber se os testes apanham erros, mudámos o código de propósito em sete sítios, e cada mudança fez falhar pelo menos um teste.

## Perguntas que o docente pode fazer

1. **Estes testes provam o que o SDL faz?** Não. Provam que o script lê bem um registo e que o ciclo da janela regista o que está na fila. O que o SDL faz num alt-tab só se vê ao correr o script com uma janela verdadeira e alguém ao teclado, e o resultado está na explicação do script.
2. **Porque é que o caso perigoso tem um teste, se esperam que não aconteça?** Porque é o caso que o script existe para apanhar. Se o `early_key_ups` não o apanhasse, o resumo dizia sempre que estava tudo bem, e a verificação não valia nada.
3. **Como sabem que os testes apanham erros?** Por testes de mutação: mudámos o código de propósito, uma coisa de cada vez, e corremos os testes. Tirar o `key not in held`, trocar `<=` por `<`, tirar o `clear`, trocar `< 0` por `<= 0`, guardar o primeiro `KEYUP` em vez do último, tirar o filtro das teclas do jogador e trocar «antes» por «depois»: todas fizeram falhar um teste. Duas sobreviveram à primeira ronda, e os testes da tecla largada duas vezes e do Enter premido nasceram delas.
4. **Como testam o `watch` sem ecrã?** Com o driver `dummy` do SDL, que faz uma janela invisível, e pondo os eventos na fila com o `pygame.event.post`. O que não se consegue assim é perder o foco de verdade: esse aviso entra na fila à mão.
