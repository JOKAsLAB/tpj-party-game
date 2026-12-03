# `party/minigames/paint/sounds.py`

**Em resumo:** este ficheiro põe a Pinta a fazer barulho. Em cada frame, olha para o que o jogo diz que aconteceu e toca o som de cada coisa, uma vez. Há sons para a bola que sai, a bola que cai e pinta, as gotas que caem, o pick-up que aparece, o que se apanha, o tipo de tiro que acaba e a carga que chega ao máximo. Não muda nada no jogo: só ouve, como o desenho só vê.

É o irmão do [`sounds.py` do hóquei](../hockey/sounds.md), com a mesma forma: lê os estados imutáveis que a simulação publica e nunca os muda (ADR 0008). Por isso soa igual contra a IA e em rede, no anfitrião e no convidado. A diferença está no tipo de bits que lê (bloco do `hear`). A decisão está no ADR 0057; a matéria do som, em [`multimedia.md`](../../../../multimedia.md).

## O código, bloco a bloco

### Importações e a tabela dos eventos

**Problema:** três bits de evento têm cada um o seu som, e o código que os toca não deve ter um `if` por som.

```python
"""The Pinta's sounds: what the states say happened, played through the audio service."""

from collections.abc import Sequence

from party.core.minigame import PLAYERS
from party.core.services import Sound, services
from party.minigames.paint.state import FULL_CHARGE, USUAL_SHOT, PaintEvent, PaintState

EVENT_SOUNDS: tuple[tuple[PaintEvent, Sound], ...] = (  # the event bits that have a sound of their own
    (PaintEvent.SHOT, Sound.PAINT_SHOT),
    (PaintEvent.SPLAT, Sound.PAINT_SPLAT),
    (PaintEvent.DRIP, Sound.PAINT_DRIP),
)
```

