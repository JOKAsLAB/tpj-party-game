# Paragem 3: um tick, da tecla ao ecrã

**Em resumo:** esta paragem segue uma tecla, o D no hóquei, desde que se carrega nela até o taco aparecer mais à direita no ecrã. Pelo caminho passa por todas as peças do motor: o ciclo principal, o teclado, os comandos, o passo fixo, as regras, a fotografia do estado e o desenho. É o fio que liga as outras paragens, por isso nunca se corta.

## O caminho, num desenho

```text
 carrega-se no D
   │  o pygame põe a tecla na sua fila de eventos
   ▼
 ciclo principal ............ party/app.py, run, linha 296
   │  tira os eventos da fila e entrega a tecla ao ecrã aberto
   ▼
 ecrã do jogo ............... party/screens/match.py, PlayingScreen.key_down, linha 123
   │  não é o Esc, por isso vai para o teclado
   ▼
 teclado .................... party/core/keyboard.py, press, linha 73
   │  marca o D como premido
   ▼
 passo fixo ................. party/core/loop.py, FixedStep.advance, linha 47
   │  o tempo real deste frame vale quantos ticks? 0, 1 ou mais
   ▼
 um tick .................... party/core/loop.py, GameLoop._run_tick, linha 144
   │  pede comandos a cada controlador (teclado e IA)
   ▼
 comando .................... party/core/commands.py, Move, linha 75
   │  Move(x=1, y=0) escreve na intenção do jogador: «quero ir para a direita»
   ▼
 regras ..................... party/minigames/hockey/simulation.py, _play, linha 250
   │  o taco ganha velocidade, a física move tudo, verifica-se o golo
   ▼
 fotografia ................. HockeyState: o estado do tick, que nunca muda
   │
   ├──► desenho ............. party/screens/match.py, PlayingScreen.draw, linha 143
   ├──► eventos e som ....... o golo e o fim, comparando com o estado anterior
   ├──► IA .................. lê o estado e decide o próximo comando
   └──► rede ................ em rede, o estado segue para o outro PC
```

**Dizer**, com o desenho em mente: «Vou seguir uma tecla. Carrego no D: o pygame põe a tecla numa fila. O ciclo principal tira-a da fila e entrega-a ao ecrã que está aberto, que é o do jogo. O ecrã passa-a ao teclado, que a marca como premida. Depois o ciclo vê quanto tempo real passou e corre os ticks que esse tempo vale. Em cada tick, o teclado transforma as teclas premidas num comando, "andar para a direita", e o comando escreve na intenção do jogador. O hóquei lê a intenção, dá velocidade ao taco, corre a física e tira uma fotografia do estado. O desenho lê essa fotografia e mostra o taco no sítio novo. A IA lê a mesma fotografia para decidir o que fazer, e em rede é essa fotografia que vai para o outro PC.»

As secções seguintes são as paragens desse caminho, cada uma com o ficheiro a abrir.

## 1. O ciclo principal

**Abrir:** `party/app.py`, linhas 296 a 305.

```python
while not flow.finished:
    deliver_events(pygame.event.get(), events, flow, renderer)  # never waits: the game moves without input
    now = time.perf_counter_ns()
    update_screen(flow, now - last)  # the match advances only on its own screen
    last = now
    flow.screen.draw(window)
    pygame.display.flip()  # Double Buffer (P4 p.23): the finished frame goes on screen at once
    clock.tick(frame_cap)
    if max_ns is not None and now - started >= max_ns:
        break
```

**Dizer:** «Este é o ciclo principal, o Game Loop da P4. Cada volta é um frame e tem quatro passos: tirar os eventos da fila (teclas, fechar a janela), dizer ao ecrã aberto quanto tempo passou, desenhar e mostrar. O `pygame.event.get()` nunca espera: se ninguém carregar em nada, o jogo continua a andar. O `flip` mostra a imagem acabada de uma vez, que é o Double Buffer: nunca se vê uma imagem a meio. O `clock.tick` limita os frames a 120 por segundo sem vsync; com vsync, acompanha o monitor.»

