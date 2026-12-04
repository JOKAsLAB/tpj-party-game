# `party/core/synth.py`

**Em resumo:** os sons do jogo não vêm de ficheiros: este ficheiro fá-los com contas, como os desenhos são feitos com formas. Cada som é uma receita de meia dúzia de números (que onda, que tom, quanto tempo, que volume), escrita no `sounds.json`. Quando o jogo arranca, as receitas viram som.

A decisão está no ADR 0055. Quem toca os sons é o [`mixer_audio.py`](mixer_audio.md); este ficheiro só faz as amostras e não sabe que o pygame existe.

## A ideia, sem código

- **Um som é ar a vibrar.** No computador, guarda-se como uma lista de números, as **amostras**: a posição da coluna a cada instante. Com 22 050 amostras por segundo (a **taxa de amostragem**), um som de 0,1 s tem 2 205 números.
- **O tom é a rapidez da vibração**, em hertz (Hz): 440 Hz são 440 vaivéns por segundo, o lá da afinação. Mais Hz, mais agudo.
- **A onda é a forma de cada vaivém.** A **quadrada** salta entre cima e baixo e soa a consola de 8 bits. A **serra** sobe devagar e cai de repente, e soa mais áspera. O **seno** é a forma suave, como um assobio. O **ruído** são valores ao calhas, e soa a chiado (uma explosão, um tiro).
- **O envelope é o volume ao longo do som**: sobe do silêncio (**ataque**), fica no máximo (**sustentação**) e volta ao silêncio (**decaimento**). Um som que começasse logo no máximo dava um estalo.
- **O deslize** é o tom a mudar do princípio ao fim. A subir soa a «sim»; a descer, a «não».
- É o que fazia o **sfxr**, um gerador de efeitos dos anos 2000 que as issues do M4 citam: uma onda, um envelope e um deslize. Aqui é a mesma ideia, nossa, em menos de 150 linhas.

## O código, bloco a bloco

### Importações e constantes

**Problema:** os números que valem para todos os sons (a escala das amostras, o volume máximo, a semente do ruído) têm de ter nome e um sítio só.

```python
import json
import math
import random
from array import array
from dataclasses import dataclass
from enum import Enum
from pathlib import Path
from typing import Any

from party.core.data import field
from party.core.services import Sound

SOUNDS_FILE: Path = Path(__file__).with_name("sounds.json")
SAMPLE_MAX: int = 32_767  # the loudest 16-bit sample
PEAK: float = 0.5  # every sound peaks at this share of SAMPLE_MAX (-6 dBFS): two at once reach the top, at most one step over
NOISE_SEED: int = 7  # the noise is the same on every run: a sound never changes between two games
SAMPLE_BYTES: int = 2  # one 16-bit sample
```

- Não há `import pygame`. As regras do projeto põem o pygame só no desenho, no input e no som tocado. Fazer amostras é contas, por isso testa-se sem placa de som.
- `SOUNDS_FILE`: o JSON fica ao lado deste ficheiro. O `Path(__file__)` é o caminho deste `.py`, e o `with_name` troca-lhe o nome. Assim funciona seja qual for a pasta de onde se corre o jogo.
- **`SAMPLE_MAX`**: cada amostra é um inteiro de 16 bits com sinal, de −32 768 a 32 767. É o formato dos CD e o que o mixer do pygame pede (`MIXER_SIZE = -16`, o `-` quer dizer «com sinal»).
- **`PEAK = 0.5`**: nenhum som passa de metade da escala. Em decibéis, metade é −6 dBFS (dB abaixo da escala cheia). Quando dois sons tocam ao mesmo tempo, o mixer soma-os; dois no máximo passavam a escala e cortavam-se, o que se ouve como um estalo áspero (*clipping*). Com metade cada um, dois juntos chegam ao topo: no pior caso passam-no por um passo em 32 767, porque o `round` leva o pico a 16 384, e esse corte não se ouve. Três sons no pico, ao mesmo tempo, já cortam.
- **`NOISE_SEED`**: o ruído vem de um gerador de números ao calhas com semente fixa. A mesma semente dá sempre a mesma sequência, por isso um som de ruído soa igual em todos os jogos, e os testes podem compará-lo.

### `Wave` e `Group`: as escolhas fechadas

**Problema:** a onda e o grupo de cada som vêm do JSON como texto. Um texto com uma gralha («sqaure») tinha de dar erro ao carregar, não um som errado a meio do jogo.

