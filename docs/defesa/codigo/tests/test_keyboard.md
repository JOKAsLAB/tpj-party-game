# `tests/test_keyboard.py`

**Em resumo:** estes testes usam o teclado do jogo sem ninguém carregar em teclas: fingem premir e largar teclas e verificam que saem os comandos certos. Cobrem andar, carregar e lançar, o que acontece quando se sai da janela e se volta, e a troca de teclas.

Testa o controlador de teclado (`party/core/keyboard.py`) sem janela: dá-lhe teclas com `press` e `release`, chama o `poll` e compara os comandos que saem. São 24 testes: os eixos, o carregar, os casos estranhos das teclas, o alt-tab, as teclas já premidas ao voltar ao jogo e o mapa de teclas.

## O código, bloco a bloco

### Os auxiliares

**Problema:** o teclado pede um estado que não lê, e cada teste ia repetir a criação do teclado e a cópia da lista que ele reutiliza.

```python
STATE: HockeyState = HockeySimulation().initial_state()  # the keyboard never reads it; any will do


def _intent_after(commands: Sequence[Command]) -> PlayerIntent:
    intent = PlayerIntent()
    for command in commands:
        command.execute(intent)
    return intent


class KeyboardControllerTest(unittest.TestCase):
    def setUp(self) -> None:
        self.keyboard = KeyboardController()

    def poll(self, tick: int = 1) -> list[Command]:
        return list(self.keyboard.poll(tick, STATE))  # a copy: the keyboard reuses its list
```

- O `poll` pede um estado, mas o teclado não o lê. Qualquer um serve, e o do tick 0 do hóquei é o mais simples de ter.
- `_intent_after` executa os comandos numa intenção nova, como o loop faz. Serve para testar o efeito de uma sequência e não só a lista: um `Charge` seguido de `Release` tem de deixar `released` a verdadeiro.
- O auxiliar `poll` copia a lista, porque o controlador reutiliza a sua: sem a cópia, a lista de um `poll` mudava no seguinte.
- Os comandos comparam-se com `==` porque são dataclasses: `Move(1, 0.0, -1.0) == Move(1, 0.0, -1.0)` compara os campos e o tipo.

### Os eixos

**Problema:** o taco tem de andar enquanto a tecla está premida e parar quando ela sobe, e duas teclas opostas têm de se anular.

```python
    def test_holding_a_key_moves_once_and_letting_go_stops(self) -> None:
        self.keyboard.press(pygame.K_w)
        self.assertEqual(self.poll(1), [Move(1, 0.0, -1.0)])
        self.assertEqual(self.poll(2), [])  # still held: the intent keeps the last Move
        self.keyboard.release(pygame.K_w)
        self.assertEqual(self.poll(3), [Move(3, 0.0, 0.0)])

    def test_wasd_gives_each_direction_and_the_diagonals(self) -> None:
        cases: dict[tuple[int, ...], tuple[float, float]] = {
            (pygame.K_w,): (0.0, -1.0),
            (pygame.K_s,): (0.0, 1.0),
            (pygame.K_a,): (-1.0, 0.0),
            (pygame.K_d,): (1.0, 0.0),
            (pygame.K_w, pygame.K_d): (1.0, -1.0),
            (pygame.K_s, pygame.K_a): (-1.0, 1.0),
        }
        for keys, (x, y) in cases.items():
            with self.subTest(keys=keys):
                keyboard = KeyboardController()
                for key in keys:
                    keyboard.press(key)
                self.assertEqual(keyboard.poll(1, STATE), [Move(1, x, y)])

    def test_opposite_keys_cancel_out(self) -> None:
        self.keyboard.press(pygame.K_a)
        self.assertEqual(self.poll(1), [Move(1, -1.0, 0.0)])
        self.keyboard.press(pygame.K_d)
        self.assertEqual(self.poll(2), [Move(2, 0.0, 0.0)])
        self.keyboard.release(pygame.K_a)
        self.assertEqual(self.poll(3), [Move(3, 1.0, 0.0)])
```

- O primeiro prova as duas regras do `Move`: sai quando a tecla desce, não se repete enquanto ela está premida, e sai outra vez (a zeros) quando ela sobe.
- `test_wasd_gives_each_direction_and_the_diagonals` percorre as quatro direções e duas diagonais com `subTest`, que mostra qual dos casos falhou, se falhar. A diagonal sai com comprimento √2, porque quem a normaliza é o taco (`tests/test_hockey_simulation.py` testa-o).
- A e D juntas dão zero, e largar a A deixa a D a mandar.
- `test_a_movement_tap_between_two_ticks_moves_nothing`: o D premido e largado antes do `poll` não dá nenhum comando. É o contrário do espaço, e é de propósito: os eixos são o que está premido quando o tick corre (ver o `poll` no `keyboard.md`).
- `test_q_and_e_turn_the_aim` faz o mesmo para o `Aim`: Q dá -1, E dá 1.

