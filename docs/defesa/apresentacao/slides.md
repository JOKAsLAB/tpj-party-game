# Deck dos padrões: o que tem cada slide

**Em resumo:** um deck para quem nunca ouviu falar de padrões de programação. Primeiro mostra como o projeto está arrumado, pasta a pasta, e o caminho de uma tecla pelos ficheiros. Depois ensina os 15 padrões, cada um em dois slides: o problema e a ideia, com um diagrama animado; e onde está no nosso código, linha a linha, com o jogo a mexer. O que se diz em cada slide está no [`guiao.md`](guiao.md), ao lado.

A explicação completa de cada padrão está no [`p04_padroes.md`](../p04_padroes.md). Este ficheiro só diz o que vai no slide.

## Antes de tudo

- **Para quem.** Para quem nunca ouviu falar de padrões: tudo se explica do zero, com um exemplo do dia a dia. Serve também para estudar.
- **Só o jogo.** O deck mostra só a pasta `party/`, o código do jogo.
- **Ordem.** O jogo, as pastas e o caminho de uma tecla; depois os padrões, pela ordem em que a tecla passa por eles.
- **Dois slides por padrão.** O primeiro (tipo `problema`) tem o problema, a ideia, um exemplo do dia a dia e um diagrama animado. O segundo (tipo `codigo`) tem o ficheiro, a árvore de `party/` com esse ficheiro aceso, um excerto curto, cada linha explicada e o jogo a mexer. O excerto copia-se do ficheiro: pode saltar linhas, marcadas com `...`, mas não muda nenhuma.
- **Os GIFs.** Os do jogo são gravados do próprio jogo; os diagramas são desenhados por código. Num PDF ficam parados: para os ver a mexer, abre-se o `.pptx` em modo de apresentação.
- **Como se lê este ficheiro.** Cada `##` com o campo **Tipo** é um slide, pela ordem do ficheiro, e o `guiao.md` tem um `##` com o mesmo nome. Os excertos conferem-se com o código antes de cada versão do deck.

## Capa

- **Tipo:** capa
- **Título:** Party game
- **Subtítulo:** Padrões de programação de jogos, explicados no nosso código
- **Rodapé:** Tópicos de Programação para Jogos · 2026/27
- **Autores:** Joaquim Martins · @AntoniovonHafe
- **Visual:** `cover_paint`

## O jogo

- **Tipo:** jogo
- **Título:** «Três minijogos, o mesmo motor»
- **Nota:** Cada um joga-se contra a IA ou em rede, entre dois PCs.

| GIF | Minijogo | Como se joga |
|---|---|---|
| `hockey_powerup` | Hóquei | Tempo real. Ganha quem marca 5 golos. |
| `paint_late` | Pinta a arena | Tempo real. Ganha quem pinta mais chão em 60 s. |
| `petanque_b` | Petanca | Por turnos. Ganha quem chega a 5 pontos. |

## O que é um padrão

- **Tipo:** texto
- **Título:** «Antes de tudo: o que é um padrão?»
- **O que é:** uma forma de arrumar o código que resolve um problema que aparece em muitos jogos. Cada padrão tem um nome, e quem o conhece percebe logo o que o código faz.
- **No dia a dia:** é como uma receita de cozinha: diz os passos que funcionam, e cada prato põe os seus ingredientes. Um padrão também não se instala nem se copia: escreve-se à medida, no código de cada jogo.
- **Como vamos ver cada um:** em dois slides. No primeiro, o problema e a ideia, com um desenho animado. No segundo, onde está no nosso projeto, o código linha a linha e o jogo a mexer.

## As pastas

- **Tipo:** diagrama
- **Título:** «O projeto por dentro: o jogo está todo na pasta `party/`»
- **Diagrama:** `pastas`
- **Legenda:** Cada pasta tem um trabalho. O motor, em `core/`, serve os três minijogos; cada minijogo tem a sua pasta.

## A forma de um minijogo

- **Tipo:** tabela
- **Título:** «Os três minijogos têm a mesma forma»
- **Legenda:** Quem sabe onde está uma coisa no hóquei sabe onde ela está na Pinta e na petanca.

