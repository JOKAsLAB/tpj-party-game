# `tests/test_minigame.py`

**Em resumo:** para testar a base sem depender do hóquei, os testes fazem o minijogo mais pequeno possível, o `Tally`. Uma bola rola na física e um jogador marca um ponto no tick em que solta a tecla. Com isso, cada operação da base e as duas maneiras de acabar a partida (por pontos e pelo apito final da Pinta) ficam testadas sozinhas.

Os testes da base dos minijogos (`party/core/minigame.py`). Comando: `python -m unittest tests.test_minigame`, na raiz e com o `.venv` ativo. São 21 testes.

## O código, bloco a bloco

### Constantes, o estado e o minijogo de teste

**Problema:** a base é abstrata, por isso não se testa sozinha. É preciso uma filha, e o hóquei é grande demais para isolar um erro da base.

```python
DT: float = 1 / TICK_RATE
POINTS_TO_WIN: int = 2
BALL_RADIUS: float = 1.0
BALL_SPEED: float = 60.0  # world units per second, along x
SEATS: tuple[int, ...] = tuple(range(PLAYERS))


class TallyEvent(IntFlag):
    POINT = 1


@dataclass(frozen=True, slots=True)
class TallyState(State[TallyEvent]):
    plays: int  # how many ticks the minigame has played
    ball_x: float

    MINIGAME = MinigameId.HOCKEY  # any id will do: these tests never send the state
    EVENT_BITS = TallyEvent.POINT
    BODY = struct.Struct("!If")

    def _body_values(self) -> tuple[BodyValue, ...]:
        return self.plays, self.ball_x

    @classmethod
    def _from_body(cls, header: Header, values: tuple[BodyValue, ...]) -> Self:
        plays, ball_x = values
        return cls(header.tick, TallyEvent(header.events), header.score, header.outcome, int(plays), float(ball_x))


class Tally(Minigame[TallyState, TallyEvent]):
    """The smallest minigame that uses every operation of the base: a ball rolls on the physics,
    and a seat scores a point on the tick its player releases. `order` is the order in which the
    seats' points of one tick are counted."""

    __slots__ = ("_ball", "_plays", "_order")

    def __init__(self, points_to_win: int | None = POINTS_TO_WIN, order: tuple[int, ...] = SEATS) -> None:
        super().__init__(TallyEvent(0), points_to_win)
        self._ball: Body = Body(Circle(BALL_RADIUS), 0.0, 0.0, vx=BALL_SPEED)
        self._plays: int = 0
        self._order: tuple[int, ...] = order
        self._add_body(self._ball)

    def _play(self, intents: Sequence[PlayerIntent], dt: float) -> None:
        self._plays += 1
        self._step_physics(dt)
        for seat in self._order:
            if intents[seat].released:
                self._award_point(seat)
                self._emit(TallyEvent.POINT)

    def _snapshot(self, tick: int, events: TallyEvent) -> TallyState:
        return TallyState(tick, events, self._score, self._outcome, self._plays, self._ball.x)


def _intents(*releasing: int) -> tuple[PlayerIntent, ...]:
    """One intent per seat; the seats in `releasing` release this tick."""
    return tuple(PlayerIntent(released=seat in releasing) for seat in range(PLAYERS))
```

- **`TallyState`** é o estado mais pequeno que se pode fazer: quantos ticks se jogaram (`plays`) e onde está a bola (`ball_x`). Usa o id do hóquei porque os testes nunca o mandam pela rede; o id só serve ao `unpack`.
- **`Tally`** é um minijogo completo em pouco mais de 20 linhas. É um Subclass Sandbox como o hóquei: o `_play` só usa as operações da base.
  - Põe uma bola no mundo com `_add_body` e avança-a com `_step_physics`.
  - Num tick em que um jogador solta a tecla (`released`), dá-lhe um ponto com `_award_point` e liga o evento `POINT` com `_emit`.
  - Conta os ticks em que jogou. É assim que os testes veem se o `_play` correu ou não.
  - **`order`** diz por que ordem se contam os pontos dos lugares num tick. Por omissão é `SEATS`, ou seja `(0, 1)`. O teste do empate corre as duas ordens.
