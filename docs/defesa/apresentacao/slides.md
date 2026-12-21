# Deck da defesa: o que tem cada slide

**Em resumo:** o deck da defesa. Os 5 primeiros slides abrem-na, em até 4 min: o jogo, contra a IA ou em rede, o caminho de uma tecla, a matéria no jogo e, por fim, «Hora de jogar», com as teclas. Os outros são de apoio e só se mostram quando a explicação do código não chega: as pastas; os 15 padrões, cada um em dois slides (o diagrama animado da ideia; depois o código, com a árvore e o jogo a mexer); e um slide por tópico das máquinas de estados (P5), da física (P6), da rede (P8) e da IA (P10). Nos slides vão o título, os GIFs e o código; o resto de cada secção deste ficheiro vai para as notas do orador, por baixo do que se diz, que está no [`guiao.md`](guiao.md). Quando se mostra cada slide de apoio diz o [`roteiro.md`](roteiro.md).

A explicação completa de cada tópico está no ficheiro da aula: [`p04_padroes.md`](../p04_padroes.md), [`p05_fsm.md`](../p05_fsm.md), [`p06_fisica.md`](../p06_fisica.md), [`p08_rede.md`](../p08_rede.md) e [`p10_ia.md`](../p10_ia.md). Este ficheiro só diz o que vai no slide.

## Antes de tudo

- **Abertura e apoio.** Os 5 primeiros slides passam-se seguidos; o último, «Hora de jogar», fica no ecrã enquanto se joga. Os outros são de apoio: o `roteiro.md` diz qual mostrar em cada tópico, e no modo de apresentação salta-se para ele escrevendo o número e Enter.
- **Pouco texto.** No slide vão o título, os GIFs, o código, as árvores de pastas (só os nomes) e as tabelas. Os outros campos (o problema, a ideia, os sítios do jogo, as legendas, o que faz cada linha, o porquê, o que faz cada ficheiro) vão para as notas do orador, por baixo da fala do `guiao.md`: quem apresenta vê-os no modo de apresentação, e servem para estudar.
- **Para quem.** Os slides de apoio são para quem nunca ouviu falar da matéria: tudo se explica do zero, com um exemplo do dia a dia, que fica na fala do `guiao.md`. Servem também para estudar.
- **Só o jogo.** O deck mostra só a pasta `party/`, o código do jogo. Os testes só aparecem nas listas «No jogo», quando também usam o padrão.
- **Ordem.** Na abertura: o jogo, contra a IA ou em rede, o caminho de uma tecla, a matéria no jogo e hora de jogar. No apoio: as pastas ficheiro a ficheiro, a forma de um minijogo e onde se muda cada coisa; depois os padrões, mais ou menos pela ordem em que a tecla passa por eles: o State, a primeira paragem, fica para depois do Observer. O Subclass Sandbox vem logo a seguir ao Update Method, porque o `update` da base chama o `_play` de cada minijogo; o Desfazer, logo a seguir ao Command, de que faz parte (P4 p.7); o Singleton, logo a seguir ao Service Locator, que é o que mais se parece com ele. No fim, os padrões que só um minijogo usa: os do hóquei (Type Object e Bytecode) e os da Pinta (Component, Flyweight e Prototype). Depois dos padrões, os tópicos das outras aulas, pela ordem do `roteiro.md`: máquinas de estados (P5), física (P6), rede (P8) e IA (P10).
- **Dois slides por padrão.** O primeiro (tipo `problema`) mostra a pergunta e o diagrama animado da ideia, em grande. Nas notas ficam o problema, a ideia e, em «No jogo», todos os sítios do jogo onde o padrão trabalha (minijogos, ecrãs, menus, sons, rede, testes), cada um com o ficheiro. Os sítios procuram-se no código, não de memória. O ★ marca o sítio que o slide seguinte mostra, e um `*` num caminho quer dizer «cada um dos três minijogos». O segundo (tipo `codigo`) mostra o excerto em letra grande, a árvore de `party/` com esse ficheiro aceso e o jogo a mexer; o que faz cada linha e o porquê ficam nas notas. O excerto copia-se do ficheiro: pode saltar linhas, marcadas com `...`, mas não muda nenhuma.
- **Um slide por tópico das outras aulas.** Os 24 do fim (tipo `apoio`) mostram a aula e as páginas, a pergunta, um diagrama animado, o jogo a mexer, os ficheiros onde o tópico está e um excerto até 10 linhas, copiado do ficheiro como nos slides de código. A ideia numa linha e as legendas dos GIFs ficam nas notas.
- **Os GIFs.** Os do jogo são gravados do próprio jogo; os diagramas são desenhados por código. Num PDF ficam parados: para os ver a mexer, abre-se o `.pptx` em modo de apresentação.
- **Como se lê este ficheiro.** Cada `##` com o campo **Tipo** é um slide, pela ordem do ficheiro, e o `guiao.md` tem um `##` com o mesmo nome. Um campo sem texto à frente, como «No jogo» ou «Árvore», tem a lista por baixo; na «Árvore», o recuo diz em que pasta está cada ficheiro. Os excertos conferem-se com o código antes de cada versão do deck.

## O jogo

- **Tipo:** jogo
- **Título:** «Party game: três minijogos, o mesmo motor»
- **Autores:** Tópicos de Programação para Jogos · 2026/27 · Joaquim Martins · @AntoniovonHafe

| GIF | Minijogo | Como se joga |
|---|---|---|
| `hockey_powerup` | Hóquei | Tempo real. Ganha quem marca 5 golos. |
| `paint_late` | Pinta a arena | Tempo real. Ganha quem pinta mais chão em 60 s. |
| `petanque_b` | Petanca | Por turnos. Ganha quem chega a 5 pontos. |

## Contra a IA ou em rede

- **Tipo:** jogo
- **Título:** «Contra a IA ou em rede, com o mesmo código»

| GIF | Modo | O que se vê |
|---|---|---|
| `hockey_ai` | Contra a IA | As duas IA do hóquei jogam com os mesmos comandos do teclado. |
| `net_match` | Em rede | Uma partida em rede: o anfitrião e o convidado, lado a lado. |

## O caminho de uma tecla

- **Tipo:** diagrama
- **Título:** «O caminho de uma tecla, ficheiro a ficheiro»
- **Diagrama:** `caminho_tecla`
- **Legenda:** em cima, o ciclo da janela, uma volta por imagem; por baixo de cada passo, as paragens da tecla, numeradas pela ordem em que ela passa. A amarelo, o padrão que trabalha em cada paragem. A IA e a rede entram no mesmo caminho: dão comandos como o teclado; a IA lê a mesma fotografia, e a rede envia-a ao outro PC.
- **Onde está:**
  - O ciclo: `party/app.py:296-303` (eventos, 297 e 229-238; atualizar, 299 e 241-247; desenhar, 301-303).
  - 1: `party/screens/match.py:123-128`, chamado pelo `party/app.py:221-224`.
  - 2: `party/core/keyboard.py:73-77`.
  - 3: `party/core/loop.py:47-55` e `:125-131`.
  - 4: `party/core/loop.py:146-148`, `party/core/keyboard.py:115-134` e `party/core/commands.py:88-90`.
  - 5: `party/core/minigame.py:48-56` e `party/minigames/hockey/simulation.py:261-263`.
  - 6: `party/core/minigame.py:56`, `party/core/state.py:63-66` e `party/core/loop.py:152`.
  - 7: `party/screens/match.py:139` e `party/core/events.py:92-104`.
  - 8: `party/screens/match.py:145` e `party/minigames/hockey/renderer.py:111-143`.
  - 9: `party/app.py:302`.
  - 10: `party/app.py:237`, `party/core/events.py:52-63`, `party/app.py:156-160` e `:172` (o som) e `party/screens/match.py:114` (o HUD).
  - 11: `party/core/services.py:111-113`.
  - 12: `party/core/mixer_audio.py:57-61`.

