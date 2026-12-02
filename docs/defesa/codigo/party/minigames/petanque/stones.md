# `party/minigames/petanque/stones.py`

**Em resumo:** as pedras do campo da petanca. Onde estão e que forma têm vem de um ficheiro de texto (`stones.json`), e não do código. As bolas e o bolim batem nelas e ressaltam; uma bola no ar passa por cima.

## A ideia, sem código

Um campo de petanca a sério tem pedras e raízes que desviam as bolas: é parte do jogo saber contorná-las. Aqui são quatro pedras de forma irregular, sempre nos mesmos sítios, longe do círculo e dos sítios do bolim. Mudar uma pedra é mudar números no `stones.json`; o código não muda.

## O código, bloco a bloco

### O ficheiro de dados

**Problema:** as pedras são dados, não regras: o sítio e a forma de cada uma.

```json
{"x": 240, "y": 360, "points": [[-28, -10], [-8, -30], [22, -22], [30, 8], [6, 28], [-22, 20]]}
```

- `x` e `y`: o centro da pedra no campo (800 × 600, o círculo em baixo, a (400, 540)).
- `points`: os cantos, em relação ao centro, pela ordem à volta. Lados de comprimentos diferentes, para não serem polígonos regulares: parecem pedras, e a bola ressalta de forma menos previsível.
- A regra "sem números mágicos" do projeto: os dados de objetos vão para JSON, como os obstáculos do hóquei ([`obstacles.md`](../hockey/obstacles.md)).

### Constantes e `Stone`

**Problema:** o resto do jogo precisa de uma pedra como um valor simples: onde está e a forma.

```python
STONES_FILE: Path = Path(__file__).with_name("stones.json")
STONE_RESTITUTION: float = 0.4  # a stone gives back less than a ball: it does not ring, it thuds


@dataclass(frozen=True, slots=True)
class Stone:
    x: float
    y: float
    polygon: Polygon
```

- `Path(__file__).with_name(...)`: o ficheiro ao lado deste `.py`, seja qual for a pasta de onde se corre o jogo.
- **`STONE_RESTITUTION`:** 0,4. No choque, conta a menor das duas restituições (ADR 0012): uma bola (0,6) contra uma pedra ressalta com 40% da velocidade com que bateu. Uma pedra "não toca como metal".
- `Stone` é uma dataclass congelada ([`bases.md`](../../../../bases.md#dataclasses)): não muda depois de criada.
- A forma é um `Polygon` da física ([`body.md`](../../physics/body.md)), que só aceita polígonos convexos.

### `load_stones`: ler e validar

**Problema:** um erro no ficheiro tem de aparecer quando o jogo arranca, com uma mensagem clara, e não como uma bola que atravessa uma pedra a meio de uma partida.

```python
def load_stones(text: str) -> tuple[Stone, ...]:
    stones: list[Stone] = []
    for fields in field(json.loads(text), "stones"):
        points = tuple((float(x), float(y)) for x, y in field(fields, "points"))
        stones.append(Stone(float(field(fields, "x")), float(field(fields, "y")), Polygon(points)))
    return tuple(stones)


STONES: tuple[Stone, ...] = load_stones(STONES_FILE.read_text(encoding="utf-8"))
```

- `field` ([`data.md`](../../core/data.md)) dá um `ValueError` com o nome do campo em falta, em vez de um `KeyError` solto.
- `Polygon(points)` recusa menos de 3 pontos e formas côncavas: o GJK só funciona com convexos (P6 pp.10, 16).
- **`STONES`** lê-se uma vez, quando o módulo é importado. A simulação e o desenho usam o mesmo tuplo.

### Onde as pedras entram no jogo

- **Na simulação** ([`simulation.md`](simulation.md)): cada pedra vira um corpo parado (`is_static`), e a física testa a bola contra ela com o GJK ([`gjk.md`](../../physics/gjk.md)). A simulação recusa uma pedra fora do campo ou a menos de 48 do círculo ou de um sítio do bolim.
- **No desenho** ([`renderer.md`](renderer.md)): os cantos de cada pedra, no sítio dela, desenham-se a cinzento.
- **Não vão no estado:** nunca se mexem, por isso não há nada a mandar pela rede em cada tick. Os dois PCs leem o mesmo ficheiro.

## Porquê assim, e o que ficou de fora

- **Fixas num JSON,** e não geradas ao calhas: uma arena por semente obrigava a pôr a semente no estado e no lobby, que a Pinta já mostra (ADR 0046). Aqui o tópico é o GJK, não a geração procedural (ADR 0049).
- **Convexas:** uma pedra côncava teria de ser partida em convexos, como o L do hóquei. Não é preciso.
- **A IA ainda não as vê:** aponta como se o campo estivesse vazio. A procura com MINIMAX (#35) simula o lançamento com a física verdadeira, pedras incluídas.

## Matéria usada

| Tópico | Slides | No código |
|---|---|---|
| Formas convexas | P6 p.10 | o `Polygon` recusa côncavos |
| GJK | P6 p.16 | a bola contra as pedras, na física |
| Dados fora do código | P4 pp.30–31 (como o Type Object do hóquei) | o `stones.json` |

## O que dizer na defesa

- "As pedras são polígonos convexos irregulares lidos de um JSON. Viram corpos parados na física, e a bola bate nelas pelo teste círculo-polígono, que agora é o GJK."
- "Não vão no estado porque nunca mudam: os dois PCs leem o mesmo ficheiro."

## Perguntas que o docente pode fazer

1. **Porque é que têm de ser convexas?** Porque o GJK, como o SAT, só funciona com convexos. Uma forma côncava parte-se em convexas antes (P6 p.12).
2. **O que acontece se alguém puser uma pedra em cima do bolim?** A simulação recusa-a ao arrancar, com um `ValueError`: uma pedra tem de ficar a 48 (dois diâmetros de bola) do círculo e de cada sítio do bolim. A distância mede-se com o próprio GJK.
3. **Uma bola no ar bate numa pedra?** Não: passa por cima. Só os corpos no chão entram na grelha da física (ADR 0036).

Testes: [`tests/test_petanque_stones.py`](../../../tests/test_petanque_stones.md).