| Ficheiro | O que faz |
|---|---|
| `simulation.py` | As regras: recebe o que cada jogador quer fazer e avança o jogo um passo, a que chamamos tick. |
| `state.py` | A fotografia de um tick: onde está cada coisa. Depois de feita, já não muda. |
| `renderer.py` | O desenho: lê a fotografia e pinta o ecrã. |
| `ai.py` | A IA: joga como se fosse mais um jogador. |
| `.json` | Os tipos de coisas, em dados: obstáculos, power-ups, disparos, pedras. |
| os outros | O que só esse minijogo tem: o bytecode dos power-ups no hóquei, o caminho mais curto da IA na Pinta, a IA que pensa jogadas à frente na petanca. |

## Se eu quiser mudar

- **Tipo:** tabela
- **Título:** «Se eu quiser mudar isto, onde vou?»
- **Legenda:** Os tipos de coisas estão em JSON: muda-se o ficheiro e o código fica igual. Os números têm nome e estão no topo do ficheiro que os usa.

| Quero mudar | Ficheiro | O quê |
|---|---|---|
| o mapa do hóquei | `party/minigames/hockey/obstacles.json` | a lista `"arena"`: o tipo, a posição e o ângulo de cada obstáculo |
| o que faz um power-up | `party/minigames/hockey/powerups.json` | o `"program"` de cada um |
| os disparos da Pinta | `party/minigames/paint/shots.json` | os `"types"`: velocidade, tamanho da bola e do salpico |
| as pedras da petanca | `party/minigames/petanque/stones.json` | a lista `"stones"`: posição e contorno |
| os blocos da Pinta | `party/minigames/paint/arena.py` | `BLOCKS_PER_SIDE: int = 3` |
| a velocidade do taco | `party/minigames/hockey/simulation.py` | `PADDLE_SPEED: float = 400.0` |
| os golos para ganhar | `party/minigames/hockey/simulation.py` | `GOALS_TO_WIN: int = 5` |
| as teclas | `party/core/keyboard.py` | a `KeyBindings`: `up: int = pygame.K_w`, … |
| os ticks por segundo | `party/core/loop.py` | `TICK_RATE: int = 60` |
| um som ou uma imagem | `party/assets/` | troca-se o ficheiro, com o mesmo nome |

## O caminho de uma tecla

- **Tipo:** diagrama
- **Título:** «O caminho de uma tecla, ficheiro a ficheiro»
- **Diagrama:** `caminho_tecla`
- **Legenda:** A amarelo, o padrão que trabalha em cada paragem. São os primeiros que vamos ver.

## Onde vive cada padrão

- **Tipo:** tabela
- **Título:** «Os 15 padrões, e onde vive cada um»
- **Legenda:** 14 estão no código. O Singleton ficou de fora, de propósito.

| Onde | Padrões |
|---|---|
| `core/`, `net/` e `app.py`: o motor | Game Loop, Update Method, Double Buffer, Command, Event Queue, Observer, Service Locator |
| `screens/`: os ecrãs | State |
| `core/minigame.py`: a base dos minijogos | Subclass Sandbox |
| `minigames/hockey/` | Type Object, Bytecode |
| `minigames/paint/` | Component, Flyweight, Prototype |
| `minigames/petanque/` | o desfazer do Command |
| em lado nenhum | Singleton |

## Game Loop: o problema

- **Tipo:** problema
- **Padrão:** Game Loop
- **Título:** «Como é que o jogo anda à mesma velocidade num PC rápido e num lento?»
- **O problema:** um jogo é um ciclo que nunca para: lê as teclas, mexe as coisas, desenha. Um PC rápido dá 144 voltas por segundo, um lento só 30. Se cada volta mexesse o disco um bocadinho, no PC rápido o disco andava quase cinco vezes mais depressa.
- **A ideia:** separar o relógio do jogo do relógio do PC. O jogo avança sempre em passos iguais de 1/60 de segundo, os ticks. Em cada volta, o ciclo junta o tempo real que passou e corre os ticks que cabem nele. O que sobra fica para a volta seguinte.
- **No dia a dia:** um mealheiro. Cada volta mete lá o tempo que passou; por cada 1/60 s inteiro, o jogo dá um passo. O troco fica guardado.
- **Diagrama:** `game_loop`
- **Legenda:** Em cima, um PC rápido; em baixo, um lento. As imagens têm tamanhos diferentes, mas os ticks saem ao mesmo ritmo.

