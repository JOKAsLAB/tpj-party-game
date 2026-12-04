# `tests/test_paint_simulation.py`

**Em resumo:** joga a Pinta tick a tick, sem janela, e confirma as regras: os jogadores andam e apontam, um toque dispara uma bola que cai onde devia, pinta à volta e rebenta em gotas que pintam mais longe, carregar mais leva mais longe, a tinta de um tapa a do outro, o marcador é a percentagem do chão, e aos 60 s ganha quem tem mais, ou é empate.

Os testes das regras da Pinta (`party/minigames/paint/simulation.py`, [explicação](../party/minigames/paint/simulation.md)). Comando: `python -m unittest tests.test_paint_simulation`, na raiz e com o `.venv` ativo. São 36 testes.

## O código, bloco a bloco

### Constantes e auxiliares

**Problema:** os testes precisam de saber em que tick uma bola cai ou quanto tempo leva a andar até uma borda, e refazer essa conta em cada teste repetia-a e escondia de onde vem cada número.

```python
DT: float = 1 / TICK_RATE
FLIGHT_TICKS: int = math.ceil(FLIGHT_SECONDS * TICK_RATE)  # a ball shot in tick 1 lands in this tick
DROP_FLIGHT_TICKS: int = math.ceil(DROP_FLIGHT_SECONDS * TICK_RATE)  # drops made in a tick land this many ticks later
COOLDOWN_TICKS: int = math.ceil(SHOT_COOLDOWN * TICK_RATE)
TO_THE_TOP_TICKS: int = 2 * TICK_RATE  # walking up this long takes a player from the middle to the top edge
TO_THE_LEFT_TICKS: int = TICK_RATE  # walking left this long takes seat 0 from its start to the left edge
QUARTER_TURN_TICKS: int = round(math.pi / 2 / (AIM_SPEED * DT))  # turning this long takes the aim from the right to down
THREE_QUARTERS_TICKS: int = TICK_RATE * 3 // 4  # a charge of 0.75: seat 1 then reaches MIN_RANGE in front of seat 0


def _intents(
    move_x: float = 0.0, move_y: float = 0.0, turn: float = 0.0, charging: bool = False, released: bool = False
) -> tuple[PlayerIntent, PlayerIntent]:
    """Seat 0 does what the arguments say; seat 1 stands still."""


TAP: tuple[PlayerIntent, PlayerIntent] = _intents(released=True)  # a Charge and a Release in the same tick
IDLE: tuple[PlayerIntent, PlayerIntent] = _intents()
```

- **`FLIGHT_TICKS`:** 0,82 s de voo são 48,98 ticks, por isso uma bola atirada no tick 1 cai no tick 49.
- **`DROP_FLIGHT_TICKS`:** 0,33 s de voo das gotas são 19,6 ticks: gotas feitas num tick caem 20 ticks depois.
- **`TO_THE_TOP_TICKS`:** 2 s a subir levam o jogador do meio (y = 300) até à borda de cima, a 220 por segundo.
- **`TO_THE_LEFT_TICKS`:** 1 s a andar para a esquerda leva o lugar 0 de x = 200 até à borda (182 de caminho, a 220 por segundo).
- **`QUARTER_TURN_TICKS`:** um quarto de volta (π/2 ≈ 1,57) a 3 radianos por segundo são 31 ticks; a pontaria passa de «para a direita» a «para baixo», com 0,02 de folga, que não muda a casa onde a bola cai.
- **`TAP`:** um toque é premir e largar no mesmo tick. A intenção fica com `released` ligado e `charging` desligado.
- **`Match`** é um ajudante que guarda a simulação e o último estado (com a semente da arena, por omissão a 0, o chão sem blocos), para um teste se ler como o que os jogadores fazem (`match.play(TAP)`, `match.charge(TICK_RATE)`).

### O início

