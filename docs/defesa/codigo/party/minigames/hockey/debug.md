# `party/minigames/hockey/debug.py`

**Em resumo:** quando se carrega no F3, o hóquei passa a mostrar por cima do jogo aquilo que a física "vê": o contorno de cada peça que choca (as hitboxes), o elástico à volta do L e o corte entre as suas duas partes, pequenas setas a apontar para fora de cada lado das peças fixas, uma seta que diz para onde o disco vai, e a grelha que a física usa para não comparar todas as peças com todas. Serve para encontrar erros e para mostrar a física na defesa.

## A ideia, sem código

Pensa no raio-X de um aeroporto: a mala é a mesma, mas vê-se o que está lá dentro. O modo de debug é o raio-X do jogo. Não inventa nada: desenha as mesmas formas, nas mesmas posições, que a física usa para os choques.

| Cor | O que é | Matéria |
|---|---|---|
| Verde | o contorno de cada forma da física (hitbox), incluindo o corte entre as partes do L | P6 p.12, decomposição |
| Amarelo | o hull do L, o elástico à volta dele | P6 p.11, convex hull |
| Magenta | as normais das arestas das paredes e dos obstáculos, setas a apontar para fora de cada lado | P6 p.15, os eixos do SAT |
| Azul-claro | a velocidade do disco: onde vai estar daqui a 0,1 s | P6 p.2, inércia |
| Laranja | a caixa (AABB) de cada corpo, a que a broad phase usa | P6 pp.6–8, AABB |
| Azul-acinzentado | as células da grelha onde há caixas; só os corpos na mesma célula vão à narrow phase | P6 pp.4–8, grelha uniforme |

![modo de debug](debug_frame.png)

Na imagem: as células ocupadas da grelha formam uma moldura nas bordas, onde estão as paredes, e pequenos blocos à volta de cada peça. O taco vermelho, redondo, acabou de bater no disco, que vai para a direita (a seta azul-clara). Os dois tacos têm o contorno verde e não têm setas: um círculo não tem arestas. No L vêem-se o hull amarelo e o corte verde entre a barra e o pé. Em baixo, as duas barras rodadas, com as normais rodadas com elas. As setas magenta nas bordas do ecrã são as normais das faces de dentro das paredes.

## O código, bloco a bloco

### Importações e constantes

**Problema:** o desenho de debug precisa das formas do hóquei, das contas da geometria, e de cores e medidas com nome.

```python
import pygame

from party.core.data import Colour
from party.minigames.hockey.obstacles import ARENA_OBSTACLES
from party.minigames.hockey.simulation import PADDLE_SHAPE, POWERUP_RADIUS, PUCK_RADIUS, WALLS
from party.minigames.hockey.state import HockeyState
from party.physics.body import Circle, Compound, Polygon
from party.physics.broadphase import UniformGrid
from party.physics.outline import Arrow, Corner, edge_normals, place
from party.physics.world import CELL_SIZE

BOX_COLOUR: Colour = (255, 150, 60)
CELL_COLOUR: Colour = (70, 90, 120)
HITBOX_COLOUR: Colour = (90, 255, 140)
HULL_COLOUR: Colour = (255, 210, 60)
NORMAL_COLOUR: Colour = (255, 90, 200)
VELOCITY_COLOUR: Colour = (90, 210, 255)
LINE_WIDTH: int = 1
NORMAL_LENGTH: float = 12.0  # world units: long enough to see, short enough not to clutter
VELOCITY_SECONDS: float = 0.1  # the velocity arrow ends where the puck will be this long from now
PUCK_SHAPE: Circle = Circle(PUCK_RADIUS)
```

- É dos poucos ficheiros que importam o pygame: só desenha. As contas (rodar cantos, calcular normais) vêm de `physics/outline.py`, em Python puro (`outline.md`).
- As formas vêm da simulação (o círculo do taco, o raio do disco e as paredes, `WALLS`, em `simulation.md`) e do `obstacles.py` (os obstáculos, `ARENA_OBSTACLES`, em `obstacles.md`). É por isso que o que se vê é exatamente o que choca.
- Cores vivas, que não existem no resto do jogo, para não se confundir o debug com o jogo. A da grelha é escura, para ficar por baixo do resto sem o tapar.
- A grelha é a mesma da física: a `UniformGrid` de `broadphase.py`, com o `CELL_SIZE` do `world.py` (`broadphase.md`, `world.md`). O `HockeyState` é o estado de um tick, de onde vêm as posições do disco e dos tacos.
- `PUCK_SHAPE` é o círculo do disco, com o raio da simulação, para a grelha calcular a caixa dele.