- **`_intents(1)`** faz as duas intenções de um tick, com o lugar 1 a soltar a tecla. `_intents()` é um tick sem ninguém a soltar. O `*` no parâmetro junta num tuplo todos os lugares que se passarem: em `_intents(0, 1)`, `releasing` é `(0, 1)`. Não vem dos slides.
- A bola anda a 60 unidades por segundo; num tick de 1/60 s, anda 1. Os números foram escolhidos para a conta ser exata.

### O arranque e um tick de cada vez

**Problema:** antes de testar pontos, é preciso saber que a base arranca no tick 0 e joga exatamente um tick por chamada, com a física a andar.

```python
    def test_starts_at_tick_zero_with_nobody_ahead(self) -> None:
        state = Tally().initial_state()
        self.assertEqual(
            (state.tick, state.events, state.plays, state.score, state.outcome),
            (0, TallyEvent(0), 0, (0, 0), Outcome.PLAYING),
        )

    def test_each_update_plays_one_tick(self) -> None:
        tally = Tally()
        for tick in (1, 2, 3):
            state = tally.update(tick, _intents(), DT)
            self.assertEqual((state.tick, state.plays), (tick, tick))

    def test_the_physics_moves_the_bodies_it_was_given(self) -> None:
        state = Tally().update(1, _intents(), DT)
        self.assertAlmostEqual(state.ball_x, BALL_SPEED * DT)
```

- **O arranque:** o estado do tick 0 não tem eventos, tem o marcador a zero e a partida a decorrer, e ainda não se jogou nenhum tick.
- **Um tick por `update`:** cada chamada joga exatamente um tick. Se o `update` chamasse o `_play` duas vezes, ou nenhuma, o `plays` não batia com o tick.
- **A física:** a bola posta com `_add_body` anda depois de um `_step_physics`. Prova que as duas operações chegam ao mesmo mundo. O `assertAlmostEqual` aceita o erro de arredondamento das contas com `float`.

### Tirar corpos e as aterragens

**Problema:** a Pinta tira do mundo as bolas que caíram e precisa de saber quais caíram em cada passo. As duas operações têm de fazer isso, e só isso.

```python
    def test_a_removed_body_no_longer_moves(self) -> None:
        tally = Tally()
        tally._remove_body(tally._ball)
        self.assertEqual(tally.update(1, _intents(), DT).ball_x, 0.0)

    def test_the_landings_are_the_bodies_that_reached_the_ground_in_the_last_step(self) -> None:
        tally = Tally()
        lob = Body(Circle(BALL_RADIUS), 0.0, 0.0, vz=LOB_SPEED)
        tally._add_body(lob)
        landed_on: list[int] = []
        for tick in range(1, LOB_TICKS + 2):
            tally._step_physics(DT)
            if lob in tally._landings():
                landed_on.append(tick)
        self.assertEqual(landed_on, [LOB_TICKS])
```

- **Um corpo tirado já não anda:** a bola do `Tally` rola a 60 por segundo; depois de tirada, o tick seguinte deixa-a onde estava.
- **As aterragens:** uma bola lançada para cima a 94 por segundo, com g = 980, demora 2 × 94 / 980 ≈ 0,19 s a cair, ou seja, 11,5 ticks: cai a meio do tick 12. Aparece nas aterragens desse passo, e só desse. A velocidade foi escolhida para a aterragem não calhar na fronteira entre dois ticks, onde um arredondamento decidiria o tick.

### Pontos e eventos

**Problema:** cada ponto tem de ir para o lugar certo, e cada evento só pode valer no tick em que aconteceu.

