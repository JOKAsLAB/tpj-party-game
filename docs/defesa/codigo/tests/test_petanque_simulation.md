# `tests/test_petanque_simulation.py`

**Em resumo:** joga a petanca tick a tick, com intenções escritas à mão, e confirma as regras: quem tem o ponto e quantos vale, de quem é a vez, onde a bola cai e para, o que sai do campo, o fim da ronda e o fim da partida.

Os testes das regras da petanca (`party/minigames/petanque/simulation.py`, [explicação](../party/minigames/petanque/simulation.md)). Comando: `python -m unittest tests.test_petanque_simulation`, na raiz e com o `.venv` ativo. São 38 testes.

## O código, bloco a bloco

### Constantes

**Problema:** os testes precisam de cargas, tempos e tolerâncias com nome, tirados das regras e não escritos à mão.

```python
CHARGE_TICKS: int = round(CHARGE_SECONDS * TICK_RATE)  # holding the charge this long is a full charge
HALF_TICKS: int = CHARGE_TICKS // 2  # a charge of 0.5
SETTLE_TICKS: int = 10 * TICK_RATE  # far longer than any throw takes to stop; past it a test fails
ROLL_STEP: float = LANDING_KEEP * MAX_RANGE / FLIGHT_SECONDS * DT / 2 + 1e-9
```

- 72 ticks são uma carga cheia; 36, meia.
- **`SETTLE_TICKS`:** 10 s. Se as bolas não pararem até lá, o teste falha em vez de ficar preso.
- **`ROLL_STEP`:** a física anda em ticks, por isso a bola para até meio tick antes do `stop_distance`. Esta é a tolerância, para a bola mais rápida.

### `Match`: um jogo que se lê como o que os jogadores fazem

**Problema:** escrever "o lugar 0 carrega meio e larga" em vez de 37 chamadas ao `update`.

```python
    def throw(self, charge_ticks: int, turn: float = 0.0, turn_ticks: int = 0) -> PetanqueState:
        seat = self.state.thrower
        self.events = PetanqueEvent(0)
        for _ in range(turn_ticks):
            self.play(seat, PlayerIntent(turn=turn))
        for _ in range(charge_ticks):
            self.play(seat, PlayerIntent(charging=True))
        before = self.state
        self.play(seat, PlayerIntent(released=True))
```

- Quem tem a vez roda, carrega e larga; o outro não faz nada. Os eventos juntam-se com `|`, para um teste ver um LAND que aconteceu ticks depois.
- O `Match` usa a simulação diretamente, sem game loop: cada `step` é um tick.

### `score_round` e `next_thrower`: as funções puras

**Problema:** a regra dos pontos e a da vez testam-se sem física, com bolas postas à mão.

```python
def _ahead(distance: float, seat: int = 0) -> BallState:
    return BallState(seat, 0.0, distance)
```

- Uma bola a `distance` do bolim posto em (0, 0).
- **Pontos:** sem bolas, ninguém pontua; com um só lugar em jogo, contam todas as suas; o dono do ponto conta só as mais perto do que a melhor do outro; a distância conta em todas as direções (não só em y); uma bola do dono do ponto à mesma distância que a melhor do outro não conta; bolas à mesma distância e bolim fora não dão nada.
- **A vez:** lança quem não tem o ponto, mesmo que já tenha lançado; sem ponto, lança outra vez o último; um lugar sem bolas passa ao outro; sem bolas, `None`.

### O arranque, o lançamento e a vez, jogados

**Problema:** provar as regras no jogo a correr, com física.

