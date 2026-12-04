# `tools/measure_floor.py`

**Em resumo:** mede quanto se poupa ao partilhar a tinta do chão da Pinta. Compara três maneiras de guardar a tinta das 1200 casas (um objeto e uma imagem por casa; uma lista de referências a 3 objetos; bytes que apontam para 3 objetos) e mede o tempo de desenhar o chão inteiro com e sem o ladrilho partilhado. Serviu para a #28 (Flyweight, P4 pp.8–11).

Corre-se na raiz do repositório, com o `.venv` ativo: `python -m tools.measure_floor` (cerca de 10 s).

## O código, bloco a bloco

### Constantes e o chão de teste

**Problema:** medir as três maneiras de guardar a tinta num chão que use as três tintas, e repetir a medição para o ruído do PC não decidir o resultado.

```python
REPEATS: int = 5  # the fastest repeat is the one least disturbed by the rest of the PC
FLOORS: int = 200  # whole floors drawn in each repeat


def _floor() -> bytearray:
    return bytearray(paint_of(cell % 2) if cell % 3 else 0 for cell in range(CELLS))
```

- O chão de teste tem as três tintas em uso: um terço limpo, o resto às riscas dos dois lugares. Um chão todo da mesma tinta não mostrava nada sobre a partilha.
- **O mais rápido de 5** repetições de 200 chãos, como nas outras ferramentas ([`measure_drops.md`](measure_drops.md)).

### A memória: `_pixels`, `_held` e `_memory`

**Problema:** a memória de um objeto Python e a de uma imagem do pygame vivem em sítios diferentes, e têm de se contar as duas.

```python
def _pixels(surface: pygame.Surface) -> int:
    return surface.get_width() * surface.get_height() * surface.get_bytesize()
```

- **Os píxeis** de uma `Surface` estão na memória do SDL, a biblioteca por baixo do pygame, que o `tracemalloc` não vê. Contam-se à mão: largura × altura × bytes por píxel (4).
- **`_held`** constrói uma coisa com o `tracemalloc` ligado e devolve quanta memória do Python ficou ocupada.
- **`_memory`** mede as três maneiras:
  - **um `Ink` e um ladrilho por casa:** 1200 objetos e 1200 imagens, sem partilha nenhuma;
  - **uma lista de referências a 3 `Ink`:** o mapa do slide p.11, com 1200 referências e 3 ladrilhos;
  - **bytes que são índices para os 3 `Ink`:** o jogo, com 1200 bytes e 3 ladrilhos.

### O tempo: `_fill`, `_speckle` e `_blit`

**Problema:** saber quanto custa desenhar o chão com salpicos, com e sem o ladrilho partilhado.

- **`_fill`** pinta cada casa só com a cor, como o chão da #24, sem salpicos. Serve de referência.
- **`_speckle`** desenha a mesma imagem que o ladrilho, mas em cada casa, de cada vez: a cor e os quatro salpicos. É o desenho sem Flyweight.
- **`_blit`** cola, em cada casa, o ladrilho partilhado da sua tinta. É o jogo.
- Cada uma desenha o chão inteiro, as 1200 casas. No jogo, o desenho só repinta as casas que mudaram ([`renderer.md`](../party/minigames/paint/renderer.md)); isto é o pior caso, o de uma partida nova.

## Números

Medido a 2026-11-30, no PC do António, em duas corridas:

```text
The ink of 1200 cells: Python objects and pixels
  an Ink and a tile per cell                  313.6 KiB objects   1875.0 KiB pixels
  a list of references to 3 Inks                9.7 KiB objects      4.7 KiB pixels
  bytes, indices into 3 Inks (the game)         1.3 KiB objects      4.7 KiB pixels

The whole floor drawn once, the fastest of 5 x 200:
  filled, no speckles (#24)                    2389 us
  speckles drawn in each cell                  5263 us
  shared tiles (the game)                      2173 us
```

- **Píxeis:** 1200 ladrilhos de 20 × 20 × 4 bytes são 1875 KiB; 3 ladrilhos são 4,7 KiB.
- **Objetos:** sem partilha, 314 KiB; com bytes, 1,3 KiB. A lista de referências fica no meio: cada referência ocupa 8 bytes.
- **Tempo:** com o ladrilho, o chão com salpicos desenha-se em 2,2 ms, mais depressa do que a cor sozinha (2,4–2,6 ms) e do que os salpicos casa a casa (5,3–5,5 ms). Colar uma imagem pronta é uma só chamada; os salpicos casa a casa são cinco.

## Matéria usada

| Tópico | Slides | No código |
|---|---|---|
| Flyweight: partilhar o estado intrínseco | P4 pp.8–11 | as três maneiras de guardar a tinta, e o ladrilho partilhado |

Fora dos slides: o `tracemalloc`, e a memória das imagens do SDL contada à mão.

## O que dizer na defesa

- "Medimos o Flyweight do chão: sem partilha, as 1200 casas gastariam 1875 KiB de píxeis e 314 KiB de objetos; com três tintas partilhadas, gastam 4,7 KiB e 1,3 KiB. E desenhar o chão inteiro com salpicos leva 2,2 ms, contra 5,3 ms sem partilha."

## Perguntas que o docente pode fazer

1. **Porque contam os píxeis à mão?** Porque a imagem de uma `Surface` vive na memória do SDL, que o `tracemalloc` do Python não vê. Só o objeto Python à volta dela aparece.
2. **Porque é que o ladrilho é mais rápido do que a cor sozinha?** Porque pintar uma cor e colar uma imagem pronta custam quase o mesmo, uma chamada cada. A diferença está dentro do ruído; o que importa é que os salpicos não custam nada a mais.