**Perceber:**

- `while not flow.finished` repete até o jogador sair.
- `time.perf_counter_ns()` dá a hora em nanossegundos (milésimos de milionésimo de segundo). `now - last` é quanto tempo durou o frame anterior.
- Desenha-se numa imagem escondida e, no fim, o `flip` troca-a pela que está no ecrã. Assim nunca se vê metade de um desenho. É o **Double Buffer** (P4 p.23).
- O limite de frames é `MAX_FPS = 120` (`app.py`, linha 60). Com vsync, o ecrã desenha ao ritmo do monitor (ADR 0059).

## 2. A tecla chega ao teclado

**Abrir:** `party/screens/match.py`, linha 123, e `party/core/keyboard.py`, linha 73.

```python
def key_down(self, key: int) -> FlowEvent | None:
    if key == BACK_KEY:
        interface_sound(Sound.MENU_BACK)
        return FlowEvent.BACK
    self._keyboard.press(key)
    return None
```

**Dizer:** «Cada ecrã decide o que uma tecla quer dizer nele. No ecrã do jogo, o Esc quer dizer "voltar", que aqui é a pausa; qualquer outra tecla vai para o teclado. No teclado, o `press` só marca a tecla como premida, ou, se for o Espaço ou o U, põe o pedido numa fila. Nada mexe ainda: o teclado espera pelo próximo tick. Que teclas vão para a fila decide-se no `press`, pelas teclas de carregar e de desfazer da `KeyBindings`: para trocar a tecla, muda-se lá, como na paragem 1; para uma tecla nova pedir um comando, junta-se um `if` no `press`.»

**Perceber:** as teclas chegam a qualquer altura, entre ticks. Se cada tecla mexesse logo no jogo, o resultado dependia de quando calhou carregar. Por isso o teclado guarda o que aconteceu e só o entrega no tick seguinte, pela ordem em que chegou: é a **Event Queue** (P4 pp.34–35). Um toque no Espaço mais curto do que um frame dá na mesma um «começar a carregar» e um «largar», pela ordem certa.

<a id="p3-passo-fixo"></a>
## 3. O passo fixo

**Abrir:** `party/core/loop.py`, linhas 10 a 13 e 47 a 55.

```python
TICK_RATE: int = 60  # simulation ticks per second (design.md)
TICK_NS: int = NANOSECONDS_PER_SECOND // TICK_RATE
MAX_FRAME_NS: int = 250_000_000  # a longer frame (alt-tab, dragging the window) counts as this
```

```python
def advance(self, frame_ns: int) -> int:
    """Add one frame of real time; returns how many ticks to run now."""
    if frame_ns < 0:
        raise ValueError(f"frame_ns must not be negative, got {frame_ns}")
    if self._paused:
        return 0
    self._accumulator_ns += min(frame_ns, self._max_frame_ns)
    ticks, self._accumulator_ns = divmod(self._accumulator_ns, self._tick_ns)
    return ticks
```

**Dizer:** «As regras avançam sempre em passos do mesmo tamanho, um sexagésimo de segundo, seja qual for a velocidade do PC. O tempo real de cada frame vai para um acumulador; saem dele os ticks inteiros que cabem lá, e o resto fica para o frame seguinte. Num PC rápido, com frames curtos, há frames sem tick nenhum; num lento, um frame pode dar dois ou três. Para mudar quantos ticks há por segundo, muda-se o `TICK_RATE`, na linha 11, e tudo o que é medido em ticks acompanha. Está assim porque a física com passos sempre iguais dá sempre o mesmo resultado, em qualquer PC, e isso é preciso para a rede e para os testes.»

**Perceber:**