### Carregar e lançar

**Problema:** um toque no espaço mais curto do que um frame não se pode perder, ou o disparo nunca acontecia.

```python
    def test_a_tap_shorter_than_a_frame_still_shoots(self) -> None:
        self.keyboard.press(pygame.K_SPACE)
        self.keyboard.release(pygame.K_SPACE)
        commands = self.poll()
        self.assertEqual(commands, [Charge(1), Release(1)])
        self.assertTrue(_intent_after(commands).released)

    def test_queued_presses_keep_their_order_and_take_the_tick_of_the_poll(self) -> None:
        for _ in range(2):
            self.keyboard.press(pygame.K_SPACE)
            self.keyboard.release(pygame.K_SPACE)
        self.assertEqual(self.poll(7), [Charge(7), Release(7), Charge(7), Release(7)])
```

- É a razão de ser da fila (ADR 0010): premir e largar o espaço antes do tick seguinte dá os dois comandos, pela ordem, e o lançamento acontece. Com `pygame.key.get_pressed()`, este toque não se via.
- O segundo prova que a fila é FIFO e que os comandos levam o tick do `poll` que os entrega (7), e não um tick do momento em que a tecla desceu, que o teclado não conhece.

### Os casos estranhos das teclas

**Problema:** o teclado recebe eventos que não fazem sentido, como a repetição de uma tecla já premida ou o largar de uma que foi premida noutra janela, e nenhum deles pode carregar ou lançar.

```python
    def test_a_repeated_press_of_a_held_key_changes_nothing(self) -> None:
        self.keyboard.press(pygame.K_SPACE)
        self.keyboard.press(pygame.K_SPACE)
        self.assertEqual(self.poll(), [Charge(1)])

    def test_a_release_without_its_press_changes_nothing(self) -> None:
        self.keyboard.release(pygame.K_SPACE)  # pressed before the window had focus
        self.keyboard.release(pygame.K_w)
        self.assertEqual(self.poll(), [])
```

