# `party/minigames/hockey/sounds.py`

**Em resumo:** este ficheiro põe o hóquei a fazer barulho. Em cada frame, olha para o que o jogo diz que aconteceu (o disco bateu num taco, numa parede, apanhou um power-up, está à espera do serviço) e toca o som de cada coisa, uma vez. Não muda nada no jogo: só ouve, como o desenho só vê.

É o par do `renderer.py` para o som: o desenho mostra os estados, e este ficheiro fá-los soar. Os dois leem os estados imutáveis que a simulação publica e nunca os mudam (ADR 0008), por isso funcionam igual contra a IA e em rede, no anfitrião e no convidado. A decisão está no ADR 0056; a matéria do som, em [`multimedia.md`](../../../../multimedia.md).

## O código, bloco a bloco

### Importações e a tabela dos toques

**Problema:** três bits de evento têm cada um o seu som, e o código que os toca não deve ter um `if` por som.

```python
"""The hockey's sounds: what the states say happened, played through the audio service."""

from collections.abc import Sequence

from party.core.services import Sound, services
from party.minigames.hockey.simulation import waiting_server
from party.minigames.hockey.state import HockeyEvent, HockeyState

HIT_SOUNDS: tuple[tuple[HockeyEvent, Sound], ...] = (  # the event bits that have a sound of their own
    (HockeyEvent.PUCK_HIT_PADDLE, Sound.PUCK_HIT_PADDLE),
    (HockeyEvent.PUCK_HIT_WALL, Sound.PUCK_HIT_WALL),
    (HockeyEvent.POWERUP_TAKEN, Sound.POWERUP_TAKEN),
)
```