- A partida começa no tick 0, com o chão limpo, 0–0, a jogar, e 3600 ticks pela frente.
- Os jogadores começam afastados, virados um para o outro: o da esquerda aponta para a direita (cos = 1) e o da direita para a esquerda (cos = −1).
- A arena é a grelha: 40 × 20 = 800 e 30 × 20 = 600. O `cell_at` conta as casas por linhas, a partir do canto de cima à esquerda.
- **Um sítio de marca fora do chão para o arranque:** o teste corre outro Python (`subprocess.run` com `sys.executable`, o mesmo Python dos testes) que põe um sítio negativo no `SHOTS` e só depois importa a simulação. Espera um código de saída diferente de 0 e o `ValueError` do `check_spots` no erro. Corre noutro processo para o `SHOTS` estragado não chegar aos módulos que os outros testes usam. Sem a linha da simulação que chama o `check_spots`, o import passava e o teste falhava.

### Mover e apontar

- Um segundo com o stick para a direita anda 220, a `PLAYER_SPEED`.
- Cinco segundos para cima e para a esquerda deixam o jogador encostado ao canto, e não fora da arena.
- Cinco segundos para baixo e para a direita deixam-no no canto do fundo, a um raio das bordas: x = 800 − 18 e y = 600 − 18. Com a largura e a altura trocadas, na simulação ou no `Painter`, parava em x = 600 − 18.
- Rodar com `turn = 1` aumenta o ângulo: no ecrã, roda no sentido dos ponteiros do relógio.

### Disparar

**Problema:** um toque tem de fazer a bola cair onde a carga diz, e a tinta tem de ficar à volta de onde ela caiu, nem mais longe nem no sítio de onde partiu.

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
### Os salpicos (#25)

**Problema:** a bola rebenta em gotas que voam e pintam mais longe, e sem ver o tick em que caem a tinta podia aparecer cedo, tarde ou no sítio errado.

```python
    def test_the_drops_land_round_the_splat_and_paint_there(self) -> None:
        match = Match()
        match.play(TAP)
        match.play(IDLE, FLIGHT_TICKS - 1)
        x, y = START[0][0] + MIN_RANGE, START[0][1]
        drop_cell = cell_at(x + DROP_REACH, y)  # the drop that flies along the aim
        flying = match.play(IDLE, DROP_FLIGHT_TICKS - 1)
        self.assertEqual(len(flying.drops), DROPS_PER_SPLASH)
        self.assertEqual(flying.floor[drop_cell], NO_PAINT)
        dripped = match.play(IDLE)
        self.assertIn(PaintEvent.DRIP, dripped.events)
        self.assertEqual(dripped.drops, ())
        self.assertEqual(dripped.floor[drop_cell], paint_of(0))
```

