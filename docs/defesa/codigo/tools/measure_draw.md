# `tools/measure_draw.py`

**Em resumo:** este script mede quanto tempo leva a desenhar a interface sozinha (um menu, as opções do fim da partida e o marcador nas suas três formas), sem o jogo por baixo. Serviu para saber quanto custou passar a interface para a árvore da #17: mediu-se antes e depois, no mesmo portátil. Ficou mais lento, mas o pior caso gasta 0,5% de um frame, e por isso não se otimizou.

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
from party.core.state import Outcome
from party.minigames.hockey.simulation import GOALS_TO_WIN, HockeySimulation
from party.screens import END_INPUT_DELAY_NS, MainMenuScreen, MatchOverScreen, Screen

FRAMES: int = 2_000
REPEATS: int = 5  # the fastest repeat is the one least disturbed by the rest of the PC
NS_PER_US: int = 1_000

Draw = Callable[[pygame.Surface], None]
```

- `time.perf_counter_ns` é o relógio mais fino do Python, em nanossegundos ([bases: Tempo em nanossegundos](../../bases.md#tempo-em-nanossegundos)).
- Usa os ecrãs e o HUD verdadeiros, e o `WINDOW_SIZE` da `app.py`: mede-se o que o jogo desenha, e não uma versão de laboratório.
- 2000 frames são uns 33 s de jogo a 60 FPS. Mede-se 5 vezes, e conta a mais rápida, como no `measure_tick`: as outras foram perturbadas pelo resto do PC (o antivírus, o browser).
- `Draw` é o tipo «uma função que recebe uma superfície e desenha nela» ([bases: Funções](../../bases.md#funções)). Todas as partes medidas têm esta forma.

### `_draw_us`: o tempo de um desenho

**Problema:** o primeiro desenho de um ecrã escreve o texto, que é caro e só acontece uma vez. Medi-lo junto com os outros enganava a média.

```python
def _draw_us(draw: Draw) -> float:
    """Microseconds per call of `draw`, the fastest of the repeats, on an off-screen surface (no
    window, no flip). One call before the timing renders the text, as the first frame does."""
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

- Desenha numa superfície fora do ecrã, sem janela e sem `flip`. Mede-se o desenho, e não o tempo de mostrar a imagem, que depende do monitor.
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

### `main`: as cinco partes

```python
def main() -> None:
    pygame.init()
    try:
        start = HockeySimulation().initial_state()
        won = replace(start, score=(GOALS_TO_WIN, 0), outcome=Outcome.SEAT_0_WON)
        playing, in_room, over = Hud(), Hud(local_seat=0), Hud()
        parts: dict[str, Draw] = {
            "main menu": MainMenuScreen().draw,
            "end of a match, options on": _match_over().draw,
            "HUD, score": lambda surface: playing.draw(surface, start),
            "HUD, score and TU": lambda surface: in_room.draw(surface, start),
            "HUD, score and result": lambda surface: over.draw(surface, won),
        }
        for name, draw in parts.items():
            print(f"{name}: {_draw_us(draw):.1f} us per frame, off-screen (fastest of {REPEATS} x {FRAMES})")
    finally:
        pygame.quit()
```

- O `try`/`finally` fecha o pygame mesmo que a medição rebente a meio ([bases: Erros](../../bases.md#erros-raise-try-e-with)).
- `start` é o estado inicial do hóquei, 0-0. `won` é uma cópia com a esquerda a ganhar 5-0: o `replace` faz uma cópia com os campos mudados ([bases: Dataclasses](../../bases.md#dataclasses)).
- **Três HUD, um por forma:** só o marcador (contra a IA), o marcador com o «TU» (em rede, lugar 0) e o marcador com o resultado. Cada um tem o seu objeto, para a cache de um não servir a outro.
- O `MainMenuScreen().draw` é o método de um objeto, guardado sem o chamar. Os `lambda` embrulham o `draw` do HUD, que pede também o estado, na forma `Draw`.
- **O menu principal e o fim também pintam o fundo.** O menu principal enche a janela toda com a cor do fundo antes do painel, e isso entra no tempo dele. O fim desenha por cima do `Screen()`, que não pinta nada, e por isso mede só o painel.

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

## Matéria usada

| Tópico | Slides | No código |
|---|---|---|
| Game Loop: o render, uma vez por frame | P4 p.24 | cada `draw` medido é o que o loop chama em cada frame |
| Scene graph | P9 p.16 | o custo de desenhar a interface nó a nó ([`node.md`](../party/ui/node.md)) |

Fora dos slides: o orçamento de 16,6 ms por frame, o mais rápido de várias repetições, o antialiasing e a mistura de píxeis transparentes.

## Perguntas que o docente pode fazer

1. **Porque um script novo, se já tinham o `measure_tick`?** Porque o `measure_tick` desenha o hóquei e o HUD juntos, e a arena custa muito mais do que a interface. Uma diferença de 0,7 µs no marcador perdia-se no ruído do desenho da arena.
2. **A árvore deixou o desenho mais lento. Porque a aceitaram?** Porque o pior caso é 0,54% de um frame. Mediu-se antes e depois, como pede a regra do projeto, e a medição não pede otimização. A alternativa, guardar cada ramo numa imagem, juntava código e uma fonte de erros (uma imagem que não se refaz quando devia) para ganhar menos de 0,5% do frame.
3. **Porque é que o resultado do HUD subiu tanto, de 25 para 86 µs?** Porque antes era uma imagem opaca, colada de uma vez, e agora são o fundo e duas linhas de letra grande, com bordas suaves que se misturam com o fundo em cada frame. Só aparece no fim da partida, com o mundo parado.
4. **Porque medem fora do ecrã?** Para medir só o desenho. O `flip` depende do monitor e da sincronização vertical, que não mudaram com a árvore.
5. **Porque é que a primeira chamada fica fora do relógio?** Porque monta o painel e escreve o texto, o que acontece uma vez por menu. Os frames que se repetem são os seguintes.
