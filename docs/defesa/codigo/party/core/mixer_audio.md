# `party/core/mixer_audio.py`

**Em resumo:** é quem toca os sons a sério. No arranque, pede ao sintetizador as amostras de cada som, em três tons ligeiramente diferentes, e entrega-as ao mixer do pygame. Durante o jogo, quando alguém pede um som, só o começa: as amostras já estão feitas.

O jogo não cria o seu áudio: pede-o a um balcão, o `services`, e toca o que de lá vier. Este padrão chama-se Service Locator (P4 pp.36–37; [`services.md`](services.md)); o balcão é o locator, e quem lá fica a responder é o provider. Este ficheiro é o provider verdadeiro, o que toca sons a sério. O resto do jogo nunca o importa: só a `app.py`, que o entrega ao locator no arranque. A decisão está no ADR 0055.

## A ideia, sem código

- **O mixer** é a parte do pygame que toca sons (PyGame 101 p.14). Mistura vários ao mesmo tempo, cada um num **canal**: um canal toca um som de cada vez. Com 16 canais, há 16 sons ao mesmo tempo.
- **A variação de tom:** o mesmo bip repetido vinte vezes cansa. Cada som existe em três tons (o normal, 4 % mais agudo e 4 % mais grave), e cada vez que toca usa o seguinte. A diferença é pequena demais para parecer outro som, mas tira a sensação de máquina.
- **Um canal só para a interface:** se o jogador carregar na seta dez vezes depressa, são dez cliques. Sem canal próprio, ocupavam canais que o golo podia precisar. Com um canal guardado, cada clique novo corta o anterior, e os sons do jogo nunca ficam sem canal por causa do menu.
- **A interface mais baixa:** o som do menu só diz «ouvi a tecla»; o do jogo diz o que aconteceu. Por isso, a interface toca a 0,6 do volume do jogo.

## O código, bloco a bloco

### Importações e constantes

**Problema:** o formato do mixer tem de bater com o das amostras do sintetizador, e os números da mistura têm de ter nome.

```python
from array import array

import pygame

from party.core.services import Audio, Sound
from party.core.synth import Group, SoundShape, synthesize

MIXER_RATE: int = 22_050  # samples per second: plenty for short beeps, and quick to make
MIXER_SIZE: int = -16  # signed 16-bit samples, what synthesize makes
MIXER_BUFFER: int = 512  # samples the mixer fills at a time: blocks of about 23 ms, so a key is heard at least that late
MONO: int = 1  # what the synthesizer makes; MixerAudio copies it to every channel the card gives
PITCHES: tuple[float, ...] = (1.0, 1.04, 0.96)  # each sound in three pitches (±4%), played in turn
GROUP_VOLUME: dict[Group, float] = {Group.UI: 0.6, Group.GAME: 1.0}  # the interface under the game
CHANNELS: int = 16  # sounds at once; the mixer starts with 8
UI_CHANNEL: int = 0  # kept for the interface: the next menu sound cuts the last one, never a game sound
```

- **`MIXER_RATE`**: 22 050 amostras por segundo, metade da qualidade de CD. Chega para tons até ~11 kHz, e os nossos sons ficam abaixo de 1,1 kHz. Metade das amostras é metade do tempo a fazê-las no arranque.
- **`MIXER_SIZE = -16`**: amostras de 16 bits com sinal (o `-`), o que o `synthesize` faz.
- **`MIXER_BUFFER`**: o mixer manda o som para a placa aos blocos de 512 amostras. Um bloco a 22 050 por segundo são 23 ms de som, e o som de uma tecla sai pelo menos esse tempo depois. Ao bloco somam-se o buffer da placa e do sistema operativo, que não medimos, e até um frame entre a tecla e o `pygame.event.get()`. Um bloco maior atrasava mais; um menor gasta mais processador e pode falhar e estalar.
- **`MONO`**: o sintetizador faz uma lista só de amostras, e é isso que se pede ao mixer. A placa pode dar estéreo, e o `MixerAudio` copia cada amostra para os dois lados.
- **`PITCHES`**: os três tons de cada som. ±4 % é menos de um meio-tom (6 %): o mesmo som, um pouco diferente.
- **`CHANNELS`**: o mixer começa com 8 canais; pedimos 16, e um fica guardado. Com os sons do M4 (ressaltos, gotas, bolas a bater), 8 podiam faltar.

### `ask_for_mixer`: pedir o formato antes de abrir

**Problema:** o `pygame.init()` abre o mixer com o formato por defeito. Para o abrir com o nosso, é preciso pedi-lo antes.

```python
def ask_for_mixer() -> None:
    """Ask for the mixer the synthesizer's samples fit. It must run before pygame.init, which opens
    the mixer; the sound device may still give another format, which MixerAudio checks."""
    pygame.mixer.pre_init(MIXER_RATE, MIXER_SIZE, MONO, MIXER_BUFFER)
```