## A matéria no jogo

- **Tipo:** tabela
- **Título:** «A matéria toda, no jogo»
- **Legenda:** dos 15 padrões, 14 estão no código: sete no motor (`core/`, `net/` e `app.py`), o State nos ecrãs, o Subclass Sandbox na base dos minijogos (`core/minigame.py`), o Type Object e o Bytecode no hóquei, o Component, o Flyweight e o Prototype na Pinta, e o desfazer do Command na petanca. O Singleton ficou de fora, de propósito.

| Aula | O que usamos |
|---|---|
| P4 · Padrões | Game Loop · Update Method · Double Buffer · Command e desfazer · Event Queue · Observer · Service Locator · State · Subclass Sandbox · Type Object · Bytecode · Component · Flyweight · Prototype |
| P5 · Máquinas de estados | FSM da IA do hóquei · taco Moore, som Mealy · DFA dos ecrãs e da ronda · NDFA dos códigos |
| P6 · Física | `physics/`, sem pygame · AABB e grelha · SAT (só nos testes) · GJK · côncavos em partes · deteção contínua · impulso |
| P7 · Eventos | `core/events.py` · o golo e o fim avisam o HUD, os sons e os ecrãs |
| P8 · Rede | salas por multicast · lobby por TCP · partida por UDP · interpolação · a Pinta só envia diferenças |
| P9 · Arquitetura de engines | scene graph em `ui/` · gotas da Pinta em ECS · pacotes que só dependem para baixo |
| P10 · IA | hóquei: prevê o disco · Pinta: A* e arena por PCG · petanca: MINIMAX, MCTS, rede neuronal |
| P2, P3, P11 e ficha | hardware e passo fixo · OOP · engines e bibliotecas · a balística do arco · som, imagens e animação |

## Hora de jogar

- **Tipo:** jogar
- **Título:** «Hora de jogar»
- **No jogo:** `menus_play`: do menu à partida, com a pausa pelo meio.

| Tecla | O que faz |
|---|---|
| `W` `A` `S` `D` | mexer o taco ou o jogador |
| `Q` `E` | rodar a pontaria (Pinta e petanca) |
| `Espaço` | segurar para carregar, largar para lançar |
| `U` | desfazer o lançamento (petanca contra a IA) |
| `F3` | modo de debug |
| `Esc` | pausa; em rede, o menu, sem parar |
| `↑` `↓` `Enter` | escolher nos menus |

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
      - `window.py`: o tamanho da janela, num sítio só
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
- **Legenda:** cada `.json` guarda dados: tipos, o mapa, as pedras, os pesos da rede. O `.py` com o mesmo nome lê-o e verifica-o.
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
        - `ai.py`: a IA: vai ao chão mais perto que não é seu, por A*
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
        - `mcts.py`: o nível fácil da IA: MCTS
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
| `.json` | Em dados, o que seria código: os obstáculos e o mapa, os power-ups, os disparos, as pedras, os pesos da rede neuronal. |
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
- **Linha 2:** entrega os eventos de jogo a quem os ouve e as teclas ao ecrã aberto.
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
  - o contrato de quem dá comandos, que o ciclo pede a todos da mesma maneira: `party/core/controller.py` (`Controller`)
  - o teclado: `party/core/keyboard.py` (`KeyboardController`)
  - a IA dos três minijogos: `party/minigames/*/ai.py`
  - a rede: o convidado manda os seus em bytes, e o anfitrião lê-os como um controlador: `party/net/remote_commands.py` (`CommandSender`, `NetworkController`)
  - a petanca em rede: o teclado do convidado, embrulhado num controlador que também manda o lançamento: `party/minigames/petanque/room.py` (`ThrowSender`)
  - o desfazer da petanca, com o `Undo`: `party/minigames/petanque/simulation.py`
  - testes: os comandos e o teclado: `tests/test_commands.py` e `tests/test_keyboard.py`; um controlador com os comandos escritos à mão: `tests/test_loop.py` (`ScriptedController`)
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
- **Linha 10:** só depois o minijogo avança e lê as intenções. A velocidade decide-a ele: `move_x × PADDLE_SPEED`, 400 a direito e sem power-ups.
- **Porquê:** uma fonte nova de comandos, como a rede, não obriga a mudar o minijogo. E como cada comando é um objeto com dados, viaja pela rede tal como é: sabe converter-se em bytes.

## Desfazer: o problema

- **Tipo:** problema
- **Padrão:** Desfazer (Command)
- **Título:** «Como é que o U desfaz um lançamento, com tudo o que ele mexeu?»
- **O problema:** na petanca contra a IA, o jogador pode arrepender-se de um lançamento. Mas a bola choca com outras, empurra o bolim, pode tirar bolas do campo, e a IA já pode ter respondido. Desfazer à mão cada um destes efeitos era fácil de errar.
- **A ideia:** na P4, cada comando sabe desfazer-se: o `undo` repõe o que o `execute` mudou. Nós guardamos o estado: antes de cada lançamento, a mesa toda vai para uma pilha. O U é um comando como os outros, e a petanca tira mesas da pilha até à de antes do último lançamento do jogador.
- **No jogo:**
  - a tecla U cria o comando `Undo`: `party/core/keyboard.py` (`KeyboardController`)
  - o `Undo`, que só marca a intenção: `party/core/commands.py` (`Undo`)
  - a pilha de mesas, que cresce a cada lançamento, e o desfazer: `party/minigames/petanque/simulation.py` (`_aim`, `_undo`) ★
  - só contra a IA: a partida dá o desfazer ao lugar do teclado, e em rede não há: `party/matches.py` (`petanque_against_ai`)
  - a IA larga a carga quando a vez lhe sai a meio do lançamento, como quando o jogador desfaz: `party/minigames/petanque/ai.py` (`PetanqueAI`)
  - testes: `tests/test_petanque_undo.py`; a tecla U e o `Undo`: `tests/test_keyboard.py` e `tests/test_commands.py`
- **Diagrama:** `undo`
- **Legenda:** Antes de cada lançamento, a mesa vai para a pilha. O U tira da pilha até à mesa de antes do lançamento do jogador, e a resposta da IA sai com ela.

## Desfazer: no código

- **Tipo:** codigo
- **Padrão:** Desfazer (Command)
- **Título:** «Antes de cada lançamento, a mesa vai para a pilha; o U tira-a de lá»
- **Ficheiro:** `party/minigames/petanque/simulation.py` (`PetanqueSimulation._aim` e `_undo`)
- **No jogo:** `petanque_undo`: Petanca contra a IA: o jogador lança, a IA responde, e o U repõe a mesa de antes.

```python
if self._undo_seat is not None:
    self._history.append(self.table())
self._throw(seat, self._charged / CHARGE_SECONDS)
```

```python
def _undo(self, seat: int) -> None:
    ...
    history = self._history
    if not any(table.thrower == seat for table in history):
        return
    while history[-1].thrower != seat:
        history.pop()
    self.set_table(history.pop())
```

- **Linhas 1–2:** quando o jogador ou a IA larga a carga, e se a partida tem desfazer, a mesa de agora vai para o topo da pilha `_history`.
- **Linha 3:** só depois sai a bola. A mesa guardada é a de antes do lançamento.
- **Linhas 4–7:** o `_undo` corre quando chega o `Undo`, só enquanto se aponta. Se o jogador ainda não lançou nesta ronda, não faz nada.
- **Linhas 8–9:** tira do topo as mesas dos lançamentos que não são dele: os da IA.
- **Linha 10:** tira a mesa de antes do último lançamento dele e põe-na no campo.
- **Porquê:** o nosso comando só diz «larga a carga». O que importa desfazer é o que a física fez depois, os choques e as bolas fora, e nenhum comando o sabe. Guardar a mesa desfaz tudo de uma vez (ADR 0053).

## Update Method: o problema

