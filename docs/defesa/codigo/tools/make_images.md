# `tools/make_images.py`

**Em resumo:** este script desenha as quatro imagens do jogo com o pygame e grava-as em PNG: o fundo dos menus, um avatar para cada jogador e a folha com os seis frames da faísca do hóquei. Ninguém as pintou à mão: são formas simples, feitas por contas. O script dá sempre os mesmos píxeis, em qualquer PC, e um teste confirma que os PNG guardados são o que ele desenha.

Corre-se à mão, na raiz do repositório, com o `.venv` ativo: `python -m tools.make_images`. Grava em `party/assets/images/`, onde o [`load_images`](../party/core/images.md) os lê. Os PNG vão para o git. O conceito está em [`multimedia.md`](../../multimedia.md#imagens-transparência-e-animação-pygame-101-pp59-ficha); a decisão, no ADR 0060.

## O código, bloco a bloco

### Importações e constantes gerais

**Problema:** o script tem de desenhar com os mesmos nomes, tamanhos e cores que o jogo usa, e dar sempre o mesmo resultado.

```python
from party.app import WINDOW_SIZE
from party.core.data import Colour
from party.core.images import (
    AVATAR_FILES,
    IMAGES_DIR,
    MENU_BACKGROUND_FILE,
    SPARK_FRAME_COUNT,
    SPARK_FRAME_SIZE,
    SPARK_SHEET_FILE,
)
from party.minigames.hockey.renderer import PLAYER_COLOURS

type Point = tuple[float, float]
type Rgba = tuple[int, int, int, int]

SEED: int = 49  # any fixed number gives the same pictures on every run: this is the issue's
SUPERSAMPLE: int = 4  # each picture is drawn this many times bigger, then scaled down
SCALE_BACKEND: Literal["GENERIC"] = "GENERIC"  # smoothscale's plain C version, the same on every processor
```

- O tamanho da janela, os nomes dos ficheiros, o tamanho dos frames e as cores dos jogadores vêm do jogo. Mudar um deles lá muda-o aqui, sem cópias.
- `type Point = ...` dá um nome a um tipo, para as assinaturas se lerem melhor ([bases: Variáveis e type hints](../../bases.md#variáveis-e-type-hints)). `Rgba` é uma cor com alfa: vermelho, verde, azul e quanto tapa.
- **`SEED`**: o que parece ao calhas (onde ficam os anéis do fundo, a direção dos riscos da faísca) sai de um gerador de números aleatórios com uma semente fixa. A mesma semente dá sempre a mesma sequência. 49 é o número da issue; qualquer número fixo servia.
- **`SUPERSAMPLE`**: cada imagem desenha-se 4 vezes maior e reduz-se no fim. É o antialiasing por supersampling (fora dos slides), explicado no `_shrunk`.
- **`SCALE_BACKEND`**: o `smoothscale` do pygame tem várias versões. As rápidas usam instruções vetoriais do processador (SSE, AVX) e podem arredondar de outra forma noutro PC. A `GENERIC`, em C simples, não depende dessas instruções, e o teste que compara píxeis conta com isso. É uma precaução: no PC 1, as duas versões deram os mesmos bytes, e só lá está verificado. O PC 2 confirma-o quando correr a suite.

As constantes de cada imagem (cores, raios, larguras) ficam junto do bloco que as usa, abaixo. Todas têm nome, como pede o `CLAUDE.md`.

### `_lerp`, `_towards` e `_shrunk`: as ferramentas

**Problema:** as formas precisam de valores entre dois extremos, de pontos numa direção e de uma redução que dê sempre o mesmo.

```python
def _lerp(ends: tuple[float, float], t: float) -> float:
    return ends[0] + (ends[1] - ends[0]) * t


def _towards(centre: Point, angle: float, distance: float) -> Point:
    return centre[0] + math.cos(angle) * distance, centre[1] + math.sin(angle) * distance


def _shrunk(big: pygame.Surface, size: tuple[int, int]) -> pygame.Surface:
    before = pygame.transform.get_smoothscale_backend()
    pygame.transform.set_smoothscale_backend(SCALE_BACKEND)
    try:
        return pygame.transform.smoothscale(big, size)
    finally:
        pygame.transform.set_smoothscale_backend(before)
```

- `_lerp` dá o valor a uma fração `t` do caminho entre dois extremos: `t = 0` dá o primeiro, `t = 1` o segundo. É a interpolação linear que o desenho do jogo também usa ([`interpolation.md`](../party/core/interpolation.md)).
- `_towards` dá o ponto a uma distância do centro, numa direção (um ângulo em radianos): o cosseno dá o x, o seno dá o y.
- `_shrunk` reduz a imagem grande ao tamanho final com `smoothscale`, que faz a média de cada bloco de 4×4 píxeis num só. Um píxel que a borda de uma forma corta fica com uma cor a meio caminho, e numa imagem transparente com um alfa a meio caminho: a borda fica suave.
- Antes de reduzir, troca para a versão `GENERIC`; no `finally`, põe de volta a que estava, mesmo que a redução rebente ([bases: Erros](../../bases.md#erros-raise-try-e-with)). Quem chamar o pygame depois não dá pela troca.

### `draw_menu_background`: o fundo dos menus

**Problema:** os menus tinham uma cor lisa. O fundo tem de ter o tamanho da janela, ser escuro como a cor de antes e não competir com o texto dos painéis.

```python
BACKGROUND_TOP: Colour = (30, 36, 48)
BACKGROUND_BOTTOM: Colour = (12, 14, 20)  # the menus' plain colour, (20, 24, 32), sits between the two
BACKGROUND_RING: Rgba = (255, 255, 255, 16)  # white at 16 of 255 over the gradient: seen, never read
BACKGROUND_RINGS: int = 28
BACKGROUND_RING_RADII: tuple[int, int] = (8, 56)  # pixels: the smallest ring and the biggest
BACKGROUND_RING_WIDTH: int = 2  # pixels

def draw_menu_background() -> pygame.Surface:
    rng = random.Random(SEED)
    width, height = WINDOW_SIZE[0] * SUPERSAMPLE, WINDOW_SIZE[1] * SUPERSAMPLE
    big = pygame.Surface((width, height))
    for y in range(height):
        t = y / (height - 1)
        colour = tuple(round(top + (bottom - top) * t) for top, bottom in zip(BACKGROUND_TOP, BACKGROUND_BOTTOM))
        pygame.draw.line(big, colour, (0, y), (width - 1, y))
    rings = pygame.Surface((width, height), pygame.SRCALPHA)
    rings.fill((*BACKGROUND_RING[:3], 0))
    for _ in range(BACKGROUND_RINGS):
        radius = rng.randint(*BACKGROUND_RING_RADII) * SUPERSAMPLE
        centre = rng.randint(0, width), rng.randint(0, height)
        pygame.draw.circle(rings, BACKGROUND_RING, centre, radius, BACKGROUND_RING_WIDTH * SUPERSAMPLE)
    big.blit(rings, (0, 0))
    return _shrunk(big, WINDOW_SIZE)
```

- O `random.Random(SEED)` é um gerador só deste desenho, com a semente fixa. Não mexe no gerador global do Python, que o resto do programa possa usar.
- **O degradê:** uma linha por cada fila de píxeis, de cima para baixo. Em cada fila, cada canal da cor fica a `t` do caminho entre a cor de cima e a de baixo. A cor lisa de antes, (20, 24, 32), fica entre as duas.
- **Os anéis:** 28 círculos só com a linha, de raio e sítio ao calhas, desenhados numa surface à parte, transparente (`SRCALPHA`). O círculo é a forma dos três minijogos: o disco, as bolas de tinta, as bolas da petanca.
- Os anéis são brancos com alfa 16 em 255: colados sobre o degradê, clareiam-no só um pouco. Veem-se, mas nunca tiram atenção ao texto, que tem o fundo próprio do painel.
- A surface dos anéis enche-se primeiro com branco transparente, `(255, 255, 255, 0)`, e não com preto transparente. A redução faz a média também das cores dos píxeis transparentes; com preto, a borda de cada anel escurecia.
- No fim, reduz ao tamanho da janela. O fundo não tem nada transparente, e por isso o jogo carrega-o com `convert`.

### `_circle`, `_diamond` e `AVATAR_SHAPES`: uma forma por lugar

**Problema:** os dois avatares têm de se distinguir sem a cor, e as duas formas têm de pesar o mesmo.

```python
SQUARE_CORNERS: int = 4  # the diamond is a square on its corner

def _circle(surface: pygame.Surface, colour: Colour | Rgba, centre: Point, radius: float) -> None:
    pygame.draw.circle(surface, colour, centre, radius)


def _diamond(surface: pygame.Surface, colour: Colour | Rgba, centre: Point, radius: float) -> None:
    reach = radius * math.sqrt(2)
    corners = [_towards(centre, math.tau / SQUARE_CORNERS * corner, reach) for corner in range(SQUARE_CORNERS)]
    pygame.draw.polygon(surface, colour, corners)


AVATAR_SHAPES: tuple[Callable[[pygame.Surface, Colour | Rgba, Point, float], None], ...] = (  # one per seat
    _circle, _diamond,
)
```

- O lugar 0 é um círculo; o lugar 1, um losango: um quadrado apoiado num canto.
- Os cantos do losango ficam a 0°, 90°, 180° e 270° do centro. O `math.tau` é uma volta inteira (2π); a dividir pelos 4 cantos do `SQUARE_CORNERS`, dá um quarto de volta entre cantos. O 4 tem nome, como pede o `CLAUDE.md`, e o nome diz porque é 4: um quadrado.
- Um losango com os cantos à distância `r` tem os lados mais perto do centro do que um círculo de raio `r`, por um fator de √2. Desenha-se √2 vezes maior, e os lados ficam a `r` do centro: o losango contém o círculo inteiro, e os cantos saem para fora dele. Um teste conta os píxeis que só uma das formas cobre.
- As duas funções têm a mesma assinatura, e o `AVATAR_SHAPES` guarda-as num tuplo, uma por lugar. O `Callable[...]` é o tipo «uma função que recebe isto e devolve aquilo» ([bases: Funções](../../bases.md#funções)). Escolher a forma é escolher do tuplo pelo lugar, sem `if`.

### `draw_avatar`: o avatar de um jogador

**Problema:** o avatar fica no HUD, por cima do gelo, da tinta e da areia. Tem de se ler sobre todos, na cor do jogador.

```python
AVATAR_SIZE: int = 48  # pixels, square: two thirds of the score's height (SCORE_SIZE, 72)
AVATAR_RADIUS: float = 20.0  # pixels from the centre to the shape's edge, leaving room for the shadow
AVATAR_OUTLINE: Colour = (10, 12, 16)  # the HUD's backdrop colour: the mark reads over ice, paint and sand
AVATAR_OUTLINE_WIDTH: float = 3.0  # pixels
AVATAR_SHADOW: Rgba = (0, 0, 0, 90)
AVATAR_SHADOW_OFFSET: float = 2.0  # pixels down and to the right
AVATAR_MARK: Colour = (245, 245, 245)  # the HUD's text colour
AVATAR_MARK_SCALE: float = 0.35  # the inner mark's size, of the shape's

def draw_avatar(seat: int) -> pygame.Surface:
    shape = AVATAR_SHAPES[seat]
    size = AVATAR_SIZE * SUPERSAMPLE
    big = pygame.Surface((size, size), pygame.SRCALPHA)
    big.fill((*AVATAR_OUTLINE, 0))
    centre = size / 2 - AVATAR_SHADOW_OFFSET * SUPERSAMPLE / 2, size / 2 - AVATAR_SHADOW_OFFSET * SUPERSAMPLE / 2
    radius = AVATAR_RADIUS * SUPERSAMPLE
    shadow = centre[0] + AVATAR_SHADOW_OFFSET * SUPERSAMPLE, centre[1] + AVATAR_SHADOW_OFFSET * SUPERSAMPLE
    shape(big, AVATAR_SHADOW, shadow, radius)
    shape(big, AVATAR_OUTLINE, centre, radius)
    shape(big, PLAYER_COLOURS[seat], centre, radius - AVATAR_OUTLINE_WIDTH * SUPERSAMPLE)
    shape(big, AVATAR_MARK, centre, radius * AVATAR_MARK_SCALE)
    return _shrunk(big, (AVATAR_SIZE, AVATAR_SIZE))
```

- 48 px de lado, dois terços da altura do número do marcador (72 px): acompanha o número sem o igualar.
- A surface é `SRCALPHA`: alfa por píxel. Começa transparente, com a cor do contorno, pela mesma razão dos anéis do fundo: a média da redução não escurece nem clareia a borda.
- **Quatro camadas da mesma forma**, de baixo para cima:
  1. a **sombra**, preta com alfa 90, 2 px para baixo e para a direita. É meio transparente, e um teste confirma que o avatar tem píxeis meio transparentes;
  2. o **contorno**, escuro, a cor do fundo do HUD. É ele que separa o avatar de qualquer chão;
  3. a **cor do jogador**, 3 px mais pequena, deixando o contorno à volta. As cores vêm do renderer do hóquei, e um teste confirma que a Pinta e a petanca usam as mesmas;
  4. a **marca branca** no meio, da mesma forma, a 35% do tamanho, na cor do texto do HUD.
- A forma fica 1 px acima e à esquerda do centro, para a sombra caber na imagem.
- A função de desenho é a do lugar (`AVATAR_SHAPES[seat]`): o mesmo código faz o círculo e o losango.

### A faísca: constantes, `_star` e `_flash`

**Problema:** o primeiro frame de um toque tem de ser um clarão forte e claro, que se veja num relance e diga «bateu aqui».

```python
SPARK_CORE: Colour = (255, 255, 255)
STAR_TIPS: int = 4  # each of the flash's two stars
SPARK_FLASH_TIP: float = 27.0  # pixels from the centre to the tips of the flash's star
SPARK_FLASH_WAIST: float = 7.0  # pixels from the centre to the star's waist, between two tips
SPARK_FLASH_INNER: float = 0.55  # the second star, turned 45 degrees, at this share of the first
SPARK_FLASH_CORE: float = 7.0  # pixels: the white disc at the flash's centre

def _star(surface: pygame.Surface, centre: Point, tip: float, waist: float, turn: float) -> None:
    points = [
        _towards(centre, turn + math.pi / STAR_TIPS * step, tip if step % 2 == 0 else waist)
        for step in range(2 * STAR_TIPS)
    ]
    pygame.draw.polygon(surface, SPARK_CORE, points)


def _flash(surface: pygame.Surface, centre: Point) -> None:
    tip, waist = SPARK_FLASH_TIP * SUPERSAMPLE, SPARK_FLASH_WAIST * SUPERSAMPLE
    _star(surface, centre, tip, waist, 0.0)
    _star(surface, centre, tip * SPARK_FLASH_INNER, waist, math.pi / STAR_TIPS)
    pygame.draw.circle(surface, SPARK_CORE, centre, SPARK_FLASH_CORE * SUPERSAMPLE)
```

- `_star` faz uma estrela de `STAR_TIPS` pontas, quatro: o contorno vai de uma ponta (longe) a uma cintura (perto) e à ponta seguinte, por isso tem o dobro dos pontos, 8. Entre dois pontos há meia distância entre pontas: `math.pi / STAR_TIPS`, 45°. O `step % 2 == 0` escolhe a ponta nos passos pares.
- A segunda estrela roda esses mesmos 45°, e as pontas dela caem entre as da primeira.
- `_flash` sobrepõe uma estrela grande, uma mais pequena rodada 45° e um disco branco no meio: oito pontas, quatro compridas e quatro curtas. Segue as fontes de arte que o ADR 0060 cita, que pedem formas simples e um clarão de alto contraste. A estrela de lá tem contorno, e a nossa não tem: o gelo já é escuro, e um contorno escuro à volta do branco não lhe acrescentava contraste.
- Tudo branco e opaco: o clarão é o frame que mais se vê.

### A faísca: `_burst`, os frames depois do clarão

**Problema:** depois do clarão, a faísca tem de se espalhar e desaparecer em 5 frames, sem parecer um círculo a encolher.

```python
def _burst(surface: pygame.Surface, centre: Point, t: float, streaks: list[tuple[float, float]]) -> None:
    ring_alpha = round(_lerp(SPARK_RING_ALPHA, t))
    if ring_alpha > 0:
        ring_width = max(1, round(SPARK_RING_WIDTH * SUPERSAMPLE))
        pygame.draw.circle(
            surface, (*SPARK_CORE, ring_alpha), centre, _lerp(SPARK_RING_RADIUS, t) * SUPERSAMPLE, ring_width,
        )
    start = _lerp(SPARK_STREAK_START, t) * SUPERSAMPLE
    half_width = _lerp(SPARK_STREAK_WIDTH, t) * SUPERSAMPLE / 2
    colour = (*SPARK_STREAK, round(_lerp(SPARK_STREAK_ALPHA, t)))
    for angle, length in streaks:
        base = _towards(centre, angle, start)
        tip = _towards(centre, angle, start + _lerp(SPARK_STREAK_LENGTH, t) * length * SUPERSAMPLE)
        side = angle + math.pi / 2
        pygame.draw.polygon(surface, colour, [_towards(base, side, half_width), tip, _towards(base, side, -half_width)])
    core = _lerp(SPARK_CORE_RADIUS, t) * SUPERSAMPLE
    if core >= MIN_RADIUS * SUPERSAMPLE:
        pygame.draw.circle(surface, SPARK_CORE, centre, core)
```

- `t` vai de 0, no segundo frame, a 1, no último. Cada medida é um par de constantes, o valor no início e no fim, e o `_lerp` dá o valor desse frame. Mudar o ritmo da faísca é mudar um par.
- **O anel**: uma linha branca fina que se alarga de 16 para 30 px e passa de alfa 140 a 0. Começa fora das bases dos riscos, para não parecer o eixo de uma roda.
- **Os riscos**: 8 triângulos finos, cor de ouro pálido (255, 214, 120), que se destaca no gelo escuro e não é a cor de nenhum jogador. Cada um tem a base perto do centro e a ponta para fora. Ao longo dos frames, a base afasta-se (de 6 para 20 px), o risco encurta, afina e fica transparente (alfa de 255 a 60): voam para fora e apagam-se.
- A base de um risco é um segmento perpendicular à direção dele (`angle + π/2`), com a ponta à frente: um triângulo.
- **O núcleo branco** encolhe de 5 px a nada. Abaixo de meio píxel (`MIN_RADIUS`) não se desenha.

### `draw_spark_sheet`: a folha inteira

**Problema:** os frames têm de formar uma animação coerente, com cada risco a voar sempre na mesma direção.

```python
def draw_spark_sheet() -> pygame.Surface:
    rng = random.Random(SEED)
    streaks = [
        (math.tau / SPARK_STREAKS * index + rng.uniform(-SPARK_JITTER, SPARK_JITTER),
         1.0 + rng.uniform(-SPARK_STREAK_SPREAD, SPARK_STREAK_SPREAD))
        for index in range(SPARK_STREAKS)
    ]
    frame = SPARK_FRAME_SIZE * SUPERSAMPLE
    big = pygame.Surface((frame * SPARK_FRAME_COUNT, frame), pygame.SRCALPHA)
    big.fill(SPARK_CLEAR)
    for index in range(SPARK_FRAME_COUNT):
        centre = index * frame + frame / 2, frame / 2
        if index == 0:
            _flash(big, centre)
        else:
            _burst(big, centre, (index - 1) / (SPARK_FRAME_COUNT - 2), streaks)
    return _shrunk(big, (SPARK_FRAME_SIZE * SPARK_FRAME_COUNT, SPARK_FRAME_SIZE))
```

- **Os riscos sorteiam-se uma vez**, antes dos frames: 8 direções espalhadas à volta (`math.tau` é uma volta inteira), cada uma desviada até 18° ao calhas, e cada um até 35% mais comprido ou mais curto. Com a mesma lista em todos os frames, cada risco voa a direito; sorteados por frame, saltavam.
- Uma surface transparente com os 6 frames lado a lado. O transparente tem uma cor entre o branco do núcleo e o ouro dos riscos (`SPARK_CLEAR`), pela mesma razão dos avatares.
- O frame 0 é o clarão; os outros 5 são o `_burst`, com `t` de 0 a 1: 0, 0,25, 0,5, 0,75 e 1.
- Nenhuma forma chega à borda do seu frame. Se chegasse, a média da redução misturava-a com o frame do lado. Um teste confirma que a borda de cada frame é toda transparente.

### `draw_pictures`, `make_images` e `main`: gravar

**Problema:** o teste precisa das imagens sem as gravar; quem corre o script precisa delas gravadas e de saber o que saiu.

```python
def draw_pictures() -> dict[str, pygame.Surface]:
    pictures = {MENU_BACKGROUND_FILE: draw_menu_background(), SPARK_SHEET_FILE: draw_spark_sheet()}
    for seat, name in enumerate(AVATAR_FILES):
        pictures[name] = draw_avatar(seat)
    return pictures


def make_images(directory: Path) -> tuple[Path, ...]:
    directory.mkdir(parents=True, exist_ok=True)
    saved: list[Path] = []
    for name, picture in draw_pictures().items():
        path = directory / name
        pygame.image.save(picture, path)
        saved.append(path)
    return tuple(saved)


def main() -> None:
    for path in make_images(IMAGES_DIR):
        width, height = pygame.image.load(path).get_size()
        print(f"{path.name}: {width}x{height}, {path.stat().st_size} bytes")
```

- `draw_pictures` desenha tudo e devolve um dicionário do nome do ficheiro para a imagem. Não grava nada: o teste compara-o com os PNG do repositório.
- `make_images` cria a pasta se faltar (`exist_ok=True`: não dá erro se já existir), grava cada imagem em PNG com `pygame.image.save` e devolve os caminhos. Recebe a pasta, e o teste dá-lhe uma temporária.
- `main` grava na pasta do jogo e escreve o tamanho de cada ficheiro. O `if __name__ == "__main__"` no fim corre-a só quando o ficheiro se corre como script ([bases: Linha de comandos](../../bases.md#linha-de-comandos-e-variáveis-de-ambiente)).
- O script não abre janela: desenha em surfaces em memória, que não precisam dela. Só o `convert` do jogo precisa.

## Números

Os quatro PNG, a 2026-12-03: o fundo, 800×600, 34 KiB; a folha da faísca, 384×64, 10 KiB; os avatares, 48×48, 1,6 e 0,7 KiB. Ao todo, 47 KiB no repositório.

## Matéria usada

| Tópico | Slides | No código |
|---|---|---|
| Surface, desenhar e `blit` | PyGame 101 p.5 | cada imagem é uma surface onde se desenha; os anéis colam-se sobre o degradê |
| Transparência, alfa por píxel | ficha da UC | `SRCALPHA` nos avatares, na folha e nos anéis; a sombra meio transparente |
| Sprite sheet | ficha da UC | `draw_spark_sheet`: os 6 frames lado a lado |
| Animação por frames | ficha da UC | o clarão e os 5 frames do `_burst`, com `t` de 0 a 1 |

Fora dos slides: o antialiasing por supersampling, a semente fixa, as versões do `smoothscale` e a cor dos píxeis transparentes.

## O que dizer na defesa

- "As quatro imagens do jogo saem de um script nosso, que as desenha em surfaces do pygame e as grava em PNG: o fundo dos menus, dois avatares com alfa por píxel e uma sprite sheet com os seis frames da faísca. Assim não há arte de terceiros nem licenças, e o jogo lê-as de ficheiro e converte-as para o formato da janela, como no slide (PyGame 101 p.7)."
- "O script dá os mesmos píxeis de cada vez: a semente é fixa e a redução não depende das instruções vetoriais do processador. Um teste desenha tudo outra vez e compara-o, píxel a píxel, com os PNG do repositório."

## Perguntas que o docente pode fazer

1. **Porque desenham as imagens com um script, e não num editor de imagem?** A arte não é avaliada, e assim não há imagens de terceiros nem licenças. Mudar uma imagem é mudar um número e correr o script.
2. **Então porque não as desenham no arranque do jogo, em vez de gravar PNG?** Porque o tópico é carregar imagens: ler um ficheiro e convertê-lo para o formato da janela, como no slide. Desenhá-las no arranque saltava esse passo.
3. **Como sabem que os PNG do repositório estão em dia?** Um teste desenha as imagens com o script e compara-as com os ficheiros, píxel a píxel. Se alguém mudar o desenho e se esquecer de correr o script, o teste falha e diz o comando.
4. **Como é que o mesmo script dá os mesmos píxeis em PCs diferentes?** O que é ao calhas sai de uma semente fixa, e a redução usa a versão do `smoothscale` em C simples, que não depende das instruções vetoriais do processador. Está verificado no PC 1, onde as duas versões deram os mesmos bytes; no PC 2, confirma-se quando a suite lá correr.
5. **Porque desenham tudo 4 vezes maior?** Para as bordas ficarem suaves. Na redução, cada píxel final é a média de 16. Um píxel que a borda corta a meio fica com a cor, ou o alfa, a meio caminho.
6. **Porque é que os avatares têm um contorno escuro?** Para se lerem sobre qualquer chão: o gelo, a tinta e a areia. O contorno é a cor do fundo do HUD.
7. **Porque é que o losango é maior do que o círculo?** Com os cantos à mesma distância, os lados do losango ficavam mais perto do centro, e ele parecia mais pequeno. Desenhado √2 vezes maior, os lados tocam o círculo e os cantos saem para fora.
8. **Porque sorteiam os riscos da faísca uma vez, e não em cada frame?** Para cada risco voar a direito. Sorteados em cada frame, saltavam de sítio de um frame para o outro.