- **Arranque:** a 1.ª ronda espera pelo lugar 0, com o bolim no 1.º sítio. Sítios vazios ou fora do campo dão erro.
- **Mira:** roda e para no limite. **Carga:** cresce enquanto se prime, até cheia. Um tick sem carregar nem largar, como o da pausa ou da perda de foco, perde-a, e o toque seguinte cai no alcance mínimo; antes da correção, este teste falhava. **Quem espera** não mexe em nada.
- **Lançamento:** a bola sai do círculo e ninguém joga até ela parar. Cai onde a mira e a carga diziam (`landing_point`) e para onde o `stop_distance` diz, menos meio tick.
- **Bola fora:** uma bola que cai fora do campo sai, e quem a lançou lança outra vez.
- **Choque:** uma bola que rola contra outra empurra-a e abranda.
- **O tiro:** uma bola que cai meio por cima do bolim bate-lhe à velocidade do voo, antes do corte para 35%. O bolim anda o que a conta dá: o impulso de frente dá-lhe (1 + e)·m_bola/(m_bola + m_bolim) da velocidade da bola (P6 p.2), e o chão trava-o em v²/2f. A tolerância é um tick de caminho, como no `ROLL_STEP`. Com o corte antes do choque, andava cerca de 8 vezes menos.
- **Bolim a rolar:** a vez só passa com o bolim parado. Uma bola empurra-o, e no último tick da MOVING ele já estava onde ficou.
- **Vez:** quem não tem o ponto lança, mesmo duas vezes seguidas. A ronda acaba depois da última bola, com os pontos de quem tem o ponto; depois da pausa, esse começa a ronda seguinte, com o bolim no sítio seguinte e a mira em frente, mesmo que quem começa a tenha deixado rodada. Um bolim empurrado para fora anula a ronda.
- **Fim:** o primeiro a 5 pontos ganha a partida.

### Os choques (#44)

**Problema:** o `_hits` tem de ligar o bit certo para cada tipo de choque, e nenhum para duas bolas encostadas.

```python
HITS: PetanqueEvent = PetanqueEvent.BALL_HIT | PetanqueEvent.JACK_HIT | PetanqueEvent.STONE_HIT
# A stone straight ahead, as test_petanque_stones has it: a throw of STONE_CHARGE_TICKS lands 229
# ahead, just short of its near edge, 250 ahead, and rolls into it.
STONE_AHEAD: Stone = Stone(CIRCLE_X, CIRCLE_Y - 260.0, Polygon(((-30.0, 10.0), (0.0, -25.0), (30.0, 10.0))))
STONE_CHARGE_TICKS: int = 32
```

- `HITS` junta os três bits de choque: o `& HITS` tira aos eventos de uma jogada tudo o que não é choque, e o teste compara só esses.
- `STONE_AHEAD` é um triângulo em frente ao círculo, copiado do `test_petanque_stones.py`, onde estas contas já estão provadas: um lançamento de 32 ticks de carga cai antes da pedra e rola até ela.

**Problema:** cada tipo de choque tem de ligar o seu bit e nenhum outro, e duas bolas só encostadas não podem contar como choque, senão o jogo fazia barulho sem nada ter batido.

```python
    def test_a_ball_that_rolls_into_another_is_a_ball_hit(self) -> None:
        match = Match(AWAY)
        match.throw(HALF_TICKS)
        match.settle()
        self.assertEqual(match.events & HITS, PetanqueEvent(0))  # nothing in its way
        match.throw(SHORT_OF_HALF_TICKS)
        match.settle()
        self.assertEqual(match.events & HITS, PetanqueEvent.BALL_HIT)

    def test_balls_resting_against_each_other_are_no_hit(self) -> None:
        x, y = CIRCLE_X, CIRCLE_Y - 200.0
        touching = (BallState(0, x, y), BallState(1, x, y - 2 * BALL_RADIUS + 0.5))  # half a unit into each other
        simulation = PetanqueSimulation(AWAY)
        simulation.set_table(Table(JackState(*AWAY[0]), touching, 0, STRAIGHT, (2, 2), FIRST_STARTER))
        events = PetanqueEvent(0)
        for tick in range(1, TICK_RATE + 1):
            events |= simulation.update(tick, (NEUTRAL, NEUTRAL), DT).events
        self.assertEqual(events & HITS, PetanqueEvent(0))
```

