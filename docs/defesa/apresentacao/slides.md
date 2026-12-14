# Deck dos padrões: o que tem cada slide

**Em resumo:** um deck para quem nunca ouviu falar de padrões de programação. Primeiro mostra como o projeto está arrumado, pasta a pasta e ficheiro a ficheiro, e o caminho de uma tecla pelos ficheiros. Depois ensina os 15 padrões, cada um em dois slides: o problema e a ideia, com um diagrama animado e todos os sítios do jogo onde o padrão trabalha; e um desses sítios no nosso código, linha a linha, com o jogo a mexer. O que se diz em cada slide está no [`guiao.md`](guiao.md), ao lado.

A explicação completa de cada padrão está no [`p04_padroes.md`](../p04_padroes.md). Este ficheiro só diz o que vai no slide.

## Antes de tudo

- **Para quem.** Para quem nunca ouviu falar de padrões: tudo se explica do zero, com um exemplo do dia a dia, que fica na fala do `guiao.md`. Serve também para estudar.
- **Só o jogo.** O deck mostra só a pasta `party/`, o código do jogo. Os testes só aparecem nas listas «No jogo», quando também usam o padrão.
- **Ordem.** O jogo, as pastas e o caminho de uma tecla; depois os padrões, pela ordem em que a tecla passa por eles. O Subclass Sandbox vem logo a seguir ao Update Method, porque o `update` da base chama o `_play` de cada minijogo; o Singleton, logo a seguir ao Service Locator, que é o que mais se parece com ele.
- **Dois slides por padrão.** O primeiro (tipo `problema`) tem o problema, a ideia, um diagrama animado e, em «No jogo», todos os sítios do jogo onde o padrão trabalha (minijogos, ecrãs, menus, sons, rede, testes), cada um com o ficheiro. Os sítios procuram-se no código, não de memória. O ★ marca o sítio que o slide seguinte mostra, e um `*` num caminho quer dizer «cada um dos três minijogos». O segundo (tipo `codigo`) tem o ficheiro, a árvore de `party/` com esse ficheiro aceso, um excerto curto, cada linha explicada e o jogo a mexer. O excerto copia-se do ficheiro: pode saltar linhas, marcadas com `...`, mas não muda nenhuma.
- **Os GIFs.** Os do jogo são gravados do próprio jogo; os diagramas são desenhados por código. Num PDF ficam parados: para os ver a mexer, abre-se o `.pptx` em modo de apresentação.
- **Como se lê este ficheiro.** Cada `##` com o campo **Tipo** é um slide, pela ordem do ficheiro, e o `guiao.md` tem um `##` com o mesmo nome. Um campo sem texto à frente, como «No jogo» ou «Árvore», tem a lista por baixo; na «Árvore», o recuo diz em que pasta está cada ficheiro. Os excertos conferem-se com o código antes de cada versão do deck.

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
- **Como vamos ver cada um:** em dois slides. No primeiro, o problema e a ideia, com um desenho animado, e todos os sítios do jogo onde o padrão trabalha. No segundo, um desses sítios: o código linha a linha e o jogo a mexer.

## As pastas: o motor

- **Tipo:** pastas
- **Título:** «As pastas (1/2): o arranque, o motor, a física, a rede e os ecrãs»
- **Legenda:** cada pasta tem ainda um `__init__.py` vazio, que faz dela um pacote de Python. Os minijogos, as imagens e os sons vêm no slide seguinte.
- **Árvore:**
  - `party/`: o código do jogo, e só ele
    - `__main__.py`: o arranque e o teste de fumo
    - `app.py`: a janela, o ciclo e a ligação das peças
    - `matches.py`: monta a partida de cada minijogo
    - `core/`: o motor que os três minijogos partilham
      - `codes.py`: os códigos do menu principal (NDFA)
      - `commands.py`: os comandos dos jogadores
      - `controller.py`: quem dá comandos: teclado, IA, rede
      - `data.py`: o que os ficheiros JSON partilham
      - `events.py`: os eventos de jogo e quem os ouve
      - `flow.py`: a tabela que liga os ecrãs (DFA)
      - `hud.py`: o marcador e, no fim, quem ganhou
      - `images.py`: as imagens, lidas dos ficheiros
      - `interpolation.py`: valores entre dois estados
      - `keyboard.py`: o teclado: as teclas viram comandos
      - `loop.py`: o ciclo de jogo, em passo fixo
      - `minigame.py`: a base dos três minijogos
      - `mixer_audio.py`: o som verdadeiro, pelo pygame
      - `services.py`: o locator do áudio e das imagens
      - `state.py`: a forma da fotografia de um tick
    - `physics/`: a física, sem pygame
      - `body.py`: os corpos e as suas formas
      - `broadphase.py`: fase larga: que pares se podem tocar
      - `collision.py`: fase estreita: se tocam, e quando
      - `concave.py`: formas côncavas em partes convexas
      - `gjk.py`: a distância entre formas convexas
      - `outline.py`: as formas que o modo de debug desenha
      - `world.py`: o mundo: guarda os corpos e mexe-os
    - `net/`: a rede entre os dois PCs
      - `datagrams.py`: a porta UDP da sala
      - `link.py`: a ligação TCP do lobby, numa thread
      - `lobby.py`: o lobby: quem é quem e o «sim» dos dois
      - `match.py`: o número da partida em cada datagrama
      - `remote_commands.py`: os comandos do convidado, por UDP
      - `remote_match.py`: a partida entre dois PCs
      - `remote_state.py`: os estados do anfitrião, por UDP
      - `rooms.py`: as salas anunciadas por multicast
      - `session.py`: a sala onde este PC está
    - `screens/`: os ecrãs, um objeto por ecrã
      - `match.py`: a partida contra a IA, a pausa e o fim
      - `menu_panel.py`: o aspeto de todos os menus
      - `menus.py`: os menus e o menu principal
      - `room_match.py`: a partida em rede, o seu menu e o fim
      - `rooms.py`: criar, procurar e entrar numa sala; o lobby
      - `screen.py`: a base de todos os ecrãs
      - `texts.py`: as palavras que os ecrãs mostram
    - `ui/`: a árvore da interface (scene graph)
      - `node.py`: um nó, posto em relação ao pai
      - `panel.py`: linhas num fundo: menus e resultado

