# `party/minigames/hockey/renderer.py`

O desenho do hóquei em pygame. Lê os dois últimos estados do game loop e desenha entre eles, e nunca altera nenhum (regra do `CLAUDE.md`: o desenho lê o estado e não o muda). É o mesmo código com ou sem rede: no M2, o PC que não é anfitrião desenha os estados que recebe (ADR 0008). A arte não é avaliada; por agora o que se vê são as formas da física, a cores lisas.

## O código, bloco a bloco

### Importações e cores

```python
import pygame

from party.core.interpolation import lerp, lerp_angle
from party.minigames.hockey.data import Colour
from party.minigames.hockey.debug import HockeyDebugView
from party.minigames.hockey.obstacles import ARENA_OBSTACLES
from party.minigames.hockey.powerups import POWERUPS
from party.minigames.hockey.simulation import (
    ARENA_HEIGHT,
    ARENA_WIDTH,
    PADDLE_SHAPE,
    POWERUP_RADIUS,
    PUCK_RADIUS,
)
from party.minigames.hockey.state import NO_POWERUP, HockeyState, PaddleState
from party.physics.outline import Corner, place

BACKGROUND: Colour = (20, 24, 32)
CENTRE_LINE: Colour = (90, 100, 120)
CENTRE_LINE_WIDTH: int = 2
PUCK_COLOUR: Colour = (235, 235, 235)
PLAYER_COLOURS: tuple[Colour, Colour] = ((230, 80, 80), (80, 150, 230))
```

- É um dos dois ficheiros do hóquei que importam o pygame; o outro é o `debug.py`, que desenha o modo de debug. As regras e a física não o conhecem.
- `place` vem de `physics/outline.py` (`outline.md`): põe os cantos de uma forma no mundo, rodados. `Corner` é o tipo de cada canto, uma lista `[x, y]`.
- As medidas vêm da simulação (`ARENA_WIDTH`, `PUCK_RADIUS`, `PADDLE_SHAPE`) e os obstáculos do `obstacles.py` (`ARENA_OBSTACLES`, com o contorno, a cor, a posição e o ângulo de cada um): o que se desenha é exatamente o que a física usa, como pede o `design.md` ("o que se vê é a hitbox").
- `Colour` é um nome para o tipo "três inteiros RGB", só para os tipos se lerem melhor. Vem do `data.py`, onde se validam as cores dos ficheiros de dados (`data.md`).
- Cada jogador tem uma cor (vermelho e azul), a mesma em tudo o que é dele (`design.md`, paleta). Os obstáculos, que não são de ninguém, são cinzentos.

### `HockeyRenderer` e os cantos reutilizados

```python
class HockeyRenderer:
    """Draws between the last two states (the Double Buffer of the game loop, P4 p.23): `alpha` 0
    is the previous tick, 1 the current one, so motion is smooth at any frame rate. One world
    unit is one pixel; the paddles are drawn from the physics shape, so what you see is the hitbox.
    With `debug` on, the debug view draws the physics on top."""

    __slots__ = ("debug", "_corners", "_obstacles", "_debug_view")

    def __init__(self) -> None:
        self.debug: bool = False  # debug mode, switched by a key in app.py
        self._corners: list[Corner] = [[0.0, 0.0] for _ in PADDLE_SHAPE.points]  # reused
        self._obstacles: list[tuple[Colour, list[Corner]]] = []  # they never move: placed once
        for obstacle in ARENA_OBSTACLES:
            outline = [[0.0, 0.0] for _ in obstacle.kind.outline]
            place(obstacle.kind.outline, obstacle.x, obstacle.y, obstacle.angle, outline)
            self._obstacles.append((obstacle.kind.colour, outline))
        self._debug_view: HockeyDebugView = HockeyDebugView()
```

- `debug` é público, sem `_`: é a única coisa que quem está de fora (a `app.py`, com uma tecla) pode mudar. Começa desligado.
- O `_debug_view` é o desenho de debug (`debug.md`), criado uma vez.

- O desenho guarda uma lista com os 4 cantos do taco, criada uma vez. Em cada frame, os números lá dentro são reescritos em vez de se criar uma lista nova: a regra do `CLAUDE.md` pede que não se criem objetos a cada frame nos caminhos quentes.
- São listas e não tuplos porque se alteram no lugar. O `pygame.draw.polygon` aceita qualquer sequência de pares de números.
- Os obstáculos não se mexem, por isso os seus cantos no ecrã calculam-se uma vez, aqui: o contorno do tipo, rodado pelo ângulo e posto na posição do obstáculo (`place`, `outline.md`), com a cor do tipo. Em cada frame só se desenha.

### `draw`: um frame

```python
    def draw(
        self, surface: pygame.Surface, previous: HockeyState, current: HockeyState, alpha: float
    ) -> None:
        surface.fill(BACKGROUND)
        centre_x = ARENA_WIDTH / 2
        pygame.draw.line(surface, CENTRE_LINE, (centre_x, 0), (centre_x, ARENA_HEIGHT), CENTRE_LINE_WIDTH)
        for colour, outline in self._obstacles:
            pygame.draw.polygon(surface, colour, outline)
        if self.debug:
            self._debug_view.draw_static(surface)
        powerup = current.powerup
        if powerup.kind != NO_POWERUP:
            centre = (powerup.x, powerup.y)
            pygame.draw.circle(surface, POWERUPS.kinds[powerup.kind - 1].colour, centre, POWERUP_RADIUS)
            if self.debug:
                self._debug_view.draw_powerup(surface, centre)
        puck_x = lerp(previous.puck.x, current.puck.x, alpha)
        puck_y = lerp(previous.puck.y, current.puck.y, alpha)
        pygame.draw.circle(surface, PUCK_COLOUR, (puck_x, puck_y), PUCK_RADIUS)
        if self.debug:
            self._debug_view.draw_puck(surface, puck_x, puck_y, current.puck.vx, current.puck.vy)
        for before, after, colour in zip(previous.paddles, current.paddles, PLAYER_COLOURS):
            self._draw_paddle(surface, before, after, alpha, colour)
```

