# `party/core/images.py`

**Em resumo:** este ficheiro lê do disco as imagens do jogo, uma vez, logo depois de a janela abrir: o fundo dos menus, um avatar por jogador e a folha com os frames da faísca do hóquei. Converte-as para o formato da janela, para o desenho ser rápido, e corta a folha em frames. Também diz que frame de uma animação mostrar ao fim de um certo tempo.

O conceito (imagens, transparência, sprite sheets e animação por tempo) está em [`multimedia.md`](../../../multimedia.md#imagens-transparência-e-animação-pygame-101-pp59-ficha). As imagens são feitas pelo script [`tools/make_images.py`](../../tools/make_images.md) e chegam a quem desenha pelo Service Locator ([`services.md`](services.md)). Decisão no ADR 0060.

## O código, bloco a bloco

### Importações e constantes

**Problema:** quem lê as imagens, o script que as faz e os testes têm de concordar nos nomes dos ficheiros e no tamanho dos frames.

```python
from pathlib import Path

import pygame

from party.core.services import Images, Spark

IMAGES_DIR: Path = Path(__file__).resolve().parent.parent / "assets" / "images"
MENU_BACKGROUND_FILE: str = "menu_background.png"
AVATAR_FILES: tuple[str, str] = ("avatar_0.png", "avatar_1.png")  # one per seat, in seat order
SPARK_SHEET_FILE: str = "spark_sheet.png"
SPARK_FRAME_SIZE: int = 64  # pixels: each frame of the sheet is a square this wide, side by side
SPARK_FRAME_COUNT: int = 6
SPARK_FRAME_SECONDS: float = 0.025  # each frame shows this long, so a spark lasts 0.15 s
SPARK_SCALES: dict[Spark, float] = {  # of the sheet's size: the player's hit is the bigger
    Spark.PADDLE: 1.25,  # 80 px: the paddle covers the side of it it hit from
    Spark.WALL: 1.0,  # 64 px: any smaller and the streaks hide under the 24 px puck
}
```

- `IMAGES_DIR` é a pasta das imagens, encontrada a partir deste ficheiro: `__file__` é o caminho do `images.py`, o `resolve()` torna-o absoluto, e dois `parent` sobem de `core/` para `party/`. Assim o jogo encontra as imagens de onde quer que se corra ([bases: Módulos e imports](../../../bases.md#módulos-e-imports)).
- Os nomes dos ficheiros vivem aqui, e o script e os testes importam-nos: um nome escrito num sítio só não se desencontra.
- A folha da faísca tem 6 frames quadrados de 64 px, lado a lado: 384×64 px. É o tamanho da faísca da parede; a do taco sai dela, ampliada.
- Cada frame mostra-se 25 ms, e a faísca dura 6 × 25 = 150 ms. O primeiro frame é o clarão: 25 ms são 1,5 refreshes de um ecrã a 60 Hz. As fontes que o ADR 0060 cita pedem um clarão de 1 a 2 frames.
- `SPARK_SCALES` diz o tamanho de cada faísca, em partes da folha. Um toque num taco, a ação do jogador, tem a faísca maior: 1,25, 80 px, porque o taco tapa o lado da faísca de onde bateu. Numa parede ou num obstáculo, a folha tal como está, 64 px: mais pequena, os riscos escondiam-se debaixo do disco, que tem 24 px. Os dois valores escolheram-se a ver tiras dos frames, com o [ARTE]. O `Spark` é um `Enum` do `services.py` ([bases: Enum](../../../bases.md#enum-intenum-e-intflag)).

### `slice_sheet`: cortar a folha em frames

**Problema:** a folha é uma imagem só, e a animação precisa de uma imagem por frame. Copiar os píxeis de cada frame duplicava a memória.

```python
def slice_sheet(sheet: pygame.Surface, frame_width: int) -> tuple[pygame.Surface, ...]:
    height = sheet.get_height()
    count = sheet.get_width() // frame_width
    return tuple(sheet.subsurface((index * frame_width, 0, frame_width, height)) for index in range(count))
```

- Quantos frames há: a largura da folha a dividir pela de um frame, em divisão inteira (`//`). 384 // 64 = 6.
- O frame `index` começa em `index × 64` píxeis da esquerda, e tem a altura toda da folha.
- O `subsurface` devolve uma surface que é uma janela sobre os píxeis da folha (fora dos slides; a Surface é a da PyGame 101 p.5). Não copia nada: pintar a folha muda o frame, e um teste confirma-o.
- O `tuple(... for ...)` faz um tuplo a partir de um gerador ([bases: Geradores](../../../bases.md#geradores-yield-e-yield-from)). Um tuplo não se altera depois de feito: ninguém troca um frame por engano.

### `frame_at`: que frame mostrar

**Problema:** uma animação tem de durar o mesmo em qualquer ecrã. Se avançasse um frame por frame desenhado, a 240 Hz acabava quatro vezes mais depressa do que a 60 Hz.

```python
def frame_at(seconds: float, frame_seconds: float, count: int) -> int | None:
    if seconds < 0:
        return None
    index = int(seconds / frame_seconds)
    return index if index < count else None
```

- Recebe o tempo desde o início da animação, a duração de um frame e quantos frames há.
- Antes do início (tempo negativo) não há frame: `None`.
- O frame é o tempo a dividir pela duração de um frame, arredondado para baixo pelo `int`. Aos 60 ms, com frames de 25 ms, é o frame 2 (o terceiro).
- Depois do último frame, a animação acabou: `None`. Quem chama tira a faísca do ecrã.
- É animação por tempo (ficha da UC; fora dos slides). A função não sabe nada de pygame: só contas, e testa-se sem janela.

### `LoadedImages`: o serviço com as imagens

**Problema:** quem desenha pede as imagens ao locator sem saber de onde vêm. Este é o fornecedor verdadeiro, com as imagens lidas dos PNG.

```python
class LoadedImages(Images):
    __slots__ = ("_menu_background", "_avatars", "_sparks")

    def __init__(
        self, menu_background: pygame.Surface, avatars: tuple[pygame.Surface, pygame.Surface],
        sparks: dict[Spark, tuple[pygame.Surface, ...]],
    ) -> None:
        self._menu_background: pygame.Surface = menu_background
        self._avatars: tuple[pygame.Surface, pygame.Surface] = avatars
        self._sparks: dict[Spark, tuple[pygame.Surface, ...]] = sparks

    def menu_background(self) -> pygame.Surface | None:
        return self._menu_background

    def avatar(self, seat: int) -> pygame.Surface | None:
        return self._avatars[seat]

    def spark_frames(self, spark: Spark) -> tuple[pygame.Surface, ...]:
        return self._sparks[spark]
```

- Herda de `Images`, a interface do serviço em `services.py`, e implementa os seus três métodos ([bases: Herança e classes abstratas](../../../bases.md#herança-e-classes-abstratas)). É o provider do Service Locator (P4 pp.36–37), como o `MixerAudio` é o do áudio.
- Só guarda e devolve. Recebe as imagens já lidas, e por isso um teste pode dar-lhe surfaces feitas em memória, sem ficheiros nem janela (`test_services`).
- `__slots__` fixa os campos do objeto e poupa o dicionário de cada um ([bases: Classes e objetos](../../../bases.md#classes-e-objetos)).
- Os métodos dizem que podem devolver `None`, porque é o que a interface promete: o serviço nulo não tem imagens. Este devolve sempre uma.

### `_scaled`: a faísca maior

**Problema:** a faísca do taco é a mesma folha, a 1,25. Ampliar uma imagem em cada frame custava tempo a cada desenho.

```python
def _scaled(frames: tuple[pygame.Surface, ...], scale: float) -> tuple[pygame.Surface, ...]:
    if scale == 1.0:
        return frames
    size = round(frames[0].get_width() * scale), round(frames[0].get_height() * scale)
    return tuple(pygame.transform.smoothscale(frame, size) for frame in frames)
```

- À escala 1 devolve os mesmos frames, sem copiar.
- Senão, muda o tamanho de cada frame com `smoothscale` (fora dos slides). A ampliar, cada píxel novo é uma mistura dos quatro píxeis de origem mais próximos (filtro bilinear), e as bordas ficam suaves; o `scale` simples repetia píxeis e deixava degraus. 64 × 1,25 = 80 px.
- O tamanho vem do primeiro frame, porque todos têm o mesmo. O `round` evita que 79,999 vire 79.
- Corre uma vez, ao carregar. O jogo só cola frames já feitos.

### `load_images`: ler, converter, cortar

**Problema:** as imagens têm de ser lidas uma vez, no formato da janela, e prontas a colar.

```python
def load_images(directory: Path = IMAGES_DIR) -> LoadedImages:
    menu_background = pygame.image.load(directory / MENU_BACKGROUND_FILE).convert()
    first, second = (pygame.image.load(directory / name).convert_alpha() for name in AVATAR_FILES)
    sheet = pygame.image.load(directory / SPARK_SHEET_FILE).convert_alpha()
    frames = slice_sheet(sheet, SPARK_FRAME_SIZE)
    sparks = {spark: _scaled(frames, scale) for spark, scale in SPARK_SCALES.items()}
    return LoadedImages(menu_background, (first, second), sparks)
```

- `pygame.image.load` lê um PNG para uma surface (PyGame 101 p.7). O `/` junta pastas e nomes num caminho.
- **`convert()` no fundo.** Converte a imagem para o formato de píxeis da janela, uma vez; os `blit` seguintes só copiam (PyGame 101 p.7). O fundo tapa a janela toda e não tem nada transparente, por isso não precisa de alfa.
- **`convert_alpha()` nos avatares e na folha.** Converte também, mas guarda o alfa de cada píxel: as formas são transparentes à volta e têm bordas meio transparentes (ficha da UC: transparência; fora dos slides).
- **Só depois do `set_mode`.** As duas conversões precisam do formato da janela. Sem janela, o pygame dá erro, e um teste confirma-o. Por isso o `run` chama isto logo depois de abrir a janela ([`app.md`](../app.md)).
- `first, second = (...)` desempacota os dois avatares de um gerador, pela ordem dos lugares.
- A folha corta-se em frames (`slice_sheet`), e cada faísca fica com os frames ao seu tamanho. O dicionário faz-se com uma compreensão: uma entrada por faísca ([bases: Funções](../../../bases.md#funções)).
- O `directory` tem um valor por defeito, a pasta do jogo. Os testes podem dar-lhe outra.
- Se faltar um ficheiro, o `pygame.image.load` dá um `FileNotFoundError` com o caminho; se estiver estragado, um `pygame.error`. O `load_images` não os apanha: quem decide o que fazer é o `start_images` da `app.py`, que escreve um aviso no terminal e deixa o serviço nulo, e o jogo desenha por código, como antes das imagens ([`app.md`](../app.md)).

## Matéria usada

| Tópico | Slides | No código |
|---|---|---|
| Surface e `blit` | PyGame 101 p.5 | cada imagem é uma surface; os frames são subsurfaces |
| Carregar uma imagem e `convert` | PyGame 101 p.7 | `load_images`: o fundo com `convert` |
| Transparência, alfa por píxel | ficha da UC | `convert_alpha` nos avatares e na folha |
| Animação por frames, sprite sheet | ficha da UC | `slice_sheet`, `frame_at`, `SPARK_FRAME_SECONDS` |
| Service Locator: o provider | P4 pp.36–37 | `LoadedImages` |
| Flyweight: partilhar o que é igual | P4 pp.8–11 | cada faísca de taco usa as mesmas surfaces |

Fora dos slides: o `subsurface`, o `convert_alpha`, o `smoothscale` e a animação por tempo.

## Perguntas que o docente pode fazer

1. **Porque é que o `load_images` tem de correr depois de abrir a janela?** Porque o `convert` e o `convert_alpha` convertem para o formato de píxeis da janela, e antes dela não há formato. Sem janela, o pygame dá erro.
2. **O que ganham com o `convert`?** Um PNG vem no formato do ficheiro. Sem converter, cada `blit` convertia píxel a píxel, em cada frame. Convertido uma vez, o `blit` só copia.
3. **Porque é que o fundo usa `convert` e os avatares `convert_alpha`?** O fundo tapa a janela toda e não tem nada transparente. Os avatares são formas com transparência à volta e bordas suaves, e o `convert_alpha` guarda o alfa de cada píxel.
4. **Cortar a folha copia os píxeis?** Não. O `subsurface` é uma janela sobre os píxeis da folha. Um teste pinta a folha e vê a cor mudar no frame.
5. **Porque é que o `frame_at` recebe segundos, e não o número do frame desenhado?** Para a animação durar o mesmo em qualquer ecrã. A 240 Hz desenham-se quatro vezes mais frames do que a 60 Hz, e com um contador a faísca acabava quatro vezes mais depressa.
6. **Porque ampliam a faísca do taco ao carregar, e não ao desenhar?** O `smoothscale` calcula cada píxel novo a partir de vários da origem, e custa tempo. Feito uma vez, o jogo só cola imagens prontas.
7. **Porque não desenharam a folha já a 80 px?** Porque as duas faíscas são a mesma animação a dois tamanhos. Uma folha só é um ficheiro só, e o tamanho de cada uma é um número no `SPARK_SCALES`.
8. **Porque é que o `LoadedImages` recebe as imagens já lidas, em vez de as ler ele?** Para se testar sem ficheiros e sem janela: um teste dá-lhe surfaces feitas em memória. Ler é trabalho do `load_images`.
