# `party/core/events.py`

**Em resumo:** quando acontece alguma coisa numa partida, um golo ou o fim, este ficheiro avisa quem precisa de saber. Uma peça olha para o jogo em cada frame e, quando vê que algo mudou, deixa um aviso numa fila. No início do frame seguinte, o aviso é entregue a quem se inscreveu para o ouvir: o marcador faz o número pulsar, e o fluxo do jogo passa ao ecrã de fim.

Um evento é um aviso de que algo aconteceu, com os dados de que quem o ouve precisa (P7 p.3). Este ficheiro tem as três peças da P7: o **produtor**, que decide que algo aconteceu (`MatchEvents`); os **eventos**, com nome e dados (`GOAL_SCORED`, `MATCH_OVER`); e quem entrega os eventos aos **handlers**, o código que reage (`GameEvents`). A matéria da aula está explicada em [`p07_eventos.md`](../../../p07_eventos.md); a decisão, no ADR 0033.

## O código, bloco a bloco

### Importações e os dois tipos de evento

**Problema:** os nossos eventos vão para a mesma fila do pygame que as teclas e o fecho da janela, e precisam de um número de tipo que não se confunda com nenhum desses.

```python
from collections.abc import Callable
from typing import Any

import pygame

from party.core.state import Outcome, ScoreKind, State

# Event types of our own (P7 pp.16-17), reserved once, as the module loads: pygame hands them out
# from its user range, so they never clash with the window's events nor with each other.
GOAL_SCORED: int = pygame.event.custom_type()  # fields: seat, score, tick
MATCH_OVER: int = pygame.event.custom_type()  # fields: outcome, score, tick

Handler = Callable[[pygame.event.Event], None]
Post = Callable[[pygame.event.Event], object]
```