## As pastas: os minijogos

- **Tipo:** pastas
- **Título:** «As pastas (2/2): os minijogos, as imagens e os sons»
- **Legenda:** cada `.json` guarda tipos de coisas em dados, e o `.py` com o mesmo nome lê-o e verifica-o ao arrancar.
- **Árvore:**
  - `party/`: o código do jogo, e só ele
    - `minigames/`: um pacote por minijogo, com a mesma forma
      - `hockey/`: o hóquei
        - `ai.py`: a IA: defende, ataca e recupera
        - `bytecode.py`: a VM de pilha dos power-ups
        - `debug.py`: o modo de debug: as formas da física
        - `obstacles.json`: os tipos de obstáculo e onde ficam
        - `obstacles.py`: lê e verifica o `obstacles.json`
        - `powerups.json`: os power-ups e o programa de cada um
        - `powerups.py`: lê e verifica o `powerups.json`
        - `renderer.py`: o desenho do hóquei
        - `simulation.py`: as regras do hóquei
        - `sounds.py`: os sons do hóquei, lidos dos estados
        - `state.py`: a fotografia de um tick do hóquei
      - `paint/`: a Pinta a arena
        - `ai.py`: a IA: vai ao chão mais perto, por A*
        - `arena.py`: o tamanho, o início e os blocos
        - `codec.py`: os estados da Pinta pela rede
        - `drops.py`: as gotas de tinta, em ECS
        - `pathfinding.py`: o A* na grelha da Pinta
        - `player.py`: o jogador, feito de componentes
        - `renderer.py`: o desenho da Pinta
        - `shots.json`: os tipos de disparo
        - `shots.py`: os disparos, protótipos para clonar
        - `simulation.py`: as regras da Pinta
        - `state.py`: a fotografia de um tick da Pinta
      - `petanque/`: a petanca
        - `ai.py`: a IA: planeia, roda, carrega e larga
        - `mcts.py`: o nível difícil da IA: MCTS
        - `net.json`: os pesos da rede neuronal
        - `net.py`: a rede neuronal que aprende a lançar
        - `renderer.py`: o desenho da petanca
        - `room.py`: a petanca em rede, do lado do convidado
        - `search.py`: lançamentos, avaliação e MINIMAX
        - `simulation.py`: as regras da petanca
        - `state.py`: a fotografia de um tick da petanca
        - `stones.json`: as pedras: onde estão e o contorno
        - `stones.py`: lê e verifica o `stones.json`
    - `assets/`: as imagens e os sons do jogo
      - `images/`: duas imagens, em PNG
        - `menu_background.png`: o fundo dos menus
        - `spark_sheet.png`: a faísca do disco, imagem a imagem
      - `sounds/`: doze sons, em WAV
        - `ai_alarm.wav`: a IA do hóquei volta a defender
        - `ai_attack.wav`: a IA do hóquei vai ao disco
        - `code_accepted.wav`: um código do menu foi aceite
        - `goal.wav`: golo
        - `match_over.wav`: fim da partida
        - `menu_back.wav`: Esc: voltar, sair da sala, pausa
        - `menu_confirm.wav`: escolher uma opção, dizer «sim»
        - `menu_move.wav`: mudar de opção num menu
        - `powerup_taken.wav`: o disco apanhou um power-up
        - `puck_hit_paddle.wav`: o disco bate num taco
        - `puck_hit_wall.wav`: o disco bate na parede ou num obstáculo
        - `puck_served.wav`: o disco espera pelo serviço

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
- **No jogo:**
  - a janela: uma volta por imagem, até o jogador sair: `party/app.py` (`run`) ★
  - o acumulador, que faz do tempo ticks: `party/core/loop.py` (`FixedStep`) ★
  - cada tick de uma partida: comandos, regras, fotografia: `party/core/loop.py` (`GameLoop`)
  - a partida contra a IA, nos três minijogos: `party/matches.py` e `party/screens/match.py` (`PlayingScreen`)
  - em rede, o anfitrião corre os ticks e o convidado conta-os ao mesmo ritmo: `party/net/remote_match.py` (`HostMatch`, `GuestMatch`)
  - o teste de fumo, que confere os ticks que o tempo vale: `party/__main__.py`
  - testes: `tests/test_loop.py` (`FixedStepTest`)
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
- **No jogo:**
  - os comandos `Move`, `Aim`, `Charge`, `Release`, `Neutral` e `Undo`: `party/core/commands.py` ★
  - o ciclo, que os executa sem saber de onde vêm: `party/core/loop.py` (`GameLoop`) ★
  - o teclado: `party/core/keyboard.py` (`KeyboardController`)
  - a IA dos três minijogos: `party/minigames/*/ai.py`
  - a rede: o convidado manda os seus em bytes, e o anfitrião lê-os como um controlador: `party/net/remote_commands.py` (`CommandSender`, `NetworkController`)
  - o desfazer da petanca, com o `Undo`: `party/minigames/petanque/simulation.py`
  - testes: um controlador com os comandos escritos à mão: `tests/test_loop.py` (`ScriptedController`)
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