- `Sequence` é o tipo «uma lista que só se lê» ([bases: Variáveis e type hints](../../../../bases.md#variáveis-e-type-hints)). O `hear` recebe os estados de um frame assim.
- `services` é o Service Locator do jogo, a que se pede o áudio ([`services.md`](../../core/services.md), P4 pp.36–37). `Sound` são os nomes dos sons.
- `waiting_server` vem da simulação: diz se o disco está à espera do serviço ([`simulation.md`](simulation.md)).
- **`HockeyEvent` são os bits de evento** do estado: cada tick, a simulação liga os bits do que aconteceu nesse tick ([`state.md`](state.md)). Um conjunto de bits num número, como interruptores numa fila: cada um ligado ou desligado ([bases: Enum, IntEnum e IntFlag](../../../../bases.md#enum-intenum-e-intflag)).
- **`HIT_SOUNDS` é uma tabela, em dados:** cada linha junta um bit ao seu som. O `hear` percorre-a, e um bit novo com som é uma linha nova, sem código novo.
- Os bits do golo (`GOAL`) e do serviço (`SERVE`) não estão aqui, de propósito. O golo e o fim da partida soam pelos eventos de jogo, a partir do placar (ADR 0033, [`app.md`](../../app.md)): tocá-los aqui era tocá-los duas vezes. O serviço lê-se do disco (abaixo).

### `HockeySounds`: o que se guarda de frame para frame

**Problema:** para saber se um toque *começou*, é preciso lembrar o que o estado anterior dizia. E o estado anterior pode ser do frame anterior.

```python
class HockeySounds:
    """The hockey's actions as sounds, as the renderer shows them as pictures: it reads the states
    and never changes them (ADR 0008), against the AI or in a room, on the host or the guest. Each
    frame it hears every state the frame made, oldest first, so a frame that ran two ticks misses
    neither, and it plays each sound at most once a frame. A hit sounds on the first tick of a
    contact: a paddle pushing the puck along touches it on many ticks in a row, which would be a
    buzz of up to 60 sounds a second. The serve sounds on the first state with the puck waiting for
    it (`waiting_server`), not on the SERVE bit, for the reason MatchEvents reads the score: the
    guest may lose the serve's state. The goal and the end are not here: they sound from the game
    events (ADR 0033). It asks the Service Locator for the audio as it plays (P4 pp.36-37; ADR 0056)."""

    __slots__ = ("_last_events", "_last_waiting")

    def __init__(self) -> None:
        self._last_events: HockeyEvent = HockeyEvent(0)  # the bits of the last state heard
        self._last_waiting: bool = False  # whether the puck waited for a serve in that state
```

- Guarda só duas coisas do último estado que ouviu: os bits de evento (`_last_events`) e se o disco estava à espera do serviço (`_last_waiting`). É a memória mínima para ver o que mudou.
- `HockeyEvent(0)` é «nenhum bit ligado».
- O `__slots__` diz que o objeto só tem estes dois atributos ([bases: Classes e objetos](../../../../bases.md#classes-e-objetos)).
- **Porque não guarda o estado inteiro:** chegam os bits e um booleano. Guardar o estado prendia um objeto que o loop já deitou fora.
- **Porque pede o áudio ao locator e não o recebe no construtor:** como os outros que tocam sons (os menus, o golo, a IA). Os testes correm com o serviço nulo, mudo, sem fazer nada; os que querem ouvir dão um áudio que regista o que tocou (`RecordingAudio`, [`test_hockey_sounds.md`](../../../tests/test_hockey_sounds.md)).

### `start`: uma partida nova

**Problema:** na revanche, o último estado guardado é o do fim da partida anterior. Comparar o primeiro estado da nova com ele dava sons falsos (ou calava um verdadeiro).

```python
    def start(self, first: HockeyState) -> None:
        """Follow a new match from its first state: the old match's last one says nothing about it."""
        self._last_events = first.events
        self._last_waiting = waiting_server(first.puck) is not None
```

- Os ecrãs da partida chamam o `start` quando começa uma partida, com o primeiro estado dela ([`screens.md`](../../screens.md)). A partir daí, o «anterior» é esse estado.
- O primeiro estado não toca nada: é a abertura, não aconteceu nada ainda.

### `hear`: os sons de um frame

**Problema:** num frame, o game loop pode correr zero, um ou vários ticks (P4 p.24). Um toque pode estar só num tick do meio. E um taco a empurrar o disco liga o bit do toque em muitos ticks seguidos.

```python
    def hear(self, states: Sequence[HockeyState]) -> None:
        """Play what started in the states of one frame, given oldest first."""
        started = HockeyEvent(0)  # the bits that were off in the state before and are on now
        served = False
        last_events, last_waiting = self._last_events, self._last_waiting
        for state in states:
            started |= state.events & ~last_events
            waiting = waiting_server(state.puck) is not None
            served = served or (waiting and not last_waiting)
            last_events, last_waiting = state.events, waiting
        self._last_events, self._last_waiting = last_events, last_waiting
        audio = services.get_audio()
        for event, sound in HIT_SOUNDS:
            if event in started:
                audio.play(sound)
        if served:
            audio.play(Sound.PUCK_SERVED)
```

- **Recebe todos os estados do frame**, do mais velho para o mais novo: o `frame_states` do game loop ([`loop.md`](../../core/loop.md)) ou da partida em rede. Num frame lento com dois ticks, os dois passam por aqui.
- **A subida de cada bit** (*rising edge*): `state.events & ~last_events` são os bits ligados neste estado e desligados no anterior. O `~` vira cada bit ao contrário (o «não»), e o `&` fica com os que estão ligados nos dois lados (o «e»). Um bit ligado nos dois estados (o mesmo contacto a continuar) não passa.
- O `|=` junta as subidas de todos os estados do frame em `started`: «ou» bit a bit. Assim, um toque em qualquer tick do frame conta.
- **O serviço** é a mesma ideia com um booleano: o disco está à espera agora (`waiting`) e não estava no estado anterior (`not last_waiting`).
- No fim do ciclo, o último estado do frame passa a ser o «anterior» do frame seguinte.
- **Cada som toca no máximo uma vez por frame.** O `started` é um conjunto de bits: dois toques no taco em dois ticks do mesmo frame dão um só bit ligado, e um só som. Os dois ticks estão a 16,7 ms um do outro, mas os dois `play` sairiam no mesmo frame, no mesmo instante, e em dois dos três tons ([`mixer_audio.md`](../../../core/mixer_audio.md)): um choque soaria a um acorde, e não a dois toques.
- **Dois tipos no mesmo tick tocam os dois:** um disco que bate no taco e na parede ao mesmo tempo liga os dois bits.
- **O áudio pede-se uma vez por frame**, ao locator, e cada som pede-se com `play`, que começa o som e volta logo (`services.md`). Com o serviço nulo, não acontece nada.
- **Porque a subida e não o bit:** um taco que leva o disco encostado liga o `PUCK_HIT_PADDLE` em todos os ticks do contacto, 60 por segundo. Tocar em cada um era um zumbido. Com a subida, soa uma vez por contacto, como um toque a sério.
- **Porque o serviço pelo disco e não pelo bit `SERVE`:** o bit só vem no tick do salto, e em rede o convidado pode perder esse estado (UDP, ADR 0027). O disco parado no ponto de serviço vê-se em qualquer estado da espera, por isso o primeiro que chega toca o som. É a razão do `MatchEvents`, que diz o golo a partir do placar e não de um bit (ADR 0033).
- **Um toque perdido em rede não se ouve.** Um ressalto numa parede liga o bit num só tick. Se o convidado perder esse estado, não há subida para ouvir. Perde-se pouco, e o disco a mudar de direção vê-se na mesma; o serviço, que importa mais, não depende disto.

## Números

Medidos a 2026-12-02, com um script à parte que não ficou no repositório:

- O `hear` com um estado por frame custa 1,4 µs.
- Numa partida IA contra IA, com as duas IAs a tocar, sons por minuto: toque no taco 28,4, na parede 29,1, power-up 1,1, serviço 1,1. Os da IA (13,7 ataques e 2,2 alarmes) vêm do `ai.py`.

## Matéria usada

| Tópico | Slides | No código |
|---|---|---|
| Service Locator | P4 pp.36–37 | `services.get_audio().play(...)` |
| Game Loop: vários ticks num frame | P4 p.24 | o `hear` lê todos os estados do frame |
| Double Buffer: estados imutáveis que se leem | P4 p.23 | os sons leem os estados e nunca os mudam |
| Som no PyGame | PyGame 101 p.14 | o `play` do `MixerAudio`, por trás do locator |
| Representação multimédia: imagem e som do mesmo facto | ficha | o som do serviço e o anel do `renderer.py` saem do mesmo `waiting_server` |
| Eventos em rede por UDP, que perde pacotes | P8 | o serviço lido do disco, e não do bit |

Fora dos slides: a subida de um sinal (*rising edge*), as operações bit a bit `&`, `|` e `~` sobre um `IntFlag`.

## O que dizer na defesa

- "Os sons do hóquei leem os estados, como o desenho: a simulação não sabe que há som. Por isso ouvem-se igual nos dois PCs em rede."
- "Cada toque soa na subida do bit: quando estava desligado no estado anterior e está ligado neste. Um taco a empurrar o disco liga o bit em muitos ticks, e assim soa uma vez. Lemos todos os estados do frame, e cada som toca no máximo uma vez por frame."
- "O serviço lê-se do disco parado no ponto de serviço, e não do bit `SERVE`, para o convidado o ouvir mesmo que perca esse estado por UDP."

## Perguntas que o docente pode fazer

1. **Porque é que a simulação não toca os sons, se é ela que sabe do toque?** Porque o convidado em rede não corre a simulação: só recebe os estados. E a simulação é pura, só regras (ADR 0008): com sons lá dentro, avançar um tick passava a ter um efeito fora do estado, também nos testes.
2. **O que é a subida de um bit?** É o momento em que passa de desligado a ligado. `state.events & ~last_events` dá os bits ligados agora e desligados antes. Os bits que continuam ligados não contam, por isso um contacto longo soa uma vez.
3. **Porque é que lê todos os estados do frame e não só o último?** Porque num frame lento o loop corre vários ticks, e um toque pode estar só num do meio. Lendo só o último, perdia-se.
4. **Dois toques no mesmo frame tocam duas vezes?** Não. As subidas juntam-se num conjunto de bits, e cada som toca no máximo uma vez por frame. Dois `play` no mesmo frame começavam no mesmo instante, em dois tons, e soavam a um acorde.
5. **Porque não tocar o serviço pelo bit `SERVE`?** Porque o bit só vem no tick do salto. O convidado recebe os estados por UDP e pode perder esse. O disco parado no ponto de serviço vê-se em toda a espera, por isso o primeiro estado que chega toca o som.
6. **Para que serve o `start`?** Na revanche, o «anterior» guardado era o fim da partida velha. O `start` faz do primeiro estado da partida nova o anterior, para a comparação começar do zero.
7. **Porque é que o golo não está aqui?** Já soa pelos eventos de jogo, a partir do placar (ADR 0033). Tocá-lo aqui também era ouvi-lo duas vezes.
8. **Como se testa sem colunas?** O teste dá ao locator um áudio que só regista os sons que lhe pedem (`RecordingAudio`), dá estados feitos à mão ao `hear` e confere a lista ([`test_hockey_sounds.md`](../../../tests/test_hockey_sounds.md)).
