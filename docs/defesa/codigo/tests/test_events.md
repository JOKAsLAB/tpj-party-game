# `tests/test_events.py`

**Em resumo:** estes testes verificam os avisos da partida. Um aviso só chega a quem o ouve quando o loop o entrega, chega a todos os inscritos pela ordem em que se inscreveram, e inscrever-se duas vezes dá erro. A peça que olha para o jogo avisa de cada golo e do fim uma só vez, mesmo que o convidado perca o estado do golo pela rede.

Os testes de `party/core/events.py` ([explicação](../party/core/events.md)). Comando: `python -m unittest tests.test_events`, na raiz e com o `.venv` ativo ([bases: Testes com unittest](../../bases.md#testes-com-unittest)). São 17: 10 de quem entrega os eventos (`GameEventsTest`) e 7 do produtor (`MatchEventsTest`). Usam os eventos do pygame, mas não a fila dele nem a janela.

## O código, bloco a bloco

### Constantes e o golo de exemplo

**Problema:** ter um estado de partida e um golo prontos, para cada teste dizer só o que muda.

```python
START: HockeyState = HockeySimulation().initial_state()
GOAL_TICK: int = 300  # any tick after the first


def _goal(seat: int) -> pygame.event.Event:
    return pygame.event.Event(GOAL_SCORED, seat=seat, score=(1, 0), tick=GOAL_TICK)
```

- `START` é o primeiro estado do hóquei: 0-0, a jogar. O produtor só lê o marcador, o resultado e o tick, que todos os estados têm (ADR 0021), por isso qualquer minijogo servia.
- `_goal` faz um evento de golo do lugar pedido, com os três campos que o produtor põe: quem marcou, o marcador e o tick.

### A fila de teste: `EventQueue`

**Problema:** o `GameEvents` do jogo mete os eventos na fila do pygame, que só existe com o pygame iniciado e é partilhada por todos os testes. Os testes precisam de uma fila sua, que possam ver e esvaziar quando quiserem.

```python
    def setUp(self) -> None:
        self.queue: EventQueue = EventQueue()
        self.heard: list[pygame.event.Event] = []
```

- O `setUp` corre antes de cada teste ([bases: Testes com unittest](../../bases.md#testes-com-unittest)): cada teste começa com uma fila vazia e com a lista `heard`, onde guarda o que os handlers ouviram.
- O `EventQueue` está em `tests/doubles.py` ([explicação](doubles.md#eventqueue-a-fila-do-pygame-numa-lista)). Guarda os eventos publicados numa lista (`posted`) e tem um `GameEvents` que publica para essa lista (`events`).
- `deliver()` faz o que o `run` do jogo faz no início de cada frame: entrega ao `dispatch` os eventos que estavam na lista. Os eventos publicados durante a entrega ficam para a entrega seguinte, como no jogo.
- Isto é a injeção de dependências que a P7 p.28 pede para testar eventos: o teste dá ao `GameEvents` a função que mete na fila, e o código não sabe se é a do pygame ou uma lista.

### Entregar: fila, ordem e tipo

**Problema:** provar que o despacho é em fila (o handler não corre quando se publica), que todos os handlers de um tipo ouvem, pela ordem certa, e que um handler só ouve o seu tipo.

```python
    def test_a_published_event_waits_for_the_loop_before_any_handler_hears_it(self) -> None:
        self.queue.events.subscribe(GOAL_SCORED, self.heard.append)
        self.queue.events.publish(_goal(0))
        self.assertEqual(self.heard, [])  # queued, not called (P7 p.12)
        self.queue.deliver()
        self.assertEqual([event.seat for event in self.heard], [0])

    def test_every_handler_of_a_type_hears_it_in_the_order_they_subscribed(self) -> None:
        order: list[str] = []
        self.queue.events.subscribe(GOAL_SCORED, lambda _event: order.append("hud"))
        self.queue.events.subscribe(GOAL_SCORED, lambda _event: order.append("sound"))
        self.queue.events.publish(_goal(1))
        self.queue.deliver()
        self.assertEqual(order, ["hud", "sound"])

    def test_a_handler_hears_only_its_own_type(self) -> None:
        self.queue.events.subscribe(MATCH_OVER, self.heard.append)
        self.queue.events.publish(_goal(0))
        self.queue.deliver()
        self.assertEqual(self.heard, [])
```

- **O handler de teste é o `append` de uma lista** (`self.heard.append`): cada evento entregue fica na lista, e o teste vê quantos chegaram e com que dados.
- **Em fila (P7 p.12):** logo depois do `publish`, a lista está vazia. O handler só ouve depois do `deliver`. No despacho imediato, a outra política da P7 p.12, ouvia logo.
- **A ordem:** dois handlers que escrevem o seu nome numa lista. «hud» inscreveu-se primeiro e ouve primeiro. Cada `lambda` é uma função sem nome, de uma linha; o `_event` à frente diz que o parâmetro não se usa.
- **O tipo:** um handler do fim não ouve um golo.

### Sair da lista e os erros da vida de um listener

**Problema:** um handler que saiu não pode ouvir mais, e os dois erros comuns da P7 p.25 (inscrever duas vezes, sair sem ter entrado) têm de dar erro em vez de passarem calados.

```python
    def test_a_handler_that_unsubscribed_hears_nothing_more(self) -> None:
        self.queue.events.subscribe(GOAL_SCORED, self.heard.append)
        self.queue.events.unsubscribe(GOAL_SCORED, self.heard.append)
        self.queue.events.publish(_goal(0))
        self.queue.deliver()
        self.assertEqual(self.heard, [])

    def test_subscribing_the_same_handler_twice_raises(self) -> None:
        """P7 p.25: opening a screen twice must not make its reaction run twice."""
        self.queue.events.subscribe(GOAL_SCORED, self.heard.append)
        with self.assertRaises(ValueError):
            self.queue.events.subscribe(GOAL_SCORED, self.heard.append)

    def test_unsubscribing_a_handler_that_never_subscribed_raises(self) -> None:
        with self.assertRaises(ValueError):
            self.queue.events.unsubscribe(GOAL_SCORED, self.heard.append)
```

- **A vida de um listener (P7 p.25):** o slide diz que se inscreve quando o objeto fica ativo e se tira quando fica inativo, e que se testa a entrada repetida. Um ecrã aberto duas vezes que se inscrevesse duas vezes faria o número pulsar duas vezes por golo.
- `with self.assertRaises(ValueError):` passa se o bloco der esse erro, e falha se não der ([bases: Erros](../../bases.md#erros-raise-try-e-with)).
- `self.heard.append` escreve-se duas vezes e dá dois objetos diferentes, mas iguais com `==`, porque são o mesmo método da mesma lista. É por isso que o segundo `subscribe` o reconhece.

### Um handler que tira outro a meio da entrega

**Problema:** um handler pode tirar outro da mesma lista enquanto o `dispatch` ainda anda nela. Nenhum handler do jogo o faz hoje (o fim tira o HUD da lista do golo, que é outra), mas, se um o fizer, isto não pode saltar handlers nem rebentar.

```python
    def test_a_handler_may_unsubscribe_another_while_the_event_is_handed_out(self) -> None:
        """A handler that takes others off its own list mid-delivery: no handler of the game does
        it today, and the copy `dispatch` runs over keeps that delivery whole when one does."""

        def leave(_event: pygame.event.Event) -> None:
            self.queue.events.unsubscribe(GOAL_SCORED, self.heard.append)
            self.queue.events.unsubscribe(GOAL_SCORED, leave)  # the screen that left takes its own handler too

        self.queue.events.subscribe(GOAL_SCORED, leave)
        self.queue.events.subscribe(GOAL_SCORED, self.heard.append)
        self.queue.events.publish(_goal(0))
        self.queue.deliver()  # the copy of the list still calls the second handler this time
        self.queue.events.publish(_goal(0))
        self.queue.deliver()
        self.assertEqual(len(self.heard), 1)
```

- `leave` é um handler que tira o segundo handler e a si próprio, da mesma lista, a meio da entrega.
- **Primeira entrega:** `leave` corre primeiro e tira o `append`. Como o `dispatch` anda sobre uma cópia da lista, o `append` ainda ouve este evento. Sem a cópia, o Python saltava-o, porque a lista encolheu debaixo do ciclo.
- **Segunda entrega:** já ninguém está inscrito, por isso a lista fica com um só evento.
- `leave` também se tira a si próprio. Sem isso, a segunda entrega chamava-o outra vez, e o `unsubscribe` do `append`, que já saiu, dava erro.

### Só os tipos nossos

**Problema:** o loop passa ao `dispatch` todos os eventos, também as teclas. O `dispatch` tem de dizer quais eram nossos, e publicar ou ouvir um tipo do pygame é um engano que tem de dar erro.

```python
    def test_only_game_events_are_dispatched(self) -> None:
        self.assertTrue(self.queue.events.dispatch(_goal(0)))
        self.assertFalse(self.queue.events.dispatch(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_d)))

    def test_a_type_that_is_not_a_game_event_is_refused(self) -> None:
        with self.assertRaises(ValueError):
            self.queue.events.publish(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_d))
        with self.assertRaises(ValueError):
            self.queue.events.subscribe(pygame.KEYDOWN, self.heard.append)

    def test_the_two_types_are_ours_and_not_the_windows(self) -> None:
        self.assertNotEqual(GOAL_SCORED, MATCH_OVER)
        self.assertGreater(min(GOAL_SCORED, MATCH_OVER), pygame.USEREVENT)
```

- Um golo devolve `True`, e o `run` não o passa a mais ninguém. Uma tecla devolve `False` e segue para o F3 e para o fluxo.
- Publicar uma tecla, ou inscrever um handler nas teclas, dá `ValueError`: as teclas são do fluxo e não destes handlers.
- **Os tipos próprios (P7 pp.16–17):** `pygame.event.custom_type()` dá números acima de `pygame.USEREVENT`, a zona reservada aos eventos do programa. O teste confirma que os dois são diferentes e que estão nessa zona, longe dos da janela.

### O produtor: um golo, uma vez, e com os dados certos

**Problema:** o produtor tem de publicar só quando algo muda, com os dados do momento, e uma só vez por golo, embora o estado com o marcador novo se repita em muitos frames.

```python
class MatchEventsTest(unittest.TestCase):
    def setUp(self) -> None:
        self.queue: EventQueue = EventQueue()
        self.producer: MatchEvents = MatchEvents(self.queue.events)
        self.producer.start(START)

    def _types(self) -> list[int]:
        return [event.type for event in self.queue.posted]

    def test_a_state_with_nothing_new_publishes_nothing(self) -> None:
        self.producer.watch(replace(START, tick=1))
        self.assertEqual(self.queue.posted, [])

    def test_a_goal_is_published_once_with_its_seat_score_and_tick(self) -> None:
        scored = replace(START, tick=GOAL_TICK, score=(0, 1))
        self.producer.watch(scored)
        self.producer.watch(replace(scored, tick=GOAL_TICK + 1))  # the score stays up: no second goal
        self.assertEqual(self._types(), [GOAL_SCORED])
        goal = self.queue.posted[0]
        self.assertEqual((goal.seat, goal.score, goal.tick), (1, (0, 1), GOAL_TICK))
```

- Estes testes olham para o que foi publicado (`posted`) e não entregam nada: o que se testa é o produtor, não os handlers.
- `replace(START, tick=1)` é uma cópia do estado com o tick mudado ([bases: Dataclasses](../../bases.md#dataclasses)). Um tick a mais sem golo não publica nada.
- **Uma vez (P7 p.11):** o estado do golo e o seguinte têm os dois o marcador 0-1. Só o primeiro publica, porque o produtor compara com o anterior, e não com o 0-0 do início.
- **Os dados:** o lugar 1 marcou, o marcador é 0-1, o tick é o do golo. São valores, não o estado inteiro (P7 p.11): quem ouve não precisa de mais, e não fica preso a um objeto que muda.

### A rede: o golo sai do marcador e não do bit

**Problema:** o convidado recebe os estados por UDP e pode perder o datagrama do tick do golo, que é o único com o bit `GOAL` (ADR 0027). O golo não pode perder-se com ele.

```python
    def test_a_goal_comes_from_the_score_so_a_lost_state_does_not_lose_it(self) -> None:
        """The guest may lose the goal's datagram (ADR 0027); the next state has the score, not the bit."""
        later = replace(START, tick=GOAL_TICK + 5, score=(1, 0))  # no GOAL bit in its events
        self.producer.watch(later)
        self.assertEqual([event.seat for event in self.queue.posted], [0])
```

- O estado que chega é de 5 ticks depois do golo. Não tem o bit `GOAL`, mas tem o marcador 1-0. O produtor publica o golo do lugar 0 na mesma.

### O fim: depois do golo que ganha, e uma vez

**Problema:** o golo que ganha e o fim acontecem no mesmo tick. Os dois têm de sair, pela ordem em que aconteceram, e o fim não se pode repetir, porque a simulação do anfitrião continua a correr depois do fim.

```python
    def test_the_winning_goal_comes_before_the_end(self) -> None:
        nearly = replace(START, tick=GOAL_TICK, score=(GOALS_TO_WIN - 1, 2))
        won = replace(nearly, tick=GOAL_TICK + 1, score=(GOALS_TO_WIN, 2), outcome=Outcome.SEAT_0_WON)
        self.producer.watch(nearly)
        self.queue.posted.clear()
        self.producer.watch(won)
        self.assertEqual(self._types(), [GOAL_SCORED, MATCH_OVER])
        end = self.queue.posted[1]
        self.assertEqual((end.outcome, end.score, end.tick), (Outcome.SEAT_0_WON, (GOALS_TO_WIN, 2), GOAL_TICK + 1))

    def test_the_end_is_published_once(self) -> None:
        won = replace(START, tick=GOAL_TICK, score=(GOALS_TO_WIN, 0), outcome=Outcome.SEAT_0_WON)
        self.producer.watch(won)
        self.producer.watch(replace(won, tick=GOAL_TICK + 1))  # the host's minigame goes on ticking after the end
        self.assertEqual(self._types().count(MATCH_OVER), 1)
```

- `nearly` está a um golo do fim. O `clear()` apaga os golos que esse estado publicou, para o teste ver só o que o estado da vitória publica.
- **A ordem:** primeiro o golo, depois o fim. O HUD pulsa o golo da vitória e o fluxo passa ao ecrã de fim.
- **O fim leva o resultado, o marcador e o tick:** o ecrã de fim e o som (M4) não precisam de ler o estado.
- **Uma vez:** o fim só se publica na passagem de «a jogar» para «acabou». Dois estados seguidos com «acabou» dão um só `MATCH_OVER`.

### A Pinta: percentagem sem golos, e o fim por tempo

**Problema:** na Pinta o marcador sobe e desce quase em cada tick. Nenhuma dessas subidas é um golo, mas o fim tem de se publicar, mesmo empatado.

```python
    def test_a_share_that_goes_up_is_not_a_goal(self) -> None:
        """The Pinta's score is the area painted (ADR 0037): it goes up and down every few ticks."""
        self.producer.start(SHARE_START)
        self.producer.watch(replace(SHARE_START, tick=GOAL_TICK, score=(12, 0)))
        self.producer.watch(replace(SHARE_START, tick=GOAL_TICK + 1, score=(10, 7)))
        self.assertEqual(self.queue.posted, [])

    def test_a_match_that_ends_on_time_publishes_its_end(self) -> None:
        self.producer.start(SHARE_START)
        self.producer.watch(replace(SHARE_START, tick=GOAL_TICK, score=(40, 40), outcome=Outcome.DRAW))
        self.assertEqual(self._types(), [MATCH_OVER])
        self.assertIs(self.queue.posted[0].outcome, Outcome.DRAW)
```

- **Sem golos:** o lugar 0 sobe para 12%, depois desce para 10% enquanto o 1 sobe para 7%. Nada se publica.
- **O fim por tempo:** 40%–40% e empate. Sai um `MATCH_OVER`, e só ele, com o empate lá dentro, que é o que o HUD e o fluxo de ecrãs precisam.
- Usam o `ShareState` dos duplos ([`doubles.md`](doubles.md)).

### A revanche e o uso errado

**Problema:** a revanche começa do 0-0. Se o produtor continuasse a comparar com o fim da partida anterior, nunca mais publicava um fim. E usar o produtor sem partida é um erro do programador.

```python
    def test_a_new_match_starts_from_its_own_first_state(self) -> None:
        self.producer.watch(replace(START, tick=GOAL_TICK, score=(GOALS_TO_WIN, 0), outcome=Outcome.SEAT_0_WON))
        self.queue.posted.clear()
        self.producer.start(START)  # the rematch, from 0-0
        self.producer.watch(replace(START, tick=GOAL_TICK, score=(1, 0)))
        self.assertEqual(self._types(), [GOAL_SCORED])

    def test_watching_before_a_match_started_raises(self) -> None:
        with self.assertRaises(RuntimeError):
            MatchEvents(self.queue.events).watch(START)
```

- Depois do `start(START)`, o 1-0 da revanche compara-se com o 0-0, e sai um golo. Sem o `start`, comparava-se com o marcador final da outra partida, e o 1-0 parecia uma descida: nenhum golo.
- `watch` sem `start` dá `RuntimeError`, em vez de comparar com nada.

## Matéria usada

| Tópico | Slides | Nos testes |
|---|---|---|
| Despacho em fila | P7 p.12 | o handler só ouve depois do `deliver` |
| Esvaziar a fila no início do frame | P7 p.13 | o `deliver` do `EventQueue`, como o `run` |
| Dados do evento, sai uma vez | P7 p.11 | golo e fim uma só vez, com valores |
| Tipos próprios com `custom_type` | P7 pp.16–17 | os dois tipos acima de `USEREVENT` |
| Vida de um listener | P7 p.25 | inscrever duas vezes e sair sem entrar dão erro |
| Cadeia de handlers | P7 p.26 | um handler tira outro a meio da entrega |
| Testar eventos | P7 p.28 | fila injetada, handler focado, entrega à mão |
| Observer | P4 pp.12–14 | vários handlers no mesmo tipo, pela ordem |
| UDP sem garantia de entrega | P8 p.11, ADR 0027 | o golo sai do marcador, não do bit |

## O que dizer na defesa

- "Os testes dão ao `GameEvents` uma lista em vez da fila do pygame e entregam os eventos à mão, como o loop no início do frame. Assim provam que o despacho é em fila: o handler não ouve no `publish`, só no `deliver`."
- "O produtor testa-se pelo que publica: um golo uma vez, com o lugar, o marcador e o tick, o golo da vitória antes do fim, e o fim uma vez. Um estado sem o bit `GOAL` mas com o marcador novo também dá golo, porque o convidado pode perder o datagrama do golo."
- "Os erros da vida de um listener da P7 p.25 dão exceção e têm teste, e o handler que tira outro a meio da entrega também: o `dispatch` anda sobre uma cópia da lista."

## Perguntas que o docente pode fazer

1. **Porque não usam a fila do pygame nos testes?** Só existe com o pygame iniciado e é partilhada: um evento esquecido num teste aparecia no seguinte. A lista é de cada teste, e o teste decide quando entregar. A P7 p.28 pede isto: injetar a fila e testar os handlers à parte.
2. **Como sabem que o handler não corre logo no `publish`?** O primeiro teste olha para a lista do handler entre o `publish` e o `deliver`, e ela está vazia.
3. **Porque é que tirar um handler a meio da entrega não salta o seguinte?** Porque o `dispatch` anda sobre uma cópia da lista. O teste mostra os dois lados: na primeira entrega, o handler tirado ainda ouve; na segunda, já não. No jogo de hoje não acontece: o fim tira o HUD da lista do golo, e a lista que está a ser percorrida é a do fim. A cópia é uma defesa barata, um tuplo por evento de jogo.
4. **O que acontece se o convidado perder o estado do golo?** O estado seguinte tem o marcador novo, e o produtor compara marcadores. O teste usa um estado de 5 ticks depois, sem o bit `GOAL`, e o golo sai na mesma.
5. **Porque não testam o `MatchEvents` com a simulação a correr?** Não é preciso: o produtor só lê o marcador, o resultado e o tick. Com `replace`, cada teste faz exatamente o estado de que precisa, sem jogar até ao golo. A partida inteira, com a simulação e o fluxo, testa-se em `test_app.py`.
