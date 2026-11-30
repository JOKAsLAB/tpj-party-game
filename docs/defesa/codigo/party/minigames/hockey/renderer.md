# `party/minigames/hockey/renderer.py`

O desenho do hóquei em pygame. Lê os dois últimos estados do game loop e desenha entre eles, e nunca altera nenhum (regra do `CLAUDE.md`: o desenho lê o estado e não o muda). É o mesmo código com ou sem rede: no M2, o PC que não é anfitrião desenha os estados que recebe (ADR 0008). A arte não é avaliada; por agora o que se vê são as formas da física, a cores lisas. A janela tem o tamanho da arena, por isso um disco dentro de uma baliza fica fora do ecrã: as bocas das balizas pintam-se nas bordas, e a pausa depois de um golo diz-se com «GOLO» ao centro. O marcador e a frase do fim são do HUD, que se desenha por cima ([`hud.md`](../../core/hud.md)).

## O código, bloco a bloco

### Importações e cores

```python
import pygame

from party.core.interpolation import lerp
from party.core.state import Outcome
from party.core.data import Colour
from party.minigames.hockey.debug import HockeyDebugView
from party.minigames.hockey.obstacles import ARENA_OBSTACLES
from party.minigames.hockey.powerups import POWERUPS
from party.minigames.hockey.simulation import (
    ARENA_HEIGHT,
    ARENA_WIDTH,
    GOAL_TOP,
    GOAL_WIDTH,
    PADDLE_SHAPE,
    POWERUP_RADIUS,
    PUCK_RADIUS,
    goal_holding_puck,
)
from party.minigames.hockey.state import NO_POWERUP, HockeyEvent, HockeyState, PaddleState
from party.physics.outline import Corner, place


BACKGROUND: Colour = (20, 24, 32)
CENTRE_LINE: Colour = (90, 100, 120)
CENTRE_LINE_WIDTH: int = 2
PUCK_COLOUR: Colour = (235, 235, 235)
PLAYER_COLOURS: tuple[Colour, Colour] = ((230, 80, 80), (80, 150, 230))
GOAL_MARK_WIDTH: int = 6  # pixels of each goal's mouth painted along its edge, in its defender's colour
GOAL_TEXT: str = "GOLO"
GOAL_TEXT_SIZE: int = 120  # pixels: the default font's height, big enough to read from the sofa
GOAL_TEXT_COLOUR: Colour = (245, 245, 245)
```

- É um dos dois ficheiros do hóquei que importam o pygame; o outro é o `debug.py`, que desenha o modo de debug. As regras e a física não o conhecem.
- `place` vem de `physics/outline.py` (`outline.md`): põe os cantos de uma forma no mundo, rodados. Hoje só os obstáculos o usam. `Corner` é o tipo de cada canto, uma lista `[x, y]`.
- As medidas vêm da simulação (`ARENA_WIDTH`, `PUCK_RADIUS`, `PADDLE_SHAPE`, o círculo do taco) e os obstáculos do `obstacles.py` (`ARENA_OBSTACLES`, com o contorno, a cor, a posição e o ângulo de cada um): o que se desenha é exatamente o que a física usa, como pede o `design.md` ("o que se vê é a hitbox").
- `Colour` é um nome para o tipo "três inteiros RGB", só para os tipos se lerem melhor. Vem do `data.py`, onde se validam as cores dos ficheiros de dados ([`data.md`](../../core/data.md)).
- Cada jogador tem uma cor (vermelho e azul), a mesma em tudo o que é dele (`design.md`, paleta). Os obstáculos, que não são de ninguém, são cinzentos.
- Da simulação vêm também as medidas das balizas (`GOAL_TOP`, onde começa cada boca, e `GOAL_WIDTH`, a largura) e a função `goal_holding_puck`, que diz em que baliza está o disco inteiro (`simulation.md`). O desenho usa a mesma regra do golo que a simulação, sem a repetir.
- `GOAL_MARK_WIDTH` é a largura da faixa que marca cada boca na borda do ecrã, com a cor de quem a defende: vermelha à esquerda, azul à direita. A posição também diz de quem é a baliza, por isso a cor não é a única pista.
- `GOAL_TEXT` é a palavra da pausa depois de um golo, grande (`GOAL_TEXT_SIZE`, 120 píxeis de altura) para se ler de longe. O texto está em português, porque é o que os jogadores leem.

### `HockeyRenderer`: o que se prepara uma vez

