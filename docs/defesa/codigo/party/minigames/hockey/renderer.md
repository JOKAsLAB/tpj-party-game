# `party/minigames/hockey/renderer.py`

**Em resumo:** este ficheiro desenha o hóquei no ecrã: o campo, o disco, os tacos, as balizas e os obstáculos. Só lê o que a simulação lhe dá e nunca muda o jogo. Também mostra o que se ouve, com a faísca de cada toque e o anel do serviço, para o som não ser o único sinal.

O desenho do hóquei em pygame. Lê os dois últimos estados do game loop e desenha entre eles, e nunca altera nenhum (regra do `CLAUDE.md`: o desenho lê o estado e não o muda). É o mesmo código com ou sem rede: no M2, o PC que não é anfitrião desenha os estados que recebe (ADR 0008). A arte não é avaliada; o que se vê são as formas da física, a cores lisas, e uma imagem só: a faísca que cada toque do disco solta, um sprite animado com seis frames (#49, ADR 0060). A janela tem o tamanho da arena, por isso um disco dentro de uma baliza fica fora do ecrã: as bocas das balizas pintam-se nas bordas, e a pausa depois de um golo diz-se com «GOLO» ao centro. Enquanto o disco espera pelo serviço, um anel na cor de quem serve sai dele e alarga-se, vez após vez: é a imagem do som do serviço (#42). O marcador e a frase do fim são do HUD, que se desenha por cima ([`hud.md`](../../core/hud.md)).

## O código, bloco a bloco

### Importações e cores

**Problema:** o desenho tem de usar as mesmas medidas da arena, do disco e do taco que a simulação, e ter as cores num só sítio, para o que se vê ser o que a física faz.

```python
import pygame

from party.core.images import SPARK_FRAME_SECONDS, frame_at
from party.core.interpolation import lerp
from party.core.loop import TICK_RATE
from party.core.services import Spark, services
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
    waiting_server,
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
SERVE_RING_GAP: float = 4.0  # pixels between the puck's edge and the ring as it starts
SERVE_RING_REACH: float = 3 * PUCK_RADIUS  # pixels from the puck's centre where the ring ends, before the paddle
SERVE_RING_SECONDS: float = 0.8  # from the puck to the reach: 1.25 rings a second, far under 3 flashes (WCAG 2.3.1)
SERVE_RING_WIDTHS: tuple[int, int] = (4, 1)  # pixels of line as it starts and as it ends: it thins as it spreads
```

- É um dos dois ficheiros do hóquei que importam o pygame; o outro é o `debug.py`, que desenha o modo de debug. As regras e a física não o conhecem.
- `place` vem de `physics/outline.py` (`outline.md`): põe os cantos de uma forma no mundo, rodados. Hoje só os obstáculos o usam. `Corner` é o tipo de cada canto, uma lista `[x, y]`.
- As medidas vêm da simulação (`ARENA_WIDTH`, `PUCK_RADIUS`, `PADDLE_SHAPE`, o círculo do taco) e os obstáculos do `obstacles.py` (`ARENA_OBSTACLES`, com o contorno, a cor, a posição e o ângulo de cada um): o que se desenha é exatamente o que a física usa, como pede o `design.md` ("o que se vê é a hitbox").
- `Colour` é um nome para o tipo "três inteiros RGB", só para os tipos se lerem melhor. Vem do `data.py`, onde se validam as cores dos ficheiros de dados ([`data.md`](../../core/data.md)).
- Cada jogador tem uma cor (vermelho e azul), a mesma em tudo o que é dele (`design.md`, paleta). Os obstáculos, que não são de ninguém, são cinzentos.
- Da simulação vêm também as medidas das balizas (`GOAL_TOP`, onde começa cada boca, e `GOAL_WIDTH`, a largura) e a função `goal_holding_puck`, que diz em que baliza está o disco inteiro (`simulation.md`). O desenho usa a mesma regra do golo que a simulação, sem a repetir.
- `GOAL_MARK_WIDTH` é a largura da faixa que marca cada boca na borda do ecrã, com a cor de quem a defende: vermelha à esquerda, azul à direita. A posição também diz de quem é a baliza, por isso a cor não é a única pista.
- `GOAL_TEXT` é a palavra da pausa depois de um golo, grande (`GOAL_TEXT_SIZE`, 120 píxeis de altura) para se ler de longe. O texto está em português, porque é o que os jogadores leem.
- **As medidas do anel do serviço (#42).** O anel começa 4 píxeis fora da borda do disco (`SERVE_RING_GAP`) e acaba a 3 raios do centro do disco (`SERVE_RING_REACH`), antes de chegar ao taco de quem serve, que está 100 unidades atrás. Leva 0,8 s a ir de um ao outro (`SERVE_RING_SECONDS`) e recomeça: 1,25 anéis por segundo. A linha tem 4 píxeis ao sair e 1 ao chegar (`SERVE_RING_WIDTHS`): afina enquanto se alarga, como uma onda na água.
- Porquê 0,8 s: uma luz que pisca mais de 3 vezes por segundo pode provocar crises em quem tem epilepsia fotossensível (a regra 2.3.1 das WCAG, as normas de acessibilidade da web; fora dos slides). 1,25 por segundo fica muito abaixo, e o anel nem sequer é um clarão: é uma linha fina que se mexe.
- O `TICK_RATE` (60 ticks por segundo, `loop.md`) converte os 0,8 s em ticks, a unidade do relógio do estado. O `waiting_server` vem da simulação e diz se o disco está à espera do serviço, e de quem (`simulation.md`).
- **Para a faísca (#49):** do `images.py` vêm a duração de um frame (25 ms) e o `frame_at`, que diz que frame mostrar ao fim de um tempo ([`images.md`](../../core/images.md)). Do `services.py` vêm o `Spark`, que nomeia as duas faíscas (taco e parede), e o `services`, o Service Locator a quem se pedem os frames ([`services.md`](../../core/services.md)).

### `SparkSprite`: uma faísca animada

**Problema:** cada toque do disco tem de mostrar uma faísca no sítio do toque, com seis frames que mudam pelo tempo, e que desaparece sozinha no fim.

```python
class SparkSprite(pygame.sprite.Sprite):
    """A spark where the puck hit something: a Sprite (PyGame 101 pp.6-7), whose `image` and `rect`
    say what to draw and where, in a Group that updates and draws them all (pp.8-9). It is an
    animation (ficha da UC): `update` picks the frame of the moment from the game's time, and the
    spark leaves its group once its last frame is over. pygame's Sprite keeps its fields in a
    dictionary, so `__slots__` here would save nothing."""

    def __init__(self, frames: tuple[pygame.Surface, ...], centre: tuple[float, float], born_tick: int) -> None:
        super().__init__()
        self._frames: tuple[pygame.Surface, ...] = frames
        self._born_tick: int = born_tick  # the tick of the state with the hit
        self.image: pygame.Surface = frames[0]
        self.rect: pygame.Rect = self.image.get_rect(center=(round(centre[0]), round(centre[1])))

    def update(self, shown_tick: float) -> None:
        """Show the frame of `shown_tick`, the moment the frame draws in ticks, between two states.
        The hit's state arrives a tick before the puck is drawn there, as its sound plays: the spark
        starts with the sound, so its time counts from 0 until then."""
        seconds = max(shown_tick - self._born_tick, 0.0) / TICK_RATE
        index = frame_at(seconds, SPARK_FRAME_SECONDS, len(self._frames))
        if index is None:
            self.kill()
        else:
            self.image = self._frames[index]
```

- **Um `Sprite`** (PyGame 101 pp.6–7) é um objeto que se desenha. Tem dois campos que o pygame lê: o `image`, a imagem a desenhar, e o `rect`, o retângulo onde a desenhar. E tem um `update`, que muda o sprite de um frame para o outro. A classe herda do `Sprite` e chama o construtor dele com o `super().__init__()` ([bases: Herança](../../../../bases.md#herança-e-classes-abstratas)).
- **Nasce com o primeiro frame**, o clarão, centrado no ponto do disco no tick do toque. O `get_rect(center=...)` faz um retângulo do tamanho da imagem com o centro nesse ponto. O `round` passa as coordenadas do mundo, com decimais, a píxeis inteiros.
- **Guarda o tick do toque** (`_born_tick`), e não um contador de frames: o tempo da faísca vem do relógio do jogo.
- **O `update` escolhe o frame pelo tempo.** Recebe o tick que o frame está a mostrar, entre os dois estados (por exemplo 12,4: 40% do caminho entre o tick 12 e o 13). Os ticks desde o toque, a dividir por 60, dão os segundos, e o `frame_at` dá o frame. É animação por tempo (ficha da UC): a faísca dura 0,15 s a 60 Hz e a 240 Hz.
- **Porquê o `max(..., 0.0)`.** O estado do toque chega um tick antes de o disco ser desenhado lá: o desenho anda entre o estado anterior e o atual, e o atual é o do toque. Nesse frame, o tick mostrado está entre o anterior e o do toque, e a diferença é negativa. O `max` segura o tempo a 0 até o disco chegar ao sítio, e a faísca mostra o clarão. O som do toque toca no mesmo frame, por isso a faísca e o som começam juntos.
- **No fim, o `kill`.** Depois do último frame, o `frame_at` dá `None`, e o `kill` tira o sprite de todos os grupos onde está (PyGame 101 pp.8–9). Ninguém mais o guarda, e o Python liberta-o.
- **Sem `__slots__`**, ao contrário das outras classes do projeto. O `Sprite` do pygame guarda os campos num dicionário, e uma filha com slots continuava a ter o dicionário: não se poupava nada.

### `HockeyRenderer`: o que se prepara uma vez

**Problema:** os obstáculos, as bocas das balizas e o texto «GOLO» nunca mudam, e refazê-los em cada frame era trabalho e objetos novos num caminho quente; preparam-se uma vez.

```python
class HockeyRenderer:
    """Draws between the last two states (the Double Buffer of the game loop, P4 p.23): `alpha` 0
    is the previous tick, 1 the current one, so motion is smooth at any frame rate. One world
    unit is one pixel; the paddles are drawn from the physics shape, so what you see is the hitbox.
    The window is the arena, so a puck in a goal is off the screen: each goal's mouth is painted
    on its edge, and while the puck is in a goal and the match goes on, which is the pause after
    a goal, GOAL_TEXT says what happened. A serve puts the bodies back in one jump, so on its tick
    they are drawn where they are: sliding there would show a puck where it never was. The guest
    may lose that tick's state by UDP, so a puck that waits for a serve now and did not before is
    a jump too. While the puck waits for a serve (`waiting_server`), a ring in the server's colour
    spreads from it, again and again: the picture of the serve's sound (#42, ADR 0056). Each hit
    of the puck starts a spark under it, the picture of the hit's sound (ADR 0060). With `debug`
    on, the debug view draws the physics on top."""

    __slots__ = (
        "debug", "_obstacles", "_debug_view", "_goal_marks", "_goal_text", "_goal_text_at", "_waiting_since",
        "_sparks", "_last_seen",
    )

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
        self._waiting_since: int | None = None  # the tick of the first state drawn in this wait for a serve
        self._sparks: pygame.sprite.Group[SparkSprite] = pygame.sprite.Group()
        self._last_seen: HockeyState | None = None  # the newest state drawn, to tell which ones are new
```

- `debug` é público, sem `_`: é a única coisa que quem está de fora (a `app.py`, com uma tecla) pode mudar. Começa desligado.
- `_waiting_since` guarda o tick em que o disco começou a esperar pelo serviço, ou `None` se não está à espera. É o relógio do anel (abaixo, `_draw_serve_ring`). Não está no estado, porque não é uma regra do jogo: é só como o desenho anima o sinal.
- **`_sparks` é o `Group` das faíscas** (PyGame 101 pp.8–9): começa vazio, ganha uma faísca a cada toque e perde-a quando ela acaba. O `[SparkSprite]` diz ao verificador de tipos o que o grupo guarda ([bases: Genéricos](../../../../bases.md#genéricos)).
- **`_last_seen` é o estado mais novo já desenhado**, ou `None` antes do primeiro frame. Serve para saber, em cada frame, que estados são novos e podem trazer um toque (abaixo, `_start_sparks`). Como o `_waiting_since`, é memória do desenho, e não do jogo.
- O `_debug_view` é o desenho de debug (`debug.md`), criado uma vez.
- Os obstáculos não se mexem, por isso os seus cantos no ecrã calculam-se uma vez, aqui: o contorno do tipo, rodado pelo ângulo e posto na posição do obstáculo (`place`, `outline.md`), com a cor do tipo. Em cada frame só se desenha.
- As bocas das balizas também não se mexem. Cada uma é um retângulo (`pygame.Rect`) com a cor de quem a defende, feito uma vez: o da esquerda na coluna 0, o da direita encostado à borda direita. O `zip` junta cada cor à sua posição, pela ordem dos lugares.
- O texto «GOLO» desenha-se uma vez, aqui. O `font.render` cria uma superfície nova em cada chamada, e fazê-lo em cada frame da pausa seria criar objetos num caminho quente, que a regra do `CLAUDE.md` não deixa. A posição, ao centro da arena, também se calcula já.
- `pygame.font.init()` liga o módulo das fontes, e pode chamar-se várias vezes. Está aqui porque os testes criam o desenho sem o `pygame.init()` (`test_hockey_debug.md`).

### `draw`: um frame

**Problema:** cada frame tem de mostrar o jogo entre dois ticks, para o movimento ser suave, sem fazer deslizar o que saltou de sítio, como o disco no serviço.

```python
    def draw(
        self, surface: pygame.Surface, previous: HockeyState, current: HockeyState, alpha: float
    ) -> None:
        self._start_sparks(previous, current)
        server = waiting_server(current.puck)
        if HockeyEvent.SERVE in current.events or (server is not None and waiting_server(previous.puck) is None):
            previous = current  # a jump, not a motion: nothing to draw between the two
        surface.fill(BACKGROUND)
        centre_x = ARENA_WIDTH / 2
        pygame.draw.line(surface, CENTRE_LINE, (centre_x, 0), (centre_x, ARENA_HEIGHT), CENTRE_LINE_WIDTH)
        for colour, mouth in self._goal_marks:
            pygame.draw.rect(surface, colour, mouth)
        for colour, outline in self._obstacles:
            pygame.draw.polygon(surface, colour, outline)
        if self.debug:
            self._debug_view.draw_broad_phase(surface, current)
            self._debug_view.draw_static(surface)
        powerup = current.powerup
        if powerup.kind != NO_POWERUP:
            centre = (powerup.x, powerup.y)
            pygame.draw.circle(surface, POWERUPS.kinds[powerup.kind - 1].colour, centre, POWERUP_RADIUS)
            if self.debug:
                self._debug_view.draw_powerup(surface, centre)
        self._draw_serve_ring(surface, current, server)
        self._sparks.update(lerp(previous.tick, current.tick, alpha))
        self._sparks.draw(surface)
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
- **A primeira coisa é ver se há toques novos** (`_start_sparks`, abaixo), com os dois estados tal como chegaram, antes de o salto do serviço trocar o `previous`.
- Primeiro apaga o frame anterior pintando o fundo, depois desenha a linha do meio, as bocas das balizas, os obstáculos, o power-up, o anel do serviço, as faíscas, o disco, os tacos e, na pausa depois de um golo, o «GOLO».
- O anel desenha-se antes do disco, para ficar por baixo dele: o anel começa colado ao disco e não o deve tapar.
- **As faíscas desenham-se a seguir, também por baixo do disco e dos tacos**: dizem onde foi o toque, e não podem tapar o que o jogador segue. O `update` do grupo chama o `update` de cada faísca com o tick que este frame mostra, o `lerp` dos ticks dos dois estados com o `alpha`, e as que acabaram saem do grupo. O `draw` do grupo cola o `image` de cada faísca no seu `rect` (PyGame 101 pp.8–9).
- **Como sabe o desenho que é a pausa?** O estado não tem um campo para ela. Durante a pausa, o disco está parado dentro da baliza, e é o único momento em que lá está, porque no tick em que entra já é golo (`simulation.md`). Por isso, disco na baliza e partida a decorrer quer dizer pausa. Depois do golo da vitória o disco também fica na baliza, mas aí quem fala é o HUD, com a frase de quem ganhou.
- Isto vale igual no outro PC, no M2: ele só recebe estados, e vê o disco na baliza como o anfitrião. Não há relógio da pausa no desenho, que podia desacertar do da simulação.
- Durante a pausa, o disco está fora do ecrã, para lá da borda. No serviço, salta da baliza para à frente de quem sofreu num só tick, e os tacos voltam ao início da mesma maneira.
- **O serviço não se interpola.** A interpolação supõe que as coisas andaram em linha reta entre os dois ticks. Num salto isso é falso: a meio caminho entre a baliza e o ponto de serviço, o disco aparecia onde nunca esteve. Por isso, no tick que traz o evento `SERVE` (`state.md`), o desenho usa o estado atual como anterior, e o `lerp` dá a posição nova com qualquer `alpha`. Trocar a variável local `previous` não mexe em nenhum estado: o desenho continua só a ler. No tick seguinte, os dois estados já estão no sítio do serviço, e a interpolação volta ao normal.
- **E se o convidado perder o estado do salto?** Em rede, o convidado recebe os estados por UDP, que pode perder um (ADR 0027). Sem o estado com o `SERVE`, o anterior era o da pausa e o atual o da espera, e o disco e os tacos deslizavam um tick da baliza até ao serviço. Por isso o salto também se reconhece pelo disco: à espera do serviço agora (`waiting_server`, `simulation.md`) e não no estado anterior. Só um serviço põe o disco à espera, por isso essa passagem é sempre um salto. Foi o `qa` que o apanhou, e há um teste para isso (`test_a_serve_whose_tick_the_guest_lost_is_still_drawn_as_a_jump`).
- O `server` calcula-se uma vez e serve também o anel, abaixo.
- O power-up desenha-se se houver um no estado atual, com a cor do seu tipo: o tipo k é o elemento k − 1 dos tipos do `powerups.json` (`powerups.md`). Não se interpola, porque não se mexe. No outro PC desenha-se igual, porque o tipo e a posição vêm no estado.
- Cada obstáculo desenha-se pelo contorno, de uma vez, com a cor do seu tipo: o `pygame.draw.polygon` aceita formas côncavas, como o L. O que se vê é a união das partes da física, ou seja, a hitbox.
- Com o `debug` ligado, cada peça ganha por cima o seu desenho de debug: as peças fixas logo a seguir aos obstáculos (com o hull e o corte entre as partes do L), o disco com a seta da velocidade, e cada taco logo a seguir a ser desenhado (abaixo). Com ele desligado, é só uma pergunta por peça, que não custa nada que se meça.
- A posição do disco é a interpolação entre o tick anterior e o atual: com `alpha` 0,25, o disco aparece a um quarto do caminho. É isto que deixa o movimento suave a qualquer ritmo de desenho (com vsync, ao ritmo do ecrã; sem ele, até 120 FPS), com a simulação a 60 (ver `loop.md`). O vsync, que dá um frame por refresh, está no `open_window` da [`app.py`](../../app.md) (ADR 0059).
- O desenho é feito na superfície da janela, que é o buffer de trás. Só aparece no ecrã com o `pygame.display.flip()` da `app.py`: o Double Buffer da P4 p.23 ao nível do ecrã.

### `_start_sparks` e `_start_spark`: uma faísca por toque

**Problema:** um toque tem de soltar uma faísca uma vez só, mesmo que o taco empurre o disco durante vários ticks. Um frame pode trazer dois ticks, e nenhum toque se pode perder. Uma revanche não pode herdar faíscas da partida anterior.

```python
    def _start_sparks(self, previous: HockeyState, current: HockeyState) -> None:
        last = self._last_seen
        if last is None or current.tick < last.tick:
            self._sparks.empty()
            last = previous
        for state in (previous, current):
            if state.tick <= last.tick:
                continue
            started = state.events & ~last.events
            if started & HockeyEvent.PUCK_HIT_PADDLE:
                self._start_spark(Spark.PADDLE, state)
            elif started & HockeyEvent.PUCK_HIT_WALL:
                self._start_spark(Spark.WALL, state)
            last = state
        self._last_seen = last

    def _start_spark(self, spark: Spark, state: HockeyState) -> None:
        frames = services.get_images().spark_frames(spark)
        if frames:
            self._sparks.add(SparkSprite(frames, (state.puck.x, state.puck.y), state.tick))
```

- **Os toques são bits do estado** (`PUCK_HIT_PADDLE`, `PUCK_HIT_WALL`, [`state.md`](state.md)), ligados em cada tick em que o disco toca num taco ou numa parede. Um taco a empurrar o disco liga o bit em vários ticks seguidos.
- **A faísca nasce na subida do bit**, como o som do toque (#42, [`sounds.md`](sounds.md)). `state.events & ~last.events` são os bits ligados neste estado e desligados no anterior: o `~` troca os bits do anterior, e o `&` fica com os que estão nos dois. Um contacto de muitos ticks dá uma faísca só, no primeiro.
- **Só os estados novos contam.** O ciclo olha para os dois estados do frame, por ordem, e salta os que já viu (`tick <= last.tick`). Quando o loop corre dois ticks num frame, os dois estados são novos e nenhum toque se perde. Com três ou mais, o desenho só recebe os dois últimos, e perde-se o do meio: o mesmo limite do som. Só acontece com o jogo muito atrasado.
- **Um tick mais antigo do que o último visto é uma partida nova** (a revanche, ou uma partida em rede). O grupo esvazia-se (`empty`), e o primeiro estado da partida nova serve de referência, sem soltar nada.
- **Taco e parede no mesmo tick: a do taco.** O `elif` escolhe a faísca maior, porque o toque no taco é a ação do jogador.
- O ponto da faísca é o disco no estado do toque, e o tick do toque é o nascimento dela.
- **Com o serviço de imagens nulo, nenhuma faísca.** O `spark_frames` devolve um tuplo vazio, que conta como falso, e o hóquei desenha como antes da #49. Um teste confirma que, sem imagens, um toque desenha exatamente os mesmos píxeis.
- O renderer pede os frames ao locator a cada toque, e não guarda nada: o provider pode mudar com o jogo a correr, como o do áudio. Pedir é ler um campo, e os toques são uns 60 por minuto.

### `_draw_serve_ring`: o sinal do serviço que se vê

**Problema:** o som do serviço toca uma só vez, e quem não o ouve não fica a saber que o disco espera: tem de se ver, enquanto ele espera, que há um serviço e de quem é a vez (#42).

```python
    def _draw_serve_ring(self, surface: pygame.Surface, current: HockeyState, server: int | None) -> None:
        """The serve's ring, under the puck, while it waits for `server`'s serve. It starts at the
        puck on the first state of a wait, so it comes from where the puck jumped to, and spreads to
        SERVE_RING_REACH, thinning, in SERVE_RING_SECONDS; then it starts again. Its time counts in
        ticks from the start of the wait: a tick spreads it by less than half a pixel, so it needs no
        alpha to move smoothly. A line of the server's colour and not a flash: the side the puck
        waits on says whose serve it is too, so the colour is never the only sign."""
        if server is None:
            self._waiting_since = None
            return
        if self._waiting_since is None:
            self._waiting_since = current.tick
        period = SERVE_RING_SECONDS * TICK_RATE  # in ticks
        phase = ((current.tick - self._waiting_since) / period) % 1.0  # 0 at the puck, 1 at the reach
        start = PUCK_RADIUS + SERVE_RING_GAP
        radius = start + (SERVE_RING_REACH - start) * phase
        thickest, thinnest = SERVE_RING_WIDTHS
        width = round(thickest + (thinnest - thickest) * phase)
        pygame.draw.circle(surface, PLAYER_COLOURS[server], (current.puck.x, current.puck.y), radius, width)
```

- **Quem serve:** o `server` vem do `draw`, que já o pediu ao `waiting_server` (`simulation.md`): o lugar cujo serviço o disco espera, ou `None` se o disco anda ou está parado noutro sítio. É o mesmo teste que toca o som do serviço (`sounds.md`), por isso o que se vê e o que se ouve nunca desacertam.
- Sem serviço, o relógio do anel apaga-se (`_waiting_since = None`) e não se desenha nada.
- **O relógio do anel:** no primeiro frame de uma espera, guarda-se o tick desse estado. A partir daí, a **fase** é quanto da volta já passou, de 0 (o anel colado ao disco) a 1 (o anel no alcance máximo). São os ticks desde o início da espera a dividir pelos ticks de uma volta (`period`, 0,8 s × 60 = 48 ticks).
- O `% 1.0` é o resto da divisão por 1: fica só a parte depois da vírgula. Quando a fase passa de 1, volta a 0, e o anel recomeça no disco.
- **Porque não usa o `alpha`**, como os corpos: o anel anda 20 píxeis numa volta de 48 ticks, menos de meio píxel por tick. Entre dois ticks, o `alpha` mexia-o menos de meio píxel, e isso não se via. A primeira versão somava o `alpha`; o `qa` mostrou que nenhum teste o via, e saiu, por ser uma conta a mais sem efeito.
- **Porquê contar desde o início da espera**, e não desde o início da partida: assim cada espera começa com o anel colado ao disco, no sítio para onde o disco saltou. Contando do início da partida, o anel aparecia a meio da volta, num sítio qualquer.
- O raio e a largura andam em linha reta com a fase: o raio de `start` (a borda do disco mais 4 píxeis) até ao alcance, a largura de 4 até 1 píxel. O `round` faz da largura um inteiro, que é o que o pygame pede.
- `pygame.draw.circle` com uma largura desenha só o contorno, e não o círculo cheio. Não se cria nenhuma superfície por frame: é uma chamada de desenho, como a do disco.
- **Porquê no centro do estado atual e não interpolado:** o disco está parado, por isso o anterior e o atual dão o mesmo sítio. No tick do salto, o `draw` já trocou o anterior pelo atual.
- **A cor não é o único sinal.** O anel é da cor de quem serve, mas o disco espera do lado de quem serve, à frente do taco dele. Quem não distingue o vermelho do azul percebe pelo lado.

### `_draw_paddle`: pôr o taco no sítio

**Problema:** o taco tem de aparecer onde a física o tem, com o movimento suave entre ticks e com o tamanho da sua forma, para o que se vê ser a hitbox.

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
- Um círculo não tem cantos, por isso não há nada para rodar nem para guardar entre frames. Antes, o taco era um retângulo que rodava. O desenho interpolava o ângulo pelo caminho mais curto, rodava os 4 cantos com o `place` e guardava-os numa lista reutilizada. Isso tudo saiu.
- Com o `debug` ligado, o desenho de debug recebe o mesmo centro, já interpolado, por isso o contorno verde coincide com o taco desenhado.
- Os obstáculos rodados continuam a usar o `place`, com a matriz de rotação 2D (x' = x·cos − y·sin, y' = x·sin + y·cos, `outline.md`). O pygame tem o eixo y a apontar para baixo, por isso um ângulo positivo roda no sentido dos ponteiros do relógio no ecrã. Para o jogo não importa, desde que a física e o desenho usem a mesma convenção, e usam.

## Números

Um frame desenhado (fundo, linha, disco e dois tacos), numa superfície de 800×600 fora do ecrã e sem o `flip`, demora **50 a 52,5 µs** (média de 2000 frames, `python -m tools.measure_tick`, a 2026-11-01; a 2026-10-31 deu 54,7 µs, e a diferença é ruído). Com o tick de 4,4 µs, o jogo inteiro usa menos de 0,4% de um frame a 60 FPS. O resto do tempo do frame passa-se à espera no `clock.tick`.

A 2026-11-11, no PC do Joaquim, com os obstáculos e os power-ups: 58,5 µs antes das balizas e 68,9 µs depois, já com as bocas e o HUD por cima (a medição passou a incluir o HUD, `measure_tick.md`).

Com o anel do serviço (#42), a 2026-12-02, com um script à parte que não ficou no repositório: um frame com o disco à espera do serviço custa 64,1 µs, e o mesmo frame sem o anel 62,0 µs. São cerca de 2 µs, 0,01% do frame.

Com a faísca (#49), a 2026-12-03, com `python -m tools.measure_draw` (três corridas): o hóquei logo a seguir a um toque no taco, com o clarão de 80×80 no ecrã, custa 74,6–79,1 µs, contra 66,6–69,2 µs sem imagens. São +6 a +10 µs, perto do que varia entre corridas; com imagens, o frame do hóquei fica em 0,47% de um frame a 60 Hz e 1,9% a 240 Hz ([`measure_draw.md`](../../../tools/measure_draw.md)).

## Matéria usada

| Tópico | Slides | No código |
|---|---|---|
| Double Buffer | P4 p.23 | desenha-se entre `previous` e `current`; a superfície só aparece no `flip` |
| Game Loop: o render | P4 p.24 | `draw`, uma vez por frame |
| Representação multimédia: imagem e som do mesmo facto | ficha; PyGame 101 p.14 | o anel do serviço, que é a imagem do som do serviço; a faísca, que é a imagem do som do toque |
| Sprite: `image`, `rect` e `update` | PyGame 101 pp.6–7 | `SparkSprite` |
| Group: `update`, `draw` e `kill` | PyGame 101 pp.8–9 | `_sparks` |
| Animação por frames, por tempo | ficha da UC | `SparkSprite.update`, com o `frame_at` |
| Service Locator | P4 pp.36–37 | `_start_spark` pede os frames ao `services` |

Fora dos slides: a interpolação entre ticks, a matriz de rotação 2D, o eixo y do pygame para baixo, a regra 2.3.1 das WCAG (passa quem não pisca mais de 3 vezes por segundo, ou quem tem clarões pequenos demais para contar, abaixo de 25% de um campo de visão de 10°), a subida de um bit com `&` e `~`.

## Perguntas que o docente pode fazer

1. **Porque é que o desenho recebe dois estados?** Para desenhar entre eles. O desenho vai ao ritmo do ecrã (240 FPS num ecrã de 240 Hz, com vsync) e a simulação a 60; sem interpolar, o disco parava em alguns frames e saltava noutros.
2. **O desenho pode alterar o estado?** Não: os estados são imutáveis, e o desenho só os lê. Isto deixa o mesmo desenho servir o anfitrião e o outro PC.
3. **Como é que se desenha um obstáculo rodado?** Roda-se cada canto da forma da física com a matriz de rotação, uma vez, porque não se mexe, e desenha-se o polígono. Como a forma é a da física, o que se vê é a hitbox.
4. **Porque é que o taco já não interpola o ângulo?** Porque é redondo e não roda, e um círculo desenha-se só com o centro e o raio. Desde a #14, o estado do taco nem leva o ângulo: só o centro.
5. **Quanto custa desenhar um frame?** 68,9 µs medidos a 2026-11-11, fora do ecrã e sem o `flip`, com as bocas das balizas e o HUD.
6. **Porque é que não se vê o disco dentro da baliza?** Porque a janela é a arena, e a baliza fica para lá da borda. Mostrar a rede pedia margens à volta da arena, o que mexia no desenho todo e no modo de debug. Ficou a boca pintada na borda e o «GOLO» ao centro.
7. **Como sabe o desenho que houve golo, se o estado não tem um campo para a pausa?** Durante a pausa, o disco está parado dentro da baliza, e só lá está nessa altura. O desenho pergunta à simulação, com o `goal_holding_puck`, se o disco está numa baliza. No outro PC é igual, porque ele recebe os mesmos estados.
8. **Porque é que o «GOLO» se desenha no construtor e não no `draw`?** Porque o `font.render` cria uma superfície nova em cada chamada. Desenhado uma vez, o `draw` só o copia para o ecrã (`blit`).
9. **O que acontece à interpolação quando o disco é servido?** Não se usa nesse tick. O serviço é um salto, e interpolar mostrava o disco a meio caminho entre a baliza e o ponto de serviço. A simulação liga o bit `SERVE`, e o desenho desenha o estado novo tal como está. O teste `test_on_a_serve_tick_the_bodies_are_drawn_where_they_are_not_on_the_way` confirma-o a meio de dois ticks.
10. **Porque é que o anel do serviço não usa o bit `SERVE`?** O bit só vem no tick do salto, e o anel tem de durar a espera toda. E em rede o estado do salto pode perder-se. O `waiting_server` lê a espera do disco, em qualquer estado dela. Pela mesma razão, o salto em si também se reconhece pelo disco: à espera agora e não antes. Assim o convidado não vê o disco a deslizar da baliza para o serviço quando perde o estado com o bit.
11. **O desenho não devia ser sem memória? Porque guarda o `_waiting_since`?** O estado do jogo não muda com isto: o desenho continua só a ler. O `_waiting_since` é memória de apresentação, como a superfície do «GOLO»: diz há quanto tempo o anel anda, para cada espera começar com o anel no disco. Pôr esse tick no estado era mandar pela rede uma coisa que só o desenho usa.
12. **Porque é que o anel pulsa a 1,25 por segundo?** Devagar o bastante para não ser um clarão (abaixo das 3 vezes por segundo da regra 2.3.1 das WCAG), e depressa o bastante para chamar o olho numa espera que dura até um jogador tocar no disco.
13. **Porque é que a faísca é um `Sprite` num `Group`, e o resto do hóquei não?** Porque é a única coisa do hóquei que nasce, vive uns frames e morre, e há várias ao mesmo tempo. O grupo trata disso: atualiza todas, desenha todas, e o `kill` tira as que acabaram. O disco e os tacos estão sempre lá e vêm do estado.
14. **Como é que a animação dura o mesmo a 60 e a 240 Hz?** O frame escolhe-se pelo tempo desde o toque, tirado dos ticks do estado e do `alpha`, e não por um contador de frames desenhados.
15. **Porque é que a faísca começa no estado do toque e não quando o disco lá chega?** Para nascer com o som do toque, que toca quando chega esse estado. O desenho ainda está entre o estado anterior e o do toque, por isso o clarão aparece no ponto do toque até um tick (16,7 ms) antes de o disco desenhado lá chegar. O tempo da faísca fica a 0 até o desenho chegar ao tick do toque (o `max` no `update`): o clarão dura esse bocado a mais, e os outros frames contam a partir do toque.
16. **Em rede, o convidado vê as faíscas?** Vê, porque lê os mesmos bits dos estados que recebe. Se o UDP perder o estado com o primeiro tick de um toque, perde a faísca desse toque, como o som. O tick seguinte do mesmo contacto já não conta, porque o bit não sobe.
17. **A faísca não é estado do jogo, que devia ir pela rede?** Não: é apresentação. Sai dos bits que já estão no estado, e cada PC desenha a sua. O `_sparks` e o `_last_seen` são memória do desenho, como o `_waiting_since`.