### `HockeyDebugView`: preparar o que não se mexe

**Problema:** as paredes e o L nunca se mexem; calcular os seus contornos e normais a cada frame era trabalho repetido.

```python
class HockeyDebugView:
    """Draws the hitboxes (each physics shape, outlined), the convex hull and the convex parts of
    the L (P6 pp.11-12), the outward edge normals that SAT tries (P6 p.15), the puck's velocity,
    and the broad phase: each box (AABB) and the cells of the uniform grid that hold one (P6
    pp.4-8). All of it comes from the geometry the physics uses, so what it shows is what
    collides. The static pieces never move, so their outlines and normals are worked out once."""

    __slots__ = ("_outlines", "_hulls", "_normals", "_grid")

    def __init__(self) -> None:
        self._grid: UniformGrid = UniformGrid(CELL_SIZE)  # the physics world's cell size
        self._outlines: list[list[Corner]] = []
        self._hulls: list[list[Corner]] = []
        self._normals: list[list[Arrow]] = []
        for wall, x, y in WALLS:
            self._add_static(wall, x, y, 0.0)
        for obstacle in ARENA_OBSTACLES:
            shape, x, y, angle = obstacle.kind.shape, obstacle.x, obstacle.y, obstacle.angle
            if isinstance(shape, Compound):
                self._hulls.append(_placed(shape.hull, x, y, angle))
                for part in shape.parts:
                    self._add_static(part, x, y, angle)
            else:
                self._add_static(shape, x, y, angle)
```

- Percorre as peças fixas uma vez, ao criar: primeiro as paredes, que não estão rodadas, e depois os obstáculos, cada um com o seu ângulo. Um `Compound` (o L) dá o hull, guardado à parte, e uma entrada por parte convexa; um `Polygon` (uma parede, uma barra) dá uma entrada.
- A vista tem a sua própria grelha, com o tamanho de célula do mundo. Não usa a do mundo porque o desenho só lê o `State` (ADR 0008): não tem acesso ao `PhysicsWorld`, que vive no anfitrião.
- Os tacos não precisam de nada preparado: são círculos, e um círculo desenha-se só com o centro e o raio. Quando o taco era um retângulo, havia aqui uma lista com as setas das 4 arestas, reescrita em cada frame.

**Problema:** cada peça fixa precisa dos seus cantos no mundo e das setas das suas normais, e, como a peça nunca se mexe, isso calcula-se uma só vez.

```python
    def _add_static(self, polygon: Polygon, x: float, y: float, angle: float) -> None:
        outline = _placed(polygon, x, y, angle)
        normals = _arrows(len(outline))
        edge_normals(outline, NORMAL_LENGTH, normals)
        self._outlines.append(outline)
        self._normals.append(normals)
```

- Para cada polígono fixo: os cantos no mundo (`_placed`, abaixo) e as normais das arestas, calculados de uma vez.

### `draw_broad_phase`: as caixas e a grelha

**Problema:** mostrar no ecrã a broad phase da física: a caixa de cada corpo e as células da grelha que têm caixas, tal como a física as vê.

```python
    def draw_broad_phase(self, surface: pygame.Surface, state: HockeyState) -> None:
        """The broad phase as the physics sees it when it looks for contacts on this tick (P6
        pp.4-8): the cells of the uniform grid that hold a box, and each body's box (AABB). Only
        bodies whose boxes share a cell go on to the narrow phase. The bodies are where the tick
        left them, not where the frame draws them between two ticks."""
        grid = self._grid
        grid.clear()
        for wall, x, y in WALLS:
            grid.add_shape(wall, x, y, 0.0, 0.0)
        for obstacle in ARENA_OBSTACLES:
            grid.add_shape(obstacle.kind.shape, obstacle.x, obstacle.y, obstacle.angle, 0.0)
        grid.add_shape(PUCK_SHAPE, state.puck.x, state.puck.y, 0.0, 0.0)
        for paddle in state.paddles:
            grid.add_shape(PADDLE_SHAPE, paddle.x, paddle.y, 0.0, 0.0)
        grid.find_pairs()
        size = grid.cell_size
        for column, row in grid.occupied_cells():
            pygame.draw.rect(surface, CELL_COLOUR, (column * size, row * size, size, size), LINE_WIDTH)
        min_x, min_y, max_x, max_y = grid.min_x, grid.min_y, grid.max_x, grid.max_y
        for i in range(grid.count):
            box = (min_x[i], min_y[i], max_x[i] - min_x[i], max_y[i] - min_y[i])
            pygame.draw.rect(surface, BOX_COLOUR, box, LINE_WIDTH)
```

