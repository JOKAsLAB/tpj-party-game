# `tests/test_hockey_sounds.py`

**Em resumo:** estes testes dão aos sons do hóquei estados feitos à mão e veem que sons pediram. Cada tipo de toque tem o seu som, que toca uma vez no início de cada contacto e nunca duas vezes no mesmo frame. O serviço soa quando o disco começa a esperar, mesmo que o estado com o sinal do serviço se tenha perdido na rede.

Testa o `HockeySounds` de `party/minigames/hockey/sounds.py` ([explicação](../party/minigames/hockey/sounds.md)). Comando: `python -m unittest tests.test_hockey_sounds`, na raiz e com o `.venv` ativo ([bases: Testes com unittest](../../bases.md#testes-com-unittest)). São 13 testes. Não tocam som nenhum: o áudio é trocado por um que anota os pedidos.

## O código, bloco a bloco

### Constantes e o estado de teste

**Problema:** cada teste precisa de estados com os bits de evento que quiser e com o disco a andar ou parado no ponto de serviço de um lado, sem jogar até lá.

```python
OPENING: HockeyState = HockeySimulation().initial_state()  # the puck at rest on the centre line, no events
PADDLE: HockeyEvent = HockeyEvent.PUCK_HIT_PADDLE
WALL: HockeyEvent = HockeyEvent.PUCK_HIT_WALL


def _state(tick: int, events: HockeyEvent = HockeyEvent(0), waiting_for: int | None = None) -> HockeyState:
    """A state of tick `tick` with `events`; with `waiting_for`, the puck rests on that seat's
    serve spot, else it slides in the middle of the ice."""
    if waiting_for is None:
        puck = PuckState(400.0, 300.0, 100.0, 0.0)
    else:
        x, y = serve_spot(waiting_for)
        puck = PuckState(x, y, 0.0, 0.0)
    return replace(OPENING, tick=tick, events=events, puck=puck)
```

- `OPENING` é o estado do tick 0: o disco parado no centro, sem eventos. É por onde cada teste começa.
- `PADDLE` e `WALL` são os bits do toque no taco e na parede, com nomes curtos para os testes se lerem numa linha.
- O `_state` faz um estado com o tick e os bits que o teste pede. Sem `waiting_for`, o disco anda a meio do gelo, e ninguém espera. Com `waiting_for`, o disco está parado no ponto de serviço desse lado, que é o que o `waiting_server` procura ([`simulation.md`](../party/minigames/hockey/simulation.md)).
- O `replace` copia o estado e troca só os campos pedidos ([bases: Dataclasses](../../bases.md#dataclasses)).

### A preparação: o áudio que anota e um frame de cada vez

**Problema:** os sons pedem o áudio ao Service Locator. O teste tem de lhe dar um que anote os pedidos, de o tirar no fim, e de ler os sons de um frame de cada vez.

```python
class HockeySoundsTest(unittest.TestCase):
    def setUp(self) -> None:
        self.audio: RecordingAudio = RecordingAudio()
        services.provide_audio(self.audio)
        self.addCleanup(services.provide_audio, None)  # the null service back, for the tests after
        self.sounds: HockeySounds = HockeySounds()
        self.sounds.start(OPENING)

    def _heard(self, *states: HockeyState) -> list[Sound]:
        """The sounds of one frame that made `states`, oldest first."""
        self.audio.played.clear()
        self.sounds.hear(states)
        return self.audio.played
```

- O `setUp` corre antes de cada teste. Dá ao `services` o `RecordingAudio` ([`doubles.md`](doubles.md)), que anota cada som pedido, e o `addCleanup` repõe o nulo no fim, passe ou falhe o teste (Service Locator, P4 pp.36–37).
- Cada teste começa uma partida a partir do `OPENING`, como o ecrã faz no `new_match`.
- O `_heard` é um frame: recebe os estados desse frame, do mais velho ao mais novo, e devolve só os sons desse frame, porque apaga os anteriores antes. O `*states` junta num tuplo todos os argumentos que vierem, quantos forem ([bases: Funções](../../bases.md#funções)).

### Os toques

**Problema:** cada tipo de toque tem de ter o seu som, e dois toques no mesmo tick têm de soar os dois.

```python
    def test_each_kind_of_hit_has_its_own_sound(self) -> None:
        for event, sound in (
            (PADDLE, Sound.PUCK_HIT_PADDLE),
            (WALL, Sound.PUCK_HIT_WALL),
            (HockeyEvent.POWERUP_TAKEN, Sound.POWERUP_TAKEN),
        ):
            with self.subTest(event=event):
                self.sounds.start(OPENING)
                self.assertEqual(self._heard(_state(1, event)), [sound])

    def test_two_kinds_of_hit_in_one_tick_play_both(self) -> None:
        self.assertCountEqual(self._heard(_state(1, PADDLE | WALL)), [Sound.PUCK_HIT_PADDLE, Sound.PUCK_HIT_WALL])
```

- Cada bit dá o seu som, e só esse. O `start` antes de cada caso recomeça a partida, para o caso anterior não contar.
- Um disco apertado entre o taco e a parede tem os dois bits no mesmo tick, e soam os dois. O `assertCountEqual` não olha para a ordem.

**Problema:** um taco a empurrar o disco toca-lhe em muitos ticks seguidos. Um som por tick seria um zumbido de até 60 sons por segundo. O som tem de tocar só no primeiro tick de cada contacto.

```python
    def test_a_contact_that_lasts_several_ticks_sounds_once_on_its_first(self) -> None:
        self.assertEqual(self._heard(_state(1), _state(2, PADDLE), _state(3, PADDLE)), [Sound.PUCK_HIT_PADDLE])
        self.assertEqual(self._heard(_state(4, PADDLE)), [])  # still the same contact, in the next frame

    def test_a_new_contact_after_a_tick_without_one_sounds_again(self) -> None:
        self._heard(_state(1, WALL))
        self.assertEqual(self._heard(_state(2), _state(3, WALL)), [Sound.PUCK_HIT_WALL])
```

- **O flanco de subida.** O som toca quando o bit passa de desligado a ligado, de um estado para o seguinte. No primeiro teste, o contacto começa no tick 2 e continua no 3: um som. No frame seguinte, o tick 4 ainda tem o bit, e não soa, porque o `HockeySounds` guardou os bits do último estado de um frame para o outro.
- Um tick sem o bit acaba o contacto. No segundo teste, o tick 2 não tem o toque na parede, e o tick 3 volta a tê-lo: é um contacto novo, e soa.

**Problema:** um frame lento pode correr vários ticks com o mesmo som. Tocá-lo duas vezes no mesmo instante só o faz mais alto.

```python
    def test_each_sound_plays_at_most_once_a_frame(self) -> None:
        self.assertEqual(self._heard(_state(1, WALL), _state(2), _state(3, WALL)), [Sound.PUCK_HIT_WALL])

    def test_a_frame_with_no_ticks_plays_nothing(self) -> None:
        self.assertEqual(self._heard(), [])
```

- Dois contactos com a parede no mesmo frame (ticks 1 e 3) dão um som só. O `hear` junta num conjunto de bits tudo o que começou no frame e toca cada som uma vez.
- Um frame sem ticks não toca nada e não rebenta.

**Problema:** o golo tem som próprio, que vem dos eventos de jogo, e o serviço lê-se do disco. Os bits `GOAL` e `SERVE` não podem tocar nada aqui, ou o golo soava duas vezes.

```python
    def test_the_goal_and_the_serve_bit_play_none_of_these_sounds(self) -> None:
        # the goal sounds from GOAL_SCORED (ADR 0033); the serve from the puck that waits, below
        self.assertEqual(self._heard(_state(1, HockeyEvent.GOAL | HockeyEvent.SERVE)), [])
```

- O estado tem os dois bits, mas o disco anda a meio do gelo. Não soa nada: a tabela `HIT_SOUNDS` só tem os três toques ([`sounds.md`](../party/minigames/hockey/sounds.md)), e ninguém espera pelo serviço.

### O serviço

**Problema:** o serviço tem de soar uma vez, quando o disco começa a esperar, e não em cada tick da espera.

```python
    def test_the_serve_sounds_on_the_first_state_with_the_puck_waiting(self) -> None:
        self.assertEqual(self._heard(_state(1), _state(2, HockeyEvent.SERVE, waiting_for=0)), [Sound.PUCK_SERVED])
        self.assertEqual(self._heard(_state(3, waiting_for=0), _state(4, waiting_for=0)), [])

    def test_a_puck_served_again_where_it_already_waits_says_nothing_new(self) -> None:
        self._heard(_state(1, HockeyEvent.SERVE, waiting_for=1))
        self.assertEqual(self._heard(_state(2, HockeyEvent.SERVE, waiting_for=1)), [])
```

- No tick 2, o disco passa a esperar pelo lugar 0, e soa o serviço. Nos ticks 3 e 4 continua a esperar, e não soa mais.
- **Um disco servido outra vez no mesmo sítio não soa.** Se ninguém tocar no disco servido durante 3 s, a simulação serve-o outra vez, no mesmo ponto. Para quem joga, nada mudou: o disco continua à espera, e o anel continua à volta dele. É uma escolha registada no ADR 0056.

**Problema:** o convidado recebe os estados por UDP e pode perder o do tick do serviço, o único com o bit `SERVE`. O serviço tem de soar na mesma.

```python
    def test_the_serve_sounds_even_when_the_state_with_its_bit_was_lost(self) -> None:
        # the guest got tick 1, lost the serve's tick 2 by UDP, and got tick 3
        self._heard(_state(1))
        self.assertEqual(self._heard(_state(3, waiting_for=0)), [Sound.PUCK_SERVED])

    def test_the_next_serve_sounds_again_once_the_puck_has_moved(self) -> None:
        self._heard(_state(1, waiting_for=0))
        self.assertIn(Sound.PUCK_SERVED, self._heard(_state(2, PADDLE), _state(3), _state(4, waiting_for=1)))
```

- O tick 3 não tem o bit `SERVE`, mas tem o disco parado no ponto de serviço, e no tick 1 o disco andava. Soa o serviço. É por isto que o serviço se lê do disco (`waiting_server`) e não do bit: o disco está à espera em todos os estados da espera, e o bit só num ([`p08_rede.md`](../../p08_rede.md), ADR 0027).
- Depois de um toque, o disco anda, e o serviço seguinte volta a soar, aqui do outro lado.

### Uma partida nova

**Problema:** a revanche começa do zero. O que a partida anterior deixou (um contacto a meio, o disco à espera) não pode calar os primeiros sons da nova, e o primeiro estado da nova não pode soar como se fosse uma novidade.

```python
    def test_a_new_match_is_followed_from_its_first_state(self) -> None:
        self._heard(_state(9, PADDLE, waiting_for=0))  # the old match ended with a contact, the puck waiting
        self.sounds.start(OPENING)
        self.assertEqual(self._heard(_state(1, PADDLE)), [Sound.PUCK_HIT_PADDLE])
        self.assertEqual(self._heard(_state(2, waiting_for=0)), [Sound.PUCK_SERVED])

    def test_a_first_state_that_already_waits_is_the_one_before_and_says_nothing(self) -> None:
        self.sounds.start(_state(1, PADDLE, waiting_for=1))
        self.assertEqual(self._heard(_state(2, PADDLE, waiting_for=1)), [])
```

- A partida velha acabou com o taco encostado ao disco e o disco à espera. O `start` com o `OPENING` esquece isso: o toque do tick 1 da nova soa, e o serviço do tick 2 também.
- O `start` guarda o primeiro estado como o anterior. Se esse estado já tiver um contacto e o disco à espera, o estado seguinte igual não soa. A revisão independente pediu este teste: sem ele, um `start` que não guardasse o primeiro estado passava.

## Matéria usada

| Tópico | Slides | No código |
|---|---|---|
| Game Loop: vários ticks num frame | P4 p.24 | o `_heard` com vários estados; um som por frame |
| Service Locator: trocar o provider num teste | P4 pp.36–37 | o `setUp` dá o `RecordingAudio`, o `addCleanup` repõe o nulo |
| UDP perde datagramas | P8 p.11 | `test_the_serve_sounds_even_when_the_state_with_its_bit_was_lost` |
| Som no PyGame | PyGame 101 p.14 | os sons pedidos são os que o `MixerAudio` toca no jogo |

Fora dos slides: o flanco de subida (o bit que passa de desligado a ligado), os bits de evento combinados com `|`, `&` e `~` (um `Flag` do Python), o `addCleanup`, o `assertCountEqual` e o `subTest`.

## O que dizer na defesa

- "Os sons testam-se sem som: o Service Locator recebe um provider que anota os pedidos, e o teste compara a lista."
- "Um toque soa no primeiro tick do contacto, pelo flanco de subida do bit do evento, e cada som toca no máximo uma vez por frame. Os testes provam os dois casos com vários ticks num frame."
- "O serviço lê-se do disco parado no ponto de serviço. Há um teste que tira o estado com o bit do serviço, como o UDP faria, e o som toca na mesma."

## Perguntas que o docente pode fazer

1. **Como testam sons sem os ouvir?** Pelo Service Locator: o teste dá ao `services` um provider que, em vez de tocar, anota cada som numa lista. O `HockeySounds` pede o áudio como no jogo e não nota a diferença.
2. **Porque não soa o toque em cada tick do contacto?** Porque um taco a empurrar o disco toca-lhe muitos ticks seguidos, e seriam até 60 sons por segundo. O som toca quando o bit liga, e não enquanto está ligado. O teste dá dois ticks seguidos com o toque e espera um som.
3. **E se o contacto atravessar dois frames?** O `HockeySounds` guarda os bits do último estado de um frame para o outro. O teste dá o tick 4 com o toque num frame novo, e não soa.
4. **Porque é que o mesmo som não toca duas vezes num frame?** Porque os dois sons sairiam no mesmo instante, e só se ouvia um mais alto. O teste dá dois contactos com a parede num frame e espera um som.
5. **Porque é que o serviço não usa o bit `SERVE`?** Porque o bit só está no estado do tick do serviço, e o convidado pode perder esse estado por UDP. O disco parado no ponto de serviço está em todos os estados da espera. Um teste salta o estado do serviço e o som toca.
6. **Um disco servido outra vez soa outra vez?** Não. Continua à espera no mesmo sítio, e o anel continua. Para o jogador, não aconteceu nada de novo (ADR 0056).
7. **Para que serve o `start`?** Para cada partida começar do seu primeiro estado. Sem ele, a revanche comparava o tick 1 com o fim da partida anterior, e um contacto que lá estivesse calava o primeiro toque. Dois testes cobrem os dois lados.
8. **Porque é que o golo não está aqui?** Porque já soa pelo evento de jogo `GOAL_SCORED` (ADR 0033), nos dois PCs. Se soasse também aqui, ouvia-se duas vezes. Um teste confirma que o bit `GOAL` não toca nada.