- **Tipo:** problema
- **Padrão:** Update Method
- **Título:** «Como é que o mesmo ciclo corre três minijogos diferentes?»
- **O problema:** o hóquei, a Pinta e a petanca têm regras diferentes. Se o ciclo do jogo soubesse as regras de cada um, tinha um `if` por minijogo, e um minijogo novo obrigava a mexer no ciclo.
- **A ideia:** cada minijogo sabe avançar sozinho um tick, num método `update`. O ciclo só chama esse método, em cada tick, sem saber que minijogo está a correr. Lá dentro, o minijogo faz o mesmo com as suas peças: cada taco do hóquei tem o seu `update`.
- **No jogo:**
  - o ciclo chama o `update` do minijogo, em cada tick: `party/core/loop.py` (`Simulation`) ★
  - os tacos do hóquei: o `_play` chama o `update` de cada um: `party/minigames/hockey/simulation.py` (`HockeySimulation`, `Paddle`) ★
  - a base dos minijogos: o `update` é dela e chama o `_play` de cada um: `party/core/minigame.py` (`Minigame`)
  - o jogador da Pinta chama o `update` de cada componente: `party/minigames/paint/player.py` (`Painter`)
  - as faíscas do hóquei: cada uma escolhe a sua imagem: `party/minigames/hockey/renderer.py` (`SparkSprite`)
  - os ecrãs: a cada imagem, a janela chama o `update` do aberto: `party/app.py` (`update_screen`)
  - as salas e o lobby avançam no `update` dos seus ecrãs: `party/net/rooms.py` e `party/net/session.py`
  - testes: um minijogo falso, só com o estado inicial e o `update`: `tests/test_loop.py` (`FakeSimulation`)
- **Diagrama:** `update_method`
- **Legenda:** O ciclo faz sempre a mesma chamada. Cada minijogo, e cada taco dentro do hóquei, dá o seu passo.

## Update Method: no código

- **Tipo:** codigo
- **Padrão:** Update Method
- **Título:** «O ciclo só conhece o `update`»
- **Ficheiro:** `party/core/loop.py` (`Simulation` e `GameLoop._run_tick`) e `party/minigames/hockey/simulation.py` (`HockeySimulation._play`)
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
- **O problema:** os três minijogos mexem na física, nos eventos e no marcador. Se cada um mexesse nessas peças diretamente, a regra de quem ganha ficava escrita três vezes, e uma mudança na física obrigava a mexer nos três.
- **A ideia:** a base dos minijogos dá um conjunto de operações, como «junta um corpo», «avança a física» ou «dá um ponto». Cada minijogo escreve as suas regras num só método, o `_play`, usando só essas operações. Só a base mexe no mundo da física, nos eventos e no marcador; os corpos são de cada minijogo (ADR 0008).
- **No jogo:**
  - a base: oito operações e o `_play`, que cada minijogo escreve: `party/core/minigame.py` (`Minigame`) ★
  - o hóquei: corpos, física, eventos e o ponto de cada golo: `party/minigames/hockey/simulation.py` (`HockeySimulation`) ★
  - a Pinta: corpos, física, o que aterrou, eventos, o marcador em % e o fim do tempo: `party/minigames/paint/simulation.py` (`PaintSimulation`)
  - a petanca: corpos, física, o que aterrou e os pontos de cada ronda: `party/minigames/petanque/simulation.py` (`PetanqueSimulation`)
  - testes: um minijogo mínimo, com que os testes experimentam as oito operações: `tests/test_minigame.py` (`Tally`)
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
- **Porquê:** o desenho, a IA e a rede nunca veem um tick a meio. Com o anterior e o atual, o desenho mistura os dois, e o movimento fica suave a qualquer número de imagens por segundo. Custo medido: um tick do hóquei inteiro, estado novo incluído, usa no pico 712 bytes temporários, e a memória retida não cresce.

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

- **Linha 1:** no `press`, quando o Espaço desce, entre dois ticks: põe na fila `Charge`, começar a carregar. Põe a classe, ainda sem o número do tick.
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
  - testes: a tabela e a troca de ecrã: `tests/test_flow.py`; a tecla entregue ao ecrã aberto: `tests/test_app.py`; cada ecrã: `tests/test_screens_menus.py`, `tests/test_screens_match.py`, `tests/test_screens_rooms.py` e `tests/test_screens_room_match.py`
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
- **Linha 2:** o que uma tecla faz neste ecrã. Na base não faz nada; cada ecrã que reage a teclas reescreve-o.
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
  - testes: o próprio locator: `tests/test_services.py`; um áudio que só anota os sons pedidos e umas imagens de teste: `tests/doubles.py` (`RecordingAudio`, `StubImages`)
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

## Type Object: o problema

- **Tipo:** problema
- **Padrão:** Type Object
- **Título:** «Como se junta um obstáculo ao hóquei sem escrever código?»
- **O problema:** a pista do hóquei tem obstáculos: um L e duas barras. Cada tipo tem a sua forma, o seu ressalto e a sua cor. Com uma subclasse por tipo, cada obstáculo novo era código novo, e as duas barras repetiam a mesma forma e o mesmo ressalto.
- **A ideia:** o tipo passa a ser um objeto, lido dos dados. O `ObstacleType` guarda o que todos os obstáculos de um tipo partilham; cada `Obstacle` guarda só onde está e aponta para o seu tipo. Um tipo novo são umas linhas de JSON.
- **No jogo:**
  - os tipos de obstáculo e os obstáculos: `party/minigames/hockey/obstacles.py` (`ObstacleType`, `Obstacle`, `load_obstacles`) ★
  - os tipos e a pista, em dados: `party/minigames/hockey/obstacles.json`
  - a física: um corpo parado por obstáculo, com a forma e o ressalto do tipo, na partida e nas contas da IA: `party/minigames/hockey/simulation.py` (`add_arena`)
  - o desenho: o contorno e a cor do tipo: `party/minigames/hockey/renderer.py`
  - o modo de debug, que desenha as formas da física: `party/minigames/hockey/debug.py`
  - os power-ups: cada um aponta para o seu tipo, com a cor e o programa: `party/minigames/hockey/powerups.py` (`PowerUpType`)
  - testes: as duas barras têm o mesmo objeto tipo: `tests/test_hockey_obstacles.py`
- **Diagrama:** `type_object`
- **Legenda:** Cada obstáculo aparece com uma seta para o seu tipo. As duas barras apontam para o mesmo objeto.

## Type Object: no código

- **Tipo:** codigo
- **Padrão:** Type Object
- **Título:** «Cada obstáculo aponta para o seu tipo, que existe uma vez»
- **Ficheiro:** `party/minigames/hockey/obstacles.py` (`load_obstacles`)
- **No jogo:** `hockey_obstacles`: Hóquei: o L e as duas barras vêm do `obstacles.json`.

```python
class ObstacleType:
    ...
    shape: Polygon | Compound
    restitution: float
    colour: Colour
```

```python
class Obstacle:
    ...
    kind: ObstacleType
    x: float
    y: float
    angle: float
```

```python
obstacles.append(Obstacle(kinds[name], x, y, angle))
```

- **Linhas 1–4:** o tipo guarda o que todos os obstáculos desse tipo partilham: a forma que a física testa, o ressalto e a cor.
- **Linhas 5–9:** o obstáculo aponta para o seu tipo e guarda só onde está: a posição e o ângulo.
- **Linha 10:** o `load_obstacles` faz um `ObstacleType` por tipo do `obstacles.json`, no dicionário `kinds`, e dá a cada obstáculo o do seu tipo, sem cópia. As duas barras recebem o mesmo objeto.
- **Porquê:** um obstáculo novo é uma linha no JSON, e um tipo novo umas linhas, sem código novo (ADR 0017). E a forma de cada tipo calcula-se uma vez, e não uma vez por obstáculo.

## Bytecode: o problema