- O `pre_init` não abre nada: guarda o formato que o `pygame.init()` vai pedir. Pede-se `MONO`, um só canal, porque as amostras são mono.
- **Pedir não é ter.** A placa de som pode dar outra taxa ou estéreo. O `MixerAudio` lê o que veio e adapta-se; só recusa um formato que não seja de 16 bits.

### `MixerAudio.__init__`: fazer os sons no arranque

**Problema:** fazer amostras custa tempo; fazê-las quando o som toca atrasava o frame. E um PC sem placa de som não pode rebentar o jogo.

```python
class MixerAudio(Audio):
    """The real provider of the audio service (Service Locator, P4 pp.36-37): the game asks for
    `play(sound)` and never learns that this class exists. Every sound is made at start, in each
    of PITCHES, so `play` only starts one: a repeated sound changes pitch each time, which tires
    less than the same beep. The interface plays on its own channel, so scrolling a menu fast
    never takes a channel from the game."""

    __slots__ = ("_variants", "_turns", "_groups", "_ui")

    def __init__(self, shapes: dict[Sound, SoundShape]) -> None:
        """Needs the mixer open (pygame.init, after ask_for_mixer). Raises pygame.error when it is
        not, or when the device gave a format other than 16-bit, so the caller can stay silent."""
        mixer = pygame.mixer.get_init()
        if mixer is None:
            raise pygame.error("the mixer is not open")
        rate, size, channels = mixer
        if size != MIXER_SIZE:
            raise pygame.error(f"the mixer gave {size}-bit samples, not {MIXER_SIZE}")
```

- **É um provider** (P4 p.36): herda de `Audio` e cumpre o `play`. Quem toca sons só conhece o `Audio`.
- **Recebe as receitas**, não as vai buscar. Os testes podiam dar-lhe outras; o jogo dá-lhe o `SOUND_SHAPES` do [`synth.py`](synth.md).
- O `get_init()` diz o formato que o mixer abriu, ou `None` se não abriu. Sem mixer, ou sem 16 bits, levanta `pygame.error`: o `start_audio` da `app.py` apanha-o e o jogo fica com o serviço nulo, em silêncio ([`app.md`](../app.md)).
- Usa-se a **taxa que veio** (`rate`), não a pedida: se a placa deu 44 100, as amostras fazem-se a 44 100, e o tom sai certo.

**Problema:** os sons têm de ficar todos feitos no arranque, nas três versões de tom e com o volume do seu grupo, e a interface precisa de um canal só para ela.

```python
        self._variants: dict[Sound, tuple[pygame.mixer.Sound, ...]] = {}
        self._groups: dict[Sound, Group] = {}
        for sound, shape in shapes.items():
            self._variants[sound] = tuple(
                _mixer_sound(synthesize(shape, rate, pitch), channels, GROUP_VOLUME[shape.group])
                for pitch in PITCHES
            )
            self._groups[sound] = shape.group
        self._turns: dict[Sound, int] = dict.fromkeys(shapes, 0)
        pygame.mixer.set_num_channels(CHANNELS)
        pygame.mixer.set_reserved(UI_CHANNEL + 1)  # reserves channels 0 to UI_CHANNEL: they only play when asked for by number
        self._ui: pygame.mixer.Channel = pygame.mixer.Channel(UI_CHANNEL)
```

- **`_variants`**: para cada som, um tuplo com as três versões já prontas para o mixer. Fazem-se todas aqui, uma vez.
- **`_groups`**: o grupo de cada som, para o `play` saber se vai para o canal da interface.
- **`_turns`**: a vez de cada som, a começar em 0. Cada som tem a sua: o clique do menu não mexe na vez do golo.
- **`set_reserved(UI_CHANNEL + 1)`**: guarda os canais de 0 a `UI_CHANNEL`, ou seja, só o canal 0. Um `Sound.play()` procura um canal livre e nunca escolhe um guardado; o canal 0 só toca quando se lhe pede pelo número.
- **`self._ui`**: o canal 0, guardado num atributo para não se criar um objeto `Channel` a cada clique.

### `play`: começar um som

**Problema:** o `play` corre a meio de um frame. Tem de começar o som e voltar logo, sem fazer amostras nem criar objetos.

```python
    def play(self, sound: Sound) -> None:
        turn = self._turns[sound]
        self._turns[sound] = (turn + 1) % len(PITCHES)
        variant = self._variants[sound][turn]
        if self._groups[sound] is Group.UI:
            self._ui.play(variant)
        else:
            variant.play()
```

