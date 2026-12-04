# P7 Programação orientada a eventos, no nosso código

**Em resumo:** num jogo, muitas partes querem saber quando algo acontece. Quando há um golo, o marcador quer fazer pulsar o número, o som (no M4) quer tocar, e no fim da partida o jogo quer mostrar o ecrã de fim. Em vez de quem vê o golo chamar cada uma dessas partes, deixa um aviso numa fila, e no início do frame seguinte o aviso é entregue a quem se inscreveu para o ouvir. Este ficheiro explica a matéria da P7 tal como está no nosso código.

Os slides são os da P7 Expanded, "Event Driven Programming", de Diogo Gomes (28 páginas), a versão que está no Moodle desde 15 nov. A decisão está no ADR 0033.

## Produtor, evento e handler (pp.2–5)

### O conceito

Um projétil acerta num inimigo, que perde a última vida. Daí saem várias reações: tirar o inimigo, dar pontos, tocar um som, atualizar o contador. A pergunta da p.2 é: que sistema decide que o inimigo morreu, e que sistemas só precisam de ouvir?

A p.3 dá os nomes:

- **Produtor:** o sistema que deteta ou decide que algo aconteceu. No slide, o combate.
- **Evento:** uma ocorrência com nome e com os dados de que quem o ouve precisa. No slide, `EnemyDestroyed`.
- **Handler:** o código que reage quando o evento lhe chega. No slide, somar os pontos.

A p.4 separa três coisas que se confundem:

- **Comando:** um pedido, que o jogo pode recusar (disparar com a arma a arrefecer). Os nossos comandos são os da P4 ([`p04_padroes.md`](p04_padroes.md#command-pp37)).
- **Evento:** um facto, depois de o jogo aceitar o pedido (`WeaponFired`).
- **Estado:** um valor que continua verdadeiro até outra mudança (`weapon_ready = False`).

A p.5 mostra a viagem de um evento: o produtor cria-o e publica-o; alguém entrega-o, já (um despachante chama os handlers) ou mais tarde (uma fila guarda-o); e cada handler reage à sua maneira.

### Onde está no nosso código

Em `party/core/events.py` ([explicação](codigo/party/core/events.md)):

- O **produtor** é o `MatchEvents`. Em cada frame, o ecrã da partida mostra-lhe o estado mais recente, e ele compara-o com o anterior: se o marcador conta pontos e o de um lugar subiu, houve golo; se a partida passou de «a jogar» para «acabou», houve fim. Na Pinta, o marcador é a percentagem da arena pintada, e não há golos.
- Os **eventos** são `GOAL_SCORED` (lugar, marcador, tick) e `MATCH_OVER` (resultado, marcador, tick).
- Os **handlers** são o `goal` do HUD, que faz pulsar o número ([`hud.md`](codigo/party/core/hud.md)), e o `end_match` da `build_flow`, que passa o fluxo ao ecrã de fim ([`app.md`](codigo/party/app.md)).

**Problema:** os ecrãs só veem estados, e o golo e o fim são mudanças entre dois deles; o produtor compara o estado novo com o anterior e publica o que mudou.

```python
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
```

**Estado ou evento (p.4):** o marcador é estado, e o HUD lê-o do estado em cada frame. O golo é um evento, e o HUD ouve-o. O produtor tira os eventos da diferença entre dois estados.

### Porquê assim, e o que ficou de fora

- **O produtor olha para os estados, e não para dentro da simulação.** A simulação é pura e só corre no anfitrião (ADR 0008 e 0031); o convidado só tem os estados que chegam. Um produtor que compara estados funciona igual contra a IA, no anfitrião e no convidado.
- **Do marcador, e não do bit `GOAL`.** O bit só está no estado do tick do golo, e o convidado pode perder esse datagrama (ADR 0027). O marcador está em todos os estados seguintes.
- **Ficou de fora** pôr o produtor na simulação, a publicar no tick do golo: o convidado não ouviria nada.

### O que dizer na defesa

- "O produtor é o `MatchEvents`: compara o estado de cada frame com o anterior e publica o golo e o fim. O marcador é estado e lê-se do estado; o golo é um facto, e ouve-se como evento, como na p.4."

### Perguntas que o júri pode fazer

1. **Quem decide que houve golo?** A simulação conta o golo no marcador. O `MatchEvents` vê o marcador subir e publica o evento. Quem só precisa de saber (o HUD, o som) ouve.
2. **Qual é a diferença entre um comando e um evento no vosso jogo?** O comando é a intenção do jogador num tick (`PlayerIntent`, P4), que a simulação pode ignorar, por exemplo durante a pausa do golo. O evento é o que aconteceu: o golo já contado.

## Chamada direta ou evento, e os dados do evento (pp.10–11)

### O conceito

A p.10 compara: com uma **chamada direta** (`score.add(points)`), a dependência e o caminho ficam à vista; com um **evento**, o combate publica e quem está inscrito decide o que fazer. A fronteira prática: as regras essenciais ficam com o dono, e os outros sistemas são avisados depois de o resultado estar decidido.

A p.11 diz como desenhar os dados: um facto útil (`EnemyDestroyed(enemy_id=42, points=100, frame=812)`), um dono claro (o combate publica a morte uma vez, quando a vida cruza o zero pela primeira vez) e um contrato estável (nomes, unidades e significado combinados; valores ou IDs em vez de objetos que mudam).

### Onde está no nosso código

- **A regra fica com o dono:** a simulação decide o golo e o fim e conta-os no estado (ADR 0022). Os eventos só avisam depois, com o estado já feito.
- **Uma vez:** o fim publica-se na passagem de «a jogar» para «acabou». O anfitrião continua a correr ticks depois do fim e o convidado continua a receber o último estado, mas o anterior também já dizia «acabou», por isso não sai outro fim (`test_the_end_is_published_once`).
- **Valores:** o lugar, o marcador (um tuplo), o tick, o resultado (um `Outcome`). Nenhum objeto que mude.

### Porquê assim, e o que ficou de fora

- **A chamada direta** do ecrã ao HUD chegava para um ouvinte. Ficou de fora porque o golo vai ter outro ouvinte, o som, e o fim já tem um, o fluxo (p.24: uma reação nova entra sem mexer em quem publica).

### Perguntas que o júri pode fazer

1. **Porque é que o evento leva o tick?** É o «frame» do facto útil da p.11. Hoje ninguém o usa para decidir; serve para registar a causa ao depurar (p.21).

## Entrega em fila, e em que frame (pp.6–7, 12–13)

### O conceito

O game loop das pp.6–7 tem três fases: tratar os eventos pendentes, avançar a simulação, desenhar e esperar. No nosso código, a espera da última fase é o `flip` com vsync, ou o `Clock.tick(120)` num PC sem vsync: o `open_window` escolhe uma das duas ([`app.md`](codigo/party/app.md), ADR 0059). A p.12 compara duas entregas: no **despacho imediato**, quem publica chama os handlers antes de voltar, e um erro num handler interrompe quem publicou; no **despacho em fila**, quem publica deixa os dados numa fila, e os handlers correm quando alguém a esvazia. A p.12 pede que se escreva em que fase se entrega e o que acontece aos eventos criados durante a entrega.

A p.13 dá a política: esvaziar a fila do pygame uma vez, no início do frame. No frame 10, lê-se o input, o tratamento das colisões publica `EnemyDestroyed`, e desenha-se. Quando é que o handler do marcador o vê? No início do frame 11.

Um exemplo pequeno, fora do nosso código, com a fila real do pygame:

**Problema:** um evento publicado a meio de um frame tem de chegar aos handlers num momento certo e previsível; a fila esvazia-se uma vez, no início do frame seguinte.

```python
import os

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")  # no window needed for this example

import pygame

GOAL = pygame.event.custom_type()  # reserved once, at setup (p.16)

pygame.init()
score = 0
for frame in range(3):
    for event in pygame.event.get():  # drain once, at the start of the frame (p.13)
        if event.type == GOAL:
            score += event.points
            print(f"frame {frame}: heard the goal, score {score}")
    if frame == 0:
        pygame.event.post(pygame.event.Event(GOAL, points=1))  # published in frame 0 (p.17)
        print("frame 0: goal published")
pygame.quit()
assert score == 1
```

Escreve `frame 0: goal published` e depois `frame 1: heard the goal, score 1`.

### Onde está no nosso código

O `publish` do `GameEvents` mete o evento na fila do pygame. O `run` da `app.py` esvazia-a no início de cada frame e passa a lista ao `deliver_events`, que dá cada evento ao `dispatch`, antes do F3 e do fluxo ([`app.md`](codigo/party/app.md)):

**Problema:** os eventos têm de se tratar todos no início do frame, sem esperar por input; o `run` esvazia a fila uma vez e passa a lista.

```python
            deliver_events(pygame.event.get(), events, flow, renderer)  # never waits: the game moves without input
```

**Problema:** cada evento tem um só destino: primeiro os handlers do jogo, depois o F3, e só o resto chega ao fluxo.

```python
    for event in pending:
        if not events.dispatch(event) and not switch_debug(event, renderer):
            handle_event(event, flow)
```

O golo e o fim publicados no `update` do frame 10 são ouvidos no início do frame 11, antes de qualquer ecrã trabalhar. Um evento criado durante a entrega (nenhum handler nosso publica, hoje) iria para a fila do pygame e só seria entregue no frame seguinte, porque o `get` já tirou a lista deste: é a entrega adiada que a p.26 recomenda para os avisos em cadeia.

### Porquê assim, e o que ficou de fora

- **A fila, e não o despacho imediato.** O handler do fim muda o fluxo de ecrã. Com o despacho imediato, fá-lo-ia a meio do `update` do ecrã da partida, que ainda estava a trabalhar. Com a fila, a mudança acontece no início do frame seguinte, com os estados do frame já feitos (p.26).
- **O custo:** o ecrã de fim aparece um frame depois do último frame da partida, 8 a 17 ms conforme os FPS. Não se vê.
- **A fila do pygame, e não uma nossa.** Já existe, já é esvaziada uma vez por frame, e mete os nossos eventos na mesma ordem que as teclas. Uma fila nossa obrigava a decidir qual se esvazia primeiro.

### O que dizer na defesa

- "A entrega é em fila: o `publish` mete o evento na fila do pygame, e o `run` esvazia-a uma vez no início do frame, como na política da p.13. O golo do frame 10 é ouvido no início do frame 11."

### Perguntas que o júri pode fazer

1. **Quando é que o HUD vê o golo?** No início do frame a seguir àquele em que o ecrã viu o marcador subir. O número novo aparece um frame antes de pulsar.
2. **E se um handler publicar outro evento?** Iria para a fila do pygame e seria entregue no início do frame seguinte, com os estados desse frame já feitos (p.26). Hoje nenhum o faz.

## Estado atual, evento e guarda, e a ordem no mesmo frame (pp.14–15)

### O conceito

A p.14 mostra o mesmo input a fazer coisas diferentes em estados diferentes: a jogar, o espaço dispara; em pausa, não faz nada. A p.15 junta estado atual, evento e guarda (`Playing` + `PlayerDamaged` + vida ≤ 0 → `GameOver`) e faz uma pergunta: se `PausePressed` e `PlayerDamaged` chegarem no mesmo frame, que política se aplica?

### Onde está no nosso código

O fluxo do jogo é o DFA da P5 ([`p05_fsm.md`](p05_fsm.md#o-fluxo-do-jogo-um-dfa-com-objetos-de-estado-pp710-1624)). O handler do fim dispara o símbolo `MATCH_ENDED`, e a tabela diz para onde vai conforme o estado atual: de `PLAYING` ou `PAUSED` para `MATCH_OVER`, de `ROOM_MATCH` ou `ROOM_MENU` para `ROOM_MATCH_OVER`. Num estado sem esse par, o fluxo fica onde está.

**Problema:** o fim da partida tem de mudar o ecrã, mas o produtor não sabe de ecrãs; o handler só dispara o símbolo `MATCH_ENDED`, e a tabela do fluxo decide para onde se vai.

```python
    def end_match(_event: pygame.event.Event) -> None:
        flow.fire(FlowEvent.MATCH_ENDED)
```

**A ordem no mesmo frame (a pergunta da p.15):** o pygame lê as teclas e o foco do sistema quando o loop pede a lista, no início do frame. O fim que o frame 10 publicou já está na fila nesse momento, por isso sai antes das teclas do frame 11. Um Esc que chegou antes do frame 10 é tratado no frame 10, antes do `update`: a partida fica em pausa e não avança, e o fim só acontece depois de voltar.

O SDL, a biblioteca por baixo do pygame, também mete alguns eventos na fila noutras alturas (a janela que aparece, um dispositivo de som ligado). Para as teclas e o foco não se conseguiu trocar a ordem, mas não está provado que nunca aconteça. Por isso a tabela tem também o par (`PAUSED`, `MATCH_ENDED`) → `MATCH_OVER`: se o foco sair antes do fim e abrir a pausa, o fim chega na mesma ao ecrã de fim. A pausa para a partida, por isso um fim ouvido nela foi jogado antes dela. Sem este par, o fim, que só se publica uma vez, perdia-se no laço da pausa, e o «Continuar» voltava a uma partida acabada.

**A ordem num alt-tab com teclas premidas (#48):** o SDL larga cada tecla premida e só depois avisa da perda de foco, e os dois chegam no mesmo frame. O `KEYUP` do Espaço põe um lançamento na fila do teclado. A perda de foco tira o jogo do ecrã da partida (para a pausa, contra a IA, ou para o menu da sala, em rede), e o `exit` desse ecrã chama o `let_go`, que esvazia a fila. Os ticks correm no `update`, depois dos eventos do frame, por isso nenhum chega a ler o lançamento: a bola não sai. Medido com o [`measure_focus_keys`](codigo/tools/measure_focus_keys.md), no Windows 11 com o SDL 2.32, em seis perdas de foco, com teclas simuladas. Se o `KEYUP` chegasse um frame antes, o `update` desse frame podia correr um tick e lançar (ADR 0010). Os testes da app jogam os dois casos com a Pinta ([`test_app.md`](codigo/tests/test_app.md)).

### Porquê assim, e o que ficou de fora

- **Um handler, uma linha.** A decisão de para onde ir fica na tabela δ, onde já estão as outras. O handler não pergunta em que ecrã está.
- **A regra da pausa é defesa, não caminho normal.** É a mesma ideia do par (`ROOM_MENU`, `MATCH_ENDED`) da sala, onde a partida continua por baixo do menu. Um evento que só se publica uma vez tem de ter destino em todos os estados onde pode chegar.
- **Ficou de fora** republicar o fim em cada frame até alguém o ouvir: voltava a misturar estado e evento, que a p.4 separa.

### Perguntas que o júri pode fazer

1. **E se o jogador carregar no Esc no frame em que a partida acaba?** Ver acima: o fim publicado entra na fila antes das teclas do frame seguinte, e é entregue primeiro. O Esc vai então para o ecrã de fim, que ignora as teclas durante meio segundo. Um teste faz isto com a fila verdadeira do pygame (`test_on_pygames_queue_the_end_comes_out_before_the_next_frames_keys`). O teste prova que a fila sai pela ordem em que os eventos entraram e que o `deliver_events` respeita essa ordem; o Esc entra na fila depois do fim porque o teste o põe lá depois. Que o pygame só lê as teclas do sistema quando o loop pede a lista não se testa sem um teclado a sério, e é por isso que a pausa tem a regra do fim (pergunta 3).
2. **O handler sabe se está contra a IA ou em rede?** Não. Dispara o mesmo símbolo, e a tabela decide.
3. **E se o fim chegar com a pausa aberta?** Leva ao ecrã de fim, pelo par (`PAUSED`, `MATCH_ENDED`). Um teste abre a pausa entre o tick que acaba a partida e o frame que ouve o fim (`test_an_end_heard_after_the_focus_went_still_shows_and_not_the_pause`).

## Eventos próprios no pygame (pp.16–20)

### O conceito

A p.16 diz como: reservar um tipo com `pygame.event.custom_type()` no arranque, construir um `Event` com os campos, metê-lo na fila com `post`, e comparar o `event.type` com a variável guardada. As pp.17–20 mostram o código, com `ENEMY_DESTROYED` e um `HIT` que soma pontos.

### Onde está no nosso código

**Problema:** os nossos eventos não podem ter o número de um evento do pygame nem o de outro dos nossos; o pygame reserva um tipo para cada, uma vez, no arranque.

```python
GOAL_SCORED: int = pygame.event.custom_type()  # fields: seat, score, tick
MATCH_OVER: int = pygame.event.custom_type()  # fields: outcome, score, tick
```

Os dois reservam-se quando o módulo `events.py` é importado. O `publish` faz o `post`; o `dispatch` compara o tipo, procurando-o no dicionário de handlers. Verificado a 27 nov: a fila real do pygame entrega os campos intactos, o próprio objeto `Outcome` incluído.

### Porquê assim, e o que ficou de fora

- **O `post` entra por parâmetro** no `GameEvents`. Por omissão é o do pygame; os testes passam o `append` de uma lista, para correrem sem janela.
- **A diferença para o slide:** no slide, o `for` do loop tem um `elif` por tipo de evento. Aqui, o `for` só pergunta ao `dispatch` se o evento é de jogo, e os handlers estão inscritos à parte (o Observer da P4, [`p04_padroes.md`](p04_padroes.md#observer-pp1214)). Um handler novo não mexe no loop.

## Depurar, handlers lentos e rajadas (pp.21–23)

### O conceito

A p.21 manda registar a causa (frame, tipo, entidade, dados) e verificar a cadeia: falta a publicação, o tipo está errado, falta quem ouça, o estado está errado, a entrega duplicou? A p.22 lembra que um frame a 60 FPS tem 16,7 ms, e que um handler de 50 ms já passa disso. A p.23 fala de rajadas: eventos que chegam mais depressa do que se tratam.

### Onde está no nosso código

- **Erros que falham alto:** publicar ou inscrever um tipo que não é nosso dá `ValueError`, em vez de o evento se perder (o «tipo errado» da p.21). Inscrever duas vezes também dá erro (a «entrega duplicada»).
- **Handlers baratos:** o `goal` do HUD demora cerca de 40 µs, uma vez por golo, e o handler do fim é uma transição do DFA ([`hud.md`](codigo/party/core/hud.md#números)).
- **Sem rajadas:** um frame publica no máximo um golo por lugar e um fim, porque o produtor só olha uma vez por frame.

## Vantagens, custos, a vida de um listener e a cadeia (pp.24–26)

### O conceito

A p.24: uma reação nova entra sem mexer em quem publica, mas a ordem e o caminho ficam menos à vista; usam-se eventos nas fronteiras que importam, e chamadas diretas nas contas locais. A p.25 descreve um bug comum: abrir um menu duas vezes inscreve a mesma função duas vezes. A regra: quem se inscreve é quem sai; inscreve-se ao ativar, sai ao desativar, e testa-se a entrada repetida. A p.26: um handler que publica logo outro evento pode ver estado a meio; primeiro fecha-se o estado, e os avisos seguintes vão em fila.

Um exemplo pequeno, fora do nosso código, da vida de um listener:

**Problema:** um menu que se inscreve sempre que abre, e nunca sai, ouve cada evento duas vezes na segunda visita; inscreve-se ao ativar e sai ao desativar.

```python
from collections.abc import Callable

Handler = Callable[[str], None]


class Menu:
    """Subscribes on activation and unsubscribes on deactivation (P7 p.25)."""

    def __init__(self, handlers: list[Handler]) -> None:
        self.handlers = handlers
        self.heard: list[str] = []

    def on_goal(self, event: str) -> None:
        self.heard.append(event)

    def enter(self) -> None:
        if self.on_goal in self.handlers:
            raise ValueError("already subscribed")  # the common bug of p.25, caught
        self.handlers.append(self.on_goal)

    def exit(self) -> None:
        self.handlers.remove(self.on_goal)


handlers: list[Handler] = []
menu = Menu(handlers)
for _ in range(2):  # open the menu twice: test repeated entry
    menu.enter()
    for handler in tuple(handlers):
        handler("goal")
    menu.exit()
assert menu.heard == ["goal", "goal"]  # once per visit, never twice in one
```

### Onde está no nosso código

Os ecrãs da partida, em `party/screens.py` ([explicação](codigo/party/screens.md)), inscrevem o HUD no `enter` e tiram-no no `exit`, que o fluxo chama sempre que entra ou sai de um estado (P5 p.22):

**Problema:** o HUD só deve ouvir golos com a partida à vista; os ecrãs da partida inscrevem-no no `enter` e tiram-no no `exit`.

```python
    def enter(self) -> None:
        self._loop().resume()  # a new match was never paused, and resume leaves it as it is
        self._keyboard.hold_pressed(self._is_down)
        self._events.subscribe(GOAL_SCORED, self._hud.goal)

    def exit(self) -> None:
        self._loop().pause()
        self._keyboard.let_go()
        self._events.unsubscribe(GOAL_SCORED, self._hud.goal)
```

Inscrever duas vezes e tirar sem ter inscrito dão erro, e os testes entram e saem da partida várias vezes (`test_the_hud_hears_the_goals_only_while_the_match_is_on_screen`). O handler do fim muda o fluxo de ecrã, e o ecrã que sai tira o HUD da lista do golo; a entrega que está a correr é a do fim, que é outra lista, por isso nada se mexe debaixo do ciclo. O `dispatch` anda na mesma sobre uma cópia da lista: é uma defesa, para o dia em que um handler tire outro da lista que está a ser percorrida.

### Porquê assim, e o que ficou de fora

- **Do `enter` ao `exit`:** o HUD só ouve enquanto a partida está no ecrã. Contra a IA, a pausa para a partida, por isso não há golos fora do ecrã. Em rede, a partida continua por baixo do menu da sala, e um golo nesse momento não pulsa; o marcador muda na mesma (ADR 0033).
- **Ficou de fora** inscrever o HUD uma vez, para o jogo todo: não haveria entrada repetida a testar, mas o HUD pulsaria por baixo dos menus, e sem dono claro para o tirar.

### O que dizer na defesa

- "Quem se inscreve é quem sai, como na p.25: o ecrã da partida inscreve o HUD no `enter` e tira-o no `exit`. Inscrever duas vezes dá erro, e os testes entram e saem várias vezes."

### Perguntas que o júri pode fazer

1. **Como evitam o bug do menu aberto duas vezes?** O `subscribe` recusa um handler que já está na lista, e o `unsubscribe` recusa um que não está. Um ecrã que entrasse duas vezes sem sair rebentava num teste.
2. **Um handler pode tirar outro da lista enquanto os eventos estão a ser entregues?** Pode: o `dispatch` anda sobre uma cópia. O que saiu ainda ouve esse evento, e já não ouve o seguinte. No jogo de hoje, nenhum o faz na lista que está a ser percorrida; a cópia é uma defesa.

## Workers e rede (p.27)

### O conceito

O resultado de uma tarefa de fundo (ou de uma mensagem da rede) aplica-se numa fase definida do loop, depois de confirmar que ainda interessa. Na rede, decide-se a serialização, quem manda, e o que fazer com mensagens duplicadas ou velhas.

### Onde está no nosso código

A camada de rede já seguia isto antes da #15 ([`p08_rede.md`](p08_rede.md)): as mensagens da ligação TCP esperam numa fila e o loop tira-as uma vez por frame; quem manda é o anfitrião (ADR 0026); os datagramas de outra partida deitam-se fora pelo número da partida (ADR 0029). A #15 junta-lhe uma coisa: o `MatchEvents` não depende de nenhum datagrama em particular, porque tira os factos do marcador, que todos os estados levam.

## Testar handlers e o frame inteiro (p.28)

### O conceito

A p.28 pede um teste focado de cada handler (com marcador 0, tratar `EnemyDestroyed(points=100)` dá 100) e um traço de integração que verifique a publicação, a fase de entrega e a reação num frame completo.

### Onde está no nosso código

- **Focados:** os testes do `MatchEvents` e do `GameEvents` ([`test_events.md`](codigo/tests/test_events.md)) e os do pulso do HUD ([`test_hud.md`](codigo/tests/test_hud.md)).
- **O frame inteiro:** nos testes da `app.py`, cada frame passa primeiro pelo mesmo `deliver_events` que o `run` chama, com os eventos que o frame anterior publicou, e só depois corre o ecrã. Um dos testes usa a fila verdadeira do pygame, sem janela: publica o fim, carrega no Esc, e confirma que o fim sai primeiro ([`test_app.md`](codigo/tests/test_app.md)). O fim de uma partida contra a IA leva dois frames a mudar o ecrã: o tick que a acaba e o frame que ouve o fim.

## Tópicos da P7 que não usamos

- **Dar o trabalho lento a um worker** (p.22): nenhum handler nosso é lento.
- **Juntar eventos repetidos** (p.23, como as posições do rato): não temos rajadas.
- **Replay de eventos** (p.28): o modo de debug mostra os estados, mas não volta a jogar os eventos.
