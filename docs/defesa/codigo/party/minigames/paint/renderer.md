# `party/minigames/paint/renderer.py`

**Em resumo:** desenha a Pinta a partir do estado: o chão pintado, as bolas no ar com a sua sombra, os dois jogadores com a pontaria, o ponto onde o disparo vai cair enquanto se carrega, e os segundos que faltam. Só lê o estado; nunca o muda.

## A ideia, sem código

Pensa num quadro de giz onde vais pintando quadrados. Não apagas o quadro inteiro a cada minuto para o desenhar outra vez: só pintas os quadrados que mudaram. Os jogadores e as bolas, que se mexem sempre, desenhas por cima, de novo a cada frame.

## O código, bloco a bloco

### Constantes

**Problema:** as cores, os raios e as larguras do desenho têm de estar num só sítio, com nome, para se ajustarem sem procurar números pelo código.

```python
FLOOR_COLOUR: Colour = (40, 42, 48)
# as in the hockey: each player's colour in everything of theirs
PLAYER_COLOURS: tuple[Colour, Colour] = ((230, 80, 80), (80, 150, 230))
PAINT_COLOURS: tuple[Colour, Colour, Colour] = (FLOOR_COLOUR, (150, 55, 55), (50, 100, 160))  # by the floor's byte
SPECKLE_SHADE: float = 0.75  # a speckle is the ink's colour this much darker
SPECKLE_RADIUS: int = 2  # pixels
# Where the speckles sit inside a cell's tile, in pixels from its corner; the centre stays the ink's colour.
SPECKLES: tuple[tuple[int, int], ...] = ((4, 5), (14, 3), (16, 14), (5, 15))
AIM_LENGTH: float = 14.0  # pixels the aim line goes past the player's edge
AIM_WIDTH: int = 3
TARGET_RADIUS: int = 10  # the ring where a charged shot would land
TARGET_WIDTH: int = 2
FULL_DOT_RADIUS: int = 4  # a full charge fills the middle of the target ring: a shape, not a colour, and still
FULL_DOT_COLOUR: Colour = (245, 245, 245)  # light: 3:1 or more against the bare floor and both paints (WCAG)
SHADOW_COLOUR: Colour = (15, 15, 18)
BALL_LIFT: float = 0.5  # pixels up the screen per unit of height: a view from above, tilted a little
DROP_RADIUS: int = 3  # pixels: a drop has no size in the rules, only a dot on the screen
BLOCK_COLOUR: Colour = (92, 96, 108)  # the arena's blocks: lighter than the floor, darker than any paint's edge
BLOCK_EDGE_COLOUR: Colour = (130, 135, 150)
BLOCK_EDGE_WIDTH: int = 2
CLOCK_SIZE: int = 56  # pixels: the default font's height for the seconds left
```