- Cada evento do pygame tem um `type`, um número que diz o que é: `pygame.KEYDOWN` é uma tecla carregada, `pygame.QUIT` é o fecho da janela.
- **`pygame.event.custom_type()` reserva um número novo (P7 p.16).** O pygame guarda uma gama de números para os jogos e dá o seguinte livre em cada chamada. Assim, `GOAL_SCORED` e `MATCH_OVER` nunca coincidem com um evento da janela nem um com o outro. O teste `test_the_two_types_are_ours_and_not_the_windows` confirma que os dois ficam acima de `pygame.USEREVENT`, o início dessa gama.
- Reservam-se uma vez, quando o módulo é importado. O Python só corre um módulo na primeira importação, por isso o número é o mesmo em todo o jogo ([bases: Módulos e imports](../../../bases.md#módulos-e-imports)).
- **Os dados de cada evento** (P7 p.11): o golo leva o lugar de quem marcou (`seat`), o marcador novo (`score`) e o tick; o fim leva o resultado (`outcome`), o marcador final e o tick. São valores (números, tuplos, um `Outcome`) e não objetos que mudam, como a P7 p.11 recomenda: quem recebe o evento não pode estragar o estado do jogo. Verificado a 27 nov: a fila real do pygame entrega estes campos intactos, o próprio objeto `Outcome` incluído.
- `Handler` é o tipo de um handler: uma função que recebe um evento e não devolve nada. `Post` é o tipo da função que mete um evento na fila. São *aliases*, nomes curtos para tipos compridos ([bases: Variáveis e type hints](../../../bases.md#variáveis-e-type-hints)).

### `GameEvents`: quem entrega os eventos

**Problema:** quem decide que houve golo não deve conhecer quem reage ao golo. O HUD reage hoje, o som reage no M4, e o produtor não pode mudar de cada vez que entra um ouvinte novo.

```python
class GameEvents:
    """Observer (P4 pp.12-14), the functional way of p.14: handlers subscribe to an event type, and
    whoever publishes knows none of them. Delivery is queued, through an Event Queue (P4 pp.34-35;
    P7 p.12): `publish` posts the event to pygame's queue, and the window loop, which empties that
    queue once at the start of each frame (P7 p.13), hands each game event to `dispatch`. A handler
    thus sees an event at the start of the frame after the one that published it, with that
    frame's states already made (P7 p.26).
    `post` is pygame's, which needs the window; a test gives one that keeps the events in a list."""

    __slots__ = ("_post", "_handlers")

    def __init__(self, post: Post = pygame.event.post) -> None:
        self._post: Post = post
        self._handlers: dict[int, list[Handler]] = {GOAL_SCORED: [], MATCH_OVER: []}
```

- **Observer (P4 pp.12–14):** um objeto avisa uma lista de interessados sem saber quem são. A P4 mostra duas formas: com classes, em que cada observador implementa um método `on_notify`, e a funcional, da p.14, em que os observadores são funções numa lista. Usamos a funcional: um handler é qualquer função que recebe um evento, por isso o HUD só precisa de um método, sem herdar de nada.
- **Entrega em fila (P7 p.12):** a P7 distingue o despacho imediato, em que quem publica chama logo os handlers, do despacho em fila, em que o evento espera numa fila até alguém a esvaziar. Usamos a fila, e a fila é a do pygame. Com o despacho imediato, o golo seria tratado a meio do `update` do ecrã; um handler que mudasse de ecrã fá-lo-ia a meio de outro ecrã a trabalhar.
- **Quando é entregue (P7 p.13):** o `run` da `app.py` esvazia a fila do pygame uma vez, no início de cada frame. O evento publicado no frame 10 é ouvido no início do frame 11. É a resposta à pergunta da P7 p.13 («quando é que o handler do marcador vê o EnemyDestroyed?»).
- **`post` entra por parâmetro.** Por omissão é o `pygame.event.post`, que precisa da janela aberta. Os testes passam o `append` de uma lista (o `EventQueue`, [`doubles.md`](../../tests/doubles.md)), para verem o que foi publicado sem janela.
- `_handlers` é um dicionário com uma lista de handlers por tipo de evento. Começa com as duas listas vazias, e só esses dois tipos são aceites ([bases: Classes e objetos](../../../bases.md#classes-e-objetos) para o `__slots__`).

### `publish`: meter na fila

**Problema:** publicar tem de ser rápido e não pode chamar ninguém; e um tipo errado tem de dar erro logo, e não perder-se em silêncio.

```python
    def publish(self, event: pygame.event.Event) -> None:
        """Queue a game event for the next frame's handlers."""
        self._handlers_of(event.type)  # only game events: a typo in a type fails here, not in silence
        self._post(event)
```

- A primeira linha só confirma que o tipo é um dos nossos: o `_handlers_of` dá erro se não for. Sem ela, um evento com o tipo errado ia para a fila e ninguém o ouvia, sem aviso.
- A segunda mete o evento na fila. Nenhum handler corre aqui.

### `subscribe` e `unsubscribe`: entrar e sair da lista

**Problema:** um ecrã que se inscreve duas vezes reage duas vezes ao mesmo golo, e um ecrã que sai sem se ter inscrito é sinal de um erro no fluxo. Os dois casos têm de dar erro, e não passar em silêncio.

```python
    def subscribe(self, event_type: int, handler: Handler) -> None:
        """Have `handler` called with each event of `event_type`. Subscribing the same handler
        twice is the bug of P7 p.25, the reaction running twice, so it raises."""
        handlers = self._handlers_of(event_type)
        if handler in handlers:
            raise ValueError(f"{handler!r} already hears event type {event_type}")
        handlers.append(handler)

    def unsubscribe(self, event_type: int, handler: Handler) -> None:
        """Stop calling `handler`. Whoever subscribed unsubscribes (P7 p.25); a handler that was
        not subscribed raises, so a screen that leaves without having come in shows up in a test."""
        self._handlers_of(event_type).remove(handler)
```

- **O bug comum da P7 p.25:** abrir um menu duas vezes inscreve a mesma função duas vezes, e a reação corre a dobrar. Aqui, inscrever um handler que já está na lista dá `ValueError`.
- **Quem se inscreve é quem sai (P7 p.25):** o ecrã da partida inscreve o HUD no `enter` e tira-o no `exit` ([`screens.md`](../screens.md)). Tirar um handler que não está na lista dá erro (o `remove` das listas do Python dá `ValueError`). Assim, um ecrã que sai sem ter entrado aparece num teste.
- **Um método serve de handler:** `hud.goal` cria um objeto novo de cada vez que se escreve, mas dois deles são iguais (`==`) quando são o mesmo método do mesmo objeto. Por isso o `in` e o `remove`, que comparam com `==`, encontram-no.
- `{handler!r}` põe na mensagem a representação do handler, para se saber qual era ([bases: Erros](../../../bases.md#erros-raise-try-e-with)).

### `dispatch`: entregar um evento

**Problema:** o loop da janela tira da fila os eventos todos, os nossos e os do pygame, e tem de saber quais são para os handlers e quais seguem para o fluxo.

```python
    def dispatch(self, event: pygame.event.Event) -> bool:
        """Call the handlers of one event taken from the queue, in the order they subscribed;
        returns whether it was a game event. They run over a copy of the list, so a handler that
        takes another off this same list does not make the loop skip the next one. None of the
        game's handlers does that today (the end of a match takes the HUD off the goal's list, not
        the end's): the copy is a guard for the one that will."""
        handlers = self._handlers.get(event.type)
        if handlers is None:
            return False
        for handler in tuple(handlers):
            handler(event)
        return True
```

- Se o tipo não é nosso, devolve `False`, e o `run` passa o evento ao F3 e ao fluxo, como antes.
- Os handlers correm pela ordem em que se inscreveram.
- **Corre sobre uma cópia da lista (`tuple(handlers)`).** Mudar uma lista enquanto se anda nela faz o Python saltar elementos. Com a cópia, um handler tirado a meio ainda ouve este evento, e já não ouve o seguinte; o teste `test_a_handler_may_unsubscribe_another_while_the_event_is_handed_out` mostra os dois lados.
- **Hoje é só uma defesa.** O handler do fim muda o fluxo de ecrã, e o ecrã que sai tira o HUD da lista do `GOAL_SCORED`. Mas a entrega que está a correr é a do `MATCH_OVER`, que é outra lista. Nenhum handler do jogo tira outro da lista que está a ser percorrida. A cópia custa um tuplo por evento de jogo (um golo, um fim), e não por frame, e guarda o caso em que um handler futuro o faça.
- Devolve `True`, e o `run` não passa o evento a mais ninguém.

### `_handlers_of`: a lista de um tipo, ou um erro

**Problema:** o `publish`, o `subscribe` e o `unsubscribe` têm de saber se um tipo de evento é nosso, e escrever essa pergunta três vezes dava três sítios para a mudar.

```python
    def _handlers_of(self, event_type: int) -> list[Handler]:
        handlers = self._handlers.get(event_type)
        if handlers is None:
            raise ValueError(f"{event_type} is not a game event type")
        return handlers
```

- Uma só função para a pergunta «este tipo é nosso?», usada pelo `publish`, pelo `subscribe` e pelo `unsubscribe`. O `dispatch` não a usa, porque para ele um tipo de fora não é erro: é uma tecla.

### `MatchEvents`: o produtor

**Problema:** a simulação não sabe que há ecrãs nem som, e o estado diz como está a partida, não o que acabou de acontecer. Alguém tem de comparar os estados e dizer «houve golo», uma vez por golo.

```python
class MatchEvents:
    """The producer of a match's game events (P7 p.3): it compares each state it is shown with the
    last one and publishes what changed, once. The facts come from the score and the outcome, which
    every state carries, and not from the GOAL bit, which only the goal's tick carries: the guest
    gets the states by UDP and may lose that one (ADR 0027), but the next state has the new score.
    For the same reason, one look per frame is enough: a score that went up stays up. A point
    that goes up is a goal only where the score counts points (`ScoreKind.POINTS`, the hockey); the
    Pinta's score is its share of the area painted, which goes up and down all match, so it has no
    goals, only the end (ADR 0037)."""

    __slots__ = ("_events", "_last")

    def __init__(self, events: GameEvents) -> None:
        self._events: GameEvents = events
        self._last: State[Any] | None = None  # the last state shown, None before a match
```

- **O produtor (P7 p.3)** é quem deteta ou decide que algo aconteceu. Na P7, o combate decide que o inimigo morreu e publica `EnemyDestroyed`. Aqui, o `MatchEvents` vê o marcador subir e publica `GOAL_SCORED`.
- **Porque não fica na simulação:** a simulação é pura e corre só no anfitrião (ADR 0008 e 0031). O convidado não tem simulação, só os estados que chegam por UDP. Um produtor que olha para os estados funciona igual nos dois PCs e contra a IA.
- **Porque o marcador e não o bit `GOAL`:** o bit `GOAL` só está no estado do tick do golo. O convidado pode perder esse datagrama (ADR 0027), mas o estado seguinte já tem o marcador novo. Um marcador que subiu fica subido, por isso olhar uma vez por frame chega, mesmo que o frame tenha vários ticks.
- `_last` é o último estado visto. Antes de uma partida é `None`.
- **Na Pinta não há golos.** O marcador é a percentagem da arena pintada, que sobe e desce quase em cada tick. Se cada subida fosse um golo, o som do golo tocava sem parar. Por isso o produtor só procura golos quando o estado diz que o marcador conta pontos (`SCORE_KIND`, [`state.md`](state.md)). O fim publica-se nos dois.

### `start` e `watch`: comparar e publicar

**Problema:** cada partida começa do zero, e um golo ou um fim só se publicam uma vez, mesmo que o estado fique igual durante muitos frames.

```python
    def start(self, first: State[Any]) -> None:
        """Follow a new match from its first state, which says nothing happened yet."""
        self._last = first

    def watch(self, state: State[Any]) -> None:
        """Publish what changed since the last state: each seat's goal first, then the end, in the
        order they happened, as the goal that wins a match comes before its end."""
        last = self._last
        if last is None:
            raise RuntimeError("no match: start must come before watch")
        # most frames have no goal, and make nothing to find that out
        if state.SCORE_KIND is ScoreKind.POINTS and state.score != last.score:
            for seat, (before, after) in enumerate(zip(last.score, state.score)):
                if after > before:
                    self._events.publish(
                        pygame.event.Event(GOAL_SCORED, seat=seat, score=state.score, tick=state.tick)
                    )
        if last.outcome is Outcome.PLAYING and state.outcome is not Outcome.PLAYING:
            self._events.publish(
                pygame.event.Event(MATCH_OVER, outcome=state.outcome, score=state.score, tick=state.tick)
            )
        self._last = state
```

- `start` recebe o primeiro estado de uma partida nova. Na revanche, isto apaga o estado final da partida anterior; sem ele, o produtor compararia a revanche com o fim da outra e nunca publicaria o fim seguinte.
- `watch` sem `start` é um erro do programador, e dá `RuntimeError`.
- **Primeiro, se o marcador conta pontos e mudou.** `SCORE_KIND` é uma constante da classe, por isso perguntar não custa nada. Comparar dois tuplos não cria nenhum objeto, e na maior parte dos frames não há golo: o ciclo nem chega a correr.
- **Os golos:** `zip` junta o marcador antigo e o novo, lugar a lugar, e `enumerate` dá o número do lugar. Os dois criam pequenos objetos, por isso só correm quando o marcador mudou. Se o marcador de um lugar subiu, publica um golo desse lugar.
- **O fim:** publica-se só na passagem de «a jogar» para «acabou». Nos frames seguintes, o estado continua «acabou», mas o anterior também, por isso não se publica outra vez (P7 p.11: o evento sai uma vez, quando a vida cruza o zero pela primeira vez).
- **A ordem:** o golo que ganha a partida sai antes do fim, como aconteceu.
- No fim, o estado visto passa a ser o último.

## Números

O `watch` compara dois tuplos de dois números e dois `Outcome` por frame e não cria nada quando nada muda: o ciclo dos golos só corre quando o marcador mudou. Um evento novo só se cria num golo ou no fim. Não foi medido à parte: o `measure_tick` mede a simulação, e isto corre no ecrã, fora dela.

## Matéria usada

| Tópico | Slides | No código |
|---|---|---|
| Produtor, evento e handler | P7 p.3 | `MatchEvents`, `GOAL_SCORED`/`MATCH_OVER`, os handlers inscritos |
| Evento, comando e estado | P7 p.4 | o produtor tira factos (eventos) da diferença entre estados |
| Viagem do evento: publicar, entregar, reagir | P7 p.5 | `publish`, `dispatch`, o handler |
| Dados do evento, dono claro, sai uma vez | P7 p.11 | campos com valores; o fim só na passagem para «acabou» |
| Despacho imediato e em fila | P7 p.12 | em fila, a do pygame |
| Esvaziar a fila uma vez no início do frame | P7 p.13 | o `run` chama o `dispatch` no início do frame |
| Tipos próprios com `custom_type` | P7 pp.16–17 | `GOAL_SCORED`, `MATCH_OVER` |
| Vida de um listener | P7 p.25 | `subscribe` duas vezes e `unsubscribe` sem `subscribe` dão erro |
| Cadeia de handlers | P7 p.26 | os estados do frame já estão feitos quando o handler corre |
| Observer, na forma funcional | P4 pp.12–14 | `GameEvents`, com funções como observadores |
| Event Queue | P4 pp.34–35 | a fila do pygame entre quem publica e quem ouve |

## O que dizer na defesa

- "O `MatchEvents` é o produtor da P7: compara cada estado com o anterior e publica o golo e o fim uma vez. Tira-os do marcador e não do bit `GOAL`, porque o convidado pode perder o estado do golo por UDP e o marcador fica nos seguintes."
- "O `GameEvents` é o Observer da P4, na forma funcional, com entrega em fila: o evento vai para a fila do pygame, e o loop esvazia-a no início de cada frame, como na política da P7 p.13. O handler ouve o golo no frame a seguir."
- "Inscrever o mesmo handler duas vezes dá erro, e tirar um que não está inscrito também: é o bug comum da P7 p.25, apanhado nos testes."

## Perguntas que o docente pode fazer

1. **Porque não chama o ecrã diretamente o HUD quando vê um golo?** Podia, e era mais simples para um ouvinte só (P7 p.10). Mas o golo vai ter outros ouvintes, o som no M4, e o fim já tem um, o fluxo. Com eventos, quem publica não muda quando entra um ouvinte novo (P7 p.24).
2. **Porque fila e não despacho imediato?** Com o despacho imediato, o handler do fim mudava o fluxo de ecrã a meio do `update` do ecrã da partida. Com a fila, o fluxo muda no início do frame seguinte, antes de qualquer ecrã trabalhar (P7 pp.12–13).
3. **Então o fim aparece um frame mais tarde?** Sim, 8 a 17 ms, conforme os FPS. O último frame da partida desenha-se, e o ecrã de fim aparece no seguinte. Não se vê.
4. **E se o jogador carregar no Esc no mesmo frame em que a partida acaba?** É a pergunta da P7 p.15. O pygame lê as teclas e o foco do sistema quando o loop pede a lista, no início do frame. O fim publicado no frame 10 entra na fila antes das teclas do frame 11, por isso o fim é entregue primeiro. Um Esc que chegou antes do frame 10 é tratado no frame 10, antes do `update`: a partida já está em pausa e não avança, e o fim só acontece depois de voltar. Se algum evento do sistema passasse à frente do fim e abrisse a pausa, o par (`PAUSED`, `MATCH_ENDED`) do fluxo levava-o na mesma ao ecrã de fim ([`flow.md`](flow.md)).
5. **Porque é que o marcador sobe no ecrã antes do pulso?** O estado com o golo desenha-se no frame em que chega; o evento do golo é ouvido no início do seguinte. O número novo aparece um frame antes de pulsar.
6. **Como se testa sem janela?** O `GameEvents` recebe a função que mete o evento na fila. Os testes passam o `append` de uma lista e entregam os eventos no início de cada frame pelo mesmo `deliver_events` do `run` (P7 p.28). Um teste da `app.py` usa a fila verdadeira do pygame, com o driver de vídeo `dummy`, que não abre janela.
7. **E na Pinta, onde o marcador é a área pintada?** Lá, o marcador sobe e desce quase em cada tick, e um ponto não é um golo. O estado da Pinta diz que o seu marcador é uma percentagem (`ScoreKind.PERCENT`), e o `MatchEvents` não procura golos nele: só publica o fim, que na Pinta é aos 60 s e pode ser empate (ADR 0037). A regra não fala da Pinta pelo nome, por isso a petanca, que conta pontos, tem golos sem mudar nada aqui.
8. **Os dois tipos estão escritos dentro do `GameEvents`. Um tipo novo obriga a mexer nesta classe?** Sim, e é uma troca consciente. Com os tipos fixos, publicar ou inscrever um tipo com gralha dá erro logo. O preço é o O do SOLID (aberto a extensão, fechado a modificação): o som do M4 não precisa de tipo novo, mas a Pinta pode precisar. Quando precisar, o construtor passa a receber os tipos, e os erros de gralha continuam. Fazê-lo já era desenhar para um uso que ainda não existe.