- **Tipo:** problema
- **Padrão:** Bytecode
- **Título:** «Como se escreve o efeito de um power-up sem escrever Python?»
- **O problema:** no hóquei, o disco apanha power-ups: um acelera-o, outro trava-o, outro acelera o taco de quem lhe bateu e outro abranda o do adversário. Com uma função Python por power-up, cada efeito novo era código novo dentro das regras, e podia mexer no que quisesse.
- **A ideia:** o efeito passa a ser dados: um programa curto, uma lista de instruções. Uma máquina virtual pequena, a VM, corre-o instrução a instrução, com uma pilha de números. A VM não sabe o que é um boost, e só mexe no jogo por uma porta estreita.
- **No jogo:**
  - a VM: as 8 instruções, o montador, que confere a pilha, e o `run`: `party/minigames/hockey/bytecode.py` (`Op`, `assemble`, `run`) ★
  - os quatro programas, `boost`, `brake`, `quick` e `freeze`: `party/minigames/hockey/powerups.json`
  - cada programa montado uma vez, ao carregar: `party/minigames/hockey/powerups.py` (`load_powerups`)
  - o disco apanha um power-up e o programa dele corre; o `_Effects` é a única porta da VM para o jogo: `party/minigames/hockey/simulation.py` (`_update_powerup`, `_Effects`)
  - testes: `tests/test_hockey_bytecode.py` e `tests/test_hockey_powerups.py`
- **Diagrama:** `bytecode`
- **Legenda:** O `boost` corre uma instrução de cada vez. A pilha guarda os números e, no fim, o disco anda 1,5 vezes mais depressa.

## Bytecode: no código

- **Tipo:** codigo
- **Padrão:** Bytecode
- **Título:** «A VM lê uma instrução de cada vez e trabalha numa pilha»
- **Ficheiro:** `party/minigames/hockey/bytecode.py` (`run`)
- **No jogo:** `hockey_powerup`: Hóquei: o disco apanha um power-up, e o programa dele corre na VM.

```python
while position < len(code):
    op = Op(int(code[position]))
    position += 1
    match op:
        ...
        case Op.MUL:
            right, left = stack.pop(), stack.pop()
            stack.append(left * right)
        ...
        case Op.SET_PUCK_VELOCITY:
            vy, vx = stack.pop(), stack.pop()
            target.set_puck_velocity(vx, vy)
```

- **Linha 1:** a VM lê o programa do princípio ao fim: um tuplo de números, um por instrução, e o `PUSH` com o seu número a seguir.
- **Linhas 2–4:** lê a instrução, passa à seguinte, e o `match` escolhe o que fazer: um caso por instrução.
- **Linhas 5–7:** o `MUL` tira dois números do topo da pilha e põe lá o produto.
- **Linhas 8–10:** o `SET_PUCK_VELOCITY` tira a velocidade da pilha e entrega-a ao alvo, o `_Effects` da simulação: a única porta da VM para o jogo.
- **Porquê:** um power-up novo é um programa no JSON, sem tocar nas regras (ADR 0018). O montador confere a pilha de cada programa ao carregar: um programa errado não chega a correr.

## Component: o problema

- **Tipo:** problema
- **Padrão:** Component
- **Título:** «Como se divide um jogador que anda, aponta e dispara?»
- **O problema:** o jogador da Pinta anda, roda a pontaria, carrega e dispara, e apanha outros tipos de disparo. Se uma só classe fizesse tudo, o `update` misturava a física, a pontaria e o disparo, e mudar o disparo obrigava a mexer no código que também move o jogador.
- **A ideia:** dividir a entidade em componentes, um por área, que não se conhecem. O `Painter` tem o corpo e três componentes: o `Movement`, o `Aim` e o `Launcher`. O seu `update` só passa a intenção a cada um, por ordem.
- **No jogo:**
  - o jogador e os três componentes: `party/minigames/paint/player.py` (`Painter`, `Movement`, `Aim`, `Launcher`) ★
  - a partida cria um `Painter` por jogador; para disparar, pede a bola ao `Launcher` e a direção ao `Aim`, e a apanha só fala com o `Launcher`: `party/minigames/paint/simulation.py` (`_shoot`, `_offer_pickup`)
  - testes: cada componente sozinho: `tests/test_paint_player.py`
- **Diagrama:** `component`
- **Legenda:** A mesma intenção chega aos três componentes, por ordem. Cada um mexe só na sua parte.

## Component: no código

- **Tipo:** codigo
- **Padrão:** Component
- **Título:** «O jogador só junta as peças, e cada componente faz a sua parte»
- **Ficheiro:** `party/minigames/paint/player.py` (`Painter.update`)
- **No jogo:** `paint_early`: Pinta, IA contra IA: cada jogador anda, roda a pontaria e dispara.

```python
self.movement: Movement = Movement(self.body, width, height)
self.aim: Aim = Aim(aim)
self.launcher: Launcher = Launcher(usual)
```

```python
def update(self, intent: PlayerIntent, dt: float) -> float | None:
    ...
    self.movement.update(intent, dt)
    self.aim.update(intent, dt)
    return self.launcher.update(intent, dt)
```

```python
def update(self, intent: PlayerIntent, dt: float) -> None:
    self.angle = _wrap(self.angle + intent.turn * AIM_SPEED * dt)
```

- **Linhas 1–3:** o jogador tem três componentes, criados com ele. Só o `Movement` recebe o corpo: é o único que mexe nele.
- **Linha 4:** o `update` do jogador corre uma vez por tick, com a intenção que os comandos escreveram.
- **Linhas 5–7:** passa a intenção a cada componente, por ordem. O `Launcher` devolve a carga do disparo deste tick, ou `None`.
- **Linhas 8–9:** um componente por dentro: o `Aim` só lê o `turn` da intenção e roda o ângulo. Não sabe do corpo nem do disparo.
- **Porquê:** cada componente testa-se sozinho, e mudar um não toca nos outros: o disparo mudou sem mexer no movimento. Não há componente de desenho nem de input: a simulação nunca desenha, e a intenção já é o input.

## Flyweight: o problema

- **Tipo:** problema
- **Padrão:** Flyweight
- **Título:** «Como é que 1200 casas de chão partilham só 3 tintas?»
- **O problema:** o chão da Pinta é uma grelha de 40 × 30 = 1200 casas, e cada uma está limpa, vermelha ou azul. Um objeto por casa, com o dono e o desenho, repetia 1200 vezes as mesmas três coisas, e o chão ainda tem de ir pela rede.
- **A ideia:** separar o que se repete do que é de cada casa. O que uma tinta tem de comum guarda-se uma vez: o dono num `Ink`, nas regras, e o ladrilho no desenho, um por tinta. Cada casa guarda só um byte: qual das três tintas tem.
- **No jogo:**
  - as três tintas, uma por byte: `party/minigames/paint/state.py` (`Ink`, `INKS`) ★
  - um ladrilho por tinta, feito uma vez e partilhado por todas as casas dessa tinta: `party/minigames/paint/renderer.py` (`ink_tile`, `use_palette`) ★
  - os pontos: uma casa pintada por cima é uma a menos para o dono da tinta que lá estava: `party/minigames/paint/simulation.py` (`_splat`) ★
  - pela rede, o chão vai em bytes: o chão todo uma vez por segundo e, no resto, só as casas que mudaram: `party/minigames/paint/codec.py` (`PaintCodec`)
  - testes: uma tinta partilhada por byte: `tests/test_paint_state.py`
- **Diagrama:** `flyweight`
- **Legenda:** Cada casa guarda só um byte. As setas levam à tinta que esse byte indica, uma das três, que existem uma vez.

## Flyweight: no código

- **Tipo:** codigo
- **Padrão:** Flyweight
- **Título:** «Cada casa guarda um byte, e o byte aponta para a tinta»
- **Ficheiro:** `party/minigames/paint/state.py` (`Ink`), `party/minigames/paint/renderer.py` (`PaintRenderer.use_palette` e `_paint_floor`) e `party/minigames/paint/simulation.py` (`PaintSimulation._splat`)
- **No jogo:** `paint_late`: Pinta, IA contra IA: o chão a encher-se de tinta.

