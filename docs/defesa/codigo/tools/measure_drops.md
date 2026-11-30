# `tools/measure_drops.py`

**Em resumo:** este script compara três maneiras de guardar as gotas de tinta da Pinta, com as mesmas regras: em arrays (a do jogo), com um `Sprite` do pygame por gota, e com um objeto Python simples por gota. Mede o tempo por tick com 18 a 10 000 gotas no ar, e a memória por gota. No fim, mede o tick e o frame da Pinta. Serviu para a #25: o `design.md` pede o ECS comparado com sprites, com números.

Corre-se na raiz do repositório, com o `.venv` ativo: `python -m tools.measure_drops` (cerca de 50 s). A regra do `CLAUDE.md` é otimizar só com medição; aqui a medição diz se o ECS ganha e onde.

## O código, bloco a bloco

### Constantes

**Problema:** a comparação tem de ser justa e repetível: as mesmas gotas, os mesmos ticks, o mesmo número de repetições.

```python
COUNTS: tuple[int, ...] = (18, 100, 1_000, 10_000)  # drops in the air at once; 18 was the game's MAX_DROPS, 16 now
TICKS: int = 300  # five seconds of play for each count
REPEATS: int = 3  # the fastest repeat is the one least disturbed by the rest of the PC
FRAMES: int = 2_000
SEED: int = 25  # the same drops for the three ways, every run
SPAWNS: int = 4_096  # drops made beforehand, used in turn: the timing does not include the random numbers
```

- **18** era o máximo do jogo quando se mediu, na #25; a #29 baixou-o para 16, e a diferença de 2 gotas não muda as conclusões; os outros mostram como cada maneira cresce.
- **O mais rápido de 3:** o mais rápido é o que o resto do PC menos atrapalhou, como no `measure_tick` ([`measure_tick.md`](measure_tick.md)).
- **As gotas fazem-se antes:** 4096 gotas ao calhas, com a semente 25, sorteadas antes de medir. Assim, o sorteio não entra no tempo, e as três maneiras recebem as mesmas gotas pela mesma ordem.
- No topo, `SDL_VIDEODRIVER=dummy`: o frame desenha-se sem janela, como no smoke test ([`__main__.md`](../party/__main__.md)).

### `Landings`: a pintura de mentira

**Problema:** as três maneiras têm de provar que fazem o mesmo, e pintar o chão ia pesar no tempo de forma diferente da das gotas.

```python
class Landings:
    __slots__ = ("count", "sum")

    def __call__(self, x: float, y: float, seat: int) -> None:
        self.count += 1
        self.sum += x + y + seat
```

- Em vez de pintar, conta as aterragens e soma onde foram. No fim, as três maneiras têm de dar a mesma contagem e a mesma soma (com a folga dos arredondamentos, `math.isclose`). A tabela diz «yes» ou «NO».

### As duas maneiras com objetos: `SpriteDrop` e `ObjectDrop`

**Problema:** comparar o ECS com um objeto por gota, com o mesmo voo.

```python
class SpriteDrop(pygame.sprite.Sprite):
    def update(self, gravity: float, dt: float, paint: Landings) -> None:
        fall = gravity * dt
        height = self.z + (self.vz - fall / 2.0) * dt
        if height > 0.0:
            ...  # the same flight as fly
            return
        time_left = time_to_land(self.z, self.vz, gravity)
        paint(self.x + self.vx * time_left, self.y + self.vy * time_left, self.seat)
        self.kill()
```

- **`SpriteDrop`** é a maneira habitual no pygame: cada gota é um `Sprite` com o seu `update`, num `Group` que o chama para todas (PyGame 101). Quando cai, pinta e sai de todos os grupos com o `kill`. As contas são as do `fly` e do `land` ([`drops.md`](../party/minigames/paint/drops.md)).
- **`ObjectDrop`** é um objeto Python simples, com `__slots__` e sem pygame, numa lista. O `update` devolve `True` quando a gota caiu, e a lista refaz-se sem as que caíram. Separa o custo de ter um objeto por gota do custo do próprio `Sprite`.

### As três corridas: `run_arrays`, `run_sprites`, `run_objects`

**Problema:** as gotas no ar têm de ficar sempre no mesmo número, para o tempo por tick valer para esse número.

