# `tests/test_paint_sounds.py`

**Em resumo:** estes testes dão aos sons da Pinta estados feitos à mão e veem que sons pediram. Cada evento tem o seu som, que toca em cada tick em que acontece e nunca duas vezes no mesmo frame. O pick-up, o tipo de tiro e a carga cheia soam quando mudam, mesmo que o estado da mudança se tenha perdido na rede. Quatro testes jogam uma Pinta a sério e ouvem-na.

Testa o `PaintSounds` de `party/minigames/paint/sounds.py` ([explicação](../party/minigames/paint/sounds.md)). Comando: `python -m unittest tests.test_paint_sounds`, na raiz e com o `.venv` ativo ([bases: Testes com unittest](../../bases.md#testes-com-unittest)). São 20 testes. Não tocam som nenhum: o áudio é trocado por um que anota os pedidos.

## O código, bloco a bloco

### Constantes e o estado de teste

**Problema:** cada teste precisa de estados com os bits que quiser, com ou sem pick-up no chão, e com o tipo de tiro e a carga de cada jogador à escolha, sem jogar até lá.

```python
OPENING: PaintState = PaintSimulation().initial_state()  # no pick-up, no charge, the usual shots, no events
PICKUP: PickupState = PickupState(SHOTS.prototypes[1].kind, 400, 300)
FAST: int = SHOTS.prototypes[1].kind
WIDE: int = SHOTS.prototypes[2].kind
DT: float = 1 / TICK_RATE


def _state(
    tick: int, events: PaintEvent = PaintEvent(0), pickup: PickupState | None = None,
    shots: tuple[int, int] = (USUAL_SHOT, USUAL_SHOT), charges: tuple[float, float] = (0.0, 0.0),
) -> PaintState:
    """A state of tick `tick` with `events`, `pickup` on the floor, and each seat holding its kind
    of shot in `shots` and its charge in `charges`."""
    left, right = OPENING.players
    players = (replace(left, shot=shots[0], charge=charges[0]), replace(right, shot=shots[1], charge=charges[1]))
    return replace(OPENING, tick=tick, events=events, pickup=pickup, players=players)
```

- `OPENING` é o estado do tick 0: sem pick-up, sem carga, os dois com o tiro de sempre, sem eventos. É por onde cada teste começa.
- `PICKUP` é uma marca no chão do tipo rápido, no centro. `FAST` e `WIDE` são os dois tipos que se apanham, pelo número no `shots.json` ([`shots.md`](../party/minigames/paint/shots.md)).
- `DT` é a duração de um tick, 1/60 s, para os testes que jogam a sério.
- O `_state` faz um estado com o que o teste pede, e o resto igual ao `OPENING`. O `replace` copia um estado e troca só os campos pedidos ([bases: Dataclasses](../../bases.md#dataclasses)).

### A preparação: o áudio que anota e um frame de cada vez

**Problema:** os sons pedem o áudio ao Service Locator. O teste tem de lhe dar um que anote os pedidos, de o tirar no fim, e de ler os sons de um frame de cada vez.

```python
class PaintSoundsTest(unittest.TestCase):
    def setUp(self) -> None:
        self.audio: RecordingAudio = RecordingAudio()
        services.provide_audio(self.audio)
        self.addCleanup(services.provide_audio, None)  # the null service back, for the tests after
        self.sounds: PaintSounds = PaintSounds()
        self.sounds.start(OPENING)

    def _heard(self, *states: PaintState) -> list[Sound]:
        """The sounds of one frame that made `states`, oldest first."""
        self.audio.played.clear()
        self.sounds.hear(states)
        return self.audio.played
```

- É a preparação do [`test_hockey_sounds.md`](test_hockey_sounds.md), igual. O `setUp` dá ao `services` o `RecordingAudio` ([`doubles.md`](doubles.md)), e o `addCleanup` repõe o nulo no fim, passe ou falhe o teste (Service Locator, P4 pp.36–37).
- O `_heard` é um frame: recebe os estados desse frame, do mais velho ao mais novo, e devolve só os sons desse frame.

### Os eventos

**Problema:** cada bit tem de dar o seu som, em cada tick em que vem, e nunca dois iguais no mesmo frame.

```python
    def test_each_event_has_its_own_sound(self) -> None:
        for event, sound in (
            (PaintEvent.SHOT, Sound.PAINT_SHOT),
            (PaintEvent.SPLAT, Sound.PAINT_SPLAT),
            (PaintEvent.DRIP, Sound.PAINT_DRIP),
        ):
            with self.subTest(event=event):
                self.sounds.start(OPENING)
                self.assertEqual(self._heard(_state(1, event)), [sound])

    def test_events_of_one_tick_play_each_sound(self) -> None:
        self.assertCountEqual(
            self._heard(_state(1, PaintEvent.SHOT | PaintEvent.SPLAT | PaintEvent.DRIP)),
            [Sound.PAINT_SHOT, Sound.PAINT_SPLAT, Sound.PAINT_DRIP],
        )

    def test_the_same_event_on_ticks_in_a_row_sounds_each_time(self) -> None:
        # unlike a hockey contact, a bit here is a fact of one tick: two shots in a row are two shots
        self.assertEqual(self._heard(_state(1, PaintEvent.SHOT)), [Sound.PAINT_SHOT])
        self.assertEqual(self._heard(_state(2, PaintEvent.SHOT)), [Sound.PAINT_SHOT])

    def test_each_sound_plays_at_most_once_a_frame(self) -> None:
        self.assertEqual(self._heard(_state(1, PaintEvent.SPLAT), _state(2, PaintEvent.SPLAT)), [Sound.PAINT_SPLAT])

    def test_an_event_in_any_state_of_the_frame_sounds(self) -> None:
        # a slow frame ran two ticks: the bit may be on the older state only, or on the newer
        self.assertEqual(self._heard(_state(1, PaintEvent.SHOT), _state(2)), [Sound.PAINT_SHOT])
        self.assertEqual(self._heard(_state(3), _state(4, PaintEvent.SPLAT)), [Sound.PAINT_SPLAT])

    def test_both_seats_changing_in_one_frame_sound_once(self) -> None:
        self._heard(_state(1, shots=(FAST, WIDE)))
        self.assertCountEqual(
            self._heard(_state(2, charges=(FULL_CHARGE, FULL_CHARGE))), [Sound.POWERUP_ENDED, Sound.CHARGE_FULL]
        )

    def test_a_frame_with_no_ticks_plays_nothing(self) -> None:
        self.assertEqual(self._heard(), [])
```

- **Um som por evento:** cada bit sozinho dá só o seu som. O `subTest` diz qual falhou, se falhar.
- **Três no mesmo tick tocam os três.** O `assertCountEqual` compara sem olhar à ordem: a ordem dos sons no mesmo frame não interessa.
- **O mesmo evento em ticks seguidos soa as duas vezes**, em dois frames. É o teste que separa a Pinta do hóquei: com a subida do bit, o segundo disparo calava-se, e este teste falhava.
- **No máximo um por frame:** duas manchas em dois ticks do mesmo frame dão um som.
- **Um evento em qualquer estado do frame** (da revisão independente): num frame com dois ticks, o disparo só no mais velho soa, e a mancha só no mais novo também. O teste de cima tinha o mesmo bit nos dois estados, e passava com um `hear` que só lesse um deles; este não.
- **Os dois jogadores no mesmo frame:** os dois perdem o tipo e enchem a carga no mesmo estado. Soa um fim de tipo e um «ting», e não dois de cada. O `assertCountEqual` também conta as repetições.
- **Um frame sem ticks** não toca nada, nem rebenta.

### O pick-up e o tipo de tiro

**Problema:** não há bit para o pick-up nem para o tipo de tiro; o som sai da mudança entre dois estados, e tem de sair mesmo que o estado da mudança se perca.

```python
    def test_a_pick_up_sounds_when_it_shows_and_not_while_it_waits(self) -> None:
        self.assertEqual(self._heard(_state(1), _state(2, pickup=PICKUP)), [Sound.POWERUP_SHOWN])
        self.assertEqual(self._heard(_state(3, pickup=PICKUP), _state(4, pickup=PICKUP)), [])

    def test_a_pick_up_taken_plays_the_power_up_sound(self) -> None:
        self._heard(_state(1, pickup=PICKUP))
        self.assertEqual(self._heard(_state(2, shots=(FAST, USUAL_SHOT))), [Sound.POWERUP_TAKEN])

    def test_a_pick_up_taken_sounds_even_when_the_state_it_left_in_was_lost(self) -> None:
        # the guest got tick 1, lost tick 2, where the pick-up was taken, by UDP, and got tick 3
        self._heard(_state(1, pickup=PICKUP))
        self.assertEqual(self._heard(_state(3, shots=(FAST, USUAL_SHOT))), [Sound.POWERUP_TAKEN])

    def test_a_kind_of_shot_running_out_sounds(self) -> None:
        self._heard(_state(1, shots=(USUAL_SHOT, FAST)))
        self.assertEqual(self._heard(_state(2, shots=(USUAL_SHOT, FAST))), [])
        self.assertEqual(self._heard(_state(3)), [Sound.POWERUP_ENDED])

    def test_a_kind_of_shot_swapped_for_another_is_taken_not_ended(self) -> None:
        self._heard(_state(1, pickup=PICKUP, shots=(FAST, USUAL_SHOT)))
        self.assertEqual(self._heard(_state(2, shots=(WIDE, USUAL_SHOT))), [Sound.POWERUP_TAKEN])
```

- **O pick-up aparece:** soa no primeiro estado com ele no chão, e não nos seguintes, enquanto espera.
- **O pick-up apanhado:** sai do chão, e o jogador 0 passa a ter o tipo rápido. Toca o som do power-up, o mesmo do hóquei.
- **Com o estado perdido:** o tick 2, onde o pick-up foi apanhado, não chega. O tick 3 já não tem o pick-up, e o som toca na mesma. É a razão de ler o chão e não um bit (P8, o UDP perde datagramas).
- **O tipo de tiro acaba:** o jogador 1 tem o rápido em dois estados (o segundo não soa) e volta ao de sempre no terceiro.
- **Trocar um tipo por outro não é acabar:** o jogador 0 tem o rápido e apanha o largo. Soa só o apanhado.

### A carga cheia

**Problema:** a carga cheia soa uma vez por carga, de cada jogador, e não enquanto o jogador segura.

```python
    def test_a_full_charge_sounds_once_until_it_is_let_go(self) -> None:
        self.assertEqual(self._heard(_state(1, charges=(0.5, 0.0))), [])
        self.assertEqual(self._heard(_state(2, charges=(FULL_CHARGE, 0.0))), [Sound.CHARGE_FULL])
        self.assertEqual(self._heard(_state(3, charges=(FULL_CHARGE, 0.0))), [])  # still held
        self._heard(_state(4, PaintEvent.SHOT))  # let go: the charge is back to 0
        self.assertEqual(self._heard(_state(5, charges=(FULL_CHARGE, 0.0))), [Sound.CHARGE_FULL])

    def test_each_seat_has_its_own_full_charge(self) -> None:
        self._heard(_state(1, charges=(FULL_CHARGE, 0.0)))
        self.assertEqual(self._heard(_state(2, charges=(FULL_CHARGE, FULL_CHARGE))), [Sound.CHARGE_FULL])
```

- **Uma carga, um som:** a meia carga não soa; a cheia soa; continuar cheia não soa. Larga (o disparo, com a carga de volta a 0) e carrega outra vez: soa outra vez.
- **Cada jogador tem a sua:** o jogador 0 já estava cheio; o jogador 1 enche no tick 2, e isso soa. Uma só variável para os dois calava o segundo.

### Uma partida nova

**Problema:** a revanche começa de um estado limpo, e o fim da partida anterior não pode fazer sons nela.

```python
    def test_a_new_match_is_followed_from_its_first_state(self) -> None:
        # the old match ended with a pick-up on the floor, a kind held and a full charge
        self._heard(_state(9, pickup=PICKUP, shots=(FAST, USUAL_SHOT), charges=(FULL_CHARGE, 0.0)))
        self.sounds.start(OPENING)
        self.assertEqual(self._heard(_state(1)), [])
        self.assertEqual(self._heard(_state(2, pickup=PICKUP)), [Sound.POWERUP_SHOWN])

    def test_a_first_state_that_already_shows_them_is_the_one_before_and_says_nothing(self) -> None:
        self.sounds.start(_state(1, pickup=PICKUP, shots=(FAST, USUAL_SHOT), charges=(FULL_CHARGE, 0.0)))
        self.assertEqual(
            self._heard(_state(2, pickup=PICKUP, shots=(FAST, USUAL_SHOT), charges=(FULL_CHARGE, 0.0))), [],
        )
```

- A partida velha acabou com um pick-up no chão, um tipo apanhado e a carga cheia. Sem o `start`, o tick 1 da nova, limpo, soava como pick-up apanhado e tipo acabado. Com o `start`, não soa nada, e o pick-up seguinte soa.
- O segundo teste prova o outro lado: o `start` guarda o primeiro estado como o anterior. Um estado igual a seguir não soa. Sem ele, um `start` que não guardasse nada passava.

### Uma Pinta a sério

**Problema:** os testes de cima usam estados feitos à mão. Falta provar que a simulação liga os bits que os sons esperam, pela ordem em que acontecem.

```python
class PaintSoundsOfARealMatchTest(unittest.TestCase):
    """The sounds of states a PaintSimulation made, one tick per frame, as the screen hears them."""

    def setUp(self) -> None:
        self.audio: RecordingAudio = RecordingAudio()
        services.provide_audio(self.audio)
        self.addCleanup(services.provide_audio, None)
        self.simulation: PaintSimulation = PaintSimulation()
        self.state: PaintState = self.simulation.initial_state()
        self.sounds: PaintSounds = PaintSounds()
        self.sounds.start(self.state)

    def _play(self, intent: PlayerIntent, ticks: int = 1) -> None:
        """Seat 0 follows `intent` for `ticks`, seat 1 stands still; the sounds hear each tick."""
        for _ in range(ticks):
            self.state = self.simulation.update(self.state.tick + 1, (intent, PlayerIntent()), DT)
            self.sounds.hear((self.state,))

    def test_a_shot_sounds_as_it_leaves_lands_and_drips(self) -> None:
        self._play(PlayerIntent(released=True))
        self._play(PlayerIntent(), 2 * TICK_RATE)  # the ball lands within 1 s, and its drops a third of a second later
        self.assertEqual(self.audio.played, [Sound.PAINT_SHOT, Sound.PAINT_SPLAT, Sound.PAINT_DRIP])

    def test_holding_the_charge_sounds_once_as_it_gets_full(self) -> None:
        self._play(PlayerIntent(charging=True), 2 * TICK_RATE)  # twice as long as a full charge takes
        self.assertEqual(self.audio.played, [Sound.CHARGE_FULL])

    def test_a_pick_up_sounds_as_it_shows_is_taken_and_runs_out(self) -> None:
        for _ in range(MATCH_TICKS):
            if self.state.pickup is not None:
                break
            self._play(PlayerIntent())
        for _ in range(MATCH_TICKS):  # seat 0 walks straight to it: the tests' arena has no blocks
            pickup, player = self.state.pickup, self.state.players[0]
            if pickup is None:
                break
            distance = math.hypot(pickup.x - player.x, pickup.y - player.y)
            self._play(PlayerIntent(move_x=(pickup.x - player.x) / distance, move_y=(pickup.y - player.y) / distance))
        self._play(PlayerIntent(), round((SHOTS.lasts_seconds + 1) * TICK_RATE))  # runs out before the next shows
        self.assertEqual(self.audio.played, [Sound.POWERUP_SHOWN, Sound.POWERUP_TAKEN, Sound.POWERUP_ENDED])

    def test_a_pick_up_nobody_takes_stays_till_the_end_and_sounds_once(self) -> None:
        self._play(PlayerIntent(), MATCH_TICKS)
        self.assertEqual(self.audio.played, [Sound.POWERUP_SHOWN])
```

- O `_play` avança a simulação um tick de cada vez, com o jogador 0 a fazer o que o `PlayerIntent` diz, e dá cada estado ao `hear` num frame seu, como o ecrã faz.
- **Um disparo, três sons, por ordem:** um toque (`released=True` sem carga) e dois segundos parado. A bola voa 0,82 s, cai e pinta; as gotas voam um terço de segundo e caem. A lista é exatamente disparo, mancha, gotas.
- **Segurar a carga:** dois segundos a carregar. A carga chega ao máximo ao fim de um segundo e fica lá; o som toca uma vez.
- **O ciclo de um pick-up** (da revisão independente): o jogador 0 espera que o pick-up apareça, anda direito a ele (a arena dos testes não tem blocos), apanha-o, e fica parado mais um segundo do que o tipo dura (`lasts_seconds`, 6 s). O próximo pick-up só aparece 8 s depois de este ser apanhado, por isso a lista é exatamente aparece, apanhado, acaba. Os dois ciclos `for` têm um limite, a partida inteira, para um teste que corra mal parar em vez de ficar preso.
- **Um pick-up que ninguém apanha** fica no chão até ao fim da partida e soa uma vez. Prova a suposição dos sons: um pick-up só sai do chão quando alguém o apanha. Se um dia os pick-ups expirarem, este teste falha, e o `POWERUP_TAKEN` tem de mudar.
- Estes quatro prendem os sons ao que a simulação faz de verdade: se o `simulation.py` deixasse de ligar um bit, ou tirasse o pick-up do chão por outra razão, os testes de cima continuavam a passar, e estes não. A carga cheia a sério também prende o `FULL_CHARGE` do estado à carga máxima do jogador (`player.py`).

## Matéria usada

| Tópico | Slides | No código |
|---|---|---|
| Game Loop: vários ticks num frame | P4 p.24 | o `_heard` com vários estados; um som por frame |
| Service Locator: trocar o provider num teste | P4 pp.36–37 | o `setUp` dá o `RecordingAudio`, o `addCleanup` repõe o nulo |
| UDP perde datagramas | P8 p.11 | `test_a_pick_up_taken_sounds_even_when_the_state_it_left_in_was_lost` |
| Som no PyGame | PyGame 101 p.14 | os sons pedidos são os que o `MixerAudio` toca no jogo |

Fora dos slides: o `addCleanup`, o `assertCountEqual` e o `subTest`; a diferença entre um bit de um tick e a subida de um bit.

## O que dizer na defesa

- "Os sons testam-se sem som: o Service Locator recebe um provider que anota os pedidos, e o teste compara a lista."
- "Há um teste que separa a Pinta do hóquei: dois disparos em ticks seguidos soam os dois, porque na Pinta um bit é um facto de um tick, e não um contacto."
- "Os testes saltam um estado, como o UDP faria, e o pick-up apanhado soa na mesma, porque se lê do chão. Dois testes jogam a Pinta a sério e ouvem o disparo, a mancha e as gotas, por esta ordem."

## Perguntas que o docente pode fazer

1. **Como testam sons sem os ouvir?** Pelo Service Locator: o teste dá ao `services` um provider que, em vez de tocar, anota cada som numa lista. O `PaintSounds` pede o áudio como no jogo e não nota a diferença.
2. **Porque é que o mesmo evento em ticks seguidos soa duas vezes aqui e no hóquei não?** Porque os bits querem dizer coisas diferentes. Na Pinta, `SHOT` é «saiu uma bola neste tick»: dois ticks seguidos são duas bolas. No hóquei, o bit do toque está ligado enquanto o contacto dura. O teste `test_the_same_event_on_ticks_in_a_row_sounds_each_time` prova o lado da Pinta.
3. **Porque é que testam um estado perdido?** Porque o convidado recebe os estados por UDP, que perde alguns. O pick-up apanhado lê-se do chão, e o teste mostra que soa mesmo sem o estado em que foi apanhado.
4. **Para que servem os testes com a simulação a sério?** Os outros dão estados feitos à mão, e passavam mesmo que a simulação deixasse de ligar um bit. Estes jogam a Pinta, ouvem cada tick e esperam o disparo, a mancha e as gotas por esta ordem, e a carga cheia uma vez.
5. **Porque é que a carga cheia tem um teste para cada jogador?** Porque se guardasse um só valor para os dois, o segundo jogador a encher a carga não soava. O teste enche os dois em ticks diferentes e espera o segundo som.