```python
class Ink:
    ...
    byte: int
    owner: int | None
```

```python
self._tiles = tuple(ink_tile(ink.byte, palette) for ink in INKS)
```

```python
self._floor.blit(self._tiles[now], (column * CELL_SIZE, row * CELL_SIZE))
```

```python
owner = INKS[before].owner
if owner is not None:
    painted[owner] -= 1
```

- **Linhas 1–3:** a tinta: o seu byte e o dono, o lugar a quem ela dá pontos, ou `None` no chão limpo. Há três, na tabela `INKS`, uma por byte.
- **Linha 4:** o desenho faz um ladrilho por tinta, uma vez, com a cor e os salpicos.
- **Linha 5:** cada casa que mudou desenha-se com o ladrilho do seu byte. A posição vem do lugar da casa na grelha, não da tinta.
- **Linhas 6–8:** ao pintar por cima de uma casa, o byte dela diz de quem era a tinta, e esse dono perde uma casa.
- **Porquê:** o chão fica em 1200 bytes, que é o que já tinha de ir pela rede (ADR 0038), e os salpicos desenham-se uma vez por tinta, não uma vez por casa. O que é de todas as casas de uma tinta, o intrínseco, está no `Ink` e no ladrilho; o que é de cada casa, o extrínseco, é a posição, e vem da grelha. A decisão é o ADR 0042.

## Prototype: o problema

- **Tipo:** problema
- **Padrão:** Prototype
- **Título:** «Como se faz cada bola da Pinta sem calcular tudo outra vez?»
- **O problema:** há três tipos de disparo: o normal e, nas apanhas do chão, o rápido e o largo. Cada um tem o seu tempo de voo, o tamanho da bola e as direções das gotas do salpico. Calcular isto a cada bola, ou ter uma classe por tipo, repetia trabalho e código que só difere nos números.
- **A ideia:** cada tipo de disparo é um objeto modelo, um protótipo, feito uma vez a partir do `shots.json`, já com tudo calculado. Cada bola nova é uma cópia do protótipo que o jogador tem, e a cópia só muda o lugar de quem a atirou.
- **No jogo:**
  - os protótipos, feitos uma vez do ficheiro, e a cópia: `party/minigames/paint/shots.py` (`Shot`, `clone`, `load_shots`) ★
  - os três tipos, em dados: `party/minigames/paint/shots.json`
  - o `Launcher` guarda o protótipo que o jogador tem e faz cada bola a partir dele: `party/minigames/paint/player.py` (`load`, `shoot`) ★
  - o disparo, que voa e salpica conforme o seu clone, e a apanha, que troca o protótipo: `party/minigames/paint/simulation.py` (`_shoot`, `_splash`, `_offer_pickup`)
  - o desenho: o tamanho da bola, a cor da apanha e o anel de quem a tem: `party/minigames/paint/renderer.py`
  - testes: mudar um clone não mexe no protótipo: `tests/test_paint_shots.py`; o `Launcher`: `tests/test_paint_player.py`
- **Diagrama:** `prototype`
- **Legenda:** Cada bola sai como cópia do protótipo que o `Launcher` tem. Depois da apanha, as cópias passam a ser do largo.

## Prototype: no código

- **Tipo:** codigo
- **Padrão:** Prototype
- **Título:** «Cada bola é uma cópia do protótipo, com o seu lugar»
- **Ficheiro:** `party/minigames/paint/shots.py` (`Shot.clone`) e `party/minigames/paint/player.py` (`Launcher.shoot`)
- **No jogo:** `paint`: Pinta, IA contra IA: o anel à volta de um jogador é o disparo que apanhou.

```python
def clone(self, seat: int) -> "Shot":
    ...
    shot = copy.copy(self)
    shot.seat = seat
    return shot
```

```python
def load(self, prototype: Shot, seconds: float) -> None:
    ...
    self.prototype = prototype
    self._holding = seconds
def shoot(self, seat: int) -> Shot:
    ...
    return self.prototype.clone(seat)
```

- **Linhas 1–2:** o `clone` copia o protótipo com o `copy.copy`: o tempo de voo, os raios e as direções das gotas, já calculados.
- **Linhas 3–4:** a cópia só muda o lugar de quem atirou. O protótipo fica com o lugar -1, de ninguém.
- **Linhas 5–7:** a apanha dá ao `Launcher` outro protótipo, por uns segundos; depois volta o normal.
- **Linhas 8–9:** cada bola nova é um clone do protótipo que o jogador tem. O `Launcher` faz de `Spawner` da p.17, mas guarda o protótipo em vez de o receber em cada chamada.
- **Porquê:** na p.17 ainda há uma classe por monstro. Os nossos disparos só diferem nos números: são três objetos da classe `Shot`, lidos do `shots.json`, com o que custa calcular feito uma vez.

## FSM do NPC: os modos da IA do hóquei

- **Tipo:** apoio
- **Aula:** P5 · FSM · NPC (pp.2–8 e 17)
- **Título:** «Como decide a IA do hóquei o que fazer?»
- **A ideia:** está sempre num de três modos; em cada tick lê um evento, e uma tabela dá o modo seguinte.
- **Diagrama:** `fsm_hoquei`: Q, Σ e δ da IA. Um par sem regra deixa o modo como está.
- **No jogo:** `npc_modes`: IA contra IA; em baixo, o modo da IA da direita.
- **Ficheiro:** `party/minigames/hockey/ai.py` (`TRANSITIONS`, `step`)

```python
TRANSITIONS: dict[tuple[Mode, Cue], Mode] = {
    (Mode.DEFEND, Cue.PUCK_COMING): Mode.DEFEND,
    (Mode.DEFEND, Cue.PUCK_IN_REACH): Mode.ATTACK,
    (Mode.ATTACK, Cue.PUCK_AWAY): Mode.RECOVER,
    (Mode.ATTACK, Cue.PUCK_COMING): Mode.DEFEND,
    (Mode.RECOVER, Cue.PUCK_COMING): Mode.DEFEND,
    (Mode.RECOVER, Cue.PUCK_IN_REACH): Mode.ATTACK,
    (Mode.RECOVER, Cue.AT_HOME): Mode.DEFEND,
}
```

## Moore e Mealy: o que o taco faz e o que soa

- **Tipo:** apoio
- **Aula:** P5 · FSM · Moore e Mealy (pp.14–15)
- **Título:** «Onde há Moore e onde há Mealy na IA do hóquei?»
- **A ideia:** o alvo do taco depende só do modo (Moore); o som sai na transição, do modo e do evento (Mealy).
- **Diagrama:** `fsm_mealy`: de Recuperar a Defender, por «em casa» não soa; por «remate», alarme.
- **No jogo:** `npc_mealy`: um remate manda a IA defender, e soa o alarme.
- **Ficheiro:** `party/minigames/hockey/ai.py` (`OUTPUTS`, `step`, `_aim`)

```python
OUTPUTS: dict[tuple[Mode, Cue], Sound] = {
    (Mode.DEFEND, Cue.PUCK_IN_REACH): Sound.AI_ATTACK,
    (Mode.RECOVER, Cue.PUCK_IN_REACH): Sound.AI_ATTACK,
    (Mode.ATTACK, Cue.PUCK_COMING): Sound.AI_ALARM,
    (Mode.RECOVER, Cue.PUCK_COMING): Sound.AI_ALARM,
...
    target = TRANSITIONS.get((mode, cue))
    if target is not None:
        return target, OUTPUTS.get((mode, cue))
```

## Ecrãs: um DFA completo

