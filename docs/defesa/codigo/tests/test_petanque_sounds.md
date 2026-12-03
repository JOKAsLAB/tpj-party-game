# `tests/test_petanque_sounds.py`

**Em resumo:** estes testes dão aos sons da petanca estados feitos à mão e veem que sons pediram. Cada evento tem o seu som; as quedas soam em cada tick, os choques só quando começam, e nada soa duas vezes no mesmo frame. A carga cheia, a ronda sem pontos e a ronda nova soam quando mudam, mesmo que o estado da mudança se tenha perdido na rede. Cinco testes jogam uma petanca a sério e ouvem-na.

Testa o `PetanqueSounds` de `party/minigames/petanque/sounds.py` ([explicação](../party/minigames/petanque/sounds.md)). Comando: `python -m unittest tests.test_petanque_sounds`, na raiz e com o `.venv` ativo ([bases: Testes com unittest](../../bases.md#testes-com-unittest)). São 20 testes. Não tocam som nenhum: o áudio é trocado por um que anota os pedidos.

## O código, bloco a bloco

### Constantes e o estado de teste

**Problema:** cada teste precisa de estados com os bits, a fase, a carga, o bolim e as bolas que quiser, sem jogar até lá.

```python
OPENING: PetanqueState = PetanqueSimulation().initial_state()  # the first throw waits, no charge, no events
JACK_OUT: JackState = JackState(-5.0, 300.0, in_play=False)  # knocked off the field: the round is void
HELD: tuple[BallState, ...] = (BallState(0, OPENING.jack.x, OPENING.jack.y + 30.0),)  # seat 0 holds the point


def _state(
    tick: int, events: PetanqueEvent = PetanqueEvent(0), phase: Phase = Phase.AIMING, charge: float = 0.0,
    jack: JackState = OPENING.jack, balls: tuple[BallState, ...] = (),
) -> PetanqueState:
    """A state of tick `tick` with `events`, in `phase`, the thrower's `charge`, the jack and the balls."""
    return replace(OPENING, tick=tick, events=events, phase=phase, charge=charge, jack=jack, balls=balls)
```

- `OPENING` é o estado do tick 0: a primeira bola espera, sem carga, sem eventos. É por onde cada teste começa.
- `JACK_OUT` é um bolim fora do campo: uma ronda que acaba assim não dá pontos. `HELD` é uma bola do lugar 0 a 30 do bolim: o lugar 0 tem o ponto.
- O `_state` faz um estado com o que o teste pede, e o resto igual ao `OPENING`. O `replace` copia um estado e troca só os campos pedidos ([bases: Dataclasses](../../bases.md#dataclasses)).

**Problema:** os testes que jogam a sério precisam de saber quanto carregar e quanto rodar.

```python
DT: float = 1 / TICK_RATE
CHARGE_TICKS: int = round(CHARGE_SECONDS * TICK_RATE)  # holding the charge this long is a full charge
HALF_TICKS: int = CHARGE_TICKS // 2  # a charge of 0.5
SHORT_OF_HALF_TICKS: int = HALF_TICKS - 2  # lands a little short of a half charge's ball and rolls into it
AHEAD: tuple[tuple[float, float], ...] = ((CIRCLE_X, CIRCLE_Y - 280.0),)  # a jack straight ahead, 280 away
AWAY: tuple[tuple[float, float], ...] = ((100.0, 100.0),)  # a jack far from the straight line, out of the way
SETTLE_TICKS: int = 10 * TICK_RATE  # far longer than any throw takes to stop
TURN_TICKS: int = math.ceil(AIM_LIMIT / (AIM_SPEED * DT)) + 1  # turning this long reaches the aim's limit
```

- Tudo sai das constantes da simulação, e não de números escritos à mão: se a carga passar a durar 1,5 s, os testes acompanham.
- `AHEAD` põe o bolim em frente, onde uma bola a meia carga cai antes dele e rola até lhe bater. `AWAY` tira-o do caminho, para as bolas só baterem umas nas outras.
- `TURN_TICKS` é o tempo de rodar a mira até ao limite, mais um tick: a mira prende-se ao limite, por isso rodar a mais não faz mal.

### A preparação: o áudio que anota e um frame de cada vez

**Problema:** os sons pedem o áudio ao Service Locator. O teste tem de lhe dar um que anote os pedidos, de o tirar no fim, e de ler os sons de um frame de cada vez.

```python
class PetanqueSoundsTest(unittest.TestCase):
    def setUp(self) -> None:
        self.audio: RecordingAudio = RecordingAudio()
        services.provide_audio(self.audio)
        self.addCleanup(services.provide_audio, None)  # the null service back, for the tests after
        self.sounds: PetanqueSounds = PetanqueSounds()
        self.sounds.start(OPENING)

    def _heard(self, *states: PetanqueState) -> list[Sound]:
        """The sounds of one frame that made `states`, oldest first."""
        self.audio.played.clear()
        self.sounds.hear(states)
        return self.audio.played
```

- É a preparação do [`test_paint_sounds.md`](test_paint_sounds.md), igual. O `setUp` dá ao `services` o `RecordingAudio` ([`doubles.md`](doubles.md)), e o `addCleanup` repõe o nulo no fim, passe ou falhe o teste (Service Locator, P4 pp.36–37).
- O `_heard` é um frame: recebe os estados desse frame, do mais velho ao mais novo, e devolve só os sons desse frame.

### Os eventos

**Problema:** cada bit tem de dar o seu som. As quedas soam em cada tick em que vêm; os choques só no primeiro de uma fila.

```python
    def test_a_fact_of_one_tick_on_ticks_in_a_row_sounds_each_time(self) -> None:
        # two balls landing on ticks in a row are two landings, as two shots of the Pinta
        self.assertEqual(self._heard(_state(1, PetanqueEvent.LAND)), [Sound.BALL_LANDED])
        self.assertEqual(self._heard(_state(2, PetanqueEvent.LAND)), [Sound.BALL_LANDED])

    def test_a_hit_on_ticks_in_a_row_sounds_once(self) -> None:
        # balls piled up pass a hit on over several ticks: one clack, as a hockey contact
        self.assertEqual(self._heard(_state(1, PetanqueEvent.BALL_HIT)), [Sound.BALLS_CLACK])
        self.assertEqual(self._heard(_state(2, PetanqueEvent.BALL_HIT), _state(3, PetanqueEvent.BALL_HIT)), [])
        self.assertEqual(self._heard(_state(4), _state(5, PetanqueEvent.BALL_HIT)), [Sound.BALLS_CLACK])

    def test_a_new_kind_of_hit_sounds_while_another_goes_on(self) -> None:
        self._heard(_state(1, PetanqueEvent.BALL_HIT))
        self.assertEqual(
            self._heard(_state(2, PetanqueEvent.BALL_HIT | PetanqueEvent.JACK_HIT)), [Sound.JACK_HIT]
        )
```

- O `test_each_event_has_its_sound` (não mostrado) percorre os sete bits, cada um com o seu som, com um `subTest` por bit. A pedra espera o `PUCK_HIT_WALL`, o som da parede do hóquei.
- **Estes dois testes separam os dois tipos de bit.** Duas quedas em ticks seguidos soam as duas. Um choque em ticks seguidos soa uma vez: no tick 1, não nos 2 e 3. Depois de um tick sem o bit (o 4), volta a soar no 5: é um choque novo.
- **Um choque de outro tipo** que começa enquanto o primeiro dura soa na mesma. Prova que a subida é bit a bit, e não «havia algum choque antes».
- O `test_each_sound_plays_at_most_once_a_frame` dá duas quedas no mesmo frame e espera um som; o `test_a_frame_with_no_ticks_plays_nothing` dá um frame sem estados, que acontece quando o ecrã desenha mais depressa do que a física corre.

**Problema:** num frame com dois ticks, o que aconteceu no primeiro não pode ser apagado pelo segundo.

```python
    def test_a_bit_on_an_older_state_of_the_frame_still_sounds(self) -> None:
        for event, sound in ((PetanqueEvent.LAND, Sound.BALL_LANDED), (PetanqueEvent.BALL_HIT, Sound.BALLS_CLACK)):
            with self.subTest(event=event):
                self.sounds.start(OPENING)
                self.assertEqual(self._heard(_state(1, event), _state(2)), [sound])

    def test_a_charge_full_on_one_tick_and_let_go_on_the_next_still_sounds(self) -> None:
        self.assertEqual(
            self._heard(_state(1, charge=CHARGE_MAX), _state(2, PetanqueEvent.THROW, Phase.MOVING)),
            [Sound.BALL_THROWN, Sound.CHARGE_FULL],
        )
```

- **O bit no estado mais velho:** o frame traz o tick 1, com a queda (ou o choque), e o tick 2, sem nada. Tem de soar. Se o `hear` guardasse só os bits do último estado (`happened = ...` em vez de `happened |= ...`), o 2 apagava o 1 e o teste falhava.
- **A carga cheia e largada no mesmo frame:** no tick 1 a carga está cheia; no 2 a bola já saiu e a carga voltou a 0. Ouve-se o lançamento e o «ting», por esta ordem (primeiro os bits, depois o que se lê do estado). Se o `hear` olhasse só para o último estado, o «ting» perdia-se.
- Os dois vieram da revisão do `qa`: sem eles, essas duas trocas passavam a suite (testes de mutação).

### A carga e as rondas

**Problema:** a carga cheia, a ronda sem pontos e a ronda nova não têm bit. Têm de soar uma vez, quando mudam, e não durante a pausa.

```python
    def test_a_full_charge_sounds_once_until_it_is_let_go(self) -> None:
        self.assertEqual(self._heard(_state(1, charge=0.5)), [])
        self.assertEqual(self._heard(_state(2, charge=CHARGE_MAX)), [Sound.CHARGE_FULL])
        self.assertEqual(self._heard(_state(3, charge=CHARGE_MAX)), [])  # still held
        self._heard(_state(4, PetanqueEvent.THROW, Phase.MOVING))  # let go: the charge is back to 0
        self.assertEqual(self._heard(_state(5, charge=CHARGE_MAX)), [Sound.CHARGE_FULL])

    def test_a_round_with_no_points_sounds_as_it_ends_and_not_through_its_pause(self) -> None:
        self._heard(_state(1, phase=Phase.MOVING, jack=JACK_OUT))
        self.assertEqual(self._heard(_state(2, phase=Phase.ROUND_OVER, jack=JACK_OUT)), [Sound.ROUND_VOID])
        self.assertEqual(self._heard(_state(3, phase=Phase.ROUND_OVER, jack=JACK_OUT)), [])

    def test_the_end_of_a_round_sounds_even_when_the_state_it_ended_in_was_lost(self) -> None:
        # the guest got tick 1, lost tick 2, where the round ended, by UDP, and got tick 3
        self._heard(_state(1, phase=Phase.MOVING, jack=JACK_OUT))
        self.assertEqual(self._heard(_state(3, phase=Phase.ROUND_OVER, jack=JACK_OUT)), [Sound.ROUND_VOID])
```

- **A carga cheia** soa no primeiro estado cheio, cala-se enquanto o jogador segura, e volta a soar na carga seguinte, depois de largar.
- **A ronda sem pontos** soa quando a fase passa a fim de ronda com o bolim fora, e não no tick seguinte da pausa.
- **O estado perdido:** o tick 2 não chega, como o UDP faria (P8). O tick 3 ainda está em fim de ronda, e a fase anterior que o som guardou é a do tick 1, por isso a ronda soa na mesma.
- O `test_a_round_with_points_leaves_its_sound_to_the_goal` acaba uma ronda com o lugar 0 a ter o ponto (`HELD`) e espera silêncio: esse som é o do golo, que vem do placar.
- O `test_a_new_round_sounds_as_the_serve_does_and_a_turn_passing_does_not` sai do fim de ronda para a mira e espera o `PUCK_SERVED`; depois passa de `MOVING` para a mira, que é passar a vez, e espera silêncio.

### Uma partida nova

**Problema:** na revanche, os sons não podem ouvir o fim da partida anterior.

```python
    def test_a_new_match_is_followed_from_its_first_state(self) -> None:
        # the old match ended in a round's pause, with a hit on and a full charge
        self._heard(_state(9, PetanqueEvent.BALL_HIT, Phase.ROUND_OVER, CHARGE_MAX, JACK_OUT))
        self.sounds.start(OPENING)
        self.assertEqual(self._heard(_state(1)), [])
        self.assertEqual(self._heard(_state(2, PetanqueEvent.BALL_HIT)), [Sound.BALLS_CLACK])
```

- Sem o `start`, o tick 1 da partida nova saía do fim de ronda e soava como uma ronda nova; e o choque do tick 2 calava-se, porque o anterior já tinha o bit.
- O `test_a_first_state_that_already_shows_them_is_the_one_before_and_says_nothing` faz o contrário: um primeiro estado com tudo ligado, e o seguinte igual, não soa. O primeiro estado é o «antes», não um acontecimento.

### Uma petanca a sério

**Problema:** os testes de cima dão estados feitos à mão. Passavam mesmo que a simulação deixasse de ligar um bit, ou ligasse o choque em ticks a mais.

```python
    def _throw(self, charge_ticks: int, turn: float = 0.0, turn_ticks: int = 0) -> None:
        """The thrower turns, charges and lets go, and everything settles."""
        for _ in range(turn_ticks):
            self._step(PlayerIntent(turn=turn))
        for _ in range(charge_ticks):
            self._step(PlayerIntent(charging=True))
        self._step(PlayerIntent(released=True))
        for _ in range(SETTLE_TICKS):
            if self.state.phase is not Phase.MOVING:
                return
            self._step()
        self.fail(f"still moving after {SETTLE_TICKS} ticks")

    def test_a_ball_that_rolls_into_another_clacks(self) -> None:
        self._start(AWAY)
        self._throw(HALF_TICKS)
        self.audio.played.clear()
        self._throw(SHORT_OF_HALF_TICKS)
        self.assertEqual(self.audio.played, [Sound.BALL_THROWN, Sound.BALL_LANDED, Sound.BALLS_CLACK])
```

- O `_start` faz uma `PetanqueSimulation` com o bolim onde o teste quer; o `_step` avança um tick com a intenção de quem lança e dá o estado aos sons, um por frame, como o ecrã.
- O `_throw` roda, carrega, larga e espera que tudo pare. O ciclo tem um limite, para um teste que corra mal falhar em vez de ficar preso.
- **A bola contra bola:** a primeira bola cai a meia carga; a segunda cai um pouco antes e rola até ela. A lista é exatamente lançamento, queda e um «clac»: um só, embora o contacto dure vários ticks.
- Os outros quatro: um lançamento sozinho dá lançamento e queda; uma bola que rola até ao bolim dá o `JACK_HIT`; segurar a carga o dobro do tempo dá um só `CHARGE_FULL`.
- **A ronda inteira:** o `test_a_jack_knocked_off_the_field_sounds_out_then_void_then_a_new_round` põe o bolim a 1 unidade da borda esquerda, no limite da mira, roda até lá e lança curto. A bola bate no bolim, que sai do campo; a ronda acaba sem pontos e, depois da pausa, começa outra. A lista é lançamento, queda, bolim, fora, ronda sem pontos, ronda nova, por esta ordem. É o único teste que passa por todas as fases.

## Matéria usada

| Tópico | Slides | No código |
|---|---|---|
| Game Loop: vários ticks num frame | P4 p.24 | o `_heard` com vários estados; um som por frame |
| Service Locator: trocar o provider num teste | P4 pp.36–37 | o `setUp` dá o `RecordingAudio`, o `addCleanup` repõe o nulo |
| UDP perde datagramas | P8 p.11 | `test_the_end_of_a_round_sounds_even_when_the_state_it_ended_in_was_lost` |
| Som no PyGame | PyGame 101 p.14 | os sons pedidos são os que o `MixerAudio` toca no jogo |

Fora dos slides: o `addCleanup`, o `subTest` e o `fail`; a diferença entre um bit de um tick e a subida de um bit.

## O que dizer na defesa

- "Os sons testam-se sem som: o Service Locator recebe um provider que anota os pedidos, e o teste compara a lista."
- "Dois testes separam os dois tipos de bit: duas quedas seguidas soam as duas, um choque que dura soa uma vez."
- "Cinco testes jogam a petanca a sério; um deles faz uma ronda inteira, do lançamento à ronda seguinte, e espera os seis sons por ordem."

## Perguntas que o docente pode fazer

1. **Como testam sons sem os ouvir?** Pelo Service Locator: o teste dá ao `services` um provider que, em vez de tocar, anota cada som numa lista. O `PetanqueSounds` pede o áudio como no jogo e não nota a diferença.
2. **Como sabem que o choque não zumbe?** O teste com o choque em três ticks seguidos espera um som; o da bola que rola até outra joga a sério e espera um só «clac», embora o contacto dure.
3. **Porque é que testam um estado perdido?** Porque o convidado recebe os estados por UDP, que perde alguns. O fim da ronda lê-se da fase, e o teste mostra que soa mesmo sem o estado em que a ronda acabou.
4. **Como acertaram o lançamento que tira o bolim?** Pelas contas da simulação: o bolim fica no limite da mira, a 1 unidade da borda, e a carga é a que faz a bola cair 10 unidades antes dele (`MIN_RANGE` a `MAX_RANGE`, proporcional). Se a física mudar, o teste falha e mostra que sons ouviu.