```python
    def test_a_point_goes_to_its_seat_and_raises_the_event(self) -> None:
        state = Tally().update(1, _intents(1), DT)
        self.assertEqual(state.score, (0, 1))
        self.assertIn(TallyEvent.POINT, state.events)

    def test_events_last_one_tick(self) -> None:
        tally = Tally()
        tally.update(1, _intents(0), DT)
        self.assertEqual(tally.update(2, _intents(), DT).events, TallyEvent(0))
```

- **O ponto vai para o lugar certo:** o lugar 1 marca e o marcador fica 0–1, e não 1–0. Um engano entre os dois lugares falhava aqui.
- **Um evento só vale um tick:** o ponto do tick 1 não pode aparecer no tick 2. É o que o `update` garante ao apagar os eventos antes de cada tick. Sem isso, o som de um golo tocava em todos os ticks seguintes.

### O fim da partida

**Problema:** a partida tem de acabar no ponto da vitória, sempre com o mesmo vencedor, e nada pode mudar depois disso.

```python
    def test_reaching_the_points_to_win_wins_the_match(self) -> None:
        tally = Tally()
        tally.update(1, _intents(0), DT)
        state = tally.update(2, _intents(0), DT)
        self.assertEqual((state.score, state.outcome), ((POINTS_TO_WIN, 0), WON_BY[0]))

    def test_after_the_win_nothing_is_played(self) -> None:
        tally = Tally(points_to_win=1)
        won = tally.update(1, _intents(1), DT)
        later = tally.update(2, _intents(0), DT)
        self.assertEqual(later.tick, 2)
        self.assertEqual(
            (later.plays, later.ball_x, later.score, later.outcome, later.events),
            (won.plays, won.ball_x, won.score, Outcome.SEAT_1_WON, TallyEvent(0)),
        )

    def test_two_wins_in_one_tick_go_to_the_seat_that_scored_first(self) -> None:
        cases = {(0, 1): ((1, 0), Outcome.SEAT_0_WON), (1, 0): ((0, 1), Outcome.SEAT_1_WON)}
        for order, (score, outcome) in cases.items():
            with self.subTest(order=order):
                state = Tally(points_to_win=1, order=order).update(1, _intents(0, 1), DT)
                self.assertEqual((state.score, state.outcome), (score, outcome))

    def test_points_after_the_win_do_not_count(self) -> None:
        tally = Tally(points_to_win=SCORE_MAX)
        for _ in range(SCORE_MAX + 1):
            tally._award_point(0)
        state = tally.update(1, _intents(), DT)
        self.assertEqual((state.score, state.outcome), ((SCORE_MAX, 0), WON_BY[0]))
```

- **Ganhar:** com 2 pontos para ganhar, o lugar 0 marca dois ticks seguidos, e o resultado passa a ser a vitória dele.
- **Depois de ganhar, nada se joga:** a partida acaba no tick 1. No tick 2, o tick avança, mas a bola não anda, o `plays` não sobe e o ponto que o lugar 0 tentou marcar não conta. O resultado continua lá, e os eventos estão vazios. É assim que o fluxo de ecrãs vai ver o fim.
- **Dois pontos de vitória no mesmo tick:** com 1 ponto para ganhar, os dois lugares marcam no mesmo tick. Ganha o que foi contado primeiro, e o ponto do outro já não conta: 1–0 com a ordem (0, 1), 0–1 com a ordem (1, 0). Correr as duas ordens é o que prova a regra. Com uma só, também passaria uma base que desse sempre a vitória ao lugar 0.
- **Os pontos depois da vitória não contam:** com 255 pontos para ganhar, o lugar 0 recebe 256 pontos seguidos. O marcador para nos 255 e o resultado é a vitória dele. O teste chama a operação diretamente, porque o `Tally` só marca um ponto por lugar em cada tick. Prova também que o maior valor aceite passa: 255 pontos para ganhar, e um estado com 255 no marcador.
- Este teste reproduz um erro da primeira versão, em que os pontos depois da vitória contavam: o marcador chegava a 256, que não cabe no byte, e o `ValueError` só saía ao fazer o estado.

