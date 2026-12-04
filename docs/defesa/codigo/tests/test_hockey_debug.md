# `tests/test_hockey_debug.py`

**Em resumo:** estes testes desenham um frame do hóquei numa imagem fora do ecrã, com e sem o modo de debug, e olham para a cor de pixels escolhidos: o elástico do L, o corte entre as suas partes, o contorno verde de um taco, a caixa laranja à volta dele e a célula da grelha onde está têm de aparecer com o debug ligado e não aparecer com ele desligado.

Os testes de `party/minigames/hockey/debug.py`, através do `HockeyRenderer`. Comando: `python -m unittest tests.test_hockey_debug`, na raiz e com o `.venv` ativo ([bases: Testes com unittest](../../bases.md#testes-com-unittest)). São 5 testes. Usam o pygame, mas sem janela: desenham numa `pygame.Surface` na memória.

## O código, bloco a bloco

### Constantes: onde olhar

**Problema:** os pixels a verificar saem das medidas do hóquei, para o teste continuar certo se as medidas mudarem.

```python
NEAR: int = 1  # pixels around a point where a one pixel line may land
L_PIECE: Obstacle = next(obstacle for obstacle in ARENA_OBSTACLES if obstacle.kind.name == "l_piece")
L_OUTLINE: tuple[Point, ...] = L_PIECE.kind.outline  # from the top left corner, going round to the right
BAR_RIGHT: float = L_OUTLINE[1][0]
FOOT_TOP: float = L_OUTLINE[2][1]
FOOT_END: float = L_OUTLINE[3][0]
L_BOTTOM: float = L_OUTLINE[4][1]
L_HULL_MIDDLE: tuple[int, int] = (  # the middle of the hull's slanted edge, over the L's inner corner
    round(L_PIECE.x + (BAR_RIGHT + FOOT_END) / 2), round(L_PIECE.y + FOOT_TOP / 2),
)
L_CUT_POINT: tuple[int, int] = (round(L_PIECE.x + BAR_RIGHT), round(L_PIECE.y + (FOOT_TOP + L_BOTTOM) / 2))
PADDLE_EDGE_POINT: tuple[int, int] = (  # the rightmost point of the left paddle's circle
    round(PADDLE_START_INSET + PADDLE_RADIUS) - 1, round(ARENA_HEIGHT / 2),
)
```

- O L vem do `obstacles.json`: procura-se o obstáculo do tipo `l_piece`, e as medidas tiram-se do seu contorno, que começa no canto de cima à esquerda e dá a volta pela direita (o lado direito da barra, o topo do pé, a ponta do pé, o fundo). Assim o teste continua certo se o L mudar de sítio ou de medidas no ficheiro.
- `L_HULL_MIDDLE` é o meio do lado inclinado do hull, a reta que tapa o canto de dentro do L: do topo do lado direito da barra até à ponta de cima do pé.
- `L_CUT_POINT` fica no corte entre a barra e o pé, a meio da altura do pé.
- `PADDLE_EDGE_POINT` é o ponto mais à direita do círculo do taco esquerdo, na posição inicial: o centro mais o raio. O `- 1` é porque o pygame desenha o contorno de um círculo para dentro do raio. Antes, quando o taco era um retângulo, este ponto ficava a meio de uma seta magenta (uma normal de aresta). Um círculo não tem arestas, por isso o teste passou a procurar o contorno verde.
- Uma linha de 1 pixel pode cair um pixel ao lado do ponto calculado, por arredondamento. Por isso procura-se a cor num quadrado de 3 × 3 pixels (`NEAR`).

Mais dois pontos, para a broad phase (P6 pp.4–8, ADR 0044):

**Problema:** a caixa do taco e a célula da grelha só se veem se o teste souber onde olhar, por isso precisa de dois pontos onde apenas essas linhas podem estar pintadas.

```python
PADDLE_BOX_CORNER: tuple[int, int] = (  # the top left corner of the left paddle's box, outside its circle
    round(PADDLE_START_INSET - PADDLE_RADIUS), round(ARENA_HEIGHT / 2 - PADDLE_RADIUS),
)
PADDLE_CELL_TOP: tuple[int, int] = (  # on the top edge of the grid cell that holds that corner
    PADDLE_BOX_CORNER[0] + 4, int(PADDLE_BOX_CORNER[1] // CELL_SIZE * CELL_SIZE),
)
```

- `PADDLE_BOX_CORNER` é o canto de cima à esquerda da caixa (AABB) do taco esquerdo: o centro menos o raio, nos dois eixos. Fica fora do círculo, por isso aí só a caixa pinta.
- `PADDLE_CELL_TOP` fica na aresta de cima da célula da grelha que tem esse canto. O `// CELL_SIZE * CELL_SIZE` arredonda o y para baixo, para o múltiplo de 64 mais perto: é onde começa a célula. Os `+ 4` afastam o ponto do canto da caixa, para não apanhar a linha laranja.
- O `CELL_SIZE` vem do `world.py`, o mesmo que o desenho usa: se o tamanho da célula mudar, o teste segue-o.

### Auxiliares: desenhar e procurar uma cor

**Problema:** desenhar um frame sem janela e saber se uma cor aparece perto de um ponto.

```python
def _frame(debug: bool) -> pygame.Surface:
    surface = pygame.Surface((int(ARENA_WIDTH), int(ARENA_HEIGHT)))
    renderer = HockeyRenderer()
    renderer.debug = debug
    state = HockeySimulation().initial_state()
    renderer.draw(surface, state, state, 1.0)
    return surface


def _colour_near(surface: pygame.Surface, point: tuple[int, int], colour: tuple[int, int, int]) -> bool:
    x, y = point
    return any(
        tuple(surface.get_at((x + dx, y + dy)))[:3] == colour
        for dx in range(-NEAR, NEAR + 1)
        for dy in range(-NEAR, NEAR + 1)
    )
```

- `_frame` desenha o estado inicial do hóquei numa superfície do tamanho da pista, com o debug ligado ou desligado. O mesmo estado como anterior e atual, com `alpha` 1, dá um frame sem interpolação.
- `_colour_near` lê os pixels à volta do ponto (`get_at` devolve a cor com transparência; o `[:3]` fica com o vermelho, o verde e o azul) e diz se algum tem a cor pedida.

### Os testes

**Problema:** confirmar que o debug mostra o hull, o corte e a hitbox do taco, e que sem ele nada disso aparece.

```python
    def test_the_hull_of_the_l_shows_only_in_debug_mode(self) -> None:
        self.assertTrue(_colour_near(_frame(True), L_HULL_MIDDLE, HULL_COLOUR))
        self.assertFalse(_colour_near(_frame(False), L_HULL_MIDDLE, HULL_COLOUR))

    def test_the_cut_between_the_two_parts_of_the_l_shows_only_in_debug_mode(self) -> None:
        self.assertTrue(_colour_near(_frame(True), L_CUT_POINT, HITBOX_COLOUR))
        self.assertFalse(_colour_near(_frame(False), L_CUT_POINT, HITBOX_COLOUR))

    def test_the_hitbox_of_a_paddle_shows_only_in_debug_mode(self) -> None:
        self.assertTrue(_colour_near(_frame(True), PADDLE_EDGE_POINT, HITBOX_COLOUR))
        self.assertFalse(_colour_near(_frame(False), PADDLE_EDGE_POINT, HITBOX_COLOUR))
```

- Cada teste tem as duas metades: com o debug, a cor está lá; sem ele, não. A segunda metade garante que o teste não passa por a cor existir no jogo por outra razão.
- No teste do taco, sem debug, o ponto tem a cor do taco (vermelho); com debug, o contorno verde fica por cima.
- O corte entre as partes é o mais interessante: sem debug, o L pinta-se de uma vez, pelo contorno, e o corte não se vê. Com debug, cada parte da decomposição tem o seu contorno, e o corte aparece.

**Problema:** a caixa e a célula da broad phase são linhas de depuração, e só podem aparecer com o debug ligado, senão o jogador via-as no jogo.

```python
    def test_the_box_of_a_paddle_shows_only_in_debug_mode(self) -> None:
        self.assertTrue(_colour_near(_frame(True), PADDLE_BOX_CORNER, BOX_COLOUR))
        self.assertFalse(_colour_near(_frame(False), PADDLE_BOX_CORNER, BOX_COLOUR))

    def test_the_grid_cell_round_a_paddle_shows_only_in_debug_mode(self) -> None:
        self.assertTrue(_colour_near(_frame(True), PADDLE_CELL_TOP, CELL_COLOUR))
        self.assertFalse(_colour_near(_frame(False), PADDLE_CELL_TOP, CELL_COLOUR))
```

- Os dois testes da broad phase seguem o mesmo molde: a caixa laranja no canto da AABB do taco, e a linha azul da célula ocupada, só com o debug.
- É o «Feita quando» da #26: a grelha aparece no modo de debug.

## O que dizer na defesa

- "O desenho de debug testa-se desenhando numa imagem na memória e lendo pixels: o hull, o corte do L, o contorno do taco, a sua caixa e a célula da grelha aparecem só com o debug ligado."

## Perguntas que o docente pode fazer

1. **Como se testa um desenho?** Desenha-se numa superfície fora do ecrã e verifica-se a cor de pixels escolhidos a partir das medidas do jogo.
2. **Porque procuram num quadrado de 3 × 3 e não num pixel só?** Uma linha de 1 pixel pode cair ao lado do ponto calculado, por arredondamento.
3. **Porque é que cada teste também desenha sem debug?** Para provar que a cor vem do debug, e não de outra coisa que já estivesse naquele sítio.