## Update Method: o problema

- **Tipo:** problema
- **Padrão:** Update Method
- **Título:** «Como é que o mesmo ciclo corre três minijogos diferentes?»
- **O problema:** o hóquei, a Pinta e a petanca têm regras diferentes. Se o ciclo do jogo soubesse as regras de cada um, tinha um `if` por minijogo, e um minijogo novo obrigava a mexer no ciclo.
- **A ideia:** cada minijogo sabe avançar sozinho um tick, num método `update`. O ciclo só chama esse método, em cada tick, sem saber que minijogo está a correr. Lá dentro, o minijogo faz o mesmo com as suas peças: cada taco do hóquei tem o seu `update`.
- **No jogo:**
  - o ciclo chama o `update` do minijogo, em cada tick: `party/core/loop.py` (`Simulation`) ★
  - os tacos do hóquei, cada um com o seu `update`: `party/minigames/hockey/simulation.py` (`Paddle`) ★
  - a base dos minijogos: o `update` é dela e chama o `_play` de cada um: `party/core/minigame.py` (`Minigame`)
  - o jogador da Pinta chama o `update` de cada componente: `party/minigames/paint/player.py` (`Painter`)
  - as faíscas do hóquei: cada uma escolhe a sua imagem: `party/minigames/hockey/renderer.py` (`SparkSprite`)
  - os ecrãs: a cada imagem, a janela chama o `update` do aberto: `party/app.py` (`update_screen`)
  - as salas e o lobby avançam no `update` dos seus ecrãs: `party/net/rooms.py` e `party/net/session.py`
  - testes: um minijogo falso, só com o `update`: `tests/test_loop.py` (`FakeSimulation`)
- **Diagrama:** `update_method`
- **Legenda:** O ciclo faz sempre a mesma chamada. Cada minijogo, e cada taco dentro do hóquei, dá o seu passo.

## Update Method: no código

- **Tipo:** codigo
- **Padrão:** Update Method
- **Título:** «O ciclo só conhece o `update`»
- **Ficheiro:** `party/core/loop.py` (`Simulation`) e `party/minigames/hockey/simulation.py` (`HockeySimulation._play`)
- **No jogo:** `paint_mid`: Pinta a arena, IA contra IA: o ciclo que a corre é o mesmo do hóquei.

```python
class Simulation[S: State[Any]](Protocol):
    ...
    def update(self, tick: int, intents: Sequence[PlayerIntent], dt: float) -> S:
```

```python
state = self._simulation.update(tick, self._intents, self._step.dt)
```

```python
for paddle, intent in zip(self._paddles, intents):
    paddle.update(intent, dt)
self._emit(self._puck_hits(self._step_physics(dt)))
```