- **A bola rebenta:** no tick em que cai, o estado tem 6 gotas do lugar 0, no ponto de queda, no chão. No tick seguinte estão todas no ar e cada uma num sítio diferente: vão em direções diferentes.
- **As gotas caem e pintam:** um tick antes de caírem, ainda estão as 6 no ar, e a casa 70 à frente da mancha está limpa. No tick seguinte, há `DRIP`, já não há gotas, essa casa é do lugar 0, e uma casa para lá do alcance da gota continua limpa. O marcador conta as casas das gotas.
- **Na borda, menos gotas:** o jogador sobe 2 s até à borda de cima e dispara. As 2 gotas que iam para cima cairiam fora do chão e não nascem: ficam 4.
- **Nunca mais de 16:** os dois jogadores disparam o mais depressa que podem durante 3 s. As gotas chegam às 16 (`MAX_DROPS`, 18 antes da #29) e nunca passam: as que não têm lugar não nascem.
- **Uma mancha na borda de cima não pinta em baixo:** o jogador sobe até à borda de cima (y = 18) e dá um toque. A mancha de raio 40 passa 22 para lá da borda. Sem o `max(0, …)` das linhas no `_splat`, essas linhas eram −1 e −2, e uma lista com índice negativo conta do fim: a tinta aparecia nas últimas linhas do chão. O teste confirma que a metade de baixo fica limpa.
- **Uma mancha na borda da esquerda não pinta à direita:** o jogador anda 1 s para a esquerda (`TO_THE_LEFT_TICKS`), roda um quarto de volta para apontar para baixo (`QUARTER_TURN_TICKS`) e dá um toque. A bola cai com x perto de 18, e a mancha passa a borda da esquerda. Sem o `max(0, …)` das colunas, a coluna −1 de uma linha é a última casa da linha de cima. O teste confirma que a metade da direita fica limpa em todas as linhas.
- Estes dois e o do canto do fundo, em «Mover e apontar», vieram de uma revisão por mutação: tirar cada `max(0, …)`, ou trocar a largura com a altura, deixava a suite toda a passar.
- Escritos antes do código, os quatro falhavam (as constantes das gotas ainda não existiam).
- **Os lugares das bolas:** o voo (0,82 s) é mais curto do que 4 intervalos (1 s), e a disparar sempre que pode, um jogador nunca tem mais de 4 bolas no ar. Assim os 8 lugares do estado chegam sempre, e a simulação não precisa de contar.

### O marcador

**Problema:** quando duas tintas se sobrepõem, só pode mudar de dono o que a mancha cobre, e o marcador tem de acompanhar a troca.

```python
    def test_paint_over_the_other_seats_takes_its_cells(self) -> None:
        """Seat 1 charges three quarters (320 world units) and lands where a tap of seat 0 lands next.
        Seat 0's splat takes every cell it covers; seat 1 keeps the cells its drops painted, which
        are past the splat's edge. Seat 0's own drops are still in the air."""
        match = Match()
        x, y = START[0][0] + MIN_RANGE, START[0][1]
        match.play((PlayerIntent(), PlayerIntent(charging=True)), THREE_QUARTERS_TICKS)
        match.play((PlayerIntent(), PlayerIntent(released=True)))
        match.play(IDLE, FLIGHT_TICKS - 1)
        right_painted = match.play(IDLE, DROP_FLIGHT_TICKS)  # the splat and its drops
        self.assertEqual(right_painted.floor[cell_at(x, y)], paint_of(1))
        match.play(TAP)
        left_painted = match.play(IDLE, FLIGHT_TICKS - 1)
        for cell, (before, after) in enumerate(zip(right_painted.floor, left_painted.floor)):
            row, column = divmod(cell, COLUMNS)
            covered = math.hypot((column + 0.5) * CELL_SIZE - x, (row + 0.5) * CELL_SIZE - y) <= SPLAT_RADIUS
            self.assertEqual(after, paint_of(0) if covered else before, cell)
        kept = left_painted.floor.count(paint_of(1))
        self.assertGreater(kept, 0)
        self.assertEqual(
            left_painted.score, (left_painted.floor.count(paint_of(0)) * PERCENT_MAX // CELLS, kept * PERCENT_MAX // CELLS)
        )
```

- **A percentagem:** depois de uma mancha, o marcador do lugar 0 é as casas da sua cor × 100 ÷ 1200, arredondado para baixo.
- **Tinta por cima:** o lugar 1, a 600, carrega 3/4 (alcance 320) e cai em 280, onde a seguir cai um toque do lugar 0 (200 + 80). Antes das gotas, o teste via o marcador do lugar 1 passar todo para o 0. Com as gotas, o lugar 1 fica com as casas que as suas gotas pintaram, a 70 do centro, fora da mancha do lugar 0. Por isso o teste passou a comparar o chão casa a casa: cada casa dentro da mancha do lugar 0 é dele, e cada casa fora fica como estava. É mais forte do que antes, porque prova também que a mancha não pinta fora do raio. O marcador tem de bater com as casas de cada um.

### As apanhas e os tipos de disparo (#29)

**Problema:** uma apanha dá um disparo diferente durante um tempo, e os testes precisam de saber quando a marca aparece e quanto dura sem ter esses números escritos à mão.

```python
USUAL, FAST, WIDE = SHOTS.prototypes  # the shot every player starts with, then the two to pick up
PICKUP_TICKS: int = round(SHOTS.every_seconds * TICK_RATE)  # the first pick-up shows on this tick
LASTS_TICKS: int = round(SHOTS.lasts_seconds * TICK_RATE)
```

- As constantes do disparo normal (`FLIGHT_SECONDS`, `SPLAT_RADIUS`, `DROPS_PER_SPLASH`) vêm agora do protótipo `USUAL`, e já não da simulação.
- O `_take` faz o lugar 0 andar a direito para um sítio até a marca de lá ser apanhada; se em 3 s não for, o teste falha.
- **A marca aparece** no tick 480, no primeiro sítio, com o tipo rápido, e não antes.
- **Passar por cima dá o tipo:** o jogador fica a menos de `PICKUP_REACH` da marca, com o tipo rápido, e o outro continua com o de sempre. Dura 6 s, e depois volta o de sempre.
- **A marca seguinte** é a do largo, no segundo sítio.
- **O rápido cai antes** (no tick em que o seu tempo de voo acaba) e atira 4 gotas.
- **O largo pinta mais:** apanhado o largo, um toque pinta mais casas novas do que um toque normal noutra partida.
- Escritos antes do código, falhavam no import (`PICKUP_REACH` ainda não existia).

### A arena por semente (#30)

**Problema:** uma arena com blocos muda onde se anda e onde a tinta chega, e os testes precisam de uma semente conhecida com um bloco no sítio onde cai um toque.

```python
BLOCKED_SEED: int = 5  # a block from x 260 to 340 and y 260 to 320: in front of seat 0, where a tap lands
BLOCK_LEFT: float = 260.0
```

- **A semente 5** tem um bloco mesmo à frente do lugar 0, onde cai um toque. Os testes contam com isso, e um teste confirma-o: a casa onde o toque cai está bloqueada, e o caminho até à borda do bloco está livre. Se alguém mudar o gerador, este teste falha primeiro e diz porquê.
- **O estado leva a semente:** a 0 por omissão, e a 5 com a semente 5.
- **O jogador para contra o bloco:** a andar para a direita durante 1 s, fica antes de x = 260 − 18 (o raio); no chão sem blocos, passa os 260.
- **A tinta nunca cobre um bloco:** um toque cai em cima do bloco; nem a mancha nem as gotas pintam as casas dele, e pintam as outras.
- **A percentagem conta só o chão livre:** o marcador é as casas do lugar 0 × 100 ÷ as casas pintáveis da arena.
- Escritos antes do código, falhavam: a simulação ainda não recebia a semente.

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
| Balística | ficha da UC | a bola e as gotas caem no tick e no sítio previstos |
| ECS | P9 pp.7–8 | as gotas dos salpicos, vistas pelo estado |

## O que dizer na defesa

- "Os testes jogam a Pinta tick a tick: um toque cai 80 à frente no tick 49 e pinta à volta, a carga cheia cai a 400, a tinta de um tapa a do outro e o marcador troca, e aos 3600 ticks ganha quem tem mais, ou é empate."

## Perguntas que o docente pode fazer

1. **Como sabem em que tick a bola cai?** 2 × 400 ÷ 980 ≈ 0,816 s, que são 48,98 ticks: cai no tick 49. O teste deixa passar os ticks e procura o `SPLAT`.
2. **Como testam a tinta por cima?** Põem as duas bolas a cair no mesmo sítio, uma de cada lugar, e veem as casas e o marcador trocarem de dono.
3. **Porque é que o teste das bolas no ar compara as constantes?** Porque é o intervalo que garante o limite; o teste falha se alguém mudar o voo ou o intervalo sem mudar os lugares do estado.
4. **O teste da tinta por cima mudou. Porquê, se as regras da tinta não mudaram?** Porque as gotas do lugar 1 pintam casas fora da mancha do lugar 0, e essas ficam do lugar 1. A afirmação antiga («passa tudo para o 0») deixou de ser verdade. O teste novo compara o chão casa a casa e é mais forte: confirma também as casas que não deviam mudar.
5. **Como testam o máximo de 18 gotas?** Os dois jogadores disparam sempre que podem durante 3 s. Os salpicos chegam mais depressa do que as gotas caem, e o teste vê o número chegar a 18 e nunca passar.
6. **Como testam as apanhas sem tocar no interior da simulação?** Jogam: o jogador anda até à marca, como um jogador faria, e o teste lê o estado. Nada do teste mexe nos atributos privados da simulação.
7. **Porque é que a semente dos testes é a 5?** Porque é uma das sementes com um bloco à frente do lugar 0, onde cai um toque. Procurou-se uma assim uma vez; um teste confirma que continua lá, para os outros não passarem por engano se o gerador mudar.