```python
def run_arrays(count: int, spawns: list[Spawn], paint: Landings) -> None:
    drops = Drops(count)
    made = 0
    for tick in range(TICKS + 1):
        while drops.count < count:  # a new drop for each one that landed
            drops.add(*spawns[made % SPAWNS])
            made += 1
        if tick == TICKS:
            return
        fly(drops, GRAVITY, DT)
        land(drops, paint)
```

- Em cada tick, primeiro repõe as gotas que caíram, depois corre o tick. Assim mede também o nascer e o morrer das gotas, que é onde os objetos custam mais (criar um `Sprite` e metê-lo no `Group`).
- As três funções fazem o mesmo, cada uma à sua maneira. O `WAYS` junta-as num dicionário, pela ordem da tabela.

### Tempo, memória e a Pinta

- **`_tick_us`** corre uma maneira 3 vezes e fica com o tempo por tick mais rápido, e com as aterragens da última, para a comparação.
- **`_bytes_per_drop`** mede com o `tracemalloc`, que conta a memória que o Python reserva, quanto ocupam 10 000 gotas de cada maneira, já feitas, e divide por gota.
- **`_game_tick_us`** e **`_game_draw_us`** medem a Pinta a sério, IA contra IA: um tick, numa partida inteira pelo game loop, e um frame a meio da partida, numa imagem fora do ecrã.

## Números

Medido a 2026-11-30, no PC do António, em duas corridas (microssegundos por tick):

```text
  drops      ECS, arrays   Sprite + Group    objects, list   same landings
     18              9.6              8.2              5.0   yes
    100             51.1             47.8             26.9   yes
   1000            507.9            754.3            260.9   yes
  10000           5181.1          41802.1           2856.0   yes

Memory per drop, 10000 drops: ECS, arrays 49 B, Sprite + Group 414 B, objects, list 97 B

The Pinta, the AI against the AI: a tick 97.9 us, a frame 108.2 us
```

- **ECS contra sprites:** a 10 000 gotas, 8 vezes mais rápido e 8 vezes menos memória. O `Group` guarda cada sprite num dicionário, e o `kill` tira-o de todos os grupos.
- **ECS contra objetos simples:** cerca de 2 vezes mais lento, com metade da memória. Em CPython, cada leitura de um `array` cria um `float` novo; num objeto, o `float` já existe.
- **Com 18 gotas**, as diferenças são de poucos microssegundos, e as do pygame e dos objetos variam muito entre corridas (8,2 a 13,4 µs e 5,0 a 8,6 µs): é tão pouco trabalho que o ruído do PC pesa.
- A explicação dos números está em [`p09_engines.md`](../../p09_engines.md) e no ADR 0040.

## Matéria usada

| Tópico | Slides | No código |
|---|---|---|
| ECS e data oriented design | P9 pp.7–8 | `run_arrays`, contra `run_sprites` e `run_objects` |
| Sprites e grupos do pygame | PyGame 101 | `SpriteDrop`, `pygame.sprite.Group` |
| Game Loop: o orçamento do frame | P4 p.24 | o tick e o frame da Pinta |

Fora dos slides: o `tracemalloc`, a semente fixa, medir o mais rápido de várias repetições.

## O que dizer na defesa

- "Medimos as gotas de três maneiras com as mesmas regras e as mesmas gotas, e a ferramenta confirma que caem nos mesmos sítios. O ECS é 8 vezes mais rápido do que os sprites a 10 000 gotas e gasta 49 bytes por gota; mas em Python, um objeto simples por gota é 2 vezes mais rápido do que os arrays."

## Perguntas que o docente pode fazer

1. **Como sabem que a comparação é justa?** As três maneiras recebem as mesmas gotas pela mesma ordem, fazem as mesmas contas, e a ferramenta confere que contam as mesmas aterragens nos mesmos sítios.
2. **Porque é que também mediram objetos simples, se o slide fala de sprites?** Para saber de onde vem a diferença. Os sprites perdem pelo trabalho do `Group`; os objetos simples mostram que, em Python, o ECS em arrays não ganha em tempo, só em memória.
3. **Porque repõem as gotas em cada tick?** Para o número de gotas no ar ficar fixo e para medir também o nascer e o morrer, que é onde criar objetos custa.