```python
class Wave(Enum):
    """The shape of one cycle: square and saw buzz (the 8-bit sound), sine is soft, noise hisses."""

    SQUARE = "square"
    SAW = "saw"
    SINE = "sine"
    NOISE = "noise"


class Group(Enum):
    """Where a sound sits in the mix: the interface's under the game's."""

    UI = "ui"
    GAME = "game"
```

- São enumerações com valor em texto ([bases: Enum, IntEnum e IntFlag](../../../bases.md#enum-intenum-e-intflag)). `Wave("square")` dá `Wave.SQUARE`; `Wave("sqaure")` dá `ValueError`. A validação do texto do JSON sai de graça.
- **`Group`** diz em que grupo da mistura o som fica. A interface toca mais baixo do que o jogo (0,6 contra 1,0, no `mixer_audio.py`), porque o som do menu só confirma uma tecla e o do jogo diz o que aconteceu.

### `SoundShape`: um som como números

**Problema:** cada som novo não pode pedir código novo. São 24 sons hoje: uma função por som era repetir o mesmo código com números diferentes.

```python
@dataclass(frozen=True, slots=True)
class SoundShape:
    """Type Object (P4 pp.30-31): one sound as numbers, which the synthesizer turns into samples.
    Adding a sound is a few lines of JSON and a name in `Sound`, not new code."""

    wave: Wave
    start_hz: float  # the pitch at the start; it slides in a straight line to end_hz
    end_hz: float
    attack: float  # seconds rising from silence to full volume
    sustain: float  # seconds at full volume
    decay: float  # seconds falling back to silence
    volume: float  # share of PEAK, from 0 to 1
    group: Group

    @property
    def seconds(self) -> float:
        return self.attack + self.sustain + self.decay
```

- **Type Object (P4 pp.30–31):** em vez de uma classe por tipo, uma classe cujas instâncias são os tipos. Aqui, cada `SoundShape` é um tipo de som. O golo e o fim da partida são dois objetos da mesma classe, com números diferentes, e o sintetizador é um só. A matéria está em [`p04_padroes.md`](../../../p04_padroes.md#type-object-pp3031).
- A diferença para os obstáculos do hóquei (o outro Type Object do projeto): lá, cada obstáculo é um objeto que aponta para o seu tipo. Aqui, o «objeto com tipo» é cada vez que o som toca, e quem guarda essa ligação é o `MixerAudio`, um dicionário do nome do som para as amostras feitas a partir da receita.
- **`@dataclass(frozen=True, slots=True)`** ([bases: Dataclasses](../../../bases.md#dataclasses)): o Python escreve o `__init__` e a comparação. O `frozen` impede mudar um campo depois de criado: uma receita lida do ficheiro não muda a meio do jogo.
- **`seconds`** é uma propriedade ([bases: Da classe e não do objeto](../../../bases.md#da-classe-e-não-do-objeto-classvar-classmethod-property-self)): lê-se como um campo (`shape.seconds`), mas é calculada. Não se guarda, porque é a soma dos três tempos e não pode ficar diferente deles.

### `load_shapes` e `_shape`: ler e validar o JSON

**Problema:** um erro no ficheiro (um nome que o `Sound` não tem, um som esquecido, um volume negativo) tem de rebentar ao arrancar, com uma mensagem que diz qual, e não ficar como um silêncio que ninguém nota.

```python
def load_shapes(text: str) -> dict[Sound, SoundShape]:
    """Read every sound's shape from JSON text. A mistake in the file (a name `Sound` does not
    have, a `Sound` with no shape, a wave or group that does not exist, a time below zero, a pitch
    or volume out of range, JSON's Infinity or NaN) raises ValueError while loading, not a silence
    in the middle of a match."""
    table = json.loads(text)
    if not isinstance(table, dict):
        raise ValueError("the sounds file must be a table of sounds by name")
    shapes: dict[Sound, SoundShape] = {}
    for name, fields in table.items():
        if name not in Sound.__members__:
            raise ValueError(f"unknown sound {name!r}")
        shapes[Sound[name]] = _shape(name, fields)
    missing = [sound.name for sound in Sound if sound not in shapes]
    if missing:
        raise ValueError(f"no shape for {', '.join(missing)}")
    return shapes
```

- Recebe o **texto**, não o caminho. Assim os testes passam um JSON escrito na hora, sem ficheiros temporários.
- **O ficheiro tem de ser uma tabela** (um objeto JSON, que o Python lê como dicionário). Uma lista daria um `AttributeError` no `.items()`, um erro que não diz o que está mal; o `isinstance` troca-o por um `ValueError` que diz.
- `Sound.__members__` é o dicionário dos nomes da enumeração. `Sound["GOAL"]` dá `Sound.GOAL`.
- **As duas direções:** um nome no JSON que o `Sound` não tem é uma gralha; um `Sound` sem receita no JSON ia tocar nada. Os dois dão `ValueError`. É a mesma regra dos obstáculos do hóquei: validar ao carregar (ADR 0017).

**Problema:** cada receita lida do JSON tem de virar números a sério e de ser verificada, para um tom de 0 Hz, um tempo negativo ou um `NaN` não chegarem a tocar.

```python
def _shape(name: str, fields: dict[str, Any]) -> SoundShape:
    wave, group = Wave(field(fields, "wave")), Group(field(fields, "group"))
    start_hz, end_hz = float(field(fields, "start_hz")), float(field(fields, "end_hz"))
    attack, sustain, decay = (float(field(fields, key)) for key in ("attack", "sustain", "decay"))
    volume = float(field(fields, "volume"))
    if not all(math.isfinite(number) for number in (start_hz, end_hz, attack, sustain, decay, volume)):
        raise ValueError(f"{name}: every number must be finite")
    if start_hz <= 0 or end_hz <= 0:
        raise ValueError(f"{name}: the pitch must be above 0 Hz, got {start_hz} and {end_hz}")
    if min(attack, sustain, decay) < 0 or attack + sustain + decay <= 0:
        raise ValueError(f"{name}: the times must be 0 or more, and not all 0")
    if not 0 < volume <= 1:
        raise ValueError(f"{name}: volume must be in (0, 1], got {volume}")
    return SoundShape(wave, start_hz, end_hz, attack, sustain, decay, volume, group)
```

- O `field` vem do [`data.py`](data.md): lê uma chave e dá `ValueError` com o nome dela se faltar, em vez do `KeyError` do dicionário.
- O `_` no início do nome diz que a função é só deste módulo.
- **Números finitos:** o módulo `json` do Python aceita `Infinity` e `NaN` («não é um número»), que o JSON normal não tem. Um tempo infinito passava as outras regras e só rebentava ao fazer as amostras; um `NaN` dá falso em todas as comparações. O `math.isfinite` recusa os dois logo ao carregar.
- **Os limites:** um tom de 0 Hz não vibra. Um tempo negativo não existe. Um som com os três tempos a 0 não dura nada. O volume vai de pouco mais de 0 a 1, porque 1 já é o `PEAK`.

### `synthesize`: as contas que fazem o som

**Problema:** passar da receita às amostras, com o tom a deslizar sem estalos e o volume a seguir o envelope.

```python
def synthesize(shape: SoundShape, rate: int, pitch: float = 1.0) -> array[int]:
    """The samples of `shape`, 16-bit and mono, `rate` per second, with every frequency times
    `pitch`; the length does not change with it. The phase adds up sample by sample, so the slide
    from start_hz to end_hz is smooth, without a click; the noise holds each random value for one
    cycle, so its pitch also slides."""
    count = max(1, round(shape.seconds * rate))
    samples = array("h", bytes(count * SAMPLE_BYTES))
    noise = random.Random(NOISE_SEED)
    held = noise.uniform(-1.0, 1.0)
    attack_end = shape.attack * rate
    decay_start = (shape.attack + shape.sustain) * rate
    decay_length = shape.decay * rate
    loudest = PEAK * shape.volume * SAMPLE_MAX
    phase = 0.0
```

- **`count`**: quantas amostras. 0,1 s a 22 050 por segundo são 2 205. O `max(1, …)` garante pelo menos uma.
- **`array("h", …)`**: um array da biblioteca padrão, não uma lista. O `"h"` quer dizer inteiros de 16 bits com sinal, cada um em 2 bytes seguidos na memória. Uma lista guardava um objeto Python por amostra, com dezenas de bytes cada; o array guarda 2. E o `tobytes()` dá logo os bytes que o mixer pede. O `bytes(n)` são n zeros: o array começa em silêncio, com o tamanho certo.
- **`random.Random(NOISE_SEED)`**: um gerador só deste som, com a semente fixa. Não mexe no gerador global do Python, que sorteia a semente das arenas da Pinta (`app.py` e `lobby.py`).
- **Os limites do envelope em amostras:** `attack_end` é a amostra onde o ataque acaba; `decay_start`, onde o decaimento começa.
- **`loudest`**: a amostra mais alta deste som. Com o `PEAK` de 0,5 e um volume de 0,8, é 0,4 × 32 767 ≈ 13 107.
- **`pitch`**: multiplica todos os tons. Com 1,04, o som fica 4 % mais agudo e dura o mesmo. O `MixerAudio` usa-o para fazer três versões de cada som.

**Problema:** em cada amostra, o tom tem de avançar um bocadinho no seu deslize, sem estalos e sem saltar de onde estava.

```python
    for i in range(count):
        hz = (shape.start_hz + (shape.end_hz - shape.start_hz) * i / count) * pitch
        phase += hz / rate
        if phase >= 1.0:
            phase -= math.floor(phase)
            held = noise.uniform(-1.0, 1.0)
```

- **`hz`**: o tom nesta amostra. Vai em linha reta do `start_hz` ao `end_hz`: a meio do som, está a meio caminho.
- **A fase** é onde estamos no vaivém: 0 no início, 0,5 a meio, 1 no fim, e volta a 0. A cada amostra avança `hz / rate`: a 500 Hz e 8 000 amostras por segundo, avança 1/16, e um vaivém leva 16 amostras.
- **Porque se soma a fase, e não se calcula `hz × tempo`:** com o tom a mudar, `hz × tempo` dá o tom errado. O `hz` de agora multiplica o tempo todo desde o início, como se o som tivesse estado sempre neste tom, e o deslize anda ao dobro da velocidade. Medido: de 200 para 800 Hz em 0,2 s, dá 159 vaivéns em vez de 99, e o `MENU_CONFIRM` acabava perto dos 1320 Hz em vez de 990. Somar a fase aos bocadinhos segue o tom de cada instante. É a acumulação de fase dos sintetizadores, e serve também para um tom que muda aos saltos (um arpejo, por exemplo), em que `hz × tempo` dava mesmo um pulo na onda, um estalo.
- O `phase -= math.floor(phase)` tira a parte inteira: só interessa onde estamos dentro do vaivém.
- **O ruído:** a cada vaivém novo, tira-se um valor ao calhas e segura-se até ao próximo (`held`). Assim, o ruído também tem «tom»: com o `hz` a descer, os valores mudam mais devagar, e o chiado fica mais grave. Os sons da interface não usam o ruído nem o seno; usam-nos os dos minijogos (#42 a #44).

**Problema:** em cada amostra, o volume tem de seguir o envelope (subir, ficar, descer) e multiplicar o valor da onda, sem nunca passar do máximo do som.

```python
        if i < attack_end:
            envelope = i / attack_end
        elif i < decay_start:
            envelope = 1.0
        else:
            envelope = max(0.0, 1.0 - (i - decay_start) / decay_length) if decay_length else 0.0
        samples[i] = round(loudest * envelope * _wave(shape.wave, phase, held))
    return samples
```

- **O envelope**, de 0 a 1: no ataque sobe em linha reta, na sustentação fica em 1, no decaimento desce em linha reta até 0.
- Se o ataque for 0, o `attack_end` é 0 e o primeiro `if` nunca acontece: o som começa logo no máximo.
- O `if decay_length else 0.0` evita dividir por zero num som sem decaimento (nesse caso, o `else` só se alcançaria depois do fim).
- **A amostra** é o volume máximo × o envelope × o valor da onda (de −1 a 1), arredondada a inteiro. Como os três fatores nunca passam de 1 em valor absoluto, nenhuma amostra passa do `loudest`, e um teste confirma-o para cada som do jogo.
- **O custo:** um ciclo em Python puro por amostra. Para os 72 sons de hoje (24 × 3 tons), cerca de 278 000 amostras, 71 ms no arranque ([`measure_sounds.md`](../../tools/measure_sounds.md)). Corre uma vez, antes do primeiro frame, e nunca durante o jogo.

### `_wave`: a forma de cada vaivém

**Problema:** dada a fase, dizer o valor da onda, de −1 a 1.

```python
def _wave(wave: Wave, phase: float, held: float) -> float:
    """The wave's value, from -1 to 1, at `phase` of its cycle (0 to 1)."""
    match wave:
        case Wave.SQUARE:
            return 1.0 if phase < 0.5 else -1.0
        case Wave.SAW:
            return 2.0 * phase - 1.0
        case Wave.SINE:
            return math.sin(2.0 * math.pi * phase)
        case Wave.NOISE:
            return held
```

- O `match` escolhe o ramo pelo valor ([bases: match](../../../bases.md#match-escolher-pelo-valor)).
- **Quadrada:** em cima na primeira metade do vaivém, em baixo na segunda.
- **Serra:** sobe em linha reta de −1 a 1 ao longo do vaivém, e cai de repente quando a fase volta a 0.
- **Seno:** a curva suave. Um vaivém inteiro são 2π radianos.
- **Ruído:** o valor que o `synthesize` segurou.

### `SOUND_SHAPES`: as receitas do jogo

**Problema:** o jogo precisa das receitas carregadas uma vez, e um erro no ficheiro tem de aparecer antes de abrir a janela.

```python
SOUND_SHAPES: dict[Sound, SoundShape] = load_shapes(SOUNDS_FILE.read_text(encoding="utf-8"))
```

- Corre quando o módulo é importado, uma vez ([bases: Módulos e imports](../../../bases.md#módulos-e-imports)). Um erro no `sounds.json` rebenta logo ao importar, também nos testes, que importam este módulo.

## O `sounds.json`

**Problema:** afinar os sons sem tocar no código; cada som é uma linha de números neste ficheiro de dados (Type Object, P4 pp.30–31).

```json
{
  "MENU_MOVE": {"wave": "square", "start_hz": 880, "end_hz": 880, "attack": 0.002, "sustain": 0.015, "decay": 0.025, "volume": 0.35, "group": "ui"},
  "MENU_CONFIRM": {"wave": "square", "start_hz": 660, "end_hz": 990, "attack": 0.002, "sustain": 0.04, "decay": 0.06, "volume": 0.5, "group": "ui"},
  "MENU_BACK": {"wave": "square", "start_hz": 660, "end_hz": 440, "attack": 0.002, "sustain": 0.04, "decay": 0.06, "volume": 0.45, "group": "ui"},
  "CODE_ACCEPTED": {"wave": "sine", "start_hz": 660, "end_hz": 1760, "attack": 0.005, "sustain": 0.1, "decay": 0.25, "volume": 0.55, "group": "ui"},
  "GOAL": {"wave": "saw", "start_hz": 440, "end_hz": 880, "attack": 0.005, "sustain": 0.15, "decay": 0.25, "volume": 0.8, "group": "game"},
  "MATCH_OVER": {"wave": "square", "start_hz": 523, "end_hz": 1047, "attack": 0.01, "sustain": 0.3, "decay": 0.4, "volume": 0.7, "group": "game"},
  "PUCK_HIT_PADDLE": {"wave": "square", "start_hz": 520, "end_hz": 260, "attack": 0.001, "sustain": 0.01, "decay": 0.05, "volume": 0.45, "group": "game"},
  "PUCK_HIT_WALL": {"wave": "noise", "start_hz": 2000, "end_hz": 800, "attack": 0.001, "sustain": 0.005, "decay": 0.04, "volume": 0.4, "group": "game"},
  "POWERUP_TAKEN": {"wave": "saw", "start_hz": 300, "end_hz": 1500, "attack": 0.002, "sustain": 0.06, "decay": 0.14, "volume": 0.55, "group": "game"},
  "PUCK_SERVED": {"wave": "sine", "start_hz": 1320, "end_hz": 1320, "attack": 0.002, "sustain": 0.04, "decay": 0.35, "volume": 0.6, "group": "game"},
  "AI_ATTACK": {"wave": "saw", "start_hz": 110, "end_hz": 220, "attack": 0.01, "sustain": 0.04, "decay": 0.06, "volume": 0.35, "group": "game"},
  "AI_ALARM": {"wave": "saw", "start_hz": 220, "end_hz": 110, "attack": 0.01, "sustain": 0.04, "decay": 0.06, "volume": 0.35, "group": "game"},
  "PAINT_SHOT": {"wave": "square", "start_hz": 330, "end_hz": 660, "attack": 0.001, "sustain": 0.01, "decay": 0.04, "volume": 0.2, "group": "game"},
  "PAINT_SPLAT": {"wave": "noise", "start_hz": 900, "end_hz": 250, "attack": 0.002, "sustain": 0.03, "decay": 0.12, "volume": 0.4, "group": "game"},
  "PAINT_DRIP": {"wave": "noise", "start_hz": 3000, "end_hz": 1800, "attack": 0.001, "sustain": 0.005, "decay": 0.03, "volume": 0.2, "group": "game"},
  "POWERUP_SHOWN": {"wave": "sine", "start_hz": 880, "end_hz": 1760, "attack": 0.005, "sustain": 0.06, "decay": 0.25, "volume": 0.5, "group": "game"},
  "POWERUP_ENDED": {"wave": "saw", "start_hz": 1500, "end_hz": 300, "attack": 0.002, "sustain": 0.06, "decay": 0.14, "volume": 0.5, "group": "game"},
  "CHARGE_FULL": {"wave": "sine", "start_hz": 1760, "end_hz": 1760, "attack": 0.001, "sustain": 0.01, "decay": 0.08, "volume": 0.55, "group": "game"},
  "BALL_THROWN": {"wave": "noise", "start_hz": 400, "end_hz": 1600, "attack": 0.02, "sustain": 0.03, "decay": 0.08, "volume": 0.3, "group": "game"},
  "BALL_LANDED": {"wave": "noise", "start_hz": 500, "end_hz": 150, "attack": 0.001, "sustain": 0.01, "decay": 0.08, "volume": 0.4, "group": "game"},
  "BALLS_CLACK": {"wave": "square", "start_hz": 1800, "end_hz": 1500, "attack": 0.001, "sustain": 0.003, "decay": 0.07, "volume": 0.5, "group": "game"},
  "JACK_HIT": {"wave": "sine", "start_hz": 990, "end_hz": 660, "attack": 0.001, "sustain": 0.005, "decay": 0.06, "volume": 0.65, "group": "game"},
  "BALL_OUT": {"wave": "sine", "start_hz": 660, "end_hz": 165, "attack": 0.005, "sustain": 0.08, "decay": 0.15, "volume": 0.5, "group": "game"},
  "THROW_UNDONE": {"wave": "square", "start_hz": 990, "end_hz": 330, "attack": 0.002, "sustain": 0.02, "decay": 0.1, "volume": 0.45, "group": "game"},
  "ROUND_VOID": {"wave": "square", "start_hz": 330, "end_hz": 165, "attack": 0.01, "sustain": 0.15, "decay": 0.2, "volume": 0.35, "group": "game"}
}
```

- **`MENU_MOVE`**: um clique curto (42 ms) e baixo, sem deslize. Toca a cada seta, por isso é o mais curto e o mais baixo.
- **`MENU_CONFIRM`**: sobe uma quinta (660 → 990 Hz), o «sim».
- **`MENU_BACK`**: desce uma quinta (660 → 440 Hz), o «não»: o mesmo som ao contrário, para se perceber que é o par do outro.
- **`CODE_ACCEPTED`** (#40): um seno que sobe de 660 para 1760 Hz em 0,36 s, a 0,55. Começa onde o `MENU_CONFIRM` começa e sobe muito mais, e o seno soa mais limpo do que a quadrada dos menus: é um «sim» especial, e não se confunde com o Enter. Está no grupo da interface, porque é o menu que responde.
- **`GOAL`**: uma serra que sobe uma oitava (440 → 880 Hz) em 0,4 s, mais áspera e mais alta do que os do menu.
- **`MATCH_OVER`**: o mais longo (0,71 s), uma oitava de dó a dó (523 → 1047 Hz).
- **Os do hóquei (#42).** Cada um tem um timbre seu, para se distinguirem sem olhar. O toque no taco é uma quadrada curta que desce (520 → 260 Hz, 61 ms): uma pancada com tom. O toque na parede é ruído, sem tom, 46 ms: um estalo seco. Os dois tocam cerca de 30 vezes por minuto cada, por isso são curtos e baixos (0,45 e 0,4). O power-up é uma serra que sobe muito (300 → 1500 Hz), o prémio. O serviço é o único seno do hóquei, um «ping» limpo a 1320 Hz que dura 0,39 s, para se ouvir por cima dos toques.
- **Os da IA** são o mesmo som ao contrário, como o `MENU_CONFIRM` e o `MENU_BACK`: uma serra grave que sobe uma oitava (110 → 220 Hz, «vou lá») ou desce (220 → 110 Hz, «volta atrás»). Graves e baixos (0,35), para ficarem atrás dos sons das ações. São as saídas da máquina de Mealy da IA ([`ai.md`](../minigames/hockey/ai.md)).
- **Os da Pinta (#43, ADR 0057).** A Pinta soa muito mais do que o hóquei: numa partida IA contra IA, cerca de 250 disparos, 250 manchas e 250 gotas por minuto, contra uns 60 toques no hóquei. Por isso os três frequentes são curtos e ficam abaixo dos raros. As gotas (`PAINT_DRIP`) são um «plic» de ruído agudo de 36 ms, a 0,2: chegam um terço de segundo depois de cada mancha e só dão textura. O disparo (`PAINT_SHOT`) é uma quadrada curta que sobe uma oitava (330 → 660 Hz, 51 ms), também a 0,2. A mancha (`PAINT_SPLAT`) é ruído grave que escurece (900 → 250 Hz) em 0,15 s, mais longo e mais surdo do que o estalo da parede do hóquei; pintar é pontuar, por isso é a mais alta das três frequentes, a 0,4. A carga cheia (`CHARGE_FULL`) é um «ting» de seno a 1760 Hz, 91 ms, a 0,55: diz «já não vai mais longe». O fim do tipo de tiro (`POWERUP_ENDED`) é o power-up ao contrário (1500 → 300 Hz), a 0,5, como o `MENU_BACK` é o `MENU_CONFIRM` ao contrário. O pick-up que aparece (`POWERUP_SHOWN`) é um seno que sobe uma oitava (880 → 1760 Hz, 0,32 s), a 0,5: é raro (6 por minuto) e chama o jogador. Apanhar o pick-up toca o `POWERUP_TAKEN` do hóquei: o mesmo facto tem o mesmo som nos dois minijogos.
- **Os da petanca (#44, ADR 0058).** A petanca soa pouco, cerca de 67 sons por minuto numa partida IA contra IA, quase todos lançamentos, quedas e choques entre bolas. O lançamento (`BALL_THROWN`) é ruído que sobe (400 → 1600 Hz) com um ataque lento de 20 ms, 0,13 s: um «fuu» de algo que sai da mão. A queda (`BALL_LANDED`) é ruído grave que desce (500 → 150 Hz, 91 ms): um baque surdo na terra. Os dois são os mais frequentes e ficam baixos (0,3 e 0,4). Bola contra bola (`BALLS_CLACK`) é uma quadrada aguda e curta (1800 → 1500 Hz, 74 ms), um «clac» metálico, a 0,5. O bolim (`JACK_HIT`) é um seno mais grave (990 → 660 Hz, 66 ms), um «toc» de madeira, a 0,65: o seno tem menos energia do que a quadrada com o mesmo pico, e sem esse pico mais alto o «toc» ficava tapado pelo «clac». A bola fora (`BALL_OUT`) é um seno que cai duas oitavas (660 → 165 Hz, 0,24 s), a 0,5: algo que se perde. O desfazer (`THROW_UNDONE`) é uma quadrada que desce depressa (990 → 330 Hz, 0,12 s), como uma fita a andar para trás. A ronda sem pontos (`ROUND_VOID`) é uma quadrada grave que desce uma oitava (330 → 165 Hz, 0,36 s), um «buu» a 0,35, abaixo do golo, que é o momento maior. A pedra, a ronda nova e a carga cheia usam o `PUCK_HIT_WALL`, o `PUCK_SERVED` e o `CHARGE_FULL`: o mesmo facto tem o mesmo som nos três minijogos.
- **O `volume` é o pico, e não o que se ouve.** Com o mesmo pico, uma quadrada tem mais energia do que um seno ou do que o ruído, e um som curto conta menos do que um longo. Os picos da Pinta acertaram-se medindo a energia das amostras deste `synthesize`, até os três frequentes ficarem abaixo dos quatro raros. A tabela e as duas medidas estão no [`multimedia.md`](../../../multimedia.md#números). Por isso a carga cheia, curta, precisa de 0,55, e o disparo, uma quadrada, de 0,2.
- O ruído tem `start_hz` e `end_hz`: no ruído, o «tom» é quantas vezes por segundo se tira um valor novo ao acaso (`held`, acima). De 2000 para 800, o estalo começa agudo e acaba mais surdo.
- **Os ataques de 1 a 10 ms** tiram o estalo do início e quase não atrasam o som.
- Os valores são de partida, para afinar a ouvido. Afinar é mudar o JSON e voltar a abrir o jogo.

## Números

71 ms para fazer os 72 sons no arranque (24 sons × 3 tons, 12,62 s de som), a mais rápida de 5 repetições, e 544 KiB de amostras em mono, o dobro em estéreo. O 25.º, o do código do menu (#40), junta 1,07 s de som e 45 KiB em mono, medidos noutro PC, antes e depois. Com os 17 sons da #43 eram 54 ms e 404 KiB, com os 11 da #42, 37 a 41 ms e 295 KiB, e com os 5 da #41, 20 ms e 176 KiB ([`measure_sounds.md`](../../tools/measure_sounds.md)). O jogo não faz amostras depois do arranque.

## Matéria usada

| Tópico | Slides | No código |
|---|---|---|
| Type Object: os tipos como instâncias, lidas de dados | P4 pp.30–31 | `SoundShape`, `sounds.json`, `load_shapes` |
| Som no PyGame: `mixer.Sound` e `play` | PyGame 101 p.14 | as amostras daqui são o `buffer` do `mixer.Sound`, no [`mixer_audio.py`](mixer_audio.md) |
| Representação de artefactos multimédia: som | ficha da UC | amostras de 16 bits, taxa de amostragem, formato do mixer |

Fora dos slides: a síntese (as ondas, o envelope, a acumulação de fase, o ruído seguro por vaivém), à maneira do sfxr; o `array` da biblioteca padrão; os −6 dBFS de margem para a soma de dois sons.

## O que dizer na defesa

- "Os sons fazem-se por código no arranque, como os desenhos. Cada som é um Type Object (P4 p.30): um `SoundShape` com a onda, os tons, o envelope e o volume, lido do `sounds.json`. Um som novo é uma linha de JSON."
- "O sintetizador soma a fase amostra a amostra, para o tom deslizar sem estalos, e multiplica pela forma da onda e pelo envelope. Cada som chega no máximo a metade da escala, para dois juntos não saturarem."
- "Não há ficheiros de som de terceiros, por isso não há licenças. O custo são 74 a 105 ms no arranque, medidos."

## Perguntas que o docente pode fazer

1. **Porque não ficheiros `.wav`, como no slide?** Porque teríamos de os fazer numa ferramenta de fora, guardá-los no git e registar a origem. Com as receitas no JSON, afinar um som é mudar um número, e o repositório não tem binários. O preço são 74 a 105 ms no arranque, uma vez (ADR 0055).
2. **Onde está o Type Object?** No `SoundShape`: cada instância é um tipo de som, e todos passam pelo mesmo `synthesize`. Um tipo novo é uma entrada no `sounds.json` e um nome no `Sound`.
3. **Porque se soma a fase em vez de calcular `sin(2π·f·t)`?** Porque o tom muda ao longo do som. Com `f·t`, a mudança de `f` multiplicava o tempo todo e a onda saltava. A soma da fase segue o tom de cada instante.
4. **O que é o `PEAK` e porque 0,5?** O volume máximo de cada som: metade da escala, −6 dBFS. O mixer soma os sons que tocam juntos; dois no máximo passavam a escala e cortavam-se. Com metade, dois cabem.
5. **Porque é que o ruído tem semente fixa?** Para o som ser igual em todos os jogos, e para os testes o poderem comparar. Um gerador só dele não mexe no gerador global, que sorteia a semente das arenas da Pinta.
6. **Porque um `array` e não uma lista?** Uma lista guarda um objeto Python por amostra; o `array("h")` guarda 2 bytes. E o mixer pede bytes, que o `tobytes()` dá de uma vez, porque as amostras já estão seguidas na memória.
7. **Isto não pesa no jogo?** Não: corre uma vez, no arranque, 71 ms medidos no sintetizador (74 ms com o `MixerAudio` em mono, 105 ms em estéreo). Durante o jogo, tocar um som é só começar amostras que já existem.
8. **Porque não numpy?** Faria o ciclo mais depressa, mas é uma dependência para 71 ms no arranque. As regras do projeto pedem que uma biblioteca de fora se justifique; aqui não se justifica.
