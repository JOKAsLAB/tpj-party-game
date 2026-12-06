# `party/core/mixer_audio.py`

**Em resumo:** é quem toca os sons a sério. No arranque, lê do disco um ficheiro WAV por som e entrega-os ao mixer do pygame. Durante o jogo, quando alguém pede um som, só o começa: o som já está na memória.

O jogo não cria o seu áudio: pede-o a um balcão, o `services`, e toca o que de lá vier. Este padrão chama-se Service Locator (P4 pp.36–37; [`services.md`](services.md)); o balcão é o locator, e quem lá fica a responder é o provider. Este ficheiro é o provider verdadeiro, o que toca sons a sério. O resto do jogo nunca o importa: só a `app.py`, que o entrega ao locator no arranque. As decisões estão nos ADR 0055 (o som) e 0062 (os ficheiros feitos fora do jogo).

## A ideia, sem código

- **O mixer** é a parte do pygame que toca sons (PyGame 101 p.14). Mistura vários ao mesmo tempo, cada um num **canal**: um canal toca um som de cada vez. Com 16 canais, há 16 sons ao mesmo tempo.
- **Os ficheiros:** cada som é um WAV em `party/assets/sounds/`, com o nome do som em minúsculas (`goal.wav`, `menu_move.wav`). Quem os faz é um script fora do jogo, o `tools/make_sounds.py`, como o `tools/make_images.py` faz os PNG. O jogo só os lê e toca, que é o tópico da matéria (PyGame 101 p.14).
- **Um canal só para a interface:** se o jogador carregar na seta dez vezes depressa, são dez cliques. Sem canal próprio, ocupavam canais que o golo podia precisar. Com um canal guardado, cada clique novo corta o anterior, e os sons do jogo nunca ficam sem canal por causa do menu.
- **A interface mais baixa:** o som do menu só diz «ouvi a tecla»; o do jogo diz o que aconteceu. Por isso, a interface toca a 0,6 do volume do jogo.

## O código, bloco a bloco

### Importações e constantes

**Problema:** o jogo tem de saber onde estão os ficheiros e como se chama cada um, o formato do mixer tem de bater com o dos ficheiros, e os números da mistura têm de ter nome.

```python
"""The real audio service: the game's sounds, loaded from WAV files once when the game starts and
played by pygame's mixer (sound, PyGame 101 p.14 and ficha; ADR 0055 and 0062). The files are made
outside the game, by `python -m tools.make_sounds`."""

from pathlib import Path

import pygame

from party.core.services import Audio, Sound

SOUNDS_DIR: Path = Path(__file__).resolve().parent.parent / "assets" / "sounds"
MIXER_RATE: int = 22_050  # samples per second, in the files and in the mixer asked for: plenty for short beeps
MIXER_SIZE: int = -16  # signed 16-bit samples, as the files hold them
MIXER_BUFFER: int = 512  # samples the mixer fills at a time: blocks of about 23 ms, so a key is heard at least that late
MONO: int = 1  # the files' channels
UI_SOUNDS: frozenset[Sound] = frozenset({Sound.MENU_MOVE, Sound.MENU_CONFIRM, Sound.MENU_BACK, Sound.CODE_ACCEPTED})
UI_VOLUME: float = 0.6  # the interface under the game, which plays at full volume
CHANNELS: int = 16  # sounds at once; the mixer starts with 8
UI_CHANNEL: int = 0  # kept for the interface: the next menu sound cuts the last one, never a game sound


def sound_file(sound: Sound) -> str:
    """The name of `sound`'s file in SOUNDS_DIR."""
    return f"{sound.name.lower()}.wav"
```

