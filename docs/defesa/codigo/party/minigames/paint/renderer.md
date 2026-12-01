# `party/minigames/paint/renderer.py`

**Em resumo:** desenha a Pinta a partir do estado: o chão pintado, as bolas no ar com a sua sombra, os dois jogadores com a pontaria, o ponto onde o disparo vai cair enquanto se carrega, e os segundos que faltam. Só lê o estado; nunca o muda.

## A ideia, sem código

Pensa num quadro de giz onde vais pintando quadrados. Não apagas o quadro inteiro a cada minuto para o desenhar outra vez: só pintas os quadrados que mudaram. Os jogadores e as bolas, que se mexem sempre, desenhas por cima, de novo a cada frame.

## O código, bloco a bloco

### Constantes

```python
FLOOR_COLOUR: Colour = (40, 42, 48)
# as in the hockey: each player's colour in everything of theirs
PLAYER_COLOURS: tuple[Colour, Colour] = ((230, 80, 80), (80, 150, 230))
PAINT_COLOURS: tuple[Colour, Colour, Colour] = (FLOOR_COLOUR, (150, 55, 55), (50, 100, 160))  # by the floor's byte
...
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
- **`SPECKLE_SHADE`, `SPECKLE_RADIUS` e `SPECKLES`:** os salpicos de cada ladrilho de tinta: 75% da cor, 2 píxeis de raio, em quatro sítios fixos dentro da casa, longe do centro. O centro fica na cor da tinta.
- **`SHOT_RING_GAP`, `SHOT_RING_WIDTH` e `PICKUP_CORE`** (#29): o anel à volta do jogador que tem um disparo apanhado, 4 píxeis fora dele e com 2 de largura; e a marca no chão, um disco com o meio da cor do chão (metade do raio).
- **`DROP_RADIUS`:** a gota não tem tamanho nas regras (não choca com nada), por isso o raio é só do desenho: um ponto de 3 píxeis.

### `ink_tile`: o ladrilho de uma tinta

**Problema:** a tinta tem salpicos, e desenhá-los em cada casa, de cada vez, seria repetir o mesmo desenho centenas de vezes.

```python
def ink_tile(byte: int) -> pygame.Surface:
    size = int(CELL_SIZE)
    tile = pygame.Surface((size, size))
    colour = PAINT_COLOURS[byte]
    tile.fill(colour)
    if INKS[byte].owner is not None:
        speckle = tuple(int(channel * SPECKLE_SHADE) for channel in colour)
        for spot in SPECKLES:
            pygame.draw.circle(tile, speckle, spot, SPECKLE_RADIUS)
    return tile
```

- Faz a imagem de uma casa de uma tinta: a cor e, se a tinta tem dono, quatro salpicos mais escuros. O chão limpo fica liso.
- **É o objeto partilhado do Flyweight** (P4 pp.8–11): faz-se um por tinta, no `__init__`, e todas as casas dessa tinta desenham-se com ele. É a textura da árvore do slide p.10, que todas as árvores partilham.
- É público porque a ferramenta `measure_floor` o usa para medir a versão sem partilha ([`measure_floor.md`](../../../tools/measure_floor.md)).

### `__init__`: o chão guardado

**Problema:** pintar 1200 casas em cada frame seria trabalho repetido; o chão muda no máximo uma mancha por tick.

```python
    def __init__(self, paths: AIPaths | None = None) -> None:
        self.debug: bool = False  # debug mode, switched by a key in app.py
        self._paths: AIPaths | None = paths
        self._tiles: tuple[pygame.Surface, ...] = tuple(ink_tile(ink.byte) for ink in INKS)  # by the floor's byte
        self._floor: pygame.Surface = pygame.Surface((int(ARENA_WIDTH), int(ARENA_HEIGHT)))
        self._floor.fill(FLOOR_COLOUR)
        self._shown: bytes = bytes(CELLS)  # the floor `_floor` shows
        self._arena: Arena = generate_arena(OPEN_SEED)  # the last state's arena, made again only when its seed changes
        ...
