# `party/minigames/petanque/sounds.py`

**Em resumo:** este ficheiro põe a petanca a fazer barulho. Em cada frame, olha para o que o jogo diz que aconteceu e toca o som de cada coisa, uma vez. Há sons para a bola que sai da mão, a bola que cai, os choques entre bolas, com o bolim e com as pedras, a bola que sai do campo, o lançamento desfeito, a carga cheia, a ronda sem pontos e a ronda nova. Não muda nada no jogo: só ouve, como o desenho só vê.

É o terceiro irmão, depois do [`sounds.py` do hóquei](../hockey/sounds.md) e do [da Pinta](../paint/sounds.md), com a mesma forma: lê os estados imutáveis que a simulação publica e nunca os muda (ADR 0008). Por isso soa igual contra a IA e em rede, no anfitrião e no convidado. A novidade é que junta as duas maneiras de ler bits: os factos de um tick, como a Pinta, e os choques na subida, como o hóquei (bloco do `hear`). A decisão está no ADR 0058; a matéria do som, em [`multimedia.md`](../../../../multimedia.md).

## O código, bloco a bloco

### Importações e a tabela dos eventos

**Problema:** sete bits de evento têm cada um o seu som, e o código que os toca não deve ter um `if` por som.

```python
"""The petanque's sounds: what the states say happened, played through the audio service."""

from collections.abc import Sequence

from party.core.services import Sound, services
from party.minigames.petanque.simulation import score_round
from party.minigames.petanque.state import CHARGE_MAX, PetanqueEvent, PetanqueState, Phase

EVENT_SOUNDS: tuple[tuple[PetanqueEvent, Sound], ...] = (  # the event bits that have a sound of their own
    (PetanqueEvent.THROW, Sound.BALL_THROWN),
    (PetanqueEvent.LAND, Sound.BALL_LANDED),
    (PetanqueEvent.BALL_HIT, Sound.BALLS_CLACK),
    (PetanqueEvent.JACK_HIT, Sound.JACK_HIT),
    (PetanqueEvent.STONE_HIT, Sound.PUCK_HIT_WALL),  # a stone sounds as the hockey's walls: hitting something still
    (PetanqueEvent.OUT, Sound.BALL_OUT),
    (PetanqueEvent.UNDO, Sound.THROW_UNDONE),
)
HITS: PetanqueEvent = PetanqueEvent.BALL_HIT | PetanqueEvent.JACK_HIT | PetanqueEvent.STONE_HIT
```