- Um exemplo com números. Um tick dura 16,7 ms (1000 ms a dividir por 60). O ecrã desenha a 120 por segundo, por isso cada frame dura 8,3 ms.
  - Frame 1: o acumulador fica com 8,3 ms. Não chega a um tick: zero ticks.
  - Frame 2: fica com 16,7 ms. Sai um tick e o acumulador volta a 0.
  - Resultado: um tick a cada dois frames. Num PC lento, com frames de 40 ms, saem dois ticks por frame e sobram 6,7 ms.
- `divmod(a, b)` dá duas coisas de uma vez: quantas vezes `b` cabe em `a` e o que sobra.
- O tempo conta-se em **nanossegundos inteiros**: somar números com vírgula, milhares de vezes, vai acumulando pequenos erros, e somar inteiros não ([bases.md, Tempo em nanossegundos](../../bases.md#tempo-em-nanossegundos)).
- `MAX_FRAME_NS` (250 ms) é um travão. Se o PC congelar 2 s, o jogo não tenta correr 120 ticks de uma vez para recuperar, o que o atrasava ainda mais. Conta só 250 ms, uns 15 ticks.
- O passo fixo com acumulador não vem dos slides; diz-se isso se o docente perguntar.

<a id="p3-um-tick"></a>
## 4. Um tick

**Abrir:** `party/core/loop.py`, linhas 144 a 155.

```python
def _run_tick(self) -> None:
    tick = self._current.tick + 1
    for controller, intent in zip(self._controllers, self._intents):
        for command in controller.poll(tick, self._current):
            command.execute(intent)
    state = self._simulation.update(tick, self._intents, self._step.dt)
    if state.tick != tick:
        raise RuntimeError(f"simulation returned tick {state.tick} for tick {tick}")
    self._previous, self._current = self._current, state
    self._frame_states.append(state)
    for intent in self._intents:
        intent.clear_edges()
```

**Dizer:** «Isto é um tick inteiro, em doze linhas. Para cada jogador há um controlador e uma intenção. Pede-se ao controlador os comandos deste tick, e cada comando escreve na intenção. Depois a simulação do minijogo avança um tick com as intenções e devolve o estado novo. O estado anterior passa a `previous` e o novo a `current`: o desenho vai usar os dois. Para mudar quem joga, muda-se a lista de controladores que o `matches.py` dá ao `GameLoop` (linha 43, no hóquei); este código fica igual. O ciclo não sabe se o controlador é o teclado, a IA ou a rede, nem se o minijogo é o hóquei ou a Pinta. Só sabe que um dá comandos e o outro tem um `update`. É por isso que os três minijogos e os três tipos de jogador usam este mesmo ciclo.»

**Perceber:**

- `zip(a, b)` anda nas duas listas ao mesmo tempo: o primeiro controlador com a primeira intenção, o segundo com a segunda.
- O `poll` recebe o estado atual porque a IA precisa de ver o jogo para decidir. O teclado ignora-o.
- `self._previous, self._current = self._current, state` troca as duas referências de uma vez. Não se copia nada: é só apontar para outro objeto. Os dois últimos estados são o **Double Buffer** do ciclo (P4 p.23).
- O `clear_edges` apaga o que só vale um tick, como o «largou o Espaço»: o minijogo já o leu e não o pode ler outra vez no tick seguinte.
- O ciclo chamar `update` sem saber o que o minijogo faz é o **Update Method** (P4 pp.25–26). O conjunto, ler o input, atualizar e desenhar em cada volta, é o **Game Loop** (P4 p.24).

## 5. Do comando à intenção

**Abrir:** `party/core/keyboard.py`, linhas 115 a 134, e `party/core/commands.py`, linhas 74 a 90.

```python
@dataclass(frozen=True, slots=True)
class Move(Command):
    """Move direction; each axis in [-1, 1]. The minigame decides the speed."""

    x: float
    y: float

    TYPE_ID = 1
    PAYLOAD = struct.Struct("!ff")

    def _validate(self) -> None:
        _check_axis("x", self.x)
        _check_axis("y", self.y)

    def execute(self, intent: PlayerIntent) -> None:
        intent.move_x = self.x
        intent.move_y = self.y
```

**Dizer:** «No tick, o teclado vê que o D está premido e cria um comando `Move` com x igual a 1 e y igual a 0: "para a direita, nada na vertical". O comando é um objeto com um `execute`, que escreve na intenção do jogador. É o padrão **Command** da P4: o pedido do jogador é um objeto, igual venha de onde vier. A IA cria os mesmos `Move`, e em rede os comandos do outro PC chegam em bytes e voltam a ser `Move`; o `pack` e o `TYPE_ID` são o formato desses bytes. O comando só diz a direção. A velocidade é do minijogo: no hóquei é o `PADDLE_SPEED`.»

**Perceber:**

- A **intenção** (`PlayerIntent`, `commands.py`, linha 17) guarda o que o jogador quer agora: a direção, a rotação, se está a carregar. O teclado só manda um `Move` novo quando a direção muda; enquanto o D estiver premido, a intenção continua «para a direita».
- `_validate` recusa um eixo fora de −1 a 1, por isso um comando estragado que chegue pela rede nunca entra no jogo.
- `frozen=True`: depois de criado, o comando não muda.

## 6. As regras do hóquei

**Abrir:** `party/core/minigame.py`, linhas 48 a 56; depois `party/minigames/hockey/simulation.py`, linhas 250 a 269 e 175 a 181.

```python
def update(self, tick: int, intents: Sequence[PlayerIntent], dt: float) -> S:
    if len(intents) != PLAYERS:
        raise ValueError(f"a minigame takes {PLAYERS} intents, got {len(intents)}")
    self._events = self._no_events
    if self._outcome is Outcome.PLAYING:
        self._play(intents, dt)
    return self._snapshot(tick, self._events)
```

```python
def update(self, intent: PlayerIntent, dt: float) -> None:
    body = self.body
    stick = math.hypot(intent.move_x, intent.move_y)
    top_speed = PADDLE_SPEED * self._speed_scale
    speed = top_speed / stick if stick > 1.0 else top_speed  # a diagonal is no faster
    body.vx = _stop_at_edge(intent.move_x * speed, body.x, self._min_x, self._max_x, dt)
    body.vy = _stop_at_edge(intent.move_y * speed, body.y, self._min_y, self._max_y, dt)
```

**Dizer:** «O `update` é igual para os três minijogos e está na classe base, `Minigame`. Se a partida ainda está a ser jogada, chama o `_play`, que é onde cada minijogo escreve as suas regras, e no fim tira a fotografia. Isto é o **Subclass Sandbox** da P4: a base dá as operações (juntar corpos, correr a física, dar um ponto) e cada minijogo usa-as no seu `_play`. No hóquei, o `_play` dá a cada taco a velocidade da sua intenção, corre a física, mantém os tacos na sua metade, verifica o golo e os power-ups. O taco anda a `PADDLE_SPEED`, 400 unidades por segundo, na linha 31. Para um taco mais rápido, sobe-se esse valor. Na diagonal não anda mais depressa: divide-se pelo comprimento da direção, na linha 179.»

**Perceber:**

- `math.hypot(x, y)` é o comprimento da seta (x, y): na diagonal, (1, 1), dá 1,41. Sem a divisão, o taco andava 41% mais depressa na diagonal.
- `body.vx` e `body.vy` são a velocidade do corpo da física, em cada eixo. Quem o move é a física, no `_step_physics` (paragem 9).
- Uma **unidade** do mundo é um píxel: a pista tem 800 × 600 unidades e a janela 800 × 600 píxeis. O tamanho está escrito num só sítio, `party/core/window.py`, linhas 5 e 6: a `app.py` abre a janela com ele (linha 59), e os três minijogos tiram dali o tamanho do campo.

## 7. A fotografia

**Abrir:** `party/core/state.py`, linhas 63 a 70.

**Dizer:** «No fim do tick, o minijogo tira uma fotografia: um objeto com tudo o que se vê, as posições, o marcador, os eventos do tick. Depois de feita, nunca muda, porque é `frozen`. Quatro partes leem-na: o desenho, os eventos e o som, a IA e a rede. Como ninguém a pode mudar, nenhuma delas vê um mundo a meio de uma atualização. É a ideia do Double Buffer, aplicada ao estado do jogo.»

<a id="p3-imutavel"></a>
**Perceber:** um objeto **imutável** é como uma fotografia impressa: para mostrar outra coisa, tira-se outra fotografia, não se pinta por cima. O estado também sabe passar-se a bytes (`pack`) com um tamanho fixo, que é o que segue pela rede (paragem 8).

## 8. O desenho

**Abrir:** `party/screens/match.py`, linhas 143 a 146, e `party/core/interpolation.py`.

```python
def draw(self, surface: pygame.Surface) -> None:
    loop = self._loop()
    self._renderer.draw(surface, loop.previous, loop.current, loop.alpha)
    self._hud.draw(surface, loop.current)  # over the minigame: the score, and who won at the end
```

```python
def lerp(start: float, end: float, alpha: float) -> float:
    """Linear interpolation: `start` at alpha 0, `end` at alpha 1."""
    return start + (end - start) * alpha
```

**Dizer:** «O desenho recebe os dois últimos estados e um número, o `alpha`, que diz quanto tempo já passou entre eles. Como há mais frames do que ticks, desenha-se o taco entre a posição do tick anterior e a do atual: com `alpha` a meio, a meio caminho. É a interpolação, e é ela que deixa o movimento suave a 120 frames por segundo com só 60 ticks. Por cima, o HUD desenha o marcador. O desenho só lê os estados; nunca os muda.»

**Perceber:** `lerp(100, 110, 0.5)` dá 105, a meio caminho entre 100 e 110. O `alpha` é o resto do acumulador a dividir pelo tamanho de um tick (`loop.py`, linha 41): se sobraram 8,3 ms de um tick de 16,7 ms, o `alpha` é 0,5.

## 9. Quem mais lê a fotografia

**Abrir:** `party/screens/match.py`, linhas 133 a 141.

**Dizer:** «Depois dos ticks de cada frame, o ecrã do jogo compara o estado novo com o anterior. Se o marcador subiu, houve golo, e o golo vai para a fila de eventos do pygame; no frame seguinte, quem se inscreveu ouve-o: o HUD faz o número pulsar e o som toca. É o **Observer** com uma **Event Queue**, da P4, e os eventos da P7. A IA é um controlador como o teclado: no `poll`, lê o estado e devolve comandos (`party/minigames/hockey/ai.py`, linha 204). Em rede, o anfitrião manda o estado ao convidado, que o desenha sem correr as regras. Para outra coisa reagir ao golo, inscreve-se uma função com `events.subscribe(GOAL_SCORED, função)`, como o som faz no `app.py`, linha 172. O ecrã do jogo não muda, porque quem publica o golo não conhece quem o ouve.»

**Perceber:**

- Quem quer ouvir **inscreve-se** com o `subscribe` (`party/core/events.py`, linha 39): dá o tipo de evento e uma função. Quando o evento sai da fila, o `GameEvents` chama cada função inscrita. Quem publica o golo não sabe quantas há, nem quais. É o **Observer** (P4 pp.12–14).
- O golo não se trata na hora: vai para a fila de eventos do pygame e só é entregue no frame seguinte. A fila é a **Event Queue** (P4 pp.34–35).
- Inscrever a mesma função duas vezes dá erro, de propósito: senão, a reação corria duas vezes, e o som do golo tocava a dobrar (P7 Expanded p.25).

## Experimenta

1. **Um taco mais rápido.** Em `party/minigames/hockey/simulation.py`, linha 31: `PADDLE_SPEED: float = 600.0`. O teu taco e o da IA andam 50% mais depressa, porque os dois usam a mesma regra.
2. **Desenhar a 60 frames por segundo.** Em `party/app.py`, linha 60: `MAX_FPS: int = 60`. Sem vsync, o jogo desenha menos vezes; as regras continuam a 60 ticks, por isso a partida dura o mesmo. Com vsync ligado, esta linha não conta, porque quem manda é o monitor.
3. **30 ticks por segundo.** Em `party/core/loop.py`, linha 11: `TICK_RATE: int = 30`. O jogo corre, e o tempo da Pinta continua a ser 60 segundos, porque se conta em `MATCH_SECONDS * TICK_RATE` ticks. Mas cerca de vinte testes deixam de passar, entre eles os que confirmam que a IA do hóquei marca golos: a física e a IA foram afinadas a 60 ticks por segundo, e com passos duas vezes maiores o disco anda o dobro em cada tick. Com 120, falham uns 25, pela mesma razão. É a prova de que mudar o `TICK_RATE` não é uma mudança de afinação: muda a precisão da simulação.

## Perguntas

<a id="p3-tecla"></a>
**★ 1. O que acontece desde que carrego numa tecla até o taco mexer?**

<details><summary>Resposta</summary>

O pygame põe a tecla na sua fila. O ciclo principal (`app.py`, linha 296) tira-a e entrega-a ao ecrã do jogo, que a passa ao teclado (`keyboard.py`, `press`). O teclado marca-a como premida. No mesmo frame, o passo fixo calcula quantos ticks correr. Em cada tick, o ciclo pede comandos ao teclado: sai um `Move(1, 0)`, que escreve na intenção do jogador. O hóquei lê a intenção no `_play`, dá velocidade ao taco e corre a física. Sai a fotografia do tick, e o desenho mostra o taco entre a posição anterior e a nova.

</details>

<a id="p3-passo-fixo-pergunta"></a>
**★ 2. O que é o passo fixo, e porque é que o jogo não avança simplesmente um bocado por frame?**

<details><summary>Resposta</summary>

As regras avançam sempre em ticks de 1/60 s, seja qual for o número de frames por segundo. O tempo real vai para um acumulador e saem os ticks inteiros que cabem (`loop.py`, `advance`, linha 47). Com um passo que varia, a física dava resultados diferentes em PCs diferentes: um disco rápido podia atravessar uma parede num frame lento. Com o passo fixo, o mesmo input dá sempre o mesmo resultado, que é o que a rede e os testes precisam.

</details>

<a id="p3-tick-rate"></a>
**★ 3. Como ponho o jogo mais rápido ou mais lento?**

<details><summary>Resposta</summary>

Depende do que se quer dizer com isso. Para os objetos andarem mais depressa, sobem-se as velocidades: o taco é `PADDLE_SPEED`, na linha 31 de `hockey/simulation.py`. O `TICK_RATE` (`loop.py`, linha 11) não muda a velocidade do jogo, porque as regras correm sempre em tempo real; muda quantas vezes por segundo se calcula. Se se mudar, a física e a IA, que foram afinadas a 60, comportam-se de outra maneira, e uns vinte testes falham.

</details>

<a id="p3-imutavel-pergunta"></a>
**★ 4. Porque é que o estado não muda depois de feito?**

<details><summary>Resposta</summary>

Porque quatro partes o leem ao mesmo tempo: o desenho, os eventos e o som, a IA e a rede. Se pudesse mudar, uma delas podia ver um mundo a meio de uma atualização, com o disco já mexido e o marcador ainda não. Assim, cada tick faz um estado novo e o anterior fica como estava. É a ideia do Double Buffer (P4 p.23). Também deixa comparar o estado novo com o anterior para descobrir os golos.

</details>

**5. Qual é a diferença entre um tick e um frame?**

<details><summary>Resposta</summary>

Um tick é um passo das regras, sempre de 1/60 s. Um frame é uma imagem no ecrã, até 120 por segundo sem vsync, ou ao ritmo do monitor com ele. Num PC rápido há mais frames do que ticks, e o desenho preenche o meio com interpolação. Num lento, um frame pode correr dois ou três ticks.

</details>

**6. O que é o `alpha`, e para que serve a interpolação?**

<details><summary>Resposta</summary>

O `alpha` diz onde está o tempo real entre o último tick e o próximo, de 0 a 1 (`loop.py`, linha 41). O renderer desenha cada objeto entre a posição do estado anterior e a do atual, com `lerp` (`interpolation.py`). Sem isto, a 120 frames por segundo, o taco ficava parado dois frames seguidos e depois saltava, e o movimento parecia aos soluços. O preço: o desenho mostra o jogo até um tick atrás, cerca de 17 ms, porque só desenha entre dois estados que já existem.

</details>

**7. Porque é que o tempo se conta em nanossegundos inteiros?**

<details><summary>Resposta</summary>

Porque os números com vírgula têm pequenos erros de arredondamento, e somá-los a cada frame, durante uma partida inteira, faz o erro crescer. Com inteiros, a soma é sempre exata.

</details>

**8. O que acontece se o PC congelar dois segundos a meio de uma partida?**

<details><summary>Resposta</summary>

O frame que vem a seguir conta como 250 ms, no máximo (`MAX_FRAME_NS`, `loop.py`, linha 13). O jogo corre uns 15 ticks para recuperar, não 120. Correr 120 ticks de uma vez fazia esse frame ainda mais lento, e o atraso podia não parar de crescer. O resto do tempo perde-se: o jogo fica uns instantes atrás do relógio, mas não encrava.

</details>

**9. Onde está o Game Loop no código? E o Update Method?**

<details><summary>Resposta</summary>

O Game Loop (P4 p.24) é a classe `GameLoop` em `party/core/loop.py` (linha 82), com o ciclo de cada frame em `app.py` (linha 296): ler o input, atualizar, desenhar. O Update Method (P4 pp.25–26) é o `update` que cada minijogo tem: o ciclo chama `simulation.update(...)` sem saber se é o hóquei, a Pinta ou a petanca.

</details>

**10. Onde está o Double Buffer?**

<details><summary>Resposta</summary>

Em dois sítios. No ecrã: desenha-se numa imagem escondida e o `pygame.display.flip()` mostra-a de uma vez (`app.py`, linha 302). No estado: o ciclo guarda o `previous` e o `current`, os dois acabados e imutáveis, e troca-os com uma atribuição quando sai um estado novo (`loop.py`, linha 152).

</details>

**11. Onde está a velocidade do taco, e como a mudo?**

<details><summary>Resposta</summary>

`PADDLE_SPEED`, em `party/minigames/hockey/simulation.py`, linha 31: 400 unidades por segundo. Uma unidade é um píxel. Muda-se o valor e o teu taco e o da IA mudam juntos, porque usam a mesma regra (`Paddle.update`, linha 175).

</details>

**12. Porque é que o taco não anda mais depressa na diagonal?**

<details><summary>Resposta</summary>

Na diagonal, a direção é (1, 1), com comprimento de 1,41. Na linha 179 de `hockey/simulation.py`, se o comprimento passar de 1, a velocidade divide-se por ele, e a velocidade total fica igual à de andar a direito.

</details>

**13. Porque é que o teclado guarda as teclas numa fila, em vez de mexer logo no jogo?**

<details><summary>Resposta</summary>

Porque as teclas chegam a qualquer altura, entre ticks, e as regras só correm nos ticks. A fila guarda o que aconteceu pela ordem certa e entrega-o no tick seguinte. É a Event Queue (P4 pp.34–35). Um toque no Espaço mais curto do que um frame dá na mesma «começar a carregar» e «largar», pela ordem certa, e dispara.

</details>

**14. Porque é que o comando escreve numa intenção, em vez de mexer no taco?**

<details><summary>Resposta</summary>

Porque o comando não conhece o minijogo. Um `Move` serve para o taco do hóquei e para o jogador da Pinta, e a velocidade é decidida por cada minijogo. A intenção é o ponto de encontro: os comandos escrevem nela e o minijogo lê-a uma vez por tick. Assim, o teclado, a IA e a rede só precisam de saber fazer comandos.

</details>

**15. Como é que a IA entra neste caminho?**

<details><summary>Resposta</summary>

Exatamente pelo mesmo sítio que o teclado. A IA é um controlador: o ciclo chama o seu `poll` em cada tick, com o estado atual, e ela devolve comandos `Move` (`hockey/ai.py`, linha 204). O minijogo não sabe se do outro lado está a IA, o teclado ou a rede.

</details>

**16. O ciclo principal fica à espera que o jogador carregue numa tecla?**

<details><summary>Resposta</summary>

Não. O `pygame.event.get()` devolve o que estiver na fila, mesmo que não haja nada, e segue. É por isso que o disco continua a andar sem ninguém tocar no teclado. Quem o trava é o desenho: sem vsync, o `clock.tick` não deixa passar de 120 frames por segundo; com vsync, o `flip` espera pelo monitor (`app.py`, linhas 60 a 83).

</details>

**17. O que é o `clear_edges`?**

<details><summary>Resposta</summary>

Alguns pedidos valem só um tick, como «larguei o Espaço» ou «desfaz». Depois de o minijogo os ler, o `clear_edges` (`commands.py`, linha 38) apaga-os, para não serem lidos outra vez no tick seguinte e dispararem duas vezes.

</details>

**18. Porque é que o hóquei não lê o teclado diretamente?**

<details><summary>Resposta</summary>

Porque então só funcionava com o teclado. Com os comandos, as regras do hóquei são as mesmas contra a IA, em rede e nos testes, onde não há teclado nenhum. O hóquei nem importa o pygame.

</details>

**19. O que é o `Controller`, e porque dizem que é uma abstração?**

<details><summary>Resposta</summary>

Abstrair é ficar só com o que coisas diferentes têm em comum (P3 p.11). O teclado, as IAs e a rede só têm em comum dar os comandos de um tick. O `Controller` (`party/core/controller.py`, linha 9) é isso: um contrato com um só método, `poll`, que devolve a lista de comandos. É um `Protocol` do Python, que serve qualquer classe com esse método, sem herdar de nada: o `KeyboardController` e a `HockeyAI` não herdam do `Controller`. Por isso a rede entrou mais tarde como mais um controlador, sem mudar o ciclo.

</details>

**20. O que é o encapsulamento, e como se faz em Python, que não tem privado?**

<details><summary>Resposta</summary>

É esconder como um objeto está feito e deixar mexer só pelo que ele oferece (P3 p.10). Os minijogos não mexem no marcador: o hóquei e a petanca pedem um ponto à base com o `_award_point` (`party/core/minigame.py`, linha 94), e a Pinta dá-lhe a área com o `_set_score` (linha 107) e, quando o tempo acaba, pede o fim com o `_end_match` (linha 117). Em todos, é a base que decide quem ganhou. Em Python, o privado é uma convenção: o `_` à frente do nome quer dizer «não mexer de fora», mas não o impede. Os `@property` dão leitura sem escrita. O que garante mesmo é o estado imutável: uma dataclass com `frozen=True` (o `State`, `party/core/state.py`, linhas 63 e 64) dá erro a quem tentar mudar um campo.

</details>

**21. O jogo tem replay de eventos?**

<details><summary>Resposta</summary>

Não. Replay é voltar a jogar uma partida a partir dos eventos gravados. O slide avisa que isso exige o tempo controlado, o acaso controlado e o mesmo estado inicial (P7 Expanded p.28). O passo fixo dá o tempo controlado, e a arena da Pinta sai de uma semente. Mas o jogo não grava os eventos nem os volta a jogar: o F3 mostra o estado de agora, não repete o passado.

</details>
