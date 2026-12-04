# `tools/measure_draw.py`

**Em resumo:** este script mede quanto tempo leva a desenhar a interface sozinha (um menu, as opções do fim da partida e o marcador nas suas três formas) e a arena do hóquei logo a seguir a um toque. Serviu duas vezes. Na #17, para saber quanto custou passar a interface para a árvore: ficou mais lento, mas o pior caso gasta 0,5% de um frame. Na #49, para saber quanto custam as imagens: mede cada parte sem e com elas, na mesma corrida, e o pior caso, o menu principal com o fundo, gasta 0,70% de um frame a 60 Hz. Nas duas vezes não se otimizou.

A regra do `CLAUDE.md` é otimizar só com medição antes e depois. O [`measure_tick.md`](measure_tick.md) mede o hóquei e o HUD juntos, e aí uma mudança de poucos microssegundos na interface perde-se no custo da arena. Este mede cada parte da interface à parte. Corre-se na raiz do repositório, com o `.venv` ativo: `python -m tools.measure_draw`.

## O código, bloco a bloco

### Importações e constantes

**Problema:** medir quer o mesmo tamanho de janela do jogo, os ecrãs verdadeiros e um número de frames que chegue para a média não depender de um frame lento.

```python
import time
from collections.abc import Callable
from dataclasses import replace

import pygame

from party.app import WINDOW_SIZE
from party.core.hud import Hud
from party.core.images import load_images
from party.core.services import Images, services
from party.core.state import Outcome
from party.minigames.hockey.renderer import HockeyRenderer
from party.minigames.hockey.simulation import GOALS_TO_WIN, HockeySimulation
from party.minigames.hockey.state import HockeyEvent
from party.screens import END_INPUT_DELAY_NS, MainMenuScreen, MatchOverScreen, Screen

FRAMES: int = 2_000
REPEATS: int = 5  # the fastest repeat is the one least disturbed by the rest of the PC
NS_PER_US: int = 1_000

Draw = Callable[[pygame.Surface], None]
```