- **Linha 1:** o `Simulation` diz o que o ciclo sabe de um minijogo. É um `Protocol`: a lista dos métodos que um minijogo tem de ter.
- **Linha 2:** o `update` recebe o número do tick, a intenção de cada jogador e o tempo de um passo, e devolve a fotografia do tick.
- **Linha 3:** em cada tick, o ciclo chama o `update` do minijogo que está a correr. A linha é a mesma para os três.
- **Linhas 4–5:** dentro do hóquei, o mesmo padrão: cada taco tem um `update`, que faz da intenção a sua velocidade.
- **Linha 6:** depois, a física mexe tudo o que tem velocidade, e os choques do disco viram eventos.
- **Porquê:** um minijogo novo só tem de ter um `update`, e o ciclo fica igual. O `update` recebe tudo por argumento, e cada minijogo usa só o que quer: o hóquei lê 2 dos 6 campos da intenção.

## Subclass Sandbox: o problema

- **Tipo:** problema
- **Padrão:** Subclass Sandbox
- **Título:** «Como é que três minijogos partilham a física e o marcador sem os estragar?»
- **O problema:** os três minijogos mexem na física, nos eventos e no marcador. Se cada um mexesse nessas peças diretamente, a regra «quem chega aos pontos ganha» ficava escrita três vezes, e uma mudança na física obrigava a mexer nos três.
- **A ideia:** a base dos minijogos dá um conjunto de operações, como «junta um corpo», «avança a física» ou «dá um ponto». Cada minijogo escreve as suas regras num só método, o `_play`, usando só essas operações. Só a base mexe nas peças.
- **No jogo:**
  - a base: oito operações e o `_play`, que cada minijogo escreve: `party/core/minigame.py` (`Minigame`) ★
  - o hóquei: corpos, física, eventos e o ponto de cada golo: `party/minigames/hockey/simulation.py` (`HockeySimulation`) ★
  - a Pinta: corpos, física, o que aterrou, eventos, o marcador em % e o fim do tempo: `party/minigames/paint/simulation.py` (`PaintSimulation`)
  - a petanca: corpos, física, o que aterrou e os pontos de cada ronda: `party/minigames/petanque/simulation.py` (`PetanqueSimulation`)
  - testes: o minijogo mais pequeno que usa as oito operações: `tests/test_minigame.py` (`Tally`)
- **Diagrama:** `subclass_sandbox`
- **Legenda:** A base guarda o mundo da física, os eventos e o marcador, e dá oito operações. Cada minijogo usa as de que precisa.

## Subclass Sandbox: no código

- **Tipo:** codigo
- **Padrão:** Subclass Sandbox
- **Título:** «A base dá as operações, e o `_play` de cada minijogo usa-as»
- **Ficheiro:** `party/core/minigame.py` (`Minigame`) e `party/minigames/hockey/simulation.py` (`HockeySimulation._score_goal`)
- **No jogo:** `hockey_obstacles`: Hóquei: cada golo passa pela operação da base que dá o ponto.

```python
@abstractmethod
def _play(self, intents: Sequence[PlayerIntent], dt: float) -> None:
```

```python
@final
def _award_point(self, seat: int) -> None:
    ...
    first, second = self._score
    self._score = (first + 1, second) if seat == 0 else (first, second + 1)
```

```python
self._award_point(PLAYERS - 1 - conceded)
self._emit(HockeyEvent.GOAL)
```

- **Linha 1:** `@abstractmethod`: a base não escreve este método, e cada minijogo é obrigado a escrevê-lo.
- **Linha 2:** o `_play` é o método sandbox: um tick das regras deste minijogo. A base chama-o a partir do `update`.
- **Linha 3:** `@final`: nenhum minijogo deve reescrever esta operação; o verificador de tipos dá erro se o fizer.
- **Linhas 4–6:** só a base mexe no marcador. Também vê se o ponto ganha a partida, e um ponto depois do fim não conta.
- **Linhas 7–8:** no hóquei, o golo dá o ponto ao outro jogador e levanta o evento, só com operações da base.
- **Porquê:** as regras comuns ficam escritas uma vez, na base. Os minijogos só tocam no mundo, nos eventos e no marcador por estas oito operações: mudar uma muda um sítio só.

## Double Buffer: o problema

- **Tipo:** problema
- **Padrão:** Double Buffer
- **Título:** «Como é que o ecrã nunca mostra uma imagem a meio?»
- **O problema:** desenhar uma imagem leva tempo: primeiro o chão, depois as gotas, depois o marcador. Se o ecrã a mostrasse enquanto se desenha, o jogador via-a aos bocados, a piscar. Com o estado do jogo é igual: quem o lesse a meio de um tick via o disco já mexido e o marcador ainda por mudar.
- **A ideia:** ter duas cópias. Escreve-se na de trás, que ninguém vê, e lê-se na da frente. Quando a de trás fica pronta, trocam: a nova passa para a frente de uma vez.
- **No jogo:**
  - o ecrã: a imagem desenha-se inteira, e o `flip` mostra-a: `party/app.py` (`run`) ★
  - a fotografia de cada tick, que não muda depois de feita: `party/core/state.py` (`State`) ★ e `party/minigames/*/state.py`
  - a troca da anterior pela atual: `party/core/loop.py` (`GameLoop`) ★
  - o desenho mistura as duas: `party/core/interpolation.py` (`lerp`) e `party/minigames/*/renderer.py`
  - em rede, o convidado desenha entre dois estados acabados: `party/net/remote_state.py` (`RemoteStates`)
  - testes: `tests/test_loop.py` (`test_previous_and_current_are_the_last_two_ticks`)
