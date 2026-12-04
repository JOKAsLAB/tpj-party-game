# `tools/measure_broadphase.py`

**Em resumo:** este script mede quanto tempo leva um passo da física com muitas bolas, de 10 a 1000, primeiro com o mundo antigo, que testava todos os pares, e depois com a grelha. Também mede a grelha sozinha com vários tamanhos de célula, para escolher o melhor. Com 1000 bolas, o passo desceu de 784 ms para 9 ms.

A regra do `CLAUDE.md` é otimizar só com medição antes e depois. O [`measure_tick.md`](measure_tick.md) mede o hóquei, que tem só 15 corpos: aí a grelha não ganha nada. Este mede o caso para que a grelha existe, com centenas de corpos, como as gotas da Pinta. Corre-se na raiz do repositório, com o `.venv` ativo: `python -m tools.measure_broadphase` (ou com `--rev <commit>` para comparar com outro commit).

## O código, bloco a bloco

### Importações e constantes

**Problema:** medir quer uma cena parecida com a do jogo, sempre a mesma, e repetições que cheguem para o resultado não depender de um momento lento do PC.

```python
BEFORE_REV: str = "0cfeb60"  # a commit of main whose world still tests every pair
WORLD_PATH: str = "party/physics/world.py"
ARENA_WIDTH: float = 800.0  # world units: the hockey's arena
ARENA_HEIGHT: float = 600.0
WALL_THICKNESS: float = 40.0
BALL_RADIUS: float = 6.0  # world units: about a paint drop
MAX_SPEED: float = 300.0  # world units per second on each axis: a ball crosses the arena in a few seconds
BODY_COUNTS: tuple[int, ...] = (10, 50, 100, 200, 500, 1000)
CELL_SIZES: tuple[float, ...] = (8.0, 16.0, 32.0, 64.0, 128.0, 256.0)
SWEEP_COUNT: int = 500  # bodies in the cell size sweep
STEP: float = 1 / 60
STEPS: int = 60  # one second of play per repeat
REPEATS: int = 5  # the fastest repeat is the one least disturbed by the rest of the PC
SEED: int = 1
```

- A arena é a do hóquei, 800 × 600, e as bolas têm o tamanho aproximado de uma gota da Pinta.
- `BEFORE_REV` é um commit da `main` de antes da grelha, o último antes da Pinta, com o mesmo `world.py` que o último antes da grelha: o mundo desse commit é o «antes». O `bf8412e` onde se mediu deixou de existir com a reescrita do histórico de 30 nov.
- Cada repetição joga 1 s (60 passos); das 5, conta a mais rápida, como no `measure_tick`: as outras foram perturbadas pelo resto do PC.
- `SEED` fixa as posições e velocidades das bolas: as duas versões jogam exatamente a mesma cena.

### `_world_class`: o mundo de outro commit

**Problema:** comparar o antes e o depois no mesmo PC, na mesma corrida, sem ter de mudar de ramo.

```python
def _world_class(rev: str) -> type:
    source = subprocess.run(
        ["git", "show", f"{rev}:{WORLD_PATH}"], capture_output=True, text=True, encoding="utf-8", check=True
    ).stdout
    module = types.ModuleType(f"world_at_{rev}")
    exec(compile(source, f"{rev}:{WORLD_PATH}", "exec"), module.__dict__)
    return module.PhysicsWorld
```

- `git show <commit>:<ficheiro>` dá o texto do ficheiro nesse commit, sem mexer na pasta de trabalho.
- `types.ModuleType` cria um módulo vazio, e o `exec` corre o texto lá dentro: é como importar o `world.py` antigo com outro nome. Fica com a classe `PhysicsWorld` dele.
- O `world.py` antigo importa o `body` e o `collision` da pasta de trabalho. A grelha não lhes mexeu, por isso a comparação é só do mundo.
- O mesmo truque está no [`measure_own_goals.md`](measure_own_goals.md), para a IA antiga.

### `_walls` e `_balls`: a cena

**Problema:** as bolas têm de ficar dentro da arena e bater umas nas outras, como num jogo, e não fugir para longe.

- `_walls` faz quatro retângulos parados à volta da arena. As paredes são compridas: cobrem muitas células, o que também conta no custo.
- `_balls(count)` põe `count` bolas em sítios e velocidades ao acaso, com a semente fixa.

### `_step_us`: o tempo de um passo

**Problema:** o número que interessa é o custo de um passo do mundo inteiro, com a narrow phase, os impulsos e a deteção contínua, e não só a grelha.

- Monta um mundo novo com as paredes e as bolas, avança 60 passos e divide o tempo por 60. Repete 5 vezes e fica com a mais rápida.
- Chama-se com a classe do «antes» e com a do «depois», com a mesma cena.