- O desenho recebe a superfície onde desenhar, os dois estados e o `alpha`, e não sabe nada do loop. Isto deixa medi-lo numa superfície fora do ecrã (ver `tools/measure_tick.md`).
- Primeiro apaga o frame anterior pintando o fundo, depois desenha a linha do meio, os obstáculos, o power-up, o disco e os tacos.
- O power-up desenha-se se houver um no estado atual, com a cor do seu tipo: o tipo k é o elemento k − 1 dos tipos do `powerups.json` (`powerups.md`). Não se interpola, porque não se mexe. No outro PC desenha-se igual, porque o tipo e a posição vêm no estado.
- Cada obstáculo desenha-se pelo contorno, de uma vez, com a cor do seu tipo: o `pygame.draw.polygon` aceita formas côncavas, como o L. O que se vê é a união das partes da física, ou seja, a hitbox.
- Com o `debug` ligado, cada peça ganha por cima o seu desenho de debug: as peças fixas logo a seguir aos obstáculos (com o hull e o corte entre as partes do L), o disco com a seta da velocidade, e cada taco logo a seguir a ser desenhado (abaixo). Com ele desligado, é só uma pergunta por peça, que não custa nada que se meça.
- A posição do disco é a interpolação entre o tick anterior e o atual: com `alpha` 0,25, o disco aparece a um quarto do caminho. É isto que deixa o movimento suave a qualquer ritmo de desenho (até 120 FPS, o limite da `app.py`), com a simulação a 60 (ver `loop.md`). Sem vsync pode haver tearing; o vsync fica por decidir.
- O desenho é feito na superfície da janela, que é o buffer de trás. Só aparece no ecrã com o `pygame.display.flip()` da `app.py`: o Double Buffer da P4 p.23 ao nível do ecrã.

### `_draw_paddle`: pôr o taco no sítio

```python
    def _draw_paddle(
        self, surface: pygame.Surface, before: PaddleState, after: PaddleState, alpha: float,
        colour: Colour,
    ) -> None:
        x = lerp(before.x, after.x, alpha)
        y = lerp(before.y, after.y, alpha)
        angle = lerp_angle(before.angle, after.angle, alpha)
        place(PADDLE_SHAPE.points, x, y, angle, self._corners)
        pygame.draw.polygon(surface, colour, self._corners)
        if self.debug:
            self._debug_view.draw_paddle(surface, self._corners)
```

- A posição e o ângulo do taco também se interpolam. O ângulo usa o `lerp_angle`, pelo caminho mais curto, para o taco não dar uma volta inteira ao passar os 180° (ver `interpolation.md`).
- O `place` (`outline.md`) roda cada canto da forma (em coordenadas do corpo) pelo ângulo e desloca-o para a posição do taco: a matriz de rotação 2D, x' = x·cos − y·sin, y' = x·sin + y·cos. A conta estava escrita aqui; passou para a física para o desenho de debug usar a mesma, e para se testar sem pygame.
- Com o `debug` ligado, o desenho de debug recebe os mesmos cantos, já interpolados, por isso o contorno verde e as normais coincidem com o taco desenhado.
- O pygame tem o eixo y a apontar para baixo, por isso um ângulo positivo roda no sentido dos ponteiros do relógio no ecrã. Para o jogo não importa, desde que a física e o desenho usem a mesma convenção, e usam.

## Números

Um frame desenhado (fundo, linha, disco e dois tacos), numa superfície de 800×600 fora do ecrã e sem o `flip`, demora **50 a 52,5 µs** (média de 2000 frames, `python -m tools.measure_tick`, a 2026-11-01; a 2026-10-31 deu 54,7 µs, e a diferença é ruído). Com o tick de 4,4 µs, o jogo inteiro usa menos de 0,4% de um frame a 60 FPS. O resto do tempo do frame passa-se à espera no `clock.tick`.

## Matéria usada

| Tópico | Slides | No código |
|---|---|---|
| Double Buffer | P4 p.23 | desenha-se entre `previous` e `current`; a superfície só aparece no `flip` |
| Game Loop: o render | P4 p.24 | `draw`, uma vez por frame |

Fora dos slides: a interpolação entre ticks, a matriz de rotação 2D, o eixo y do pygame para baixo.

## Perguntas que o docente pode fazer

1. **Porque é que o desenho recebe dois estados?** Para desenhar entre eles. O desenho vai até 120 FPS e a simulação a 60; sem interpolar, o disco parava em alguns frames e saltava noutros.
2. **O desenho pode alterar o estado?** Não: os estados são imutáveis, e o desenho só os lê. Isto deixa o mesmo desenho servir o anfitrião e o outro PC.
3. **Como é que se desenha um retângulo rodado?** Roda-se cada canto da forma da física com a matriz de rotação e desenha-se o polígono. Como a forma é a da física, o que se vê é a hitbox.
4. **Porque é que os cantos ficam guardados na classe?** Para não criar uma lista nova em cada frame: os números reescrevem-se no lugar.
5. **Quanto custa desenhar um frame?** 50 a 52,5 µs medidos, fora do ecrã e sem o `flip`.