```python
class HockeyRenderer:
    """Draws between the last two states (the Double Buffer of the game loop, P4 p.23): `alpha` 0
    is the previous tick, 1 the current one, so motion is smooth at any frame rate. One world
    unit is one pixel; the paddles are drawn from the physics shape, so what you see is the hitbox.
    The window is the arena, so a puck in a goal is off the screen: each goal's mouth is painted
    on its edge, and while the puck is in a goal and the match goes on, which is the pause after
    a goal, GOAL_TEXT says what happened. A serve puts the bodies back in one jump, so on its tick
    they are drawn where they are: sliding there would show a puck where it never was. With
    `debug` on, the debug view draws the physics on top."""

    __slots__ = ("debug", "_obstacles", "_debug_view", "_goal_marks", "_goal_text", "_goal_text_at")

    def __init__(self) -> None:
        self.debug: bool = False  # debug mode, switched by a key in app.py
        self._obstacles: list[tuple[Colour, list[Corner]]] = []  # they never move: placed once
        for obstacle in ARENA_OBSTACLES:
            outline = [[0.0, 0.0] for _ in obstacle.kind.outline]
            place(obstacle.kind.outline, obstacle.x, obstacle.y, obstacle.angle, outline)
            self._obstacles.append((obstacle.kind.colour, outline))
        self._debug_view: HockeyDebugView = HockeyDebugView()
        self._goal_marks: tuple[tuple[Colour, pygame.Rect], ...] = tuple(  # the mouths never move either
            (colour, pygame.Rect(int(x), int(GOAL_TOP), GOAL_MARK_WIDTH, int(GOAL_WIDTH)))
            for colour, x in zip(PLAYER_COLOURS, (0, ARENA_WIDTH - GOAL_MARK_WIDTH))
        )
        pygame.font.init()  # safe to call again; the renderer may be made before pygame.init()
        text = pygame.font.Font(None, GOAL_TEXT_SIZE).render(GOAL_TEXT, True, GOAL_TEXT_COLOUR)
        self._goal_text: pygame.Surface = text  # rendered once: pygame makes a new surface per render
        self._goal_text_at: tuple[float, float] = (
            (ARENA_WIDTH - text.get_width()) / 2, (ARENA_HEIGHT - text.get_height()) / 2,
        )
```

- `debug` é público, sem `_`: é a única coisa que quem está de fora (a `app.py`, com uma tecla) pode mudar. Começa desligado.
- O `_debug_view` é o desenho de debug (`debug.md`), criado uma vez.
- Os obstáculos não se mexem, por isso os seus cantos no ecrã calculam-se uma vez, aqui: o contorno do tipo, rodado pelo ângulo e posto na posição do obstáculo (`place`, `outline.md`), com a cor do tipo. Em cada frame só se desenha.
- As bocas das balizas também não se mexem. Cada uma é um retângulo (`pygame.Rect`) com a cor de quem a defende, feito uma vez: o da esquerda na coluna 0, o da direita encostado à borda direita. O `zip` junta cada cor à sua posição, pela ordem dos lugares.
- O texto «GOLO» desenha-se uma vez, aqui. O `font.render` cria uma superfície nova em cada chamada, e fazê-lo em cada frame da pausa seria criar objetos num caminho quente, que a regra do `CLAUDE.md` não deixa. A posição, ao centro da arena, também se calcula já.
- `pygame.font.init()` liga o módulo das fontes, e pode chamar-se várias vezes. Está aqui porque os testes criam o desenho sem o `pygame.init()` (`test_hockey_debug.md`).

### `draw`: um frame

```python
    def draw(
        self, surface: pygame.Surface, previous: HockeyState, current: HockeyState, alpha: float
    ) -> None:
        if HockeyEvent.SERVE in current.events:
            previous = current  # a jump, not a motion: nothing to draw between the two
        surface.fill(BACKGROUND)
        centre_x = ARENA_WIDTH / 2
        pygame.draw.line(surface, CENTRE_LINE, (centre_x, 0), (centre_x, ARENA_HEIGHT), CENTRE_LINE_WIDTH)
        for colour, mouth in self._goal_marks:
            pygame.draw.rect(surface, colour, mouth)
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
        if current.outcome is Outcome.PLAYING and goal_holding_puck(current.puck.x) is not None:
            surface.blit(self._goal_text, self._goal_text_at)
```

- O desenho recebe a superfície onde desenhar, os dois estados e o `alpha`, e não sabe nada do loop. Isto deixa medi-lo numa superfície fora do ecrã (ver `tools/measure_tick.md`).
- Primeiro apaga o frame anterior pintando o fundo, depois desenha a linha do meio, as bocas das balizas, os obstáculos, o power-up, o disco, os tacos e, na pausa depois de um golo, o «GOLO».
- **Como sabe o desenho que é a pausa?** O estado não tem um campo para ela. Durante a pausa, o disco está parado dentro da baliza, e é o único momento em que lá está, porque no tick em que entra já é golo (`simulation.md`). Por isso, disco na baliza e partida a decorrer quer dizer pausa. Depois do golo da vitória o disco também fica na baliza, mas aí quem fala é o HUD, com a frase de quem ganhou.
- Isto vale igual no outro PC, no M2: ele só recebe estados, e vê o disco na baliza como o anfitrião. Não há relógio da pausa no desenho, que podia desacertar do da simulação.
- Durante a pausa, o disco está fora do ecrã, para lá da borda. No serviço, salta da baliza para à frente de quem sofreu num só tick, e os tacos voltam ao início da mesma maneira.
- **O serviço não se interpola.** A interpolação supõe que as coisas andaram em linha reta entre os dois ticks. Num salto isso é falso: a meio caminho entre a baliza e o ponto de serviço, o disco aparecia onde nunca esteve. Por isso, no tick que traz o evento `SERVE` (`state.md`), o desenho usa o estado atual como anterior, e o `lerp` dá a posição nova com qualquer `alpha`. Trocar a variável local `previous` não mexe em nenhum estado: o desenho continua só a ler. No tick seguinte, os dois estados já estão no sítio do serviço, e a interpolação volta ao normal.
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
        pygame.draw.circle(surface, colour, (x, y), PADDLE_SHAPE.radius)
        if self.debug:
            self._debug_view.draw_paddle(surface, x, y)
