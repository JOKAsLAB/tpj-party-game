# `tests/test_paint_simulation.py`

**Em resumo:** joga a Pinta tick a tick, sem janela, e confirma as regras: os jogadores andam e apontam, um toque dispara uma bola que cai onde devia e pinta à volta, carregar mais leva mais longe, a tinta de um tapa a do outro, o marcador é a percentagem do chão, e aos 60 s ganha quem tem mais, ou é empate.

Os testes das regras da Pinta (`party/minigames/paint/simulation.py`, [explicação](../party/minigames/paint/simulation.md)). Comando: `python -m unittest tests.test_paint_simulation`, na raiz e com o `.venv` ativo. São 22 testes.

## O código, bloco a bloco

### Constantes e auxiliares

```python
DT: float = 1 / TICK_RATE
FLIGHT_TICKS: int = math.ceil(FLIGHT_SECONDS * TICK_RATE)  # a ball shot in tick 1 lands in this tick
COOLDOWN_TICKS: int = math.ceil(SHOT_COOLDOWN * TICK_RATE)
THREE_QUARTERS_TICKS: int = TICK_RATE * 3 // 4  # a charge of 0.75: seat 1 then reaches MIN_RANGE in front of seat 0


def _intents(
    move_x: float = 0.0, move_y: float = 0.0, turn: float = 0.0, charging: bool = False, released: bool = False
) -> tuple[PlayerIntent, PlayerIntent]:
    """Seat 0 does what the arguments say; seat 1 stands still."""


TAP: tuple[PlayerIntent, PlayerIntent] = _intents(released=True)  # a Charge and a Release in the same tick
IDLE: tuple[PlayerIntent, PlayerIntent] = _intents()
```

- **`FLIGHT_TICKS`:** 0,82 s de voo são 48,98 ticks, por isso uma bola atirada no tick 1 cai no tick 49.
- **`TAP`:** um toque é premir e largar no mesmo tick. A intenção fica com `released` ligado e `charging` desligado.
- **`Match`** é um ajudante que guarda a simulação e o último estado, para um teste se ler como o que os jogadores fazem (`match.play(TAP)`, `match.charge(TICK_RATE)`).

### O início

- A partida começa no tick 0, com o chão limpo, 0–0, a jogar, e 3600 ticks pela frente.
- Os jogadores começam afastados, virados um para o outro: o da esquerda aponta para a direita (cos = 1) e o da direita para a esquerda (cos = −1).
- A arena é a grelha: 40 × 20 = 800 e 30 × 20 = 600. O `cell_at` conta as casas por linhas, a partir do canto de cima à esquerda.

### Mover e apontar

- Um segundo com o stick para a direita anda 220, a `PLAYER_SPEED`.
- Cinco segundos para cima e para a esquerda deixam o jogador encostado ao canto, e não fora da arena.
- Rodar com `turn = 1` aumenta o ângulo: no ecrã, roda no sentido dos ponteiros do relógio.

### Disparar

```python
    def test_the_ball_lands_where_the_charge_says_and_paints_round_it(self) -> None:
        match = Match()
        match.play(TAP)
        landed = match.play(IDLE, FLIGHT_TICKS - 1)
        self.assertIn(PaintEvent.SPLAT, landed.events)
        self.assertEqual(landed.balls, ())
        x, y = START[0][0] + MIN_RANGE, START[0][1]  # a tap reaches MIN_RANGE, along the aim
        self.assertEqual(landed.floor[cell_at(x, y)], paint_of(0))
        self.assertEqual(landed.floor[cell_at(x + SPLAT_RADIUS + CELL_SIZE, y)], NO_PAINT)
        self.assertEqual(landed.floor[cell_at(START[0][0], START[0][1])], NO_PAINT)  # not where it left
```

- **Um toque** cai 80 à frente do jogador, no tick 49, e pinta essa casa com a cor do lugar 0. Uma casa para lá da mancha fica limpa, e a casa de onde a bola saiu também: a tinta está onde a bola caiu, e não pelo caminho.
- **Carga cheia** (60 ticks a carregar) cai a 400. A carga volta a 0 depois do disparo.
- **A carga cresce** com o tempo (meio segundo dá 0,5) e para em 1.
- **`landing_point`** fica à distância do `shot_range` da carga.
- **O intervalo:** um segundo toque logo a seguir perde-se; depois do intervalo, sai outra bola.
- **Os lugares das bolas:** o voo (0,82 s) é mais curto do que 4 intervalos (1 s), e a disparar sempre que pode, um jogador nunca tem mais de 4 bolas no ar. Assim os 8 lugares do estado chegam sempre, e a simulação não precisa de contar.

### O marcador

```python
    def test_paint_over_the_other_seats_takes_its_cells(self) -> None:
        """Seat 1 charges three quarters (320 world units) and lands where a tap of seat 0 lands next."""
```

- **A percentagem:** depois de uma mancha, o marcador do lugar 0 é as casas da sua cor × 100 ÷ 1200, arredondado para baixo.
- **Tinta por cima:** o lugar 1, a 600, carrega 3/4 (alcance 320) e cai em 280, onde a seguir cai um toque do lugar 0 (200 + 80). As casas passam a ser do lugar 0, e o marcador troca: o que o lugar 1 tinha passa todo para o 0.

### O fim

- O relógio desce um tick de cada vez, e a partida dura 60 × 60 = 3600 ticks.
- Com um toque do lugar 0 durante a partida, o fim dá-lhe a vitória. Com o chão limpo, 0–0 é empate.
- Depois do fim, nada mexe: os jogadores, as bolas, o chão e o relógio ficam iguais, mesmo com intenções de andar e disparar.
- Três intenções para dois lugares dão erro.

## Matéria usada

| Tópico | Slides | No código |
|---|---|---|
| Subclass Sandbox e fim por tempo | P4 pp.28–29 | o fim aos 3600 ticks, vitória e empate |
| Update Method | P4 pp.25–26 | o jogador anda, roda e carrega em cada tick |
| Balística | ficha da UC | a bola cai no tick e no sítio previstos |

## O que dizer na defesa

- "Os testes jogam a Pinta tick a tick: um toque cai 80 à frente no tick 49 e pinta à volta, a carga cheia cai a 400, a tinta de um tapa a do outro e o marcador troca, e aos 3600 ticks ganha quem tem mais, ou é empate."

## Perguntas que o docente pode fazer

1. **Como sabem em que tick a bola cai?** 2 × 400 ÷ 980 ≈ 0,816 s, que são 48,98 ticks: cai no tick 49. O teste deixa passar os ticks e procura o `SPLAT`.
2. **Como testam a tinta por cima?** Põem as duas bolas a cair no mesmo sítio, uma de cada lugar, e veem as casas e o marcador trocarem de dono.
3. **Porque é que o teste das bolas no ar compara as constantes?** Porque é o intervalo que garante o limite; o teste falha se alguém mudar o voo ou o intervalo sem mudar os lugares do estado.