- **Diagrama:** `double_buffer`
- **Legenda:** Em cima, as imagens do ecrã; em baixo, os estados de cada tick. Quem lê só vê coisas acabadas.

## Double Buffer: no código

- **Tipo:** codigo
- **Padrão:** Double Buffer
- **Título:** «Um estado novo por tick, e a troca só muda nomes»
- **Ficheiro:** `party/app.py` (`run`), `party/core/state.py` (`State`) e `party/core/loop.py` (`GameLoop._run_tick`)
- **No jogo:** `paint`: Pinta a arena: centenas de gotas, e o ecrã mostra sempre a imagem inteira.

```python
flow.screen.draw(window)
pygame.display.flip()
```

```python
@dataclass(frozen=True, slots=True)
class State[E: IntFlag](ABC):
```

```python
state = self._simulation.update(tick, self._intents, self._step.dt)
...
self._previous, self._current = self._current, state
```

- **Linha 1:** desenha a imagem inteira na janela, numa cópia que ainda não está no ecrã.
- **Linha 2:** o `flip` mostra-a de uma vez. Até aqui, o ecrã mostrava a anterior, inteira.
- **Linhas 3–4:** o `State` é a fotografia de um tick. O `frozen=True` faz dele um objeto que não muda depois de feito: mudar um campo dá erro.
- **Linha 5:** o minijogo faz o estado do tick novo, à parte. O atual fica intacto para quem o estiver a ler.
- **Linha 6:** a troca: o atual passa a anterior e o novo passa a atual. Só mudam os nomes; nada se copia.
- **Porquê:** o desenho, a IA e a rede nunca veem um tick a meio. Com o anterior e o atual, o desenho mistura os dois, e o movimento fica suave a qualquer número de imagens por segundo. Custo medido: 712 bytes por tick, que o Python liberta logo.

## Event Queue: o problema

- **Tipo:** problema
- **Padrão:** Event Queue
- **Título:** «Como é que um toque rápido no Espaço não se perde?»
- **O problema:** as teclas chegam a cada imagem, e o jogo só avança a cada tick. A 120 imagens por segundo, metade das imagens não corre nenhum tick. Se o Espaço carrega e larga entre dois ticks, quando o tick seguinte olha para a tecla o toque já acabou, e perdia-se o lançamento.
- **A ideia:** pôr uma fila entre quem envia e quem trata. O teclado põe cada pedido na fila e segue. O tick, quando corre, tira tudo da fila, pela ordem em que entrou.
- **No jogo:**
  - os toques no Espaço e no U, guardados até ao tick: `party/core/keyboard.py` (`KeyboardController`) ★
  - o golo e o fim da partida, pela fila do pygame: `party/core/events.py` (`GameEvents`)
  - o lobby: a thread da ligação TCP enche uma fila, e o ciclo esvazia-a: `party/net/link.py` (`TcpLink`)
  - a partida em rede: os datagramas esperam numa caixa de entrada até o ciclo os tirar: `party/net/remote_commands.py` (`NetworkController`) e `party/net/remote_state.py` (`RemoteStates`)
  - a petanca em rede: os lançamentos do convidado esperam numa fila: `party/net/lobby.py` (`ThrowInbox`)
  - testes: toques entre dois ticks: `tests/test_keyboard.py`; a fila do pygame sem janela: `tests/doubles.py` (`EventQueue`)
- **Diagrama:** `event_queue`
- **Legenda:** O Espaço carrega e larga entre dois ticks. A fila guarda os dois pedidos, e o tick 3 recebe-os pela ordem.

## Event Queue: no código

- **Tipo:** codigo
- **Padrão:** Event Queue
- **Título:** «O teclado põe na fila, e o tick tira tudo, pela ordem»
- **Ficheiro:** `party/core/keyboard.py` (`KeyboardController`)
- **No jogo:** `menus_play`: Pinta a arena: entra-se na partida pelo teclado, vai-se à pausa e volta-se.

```python
self._queue.append(Release if self._charging else Charge)
```

```python
if key == self._bindings.charge and not self._tap_to_charge:
    self._queue.append(Release)
```

```python
for make in self._queue:
    commands.append(make(tick))
self._queue.clear()
```