- Enche a grelha com as mesmas formas que a física tem no mundo: as paredes, os obstáculos, o disco e os dois tacos, com o `add_shape` que o mundo usa (`broadphase.md`). As caixas não crescem (`reach` 0), como na procura de contactos.
- As posições do disco e dos tacos vêm do `State` do tick, e não das posições interpoladas do frame. A física só vê os ticks; desenhar a grelha a meio caminho mostrava células que a física nunca usou.
- O `find_pairs` enche as células; os pares não se usam aqui.
- Cada célula ocupada desenha-se como um quadrado: a célula (c, r) começa em (c × tamanho, r × tamanho). Cada caixa desenha-se como um retângulo, com o canto de cima à esquerda e a largura e a altura.
- Os corpos que partilham uma célula são os que a física manda para a narrow phase. No ecrã vê-se, por exemplo, que um taco no meio do seu campo não está na célula de nenhuma parede, e por isso a física nem pergunta se lhe toca.
- A grelha enche-se em cada frame, mas só com o debug ligado. Com 15 corpos é pouco trabalho.
- O `renderer.py` chama-a antes do `draw_static`, para as linhas da grelha ficarem por baixo das hitboxes.

### `draw_static`, `draw_paddle` e `draw_puck`: um frame

**Problema:** desenhar, por cima do jogo, as peças fixas, cada taco onde o desenho o pôs neste frame, e o disco.

```python
    def draw_static(self, surface: pygame.Surface) -> None:
        for hull in self._hulls:
            pygame.draw.polygon(surface, HULL_COLOUR, hull, LINE_WIDTH)
        for outline, normals in zip(self._outlines, self._normals):
            pygame.draw.polygon(surface, HITBOX_COLOUR, outline, LINE_WIDTH)
            _draw_arrows(surface, normals)

    def draw_paddle(self, surface: pygame.Surface, x: float, y: float) -> None:
        """The paddle's outline where the renderer put it this frame. A circle has no edges, so no
        edge normals: against a polygon, the normal comes from the polygon's closest point to the
        centre (collision.py)."""
        pygame.draw.circle(surface, HITBOX_COLOUR, (x, y), PADDLE_SHAPE.radius, LINE_WIDTH)

    def draw_powerup(self, surface: pygame.Surface, centre: tuple[float, float]) -> None:
        """Where the puck takes the power-up: its centre within the two radii added together."""
        pygame.draw.circle(surface, HITBOX_COLOUR, centre, POWERUP_RADIUS + PUCK_RADIUS, LINE_WIDTH)

    def draw_puck(self, surface: pygame.Surface, x: float, y: float, vx: float, vy: float) -> None:
        """The puck's outline and an arrow to where it will be in VELOCITY_SECONDS."""
        pygame.draw.circle(surface, HITBOX_COLOUR, (x, y), PUCK_RADIUS, LINE_WIDTH)
        ahead = (x + vx * VELOCITY_SECONDS, y + vy * VELOCITY_SECONDS)
        pygame.draw.line(surface, VELOCITY_COLOUR, (x, y), ahead, LINE_WIDTH)
```

- O último argumento do `pygame.draw.polygon` e do `pygame.draw.circle`, a largura, faz o pygame desenhar só o contorno em vez de pintar por dentro.
- `draw_static` desenha o hull a amarelo e cada parte a verde, com as normais. Duas partes encostadas têm uma aresta em comum: é o corte da decomposição, que se vê a verde.
- `draw_paddle` recebe o centro que o `renderer.py` acabou de interpolar para desenhar o taco, por isso o contorno coincide com o taco desenhado. Desenha o círculo com o raio da forma da física.
- O taco não tem setas magenta. Um círculo não tem arestas, por isso não tem normais de arestas. Contra uma parede, a física tira a normal do ponto da parede mais perto do centro do círculo (`collision.md`). Contra o disco, a normal é a linha de centro a centro.
- `draw_powerup` desenha um anel à volta do power-up, com o raio do power-up mais o do disco: se o centro do disco entrar no anel, apanha-o (`simulation.md`). O power-up não é um corpo da física, por isso a sua "hitbox" é esta distância.
- `draw_puck` desenha o contorno do disco e uma seta até onde ele estará daqui a 0,1 s, se nada lhe tocar (posição + velocidade × tempo, a 1.ª lei de Newton). A velocidade vem do `State` do tick atual.
- Quem decide quando chamar estas funções é o `renderer.py`, só com o `debug` ligado.