- **As cores dos jogadores** são as do hóquei: a cor de cada um em tudo o que é dele (`design.md`, Aspeto).
- **`PAINT_COLOURS`** está pela ordem do byte da casa: 0 é o chão, 1 a tinta do lugar 0, 2 a do lugar 1. A tinta é mais escura do que o jogador, para ele se ver por cima da sua cor.
- **`BALL_LIFT`:** visto de cima, a altura não se vê. A bola desenha-se acima da sombra, meio píxel por unidade de altura, como se a câmara estivesse um pouco inclinada (ADR 0036).
- **`SPECKLE_SHADE`, `SPECKLE_RADIUS` e `SPECKLES`:** os salpicos de cada ladrilho de tinta: 75% da cor, 2 píxeis de raio, em quatro sítios fixos dentro da casa, longe do centro. O centro fica na cor da tinta. **`AIM_LENGTH` e `AIM_WIDTH`:** o risco da pontaria passa 14 píxeis da borda do jogador e tem 3 de largura. **`TARGET_RADIUS` e `TARGET_WIDTH`:** o anel do alvo tem 10 píxeis de raio e 2 de largura.
- **`SHOT_RING_GAP`, `SHOT_RING_WIDTH` e `PICKUP_CORE`** (#29): o anel à volta do jogador que tem um disparo apanhado, 4 píxeis fora dele e com 2 de largura; e a marca no chão, um disco com o meio da cor do chão (metade do raio).
- **`DROP_RADIUS`:** a gota não tem tamanho nas regras (não choca com nada), por isso o raio é só do desenho: um ponto de 3 píxeis.
- **`FULL_DOT_RADIUS` e `FULL_DOT_COLOUR`** (#43): o ponto claro de 4 píxeis que enche o meio do anel do alvo quando a carga está no máximo (bloco do `_draw_player`).

### As paletas: `PaintPalette`, `DEFAULT_PALETTE` e `PALETTES`

**Problema:** os códigos do menu principal (#40) trocam as cores da Pinta. As cores dos jogadores e as das tintas têm de mudar juntas, e o desenho tem de saber que cores está a usar.

```python
@dataclass(frozen=True, slots=True)
class PaintPalette:
    """The colours of the two seats in the Pinta: each player's, for the player, its aim and its
    balls, and each one's paint, a darker shade of it, by the floor's byte."""

    players: tuple[Colour, Colour]
    paints: tuple[Colour, Colour, Colour]


DEFAULT_PALETTE: PaintPalette = PaintPalette(PLAYER_COLOURS, PAINT_COLOURS)
# The palettes the menu's codes unlock (#40), by code. Each paint is about 0.65 of its player's
# colour, as the default's, and dark enough for the full-charge dot to stand out on it (WCAG).
PALETTES: dict[str, PaintPalette] = {
    "coral": PaintPalette(((255, 127, 80), (110, 120, 240)), (FLOOR_COLOUR, (166, 83, 52), (72, 78, 156))),
    "cobre": PaintPalette(((205, 120, 55), (160, 100, 230)), (FLOOR_COLOUR, (133, 78, 36), (104, 65, 150))),
    "ciano": PaintPalette(((50, 200, 230), (230, 70, 180)), (FLOOR_COLOUR, (33, 130, 150), (150, 46, 117))),
}
```

- **Uma paleta** junta as duas listas de cores numa dataclass imutável ([bases: dataclasses](../../../../bases.md#dataclasses)): `players`, a cor de cada lugar, e `paints`, pela ordem do byte da casa, como o `PAINT_COLOURS`. O chão é sempre o mesmo, `FLOOR_COLOUR`.
- **A paleta de sempre** é a `DEFAULT_PALETTE`, feita das constantes de cima. Por isso o desenho sem códigos é igual ao de antes, e os testes antigos não mudaram.
- **As três paletas dos códigos**, pelo nome do código que as desbloqueia: coral contra azul-lavanda, cobre contra violeta, ciano contra magenta. A chave do dicionário é o código que se escreve no menu ([`app.md`](../../app.md), `paint_codes`).
- **As tintas são ~0,65 da cor do jogador**, como na paleta de sempre: o jogador vê-se por cima da sua tinta.
- **Contraste:** o ponto claro da carga cheia tem de ter 3:1 contra todas as tintas (WCAG 1.4.11). Um teste verifica-o em todas as paletas. As cores dos jogadores também evitam as dos disparos apanhados (amarelo e verde), para o anel desses continuar a ver-se.
- **Só o desenho muda.** A simulação e a rede não sabem de cores: o chão leva um byte por casa, o dono, e cada PC pinta esse byte com a sua paleta (ADR 0042 e 0061).

### `ink_tile`: o ladrilho de uma tinta

**Problema:** a tinta tem salpicos, e desenhá-los em cada casa, de cada vez, seria repetir o mesmo desenho centenas de vezes.

```python
def ink_tile(byte: int, palette: PaintPalette = DEFAULT_PALETTE) -> pygame.Surface:
    size = int(CELL_SIZE)
    tile = pygame.Surface((size, size))
    colour = palette.paints[byte]
    tile.fill(colour)
    if INKS[byte].owner is not None:
        speckle = tuple(int(channel * SPECKLE_SHADE) for channel in colour)
        for spot in SPECKLES:
            pygame.draw.circle(tile, speckle, spot, SPECKLE_RADIUS)
    return tile
```

- Faz a imagem de uma casa de uma tinta: a cor e, se a tinta tem dono, quatro salpicos mais escuros. O chão limpo fica liso.
- A cor vem da paleta, a de sempre por omissão. A ferramenta `measure_floor` chama-o só com o byte, e continua a medir o mesmo.
- **É o objeto partilhado do Flyweight** (P4 pp.8–11): faz-se um por tinta, no `__init__`, e todas as casas dessa tinta desenham-se com ele. É a textura da árvore do slide p.10, que todas as árvores partilham.
- É público porque a ferramenta `measure_floor` o usa para medir a versão sem partilha ([`measure_floor.md`](../../../tools/measure_floor.md)).

### `__init__`: o chão guardado

**Problema:** pintar 1200 casas em cada frame seria trabalho repetido; o chão muda no máximo uma mancha por tick.

```python
    def __init__(self, paths: AIPaths | None = None) -> None:
        self.debug: bool = False  # debug mode, switched by a key in app.py
        self._paths: AIPaths | None = paths
        self._palette: PaintPalette = DEFAULT_PALETTE
        self._tiles: tuple[pygame.Surface, ...] = ()  # by the floor's byte, made by `use_palette`
        self._floor: pygame.Surface = pygame.Surface((int(ARENA_WIDTH), int(ARENA_HEIGHT)))
        self._shown: bytes = bytes(CELLS)  # the floor `_floor` shows
        self.use_palette(DEFAULT_PALETTE)
        self._arena: Arena = generate_arena(OPEN_SEED)  # the last state's arena, made again only when its seed changes
        pygame.font.init()  # safe to call again; the renderer may be made before pygame.init()
        self._font: pygame.font.Font = pygame.font.Font(None, CLOCK_SIZE)
        self._clock: pygame.Surface | None = None  # rendered again only when the second changes
        self._clock_seconds: int = -1
        self._clock_at: tuple[float, float] = (0.0, 0.0)
```

- **`_floor`** é uma imagem do chão que vive de frame para frame. **`_shown`** é o chão que essa imagem mostra.
- **`_palette` e `_tiles`:** a paleta com que se desenha e os três ladrilhos dela, um por tinta, pela ordem do byte. O construtor não os faz à mão: chama o `use_palette` com a paleta de sempre, o mesmo caminho que um código do menu usa. Assim, há um só sítio que faz os ladrilhos e limpa o chão.
- **`_arena`:** a arena do último estado desenhado, gerada a partir da semente dele (#30). Começa no chão sem blocos.
- **`debug`** liga a vista de debug; o F3 muda-o, pela `app.py`.
- **`_paths`:** o caminho que a IA planeia, que o debug desenha (#31). Chega pelo construtor, o mesmo objeto que a `app.py` dá à IA ([`ai.md`](ai.md)); sem ele, não há caminho para desenhar. **`_font`, `_clock`, `_clock_seconds` e `_clock_at`:** a letra do relógio, a imagem do último número desenhado, o segundo a que corresponde e o sítio onde se cola; só se refaz quando o segundo muda (`_draw_clock`, a seguir). O `pygame.font.init()` liga as letras e pode chamar-se outra vez sem mal, porque o desenho pode ser criado antes do `pygame.init()`.

### `palette` e `use_palette`: trocar as cores

**Problema:** um código do menu troca a paleta a meio do jogo, e as casas já pintadas na imagem guardada do chão estão nas cores antigas.

```python
    @property
    def palette(self) -> PaintPalette:
        return self._palette

    def use_palette(self, palette: PaintPalette) -> None:
        """Draw with `palette` from the next frame on: one new tile per ink, and the floor bare
        again, so the next frame paints every painted cell with the new tiles. Only the drawing
        changes; the state, and the other PC's drawing, stay as they were."""
        self._palette = palette
        self._tiles = tuple(ink_tile(ink.byte, palette) for ink in INKS)
        self._floor.fill(FLOOR_COLOUR)
        self._shown = bytes(CELLS)
```

- **Ladrilhos novos:** os três fazem-se outra vez com as cores da paleta. Continua a haver um por tinta, partilhado por todas as casas (Flyweight, P4 pp.8–11).
- **O chão volta a liso, e o `_shown` diz que está liso.** No frame seguinte, o `_paint_floor` compara o chão do estado com um chão liso e repinta todas as casas pintadas, já com os ladrilhos novos. Não é preciso outro código para repintar: é o mesmo caminho da revanche.
- Só se troca a paleta no menu principal, fora da partida, por isso a repintura inteira acontece no primeiro frame da partida seguinte, como numa partida nova.
- O `palette` deixa os testes perguntarem com que paleta o renderer está.

### `draw`: um frame

**Problema:** cada frame tem de desenhar tudo por camadas, de baixo para cima, para o que fica por cima tapar o que está por baixo: o chão, os blocos, a marca, as bolas, as gotas, os jogadores e o relógio.

```python
    def draw(self, surface: pygame.Surface, previous: PaintState, current: PaintState, alpha: float) -> None:
        self._paint_floor(current.floor)
        surface.blit(self._floor, (0, 0))
        self._draw_blocks(surface, current.seed)
        if self.debug:
            self._draw_grid(surface)
        if current.pickup is not None:
            self._draw_pickup(surface, current.pickup)
        colours = self._palette.players
        for ball in current.balls:
            radius = SHOTS.prototypes[ball.kind].ball_radius
            pygame.draw.circle(surface, SHADOW_COLOUR, (ball.x, ball.y), radius)
            pygame.draw.circle(surface, colours[ball.seat], (ball.x, ball.y - ball.z * BALL_LIFT), radius)
        for drop in current.drops:
            pygame.draw.circle(surface, SHADOW_COLOUR, (drop.x, drop.y), DROP_RADIUS)
            pygame.draw.circle(surface, colours[drop.seat], (drop.x, drop.y - drop.z * BALL_LIFT), DROP_RADIUS)
        for colour, before, after in zip(colours, previous.players, current.players):
            self._draw_player(surface, colour, before, after, alpha)
        self._draw_clock(surface, current.ticks_left)
```

- **As cores dos jogadores vêm da paleta** (`colours`), e não do `PLAYER_COLOURS`: um código do menu muda-as.

- **Por camadas, de baixo para cima:** o chão, os blocos, a grelha (só em debug), a marca no chão, as bolas, as gotas, os jogadores, o relógio. O HUD, com a percentagem de cada um, vem depois, por cima, desenhado pelo ecrã da partida ([`hud.md`](../../core/hud.md)).
- **As bolas:** a sombra no x e y do estado, e a bola acima dela, com o raio do seu tipo de disparo, lido do protótipo ([`shots.md`](shots.md)). Não se interpolam: as bolas aparecem e desaparecem, e o mesmo lugar do estado pode ter outra bola no tick seguinte. A 60 ticks por segundo não se nota.
- **As gotas** desenham-se como as bolas, mais pequenas: a sombra no x e y e a gota acima, pelo z. Também não se interpolam, pela mesma razão. Vêm em inteiros no estado, e um ponto de 3 píxeis não precisa de mais ([`state.md`](state.md)).
- **Os jogadores** desenham-se entre os dois últimos ticks, com o `alpha` (Double Buffer e interpolação, P4 p.23; ADR 0009).

### `_paint_floor`: só o que mudou

**Problema:** o chão tem 1200 casas e quase nunca muda de um frame para o seguinte; só se voltam a desenhar as casas cuja tinta mudou.

```python
    def _paint_floor(self, floor: bytes) -> None:
        if floor == self._shown:
            return
        for cell, (shown, now) in enumerate(zip(self._shown, floor)):
            if shown != now:
                row, column = divmod(cell, COLUMNS)
                self._floor.blit(self._tiles[now], (column * CELL_SIZE, row * CELL_SIZE))
        self._shown = floor
```

- **Igual? Nada a fazer.** Comparar duas filas de 1200 bytes é uma só chamada, feita em C, muito rápida. Na maior parte dos frames, o chão é o mesmo.
- **Diferente:** percorre as casas e desenha só as que mudaram, com o ladrilho partilhado da tinta nova (`blit` cola uma imagem noutra). `divmod` dá a linha e a coluna de uma vez.
- **Serve também a revanche:** uma partida nova começa com o chão limpo, diferente do mostrado, e as casas pintadas voltam à cor do chão.
- É uma cache, como a do texto do HUD; não vem dos slides.

### `_draw_player`: o jogador, a pontaria e o alvo

**Problema:** o jogador tem de aparecer entre dois ticks, sem saltos, com a pontaria, o anel do tipo de disparo apanhado e o alvo onde a bola cairia; este bloco desenha as quatro coisas.

```python
        x, y = lerp(before.x, after.x, alpha), lerp(before.y, after.y, alpha)
        reach = PLAYER_RADIUS + AIM_LENGTH
        tip = (x + reach * math.cos(after.aim), y + reach * math.sin(after.aim))
        pygame.draw.line(surface, colour, (x, y), tip, AIM_WIDTH)
        pygame.draw.circle(surface, colour, (x, y), PLAYER_RADIUS)
        if after.shot != USUAL_SHOT:
            ring = PLAYER_RADIUS + SHOT_RING_GAP
            pygame.draw.circle(surface, SHOTS.prototypes[after.shot].colour, (x, y), ring, SHOT_RING_WIDTH)
        if after.charge > 0.0 or self.debug:
            target_x, target_y = landing_point(after)
            target = (target_x + x - after.x, target_y + y - after.y)  # the ring slides with the player
            pygame.draw.circle(surface, colour, target, TARGET_RADIUS, TARGET_WIDTH)
            if after.charge >= FULL_CHARGE:
                pygame.draw.circle(surface, FULL_DOT_COLOUR, target, FULL_DOT_RADIUS)
```

- **A pontaria** é um risco que sai do jogador na direção do ângulo. Não se interpola, porque um ângulo que passa de π para −π daria uma volta inteira pelo meio.
- **O anel do tipo de tiro** (#29): quem tem um tipo apanhado, e não o tiro de sempre (`USUAL_SHOT`, [`state.md`](state.md)), leva um anel da cor desse tipo à volta. Quando o tipo acaba, o anel sai: é o par visual do som `POWERUP_ENDED` ([`sounds.md`](sounds.md)).
- **O alvo:** enquanto carrega, um anel onde a bola cairia se largasse agora (`landing_point`, [`simulation.md`](simulation.md)). É a sombra prevista de que o `design.md` fala: o jogador vê onde vai cair antes de largar. Em debug, aparece sempre.
- **A carga cheia** (#43, ADR 0057): com a carga em `FULL_CHARGE` (1, um segundo a segurar), um ponto claro enche o meio do anel. Segurar mais já não leva a bola mais longe, e o ponto diz isso. É o par visual do som `CHARGE_FULL` ([`sounds.md`](sounds.md)): os dois saem do mesmo `FULL_CHARGE` do estado, e nenhum sinal do jogo depende só do som (ADR 0055).
- **Porque um ponto e não outra coisa** (com a [UX] e a [ACESSIBILIDADE]): o jogador está a olhar para o anel enquanto aponta, por isso o sinal fica onde o olhar já está. Muda a forma, e não só a cor, e não pisca. Um anel mais grosso notava-se mal; um disco cheio parecia a marca de um pick-up, que também é um disco. Ajuda também quem joga com a carga por toques (`tap_to_charge`): sabe quando voltar a tocar.
- **Porque claro, e não da cor do jogador:** pelo contraste, que é a razão de uma pessoa com pouca visão o ver. Contraste é a diferença de luz entre duas cores, de 1:1 (iguais) a 21:1 (preto e branco). A regra 1.4.11 das WCAG pede 3:1 para um gráfico de que o jogador precisa. Da cor do jogador, o ponto ficava em 1,6 a 2,0:1 sobre a tinta, e no fim da partida o chão está quase todo pintado. A primeira versão era assim; a revisão independente mediu-o. Claro, fica em 5,6 a 13,2:1 sobre o chão nu e as duas tintas. O anel continua a dizer de quem é o alvo.

### `_draw_blocks`: os blocos da arena

**Problema:** o estado só traz a semente da arena, e o desenho tem de mostrar os blocos sem os gerar em cada frame.

```python
    def _draw_blocks(self, surface: pygame.Surface, seed: int) -> None:
        if seed != self._arena.seed:
            self._arena = generate_arena(seed)
        for block in self._arena.blocks:
            rect = (block.column * CELL_SIZE, block.row * CELL_SIZE, block.width * CELL_SIZE, block.height * CELL_SIZE)
            pygame.draw.rect(surface, BLOCK_COLOUR, rect)
            pygame.draw.rect(surface, BLOCK_EDGE_COLOUR, rect, BLOCK_EDGE_WIDTH)
```

- **Gera a arena só quando a semente muda:** a mesma semente dá sempre os mesmos blocos, em qualquer PC ([`arena.md`](arena.md)), por isso o desenho não precisa de os receber. Uma partida nova, com outra semente, gera outra; os frames seguintes usam a guardada. Gerar custa uns 50 µs, uma vez por partida.
- **Cada bloco** é um retângulo cheio com uma borda mais clara. É desenhado por código a partir da forma da física, como manda o `CLAUDE.md`: o que se vê é a hitbox.
- Os blocos ficam por cima do chão: as casas debaixo deles nunca se pintam, por isso não há tinta escondida.

### `_draw_pickup` e o anel do jogador

**Problema:** o jogador tem de ver no chão onde está a marca e que tipo de disparo dá; é um anel na cor desse tipo, feito com dois círculos, o de dentro na cor do chão.

```python
    def _draw_pickup(self, surface: pygame.Surface, pickup: PickupState) -> None:
        centre = (pickup.x, pickup.y)
        pygame.draw.circle(surface, SHOTS.prototypes[pickup.kind].colour, centre, PICKUP_RADIUS)
        pygame.draw.circle(surface, FLOOR_COLOUR, centre, PICKUP_RADIUS * PICKUP_CORE)
```

- **A marca no chão** é um anel na cor do seu tipo (dois círculos, o de dentro na cor do chão). A cor vem do `shots.json`.
- **No `_draw_player`**, quem tem um disparo apanhado (`shot` diferente de 0) ganha um anel dessa cor à volta. Assim, os dois jogadores veem quem tem o quê.

### `_draw_clock` e `_draw_grid`

- **O relógio:** os segundos inteiros que faltam, arredondados para cima, para mostrar 0 só no fim. O texto só se desenha outra vez quando o segundo muda: o `font.render` cria uma imagem nova a cada chamada, e assim cria uma por segundo, e não uma por frame.
- **A grelha, em debug:** as linhas entre as casas, para se ver que a tinta é uma grelha e não manchas redondas.
- **O caminho da IA, em debug** (#31): uma linha pelos centros das casas que cada IA ainda vai andar, na cor do lugar. É o A\* (P10 p.13) à vista: dá para ver o caminho a contornar os blocos e a encurtar à medida que a IA anda.

**Problema:** a IA planeia um caminho que ninguém vê; em debug, este bloco desenha-o como uma linha pelos centros das casas, na cor do lugar da IA.

```python
        if self._paths is None:
            return
        for colour, cells in zip(self._palette.players, self._paths.cells):
            if len(cells) > 1:
                points = [((cell % COLUMNS + 0.5) * CELL_SIZE, (cell // COLUMNS + 0.5) * CELL_SIZE) for cell in cells]
                pygame.draw.lines(surface, colour, False, points, PATH_WIDTH)
```

- `pygame.draw.lines` liga os pontos por ordem; o `False` diz que a linha não fecha (não volta do último ao primeiro). Um caminho de uma casa não tem linha.
- Fazer a lista dos pontos cria objetos em cada frame, mas só com o F3 ligado, que é para quem está a ver o debug.

## Números

Medido a 2026-11-30, a meio de uma partida IA contra IA, com o chão por mudar, numa superfície fora do ecrã: 89 a 91 µs por frame (o mais rápido de 5 × 2000 frames, em três corridas), 0,5% de um frame a 60 FPS.

Com as gotas (#25), lado a lado com a versão da #24, em três corridas alternadas: de 88–92 para 108–113 µs, 0,7% do frame. São dois círculos por gota, até 36 círculos a mais. Também com `python -m tools.measure_drops` ([`measure_drops.md`](../../../tools/measure_drops.md)).

O ponto da carga cheia (#43), medido a 2026-12-02 com um script à parte, três corridas alternadas, o mais rápido de 5 × 2000 frames, com um jogador a meia carga e com a carga cheia: 42,5 a 44,8 µs sem o ponto e 43,7 a 45,1 µs com ele, dentro do ruído. É um círculo a mais, só enquanto a carga está cheia.

## Matéria usada

| Tópico | Slides | No código |
|---|---|---|
| Double Buffer e interpolação | P4 p.23 | os jogadores entre `previous` e `current`; só lê estados |
| Balística: a sombra | ficha da UC | a sombra no x e y, a bola e a gota acima pelo z |
| Flyweight: um ladrilho por tinta, partilhado | P4 pp.8–11 | `ink_tile` e `_tiles` |
| PCG: a arena a partir da semente do estado | P10 | `_draw_blocks` |
| A\*: o caminho da IA à vista | P10 p.13 | `_draw_grid`, com o `AIPaths` |
| Prototype: o tamanho e a cor vêm do protótipo do tipo | P4 pp.15–17 | as bolas, a marca e o anel |
| Desenhar com pygame | PyGame 101 | `fill`, `blit`, `draw.circle`, `draw.line`, `font` |
| Representação multimédia: imagem e som do mesmo facto | ficha da UC | o ponto da carga cheia e o som `CHARGE_FULL` saem do mesmo `FULL_CHARGE` |
| NDFA: o que os códigos desbloqueiam | P5 pp.11–13 | `PALETTES` e `use_palette`, chamados quando o menu reconhece um código |

Fora dos slides: a cache do chão e do relógio; o contraste da WCAG 1.4.11 nas paletas.

## O que dizer na defesa

- "O desenho só lê o estado. O chão é uma imagem que fica de frame para frame; quando o estado traz um chão diferente, só as casas que mudaram se pintam outra vez."
- "Visto de cima, a altura vê-se pela sombra: a sombra está no x e y da bola, e a bola desenha-se acima dela, mais alto quanto mais alto voa."

## Perguntas que o docente pode fazer

1. **Porque não desenham as 1200 casas em cada frame?** Seriam 1200 chamadas de desenho por frame, para um chão que muda no máximo uma mancha por tick. Com a imagem guardada, a maior parte dos frames só compara duas filas de bytes.
2. **Porque é que as bolas não se interpolam?** O mesmo lugar do estado pode ter outra bola no tick seguinte, quando uma cai e outra sai. Interpolar misturava duas bolas.
3. **Como vê o jogador onde a bola vai cair?** Pelo anel do alvo, enquanto carrega: o ponto do `landing_point` com a carga desse momento.
4. **As gotas são um ECS na simulação. E no desenho?** O desenho lê as gotas do estado, como objetos `DropState`, porque é isso que vem pela rede ao outro PC. O ECS fica na simulação, onde as gotas nascem, voam e caem.
5. **Porque é que os salpicos não se desenham em cada casa?** Porque eram 4 círculos por casa, sempre iguais. O ladrilho faz-se uma vez por tinta e cola-se: medido, desenhar o chão inteiro passa de 5,3 ms para 2,2 ms, e os píxeis de 1875 KiB (um ladrilho por casa) para 4,7 KiB.
6. **Como é que o desenho sabe onde estão os blocos?** O estado leva a semente. O desenho gera a arena a partir dela, como a simulação, e guarda-a até a semente mudar. O outro PC faz o mesmo, sem nunca receber os blocos.
7. **Porque é que a carga cheia tem um ponto, se já tem um som?** Porque há quem jogue sem som, e o jogo não tem volume nem mudo. Cada som da Pinta tem um sinal que se vê: a bola, a tinta, a marca no chão, o anel do jogador. A carga cheia era o único sem sinal próprio, porque o anel só parava de andar. O ponto e o som saem do mesmo `FULL_CHARGE` (ADR 0057).
8. **Como é que um código troca as cores das casas já pintadas?** O `use_palette` faz os ladrilhos novos, pinta a imagem guardada do chão de liso e diz que o chão mostrado está liso. No frame seguinte, o `_paint_floor` vê todas as casas pintadas como mudadas e cola-lhes os ladrilhos novos. É o mesmo caminho de uma revanche.
9. **Porque é que a paleta não vai no estado?** Porque é só desenho. O estado diz de quem é cada casa, num byte; a cor desse byte é escolha de cada PC. Assim, o formato do estado e da rede não mudou com os códigos (ADR 0061).

Testes: [`tests/test_paint_renderer.py`](../../../tests/test_paint_renderer.md).