- **Linha 1:** no `press`, quando o Espaço desce, a meio de uma imagem: põe na fila `Charge`, começar a carregar. Põe a classe, ainda sem o número do tick.
- **Linhas 2–3:** no `release`, quando o Espaço sobe: põe na fila `Release`, lançar.
- **Linhas 4–5:** no `poll`, que corre no tick: tira da fila tudo o que lá está, pela ordem, e faz cada comando com o número deste tick.
- **Linha 6:** esvazia a fila para o tick seguinte.
- **Porquê:** as teclas chegam ao ritmo das imagens, e os comandos correm ao dos ticks. A fila liga os dois sem perder nada nem trocar a ordem. As teclas de andar não usam a fila: o tick vê se estão carregadas.

## Observer: o problema

- **Tipo:** problema
- **Padrão:** Observer
- **Título:** «Como é que o golo avisa o som e o marcador sem os conhecer?»
- **O problema:** quando há golo, toca um som e o marcador pulsa. Se a partida chamasse o som e o marcador diretamente, ficava presa a eles: um aviso novo obrigava a mexer na partida.
- **A ideia:** quem quer saber do golo inscreve-se numa lista. A partida só publica «houve golo», e quem está na lista é avisado, pela ordem em que se inscreveu. Quem publica não sabe quem ouve.
- **No jogo:**
  - o sujeito: uma lista de inscritos por tipo de evento: `party/core/events.py` (`GameEvents`) ★
  - o som do golo e do fim da partida: `party/app.py` (`subscribe_sounds`) ★
  - o marcador que pulsa no golo, contra a IA: `party/screens/match.py` (`PlayingScreen`) ★
  - quem publica o golo e o fim, ao comparar dois estados: `party/core/events.py` (`MatchEvents`)
  - o mesmo marcador, em rede: `party/screens/room_match.py` (`RoomMatchScreen`)
  - o fim da partida, que muda de ecrã: `party/app.py` (`build_flow`)
  - testes: `tests/test_events.py`
- **Diagrama:** `observer`
- **Legenda:** O som e o marcador inscrevem-se no golo. A partida publica-o, e o `GameEvents` avisa cada um, pela ordem.

## Observer: no código

- **Tipo:** codigo
- **Padrão:** Observer
- **Título:** «Inscrever, publicar, avisar»
- **Ficheiro:** `party/app.py` (`subscribe_sounds`), `party/screens/match.py` (`PlayingScreen.enter`) e `party/core/events.py` (`GameEvents.dispatch`)
- **No jogo:** `hockey_goal`: Hóquei: a IA marca, o marcador pulsa e ouve-se o golo.

```python
events.subscribe(GOAL_SCORED, play_goal)
```

```python
self._events.subscribe(GOAL_SCORED, self._hud.goal)
```

```python
handlers = self._handlers.get(event.type)
if handlers is None:
    return False
for handler in tuple(handlers):
    handler(event)
```

- **Linha 1:** ao arrancar, o jogo inscreve no golo a função `play_goal`, que toca o som.
- **Linha 2:** o ecrã da partida inscreve o marcador quando abre, e tira-o quando fecha.
- **Linha 3:** no `dispatch`: o golo chegou pela fila de eventos do pygame, e procura-se quem se inscreveu nele.
- **Linhas 4–5:** se não for um evento de jogo, devolve `False`, e a janela trata-o de outra maneira.
- **Linhas 6–7:** chama cada inscrito, pela ordem em que se inscreveu. Percorre uma cópia da lista: um inscrito pode sair a meio.
- **Porquê:** a partida não conhece o som nem o marcador: um ouvinte novo inscreve-se sem lhe mexer. Cada ouvinte é uma função, sem herdar de uma classe `Observer`.

## State: o problema

- **Tipo:** problema
- **Padrão:** State
- **Título:** «Como é que a mesma tecla faz coisas diferentes em cada ecrã?»
- **O problema:** o S desce a escolha num menu, mexe o jogador numa partida e, na pausa, desce a escolha outra vez. Com um `if` por ecrã, cada tecla tinha um ramo para cada um dos 14 ecrãs, e um ecrã novo obrigava a mexer em todos esses `if`.
- **A ideia:** cada ecrã é um objeto, e todos têm os mesmos métodos: entrar, sair, tecla carregada, desenhar. A janela guarda só o ecrã aberto e chama o método dele. Mudar de ecrã é trocar de objeto, e o comportamento muda com ele.
- **No jogo:**
  - a base dos ecrãs: `party/screens/screen.py` (`Screen`) ★
  - a janela dá cada tecla ao ecrã aberto: `party/app.py` (`handle_event`) ★
  - a troca de ecrã, com o `exit` e o `enter`: `party/core/flow.py` (`Flow`) ★
  - os menus: o principal, o dos minijogos e o dos modos: `party/screens/menus.py` (`MainMenuScreen`, `MenuScreen`, `ChangingMenuScreen`)
  - a partida contra a IA, a pausa e o fim: `party/screens/match.py` (`PlayingScreen`, `PauseScreen`, `MatchOverScreen`)
  - as salas: criar, procurar, entrar e o lobby: `party/screens/rooms.py` (`HostRoomScreen`, `FindRoomScreen`, `JoiningScreen`, `LobbyScreen`)
  - a partida em rede, o seu menu e o fim: `party/screens/room_match.py` (`RoomMatchScreen`, `RoomMenuScreen`, `RoomMatchOverScreen`)
  - parecido, sem o padrão: a IA do hóquei muda de modo por uma tabela, sem um objeto por modo: `party/minigames/hockey/ai.py` (`TRANSITIONS`)
  - testes: `tests/test_flow.py` e `tests/test_screens_screen.py`