```

- A posição do taco interpola-se como a do disco.
- O taco é um círculo, com o raio da forma da física (`PADDLE_SHAPE.radius`): o que se vê é a hitbox.
- Um círculo não tem cantos, por isso não há nada para rodar nem para guardar entre frames. Antes, o taco era um retângulo que rodava. O desenho interpolava o ângulo com o `lerp_angle`, rodava os 4 cantos com o `place` e guardava-os numa lista reutilizada. Isso tudo saiu.
- Com o `debug` ligado, o desenho de debug recebe o mesmo centro, já interpolado, por isso o contorno verde coincide com o taco desenhado.
- Os obstáculos rodados continuam a usar o `place`, com a matriz de rotação 2D (x' = x·cos − y·sin, y' = x·sin + y·cos, `outline.md`). O pygame tem o eixo y a apontar para baixo, por isso um ângulo positivo roda no sentido dos ponteiros do relógio no ecrã. Para o jogo não importa, desde que a física e o desenho usem a mesma convenção, e usam.

## Números

Um frame desenhado (fundo, linha, disco e dois tacos), numa superfície de 800×600 fora do ecrã e sem o `flip`, demora **50 a 52,5 µs** (média de 2000 frames, `python -m tools.measure_tick`, a 2026-11-01; a 2026-10-31 deu 54,7 µs, e a diferença é ruído). Com o tick de 4,4 µs, o jogo inteiro usa menos de 0,4% de um frame a 60 FPS. O resto do tempo do frame passa-se à espera no `clock.tick`.

A 2026-11-11, no PC do Joaquim, com os obstáculos e os power-ups: 58,5 µs antes das balizas e 68,9 µs depois, já com as bocas e o HUD por cima (a medição passou a incluir o HUD, `measure_tick.md`).

## Matéria usada

| Tópico | Slides | No código |
|---|---|---|
| Double Buffer | P4 p.23 | desenha-se entre `previous` e `current`; a superfície só aparece no `flip` |
| Game Loop: o render | P4 p.24 | `draw`, uma vez por frame |

Fora dos slides: a interpolação entre ticks, a matriz de rotação 2D, o eixo y do pygame para baixo.

## Perguntas que o docente pode fazer

1. **Porque é que o desenho recebe dois estados?** Para desenhar entre eles. O desenho vai até 120 FPS e a simulação a 60; sem interpolar, o disco parava em alguns frames e saltava noutros.
2. **O desenho pode alterar o estado?** Não: os estados são imutáveis, e o desenho só os lê. Isto deixa o mesmo desenho servir o anfitrião e o outro PC.
3. **Como é que se desenha um obstáculo rodado?** Roda-se cada canto da forma da física com a matriz de rotação, uma vez, porque não se mexe, e desenha-se o polígono. Como a forma é a da física, o que se vê é a hitbox.
4. **Porque é que o taco já não usa o `lerp_angle`?** Porque é redondo e não roda, e um círculo desenha-se só com o centro e o raio. Desde a #14, o estado do taco nem leva o ângulo: só o centro.
5. **Quanto custa desenhar um frame?** 68,9 µs medidos a 2026-11-11, fora do ecrã e sem o `flip`, com as bocas das balizas e o HUD.
6. **Porque é que não se vê o disco dentro da baliza?** Porque a janela é a arena, e a baliza fica para lá da borda. Mostrar a rede pedia margens à volta da arena, o que mexia no desenho todo e no modo de debug. Ficou a boca pintada na borda e o «GOLO» ao centro.
7. **Como sabe o desenho que houve golo, se o estado não tem um campo para a pausa?** Durante a pausa, o disco está parado dentro da baliza, e só lá está nessa altura. O desenho pergunta à simulação, com o `goal_holding_puck`, se o disco está numa baliza. No outro PC é igual, porque ele recebe os mesmos estados.
8. **Porque é que o «GOLO» se desenha no construtor e não no `draw`?** Porque o `font.render` cria uma superfície nova em cada chamada. Desenhado uma vez, o `draw` só o copia para o ecrã (`blit`).
9. **O que acontece à interpolação quando o disco é servido?** Não se usa nesse tick. O serviço é um salto, e interpolar mostrava o disco a meio caminho entre a baliza e o ponto de serviço. A simulação liga o bit `SERVE`, e o desenho desenha o estado novo tal como está. O teste `test_on_a_serve_tick_the_bodies_are_drawn_where_they_are_not_on_the_way` confirma-o a meio de dois ticks.