- `time.perf_counter_ns` é o relógio mais fino do Python, em nanossegundos ([bases: Tempo em nanossegundos](../../bases.md#tempo-em-nanossegundos)).
- Usa os ecrãs, o HUD e o desenho do hóquei verdadeiros, e o `WINDOW_SIZE` da `app.py`: mede-se o que o jogo desenha, e não uma versão de laboratório.
- Desde a #49, importa também o `load_images`, que lê as imagens do jogo ([`images.md`](../party/core/images.md)), e o `services`, o Service Locator onde as põe e de onde as tira ([`services.md`](../party/core/services.md)).
- 2000 frames são uns 33 s de jogo a 60 FPS. Mede-se 5 vezes, e conta a mais rápida, como no `measure_tick`: as outras foram perturbadas pelo resto do PC (o antivírus, o browser).
- `Draw` é o tipo «uma função que recebe uma superfície e desenha nela» ([bases: Funções](../../bases.md#funções)). Todas as partes medidas têm esta forma.

### `_draw_us`: o tempo de um desenho

**Problema:** o primeiro desenho de um ecrã escreve o texto, que é caro e só acontece uma vez. Medi-lo junto com os outros enganava a média.

```python
def _draw_us(draw: Draw) -> float:
    """Microseconds per call of `draw`, the fastest of the repeats, on an off-screen surface that is
    never shown, with no flip: the hidden window `main` opens only gives the pictures their pixel
    format. One call before the timing renders the text, as the first frame does."""
    surface = pygame.Surface(WINDOW_SIZE)
    draw(surface)
    results: list[float] = []
    for _ in range(REPEATS):
        started = time.perf_counter_ns()
        for _ in range(FRAMES):
            draw(surface)
        results.append((time.perf_counter_ns() - started) / FRAMES / NS_PER_US)
    return min(results)
```

- Desenha numa superfície fora do ecrã, que nunca se mostra, e sem `flip`. Mede-se o desenho, e não o tempo de mostrar a imagem, que depende do monitor. O `main` abre uma janela escondida, mas só para as imagens terem o formato de píxeis dela (o `convert` precisa); não se desenha nela.
- A primeira chamada, antes do relógio, faz o que o primeiro frame faz: monta o painel e escreve o texto. Os frames seguintes, os que se medem, só desenham.
- Cada repetição mede 2000 chamadas seguidas e divide o tempo: dá os microssegundos de uma. Devolve a mais rápida das cinco.

### `_match_over`: o fim com as opções à vista

**Problema:** o fim da partida esconde as opções durante meio segundo, e desenha por cima do jogo. Para medir só o menu do fim, as opções têm de estar à vista e o que está por baixo não pode custar nada.

```python
def _match_over() -> MatchOverScreen:
    """The end of a match with its options on, over a screen that draws nothing, so only the
    menu is timed."""
    screen = MatchOverScreen(Screen(), rematch=lambda: None)
    screen.enter()
    screen.update(END_INPUT_DELAY_NS)
    return screen
```

- O `Screen()` é o ecrã base, que não desenha nada ([`screens.md`](../party/screens.md)). Fica por baixo do fim no lugar do jogo, e assim o tempo medido é só o do painel.
- A revanche é uma função que não faz nada (`lambda: None`): aqui ninguém carrega no Enter.
- O `update(END_INPUT_DELAY_NS)` passa o meio segundo de espera, e as opções aparecem.

### `_parts`: as seis partes

**Problema:** cada parte tem de se medir duas vezes, sem e com imagens. O HUD pede os avatares quando nasce, por isso um HUD feito com um serviço não serve para medir o outro.

```python
def _parts() -> dict[str, Draw]:
    """The parts to time, made anew for each images service: the HUD asks for its avatars as it
    is made. The arena draws a hit's state again and again at the same moment, so its spark stays
    on its first frame, always on, and never starts again."""
    start = HockeySimulation().initial_state()
    won = replace(start, score=(GOALS_TO_WIN, 0), outcome=Outcome.SEAT_0_WON)
    hit = replace(start, tick=start.tick + 1, events=HockeyEvent.PUCK_HIT_PADDLE)
    playing, in_room, over, arena = Hud(), Hud(local_seat=0), Hud(), HockeyRenderer()
    return {
        "main menu": MainMenuScreen().draw,
        "end of a match, options on": _match_over().draw,
        "HUD, score": lambda surface: playing.draw(surface, start),
        "HUD, score and TU": lambda surface: in_room.draw(surface, start),
        "HUD, score and result": lambda surface: over.draw(surface, won),
        "hockey arena, after a hit": lambda surface: arena.draw(surface, start, hit, 0.0),
    }
```

- `start` é o estado inicial do hóquei, 0-0. `won` é uma cópia com a esquerda a ganhar 5-0, e `hit` uma cópia do tick seguinte com o bit do toque no taco: o `replace` faz uma cópia com os campos mudados ([bases: Dataclasses](../../bases.md#dataclasses)).
- **Três HUD, um por forma:** só o marcador (contra a IA), o marcador com o «TU» (em rede, lugar 0) e o marcador com o resultado. Cada um tem o seu objeto, para a cache de um não servir a outro.
- **A arena logo a seguir a um toque** (#49): desenha sempre o par `start` → `hit`, no mesmo instante (`alpha` 0). No primeiro desenho, o renderer vê o toque e solta uma faísca; nos seguintes, o estado já não é novo, e não solta outra. O tempo da faísca fica parado no clarão, e a faísca fica no ecrã em todos os frames medidos: mede-se o pior caso, a faísca maior sempre ligada ([`renderer.md`](../party/minigames/hockey/renderer.md)).
- O `MainMenuScreen().draw` é o método de um objeto, guardado sem o chamar. Os `lambda` embrulham o `draw` do HUD e do hóquei, que pedem também o estado, na forma `Draw`.
- **O menu principal e o fim também pintam o fundo.** O menu principal enche a janela toda com o fundo antes do painel (a cor lisa, ou a imagem com a #49), e isso entra no tempo dele. O fim desenha por cima do `Screen()`, que não pinta nada, e por isso mede só o painel.
- É uma função que faz as partes de novo a cada chamada, porque o HUD e o hóquei leem o serviço das imagens: o HUD quando nasce, o hóquei a cada toque.

### `main`: sem imagens e com imagens

**Problema:** medir cada parte duas vezes na mesma corrida, sem imagens e com elas, e deixar o serviço de imagens vazio no fim, mesmo que a medição falhe.

```python
def main() -> None:
    pygame.init()
    try:
        pygame.display.set_mode(WINDOW_SIZE, pygame.HIDDEN)  # the pictures take the window's pixel format
        providers: dict[str, Images | None] = {"no pictures": None, "pictures": load_images()}
        for label, images in providers.items():
            services.provide_images(images)
            for name, draw in _parts().items():
                print(f"{name}, {label}: {_draw_us(draw):.1f} us per frame, off-screen (fastest of {REPEATS} x {FRAMES})")
    finally:
        services.provide_images(None)
        pygame.quit()
```

- **Uma janela escondida** (`pygame.HIDDEN`): o `load_images` converte as imagens para o formato da janela, e sem janela dá erro. Escondida, não aparece no ecrã. Com uma janela aberta, as superfícies fora do ecrã que o `_draw_us` cria ficam no formato dela, como no jogo.
- **Dois providers:** `None`, que deixa o serviço nulo, como antes da #49; e as imagens do jogo. Para cada um, dá-o ao locator, faz as partes de novo e mede-as. Assim, o «sem» e o «com» saem da mesma corrida, no mesmo estado do PC.
- O `try`/`finally` repõe o nulo e fecha o pygame mesmo que a medição rebente a meio ([bases: Erros](../../bases.md#erros-raise-try-e-with)).

## Números

Medido a 2026-11-28 num portátil, com Python 3.14.7 e pygame-ce 2.5.8, antes e depois da árvore (#17, ADR 0035). O «antes» correu com o código da `main`, logo depois de o script entrar e antes de mudar o desenho; o «depois», com a árvore. Três corridas de cada lado; a tabela dá o valor típico do mais rápido de 5 × 2000 frames, fora do ecrã.

| Desenho | Antes | Depois | Parte de um frame a 60 FPS (16,6 ms), depois |
|---|---|---|---|
| Menu principal (com o fundo da janela) | 70 µs | 90 µs | 0,54% |
| Opções do fim | 12,6 µs | 31,5 µs | 0,19% |
| HUD, marcador | 2,0 µs | 2,7 µs | 0,02% |
| HUD, com «TU» | 2,7 µs | 3,5 µs | 0,02% |
| HUD, com o resultado | 25 µs | 86 µs | 0,52% |

**Porque subiu.** Antes, cada painel era uma imagem já composta: o fundo, as linhas e o marcador misturados uma vez, quando o painel nascia, e cada frame colava essa imagem de uma vez. Agora cada frame pinta o fundo e cola cada linha por cima. As letras têm bordas suaves (antialiasing), com píxeis meio transparentes, e o pygame tem de misturar esses píxeis com o fundo em cada frame, o que custa mais do que copiar uma imagem opaca. O resultado do HUD é o que mais sobe, porque a letra dele é a maior (80 px).

**Decisão:** não se otimiza. O pior caso, o menu principal, gasta 0,54% de um frame, e o HUD com o resultado só aparece no fim, com o mundo parado. No fim da partida, o resultado e as opções desenham-se no mesmo frame: somadas, as duas partes dão cerca de 118 µs, 0,7% do frame, mais a arena por baixo. É a soma das partes medidas, e não uma medição do ecrã inteiro. Guardar cada ramo numa imagem era a opção (B) do ADR 0035, que ficou de lado por ser otimização sem medição que a pedisse. A medição confirma que não pedia.

Uma quarta corrida do «depois», no mesmo dia, deu 91,7, 32,5, 2,8, 3,6 e 89,1 µs: dentro do que varia entre corridas.

### As imagens (#49)

Medido a 2026-12-03 no mesmo portátil, com o script desta versão: cada parte sem imagens e com as imagens do jogo, na mesma corrida. Três corridas; a tabela dá o intervalo do mais rápido de 5 × 2000 frames.

Medido outra vez depois das correções do `qa`, já com a faísca do taco a 80 px e a da parede a 64 px. A parte do frame usa o pior valor com imagens.

| Desenho | Sem imagens | Com imagens | Parte de um frame a 60 Hz (16,7 ms) | A 240 Hz (4,17 ms) |
|---|---|---|---|---|
| Menu principal (com o fundo da janela) | 93,2–95,0 µs | 110,8–117,5 µs | 0,70% | 2,8% |
| HUD, marcador | 2,8–2,9 µs | 5,3–5,8 µs | 0,03% | 0,14% |
| HUD, marcador e «TU» | 3,7–3,8 µs | 6,1–6,5 µs | 0,04% | 0,16% |
| HUD, marcador e resultado | 90,3–91,3 µs | 92,0–95,6 µs | 0,57% | 2,3% |
| Hóquei, logo a seguir a um toque | 66,6–69,2 µs | 74,6–79,1 µs | 0,47% | 1,9% |

- **O menu sobe +16 a +23 µs:** copiar uma imagem de 800×600 custa mais do que pintar a janela de uma cor. É o que mais pesa.
- **O HUD sobe ~2,5 µs:** dois `blit` a mais, de avatares com alfa por píxel e alfa da surface inteira, que se misturam com o que está por baixo.
- **O HUD com o resultado fica perto do ruído:** os avatares somam pouco ao painel do resultado, que já custava 90 µs.
- **O hóquei sobe +6 a +10 µs:** o clarão, agora de 80×80 num toque no taco, misturado com o gelo. É perto do que varia entre corridas: o `qa` mediu +0,4 µs com a faísca de 64 px.
- **O «sem imagens» desta versão é um pouco mais lento do que antes** (o menu 93,2–95,0 µs, contra 91,3–92,8 µs com o script antigo, sem janela). A explicação provável é a janela escondida, que muda o formato das superfícies onde se mede; não o confirmámos. A comparação que conta é a da mesma corrida.

**Decisão:** não se otimiza. O pior caso continua a ser o menu principal, com 0,70% de um frame a 60 Hz e 2,8% a 240 Hz, e fica fora da partida.

## Matéria usada

| Tópico | Slides | No código |
|---|---|---|
| Game Loop: o render, uma vez por frame | P4 p.24 | cada `draw` medido é o que o loop chama em cada frame |
| Scene graph | P9 p.16 | o custo de desenhar a interface nó a nó ([`node.md`](../party/ui/node.md)) |
| Service Locator: trocar o provider sem mexer em quem pede | P4 pp.36–37 | o mesmo código medido com o serviço nulo e com as imagens |
| Carregar imagens depois da janela | PyGame 101 p.7 | a janela escondida antes do `load_images` |

Fora dos slides: o orçamento de 16,6 ms por frame, o mais rápido de várias repetições, o antialiasing e a mistura de píxeis transparentes, a janela escondida.

## O que dizer na defesa

- "Medimos a interface sozinha, fora do ecrã, porque no `measure_tick` a arena do hóquei abafava uma diferença de poucos microssegundos no menu ou no marcador. Passar a interface para o scene graph (P9 p.16) tornou o desenho mais lento, mas o pior caso, o menu principal, ficou em 0,54% de um frame, e por isso não se otimizou."
- "O sem e o com imagens saem da mesma corrida: troca-se o provider no Service Locator (P4 pp.36–37), e o código medido é o mesmo. Com as imagens, o pior caso continua a ser o menu principal, a 0,70% de um frame a 60 Hz."

## Perguntas que o docente pode fazer

1. **Porque um script novo, se já tinham o `measure_tick`?** Porque o `measure_tick` desenha o hóquei e o HUD juntos, e a arena custa muito mais do que a interface. Uma diferença de 0,7 µs no marcador perdia-se no ruído do desenho da arena.
2. **A árvore deixou o desenho mais lento. Porque a aceitaram?** Porque o pior caso é 0,54% de um frame. Mediu-se antes e depois, como pede a regra do projeto, e a medição não pede otimização. A alternativa, guardar cada ramo numa imagem, juntava código e uma fonte de erros (uma imagem que não se refaz quando devia) para ganhar menos de 0,5% do frame.
3. **Porque é que o resultado do HUD subiu tanto, de 25 para 86 µs?** Porque antes era uma imagem opaca, colada de uma vez, e agora são o fundo e duas linhas de letra grande, com bordas suaves que se misturam com o fundo em cada frame. Só aparece no fim da partida, com o mundo parado.
4. **Porque medem fora do ecrã?** Para medir só o desenho. O `flip` depende do monitor e da sincronização vertical, que não mudaram com a árvore.
5. **Porque é que a primeira chamada fica fora do relógio?** Porque monta o painel e escreve o texto, o que acontece uma vez por menu. Os frames que se repetem são os seguintes.
6. **Quanto custaram as imagens?** No pior caso, o menu principal, sobem 16 a 23 µs, e fica a 0,70% de um frame a 60 Hz. O HUD sobe ~2,5 µs e o hóquei 6 a 10 µs. Mediu-se sem e com imagens na mesma corrida, trocando o provider no locator.
7. **Porque abre uma janela, se mede fora do ecrã?** Porque o `load_images` converte as imagens para o formato da janela, e sem janela dá erro. A janela fica escondida, e o desenho continua a fazer-se numa superfície fora do ecrã.