## Game Loop: no código

- **Tipo:** codigo
- **Padrão:** Game Loop
- **Título:** «O ciclo mede o tempo real, e o acumulador transforma-o em ticks»
- **Ficheiro:** `party/app.py` (`run`) e `party/core/loop.py` (`FixedStep.advance`)
- **No jogo:** `hockey_serve`: Hóquei, IA contra IA: 60 ticks por segundo, em qualquer PC.

```python
while not flow.finished:
    deliver_events(pygame.event.get(), events, flow, renderer)
    now = time.perf_counter_ns()
    update_screen(flow, now - last)
    last = now
    flow.screen.draw(window)
    pygame.display.flip()
```

```python
def advance(self, frame_ns: int) -> int:
    ...
    self._accumulator_ns += min(frame_ns, self._max_frame_ns)
    ticks, self._accumulator_ns = divmod(self._accumulator_ns, self._tick_ns)
    return ticks
```

- **Linha 1:** o ciclo do jogo: cada volta faz uma imagem, até o jogador sair.
- **Linha 2:** entrega ao ecrã aberto as teclas carregadas desde a volta anterior.
- **Linhas 3–5:** mede o tempo desta volta e passa-o ao ecrã. Numa partida, é aqui que o jogo avança.
- **Linhas 6–7:** desenha a imagem toda e mostra-a de uma vez.
- **Linha 9:** junta ao acumulador o tempo desta volta, no máximo 0,25 s: se o PC parar, o jogo abranda.
- **Linha 10:** o `divmod` dá os ticks inteiros que cabem no tempo juntado; o resto fica para a volta seguinte.
- **Linha 11:** devolve quantos ticks correr agora. O `GameLoop` corre-os um a um.
- **Porquê:** com passos sempre iguais, a física dá o mesmo resultado em qualquer PC. Em rede, os dois PCs contam os ticks ao mesmo ritmo, e cada comando leva o número do seu tick.

## Command: o problema

- **Tipo:** problema
- **Padrão:** Command
- **Título:** «Como é que o teclado, a IA e a rede mexem o mesmo taco?»
- **O problema:** o taco pode ser mexido pelo jogador, com o teclado, pela IA ou pelo outro PC, pela rede. Se o hóquei tivesse de saber de onde vem cada pedido, cada regra ficava escrita três vezes, e uma fonte nova obrigava a mexer em todas.
- **A ideia:** transformar cada pedido num objeto, um comando. Quem pede só cria o comando. Quem o executa chama o seu método `execute` e não sabe quem o criou.
- **No dia a dia:** o talão de um restaurante. O empregado escreve o pedido no talão, e a cozinha faz o que lá está sem saber a que mesa vai.
- **Diagrama:** `command`
- **Legenda:** O teclado, a IA e a rede mandam o mesmo `Move`. O hóquei só lê a intenção que o comando escreveu.

## Command: no código

- **Tipo:** codigo
- **Padrão:** Command
- **Título:** «Um comando é um objeto pequeno, com um `execute`»
- **Ficheiro:** `party/core/commands.py` (`Move`) e `party/core/loop.py` (`GameLoop._run_tick`)
- **No jogo:** `hockey_ai`: Hóquei: as duas IA jogam com os mesmos comandos do teclado.

```python
class Move(Command):
    x: float
    y: float
    ...
    def execute(self, intent: PlayerIntent) -> None:
        intent.move_x = self.x
        intent.move_y = self.y
```

```python
for controller, intent in zip(self._controllers, self._intents):
    for command in controller.poll(tick, self._current):
        command.execute(intent)
state = self._simulation.update(tick, self._intents, self._step.dt)
```