- **`SOUNDS_DIR`** é a pasta dos sons, encontrada a partir deste ficheiro, como o `IMAGES_DIR` das imagens: `__file__` é o caminho do `mixer_audio.py`, o `resolve()` torna-o absoluto, e dois `parent` sobem de `core/` para `party/` ([`images.md`](images.md), [bases: Módulos e imports](../../../bases.md#módulos-e-imports)). Assim o jogo encontra os sons de onde quer que se corra.
- **`sound_file`** dá o nome do ficheiro de cada som: o nome do `Sound` em minúsculas, mais `.wav` (`Sound.GOAL` → `goal.wav`). O script que faz os sons usa a mesma função, por isso o nome só está escrito num sítio. Um som novo no `Sound` sem ficheiro dá erro no arranque, e o jogo fica calado com um aviso ([`app.md`](../app.md), `start_audio`).
- **`MIXER_RATE`**: 22 050 amostras por segundo, metade da qualidade de CD. Chega para tons até ~11 kHz, e os nossos sons ficam abaixo de 1,1 kHz. Os ficheiros estão gravados a esta taxa.
- **`MIXER_SIZE = -16`**: amostras de 16 bits com sinal (o `-`), como as dos ficheiros.
- **`MIXER_BUFFER`**: o mixer manda o som para a placa aos blocos de 512 amostras. Um bloco a 22 050 por segundo são 23 ms de som, e o som de uma tecla sai pelo menos esse tempo depois. Ao bloco somam-se o buffer da placa e do sistema operativo, que não medimos, e até um frame entre a tecla e o `pygame.event.get()`. Um bloco maior atrasava mais; um menor gasta mais processador e pode falhar e estalar.
- **`MONO`**: os ficheiros têm um canal só. A placa pode dar estéreo, e o pygame converte cada som para o formato dela quando o lê.
- **`UI_SOUNDS` e `UI_VOLUME`**: os quatro sons da interface, que tocam a 0,6 do volume dos sons do jogo, e no canal guardado. Um `frozenset` é um conjunto que não se muda, e perguntar se um som está lá (`in`) é imediato.
- **`CHANNELS`**: o mixer começa com 8 canais; pedimos 16, e um fica guardado.

### `ask_for_mixer`: pedir o formato antes de abrir

**Problema:** o `pygame.init()` abre o mixer com o formato por defeito. Para o abrir com o nosso, é preciso pedi-lo antes.

```python
def ask_for_mixer() -> None:
    """Ask for the mixer the files are written in, so loading them converts nothing. It must run
    before pygame.init, which opens the mixer; a sound device that gives another format gets each
    file converted to it as it loads."""
    pygame.mixer.pre_init(MIXER_RATE, MIXER_SIZE, MONO, MIXER_BUFFER)
```

- O `pre_init` não abre nada: guarda o formato que o `pygame.init()` vai pedir. Pede-se o formato dos ficheiros, `MONO` incluído, para o pygame os ler sem converter nada.
- **Pedir não é ter.** A placa de som pode dar outra taxa ou estéreo. Nesse caso, o `pygame.mixer.Sound` converte cada ficheiro para o formato dela quando o lê, uma vez, no arranque. É a mesma ideia do `convert` das imagens: converter uma vez, para tocar sem conversões (PyGame 101 p.7).

### `MixerAudio.__init__`: ler os sons no arranque

**Problema:** ler um ficheiro custa tempo; lê-lo quando o som toca atrasava o frame. E um PC sem placa de som, ou com um ficheiro em falta, não pode rebentar o jogo.

```python
class MixerAudio(Audio):
    """The real provider of the audio service (Service Locator, P4 pp.36-37): the game asks for
    `play(sound)` and never learns that this class exists. Every file is loaded at start, so `play`
    only starts a sound. The interface plays on its own channel, so scrolling a menu fast never
    takes a channel from the game."""

    __slots__ = ("_sounds", "_ui")

    def __init__(self, directory: Path = SOUNDS_DIR) -> None:
        """Needs the mixer open (pygame.init, after ask_for_mixer). Raises pygame.error when it is
        not or a file is broken, and FileNotFoundError when one is missing, so the caller can stay
        silent."""
        if pygame.mixer.get_init() is None:
            raise pygame.error("the mixer is not open")
        self._sounds: dict[Sound, pygame.mixer.Sound] = {
            sound: pygame.mixer.Sound(directory / sound_file(sound)) for sound in Sound
        }
        for sound in UI_SOUNDS:
            self._sounds[sound].set_volume(UI_VOLUME)
        pygame.mixer.set_num_channels(CHANNELS)
        pygame.mixer.set_reserved(UI_CHANNEL + 1)  # reserves channels 0 to UI_CHANNEL: they only play when asked for by number
        self._ui: pygame.mixer.Channel = pygame.mixer.Channel(UI_CHANNEL)
```

- **É um provider** (P4 p.36): herda de `Audio` e cumpre o `play`. Quem toca sons só conhece o `Audio`.
- **Recebe a pasta**, com a do jogo por defeito. Os testes dão-lhe uma cópia com um ficheiro a menos, para provar que o jogo fica calado com um aviso.
- O `get_init()` diz o formato que o mixer abriu, ou `None` se não abriu. Sem mixer, levanta `pygame.error`.
- **Um som por ficheiro, todos no arranque.** O `pygame.mixer.Sound(caminho)` lê o WAV para a memória, já no formato do mixer (PyGame 101 p.14, onde o slide faz o mesmo com `Sound("ficheiro.wav")`). A compreensão de dicionário percorre o `Sound` inteiro, um ficheiro por nome ([bases: Funções](../../../bases.md#funções)). Um ficheiro que falte dá `FileNotFoundError`; um estragado, `pygame.error`. O `start_audio` da `app.py` apanha os dois, escreve um aviso e deixa o serviço nulo ([`app.md`](../app.md)).
- **O volume da interface** guarda-se em cada som da interface (`set_volume`), uma vez. O SDL_mixer guarda-o como um inteiro de 0 a 128, por isso 0,6 fica 76/128 (0,594).
- **`set_reserved(UI_CHANNEL + 1)`**: guarda os canais de 0 a `UI_CHANNEL`, ou seja, só o canal 0. Um `Sound.play()` procura um canal livre e nunca escolhe um guardado; o canal 0 só toca quando se lhe pede pelo número.
- **`self._ui`**: o canal 0, guardado num atributo para não se criar um objeto `Channel` a cada clique.

### `play`: começar um som

**Problema:** o `play` corre a meio de um frame. Tem de começar o som e voltar logo, sem ler ficheiros nem criar objetos.

```python
    def play(self, sound: Sound) -> None:
        if sound in UI_SOUNDS:
            self._ui.play(self._sounds[sound])
        else:
            self._sounds[sound].play()
```

- **Interface:** `self._ui.play(...)` toca no canal 0. Se o canal já estava a tocar um clique, este corta-o: o menu nunca acumula sons.
- **Jogo:** `self._sounds[sound].play()` procura um canal livre entre os 15 que sobram. Se todos estiverem ocupados, o som novo não toca (é o que o pygame faz). Com sons de menos de um segundo, 15 ao mesmo tempo não acontece no nosso jogo.
- **O custo:** uma pergunta a um conjunto, uma consulta a um dicionário e uma chamada ao mixer. O mixer toca noutra thread do SDL, por isso o `play` volta logo.

## Números

Ler os doze WAV no arranque leva 0,5 ms numa placa mono e 0,4 ms numa estéreo; quando o jogo sintetizava os sons, levava 44,2 e 62,5 ms. Na memória, os sons ocupam 114 KiB em mono e 227 KiB em estéreo, contra 341 e 681 KiB sintetizados (medido para o PR #161). O `play` não se mediu à parte: não faz contas, e corre só quando há uma tecla, um toque do disco ou um golo.

## Matéria usada

| Tópico | Slides | No código |
|---|---|---|
| Service Locator: o provider concreto por trás da interface | P4 pp.36–37 | `MixerAudio(Audio)`, dado ao locator pela `app.py` |
| Som no PyGame: `mixer.init`, `mixer.Sound`, `play` | PyGame 101 p.14 | `ask_for_mixer`, `pygame.mixer.Sound(ficheiro)`, `play` |
| Representação de artefactos multimédia: som | ficha da UC | ficheiros WAV de 16 bits, mono, a 22 050 amostras por segundo, e o formato do mixer pedido igual |

Fora dos slides: os canais do mixer (`set_num_channels`, `set_reserved`, `Channel`) e o `pre_init`.

## O que dizer na defesa

- "O `MixerAudio` é o provider verdadeiro do Service Locator. Lê um WAV por som no arranque, como na PyGame 101 p.14, e o `play` só começa um som já carregado, por isso nunca atrasa o frame."
- "Os ficheiros fá-los um script fora do jogo, como as imagens. O jogo só carrega e toca, que é o tópico da matéria; sintetizar o som não é."
- "Os sons da interface têm um canal guardado e tocam a 0,6 do jogo: carregar na seta depressa nunca tira um canal ao golo. Sem mixer, ou com um ficheiro em falta, o arranque apanha o erro e o jogo fica com o serviço nulo, em silêncio."

## Perguntas que o docente pode fazer

1. **Porque é que o som vem de ficheiros, e não é feito pelo jogo?** O jogo sintetizava os sons no arranque, até à Simplificação. A síntese não é matéria; o tópico é carregar e tocar sons (PyGame 101 p.14). Por isso o sintetizador passou para um script fora do jogo, o `tools/make_sounds.py`, que grava os WAV, como o `tools/make_images.py` grava os PNG (#154, ADR 0062). O arranque passou de cerca de 45 ms para menos de 1 ms.
2. **O mesmo som repetido não cansa? Porque não varia o tom?** O pygame não muda o tom de um som ao tocá-lo. Quando o jogo sintetizava, fazia cada som em três tons (±4 %) e tocava-os à vez. Com ficheiros, isso eram três WAV por som, e ficou de lado: mais ficheiros e mais código para um efeito pequeno, que não é matéria.
3. **Porque um canal só para a interface?** Porque os cliques do menu podem vir muito depressa. No canal guardado, cada um corta o anterior; os sons do jogo têm os outros 15 só para eles.
4. **O que acontece num PC sem som, ou com um WAV em falta?** Sem mixer, o `get_init()` dá `None` e o construtor levanta `pygame.error`. Com um WAV em falta, o `pygame.mixer.Sound` levanta `FileNotFoundError`. Nos dois casos, o `start_audio` devolve `None` e o locator fica com o `NullAudio`; no segundo, avisa no terminal com o comando que refaz os sons.
5. **E se a placa abrir em estéreo ou a 44 100?** O `pygame.mixer.Sound` converte cada ficheiro para o formato que o mixer abriu, quando o lê, uma vez. O `play` toca-o já convertido.
6. **Porque é que o `play` não espera pelo fim do som?** Porque o mixer toca noutra thread do SDL. O `play` começa o som e volta; o frame continua.
7. **O volume não devia ser um argumento do `play`?** Não: o volume é do som, não de quem o pede. Está aqui, no provider (`UI_VOLUME` para a interface, o volume cheio para o resto). Assim, o contrato do Service Locator fica com uma operação só.