- **Bola contra bola:** a primeira jogada, sem nada no caminho, não liga choque nenhum; a segunda cai um pouco antes da primeira e rola até ela, e liga só o `BALL_HIT`. O `match.events` junta os eventos de todos os ticks da jogada.
- **Encostadas não é choque:** duas bolas paradas, meia unidade uma dentro da outra, postas com o `set_table` (o mesmo que a IA usa). A física separa-as no primeiro tick, sem impulso, porque não se estão a aproximar. Durante um segundo, nenhum bit de choque. Se o `_hits` contasse todos os contactos, este teste falhava; o valor do limite prova-se no teste do encontro, abaixo.
- Os outros três: uma bola que rola até ao bolim liga só o `JACK_HIT`; uma que rola até à pedra, só o `STONE_HIT`. O terceiro põe o bolim 55 abaixo da pedra e uma bola a cair meio por cima dele: o bolim leva o tiro e vai bater na pedra, e o teste espera `JACK_HIT | STONE_HIT`. É o único em que o corpo que bate na pedra é o bolim; foi acrescentado porque, sem ele, trocar o `a.is_static or b.is_static` por `a.is_static` passava a suite.

**Problema:** provar o valor do limite, e não só que ele existe: um encontro um pouco abaixo dele não pode contar, e um um pouco acima tem de contar.

```python
HALF_ROLL_STEP: float = LANDING_KEEP * throw_range(0.5) / FLIGHT_SECONDS * DT / 2  # the same, for a half charge


def _throw_at_a_resting_ball(ahead: float) -> tuple[PetanqueEvent, float]:
    simulation = PetanqueSimulation(AWAY)
    resting = BallState(1, CIRCLE_X, CIRCLE_Y - ahead)
    simulation.set_table(Table(JackState(*AWAY[0]), (resting,), 0, STRAIGHT, (2, 2), FIRST_STARTER))
    released = [PlayerIntent(charging=True)] * HALF_TICKS + [PlayerIntent(released=True)]
    events = PetanqueEvent(0)
    balls: tuple[BallState, ...] = ()
    for tick, intent in enumerate(released + [NEUTRAL] * SETTLE_TICKS, start=1):
        state = simulation.update(tick, (intent, NEUTRAL), DT)
        events |= state.events
        balls = state.balls
    (after,) = (ball for ball in balls if ball.seat == 1)
    return events, resting.y - after.y
```

- O `_throw_at_a_resting_ball` põe uma bola do lugar 1 parada a direito, a `ahead` do círculo, e o lugar 0 lança a meia carga contra ela. Devolve os eventos de toda a jogada e quanto a bola parada andou.
- O `(after,) = (...)` desempacota um gerador que tem de dar exatamente uma bola do lugar 1; com zero ou duas, rebenta, e o teste falha logo.
- O `HALF_ROLL_STEP` é o mesmo acerto do `ROLL_STEP`, para meia carga: nos ticks, a bola para meio tick de viagem antes do que a fórmula do `stop_distance` diz.

**Problema:** só conta como choque um encontro com velocidade suficiente, e por isso o teste põe a bola a bater a metade e a vez e meia do limite; uma bola que cai em cima de outra também conta.

```python
    def test_only_balls_that_part_at_hit_speed_or_more_are_a_hit(self) -> None:
        for share, hit in ((0.5, PetanqueEvent(0)), (1.5, PetanqueEvent.BALL_HIT)):
            with self.subTest(share=share):
                speed = share * HIT_SPEED / RESTITUTION  # what the thrown ball meets the resting one at
                met = stop_distance(0.5) - HALF_ROLL_STEP - speed * speed / (2 * GROUND_FRICTION)
                events, moved = _throw_at_a_resting_ball(met + 2 * BALL_RADIUS)
                self.assertGreater(moved, 0.0)  # they did touch
                self.assertEqual(events & HITS, hit)

    def test_a_ball_that_lands_on_another_is_a_ball_hit(self) -> None:
        events, _ = _throw_at_a_resting_ball(throw_range(0.5) + 10.0)
        self.assertEqual(events & HITS, PetanqueEvent.BALL_HIT)
```