- **Diagrama:** `state`
- **Legenda:** A janela dá o S ao ecrã aberto. No menu desce a escolha; na partida mexe o jogador; na pausa desce a escolha.

## State: no código

- **Tipo:** codigo
- **Padrão:** State
- **Título:** «A janela dá a tecla ao ecrã aberto, e o ecrã decide»
- **Ficheiro:** `party/screens/screen.py` (`Screen`), `party/app.py` (`handle_event`) e `party/core/flow.py` (`Flow._change`)
- **No jogo:** `menus_nav`: do menu principal ao menu dos minijogos e à Pinta, sempre com as mesmas teclas.

```python
class Screen:
    ...
    def key_down(self, key: int) -> FlowEvent | None:
```

```python
elif event.type == pygame.KEYDOWN:
    meaning = flow.screen.key_down(event.key)
    if meaning is not None:
        flow.fire(meaning)
```

```python
self._screens[self._current].exit()
self._current = target
self._screens[target].enter()
```

- **Linha 1:** a base de todos os ecrãs: o menu, a partida, a pausa e o fim são subclasses dela.
- **Linha 2:** o que uma tecla faz neste ecrã. Na base não faz nada; cada ecrã escreve o seu.
- **Linhas 3–4:** a janela recebe uma tecla e dá-a ao ecrã aberto, sem perguntar qual é.
- **Linhas 5–6:** se a tecla quer dizer mudar de ecrã, como «Jogar», o `fire` procura o seguinte numa tabela.
- **Linhas 7–9:** no `_change`, o ecrã que sai corre o `exit`, e o novo passa a atual e corre o `enter`.
- **Porquê:** um ecrã novo é uma classe nova, sem mexer nos outros nem na janela. Os ecrãs dizem o que aconteceu, e a tabela do `flow.py`, uma máquina de estados, decide o seguinte.

## Service Locator: o problema

- **Tipo:** problema
- **Padrão:** Service Locator
- **Título:** «Como é que quem toca um som o encontra sem saber quem o faz?»
- **O problema:** o golo, os menus e a IA do hóquei tocam sons. Se cada um recebesse o áudio pelo construtor, ele tinha de passar por objetos que não o usam até lá chegar. E num PC sem placa de som, todos teriam de ver se o áudio existe.
- **A ideia:** um sítio conhecido, o locator, guarda o serviço de áudio. Quem quer tocar um som pede-o ao locator; quem arranca o jogo diz ao locator quem faz o som. Quem pede não sabe que classe o faz, e o fornecedor troca-se sem mexer em quem pede.
- **No jogo:**
  - o locator, com o áudio e as imagens: `party/core/services.py` (`ServiceLocator`) ★
  - o arranque dá-lhe os serviços verdadeiros: `party/app.py` (`run`) ★
  - os menus: o som de cada tecla e a imagem de fundo: `party/screens/screen.py` (`interface_sound`) ★
  - o som do golo e do fim da partida: `party/app.py` (`play_goal`, `play_match_over`)
  - os sons do hóquei: choques, serviço e power-ups: `party/minigames/hockey/sounds.py` (`HockeySounds`)
  - os sons da IA do hóquei, ao atacar e ao voltar a defender: `party/minigames/hockey/ai.py` (`HockeyAI`)
  - a faísca do disco, em imagens: `party/minigames/hockey/renderer.py` (`get_images`)
  - os fornecedores verdadeiros: `party/core/mixer_audio.py` (`MixerAudio`) e `party/core/images.py` (`LoadedImages`)
  - testes: um áudio que só anota os sons pedidos: `tests/doubles.py` (`RecordingAudio`)
- **Diagrama:** `service_locator`
- **Legenda:** O locator começa com um áudio que não faz nada. O arranque dá-lhe o verdadeiro; num PC sem som, fica o mudo, e o jogo corre na mesma.

## Service Locator: no código