- **Tipo:** apoio
- **Aula:** P5 · DFA · ecrãs (pp.7–10 e 16–24)
- **Título:** «Como passa o jogo de um ecrã para outro?»
- **A ideia:** cada ecrã é um estado e cada tecla ou aviso um símbolo; uma tabela dá o ecrã seguinte.
- **Diagrama:** `fsm_ecras`: os 14 ecrãs. Os 238 pares têm destino, e um teste confere-os.
- **No jogo:** `menus_dfa`: em baixo, o estado do fluxo; no fim, a pausa e o regresso.
- **Ficheiro:** `party/core/flow.py` (`TRANSITIONS`, `next_screen`, `Flow._change`)

```python
TRANSITIONS: dict[tuple[ScreenId, FlowEvent], ScreenId] = {
    (ScreenId.MAIN_MENU, FlowEvent.PLAY): ScreenId.CHOOSE_MINIGAME,
...
return TRANSITIONS.get((screen, event), screen)
...
if target is self._current:
    return
self._screens[self._current].exit()
self._current = target
self._screens[target].enter()
```

## Petanca: as três fases da ronda

- **Tipo:** apoio
- **Aula:** P5 · DFA · petanca (pp.7–8)
- **Título:** «Como sabe a petanca o que fazer em cada tick?»
- **A ideia:** a ronda está numa de três fases; só a AIMING lê as teclas, e a MOVING espera que tudo pare.
- **Diagrama:** `fsm_petanca`: largar a bola na MOVING e o U na AIMING são laços.
- **No jogo:** `petanque_phases`: em baixo, a fase da ronda.
- **Ficheiro:** `party/minigames/petanque/simulation.py` (`_play`, `_throw`, `_pass_turn`)

```python
if self._phase is Phase.AIMING:
    ...
        self._aim(intents[self._thrower], dt)
self._step_physics(dt)
...
if self._phase is Phase.MOVING and self._at_rest():
    self._pass_turn()
elif self._phase is Phase.ROUND_OVER:
    self._pause -= 1
```

## Códigos do menu: um NDFA

- **Tipo:** apoio
- **Aula:** P5 · NDFA (pp.11–13)
- **Título:** «Como reconhece o menu os códigos das cores?»
- **A ideia:** as letras seguem vários caminhos ao mesmo tempo: guarda-se o conjunto dos estados ativos.
- **Diagrama:** `fsm_ndfa`: depois do C, 4 estados ativos. O fim de um ramo aceita o código.
- **No jogo:** `codes_coral`: em baixo, os estados ativos; depois, a Pinta com as cores CORAL.
- **Ficheiro:** `party/core/codes.py` (`build_transitions`, `CodeRecogniser.read`)

```python
table: dict[tuple[CodeState, str], frozenset[CodeState]] = {
    (START, symbol): frozenset({START} | {CodeState(code, 1) for code in words if code[0] == symbol})
    for symbol in ALPHABET
}
for code in words:
    for matched in range(1, len(code)):
        table[(CodeState(code, matched), code[matched])] = frozenset({CodeState(code, matched + 1)})
...
self._active = frozenset().union(*(self._table.get((state, symbol), frozenset()) for state in self._active))
return tuple(code for code in self._codes if CodeState(code, len(code)) in self._active)
```

## Newton: o impulso no choque

- **Tipo:** apoio
- **Aula:** P6 · Física · leis de Newton (p.2)
- **Título:** «Porque é que o disco ressalta e o taco quase não se mexe?»
- **A ideia:** no choque, os dois levam o mesmo impulso J em sentidos opostos; cada um muda J/m, e o disco pesa 1/10.
- **Diagrama:** `fis_impulso`: as massas e o ressalto do hóquei. A parede tem 1/m = 0.
- **No jogo:** `physics_newton`: com o F3, a linha azul-clara é a velocidade do disco.
- **Ficheiro:** `party/physics/world.py` (`_resolve`, `_apply_friction`)

```python
closing_speed = (b.vx - a.vx) * normal_x + (b.vy - a.vy) * normal_y
if closing_speed < 0.0:
    restitution = min(a.restitution, b.restitution)
    impulse = -(1.0 + restitution) * closing_speed / inverse_total
    a.vx -= impulse * inverse_a * normal_x
    a.vy -= impulse * inverse_a * normal_y
    b.vx += impulse * inverse_b * normal_x
    b.vy += impulse * inverse_b * normal_y
```

## Broad e narrow phase: só os pares perto

- **Tipo:** apoio
- **Aula:** P6 · Física · broad e narrow phase (pp.4–9)
- **Título:** «Como encontra a física os choques sem testar tudo com tudo?»
- **A ideia:** a broad phase guarda os pares na mesma célula com as caixas sobrepostas; a narrow confirma cada um.
- **Diagrama:** `fis_fases`: 8 peças são 28 pares; seguem só 3: mesma célula, caixas sobrepostas.
- **No jogo:** `physics_broad`: com o F3, as caixas a laranja e as células ocupadas.
- **Ficheiro:** `party/physics/world.py` (`_find_contacts`, `_fill_grid`), `party/physics/broadphase.py` (`UniformGrid.find_pairs`) e `party/physics/collision.py` (`collide`)

```python
count = self._fill_grid(0.0)
grid, grounded = self._grid, self._grounded
first, second = grid.first, grid.second
for k in range(count):
    a, b = bodies[grounded[first[k]]], bodies[grounded[second[k]]]
    if a.is_static and b.is_static:
        continue
    hit = collide(a, b)
    if hit is not None:
        contacts.append(Contact(a, b, *hit))
```

## SAT: o eixo que separa

- **Tipo:** apoio
- **Aula:** P6 · Física · SAT (pp.13–15)
- **Título:** «Como sabe a física se dois polígonos se tocam?»
- **A ideia:** dois convexos estão separados se as sombras num eixo não se sobrepõem; chega testar as normais.
- **Diagrama:** `fis_sat`: a tocar, a menor sobreposição dá a normal e a profundidade.
- **No jogo:** `physics_sat`: a rosa, os eixos do SAT. Não corre: tudo o que se mexe é redondo.
- **Ficheiro:** `party/physics/collision.py` (`_polygon_polygon`, `_least_overlap`)

```python
for i in range(count):
    ax, ay = points[i]
    bx, by = points[(i + 1) % count]
    edge_x, edge_y = bx - ax, by - ay
    ...
    owner_low, owner_high = _project(owner, owner_polygon, owner_cos, owner_sin, axis_x, axis_y)
    other_low, other_high = _project(other, other_polygon, other_cos, other_sin, axis_x, axis_y)
    overlap = min(owner_high, other_high) - max(owner_low, other_low)
    if overlap <= 0.0:
        return None
```

## Convex hull: o L em dois convexos

- **Tipo:** apoio
- **Aula:** P6 · Física · convexo e côncavo (pp.10–12)
- **Título:** «Como bate o disco num obstáculo côncavo?»
- **A ideia:** o L é côncavo: testa-se primeiro o hull, que é rápido, e só se ele tocar as duas partes.
- **Diagrama:** `fis_hull`: cortado no canto de dentro, o L dá dois retângulos.
- **No jogo:** `physics_hull`: com o F3, o hull a amarelo; o disco bate na ponta e no canto.
- **Ficheiro:** `party/physics/collision.py` (`_compound`) e `party/physics/concave.py` (`convex_hull`, `convex_parts`)

```python
if _shapes(body, compound.hull, other, other_shape) is None:
    return None
deepest: Hit | None = None
for part in compound.parts:
    hit = _shapes(body, part, other, other_shape)
    if hit is not None and (deepest is None or hit[2] > deepest[2]):
        deepest = hit
return deepest
```

## GJK: a distância da bola à pedra

- **Tipo:** apoio
- **Aula:** P6 · Física · GJK (p.16)
- **Título:** «Como sabe a física se a bola toca na pedra?»
- **A ideia:** mede a distância do centro da bola à pedra; se for menor do que o raio, tocam-se.
- **Diagrama:** `fis_gjk`: o simplex aproxima-se da origem só com pontos de suporte.
- **No jogo:** `physics_gjk`: a bola vermelha, empurrada contra a pedra, para nela.
- **Ficheiro:** `party/physics/gjk.py` (`gjk`, `gjk_point`) e `party/physics/collision.py` (`_polygon_circle`)

