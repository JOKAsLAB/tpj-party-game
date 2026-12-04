# `party/minigames/paint/shots.py`

**Em resumo:** os três tipos de disparo da Pinta (normal, rápido e largo) e as marcas no chão que os dão. Cada tipo é um modelo, lido de um ficheiro de dados, e cada bola que sai leva uma cópia do modelo que o jogador tem. As marcas aparecem de tempos a tempos, em sítios fixos, e quem passa por cima fica com esse tipo durante uns segundos.

## A ideia, sem código

Pensa num carimbo. Fazes o desenho uma vez, com todo o cuidado, e depois cada carimbadela é uma cópia, sem desenhar outra vez. Para outro desenho, pegas noutro carimbo. Aqui, cada carimbo é um tipo de disparo, e cada carimbadela é uma bola. É o padrão **Prototype** da P4 pp.15–17 ([`p04_padroes.md`](../../../../p04_padroes.md#prototype-pp1517)).

## O código, bloco a bloco

### Os dados: `shots.json`

**Problema:** os tipos de disparo são números (velocidade, raios, gotas), e mudá-los não devia obrigar a mexer no código.

```json
{
  "every_seconds": 8,
  "lasts_seconds": 6,
  "spots": [[400, 300], [400, 120], [400, 480]],
  "types": {
    "normal": {"colour": [245, 245, 245], "launch_speed": 400, "ball_radius": 6, "splat_radius": 40, "drops": 6},
    "fast": {"colour": [255, 210, 60], "launch_speed": 260, "ball_radius": 5, "splat_radius": 30, "drops": 4},
    "wide": {"colour": [120, 230, 140], "launch_speed": 400, "ball_radius": 9, "splat_radius": 56, "drops": 8}
  }
}
```

- **Os tipos**, pela ordem do ficheiro. O primeiro é o de sempre, com que todos começam. Cada um diz a cor (da marca no chão e do anel no jogador), a velocidade para cima, o raio da bola, o raio da mancha e quantas gotas atira.
- **O rápido** sobe a 260 em vez de 400: voa 0,53 s em vez de 0,82 s, chega antes, e pinta menos (raio 30, 4 gotas). **O largo** voa o mesmo que o normal, mas pinta mais (raio 56, 8 gotas). O alcance depende só da carga, nos três: carregar o mesmo leva ao mesmo sítio.
- **As marcas:** uma de cada vez, 8 s depois de a anterior ser apanhada (ou do começo), nos três sítios à vez, de cada tipo menos o normal, à vez. Quem apanha fica com o tipo 6 s.
- Os dados num ficheiro são a regra do `CLAUDE.md` (sem números mágicos; Type Object), como o `powerups.json` do hóquei.

### Constantes e o tipo `Direction`

**Problema:** o código precisa de saber onde está o ficheiro dos tipos, quantos tipos pode haver e como se guarda uma direção, com nomes em vez de números soltos.

```python
SHOTS_FILE: Path = Path(__file__).with_name("shots.json")
NO_SEAT: int = -1  # the seat of a prototype: it is nobody's ball until it is cloned
MIN_KINDS: int = 2  # the usual shot, and one at least to pick up
MAX_KINDS: int = 255  # a kind travels in one byte, and 255 means "no pick-up" in the state

Direction = tuple[float, float]  # cos and sin of a direction along the floor
```

- `Path(__file__).with_name(...)` é o ficheiro com esse nome na mesma pasta deste: funciona seja de onde for que o jogo corra.
- **`NO_SEAT`:** um protótipo não é de ninguém. Só o clone ganha um lugar.
- **Os limites dos tipos:** pelo menos dois (o normal e um para apanhar); no máximo 255, porque o tipo vai num byte do estado e o 255 quer dizer "não há marca".

### `Shot`: o protótipo

**Problema:** cada bola precisa dos números do seu tipo e de saber de quem é. Calcular o tempo de voo e as direções das gotas em cada disparo era trabalho repetido.

```python
@dataclass(slots=True)
class Shot:
    kind: int  # its place in the file, which the state carries
    name: str
    colour: Colour  # of its pick-up on the floor and of the ring round the player who holds it
    launch_speed: float  # world units per second upwards: it sets how long the ball flies
    flight_seconds: float
    ball_radius: float
    splat_radius: float  # world units round the landing point that the paint covers
    directions: tuple[Direction, ...]  # one for each drop of the splash, evenly round it
    seat: int = NO_SEAT

    def clone(self, seat: int) -> "Shot":
        shot = copy.copy(self)
        shot.seat = seat
        return shot
```

- **É o protótipo da P4 pp.15–17.** Faz-se um por tipo, ao ler o ficheiro, já com o tempo de voo (`flight_seconds`, pela balística: 2 × velocidade ÷ g) e com as direções das gotas (`directions`, uma a cada volta ÷ gotas) calculados.
- **`clone`** é o `clone` da p.17: um objeto novo, com os valores do protótipo e o lugar de quem atira. O `copy.copy` copia o objeto sem chamar o `__init__` e sem calcular nada de novo. A cópia é rasa: o tuplo das direções é o mesmo, e pode ser, porque um tuplo não se muda.
- **Não é `frozen`**, ao contrário dos outros dados: o clone muda o `seat` depois de copiar. Os protótipos nunca mudam, porque ninguém lhes escreve; um teste confirma-o.
- `"Shot"` entre aspas: dentro da própria classe, o nome ainda não existe quando o Python lê a anotação, e as aspas adiam-na.

### `ShotSchedule`: os protótipos e as marcas

**Problema:** o ficheiro diz também onde e de quanto em quanto tempo aparecem as marcas; este objeto guarda tudo junto, sem se poder mudar, e confere que as marcas ficam dentro da arena.

```python
@dataclass(frozen=True, slots=True)
class ShotSchedule:
    prototypes: tuple[Shot, ...]
    spots: tuple[tuple[float, float], ...]
    every_seconds: float
    lasts_seconds: float

    def check_spots(self, width: float, height: float) -> None:
        for x, y in self.spots:
            if not (0.0 <= x <= width and 0.0 <= y <= height):
                raise ValueError(f"pick-up spot ({x}, {y}) is off the {width} by {height} arena")
```

- Tudo o que o ficheiro diz, num objeto que não se muda: os protótipos pela ordem do ficheiro (o primeiro é o de sempre), os sítios das marcas, de quanto em quanto tempo aparecem e quanto tempo dura o efeito.
- **`check_spots`** resolve um problema que o `load_shots` não consegue ver: um sítio fora da arena. O ficheiro não sabe o tamanho da arena, e este módulo também não, porque o `state.py` importa o `SHOTS` daqui, e importar a arena de volta dava um import circular (dois módulos à espera um do outro). Por isso a arena chega como argumento, e quem a conhece, a simulação, chama-o ao carregar ([`simulation.md`](simulation.md)).
- As bordas contam como dentro (`<=`): uma marca em cima da parede ainda se apanha, porque quem está encostado tem o centro a 18 da parede e chega a 32.
- O porquê: um sítio negativo passava no `load_shots` e rebentava no `pack` do estado, que guarda x e y em dois bytes sem sinal (`H`); um sítio para lá da direita ou de baixo nunca era apanhado, e a marca seguinte nunca vinha.

### `load_shots`: ler e verificar o ficheiro

**Problema:** um erro no ficheiro tem de aparecer ao arrancar o jogo, com uma mensagem clara, e não a meio de uma partida.

```python
def load_shots(text: str) -> ShotSchedule:
    data = json.loads(text)
    prototypes: list[Shot] = []
    for kind, (name, fields) in enumerate(field(data, "types").items()):
        launch_speed = _positive(f"{name}: launch_speed", float(field(fields, "launch_speed")))
        drops = int(field(fields, "drops"))
        if drops < 0:
            raise ValueError(f"{name}: drops must not be negative, got {drops}")
        prototypes.append(Shot(
            kind, name, colour(name, field(fields, "colour")), launch_speed, time_to_land(0.0, launch_speed, GRAVITY),
            _positive(f"{name}: ball_radius", float(field(fields, "ball_radius"))),
            _positive(f"{name}: splat_radius", float(field(fields, "splat_radius"))),
            _directions(drops),
        ))
```

- **O número de cada tipo** é a sua ordem no ficheiro (`enumerate`). É esse número que vai no estado.
- **`field` e `colour`** vêm de `party/core/data.py` ([`data.md`](../../core/data.md)), os mesmos que os ficheiros do hóquei usam: um campo em falta ou uma cor estragada dão `ValueError` com o nome.
- **`_positive`** recusa uma velocidade ou um raio que não seja positivo e finito. **`_directions`** faz as direções das gotas com `cos` e `sin`, uma vez. Um número de gotas negativo também dá `ValueError`.
- No fim confere que há entre 2 e 255 tipos, pelo menos um sítio para as marcas, e tempos positivos.
- **`SHOTS`**, no fim do módulo, lê o ficheiro uma vez, quando o módulo carrega. O estado, a simulação e o desenho leem daqui.

## Matéria usada

| Tópico | Slides | No código |
|---|---|---|
| Prototype: criar objetos copiando um modelo | P4 pp.15–17 | `Shot` e `clone` |
| Type Object: os tipos como dados | P4 pp.30–31 | os tipos no `shots.json` |
| Balística: o tempo de voo | ficha da UC | `time_to_land(0, launch_speed, g)` |

Fora dos slides: `copy.copy` e a cópia rasa, `Path.with_name`, a anotação entre aspas.

## O que dizer na defesa

- "Cada tipo de disparo é um protótipo, da P4 pp.15–17, feito uma vez a partir do JSON, já com o tempo de voo e as direções das gotas. Cada bola leva um clone, com o lugar de quem a atirou."
- "Um tipo novo é uma entrada no ficheiro, não uma classe nova: é o que o Prototype resolve, comparado com a versão ingénua da p.16."

## Perguntas que o docente pode fazer

1. **Porque é que o clone é uma cópia rasa?** Porque o único valor partilhado que é um objeto, as direções, é um tuplo, que ninguém pode mudar. Copiar fundo copiava-o sem precisar.
2. **Porque não partilham o protótipo diretamente, sem clonar?** Porque cada bola tem o seu dono. O clone junta o que é do tipo e o que é da bola, e a bola leva-o até cair, para saber como pinta.
3. **O que acontece se o ficheiro tiver um erro?** O jogo não arranca: o `load_shots` corre quando o módulo carrega e dá `ValueError` a dizer o que está mal. Os testes estragam o ficheiro de quatro maneiras para o provar. Um sítio de marca fora da arena também para o arranque, com o `check_spots`, que a simulação chama ao carregar.
4. **Porque é que o rápido pinta menos?** Para haver escolha: chega antes, mas mancha menos. O largo voa o mesmo que o normal e mancha mais. Os números estão no ficheiro e mudam-se sem código.

Testes: [`tests/test_paint_shots.py`](../../../tests/test_paint_shots.md).