- `Sequence` é o tipo «uma lista que só se lê» ([bases: Variáveis e type hints](../../../../bases.md#variáveis-e-type-hints)). O `hear` recebe os estados de um frame assim.
- `services` é o Service Locator do jogo, a que se pede o áudio ([`services.md`](../../core/services.md), P4 pp.36–37). `Sound` são os nomes dos sons.
- `score_round` é a regra que diz quem tem o ponto ([`simulation.md`](simulation.md)). O som usa-a para saber se uma ronda acabou sem pontos, a mesma pergunta que o desenho faz ([`renderer.md`](renderer.md)): as regras ficam num só sítio.
- Do estado vêm os bits de evento (`PetanqueEvent`), a fase (`Phase`: a apontar, a rolar, fim de ronda) e `CHARGE_MAX`, a carga cheia ([`state.md`](state.md)).
- **`PetanqueEvent` são os bits de evento** do estado: em cada tick, a simulação liga o bit do que aconteceu. Um conjunto de bits num número, como interruptores numa fila ([bases: Enum, IntEnum e IntFlag](../../../../bases.md#enum-intenum-e-intflag)).
- **`EVENT_SOUNDS` é uma tabela, em dados**, como a do hóquei e a da Pinta: cada linha junta um bit ao seu som. O `hear` percorre-a.
- **A pedra soa como a parede do hóquei.** É o mesmo facto: bater em algo que não se mexe. Um pilar do projeto é os minijogos serem coerentes entre si, e o mesmo som diz o mesmo nos dois.
- **`HITS` junta os três bits de choque.** São os que se tratam como no hóquei (bloco do `hear`).
- A ronda com pontos não está aqui: o placar sobe e soa o golo, pelo evento de jogo `GOAL_SCORED` ([`events.md`](../../core/events.md)). O fim da partida soa pelo `MATCH_OVER` (ADR 0033).

### `PetanqueSounds`: o que se guarda de frame para frame

**Problema:** para saber se um choque *começou*, se a carga *chegou* ao máximo ou se a ronda *acabou*, é preciso lembrar o que o estado anterior dizia. E o estado anterior pode ser do frame anterior.

```python
class PetanqueSounds:
    __slots__ = ("_last_events", "_phase", "_was_full")

    def __init__(self) -> None:
        self._last_events: PetanqueEvent = PetanqueEvent(0)  # the bits of the last state heard
        self._phase: Phase = Phase.AIMING  # its phase
        self._was_full: bool = False  # whether the thrower's charge was at CHARGE_MAX in it
```

- Guarda três coisas do último estado que ouviu: os bits (`_last_events`), a fase (`_phase`) e se a carga estava cheia (`_was_full`). É a memória mínima para ver o que mudou.
- Uma carga só, e não uma por jogador como na Pinta: na petanca só quem tem a vez carrega, e o estado só traz a carga dele.
- O `__slots__` diz que o objeto só tem estes três atributos ([bases: Classes e objetos](../../../../bases.md#classes-e-objetos)).
- **Porque pede o áudio ao locator e não o recebe no construtor:** como todos os outros que tocam sons. Os testes correm com o serviço nulo, mudo; os que querem ouvir dão um áudio que regista o que tocou (`RecordingAudio`, [`test_petanque_sounds.md`](../../../tests/test_petanque_sounds.md)).

### `start`: uma partida nova

**Problema:** na revanche, o que ficou guardado é o fim da partida anterior. Se ela acabou na pausa de uma ronda, o primeiro estado da nova, a apontar, parecia uma ronda nova e soava.

```python
    def start(self, first: PetanqueState) -> None:
        """Follow a new match from its first state: the old match's last one says nothing about it."""
        self._last_events = first.events
        self._phase = first.phase
        self._was_full = first.charge >= CHARGE_MAX
```

- Os ecrãs da partida chamam o `start` quando começa uma partida, com o primeiro estado dela ([`screens.md`](../../screens.md)). A partir daí, o «anterior» é esse estado.
- O primeiro estado não toca nada: é a abertura. Há um teste que dá um primeiro estado com um choque ligado, a carga cheia e a fase de fim de ronda, e confere que o seguinte, igual, não soa.

### `hear`: os sons de um frame

**Problema:** num frame, o game loop pode correr zero, um ou vários ticks (P4 p.24). Duas bolas podem cair em dois ticks seguidos, e um choque pode passar de bola em bola durante vários ticks.

```python
    def hear(self, states: Sequence[PetanqueState]) -> None:
        """Play what happened in the states of one frame, given oldest first."""
        happened = PetanqueEvent(0)
        filled = void = new_round = False
        last_events, phase, was_full = self._last_events, self._phase, self._was_full
        for state in states:
            happened |= state.events & ~(last_events & HITS)  # a hit already on in the state before goes on
            last_events = state.events
            at_full = state.charge >= CHARGE_MAX
            filled = filled or (at_full and not was_full)
            was_full = at_full
            if state.phase is not phase:
                if state.phase is Phase.ROUND_OVER:
                    void = void or score_round(state.jack, state.balls)[0] is None
                elif phase is Phase.ROUND_OVER:
                    new_round = True
                phase = state.phase
        self._last_events, self._phase, self._was_full = last_events, phase, was_full
        audio = services.get_audio()
        for event, sound in EVENT_SOUNDS:
            if event in happened:
                audio.play(sound)
        if filled:
            audio.play(Sound.CHARGE_FULL)
        if void:
            audio.play(Sound.ROUND_VOID)
        if new_round:
            audio.play(Sound.PUCK_SERVED)
```

- **Recebe todos os estados do frame**, do mais velho para o mais novo: o `frame_states` do game loop ([`loop.md`](../../core/loop.md)) ou da partida em rede. Num frame lento com dois ticks, os dois passam por aqui.
- **A linha que importa é a primeira do ciclo.** `last_events & HITS` são os choques que já estavam ligados no estado anterior. O `~` inverte-os: dá todos os bits menos esses. O `&` com os bits deste estado tira-lhes os choques que continuam. O que sobra junta-se a `happened` com `|=`, o «ou» bit a bit.
- **Os factos de um tick contam em cada estado**, como na Pinta. `THROW`, `LAND`, `OUT` e `UNDO` não estão em `HITS`, por isso passam sempre. Duas bolas que caem em dois ticks seguidos são duas quedas, e as duas soam. Um teste prova-o.
- **Os choques soam na subida**, como no hóquei: só no primeiro tick de uma fila de ticks com o bit. Quando uma bola bate num monte, o choque passa de bola em bola, e o bit `BALL_HIT` fica ligado até 7 ticks seguidos. Ao ouvido é um «clac» só; contado em cada estado, era um zumbido. Um choque de outro tipo que começa enquanto outro dura soa na mesma: o `~` só apaga os bits que já estavam ligados.
- **Porque esta mistura, e não uma regra só.** A subida para todos calava a segunda de duas quedas seguidas. Cada estado para todos dava o zumbido. Os dois tipos de bit querem dizer coisas diferentes: «aconteceu neste tick» e «está a bater neste tick».
- **A carga cheia** soa no primeiro estado com `charge >= CHARGE_MAX`, como na Pinta. Enquanto o jogador segura, continua cheia e não soa outra vez; quando larga, a carga volta a 0, e a seguinte volta a soar.
- **A ronda sem pontos** soa quando a fase passa a `ROUND_OVER` e o `score_round` não dá dono ao ponto: o bolim saiu do campo, ou as duas melhores bolas estão à mesma distância, ou não há bolas em jogo. Durante os 3 s da pausa, a fase não muda, por isso não volta a soar.
- **A ronda nova** soa quando a fase sai de `ROUND_OVER`: é o serviço do hóquei, o mesmo facto (o jogo espera que alguém jogue), com o mesmo som. Passar a vez ao outro, de `MOVING` para `AIMING`, não soa: acontece depois de cada lançamento, e quem joga já o vê pela bola na mão.
- **Porque a carga e as rondas pelo estado, e não por bits novos:** pela razão do hóquei e da Pinta. Um bit só vem num tick, e o convidado pode perder esse estado por UDP. A carga e a fase estão em todos os estados, por isso o primeiro que chega depois da mudança toca o som. Há um teste que salta o estado em que a ronda acabou.
- **Cada som toca no máximo uma vez por frame.** Duas quedas em dois ticks do mesmo frame dão um bit e um som. Os dois `play` sairiam no mesmo frame, ao mesmo tempo, e ouviam-se como um só, mais alto.
- **O áudio pede-se uma vez por frame**, ao locator, e cada som pede-se com `play`, que começa o som e volta logo ([`services.md`](../../core/services.md)). Com o serviço nulo, não acontece nada.
- **Um evento perdido em rede não se ouve.** Se o convidado perder o estado de uma queda, não há bit para ouvir; a bola vê-se na mesma no estado seguinte. Um choque perdido também. A carga e as rondas não dependem disto.

## Números

Medidos a 2026-12-03, com um script à parte que não ficou no repositório:

- O `hear` com um estado por frame custa 2,1 µs, o melhor de 5 passagens pelos 6315 estados de uma partida.
- Numa partida IA contra IA (105 s, 5–1), sons por minuto: lançamento e queda 20 cada, bola contra bola 18, bolim 4,6, ronda nova 2,9, pedra, bola fora e ronda sem pontos 0,6 cada. Ao todo, 67 por minuto, cerca de 1 por segundo, como o hóquei e muito menos do que os 12 por segundo da Pinta. A carga cheia não soa: a IA nunca carrega até ao fim.
- A mistura mediu-se pela energia em 400 ms, em dBFS (decibéis abaixo do máximo; mais perto de 0 é mais alto), e não pelo `volume` do `sounds.json`, que é só o pico ([`synth.md`](../../core/synth.md)). Lançamento −29,2 e queda −28,6, abaixo de quase tudo, porque são os mais frequentes; bolim −24,8 e bola contra bola −23,8, ao nível do toque no taco do hóquei (−24,7); desfazer −21,7; bola fora −19,9; ronda sem pontos −17,7, abaixo do golo (−15,0), que é o momento maior. A ronda sem pontos começou a −13,8, acima do golo, e o bolim a −27,0, quase tapado pela bola contra bola: os picos acertaram-se a 0,35 e 0,65.

## Matéria usada

| Tópico | Slides | No código |
|---|---|---|
| Service Locator | P4 pp.36–37 | `services.get_audio().play(...)` |
| Game Loop: vários ticks num frame | P4 p.24 | o `hear` lê todos os estados do frame |
| Double Buffer: estados imutáveis que se leem | P4 p.23 | os sons leem os estados e nunca os mudam |
| Som no PyGame | PyGame 101 p.14 | o `play` do `MixerAudio`, por trás do locator |
| Representação multimédia: imagem e som do mesmo facto | ficha | o som e o ponto da carga cheia saem do mesmo `CHARGE_MAX`; o som e as palavras da ronda sem pontos, do mesmo `score_round` |
| Eventos em rede por UDP, que perde pacotes | P8 | a carga e as rondas lidas do que o estado mostra |

Fora dos slides: as operações bit a bit `|`, `&`, `~` e `in` sobre um `IntFlag`; a diferença entre um bit que diz um facto de um tick e um que diz um contacto que dura.

## O que dizer na defesa

- "Os sons da petanca leem os estados, como o desenho e como os dos outros dois minijogos: a simulação não sabe que há som, e por isso ouvem-se igual nos dois PCs."
- "Há dois tipos de bit. Lançar, cair, sair e desfazer são factos de um tick, e soam em cada estado que os traz. Os choques passam de bola em bola durante vários ticks, e soam só na subida, como os toques do hóquei."
- "A carga cheia, a ronda sem pontos e a ronda nova leem-se da carga e da fase de cada estado, e não de um bit, para o convidado as ouvir mesmo que perca o estado da mudança."

## Perguntas que o docente pode fazer

1. **Porque é que os choques usam a subida e as quedas não?** Porque o bit quer dizer outra coisa. Uma queda acontece num tick: duas em ticks seguidos são duas bolas, e as duas soam. Um choque num monte de bolas passa de uma para outra durante vários ticks, e soava a zumbido.
2. **O que faz o `~(last_events & HITS)`?** Escolhe os choques que já estavam ligados no estado anterior e tira-os aos bits deste. Os factos de um tick nunca são tirados, porque não estão em `HITS`.
3. **Como sabem que uma ronda acabou sem pontos?** A fase passa a fim de ronda e o `score_round`, a mesma regra que a simulação usa, não dá o ponto a ninguém. O desenho faz a mesma pergunta para escrever «SEM PONTOS», por isso o som e a imagem nunca discordam.
4. **E a ronda com pontos?** Já soa: o placar sobe e o evento de jogo do golo toca o `GOAL`, como nos outros minijogos. Tocar também aqui dava dois sons para o mesmo facto.
5. **Porque é que a ronda nova toca o som do serviço do hóquei?** Porque é o mesmo facto: o jogo para e espera que alguém jogue. Os minijogos são coerentes entre si, e o mesmo som diz o mesmo.
6. **Porque é que passar a vez não tem som?** Acontece depois de cada lançamento, sempre no mesmo ritmo, e a bola na mão já mostra de quem é a vez. Um som a cada vez cansava sem dizer nada de novo (ADR 0058).
7. **E se o convidado perder o estado em que a ronda acabou?** O estado seguinte também está em fim de ronda, e a comparação com a fase anterior dá o mesmo. Há um teste que salta esse estado.
8. **O volume segue a força do choque?** Não. O serviço de áudio só tem `play(sound)`, sem volume (ADR 0055). Mudá-lo mudava a interface e os dois providers. Está na dívida do ADR 0058.
9. **Como se testa sem colunas?** O teste dá ao locator um áudio que só regista os sons que lhe pedem, dá estados feitos à mão ao `hear` e confere a lista. Cinco testes jogam uma petanca a sério e ouvem cada tick, um deles uma ronda inteira até o bolim sair e a seguinte começar ([`test_petanque_sounds.md`](../../../tests/test_petanque_sounds.md)).