```python
vx, vy = support(1.0, 0.0)
simplex: list[Point] = [(vx, vy)]
for _ in range(MAX_ITERATIONS):
    squared = vx * vx + vy * vy
    ...
    wx, wy = support(-vx, -vy)
    if squared - (vx * wx + vy * wy) <= TOLERANCE * squared:
        return math.sqrt(squared), (vx, vy)
    simplex.append((wx, wy))
    nearest = _reduce(simplex)
```

## Time of impact: o disco não atravessa a barra

- **Tipo:** apoio
- **Aula:** P6 · Física · deteção contínua (pp.17–18)
- **Título:** «Porque é que o disco rápido não atravessa uma barra fina?»
- **A ideia:** um círculo rápido só anda até ao instante em que toca: avança distância/velocidade e mede outra vez.
- **Diagrama:** `fis_toi`: aos passos, atravessava; com o avanço conservador, para no choque.
- **No jogo:** `physics_toi`: com o F3, o disco rápido bate nas barras finas e ressalta.
- **Ficheiro:** `party/physics/world.py` (`_impact`) e `party/physics/collision.py` (`time_of_impact`, `_impact`)

```python
impact = time_of_impact(body, shape.radius, other, dt)
...
moment = 0.0
for _ in range(MAX_TOI_ITERATIONS):
    moment += distance / speed
    if moment >= dt:
        return None
    ...
    if distance <= TOI_TOLERANCE:
        break
```

## Balística: o voo em arco

- **Tipo:** apoio
- **Aula:** Ficha da UC · Física · balística
- **Título:** «Como cai a bola exatamente onde a sombra dizia?»
- **A ideia:** no ar, a altura só sente a gravidade, uma aceleração constante, e a fórmula exata vale em qualquer passo.
- **Diagrama:** `fis_arco`: com o Euler semi-implícito, caía um tick antes, 5 px ao lado.
- **No jogo:** `physics_arc`: na Pinta, as bolas sobem e descem por cima da sombra.
- **Ficheiro:** `party/physics/world.py` (`_fly`, `time_to_land`)

```python
gravity = self._gravity
time = time_to_land(body.z, body.vz, gravity)
if time > dt:
    z = body.z + (body.vz - gravity * dt / 2) * dt
    if z > 0.0:
        body.z = z
        body.vz -= gravity * dt
        return dt
...
return (vz + math.sqrt(vz * vz + 2.0 * gravity * z)) / gravity
```

## Rede: quem corre o jogo

- **Tipo:** apoio
- **Aula:** P8 · Rede · autoridade (Expanded p.30)
- **Título:** «Numa partida em rede, quem corre o jogo?»
- **A ideia:** só o PC que criou a sala corre o jogo; o outro manda as teclas e desenha os estados que recebe.
- **Diagrama:** `rede_autoridade`: o convidado propõe, o anfitrião decide. Um `Move` fora de [-1, 1] vai fora.
- **No jogo:** `net_match`: os dois lados no mesmo PC, por loopback, gravados do jogo.
- **Ficheiro:** `party/net/remote_match.py` (`HostMatch.advance`) e `party/matches.py` (`room_match`)

```python
self._loop: GameLoop[S] = GameLoop(simulation, (keyboard, self._guest), FixedStep())
...
received = self._port.receive()
for datagram in received:
    self._guest.receive(datagram)
...
ticks = self._loop.advance(frame_ns)
for state in self._loop.frame_states:
    self._port.send(self._sender.datagram(state))
```

## Rede: salas por multicast

- **Tipo:** apoio
- **Aula:** P8 · Rede · multicast (pp.4, 10 e 13)
- **Título:** «Como aparece a sala sem escrever IPs?»
- **A ideia:** o anfitrião anuncia a sala a um grupo multicast; quem procura entrou no grupo e lê o IP na origem do pacote.
- **Diagrama:** `rede_multicast`: o grupo 239.255.42.99. Com TTL 1, o anúncio não passa do router.
- **No jogo:** `net_rooms`: o «Procurar sala» do convidado.
- **Ficheiro:** `party/net/rooms.py` (`RoomAnnouncer`, `RoomFinder`) e `party/screens/rooms.py` (`FindRoomScreen`)

```python
sock.setsockopt(socket.IPPROTO_IP, socket.IP_MULTICAST_TTL, TTL)
...
self._sock.sendto(self._datagram, (GROUP, PORT))
...
sock.bind(("", PORT))
...
sock.setsockopt(socket.IPPROTO_IP, socket.IP_ADD_MEMBERSHIP, group + interface)
...
size, (ip, _) = self._sock.recvfrom_into(self._buffer)
```

## Rede: o lobby e os lançamentos por TCP

- **Tipo:** apoio
- **Aula:** P8 · Rede · TCP (pp.11 e 14–17; Expanded p.25)
- **Título:** «O que vai por TCP, e porquê?»
- **A ideia:** o que tem de chegar uma vez e pela ordem vai por TCP: o lobby e o lançamento da petanca.
- **Diagrama:** `rede_tcp`: as mensagens do lobby e o `Throw` da petanca, com os bytes.
- **No jogo:** `net_throw`: o convidado (azul) lança duas vezes, cada uma num `Throw`.
- **Ficheiro:** `party/net/lobby.py` (`MessageReader.feed`), `party/net/link.py` (`TcpLink`) e `party/minigames/petanque/room.py` (`ThrowSender`)

```python
pending += data
messages: list[Message] = []
offset = 0
while offset < len(pending):
    size = message_size(pending[offset])
    if len(pending) - offset < size:
        break  # the rest of this message comes in a later recv
    messages.append(unpack_from(pending, offset))
    offset += size
del pending[:offset]
```

## Rede: comandos por UDP, repetidos

- **Tipo:** apoio
- **Aula:** P8 · Rede · UDP (pp.11 e 20; Expanded p.3)
- **Título:** «O que vai por UDP, e se um pacote se perder?»
- **A ideia:** as teclas vão por UDP; cada pacote repete os toques do último segundo, e o anfitrião só aceita ticks novos.
- **Diagrama:** `rede_udp`: perde-se o pacote do tick 41, e o `Release` chega no do 42.
- **No jogo:** `net_commands_lost`: 30% dos pacotes do convidado perdidos de propósito.
- **Ficheiro:** `party/net/remote_commands.py` (`CommandSender.datagram`) e `party/core/commands.py` (`Move`)

```python
RESEND_TICKS: int = TICK_RATE
...
for _, packed in self._recent:
    parts.append(packed)
...
floor = self._newest_tick
for command in unpacked:
    if command.tick > floor:
        self._commands.append(command)
```

## Rede: interpolação no convidado

- **Tipo:** apoio
- **Aula:** P8 · Rede · interpolação (Expanded p.33)
- **Título:** «Porque é que o disco não salta no convidado?»
- **A ideia:** o convidado desenha 3 ticks atrás do estado mais novo, entre dois estados, por isso um estado perdido não se vê.
- **Diagrama:** `rede_interpolacao`: o estado 6 perdeu-se; o disco vai do 5 ao 7 sem saltar.
- **No jogo:** `net_states_lost`: 20% dos estados deitados fora de propósito. O disco do convidado não salta.
- **Ficheiro:** `party/net/remote_state.py` (`RemoteStates.frame`) e `party/core/interpolation.py` (`lerp`)

```python
PLAYOUT_DELAY_TICKS: int = 3
...
first = buffer[0]
if len(buffer) == 1 or first.tick > self._playout:
    return first, first, 0.0
second = buffer[1]
drawn = self._playout + alpha * self._rate
return first, second, (drawn - first.tick) / (second.tick - first.tick)
```

## Rede: o chão da Pinta abaixo do MTU