- **Linha 1:** o `Move` é um comando: herda de `Command`, que obriga cada comando a ter um `execute`.
- **Linhas 2–3:** o pedido em si: a direção, de -1 a 1 em cada eixo. Não diz a velocidade.
- **Linhas 4–6:** o `execute` só escreve a direção na intenção do jogador. Não mexe no taco.
- **Linha 7:** em cada tick, o ciclo passa por cada jogador e pelo seu controlador: o teclado, a IA ou a rede.
- **Linhas 8–9:** pede ao controlador os comandos deste tick e executa-os, sem saber de onde vêm.
- **Linha 10:** só depois o minijogo avança e lê as intenções. A velocidade decide-a ele: `move_x × 400`.
- **Porquê:** uma fonte nova de comandos, como a rede, não obriga a mudar o minijogo. E como cada comando é um objeto com dados, viaja pela rede tal como é: sabe converter-se em bytes.

## Fecho

- **Tipo:** fecho
- **Título:** «Agora abrimos o projeto: por que minijogo começamos?»
- **Visual:** `closing_hockey`

# Por converter

Os slides abaixo são da versão anterior do deck, com uma página por padrão. Passam para o formato novo, dois slides por padrão, nas próximas fases; até lá, o gerador ignora-os.

## 5. Update Method (P4 pp.25–26) · ~30 s

- **Título:** «O loop chama o `update` sem saber que minijogo está a correr».
- **Definição:** cada objeto tem um `update` que simula um tick do seu comportamento, e o loop chama-o em todos.
- **Código** (`party/core/minigame.py`, `Minigame.update`):

```python
self._events = self._no_events
if self._outcome is Outcome.PLAYING:
    self._play(intents, dt)
return self._snapshot(tick, self._events)
```

- **Onde:** `party/core/loop.py` (o contrato `Simulation`); `party/core/minigame.py` (o `update` da base, igual nos três); `party/minigames/hockey/simulation.py` (o `update` de cada taco).
- **Porquê:** o `update` recebe tudo por argumento e devolve o `State`, e o loop não sabe como o minijogo guarda as coisas. É stamp coupling (P3 p.9): cada minijogo usa só uma parte das intenções (o hóquei lê 2 dos 6 campos).
- **Visual:** Pinta, IA contra IA.

## 6. Double Buffer (P4 p.23) · ~35 s

- **Título:** «Desenha-se escondido e mostra-se o frame inteiro de uma vez».
- **Definição:** dois buffers: escreve-se no de trás, lê-se o da frente, e no fim trocam.
- **Código** (`party/core/loop.py`, `GameLoop._run_tick`, e `party/app.py`, `run`):

```python
self._previous, self._current = self._current, state
```

```python
pygame.display.flip()
```

- **Onde:** em três sítios. No ecrã, o `flip` da `party/app.py`. No estado, o `State` imutável de `party/core/state.py`, que o desenho, a IA e a rede leem. No loop, o `previous` e o `current` do `GameLoop`.
- **Porquê:** cada tick faz um `State` novo em vez de reutilizar dois buffers, porque o estado também vai para a rede e para a IA. Custo medido: 712 bytes temporários por tick, e 15,2 KiB retidos depois de 10 000 ticks (README, «O jogo hoje»).
- **Visual:** hóquei, IA contra IA.

## 8. Desfazer (P4 p.7) · ~35 s

- **Título:** «O U desfaz o último lançamento, e a resposta da IA vai com ele».
- **Definição:** desfazer é voltar ao estado de antes de uma ação. Na P4, cada comando sabe desfazer-se: o `Up` guarda a posição anterior (`self.prev`), e o `undo()` repõe-na.
- **Código** (`party/minigames/petanque/simulation.py`, `PetanqueSimulation._undo`):

```python
history = self._history
if not any(table.thrower == seat for table in history):
    return
while history[-1].thrower != seat:
    history.pop()
self.set_table(history.pop())
```