### `_pairs`: a grelha sozinha

**Problema:** escolher o tamanho da célula, e saber quantos pares a grelha entrega à narrow phase.

- Enche a grelha com as caixas dos corpos e pede os pares; mede só isso, a mediana de 5.
- Devolve também quantos pares encontrou: é o trabalho que sobra para a narrow phase.

### `main`: as duas tabelas

- A primeira tabela, para 10 a 1000 bolas: o passo com todos os pares, o passo com a grelha, e os pares testados (n × (n − 1) ÷ 2 contra os que a grelha dá).
- A segunda, com 500 bolas: a grelha sozinha com células de 8 a 256.

## Números

Medido a 2026-11-30, no PC do António, com Python 3.14.7. «Todos os pares» é o `world.py` do commit `0cfeb60` (o `BEFORE_REV` da ferramenta; a medição fez-se com o `bf8412e`, que a reescrita do histórico apagou); «com a grelha», o da #26, com células de 64.

| Bolas | Todos os pares | Com a grelha | Pares testados: todos → grelha |
|---|---|---|---|
| 10 | 0,40 ms | 0,17 ms | 91 → 4 |
| 50 | 3,4 ms | 0,34 ms | 1 431 → 6 |
| 100 | 10,8 ms | 0,57 ms | 5 356 → 11 |
| 200 | 35,9 ms | 1,1 ms | 20 706 → 30 |
| 500 | 208 ms | 3,4 ms | 126 756 → 151 |
| 1000 | 784 ms | 9,1 ms | 503 506 → 614 |

- Um frame a 60 FPS tem 16,7 ms. Com todos os pares, 100 bolas já não cabiam num frame; com a grelha, 1000 cabem.
- Todos os pares: o dobro das bolas custa cerca do quádruplo, O(n²). Grelha: entre 1,9 e 2,7 vezes, perto de O(n).

A grelha sozinha, com 500 bolas:

| Célula | 8 | 16 | 32 | **64** | 128 | 256 |
|---|---|---|---|---|---|---|
| Tempo | 3,2 ms | 1,6 ms | 1,1 ms | **0,90 ms** | 0,99 ms | 1,6 ms |

- Células pequenas põem cada caixa em muitas células; as paredes, em centenas. Células grandes juntam caixas que estão longe. O mínimo está nos 64, que ficou como `CELL_SIZE` no `world.py`.

O outro lado, o hóquei, mediu-se com o [`measure_tick`](measure_tick.md): com 15 corpos, o tick passou de 157–165 para 261–266 µs, de 1,0% para 1,6% do frame (secção da broad phase de [`p06_fisica.md`](../../p06_fisica.md)).

## Matéria usada

| Tópico | Slides | No código |
|---|---|---|
| Broad phase, O(n²) | P6 pp.4–5 | a coluna «todos os pares», e os pares testados |
| Grelha uniforme e AABB | P6 pp.4–8 | a coluna «com a grelha», e o tamanho da célula |
| Game Loop: o orçamento do frame | P4 p.24 | os 16,7 ms com que se comparam os passos |

Fora dos slides: correr o código de outro commit com `git show` e `exec`, o mais rápido de várias repetições, a mediana.

## O que dizer na defesa

- "Medimos um passo da física com 10 a 1000 bolas, com o mundo antigo, que testava todos os pares, e com a grelha uniforme, na mesma corrida e com a mesma cena. Todos os pares crescem em O(n²): com 1000 bolas, um passo levava 784 ms. Com a grelha, a broad phase (P6 pp.4–8) entrega à narrow phase 614 pares em vez de 503 506, e o passo desce para 9,1 ms."
- "O tamanho da célula, 64, saiu da medição de 8 a 256. No hóquei, com 15 corpos, encher a grelha custa mais do que os pares que poupa: o tick passou de 1,0% para 1,6% do frame, o que não pede otimização."

## Perguntas que o docente pode fazer

1. **Porque não mediram com a Pinta?** A Pinta ainda não estava na `main` quando a grelha entrou, e as gotas vão viver em arrays (#25). Bolas do tamanho de uma gota numa arena do tamanho da do jogo são o mesmo caso.
2. **Como sabem que o «antes» é mesmo o código antigo?** É o `world.py` do commit `BEFORE_REV` (`0cfeb60`), lido do git, a correr na mesma corrida e com a mesma cena.
3. **Porque 64?** Mediu-se de 8 a 256, e 64 foi o mais rápido. É um pouco mais do que um taco do hóquei.
4. **E o hóquei, que ficou mais lento?** Com 15 corpos, encher a grelha custa mais do que os pares que poupa. Fica em 1,6% do frame; não se otimiza.