### O fim por tempo: `_set_score` e `_end_match`

**Problema:** a Pinta não acaba por pontos. O marcador é a área pintada, que desce, e a partida acaba quando o tempo acaba, com vitória de quem tem mais ou empate. A base tem de o permitir sem estragar o fim por pontos do hóquei.

```python
    def test_without_points_to_win_points_never_end_the_match(self) -> None:
        tally = Tally(points_to_win=None)
        for tick in range(1, SCORE_MAX + 1):
            state = tally.update(tick, _intents(0), DT)
        self.assertEqual((state.score, state.outcome), ((SCORE_MAX, 0), Outcome.PLAYING))

    def test_a_set_score_replaces_the_score_and_may_go_down(self) -> None:
        tally = Tally(points_to_win=None)
        tally._set_score(30, 20)
        tally._set_score(25, 40)
        self.assertEqual(tally.update(1, _intents(), DT).score, (25, 40))

    def test_ending_the_match_gives_it_to_the_higher_score(self) -> None:
        for score, outcome in (((30, 20), Outcome.SEAT_0_WON), ((20, 30), Outcome.SEAT_1_WON)):
            with self.subTest(score=score):
                tally = Tally(points_to_win=None)
                tally._set_score(*score)
                tally._end_match()
                self.assertEqual(tally.update(1, _intents(), DT).outcome, outcome)

    def test_ending_the_match_with_the_scores_level_is_a_draw(self) -> None:
        tally = Tally(points_to_win=None)
        tally._set_score(25, 25)
        tally._end_match()
        self.assertIs(tally.update(1, _intents(), DT).outcome, Outcome.DRAW)

    def test_after_the_end_nothing_is_played_nor_counted(self) -> None:
        tally = Tally(points_to_win=None)
        ended = tally.update(1, _intents(), DT)
        tally._end_match()
        tally._set_score(10, 0)
        tally._award_point(1)
        later = tally.update(2, _intents(0), DT)
        self.assertEqual(
            (later.plays, later.ball_x, later.score, later.outcome),
            (ended.plays, ended.ball_x, (0, 0), Outcome.DRAW),
        )

    def test_ending_a_won_match_keeps_the_win(self) -> None:
        tally = Tally(points_to_win=1)
        tally.update(1, _intents(1), DT)
        tally._end_match()
        self.assertIs(tally.update(2, _intents(), DT).outcome, Outcome.SEAT_1_WON)
```

- **Sem pontos para ganhar** (`None`), o lugar 0 marca 255 pontos, um por tick, e a partida continua. Os pontos contam, mas nenhum acaba a partida.
- **`_set_score` substitui:** 30–20 e depois 25–40. O marcador do lugar 0 desceu, como desce na Pinta quando o outro pinta por cima.
- **O apito final dá a vitória ao maior**, nas duas ordens (30–20 e 20–30), pela mesma razão do teste dos dois pontos no mesmo tick: com uma só ordem, passava uma base que desse sempre a vitória ao lugar 0.
- **Marcador igual é empate:** 25–25 dá `Outcome.DRAW`.
- **Depois do fim, nada se joga nem conta:** a partida acaba 0–0, empatada. A seguir, o teste tenta mudar o marcador das duas maneiras (`_set_score` e `_award_point`) e joga mais um tick. A bola não andou, o `plays` não subiu, e o marcador e o empate ficaram como estavam.
- **Uma vitória fica vitória:** chamar o `_end_match` depois de uma vitória por pontos não a troca por outro resultado.
- Os testes chamam as operações protegidas de fora, como o dos 256 pontos: o `Tally` não tem relógio, e o que se testa é a base.

### Erros

**Problema:** valores impossíveis têm de dar erro logo, e não a meio de uma partida.