- **Onde:** `party/core/commands.py` (o comando `Undo`, tecla U); `party/minigames/petanque/simulation.py` (a pilha `_history` e o `_undo`). Só contra a IA, só enquanto se aponta, só na ronda em curso.
- **Porquê:** guarda-se a mesa (`Table`) antes de cada lançamento, em vez de desfazer comandos: o `undo()` de cada comando não trazia de volta os choques nem as bolas fora (ADR 0053).
- **Visual:** petanca: o jogador lança, a IA responde, o U repõe a mesa.

## 9. Event Queue (P4 pp.34–35) · ~35 s

- **Título:** «Um toque no Espaço entre dois ticks não se perde».
- **Definição:** separar o momento em que se envia do momento em que se processa: quem envia põe na fila e volta, quem processa tira mais tarde, pela ordem (FIFO).
- **Código** (`party/core/keyboard.py`, `KeyboardController.press` e `poll`):

```python
self._queue.append(Release if self._charging else Charge)
```

```python
for make in self._queue:
    commands.append(make(tick))
self._queue.clear()
```

- **Onde:** em três sítios. A fila do teclado (`party/core/keyboard.py`); a ligação TCP do lobby, com uma thread e uma `SimpleQueue`, a forma da p.35 (`party/net/link.py`); a caixa de entrada dos comandos da rede (`party/net/remote_commands.py`).
- **Porquê:** as teclas chegam ao ritmo dos frames e os comandos aplicam-se ao ritmo dos ticks. A 120 FPS, metade dos frames não corre nenhum tick: sem a fila, um toque no espaço entre dois ticks perdia o lançamento.
- **Visual:** a Pinta: teclas a meio da partida, a pausa e o regresso.

## 10. Observer (P4 pp.12–14) ★ · ~40 s

- **Título:** «O golo não sabe quem o ouve: o HUD e o som inscrevem-se».
- **Definição:** uma dependência de um para muitos: quando um objeto muda, os dependentes são avisados, e quem muda não os conhece.
- **Código** (`party/app.py`, `subscribe_sounds`, e `party/core/events.py`, `GameEvents.dispatch`):

```python
events.subscribe(GOAL_SCORED, play_goal)
events.subscribe(MATCH_OVER, play_match_over)
```

```python
for handler in tuple(handlers):
    handler(event)
```

- **Onde:** `party/core/events.py` (`GameEvents`: `subscribe`, `unsubscribe`, `dispatch`; o `MatchEvents` publica o golo e o fim); `party/screens/match.py` (o HUD inscreve-se no golo enquanto a partida está no ecrã); `party/app.py` (os sons do golo e do fim).
- **Porquê:** a forma funcional da p.14: o ouvinte é uma função, sem herdar de uma classe `Observer`.
- **Visual:** hóquei: a IA marca e o marcador pulsa. O «GOLO» no meio vem do estado, e não do evento.

## 11. State (P4 pp.20–22) ★ · ~35 s

- **Título:** «Cada ecrã é um objeto, e a tecla vai para o que está aberto».
- **Definição:** um objeto muda de comportamento quando o seu estado interno muda, e parece mudar de classe.
- **Código** (`party/app.py`, `handle_event`):

```python
elif event.type == pygame.KEYDOWN:
    meaning = flow.screen.key_down(event.key)
    if meaning is not None:
        flow.fire(meaning)
```

- **Onde:** `party/screens/screen.py` (a base `Screen`: `enter`, `exit`, `key_down`, `key_up`, `update`, `draw`); um objeto por ecrã em `party/screens/` (`menus.py`, `match.py`, `rooms.py`, `room_match.py`); `party/core/flow.py` (as transições, a DFA da P5).
- **Porquê:** sem o `if/elif` da p.22. Com 14 ecrãs e seis métodos, cada método teria 14 ramos. Um ecrã novo é uma classe nova, sem mexer nos outros.
- **Visual:** os menus, de ecrã em ecrã. O S desce a escolha num menu e, numa partida, mexe o jogador.

## 12. Service Locator (P4 pp.36–37) · ~35 s

- **Título:** «Quem toca um som pede-o ao locator, sem saber quem o faz».
- **Definição:** um ponto de acesso global a um serviço, que esconde a classe de quem o presta e como foi escolhida.
- **Código** (`party/app.py`, `play_goal`, e `party/core/services.py`, `ServiceLocator.provide_audio`):