```

- **`_floor`** é uma imagem do chão que vive de frame para frame. **`_shown`** é o chão que essa imagem mostra.
- **`_tiles`:** os três ladrilhos, um por tinta, pela ordem do byte.
- **`_arena`:** a arena do último estado desenhado, gerada a partir da semente dele (#30). Começa no chão sem blocos.
- **`debug`** liga a vista de debug; o F3 muda-o, pela `app.py`.
- **`_paths`:** o caminho que a IA planeia, que o debug desenha (#31). Chega pelo construtor, o mesmo objeto que a `app.py` dá à IA ([`ai.md`](ai.md)); sem ele, não há caminho para desenhar.

### `draw`: um frame

```python
    def draw(self, surface: pygame.Surface, previous: PaintState, current: PaintState, alpha: float) -> None:
        self._paint_floor(current.floor)
        surface.blit(self._floor, (0, 0))
        self._draw_blocks(surface, current.seed)
        if self.debug:
            self._draw_grid(surface)
        if current.pickup is not None:
            self._draw_pickup(surface, current.pickup)
        for ball in current.balls:
            radius = SHOTS.prototypes[ball.kind].ball_radius
            pygame.draw.circle(surface, SHADOW_COLOUR, (ball.x, ball.y), radius)
            pygame.draw.circle(surface, PLAYER_COLOURS[ball.seat], (ball.x, ball.y - ball.z * BALL_LIFT), radius)
        for drop in current.drops:
            pygame.draw.circle(surface, SHADOW_COLOUR, (drop.x, drop.y), DROP_RADIUS)
            pygame.draw.circle(surface, PLAYER_COLOURS[drop.seat], (drop.x, drop.y - drop.z * BALL_LIFT), DROP_RADIUS)
        for colour, before, after in zip(PLAYER_COLOURS, previous.players, current.players):
            self._draw_player(surface, colour, before, after, alpha)
        self._draw_clock(surface, current.ticks_left)
```

- **Por camadas, de baixo para cima:** o chão, os blocos, a grelha (só em debug), a marca no chão, as bolas, as gotas, os jogadores, o relógio. O HUD, com a percentagem de cada um, vem depois, por cima, desenhado pelo ecrã da partida ([`hud.md`](../../core/hud.md)).
- **As bolas:** a sombra no x e y do estado, e a bola acima dela, com o raio do seu tipo de disparo, lido do protótipo ([`shots.md`](shots.md)). Não se interpolam: as bolas aparecem e desaparecem, e o mesmo lugar do estado pode ter outra bola no tick seguinte. A 60 ticks por segundo não se nota.
- **As gotas** desenham-se como as bolas, mais pequenas: a sombra no x e y e a gota acima, pelo z. Também não se interpolam, pela mesma razão. Vêm em inteiros no estado, e um ponto de 3 píxeis não precisa de mais ([`state.md`](state.md)).
- **Os jogadores** desenham-se entre os dois últimos ticks, com o `alpha` (Double Buffer e interpolação, P4 p.23; ADR 0009).

### `_paint_floor`: só o que mudou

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

```python
        x, y = lerp(before.x, after.x, alpha), lerp(before.y, after.y, alpha)
        reach = PLAYER_RADIUS + AIM_LENGTH
        tip = (x + reach * math.cos(after.aim), y + reach * math.sin(after.aim))
        pygame.draw.line(surface, colour, (x, y), tip, AIM_WIDTH)
        pygame.draw.circle(surface, colour, (x, y), PLAYER_RADIUS)
        if after.charge > 0.0 or self.debug:
            target_x, target_y = landing_point(after)
            target = (target_x + x - after.x, target_y + y - after.y)  # the ring slides with the player
            pygame.draw.circle(surface, colour, target, TARGET_RADIUS, TARGET_WIDTH)
```

- **A pontaria** é um risco que sai do jogador na direção do ângulo. Não se interpola, porque um ângulo que passa de π para −π daria uma volta inteira pelo meio.
- **O alvo:** enquanto carrega, um anel onde a bola cairia se largasse agora (`landing_point`, [`simulation.md`](simulation.md)). É a sombra prevista de que o `design.md` fala: o jogador vê onde vai cair antes de largar. Em debug, aparece sempre.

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

```python
        if self._paths is None:
            return
        for colour, cells in zip(PLAYER_COLOURS, self._paths.cells):
            if len(cells) > 1:
                points = [((cell % COLUMNS + 0.5) * CELL_SIZE, (cell // COLUMNS + 0.5) * CELL_SIZE) for cell in cells]
                pygame.draw.lines(surface, colour, False, points, PATH_WIDTH)
```

- `pygame.draw.lines` liga os pontos por ordem; o `False` diz que a linha não fecha (não volta do último ao primeiro). Um caminho de uma casa não tem linha.
- Fazer a lista dos pontos cria objetos em cada frame, mas só com o F3 ligado, que é para quem está a ver o debug.

## Números

Medido a 2026-11-30, a meio de uma partida IA contra IA, com o chão por mudar, numa superfície fora do ecrã: 89 a 91 µs por frame (o mais rápido de 5 × 2000 frames, em três corridas), 0,5% de um frame a 60 FPS.

Com as gotas (#25), lado a lado com a versão da #24, em três corridas alternadas: de 88–92 para 108–113 µs, 0,7% do frame. São dois círculos por gota, até 36 círculos a mais. Também com `python -m tools.measure_drops` ([`measure_drops.md`](../../../tools/measure_drops.md)).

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

Fora dos slides: a cache do chão e do relógio.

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

Testes: [`tests/test_paint_renderer.py`](../../../tests/test_paint_renderer.md).