```python
    def test_points_to_win_must_fit_in_the_score(self) -> None:
        for points in (0, SCORE_MAX + 1):
            with self.subTest(points=points), self.assertRaises(ValueError):
                Tally(points_to_win=points)

    def test_a_point_needs_a_real_seat(self) -> None:
        tally = Tally()
        for seat in (-1, PLAYERS):
            with self.subTest(seat=seat), self.assertRaises(ValueError):
                tally._award_point(seat)

    def test_a_set_score_must_fit_in_the_score(self) -> None:
        tally = Tally(points_to_win=None)
        for score in ((-1, 0), (0, SCORE_MAX + 1)):
            with self.subTest(score=score), self.assertRaises(ValueError):
                tally._set_score(*score)

    def test_one_intent_per_seat(self) -> None:
        tally = Tally()
        for count in (PLAYERS - 1, PLAYERS + 1):
            with self.subTest(count=count), self.assertRaises(ValueError):
                tally.update(1, tuple(PlayerIntent() for _ in range(count)), DT)
```

- **Pontos para ganhar:** 0 não faz sentido (a partida acabava antes de começar), e 256 não cabe no byte do marcador. Os dois dão erro ao criar o minijogo.
- **Lugar que não existe:** −1 e 2. Este teste chama a operação protegida diretamente, de fora, porque nenhuma regra do `Tally` a chamaria com um lugar errado. Em Python pode fazer-se; o `_` é só um aviso.
- **Um marcador que não cabe no byte:** −1 e 256 dão erro logo no `_set_score`, e não mais tarde, ao fazer o estado.
- **Intenções a mais ou a menos:** um minijogo de dois recebe sempre duas. Com uma ou três, `ValueError`, em vez de um jogador ficar sem comandos sem ninguém dar por isso.
- O `subTest` corre cada valor como um caso à parte: se um falhar, os outros continuam e o relatório diz qual foi ([bases: Testes com unittest](../../bases.md#testes-com-unittest)).

## Matéria usada

| Tópico | Slides | No código |
|---|---|---|
| Subclass Sandbox | P4 pp.28–29 | o `Tally` escreve o `_play` só com as operações da base |
| Update Method | P4 pp.25–26 | cada `update` joga exatamente um tick |
| Física: o passo | P6 | a bola posta com `_add_body` anda com `_step_physics` |

Fora dos slides: um minijogo só para testes (test double), `subTest`, `assertRaises`.

## O que dizer na defesa

- "A base testa-se com um minijogo de teste, o `Tally`, que usa no `_play` as quatro operações do hóquei e mais nada; as quatro da Pinta, os testes chamam-nas diretamente. Quando um teste falha, o erro é da base, e não das regras de um minijogo."
- "Os testes fixam as regras do fim da partida: ganha o primeiro ponto da vitória, nas duas ordens; os pontos seguintes não contam; e depois da vitória nada se mexe, mas os estados continuam a sair."

## Perguntas que o docente pode fazer

1. **Porque é que os testes não usam o hóquei?** Porque um erro na base ficava escondido atrás das regras do hóquei. O `Tally` usa no `_play` as quatro operações do hóquei e mais nada, e os testes chamam as outras quatro diretamente, por isso, quando um teste falha, o erro é da base. O hóquei tem o seu teste do marcador e do resultado (`test_hockey_simulation.md`).
2. **Como sabem que o `_play` deixa de correr depois da vitória?** O `Tally` conta os ticks jogados e mexe uma bola. Depois da vitória, nem a contagem nem a bola mudam, mas o tick continua a avançar.
3. **E se dois jogadores chegarem à vitória no mesmo tick?** Ganha o ponto contado primeiro, e o outro já não conta. O teste `test_two_wins_in_one_tick_go_to_the_seat_that_scored_first` corre as duas ordens: se a base desse sempre a vitória ao lugar 0, a segunda ordem falhava. No hóquei não acontece, porque só há um disco.
4. **Porque é que o teste dos pontos depois da vitória usa 255?** Porque é o maior marcador que cabe num byte. Com a regra antiga, em que os pontos depois da vitória contavam, o marcador chegava a 256 e dava erro. O teste falhou com a regra antiga e passa com a nova.