```python
services.get_audio().play(Sound.GOAL)
```

```python
self._audio = NullAudio() if audio is None else audio
```

- **Onde:** `party/core/services.py` (`Audio`, `NullAudio`, `Images`, `NullImages`, `ServiceLocator` e o locator do jogo, `services`); `party/core/mixer_audio.py` (o provider verdadeiro, `MixerAudio`); `party/app.py` (o `run` dá-lhe o provider ao arrancar).
- **Porquê:** pelo construtor, o áudio tinha de passar por objetos que não o usam até chegar à IA do hóquei e aos menus. O serviço nulo deixa o jogo correr mudo num PC sem placa de som (ADR 0055).
- **Visual:** hóquei: o som do golo é pedido ao locator.

## 13. Singleton (P4 pp.18–19) ★ · ~30 s

- **Título:** «O Singleton ficou de fora, de propósito».
- **Definição:** garantir que uma classe tem uma só instância e dar um ponto de acesso global a ela.
- **Código** (`party/core/services.py`): o locator do jogo é um objeto global, mas a classe deixa criar outro.

```python
services: ServiceLocator = ServiceLocator()
```

- **No jogo:** há uma sala (`RoomSession`), um objeto dos eventos de jogo (`GameEvents`) e um locator, mas nenhum é Singleton. A sala e os eventos chegam pelo construtor; os testes criam os seus.
- **Porquê:** com um Singleton, os testes partilhavam o mesmo objeto, e os testes de dois PCs precisam de duas salas no mesmo processo. A dependência escondida é o custo da P9 p.5.
- **Visual:** petanca, IA contra IA.

## 14. Subclass Sandbox (P4 pp.28–29) · ~35 s

- **Título:** «Os três minijogos escrevem as regras só com as operações da base».
- **Definição:** a base dá operações protegidas, e cada subclasse escreve o seu comportamento num método sandbox, só com elas.
- **Código** (`party/core/minigame.py`, `Minigame`):

```python
@abstractmethod
def _play(self, intents: Sequence[PlayerIntent], dt: float) -> None:
    """The sandbox method: one tick of this minigame's rules, written with the operations below."""
```

- **Onde:** `party/core/minigame.py` (`_play` e as oito operações: `_add_body`, `_remove_body`, `_step_physics`, `_landings`, `_emit`, `_award_point`, `_set_score`, `_end_match`); as subclasses em `party/minigames/hockey/simulation.py`, `paint/simulation.py` e `petanque/simulation.py`.
- **Porquê:** só a base guarda o mundo da física, os eventos e o marcador. Se um deles mudar, muda um método da base, não os três minijogos.
- **Visual:** hóquei, IA contra IA.

## 15. Type Object (P4 pp.30–31) ★ · ~35 s

- **Título:** «Um obstáculo novo é uma linha no JSON, sem código».
- **Definição:** uma classe de tipo guarda o que todos os objetos desse tipo partilham, e cada objeto aponta para o seu tipo.
- **Código** (`party/minigames/hockey/obstacles.json`):

```json
"arena": [
  {"type": "l_piece", "x": 360, "y": 60, "angle": 0},
  {"type": "bar", "x": 330, "y": 470, "angle": 0.5},
  {"type": "bar", "x": 470, "y": 470, "angle": -0.5}
]
```

- **Onde:** `party/minigames/hockey/obstacles.py` (`ObstacleType`: contorno, forma, restituição e cor; `Obstacle`: o tipo, a posição e o ângulo); `obstacles.json` (os tipos e a pista); `simulation.py` (um corpo da física por obstáculo).
- **Porquê:** com uma subclasse por obstáculo, cada tipo novo era código novo (ADR 0017). As duas barras partilham o mesmo objeto `ObstacleType`.
- **Visual:** hóquei: o L e as duas barras.

## 16. Bytecode (P4 p.27) ★ · ~40 s