- **A conta do encontro.** As bolas afastam-se a `RESTITUTION` (0,6) da velocidade com que se encontram. Por isso, para se afastarem a metade do `HIT_SPEED`, a bola lançada tem de chegar a 0,5 × 20 / 0,6 ≈ 17 u/s; para 1,5 vezes, a 50 u/s.
- **Onde ela vai a essa velocidade.** Com travagem constante, uma bola a `v` ainda anda v² / 2f até parar (P6 p.2; a mesma conta do `stop_distance`). Então passa a `speed` em `met`, essa distância antes do sítio onde para. A bola parada fica uma bola mais à frente (`2 * BALL_RADIUS`, de centro a centro).
- O `assertGreater(moved, 0.0)` prova que se tocaram mesmo: sem ele, o caso de baixo passava também se a bola lançada parasse antes de chegar.
- O limite ficou provado nos dois lados. Uma sonda à parte (3 dez), com a mesma conta, mostrou a passagem entre 0,9 e 1,1 vezes o limite, como a restituição prevê.
- **Cair em cima de outra:** a bola lançada cai 10 unidades antes do centro da parada, meio por cima dela. A física separa-as e a parada sai empurrada: é um choque, e ouve-se.

## Números

Os mutantes da regra B, da bola fora e da travagem morrem: com cada uma dessas linhas trocada, há testes que falham (passo 2, 30 nov). Na revisão do mesmo dia, morrem também os da carga guardada, do bolim ignorado no `_at_rest`, da mira que não volta a direito e do `<=` no `score_round`.

No `_hits` (#44, 3 dez), morrem os mutantes do limite: `HIT_SPEED` a 0,001 ou a 40, e a comparação trocada por `< 0.0` ou por `<= 0.0`. O 0,001 e o `<= 0.0` sobreviviam até ao teste do encontro a metade e a 1,5 vezes do limite, pedido pelo `qa`. Morre também o `or` das pedras só com o `a` (só depois do teste do bolim contra a pedra). Sobrevive o `a is jack or b is jack` reduzido a `a is jack`: o bolim entra no mundo antes de todas as bolas, por isso é sempre o `a` do par, e o `or b` é defensivo ([`simulation.md`](../party/minigames/petanque/simulation.md)).

## Matéria usada

| Tópico | Slides | No teste |
|---|---|---|
| Leis de Newton: atrito e impulsos | P6 p.2 | onde a bola para; o choque que empurra e abranda |
| Balística | ficha da UC | onde a bola cai |
| Máquina de estados (DFA) | P5 p.8 | ninguém joga na MOVING; a ROUND_OVER e a pausa |
| Subclass Sandbox | P4 pp.28–29 | o fim da partida vem da base, com os pontos do `_play` |
| Narrow phase: o contacto e a normal | P6 p.9 | os bits dos choques, e nenhum para duas bolas encostadas |

## O que dizer na defesa

- "As regras testam-se de duas maneiras: as funções puras dos pontos e da vez com bolas postas à mão, e o jogo a correr tick a tick, com intenções escritas como o que os jogadores fazem."
- "Os choques testam-se com jogadas a sério, uma por tipo, e com duas bolas encostadas, que não podem contar como choque."

## Perguntas que o docente pode fazer

1. **Porque é que os testes não usam o game loop?** Para controlar cada tick: o `Match` chama o `update` da simulação diretamente. O game loop testa-se à parte, e a IA joga dentro dele.
2. **Como sabem que o teste falharia se a regra estivesse errada?** Trocaram-se as linhas da regra B, da bola fora e da travagem (testes de mutação) e os testes falharam.
3. **Há algum mutante que sobreviva?** Um, no `_hits`: tirar o `or b is jack`. Hoje o bolim é sempre o primeiro corpo do par, pela ordem em que entra no mundo. O ramo fica, porque essa ordem vem de como a simulação monta a ronda, e nada obriga a mantê-la.