- **A vez roda:** 0, 1, 2, 0, 1, 2… O `%` (resto da divisão) faz voltar a 0 depois do último.
- **Interface:** `self._ui.play(variant)` toca no canal 0. Se o canal já estava a tocar um clique, este corta-o: o menu nunca acumula sons.
- **Jogo:** `variant.play()` procura um canal livre entre os 15 que sobram. Se todos estiverem ocupados, o som novo não toca (é o que o pygame faz). Com sons de menos de um segundo, 15 ao mesmo tempo não acontece no nosso jogo.
- **O custo:** três consultas a dicionários e uma chamada ao mixer. O mixer toca noutra thread do SDL, por isso o `play` volta logo.

### `_mixer_sound`: das amostras ao som do pygame

**Problema:** o sintetizador faz amostras mono; a placa pode ter aberto em estéreo. E o volume do grupo tem de ficar em cada som.

```python
def _mixer_sound(samples: array[int], channels: int, volume: float) -> pygame.mixer.Sound:
    """A pygame sound from mono samples, each one repeated on every channel the mixer has."""
    if channels > 1:
        samples = array("h", (sample for sample in samples for _ in range(channels)))
    made = pygame.mixer.Sound(buffer=samples.tobytes())
    made.set_volume(volume)
    return made
```

- **Estéreo:** o mixer espera as amostras **intercaladas**: esquerda, direita, esquerda, direita. Repetir cada amostra uma vez por canal põe o mesmo som nos dois lados.
- **`pygame.mixer.Sound(buffer=…)`**: um som do pygame a partir de bytes, em vez de um ficheiro. É a mesma classe da PyGame 101 p.14, que lá se cria com `Sound("ficheiro.wav")`.
- **`set_volume`**: o volume do grupo, de 0 a 1, guardado no som. O SDL_mixer guarda-o como um inteiro de 0 a 128, por isso 0,6 fica 76/128 (0,594).

## Números

Fazer o `MixerAudio` com os 24 sons de hoje leva 74,3 ms no arranque numa placa mono e 105,3 ms numa estéreo, a mais rápida de 5 repetições; com os 5 sons da #41 eram 21 e 30 ms. O sintetizador sozinho são 71,2 ms; em estéreo, a cópia para os dois lados pesa cerca de 31 ms, quase um terço do total. As amostras ocupam 544 KiB em mono e 1087 KiB em estéreo ([`measure_sounds.md`](../../tools/measure_sounds.md)). O `play` não se mediu à parte: não faz contas, e corre só quando há uma tecla ou um golo.

## Matéria usada

| Tópico | Slides | No código |
|---|---|---|
| Service Locator: o provider concreto por trás da interface | P4 pp.36–37 | `MixerAudio(Audio)`, dado ao locator pela `app.py` |
| Som no PyGame: `mixer.init`, `mixer.Sound`, `play` | PyGame 101 p.14 | `ask_for_mixer`, `_mixer_sound`, `play` |
| Representação de artefactos multimédia: som | ficha da UC | formato do mixer (taxa, 16 bits, canais intercalados) |

Fora dos slides: os canais do mixer (`set_num_channels`, `set_reserved`, `Channel`), o `pre_init`, o `Sound(buffer=…)` e a variação de tom para a repetição cansar menos.

## O que dizer na defesa

- "O `MixerAudio` é o provider verdadeiro do Service Locator. Faz as amostras de todos os sons no arranque, em três tons cada, e o `play` só começa uma, por isso nunca atrasa o frame."
- "Os sons da interface têm um canal guardado e tocam a 0,6 do jogo: carregar na seta depressa nunca tira um canal ao golo."
- "Se o PC não tiver mixer, o construtor levanta `pygame.error`, o arranque apanha-o, e o jogo fica com o serviço nulo, em silêncio, em vez de rebentar."

## Perguntas que o docente pode fazer

1. **Porque três tons de cada som?** Porque o mesmo som repetido cansa e soa a máquina. Com ±4 %, continua a ser o mesmo som, mas nunca igual duas vezes seguidas. Fazem-se no arranque para o `play` não fazer contas.
2. **Porque um canal só para a interface?** Porque os cliques do menu podem vir muito depressa. No canal guardado, cada um corta o anterior; os sons do jogo têm os outros 15 só para eles.
3. **O que acontece num PC sem som?** O `get_init()` dá `None`, o construtor levanta `pygame.error`, e o `start_audio` devolve `None`: o locator fica com o `NullAudio`. Um teste prova os dois casos ([`test_app.md`](../../tests/test_app.md)).
4. **E se a placa abrir em estéreo ou a 44 100?** O construtor lê o formato que veio: faz as amostras à taxa da placa e repete cada uma por canal. Só um formato que não seja de 16 bits é recusado, porque as amostras são de 16 bits.
5. **Porque é que o `play` não espera pelo fim do som?** Porque o mixer toca noutra thread do SDL. O `play` começa o som e volta; o frame continua.
6. **O volume não devia ser um argumento do `play`?** Não: o volume é do som, não de quem o pede. Está no JSON (o volume de cada som) e aqui (o do grupo). Assim, o contrato do Service Locator fica com uma operação só.