- **Título:** «Cada power-up é um programa que uma máquina virtual corre».
- **Definição:** passar comportamento de código para dados, e criar uma máquina virtual que interpreta e executa esses dados.
- **Código** (`party/minigames/hockey/powerups.json`, o `boost`, e `party/minigames/hockey/bytecode.py`, `run`):

```json
"program": ["PUCK_VX", ["PUSH", 1.5], "MUL", "PUCK_VY", ["PUSH", 1.5], "MUL", "SET_PUCK_VELOCITY"]
```

```python
case Op.MUL:
    right, left = stack.pop(), stack.pop()
    stack.append(left * right)
```

- **Onde:** `party/minigames/hockey/bytecode.py` (as 8 instruções `Op`, o montador `assemble` e a VM `run`); `powerups.json` (os quatro programas); `simulation.py` (o `_update_powerup` corre o programa; o `_Effects` é a única porta da VM para o jogo).
- **Porquê:** com uma função Python por power-up, cada power-up novo era código novo (ADR 0018). A VM executa o `boost` sem saber o que é um boost.
- **Visual:** hóquei: o disco apanha um power-up.

## 17. Component (P4 pp.32–33) · ~35 s

- **Título:** «O jogador da Pinta são três componentes que não se conhecem».
- **Definição:** uma entidade que toca em várias áreas divide-se em componentes, um por área, em vez de uma classe que faz tudo.
- **Código** (`party/minigames/paint/player.py`, `Painter.update`):

```python
self.movement.update(intent, dt)
self.aim.update(intent, dt)
return self.launcher.update(intent, dt)
```

- **Onde:** `party/minigames/paint/player.py`: o `Painter` (a entidade) e os componentes `Movement` (a física, o único que mexe no corpo), `Aim` (a pontaria) e `Launcher` (a carga e o tipo de disparo).
- **Porquê:** antes, o `Painter` fazia tudo num `update`. Agora cada componente testa-se sozinho, e o disparo mudou sem tocar no movimento.
- **Visual:** Pinta, IA contra IA.

## 18. Flyweight (P4 pp.8–11) ★ · ~40 s

- **Título:** «1200 casas e 3 tintas: cada casa guarda só um byte».
- **Definição:** usar a partilha para ter muitos objetos pequenos sem gastar demais. O que é comum (intrínseco) guarda-se uma vez.
- **Código** (`party/minigames/paint/state.py`, `Ink`):

```python
@dataclass(frozen=True, slots=True)
class Ink:
    byte: int
    owner: int | None
```

- **Onde:** `party/minigames/paint/state.py` (`Ink` e a tabela `INKS`, uma por tinta); `party/minigames/paint/renderer.py` (`ink_tile`: um ladrilho de 20 × 20 píxeis por tinta, partilhado por todas as casas dessa tinta); `party/minigames/paint/simulation.py` (o `_splat` conta pelo dono da tinta).
- **Porquê:** a grelha ficou em bytes, e não numa lista de 1200 referências: 1,3 KiB em vez de 9,7 KiB, e o chão já tinha de ir em bytes para a rede (ADR 0038).
- **Visual:** Pinta: o chão a encher-se de tinta.

## 19. Prototype (P4 pp.15–17) · ~35 s

- **Título:** «Cada bola é um clone do disparo que o jogador tem».
- **Definição:** uma instância serve de modelo, e os objetos novos fazem-se copiando-a.
- **Código** (`party/minigames/paint/shots.py`, `Shot.clone`, e `party/minigames/paint/player.py`, `Launcher.shoot`):

```python
shot = copy.copy(self)
shot.seat = seat
return shot
```

```python
return self.prototype.clone(seat)
```

- **Onde:** `party/minigames/paint/shots.py` (`Shot`, o protótipo, feito uma vez a partir do `shots.json`); `party/minigames/paint/player.py` (o `Launcher` faz de `Spawner` da p.17: `load` troca o protótipo, `shoot` clona-o).
- **Porquê:** ficou de lado uma classe por tipo (`NormalShot`, `FastShot`, `WideShot`), a versão ingénua da p.16: os três só diferem nos números.
- **Visual:** Pinta: o anel à volta de um jogador é o disparo que apanhou.
