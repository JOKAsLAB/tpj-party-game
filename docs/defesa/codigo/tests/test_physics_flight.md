# `tests/test_physics_flight.py`

**Em resumo:** estes testes confirmam, sozinhos, que uma bola atirada ao ar sobe e desce como na física do secundário, que cai exatamente onde a fórmula diz que vai cair, e que, enquanto voa, não trava nem choca com nada. Se alguém mudar a física e estragar o voo, um destes testes falha.

Os testes do voo em arco (`party/physics/body.py` e `party/physics/world.py`, ADR 0036). Comando: `python -m unittest tests.test_physics_flight`, na raiz e com o `.venv` ativo ([bases: Testes com unittest](../../bases.md#testes-com-unittest)).

## O código, bloco a bloco

### Importações, constantes e ajudantes

**Problema:** os testes precisam de bolas e mundos prontos a usar, e de um ciclo que avance o mundo até a bola aterrar.

```python
STEP: float = 1 / 60
LAUNCH_SPEED: float = 500.0  # world units per second up: a little over a second in the air
SIDE_SPEED: float = 60.0  # world units per second: one unit per step
PLACES: int = 9  # decimal places: the prediction and the flight agree to the rounding
MAX_STEPS: int = 10_000  # a flight longer than this is a bug


def _fly(world: PhysicsWorld, body: Body, dt: float = STEP) -> int:
    """Steps the world until `body` lands; returns how many steps that took."""
    for steps in range(1, MAX_STEPS + 1):
        world.step(dt)
        if body in world.landings:
            return steps
    raise AssertionError("the body never landed")
```

- `LAUNCH_SPEED` 500 com a gravidade de 980 dá 1,02 s no ar: 61,2 passos. Escolheu-se para a aterragem não calhar mesmo no fim de um passo, onde o arredondamento decidia de que lado ficava.
- `PLACES` 9: a previsão e o voo comparam-se com 9 casas decimais. Com o Euler, a diferença seria de píxeis; com a fórmula exata, só fica o arredondamento.
- `_fly` avança passo a passo até a bola aparecer em `landings` e diz quantos passos levou. O `MAX_STEPS` evita um ciclo infinito: um teste que nunca aterra falha com uma mensagem, em vez de ficar parado.
- `_ball` e `_world` (no ficheiro) fazem uma bola de raio 1 e um mundo com os corpos dados, como no `test_physics_api`.

### `FlyingBodyTest`: o corpo

**Problema:** um corpo com altura negativa, infinita ou uma parede no ar fariam a física dar disparates; têm de ser recusados ao criar.

- `test_a_body_starts_on_the_ground`: por omissão, `z` e `vz` são 0 e o corpo não está no ar. É o que garante que o hóquei não muda.
- `test_negative_or_not_finite_heights_and_speeds_are_rejected`: z −1, ∞ e NaN, e vz ∞ e NaN, dão `ValueError`.
- `test_a_body_on_the_ground_cannot_move_down`: no chão, uma velocidade vertical para baixo é recusada; o corpo nunca aterrava.
- `test_a_static_body_cannot_leave_the_ground`: uma parede com altura, ou a subir, é recusada.
- `test_airborne_means_above_the_ground_or_leaving_it`: no ar com `z` 1, no ar com `vz` 1 (o instante do lançamento), no chão a deslizar.

### `GravityTest`: z'' = −g

**Problema:** provar que a altura segue a parábola da ficha, e não uma aproximação.

```python
    def test_the_height_follows_the_parabola_at_every_step(self) -> None:
        ball = _ball(vz=LAUNCH_SPEED)
        world = _world(ball)
        steps_in_the_air = math.floor(2 * LAUNCH_SPEED / GRAVITY / STEP)
        for step in range(1, steps_in_the_air + 1):
            world.step(STEP)
            t = step * STEP
            with self.subTest(step=step):
                self.assertAlmostEqual(ball.z, LAUNCH_SPEED * t - GRAVITY * t * t / 2, places=PLACES)
                self.assertAlmostEqual(ball.vz, LAUNCH_SPEED - GRAVITY * t, places=PLACES)
```

- Em cada um dos 61 passos no ar, a altura tem de ser v·t − g·t²/2 e a velocidade v − g·t, com 9 casas decimais. Com o Euler semi-implícito, a altura ficava g·dt²/2 abaixo por cada passo, e o teste falhava logo no primeiro.
- `test_gravity_must_be_positive_and_finite`: 0, −1, ∞ e NaN são recusados no construtor do mundo.
- `test_the_world_uses_the_gravity_it_was_given`: com g = 2, uma bola a 1 para cima fica 1 s no ar; com passos de 0,5 s, aterra mesmo no fim do 2.º passo, em x = 1. Prova que o mundo usa a gravidade que recebeu, e não o `GRAVITY`, e o caso da aterragem no fim exato de um passo.
- `test_the_top_of_the_arc_is_v_squared_over_2g`: a altura máxima vista nos ticks nunca passa de v² ÷ (2·g) e fica a menos de g·dt²/8 dele, porque o topo cai no máximo a meio passo de um tick.
- `test_the_flight_takes_2v_over_g`: a bola aterra no passo em que se completam 2·v ÷ g segundos (o 62.º).

### `LandingTest`: cai onde a sombra dizia

**Problema:** é o «Feita quando» da issue: uma bola lançada cai onde a sombra dizia.

```python
        for name, (z, vz, vx, vy, dt) in launches.items():
            with self.subTest(name):
                ball = _ball(3.0, 4.0, vx, vy, z=z, vz=vz)
                time = time_to_land(z, vz, GRAVITY)  # in the air the shadow moves in a straight line
                _fly(_world(ball), ball, dt)
                self.assertAlmostEqual(ball.x, 3.0 + vx * time, places=PLACES)
                self.assertAlmostEqual(ball.y, 4.0 + vy * time, places=PLACES)
                self.assertEqual((ball.z, ball.vz), (0.0, 0.0))
```

- Cinco lançamentos: atirada para cima e de lado, largada de 40 a andar, atirada para baixo, com passos de 1/30 s e a aterrar logo no primeiro passo (de 0,5 s).
- Num jogo visto de cima, o `x` e o `y` da bola são a sombra no chão. No ar não há atrito, por isso a sombra anda em linha reta, a velocidade constante (1.ª lei de Newton, P6 p.2). O ponto de queda é a posição de partida mais a velocidade vezes o tempo no ar (`time_to_land`).
- O teste faz essa conta antes de voar, voa até aterrar e compara, com 9 casas decimais. A conta está no teste, e não no mundo. Usa o `time_to_land`, que o `_fly` também usa; por isso, o `time_to_land` tem um teste só dele, que o compara com a fórmula da parábola (`test_time_to_land_is_the_root_of_the_parabola`, abaixo).
- `test_a_ball_that_lands_mid_step_stops_there_for_the_rest_of_the_step`: a 100 de lado, aterra aos 0,2 s de um passo de 0,5 s; tem de ficar em x = 20, não em 50.
- `test_a_landing_is_reported_once_in_its_step`: no passo da aterragem, `landings` tem a bola; no seguinte, está vazia.
- `test_time_to_land_is_the_root_of_the_parabola`: o tempo do `time_to_land` dá mesmo altura 0 na fórmula, nunca negativo, 2·v ÷ g a partir do chão, e exatamente 0 para um corpo parado no chão.

### `AirTest`: no ar, nada lhe toca

**Problema:** provar que o voo não estraga o resto da física: no ar não há atrito nem choques, e no chão tudo fica como estava.

- `test_no_friction_in_the_air_and_friction_again_after_landing`: a velocidade de lado fica nos 200 o voo todo e, no passo depois de aterrar, desce friction × dt.
- `test_a_ball_on_the_ground_never_leaves_it`: 120 passos a deslizar com atrito, sempre com `z` e `vz` a 0 e sem aterragens.
- `test_a_ball_in_the_air_flies_over_another_ball`: a bola no ar passa por cima de uma parada, entre o 4.º e o 6.º passo, sem nenhum contacto e sem a mexer. Corre com as duas ordens na lista do mundo, porque o `_find_contacts` salta o corpo no ar num sítio diferente conforme ele é o primeiro ou o segundo do par.
- `test_a_fast_ball_on_the_ground_passes_under_a_ball_in_the_air`: uma bala a 100 por passo passa por baixo de uma bola no ar e anda o passo todo; a deteção contínua não a para.
- `test_a_ball_that_lands_on_another_pushes_it`: uma bola que cai em cima de outra dá um contacto no passo em que aterra, e as duas ficam a tocar-se, sem se sobreporem.

## Matéria usada

| Tópico | Slides | Nos testes |
|---|---|---|
| Balística e gravidade | ficha | `GravityTest`, `LandingTest` |
| 1.ª lei de Newton, inércia | P6 p.2 | a velocidade de lado constante no ar |
| Deteção contínua e time of impact | P6 pp.17–18 | a bala que passa por baixo; a bola que para no instante em que aterra |
| Narrow phase | P6 p.9 | a bola que aterra em cima de outra |

Fora dos slides: `subTest`, comparar com casas decimais, a fórmula exata em vez do Euler (ADR 0036).

## Perguntas que o docente pode fazer

1. **Como provam que a bola cai onde a sombra dizia?** Antes de lançar, o teste calcula o ponto de queda: a posição mais a velocidade de lado vezes o tempo no ar (`time_to_land`). Voamos até aterrar e comparamos, com 9 casas decimais, em cinco lançamentos diferentes. O `time_to_land` que entra na conta tem um teste próprio, que o compara com a fórmula da parábola.
2. **Porque é que os testes comparam com 9 casas e não com igualdade?** Porque os números do computador arredondam; a previsão e o voo fazem as mesmas contas por caminhos diferentes. 9 casas é muito abaixo de um píxel; com o Euler, a diferença seria de 5 píxeis.
3. **Como sabem que o hóquei não mudou?** Os corpos começam no chão, com `z` e `vz` a 0 (há um teste para isso e outro de 120 passos a deslizar), e os mais de 700 testes do hóquei passam sem mudanças.