### `_placed`, `_arrows` e `_draw_arrows`

**Problema:** três pequenas tarefas que se repetem: pôr um polígono fixo no mundo, criar listas de setas, e desenhá-las.

```python
def _placed(polygon: Polygon, x: float, y: float, angle: float) -> list[Corner]:
    corners = [[0.0, 0.0] for _ in polygon.points]
    place(polygon.points, x, y, angle, corners)
    return corners


def _arrows(count: int) -> list[Arrow]:
    return [[0.0, 0.0, 0.0, 0.0] for _ in range(count)]


def _draw_arrows(surface: pygame.Surface, arrows: list[Arrow]) -> None:
    for from_x, from_y, to_x, to_y in arrows:
        pygame.draw.line(surface, NORMAL_COLOUR, (from_x, from_y), (to_x, to_y), LINE_WIDTH)
```

- `_placed` cria a lista de cantos e põe-nos no mundo, rodados pelo ângulo da peça (as barras estão rodadas, as paredes não). Só corre ao criar a vista.
- `_arrows` cria uma lista de setas a zero, para ser preenchida.
- `_draw_arrows` desenha cada seta como uma linha.

## Números

Um frame desenhado numa superfície de 800×600, fora do ecrã, medido a 2026-11-02 (o melhor de 5 × 2000 frames): **~100 µs com o debug desligado**, como antes desta tarefa, e **~170 µs com ele ligado**, cerca de 1% de um frame a 60 FPS.

## Matéria usada

| Tópico | Slides | No código |
|---|---|---|
| Convex hull | P6 p.11 | o hull do L, a amarelo |
| Decomposição convexa | P6 p.12 | as partes do L, a verde, com o corte entre elas |
| Normais das arestas como eixos do SAT | P6 p.15 | as setas magenta |
| 1.ª lei de Newton | P6 p.2 | a seta da velocidade: sem forças, o disco segue em linha reta |
| AABB | P6 pp.6–8 | as caixas a laranja, em `draw_broad_phase` |
| Broad phase com grelha uniforme | P6 pp.4–8 | as células ocupadas, em `draw_broad_phase` |

Fora dos slides: desenhar só o contorno com a largura do pygame; preparar uma vez o que não se mexe.

## O que dizer na defesa

- "O modo de debug desenha a física com as mesmas formas que ela usa nos choques: as hitboxes, o hull e as partes do L, e as normais das arestas, que são os eixos do SAT."
- "Também mostra a broad phase: a AABB de cada corpo e as células da grelha onde há caixas. Só os corpos que partilham uma célula vão à narrow phase."
- "É uma vista por cima do desenho normal: lê o mesmo `State`, não mexe no jogo, e com ele desligado não custa nada."

## Perguntas que o docente pode fazer

1. **O que mostra o modo de debug?** As hitboxes, o hull do L e o corte entre as partes, as normais das arestas, a velocidade do disco, e a broad phase: as caixas (AABB) e as células ocupadas da grelha.
2. **Porque é que os tacos não têm normais?** São círculos, e um círculo não tem arestas. A normal de um choque com um círculo vem do ponto mais perto (contra um polígono) ou da linha entre os centros (contra outro círculo), e muda com a posição. Por isso não há uma normal fixa para desenhar.
3. **Porque não mostra as normais dos choques?** O desenho só lê o `State` (ADR 0008), e o `State` não traz os contactos. Pô-los lá mandava-os pela rede só por causa de uma ferramenta de desenvolvimento (ADR 0016).
4. **Como sabem que o que se vê é o que choca?** As formas desenhadas são as mesmas que a física usa: o `PADDLE_SHAPE` (um círculo), o raio do disco e as `WALLS` da simulação e os `ARENA_OBSTACLES` do `obstacles.py`.
5. **Quanto custa?** Desligado, nada que se meça; ligado, cerca de 70 µs por frame.
6. **A grelha desenhada é a mesma da física?** É a mesma classe, com o mesmo tamanho de célula e as mesmas formas nas posições do tick. Não é o mesmo objeto, porque o desenho não tem acesso ao mundo da física, só ao `State`.
7. **Porque é que as paredes ocupam tantas células?** Porque são grandes: a parede de cima tem 1000 de comprido e 100 de espessura, e cobre 17 × 3 = 51 células de 64. Isso não custa pares, porque duas paredes são estáticas e não se testam uma contra a outra.