- Um `KEYDOWN` repetido (a repetição automática do teclado) não dá dois `Charge`.
- Um `KEYUP` sem `KEYDOWN` (a tecla foi premida noutra janela) não lança nem para nada.
- `test_keys_without_an_action_are_ignored`: o X não faz nada.
- **O U** (#38): `test_u_asks_to_undo_once_on_the_way_down` prova que o U dá um `Undo` quando desce, e que a repetição e o largar não dão outro. `test_an_undo_key_held_as_play_starts_does_not_undo` prova que um U já premido ao voltar ao jogo não desfaz nada, e que o toque seguinte desfaz.

### O alt-tab

**Problema:** ao voltar de um alt-tab, o jogo não sabe que teclas se largaram entretanto, e o taco não pode continuar a andar nem lançar sozinho.

```python
    def test_letting_go_sends_neutral_and_forgets_the_held_keys(self) -> None:
        self.keyboard.press(pygame.K_w)
        self.keyboard.press(pygame.K_SPACE)
        held = self.poll(1)
        self.keyboard.let_go()
        commands = self.poll(2)
        self.assertEqual(commands, [Neutral(2)])
        self.assertEqual(_intent_after([*held, *commands]), PlayerIntent())
        self.keyboard.release(pygame.K_w)  # releases that arrive late change nothing
        self.keyboard.release(pygame.K_SPACE)  # and do not shoot
        self.assertEqual(self.poll(3), [])

    def test_a_release_just_before_letting_go_does_not_shoot(self) -> None:
        """In case the system sends the releases before the focus loss, in the same frame."""
        self.keyboard.press(pygame.K_SPACE)
        self.poll(1)
        self.keyboard.release(pygame.K_SPACE)
        self.keyboard.let_go()
        commands = self.poll(2)
        self.assertEqual(commands, [Neutral(2)])
        self.assertFalse(_intent_after(commands).released)

    def test_keys_pressed_after_letting_go_count_after_the_neutral(self) -> None:
        self.keyboard.let_go()
        self.keyboard.press(pygame.K_d)
        commands = self.poll()
        self.assertEqual(commands, [Neutral(1), Move(1, 1.0, 0.0)])
        self.assertEqual(_intent_after(commands).move_x, 1.0)
```

- O primeiro reproduz o alt-tab com o W e o espaço premidos. Depois do `let_go` sai só o `Neutral`, e a intenção, depois de tudo, é a neutra (`PlayerIntent()`): nem anda nem carrega. Os `KEYUP` que chegam depois não fazem nada, e o espaço não lança.
- O segundo cobre a outra ordem possível: o sistema manda o `KEYUP` do espaço antes da perda de foco, no mesmo frame. O `Release` estava na fila e o `let_go` tira-o, por isso não há lançamento. Não sabemos que ordem o SDL usa. Os dois testes cobrem as duas.
- O terceiro prova a ordem da fila: o `Neutral` vem primeiro, e a tecla premida depois dele conta.

### Voltar a jogar com teclas já premidas

**Problema:** ao começar ou voltar da pausa, as teclas de movimento que o jogador já segura têm de contar logo, e a de carregar não.

```python
    def test_movement_and_turning_keys_held_as_play_starts_count_at_once(self) -> None:
        self.keyboard.let_go()  # as play stops, before the menu
        self.keyboard.hold_pressed({pygame.K_w, pygame.K_d, pygame.K_e}.__contains__)
        commands = self.poll()
        self.assertEqual(commands, [Neutral(1), Move(1, 1.0, -1.0), Aim(1, 1.0)])

    def test_a_charge_key_held_as_play_starts_neither_charges_nor_shoots(self) -> None:
        self.keyboard.hold_pressed({pygame.K_SPACE}.__contains__)
        self.assertEqual(self.poll(1), [])
        self.keyboard.release(pygame.K_SPACE)
        self.assertEqual(self.poll(2), [])

    def test_a_key_held_as_play_starts_stops_when_it_goes_up(self) -> None:
        self.keyboard.hold_pressed({pygame.K_d}.__contains__)
        self.assertEqual(self.poll(1), [Move(1, 1.0, 0.0)])
        self.keyboard.release(pygame.K_d)
        self.assertEqual(self.poll(2), [Move(2, 0.0, 0.0)])

    def test_keys_held_as_play_starts_without_an_action_are_ignored(self) -> None:
        self.keyboard.hold_pressed({pygame.K_RETURN, BACK_KEY}.__contains__)
        self.assertEqual(self.poll(), [])
```

- O `hold_pressed` recebe uma função que diz se uma tecla está em baixo. Aqui é o `__contains__` de um conjunto: a tecla está em baixo se estiver no conjunto. No jogo, quem responde é o SDL ([`keyboard.md`](../party/core/keyboard.md)).
- O primeiro faz o que o ecrã do jogo faz: o `let_go` ao parar e o `hold_pressed` ao voltar, com o W, o D e o E em baixo. No primeiro tick sai o `Neutral` da pausa e logo a seguir o `Move` (direita e cima) e o `Aim`: o taco anda sem o jogador ter de largar e voltar a premir.
- O segundo prova que o Espaço em baixo não carrega ao voltar, e que, quando sobe, também não lança.
- O terceiro prova que uma tecla destas é largada como as outras: o D sobe e o taco para.
- O quarto prova que as teclas que não são deste jogador (o Enter com que se confirmou, o Esc) não contam.

### Carregar com dois toques

Os testes do modo acessível (#80): um toque no Espaço começa a carregar e o seguinte lança, sem segurar a tecla. Cada teste cria um teclado com `tap_to_charge=True`, e o auxiliar `tap` prime e larga o Espaço.

**Problema:** quem não consegue manter o espaço premido tem de carregar e lançar com dois toques, e uma pausa a meio da carga não pode fazer o toque seguinte lançar.

```python
    def test_the_first_tap_charges_and_the_second_shoots(self) -> None:
        self.tap()
        commands = self.poll(1)
        self.assertEqual(commands, [Charge(1)])
        self.assertTrue(_intent_after(commands).charging)
        self.assertEqual(self.poll(2), [])  # the charge goes on with the key up
        self.tap()
        self.assertEqual(self.poll(3), [Release(3)])

    def test_after_letting_go_the_next_tap_charges_again(self) -> None:
        self.tap()
        self.poll(1)
        self.keyboard.let_go()
        self.assertEqual(self.poll(2), [Neutral(2)])
        self.tap()
        self.assertEqual(self.poll(3), [Charge(3)])
```

- O primeiro prova o essencial: o primeiro toque dá `Charge` e a intenção fica a carregar; com a tecla em cima, no tick 2, não sai nada e a carga continua; o segundo toque dá `Release`.
- O segundo cobre a pausa a meio de uma carga. O `Neutral` apaga a carga, por isso o toque seguinte tem de começar outra, e não lançar.
- `test_letting_the_key_up_does_not_shoot`: premir o Espaço dá `Charge` e largá-lo não dá nada.
- `test_two_taps_between_two_ticks_charge_and_shoot_in_order`: dois toques antes do mesmo `poll` dão `[Charge(1), Release(1)]`, pela ordem, como no modo normal.
- `test_a_repeated_press_of_the_held_key_does_not_shoot`: o `KEYDOWN` repetido de uma tecla que continua premida não conta como segundo toque.
- `test_the_other_keys_work_as_before`: o modo só muda o Espaço; o D e o E dão o `Move` e o `Aim` de sempre.

### O mapa de teclas

**Problema:** o jogador pode trocar as teclas, e o mapa novo tem de dar os mesmos comandos, sem duas ações na mesma tecla nem teclas que o jogo guarda para si.

```python
class KeyBindingsTest(unittest.TestCase):
    def test_remapped_keys_give_the_same_commands(self) -> None:
        arrows = KeyBindings(
            up=pygame.K_UP, down=pygame.K_DOWN, left=pygame.K_LEFT, right=pygame.K_RIGHT,
            turn_left=pygame.K_COMMA, turn_right=pygame.K_PERIOD, charge=pygame.K_RETURN,
        )
        keyboard = KeyboardController(arrows)
        keyboard.press(pygame.K_a)  # no longer bound
        keyboard.press(pygame.K_LEFT)
        keyboard.press(pygame.K_RETURN)
        self.assertEqual(keyboard.poll(1, STATE), [Charge(1), Move(1, -1.0, 0.0)])

    def test_one_key_for_two_actions_is_refused(self) -> None:
        with self.assertRaises(ValueError):
            KeyBindings(charge=pygame.K_w)

    def test_the_keys_the_game_keeps_are_refused(self) -> None:
        for name, key in {"back": BACK_KEY, "debug": DEBUG_KEY}.items():
            with self.subTest(name), self.assertRaises(ValueError):
                KeyBindings(charge=key)
```

- Com as setas, o Enter e a vírgula e o ponto, os comandos são os mesmos. O A deixa de fazer alguma coisa.
- O `Charge` vem antes do `Move`, embora a seta tenha sido premida antes do Enter: no `poll`, a fila sai primeiro e os eixos depois. Para a intenção, a ordem entre um `Charge` e um `Move` não importa, porque escrevem campos diferentes.
- A mesma tecla em duas ações é recusada quando o mapa se cria, e não a meio do jogo.
- O Esc (`BACK_KEY`) e o F3 (`DEBUG_KEY`) também são recusados, porque o teclado nunca os vê: o Esc é dos ecrãs (no jogo abre a pausa), e o F3 liga o modo de debug na `app.py`, antes do fluxo. O `subTest` dá um nome a cada caso.

## Matéria usada

| Tópico | Slides | No código |
|---|---|---|
| Command: as teclas viram comandos | P4 pp.3–4 | cada teste compara os comandos que saem |
| Command: comandos mapeados dinamicamente | P4 p.5 | `KeyBindingsTest`; `TapToChargeTest`, dois toques para os mesmos comandos |
| Event Queue: a ordem FIFO e o processamento mais tarde | P4 pp.34–35 | `test_queued_presses_keep_their_order_and_take_the_tick_of_the_poll` |

Fora dos slides: `subTest`, `setUp` e a igualdade das dataclasses.

## Perguntas que o docente pode fazer

1. **Como testam o teclado sem carregar em teclas?** Chamam `press` e `release` com os códigos do pygame. O controlador não lê o teclado: recebe as teclas de quem o usa.
2. **Como sabem que um toque rápido não se perde?** Pelo `test_a_tap_shorter_than_a_frame_still_shoots`: premir e largar antes do `poll` dá `Charge` e `Release`, e a intenção fica com `released`. O mesmo toque no D não dá nada, e há um teste a dizê-lo (`test_a_movement_tap_between_two_ticks_moves_nothing`): os eixos não passam pela fila.
3. **E o alt-tab?** Três testes: o `Neutral` limpa a intenção e os `KEYUP` atrasados não fazem nada; um `KEYUP` mesmo antes da perda de foco não lança; as teclas premidas depois contam. O efeito no taco testa-se no `tests/test_app.py`.
4. **E uma tecla que já estava premida quando se volta da pausa?** Se for de movimento, conta logo; se for a de carregar, não carrega nem lança. Há um teste para cada caso, na secção «Voltar a jogar com teclas já premidas» (ADR 0024).
5. **Como sabem que o modo de dois toques não estraga nada?** A classe `TapToChargeTest` testa-o à parte: o primeiro toque carrega, o segundo lança, largar a tecla não faz nada, e depois de uma pausa o toque seguinte começa outra carga. Os testes do modo normal ficaram iguais e continuam a passar.