- **Tipo:** codigo
- **Padrão:** Service Locator
- **Título:** «Pede-se ao locator, e o locator nunca está vazio»
- **Ficheiro:** `party/core/services.py` (`ServiceLocator`), `party/app.py` (`run`) e `party/screens/screen.py` (`interface_sound`)
- **No jogo:** `hockey_rally`: Hóquei: cada choque do disco pede um som ao locator (o GIF não tem som).

```python
def __init__(self) -> None:
    self._audio: Audio = NullAudio()
    ...
def provide_audio(self, audio: Audio | None) -> None:
    ...
    self._audio = NullAudio() if audio is None else audio
def get_audio(self) -> Audio:
    ...
    return self._audio
```

```python
services.provide_audio(start_audio())
```

```python
services.get_audio().play(sound)
```

- **Linhas 1–2:** o locator nasce com o `NullAudio`, um áudio que não faz nada: nunca está vazio.
- **Linhas 3–4:** o `provide_audio` muda o fornecedor; com `None`, volta a pôr o mudo.
- **Linhas 5–6:** o `get_audio` devolve o fornecedor atual, seja ele qual for.
- **Linha 7:** ao arrancar, o jogo dá ao locator o áudio verdadeiro; num PC sem placa de som, `None`.
- **Linha 8:** os menus pedem o áudio ao locator e tocam o som, sem saber que classe o faz.
- **Porquê:** o áudio chega a quem o usa sem passar por construtores que não precisam dele. O serviço nulo deixa o jogo correr mudo num PC sem som, e os testes em silêncio, sem nenhum `if`. A rede não está aqui: vai pelo construtor.

## Singleton: o problema

- **Tipo:** problema
- **Padrão:** Singleton
- **Título:** «Porque é que o jogo não tem nenhum Singleton?»
- **O problema:** há coisas de que o jogo só precisa de uma: a sala onde se joga em rede, o áudio, os eventos de jogo. A tentação é a própria classe garantir que só existe uma, e qualquer código ir buscá-la.
- **A ideia:** é isso o Singleton: a classe só deixa criar um objeto e dá um ponto global para o ir buscar. O custo: quem o usa esconde essa dependência, e nunca pode haver dois. Os nossos testes de rede criam dois PCs no mesmo programa, cada um com a sua sala.
- **No jogo:**
  - o locator: um só e global, mas a classe deixa criar outros: `party/core/services.py` (`services`) ★
  - a sala: uma por PC, entregue pelo construtor: `party/app.py` (`build_flow`) ★ e `party/net/session.py` (`RoomSession`)
  - os ecrãs da sala, que a recebem no construtor: `party/screens/rooms.py` e `party/screens/room_match.py`
  - os eventos de jogo: um só objeto, criado no arranque e entregue pelo construtor: `party/app.py` (`GameEvents`)
  - testes: dois PCs no mesmo programa, cada um com a sua sala: `tests/test_session.py`; dois locators à parte: `tests/test_services.py`
- **Diagrama:** `singleton`
- **Legenda:** À esquerda, com um Singleton: quem pede outra sala recebe a mesma. À direita, o nosso jogo: um teste cria duas salas, e quem usa uma recebe-a pelo construtor.

## Singleton: no código

- **Tipo:** codigo
- **Padrão:** Singleton
- **Título:** «O que parece um Singleton, e não é»
- **Ficheiro:** `party/core/services.py` (`services`) e `party/app.py` (`build_flow`)
- **No jogo:** `petanque`: Petanca, IA contra IA.

```python
class ServiceLocator:
    ...
    def __init__(self) -> None:
    ...
services: ServiceLocator = ServiceLocator()
```

```python
def build_flow(
    ...
    session: RoomSession,
    ...
        ScreenId.JOINING: JoiningScreen(session),
        ScreenId.LOBBY: LobbyScreen(session, room),
```

- **Linhas 1–2:** uma classe normal: o `__init__` não proíbe nada, e qualquer código pode criar outro locator. Num Singleton, a classe impedia o segundo.
- **Linha 3:** o locator do jogo é um só, criado aqui. É global por escolha, não por proibição, e guarda só o áudio e as imagens.
- **Linhas 4–5:** a sala não é global: o `build_flow`, que monta os ecrãs, recebe-a como argumento.
- **Linhas 6–7:** e cada ecrã da sala recebe-a pelo construtor. Quem lê a classe vê logo que ela precisa de uma sala.
- **Porquê:** os testes de dois PCs criam duas salas no mesmo programa e ligam-nas por uma rede falsa. Com um Singleton, a segunda sala era proibida, e cada teste herdava o que o anterior deixou na única que havia.

## Fecho

- **Tipo:** fecho
- **Título:** «Agora abrimos o projeto: por que minijogo começamos?»
- **Visual:** `closing_hockey`

# Por converter

Os slides abaixo são da versão anterior do deck, com uma página por padrão. Passam para o formato novo, dois slides por padrão, nas próximas fases; até lá, o gerador ignora-os.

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