- **Tipo:** apoio
- **Aula:** P8 · Rede · MTU e diferenças (pp.7 e 20)
- **Título:** «Como cabe o chão da Pinta num pacote?»
- **A ideia:** vão só as casas que mudaram nos últimos 8 ticks, e o chão inteiro a cada segundo: ~300 bytes em vez de 1468.
- **Diagrama:** `rede_pinta`: em ponto pequeno; o do jogo tem 40 × 30 casas. Os bytes são medidos.
- **No jogo:** `net_paint_floor`: 30% dos pacotes perdidos de propósito. Os dois chãos ficam iguais.
- **Ficheiro:** `party/minigames/paint/codec.py` (`PaintCodec.encode`) e `party/minigames/paint/state.py` (`PaintState`)

```python
MAX_UDP_PAYLOAD: int = 1472
MAX_PAYLOAD: int = MAX_UDP_PAYLOAD - MATCH_HEADER.size
REPEAT_TICKS: int = 8
KEYFRAME_TICKS: int = 60
...
    return _KIND.pack(KEYFRAME) + head + floor
changes = b"".join(_CHANGE.pack(cell, floor[cell]) for cell in cells)
return _KIND.pack(CHANGES) + head + _COUNT.pack(len(cells)) + changes
```

## NPC do hóquei: prever o disco

- **Tipo:** apoio
- **Aula:** P10 · IA · NPC (pp.4–5)
- **Título:** «Como sabe a IA do hóquei onde defender?»
- **A ideia:** corre a física do jogo num mundo à parte, só com o disco, e põe o taco onde ele vai cruzar.
- **Diagrama:** `ia_hoquei`: a amarelo, o caminho que a IA simulou. O taco chega primeiro.
- **No jogo:** `hockey_obstacles`: IA contra IA, gravado do jogo.
- **Ficheiro:** `party/minigames/hockey/ai.py` (`LookAhead.crossing_y`), `party/physics/world.py` (`PhysicsWorld.step`) e `party/minigames/hockey/simulation.py` (`add_arena`)

```python
def crossing_y(self, puck: PuckState, line_x: float, toward: float) -> float | None:
    body = self._puck
    body.x, body.y, body.vx, body.vy = puck.x, puck.y, puck.vx, puck.vy
    for _ in range(LOOK_AHEAD_STEPS):
        self._world.step(STEP)
        if (body.x - line_x) * toward >= 0:
            return body.y
    return None
```

## PCG: a arena da Pinta

- **Tipo:** apoio
- **Aula:** P10 · IA · PCG (p.6)
- **Título:** «Porque é que cada partida da Pinta tem outra arena?»
- **A ideia:** números ao calhas, a partir de uma semente, põem três blocos à esquerda e espelham-nos na direita.
- **Diagrama:** `ia_pcg`: as sementes 1 a 8, gravadas do jogo. A tracejado, o espelho.
- **No jogo:** `pcg_arenas`: três partidas seguidas contra a IA, três arenas.
- **Ficheiro:** `party/minigames/paint/arena.py` (`generate_arena`) e `party/matches.py` (`paint_against_ai`)

```python
chance = random.Random(seed)
for _ in range(MAX_TRIES):
    ...
    column = chance.randint(MIN_GAP, HALF_COLUMNS - MIN_GAP // 2 - width)
    row = chance.randint(MIN_GAP, ROWS - MIN_GAP - height)
    block = Block(column, row, width, height)
    if _clear(block) and all(block.apart_from(kept) for kept in left):
        left.append(block)
blocks = tuple(left) + tuple(block.mirrored() for block in left)
```

## A*: a IA da Pinta contorna os blocos

- **Tipo:** apoio
- **Aula:** P10 · IA · A* (p.13)
- **Título:** «Como contorna a IA da Pinta os blocos?»
- **A ideia:** tira sempre da fila a casa com menor f = g + h; como h nunca exagera, o caminho é o mais curto.
- **Diagrama:** `ia_astar`: em ponto pequeno. No jogo, o A* tira 36 casas da fila; o Dijkstra, 1091.
- **No jogo:** `astar_path`: com o F3, a linha até ao alvo é o caminho do A*.
- **Ficheiro:** `party/minigames/paint/pathfinding.py` (`find_path`) e `party/minigames/paint/ai.py` (`PaintAI`)

```python
while frontier:
    _f, cost, cell = heapq.heappop(frontier)
    ...
    for d_row, d_column in STEPS:
        ...
        step_cost = cost + (DIAGONAL if diagonal else STRAIGHT)
        if step_cost < best.get(nxt, math.inf):
            best[nxt] = step_cost
            came_from[nxt] = cell
            heapq.heappush(frontier, (step_cost + octile(nxt, goal), step_cost, nxt))
```

## MINIMAX: a petanca média e difícil

- **Tipo:** apoio
- **Aula:** P10 · IA · MINIMAX (pp.9–11)
- **Título:** «Como escolhem a petanca média e a difícil?»
- **A ideia:** experimenta 9 ou 10 lançamentos na física do jogo; o difícil vê também o seguinte (MIN, se for do outro).
- **Diagrama:** `ia_minimax`: valores inventados. No jogo, o difícil ganha 8–2 ao médio.
- **No jogo:** `minimax_shot`: o difícil (vermelho) tira a bola azul do pé do bolim.
- **Ficheiro:** `party/minigames/petanque/search.py` (`minimax`) e `party/matches.py` (`petanque_levels`)

```python
if depth == 0 or table.thrower is None:
    return evaluate(table, seat)
values: list[float] = []
after = table
for throw in throws(table, look.inverse):
    after = yield from look.throw(table, throw)
    if not voids(after):
        values.append((yield from minimax(look, after, seat, depth - 1)))
...
return max(values) if table.thrower == seat else min(values)
```

## MCTS: a petanca fácil

- **Tipo:** apoio
- **Aula:** P10 · IA · MCTS (pp.12 e 15)
- **Título:** «Como escolhe a petanca fácil?»
- **A ideia:** joga o resto da ronda ao calhas muitas vezes, numa árvore, e escolhe o lançamento mais visitado.
- **Diagrama:** `ia_mcts`: uma volta, as quatro fases. Contagens inventadas, em vitórias/visitas.
- **No jogo:** `mcts_search`: com o F3, os pontos tentados e o anel no escolhido.
- **Ficheiro:** `party/minigames/petanque/mcts.py` (`grow`) e `party/minigames/petanque/renderer.py` (`PetanqueRenderer._draw_targets`)

```python
for _ in range(iterations):
    leaf, path = root, [root]
    ...
    end = leaf.table
    while end.thrower is not None:
        end = yield from look.throw(end, random_throw(end, chance, look.inverse))
    value = reward(end, seat)
    for visited in path:
        visited.visits += 1
        visited.total += value
```

## Rede neuronal: a mira e a força da petanca

- **Tipo:** apoio
- **Aula:** P10 · IA · rede neuronal (p.14)
- **Título:** «Com que mira e força se lança, para a bola parar ali?»
- **A ideia:** uma rede 2-12-12-2, treinada com 3000 lançamentos simulados, dá a mira e a força para a bola parar ali.
- **Diagrama:** `ia_rede`: o brilho dos neurónios é um desenho, e não os pesos treinados.
- **No jogo:** `net_aim`: a IA roda, carrega e larga; a bola para no anel que a procura escolheu.
- **Ficheiro:** `party/minigames/petanque/net.py` (`NeuralNet._activations`) e `party/minigames/petanque/net.json`

```python
def _activations(self, inputs: Sequence[float]) -> list[list[float]]:
    values = [list(inputs)]
    last = len(self._weights) - 1
    for index, (weights, biases) in enumerate(zip(self._weights, self._biases)):
        before = values[-1]
        sums = [sum(w * x for w, x in zip(row, before)) + bias for row, bias in zip(weights, biases)]
        values.append(sums if index == last else [math.tanh(total) for total in sums])
    return values
```