- `Sequence` é o tipo «uma lista que só se lê» ([bases: Variáveis e type hints](../../../../bases.md#variáveis-e-type-hints)). O `hear` recebe os estados de um frame assim.
- `PLAYERS` é o número de jogadores, 2 ([`minigame.md`](../../core/minigame.md)). Os sons guardam uma coisa por jogador.
- `services` é o Service Locator do jogo, a que se pede o áudio ([`services.md`](../../core/services.md), P4 pp.36–37). `Sound` são os nomes dos sons.
- Do estado da Pinta vêm os bits de evento (`PaintEvent`) e dois números com nome: `USUAL_SHOT`, o tipo de tiro de quem não apanhou nada, e `FULL_CHARGE`, a carga cheia ([`state.md`](state.md)).
- **`PaintEvent` são os bits de evento** do estado: em cada tick, a simulação liga o bit do que aconteceu nesse tick. `SHOT` quando sai uma bola, `SPLAT` quando uma cai e pinta, `DRIP` quando caem gotas de um salpico ([`simulation.md`](simulation.md)). Um conjunto de bits num número, como interruptores numa fila ([bases: Enum, IntEnum e IntFlag](../../../../bases.md#enum-intenum-e-intflag)).
- **`EVENT_SOUNDS` é uma tabela, em dados**, como a `HIT_SOUNDS` do hóquei: cada linha junta um bit ao seu som. O `hear` percorre-a.
- O fim da partida não está aqui: soa pelo evento de jogo `MATCH_OVER`, a partir do resultado (ADR 0033, [`app.md`](../../app.md)). Na Pinta não há golos: o marcador é a percentagem pintada, que sobe e desce sempre ([`events.md`](../../core/events.md)).

### `PaintSounds`: o que se guarda de frame para frame

**Problema:** para saber se um pick-up *apareceu*, ou se a carga *chegou* ao máximo, é preciso lembrar o que o estado anterior dizia. E o estado anterior pode ser do frame anterior.

```python
class PaintSounds:
    """The Pinta's actions as sounds, as HockeySounds plays the hockey's (ADR 0056): it reads the
    states of each frame, oldest first, and never changes them (ADR 0008), on the host or the guest,
    and plays each sound at most once a frame. A bit of the Pinta's events is a fact of one tick
    (a shot, a splat, the drops of a splash landing), not a contact that lasts, so every state that
    carries it counts: two shots on two ticks in a row are two shots. The guest gets each state
    once (GuestMatch.frame_states), so no state is heard twice; a state it lost by UDP loses that
    tick's bits, as the hockey's hits. The pick-up and the charge are read from what every state
    shows, as the hockey's serve: a pick-up shows when the floor gets one and is taken when the
    floor loses it (a pick-up never leaves otherwise), a picked-up kind of shot ends when the player
    holds the usual one again, and a charge is full on the first state at FULL_CHARGE. Those sound
    even when the state where they changed was lost. It asks the Service Locator for the audio as
    it plays (P4 pp.36-37; ADR 0057)."""

    __slots__ = ("_pickup_shown", "_powered", "_was_full")

    def __init__(self) -> None:
        self._pickup_shown: bool = False  # whether the last state heard had a pick-up on the floor
        self._powered: list[bool] = [False] * PLAYERS  # each seat holding a picked-up kind of shot in it
        self._was_full: list[bool] = [False] * PLAYERS  # each seat's charge at FULL_CHARGE in it
```

- Guarda três coisas do último estado que ouviu: se havia um pick-up no chão (`_pickup_shown`), e, para cada jogador, se tinha um tipo de tiro apanhado (`_powered`) e se tinha a carga cheia (`_was_full`). É a memória mínima para ver o que mudou.
- Os bits de evento não se guardam, ao contrário do hóquei. A razão está no `hear`.
- **Listas que mudam no lugar:** o `hear` escreve nas duas listas o que cada jogador tem agora, em vez de fazer listas novas. O custo foi medido: 1,2 µs por frame (secção Números), por isso não há nada a otimizar aqui.
- `[False] * PLAYERS` é uma lista com um `False` por jogador: `[False]` é uma lista de um elemento, e multiplicá-la por 2 repete-o, `[False, False]`. Uma lista, ao contrário de um tuplo, pode mudar depois, e é isso que o `hear` faz a cada estado.
- O `__slots__` diz que o objeto só tem estes três atributos ([bases: Classes e objetos](../../../../bases.md#classes-e-objetos)).
- **Porque pede o áudio ao locator e não o recebe no construtor:** como todos os outros que tocam sons (os menus, os eventos, o hóquei). Os testes correm com o serviço nulo, mudo; os que querem ouvir dão um áudio que regista o que tocou (`RecordingAudio`, [`test_paint_sounds.md`](../../../tests/test_paint_sounds.md)).

### `start`: uma partida nova

**Problema:** na revanche, o que ficou guardado é o fim da partida anterior. Se lá havia um pick-up no chão, o primeiro estado da nova, sem pick-up, parecia um pick-up apanhado.

```python
    def start(self, first: PaintState) -> None:
        """Follow a new match from its first state: the old match's last one says nothing about it."""
        self._pickup_shown = first.pickup is not None
        for seat, player in enumerate(first.players):
            self._powered[seat] = player.shot != USUAL_SHOT
            self._was_full[seat] = player.charge >= FULL_CHARGE
```

- Os ecrãs da partida chamam o `start` quando começa uma partida, com o primeiro estado dela ([`screens.md`](../../screens.md)). A partir daí, o «anterior» é esse estado.
- O primeiro estado não toca nada: é a abertura, não aconteceu nada ainda.
- O `enumerate` dá o lugar de cada jogador ao lado do jogador: `for seat, player in enumerate(first.players)` corre com `seat` a 0 e o primeiro jogador, depois com `seat` a 1 e o segundo. O lugar serve de índice nas listas do objeto.

### `hear`: os sons de um frame

**Problema:** num frame, o game loop pode correr zero, um ou vários ticks (P4 p.24). Uma bola pode sair num tick do meio, e dois disparos podem cair em dois ticks seguidos.

```python
    def hear(self, states: Sequence[PaintState]) -> None:
        """Play what happened in the states of one frame, given oldest first."""
        happened = PaintEvent(0)
        shown = taken = ended = filled = False
        pickup_shown, powered, was_full = self._pickup_shown, self._powered, self._was_full
        for state in states:
            happened |= state.events
            on_floor = state.pickup is not None
            shown = shown or (on_floor and not pickup_shown)
            taken = taken or (pickup_shown and not on_floor)
            pickup_shown = on_floor
            for seat, player in enumerate(state.players):
                holds = player.shot != USUAL_SHOT
                ended = ended or (powered[seat] and not holds)
                powered[seat] = holds
                at_full = player.charge >= FULL_CHARGE
                filled = filled or (at_full and not was_full[seat])
                was_full[seat] = at_full
        self._pickup_shown = pickup_shown
        audio = services.get_audio()
        for event, sound in EVENT_SOUNDS:
            if event in happened:
                audio.play(sound)
        if shown:
            audio.play(Sound.POWERUP_SHOWN)
        if taken:
            audio.play(Sound.POWERUP_TAKEN)
        if ended:
            audio.play(Sound.POWERUP_ENDED)
        if filled:
            audio.play(Sound.CHARGE_FULL)
```

- **Recebe todos os estados do frame**, do mais velho para o mais novo: o `frame_states` do game loop ([`loop.md`](../../core/loop.md)) ou da partida em rede. Num frame lento com dois ticks, os dois passam por aqui.
- **Os bits juntam-se todos**, sem comparar com o estado anterior: `happened |= state.events`. O `|=` é o «ou» bit a bit, e no fim `happened` tem ligado cada bit que esteve ligado em algum estado do frame.
- **Porque não a subida do bit, como no hóquei:** no hóquei, um bit diz «está em contacto neste tick», e um taco que empurra o disco liga-o em muitos ticks seguidos. Na Pinta, um bit diz «aconteceu neste tick»: a bola sai num tick só. Dois bits `SHOT` em dois ticks seguidos são dois disparos, um de cada jogador. Com a subida, o segundo calava-se. Um teste prova-o.
- **E se o convidado receber o mesmo estado duas vezes?** Não recebe: o `frame_states` da partida em rede dá cada estado do anfitrião uma só vez ([`remote_match.md`](../../net/remote_match.md)). Se recebesse, o mesmo disparo soava outra vez, e por isso o hóquei, que guarda os bits, não teria este problema. Aqui, o contrato do `frame_states` chega.
- **O pick-up, pelo chão:** `on_floor` diz se este estado tem um pick-up. Apareceu (`shown`) se o anterior não tinha; foi apanhado (`taken`) se o anterior tinha e este não. Um pick-up só sai do chão quando alguém o apanha ([`simulation.md`](simulation.md), `_offer_pickup`), por isso «saiu» quer dizer «apanhado».
- **O tipo de tiro, por jogador:** `holds` diz se o jogador tem um tipo apanhado. Acabou (`ended`) se o tinha no estado anterior e já não tem. Quem troca um tipo apanhado por outro continua a ter um: não acaba, e soa só o pick-up apanhado.
- **A carga cheia, por jogador:** `at_full` diz se a carga está no máximo neste estado, e `was_full[seat]` se estava no anterior. Soa (`filled`, «encheu») no primeiro estado com a carga cheia. Enquanto o jogador segura, continua cheia e não soa outra vez; quando larga, a carga volta a 0, e a seguinte volta a soar.
- **Porque o pick-up e a carga pelo que o estado mostra, e não por bits novos:** pela razão do serviço do hóquei. Um bit só vem num tick, e o convidado pode perder esse estado por UDP. Um pick-up no chão, um tipo de tiro e uma carga estão em todos os estados, por isso o primeiro que chega depois da mudança toca o som.
- O `shown or (...)` junta as mudanças de todos os estados do frame: basta uma.
- No fim do ciclo, o último estado do frame passa a ser o «anterior» do frame seguinte. As duas listas já mudaram no lugar; só o booleano do pick-up se guarda.
- **Cada som toca no máximo uma vez por frame.** Dois disparos em dois ticks do mesmo frame dão um bit e um som. Os dois `play` sairiam no mesmo frame, ao mesmo tempo, e ouviam-se como um só, mais alto. O mesmo vale para os dois jogadores: duas cargas que enchem no mesmo frame dão um «ting». Há testes para os dois casos.
- **O áudio pede-se uma vez por frame**, ao locator, e cada som pede-se com `play`, que começa o som e volta logo ([`services.md`](../../core/services.md)). Com o serviço nulo, não acontece nada.
- **Um evento perdido em rede não se ouve.** Se o convidado perder o estado de um disparo, não há bit para ouvir. A bola vê-se na mesma no estado seguinte, e a tinta também; o pick-up e a carga não dependem disto.
- **No convidado, tudo chega com o atraso da rede.** Ouve e vê a própria carga cheia quando o estado do anfitrião chega, 84 a 117 ms depois da tecla, em contas ([`p08_rede.md`](../../../../p08_rede.md)). Não é um erro: é o preço de o anfitrião correr a simulação (ADR 0026).

## Números

Medidos a 2026-12-02, com um script à parte que não ficou no repositório:

- O `hear` com um estado por frame custa 1,2 µs, a mais rápida de 5 × 100 000 chamadas.
- Numa partida IA contra IA, sons por minuto (semente 0 e semente 5): disparo 254 e 272, mancha 248 e 267, gotas 242 e 256, pick-up que aparece, apanhado e que acaba 6 cada. A carga cheia não soa nenhuma vez, porque a IA larga logo que a carga chega ao alvo. Com jogadores a carregar, os disparos devem ser menos (não medido).
- A Pinta faz cerca de 12 sons por segundo, contra 1 no hóquei. Por isso os três frequentes (disparo, mancha e gotas) soam abaixo dos quatro raros, medidos pela energia e não pelo volume do `sounds.json`, que é só o pico (ADR 0057, [`synth.md`](../../core/synth.md)).

## Matéria usada

| Tópico | Slides | No código |
|---|---|---|
| Service Locator | P4 pp.36–37 | `services.get_audio().play(...)` |
| Game Loop: vários ticks num frame | P4 p.24 | o `hear` lê todos os estados do frame |
| Double Buffer: estados imutáveis que se leem | P4 p.23 | os sons leem os estados e nunca os mudam |
| Som no PyGame | PyGame 101 p.14 | o `play` do `MixerAudio`, por trás do locator |
| Representação multimédia: imagem e som do mesmo facto | ficha | o som da carga cheia e o ponto do `renderer.py` saem do mesmo `FULL_CHARGE` |
| Eventos em rede por UDP, que perde pacotes | P8 | o pick-up, o tipo de tiro e a carga lidos do que o estado mostra |

Fora dos slides: as operações bit a bit `|` e `in` sobre um `IntFlag`; a diferença entre um bit que diz um facto de um tick e um que diz um contacto que dura.

## O que dizer na defesa

- "Os sons da Pinta leem os estados, como o desenho e como os do hóquei: a simulação não sabe que há som, e por isso ouvem-se igual nos dois PCs."
- "Os bits da Pinta são factos de um tick, por isso soam em cada estado que os traz, no máximo uma vez por frame. No hóquei, os bits são contactos que duram, e soam na subida."
- "O pick-up, o tipo de tiro e a carga leem-se do que cada estado mostra, e não de um bit, para o convidado os ouvir mesmo que perca o estado da mudança."

## Perguntas que o docente pode fazer

1. **Porque é que aqui não usam a subida do bit, como no hóquei?** Porque o bit quer dizer outra coisa. No hóquei, `PUCK_HIT_PADDLE` está ligado em todos os ticks em que o taco toca no disco; na Pinta, `SHOT` só está ligado no tick em que a bola sai. Dois disparos em ticks seguidos são dois factos, e a subida calava o segundo.
2. **Então o mesmo estado ouvido duas vezes soava duas vezes?** Soava, mas não acontece: cada estado chega ao `hear` uma só vez, no anfitrião pelo game loop e no convidado pelo `frame_states` da partida em rede, que o promete.
3. **Como é que sabem que alguém apanhou o pick-up, se não há bit para isso?** O pick-up estava no chão no estado anterior e já não está. Na Pinta, um pick-up só sai do chão quando alguém o apanha, por isso a saída chega.
4. **E se o convidado perder o estado em que o pick-up foi apanhado?** O estado seguinte também já não tem o pick-up, por isso a comparação dá o mesmo resultado, e o som toca. Há um teste que salta esse estado.
5. **Porque é que apanhar um pick-up toca o som do power-up do hóquei?** Porque é o mesmo facto: o jogador ganhou um poder por algum tempo. Um pilar do projeto é os minijogos serem coerentes entre si, e o mesmo som diz o mesmo nos dois.
6. **Porque é que a carga cheia tem som?** Carregar é a ação principal do jogador, e depois de um segundo segurar mais já não leva a bola mais longe. O som diz isso sem o jogador olhar para o anel. O ponto no meio do anel diz o mesmo a quem joga sem som ([`renderer.md`](renderer.md)).
7. **Porque não um som que sobe enquanto carrega?** Precisava de parar o som quando o jogador larga cedo, e de lhe mudar o tom. O serviço de áudio só tem `play` (ADR 0055); um `stop` e um tom mudavam a interface de todos os providers. Fica de fora, e está no ADR 0057.
8. **12 sons por segundo não cansam?** Podem cansar. Os três frequentes são curtos e ficam abaixo dos raros em energia, medida, e cada som tem três tons que alternam (ADR 0055). O jogo ainda não tem volume nem mudo (dívida da #41).
9. **Como se testa sem colunas?** O teste dá ao locator um áudio que só regista os sons que lhe pedem, dá estados feitos à mão ao `hear` e confere a lista. Quatro testes jogam uma Pinta a sério e ouvem cada tick, um deles o ciclo inteiro de um pick-up ([`test_paint_sounds.md`](../../../tests/test_paint_sounds.md)).
