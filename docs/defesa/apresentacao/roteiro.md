# Roteiro da defesa: onde está cada tópico

**Em resumo:** o guia dos dois para a parte da defesa em que se mostra o código. Para cada tópico da matéria diz o que dizer, o que abrir e todos os sítios do jogo onde ele está, com a linha. A explicação completa de cada tópico está no ficheiro da aula, ligado no fim de cada um.

## Como se usa

- **A defesa, 30 min:** primeiro os 5 slides de abertura, até 4 min; depois joga-se ([`visita/01_jogar.md`](visita/01_jogar.md)); depois o código, com o docente a perguntar. Este ficheiro guia a terceira parte e não se projeta.
- **Quando o docente pergunta por um tópico:** procura-se aqui o nome (Ctrl+F) ou no índice, diz-se o «Dizer», abre-se o «Abrir» e mostra-se o código. O «Como se muda» diz-se antes de ele perguntar: mostra que se conhece o mecanismo, não só o sítio.
- **Abrir um ficheiro numa linha, no VS Code:** Ctrl+P, escreve-se o nome com a linha (`commands.py:50`) e Enter.
- **Achar um tópico no código sem este ficheiro:** as docstrings dizem o padrão e a aula. Ctrl+Shift+F por `(P4` dá todos os padrões; por `MINIMAX (P10`, o MINIMAX.
- **Slides de apoio:** só quando a explicação não chega. Cada tópico diz o seu. No modo de apresentação, escreve-se o número do slide e Enter.
- **Se o docente deixar escolher:** segue-se a ordem da visita guiada ([`visita/README.md`](visita/README.md)): as pastas, um tick, os ecrãs, os três minijogos, a rede e a física.
- **As linhas** são as da `main` em `bba407a`, conferidas com um script. O código não muda até à defesa.

## Índice

Pela ordem do ficheiro. O «Abrir» é o primeiro sítio a mostrar; o resto está no tópico.

| Tópico | Aula | Abrir |
|---|---|---|
| Game Loop | P4 p.24 | `party/app.py:296` `flow.finished` |
| Command | P4 pp.3–7 | `party/core/commands.py:50` `Command` |
| Desfazer | P4 p.7 | `party/minigames/petanque/simulation.py:316` `_history` |
| Update Method | P4 pp.25–26 | `party/core/loop.py:69` `Simulation` |
| Subclass Sandbox | P4 pp.28–29 | `party/core/minigame.py:16` `Minigame` |
| Double Buffer | P4 p.23 | `party/app.py:302` `flip` |
| Event Queue | P4 pp.34–35 | `party/core/keyboard.py:73` `press` |
| Observer | P4 pp.12–14 | `party/core/events.py:19` `GameEvents` |
| State | P4 pp.20–22 | `party/screens/screen.py:36` `Screen` |
| Service Locator | P4 pp.36–37 | `party/core/services.py:91` `ServiceLocator` |
| Singleton | P4 pp.18–19 | `party/core/services.py:124` `services` |
| Type Object | P4 pp.30–31 | `party/minigames/hockey/obstacles.py:16` `ObstacleType` |
| Bytecode | P4 p.27 | `party/minigames/hockey/bytecode.py:8` `Op` |
| Component | P4 pp.32–33 | `party/minigames/paint/player.py:129` `Painter` |
| Flyweight | P4 pp.8–11 | `party/minigames/paint/state.py:38` `Ink` |
| Prototype | P4 pp.15–17 | `party/minigames/paint/shots.py:22` `Shot` |
| FSM do NPC (IA do hóquei) | P5 pp.2–8, 16–27 | `party/minigames/hockey/ai.py:78` `TRANSITIONS` |
| Moore e Mealy | P5 pp.14–15 | `party/minigames/hockey/ai.py:89` `OUTPUTS` |
| Os ecrãs: um DFA | P5 pp.7–10, 16–24 | `party/core/flow.py:56` `TRANSITIONS` |
| A ronda da petanca: um DFA | P5 pp.7–8, 14–15 | `party/minigames/petanque/simulation.py:278` `_play` |
| Os códigos do menu: um NDFA | P5 pp.11–13 | `party/core/codes.py:80` `read` |
| Newton, atrito e impulso | P6 p.2 | `party/physics/world.py:198` `_resolve` |
| Broad phase: AABB e grelha | P6 pp.4–8 | `party/physics/broadphase.py:124` `find_pairs` |
| Narrow phase | P6 p.9 | `party/physics/collision.py:23` `_shapes` |
| SAT | P6 pp.13–15 | `party/physics/collision.py:142` `_polygon_polygon` |
| Convexo, côncavo, hull e decomposição | P6 pp.10–12 | `party/physics/collision.py:39` `_compound` |
| GJK | P6 p.16 | `party/physics/gjk.py:72` `gjk` |
| Deteção contínua e time of impact | P6 pp.17–18 | `party/physics/world.py:133` `_impact` |
| Balística e gravidade: o voo em arco | ficha da UC | `party/physics/world.py:91` `_fly` |
| Produtor, evento e handler | P7 pp.2–5 | `party/core/events.py:92` `watch` |
| Entrega em fila, e em que frame | P7 pp.6–7, 12–13 | `party/app.py:297` `deliver_events` |
| Eventos próprios no pygame | P7 pp.16–20 | `party/core/events.py:12` `GOAL_SCORED` |
| A vida de um listener | P7 pp.24–26 | `party/screens/match.py:114` `subscribe` |
| Salas por multicast | P8 pp.4, 10, 13 e 18–20 | `party/net/rooms.py:123` `RoomAnnouncer` |
| Protocolo binário com `struct` | P8 p.20 | `party/core/commands.py:13` `_HEADER` |
| Lobby por TCP | P8 pp.11 e 14–17; Expanded | `party/net/lobby.py:457` `HostLobby` |
| Comandos por UDP, repetidos | P8 pp.11 e 20; Expanded p.3 | `party/net/remote_commands.py:35` `datagram` |
| Estado por UDP e interpolação | P8 pp.11 e 20; Expanded pp.31–33 | `party/net/remote_state.py:89` `RemoteStates` |
| A Pinta em rede: diferenças e MTU | P8 pp.7 e 20; Expanded p.40 | `party/minigames/paint/codec.py:28` `PaintCodec` |
| Partida em rede: autoridade, previsão, batota | P8 p.11; Expanded | `party/net/remote_match.py:73` `GameLoop` |
| A petanca em rede: lançamentos por TCP | P8 pp.11, 14–17 e 20 | `party/minigames/petanque/room.py:10` `ThrowSender` |
| Scene graph | P9 p.16 | `party/ui/node.py:12` `Node` |
| ECS e data oriented design | P9 pp.7–8 | `party/minigames/paint/drops.py:11` `Drops` |
| Subsistemas e dependências | P9 pp.4–6 e 9–16 | `party/app.py:250` `run` |
| NPC do hóquei: prevê o disco | P10 pp.4–5 | `party/minigames/hockey/ai.py:115` `LookAhead` |
| NPC simples da petanca | P10 pp.4–5 | `party/minigames/petanque/ai.py:39` `charge_for` |
| PCG: a arena da Pinta | P10 p.6 | `party/minigames/paint/arena.py:87` `generate_arena` |
| A* | P10 p.13 | `party/minigames/paint/pathfinding.py:33` `find_path` |
| Agente, árvore de jogo e MINIMAX | P10 pp.9–11 | `party/minigames/petanque/search.py:168` `minimax` |
| MCTS | P10 pp.12 e 15 | `party/minigames/petanque/mcts.py:111` `grow` |
| Rede neuronal | P10 p.14 | `party/minigames/petanque/net.py:78` `_activations` |
| OOP | P3 pp.2–12 | `party/ui/node.py:12` `Node` |
| Hardware | P2 pp.5–7, 9, 11 | `party/core/loop.py:11` `TICK_RATE` |
| Engines e bibliotecas | P11 pp.2–10, 14 | `requirements.txt` |
| Multimédia: som, imagens e animação | ficha; PyGame 101 pp.5–9 e 14 | `party/core/mixer_audio.py:34` `MixerAudio` |

## P4 Padrões

Os 15 padrões e o desfazer, pela ordem do deck: o caminho de uma tecla primeiro, os padrões de um só minijogo no fim. Cada um tem dois slides de apoio, «o problema» e «no código».

### Game Loop (P4 p.24)

- **Dizer:** «O jogo corre numa volta sem fim: ler as teclas, avançar as regras, desenhar. As regras avançam sempre em ticks de 1/60 s, seja qual for a velocidade do PC: o tempo real vai para um acumulador e sai em fatias fixas. É o Game Loop, com passo fixo.»
- **Abrir:** `party/app.py:296` `while not flow.finished`: ler, `update_screen`, desenhar, `flip`, `clock.tick`. Depois `party/core/loop.py:16` `FixedStep`, com o `advance` na 47 e o acumulador nas 53–54.
- **Todos os sítios:**
  - `party/app.py:250` `run`: arranca tudo e corre o ciclo da janela.
  - `party/app.py:296` `while not flow.finished`: uma volta por imagem, até sair.
  - `party/app.py:297` `deliver_events`: tira os eventos do pygame sem esperar.
  - `party/app.py:298-299` `update_screen`: dá ao ecrã aberto o tempo que passou.
  - `party/app.py:301-303` `flip`: desenha, mostra e limita os FPS com `clock.tick`.
  - `party/app.py:60` `MAX_FPS`: o teto do desenho sem vsync, 120.
  - `party/core/loop.py:11` `TICK_RATE`: 60 ticks por segundo.
  - `party/core/loop.py:13` `MAX_FRAME_NS`: no máximo 0,25 s por frame, contra a espiral da morte.
  - `party/core/loop.py:16` `FixedStep`: o acumulador; `advance` na 47 soma o tempo e tira os ticks com `divmod`.
  - `party/core/loop.py:39` `alpha`: a fração do tick seguinte, para desenhar entre dois estados.
  - `party/core/loop.py:82` `GameLoop`: o ciclo de uma partida; `advance` na 125 corre os ticks do frame, `_run_tick` na 144 faz um tick.
  - `party/matches.py:41` `hockey_against_ai`, e as da Pinta (46) e da petanca (54): montam o `GameLoop` contra a IA.
  - `party/screens/match.py:133` `update`: o ecrã da partida chama o `loop.advance` (138).
  - `party/net/remote_match.py:55` `HostMatch`: o anfitrião cria o `GameLoop` (73) e avança-o.
  - `party/net/remote_match.py:118` `GuestMatch`: o convidado só conta ticks com um `FixedStep` (140) e não simula.
  - `party/screens/room_match.py:229` `update`: a partida em rede avança (241).
  - `party/__main__.py:15` `SMOKE_MIN_TICK_RATIO`: o smoke test exige 90% dos ticks.
- **Como se muda:** o ritmo das regras é o `TICK_RATE` (`party/core/loop.py:11`); o teto do desenho é o `MAX_FPS` (`party/app.py:60`).
- **Porquê assim:** passo fixo, para a física não depender dos FPS. O passo variável (o dt de cada frame) ficou de lado: num PC lento, simulava outra coisa.
- **Perguntas:**
  - *Porquê passo fixo?* Para a física não depender dos FPS: com passo variável, um PC lento simula outra coisa.
  - *O que é o acumulador?* O tempo real ainda por simular. Cada frame junta o seu, o loop tira fatias de 1/60 s, e o resto fica para o frame seguinte.
- **Slides:** 10 e 11: «Game Loop: o problema» e «Game Loop: no código».
- **Mais:** [`p04_padroes.md`](../p04_padroes.md), «Game Loop».

### Command (P4 pp.3–7)

- **Dizer:** «O teclado, a IA e o outro PC dão ao jogo os mesmos objetos: mexer, rodar, carregar, largar. O ciclo executa-os sem saber de onde vêm, e por isso o minijogo não sabe quem joga. É o Command; o recetor é a intenção do jogador.»
- **Abrir:** `party/core/commands.py:50` `Command`, com o `execute` abstrato na 66 e o `Move` na 75. Depois `party/core/loop.py:146-148`, onde o tick pede o `poll` a cada controlador e faz `command.execute(intent)`.
- **Todos os sítios:**
  - `party/core/commands.py:17` `PlayerIntent`: o recetor, o que o jogador quer agora.
  - `party/core/commands.py:38` `clear_edges`: apaga o `released` e o `undo` depois do tick.
  - `party/core/commands.py:50` `Command`: a base, com `execute` (66) e `pack` (69), a forma em bytes para a rede.
  - `party/core/commands.py:75` `Move`, e na 94 o `Aim`, na 110 o `Charge`, na 121 o `Release`, na 133 o `Neutral` e na 145 o `Undo`: os seis comandos.
  - `party/core/commands.py:160` `unpack_command`: de bytes para comando, com a tabela `COMMAND_TYPES` (156).
  - `party/core/controller.py:9` `Controller`: o contrato de quem dá comandos, só o `poll` (13).
  - `party/core/keyboard.py:44` `KeyboardController`: o `poll` (115) só manda `Move` quando a direção muda.
  - `party/core/keyboard.py:95` `let_go`: esvazia a fila e põe um `Neutral`, na pausa ou quando a janela perde o foco.
  - `party/minigames/hockey/ai.py:156` `HockeyAI`: a IA do hóquei dá um `Move` no `poll` (204).
  - `party/minigames/paint/ai.py:55` `PaintAI`: a IA da Pinta, `poll` na 88.
  - `party/minigames/petanque/ai.py:91` `PetanqueAI`: a IA da petanca, `poll` na 114.
  - `party/net/remote_commands.py:16` `CommandSender`: o convidado manda os seus comandos em bytes.
  - `party/net/remote_commands.py:75` `NetworkController`: no anfitrião, o convidado é um controlador como os outros (`poll` na 102).
  - `party/minigames/petanque/room.py:10` `ThrowSender`: embrulha o teclado do convidado e manda também o lançamento por TCP.
- **Como se muda:** um comando novo é uma subclasse de `Command` em `party/core/commands.py` e uma entrada no `COMMAND_TYPES`. As teclas estão no `KeyBindings` (`party/core/keyboard.py:18` `KeyBindings`).
- **Porquê assim:** o recetor é a intenção, não o ator, para o comando não depender da física. Ficou de lado o minijogo ler as teclas, que o prendia ao teclado.
- **Perguntas:**
  - *Que problema resolve aqui?* Há três fontes de comandos (teclado, IA, rede) e um só minijogo, que não tem de saber de onde vem cada pedido.
  - *Porque é que o teclado não manda um `Move` em cada tick?* A intenção guarda o último; mandar só quando muda dá o mesmo resultado, com menos objetos e menos mensagens na rede.
- **Slides:** 12 e 13: «Command: o problema» e «Command: no código».
- **Mais:** [`p04_padroes.md`](../p04_padroes.md), «Command».

### Desfazer (P4 p.7)

- **Dizer:** «Na petanca contra a IA, o U desfaz o meu último lançamento e também a resposta da IA. Antes de cada lançamento guarda-se a mesa toda; desfazer é repor a última mesa minha. É o undo do Command, feito guardando o estado, e não com um `undo()` em cada comando.»
- **Abrir:** `party/minigames/petanque/simulation.py:316`, no `_aim`, o `self._history.append(self.table())`; depois `party/minigames/petanque/simulation.py:347` `_undo`.
- **Todos os sítios:**
  - `party/core/keyboard.py:29` `undo`: a tecla, o U.
  - `party/core/keyboard.py:79` `Undo`: o `press` põe-no na fila.
  - `party/core/commands.py:145` `Undo`: o `execute` só faz `intent.undo = True`.
  - `party/core/commands.py:27` `undo`: o campo da intenção dura um tick; o `clear_edges` apaga-o.
  - `party/minigames/petanque/simulation.py:115` `Table`: a mesa parada, imutável, que é o que se guarda.
  - `party/minigames/petanque/simulation.py:195` `_history`: a pilha de mesas.
  - `party/minigames/petanque/simulation.py:205` `table`: ler a mesa; `set_table` (214) repõe-na.
  - `party/minigames/petanque/simulation.py:347` `_undo`: tira as mesas até à última do jogador e repõe-na.
  - `party/minigames/petanque/simulation.py:412` `_new_round`: esvazia a pilha, porque a ronda acabada já deu os pontos.
  - `party/matches.py:59` `undo_seat`: contra a IA, o desfazer é do lugar 0, o teclado.
  - `party/matches.py:255` `petanque_in_room`: em rede não há desfazer.
- **Como se muda:** o `undo_seat` em `party/matches.py:59` (com `None`, não há desfazer); a tecla em `party/core/keyboard.py:29`.
- **Porquê assim:** repor a mesa guardada, em vez do `undo()` em cada comando da p.7, porque o comando só escreve na intenção e não sabe o que a física fez depois.
- **Perguntas:**
  - *Onde guardam o que se desfaz?* No `_history`, uma pilha de mesas inteiras; desfazer é repor uma, e não chamar um `undo()`.
  - *E a jogada da IA?* Sai com o desfazer: a pilha tira as mesas até ao último lançamento do jogador, e a IA larga a carga com um `Neutral`.
- **Slides:** 14 e 15: «Desfazer: o problema» e «Desfazer: no código».
- **Mais:** [`p04_padroes.md`](../p04_padroes.md), «Desfazer».

### Update Method (P4 pp.25–26)

- **Dizer:** «Em cada tick, o ciclo chama o `update` do minijogo sem saber se é o hóquei, a Pinta ou a petanca. Lá dentro, cada peça tem o seu `update`: os tacos, o jogador da Pinta, as faíscas. É o Update Method.»
- **Abrir:** `party/core/loop.py:69` `Simulation`, com o `update` na 77 e a chamada na 149; depois `party/minigames/hockey/simulation.py:153` `Paddle`, com o `update` na 175.
- **Todos os sítios:**
  - `party/core/loop.py:77` `update`: o contrato; o ciclo chama-o em cada tick.
  - `party/core/minigame.py:48` `update`: é da base, `@final`, e chama o `_play`.
  - `party/minigames/hockey/simulation.py:175` `update`: cada taco anda; o `_play` chama-o nas 261–262.
  - `party/minigames/paint/player.py:144` `update`: o jogador da Pinta chama o `update` de cada componente.
  - `party/minigames/hockey/renderer.py:58` `update`: cada faísca escolhe a sua imagem.
  - `party/app.py:241` `update_screen`: o ecrã aberto recebe o seu `update`.
  - `party/screens/screen.py:57` `update`: o update de cada ecrã.
  - `party/net/rooms.py:142` `update`: o anúncio da sala; e a procura, na 207.
  - `party/net/session.py:150` `update`: a sala avança o lobby.
- **Como se muda:** a velocidade do taco é o `PADDLE_SPEED` (`party/minigames/hockey/simulation.py:31` `PADDLE_SPEED`). Uma peça nova tem um `update` e uma chamada no `_play`.
- **Porquê assim:** o loop serve os três minijogos e só sabe que há um `update`. Ficou de lado o loop chamar cada taco, que o prendia ao hóquei.
- **Perguntas:**
  - *Onde está?* O loop chama `Simulation.update` em cada tick; é da base `Minigame` e corre o `_play`, que chama o `Paddle.update` de cada taco.
  - *Porque é que o loop não chama os tacos?* Porque serve os três minijogos e não sabe o que há dentro de cada um.
- **Slides:** 16 e 17: «Update Method: o problema» e «Update Method: no código».
- **Mais:** [`p04_padroes.md`](../p04_padroes.md), «Update Method».

### Subclass Sandbox (P4 pp.28–29)

- **Dizer:** «Os três minijogos herdam da mesma base, `Minigame`. A base dá oito operações, como juntar corpos, correr a física, dar um ponto e acabar a partida, e cada minijogo escreve as suas regras no `_play`, só com essas peças. É o Subclass Sandbox.»
- **Abrir:** `party/core/minigame.py:16` `Minigame`: o `update` `@final` (47–55), o `_play` abstrato (58–59) e as operações (67–117). Depois `party/minigames/hockey/simulation.py:250` `_play`.
- **Todos os sítios:**
  - `party/core/minigame.py:16` `Minigame`: a base.
  - `party/core/minigame.py:59` `_play`, e o `_snapshot` na 63: os dois métodos que cada minijogo escreve.
  - `party/core/minigame.py:67` `_add_body`, e depois `_remove_body` (72), `_step_physics` (77), `_landings` (83), `_emit` (89), `_award_point` (94), `_set_score` (107) e `_end_match` (117): as oito operações.
  - `party/minigames/hockey/simulation.py:216` `HockeySimulation`: o hóquei, que acaba por pontos.
  - `party/minigames/hockey/simulation.py:271` `_score_goal`: dá o ponto com `_award_point` e publica o golo com `_emit`.
  - `party/minigames/paint/simulation.py:82` `PaintSimulation`: a Pinta, sem pontos para ganhar; o `_play` (123) usa a física, as aterragens, o `_set_score` em percentagem e o `_end_match` no fim do tempo.
  - `party/minigames/petanque/simulation.py:146` `PetanqueSimulation`: a petanca; o `_play` (278) dá um `_award_point` por cada ponto da ronda.
- **Como se muda:** um minijogo novo é uma pasta em `party/minigames/` com uma classe que herda de `Minigame` e escreve o `_play` e o `_snapshot`. Os golos para ganhar são o `GOALS_TO_WIN` (`party/minigames/hockey/simulation.py:33` `GOALS_TO_WIN`).
- **Porquê assim:** herança numa só camada, com as operações `@final`. Ficou de lado cada minijogo mexer na física diretamente.
- **Perguntas:**
  - *Qual é o método sandbox e quais são as operações?* O `_play`; e `_add_body`, `_remove_body`, `_step_physics`, `_landings`, `_emit`, `_award_point`, `_set_score` e `_end_match`.
  - *Qual é a diferença para o Template Method?* No Template Method, a base tem o algoritmo e a filha preenche passos; no Sandbox, a filha escreve o algoritmo com as peças da base.
- **Slides:** 18 e 19: «Subclass Sandbox: o problema» e «Subclass Sandbox: no código».
- **Mais:** [`p04_padroes.md`](../p04_padroes.md), «Subclass Sandbox».

### Double Buffer (P4 p.23)

- **Dizer:** «Desenha-se numa imagem escondida, e o `flip` mostra-a toda de uma vez: nunca se vê meio desenho. Nas regras é a mesma ideia: cada tick faz uma fotografia nova, que nunca muda, e o ciclo guarda a anterior e a atual. É o Double Buffer.»
- **Abrir:** `party/app.py:302` `flip`; depois `party/core/state.py:64` `State`, imutável; depois `party/core/loop.py:152`, onde o tick troca a anterior pela atual.
- **Todos os sítios:**
  - `party/app.py:302` `flip`: o ecrã.
  - `party/core/state.py:64` `State`: a fotografia imutável.
  - `party/minigames/hockey/state.py:53` `HockeyState`, `party/minigames/paint/state.py:111` `PaintState` e `party/minigames/petanque/state.py:64` `PetanqueState`: as fotografias de cada minijogo.
  - `party/core/loop.py:152` `_current`: troca a anterior pela atual, só referências.
  - `party/core/loop.py:39` `alpha`: onde o frame está entre os dois ticks.
  - `party/core/interpolation.py:4` `lerp`: a mistura das duas.
  - `party/screens/match.py:145` `draw`: o desenho recebe a anterior, a atual e o `alpha`.
  - `party/minigames/hockey/renderer.py:70` `HockeyRenderer`, `party/minigames/paint/renderer.py:98` `PaintRenderer` e `party/minigames/petanque/renderer.py:67` `PetanqueRenderer`: desenham entre os dois estados com `lerp`.
  - `party/net/remote_state.py:89` `RemoteStates`: em rede, o convidado desenha entre dois estados acabados.
- **Como se muda:** um campo novo na fotografia é um campo no dataclass imutável do `state.py` do minijogo. O desenho só lê `previous`, `current` e `alpha`.
- **Porquê assim:** um estado novo por tick, em vez de reutilizar dois buffers, porque vai também para a rede e para a IA.
- **Perguntas:**
  - *Isto é mesmo Double Buffer, se fazem um estado novo por tick?* No ecrã é o padrão do slide; nos estados é a mesma intenção (ninguém lê um estado a meio), com uma cópia nova.
  - *Para que servem dois estados?* Para interpolar entre eles, e o movimento ser suave a qualquer frequência de ecrã.
- **Slides:** 20 e 21: «Double Buffer: o problema» e «Double Buffer: no código».
- **Mais:** [`p04_padroes.md`](../p04_padroes.md), «Double Buffer».

### Event Queue (P4 pp.34–35)

- **Dizer:** «As teclas chegam a qualquer altura, mas as regras só correm nos ticks. O teclado guarda o que aconteceu numa fila e entrega-o no tick seguinte, por ordem: um toque no Espaço mais curto do que um frame dá na mesma «carregar» e «largar». É a Event Queue.»
- **Abrir:** `party/core/keyboard.py:73` `press`, que põe na fila; depois `party/core/keyboard.py:115` `poll`, que a esvazia.
- **Todos os sítios:**
  - `party/core/keyboard.py:67` `_queue`: a fila do teclado.
  - `party/core/keyboard.py:73` `press` e `party/core/keyboard.py:86` `release`: põem `Undo`, `Charge` e `Release`.
  - `party/core/keyboard.py:115` `poll`: tira tudo, por ordem, uma vez por tick.
  - `party/core/events.py:34` `publish`: o golo e o fim vão para a fila do pygame.
  - `party/app.py:229` `deliver_events`: no frame seguinte, entrega-os aos handlers.
  - `party/net/link.py:29` `TcpLink`: a thread do socket põe as mensagens numa `SimpleQueue` (51), com teto `MAX_QUEUED`; o ciclo tira-as no `poll`.
  - `party/net/remote_commands.py:75` `NetworkController`: os comandos do convidado esperam numa `SimpleQueue`.
  - `party/net/remote_state.py:89` `RemoteStates`: os estados que chegam ao convidado esperam numa `SimpleQueue`.
  - `party/net/lobby.py:221` `ThrowInbox`: os lançamentos do convidado da petanca esperam pelo tick.
- **Como se muda:** a tecla de carregar é o `charge` do `KeyBindings` (`party/core/keyboard.py:28` `charge`); o teto da fila TCP é o `MAX_QUEUED` (`party/net/link.py:22` `MAX_QUEUED`).
- **Porquê assim:** no teclado, uma `list`, porque uma só thread põe e tira; `SimpleQueue` só onde há rede, e thread só no `TcpLink`. Ficou de lado aplicar a tecla na hora, que perdia os toques curtos.
- **Perguntas:**
  - *Que problema resolve?* O input chega quando o jogador carrega e o jogo aplica-o ao seu ritmo; sem a fila, os toques mais curtos do que um tick perdiam-se.
  - *Porque é que o teclado não usa uma fila para threads?* No teclado, quem põe e quem tira é o mesmo ciclo; a `SimpleQueue` é para a thread do `TcpLink`.
- **Slides:** 22 e 23: «Event Queue: o problema» e «Event Queue: no código».
- **Mais:** [`p04_padroes.md`](../p04_padroes.md), «Event Queue».

### Observer (P4 pp.12–14)

- **Dizer:** «Quando há golo, quem o deteta não conhece quem reage: publica o evento, e quem se inscreveu ouve-o. O marcador pulsa, o som toca, o fim muda de ecrã. A entrega passa pela fila do pygame, no frame seguinte. É o Observer, junto com a Event Queue.»
- **Abrir:** `party/core/events.py:19` `GameEvents`, com o `subscribe` (39) e o `dispatch` (52); depois `party/app.py:168` `subscribe_sounds` e `party/screens/match.py:114` `subscribe`.
- **Todos os sítios:**
  - `party/core/events.py:12` `GOAL_SCORED`, e o `MATCH_OVER` na 13: os tipos de evento.
  - `party/core/events.py:19` `GameEvents`: o sujeito, uma lista de inscritos por tipo; `subscribe` (39), `unsubscribe` (47) e `dispatch` (52).
  - `party/core/events.py:72` `MatchEvents`: quem publica, comparando dois estados no `watch` (92).
  - `party/app.py:146` `end_match`: o fim muda de ecrã.
  - `party/app.py:156` `play_goal`, e o `play_match_over` na 163: os sons, inscritos pelo `subscribe_sounds` (168).
  - `party/screens/match.py:114` `subscribe`: o HUD inscreve-se ao entrar no ecrã e sai ao sair (121).
  - `party/core/hud.py:125` `goal`: o marcador pulsa.
  - `party/screens/room_match.py:205` `subscribe`: o mesmo, em rede.
- **Como se muda:** para outra coisa reagir ao golo, `events.subscribe(GOAL_SCORED, função)`, como em `party/app.py:172`.
- **Porquê assim:** a forma funcional da p.14 (o handler é uma função), entregue pela fila do pygame. A forma de classes da p.13 ficou de lado, porque obrigava o HUD a herdar de `Observer` só para ter um método.
- **Perguntas:**
  - *Qual é a diferença entre Observer e Event Queue, e qual usaram?* Os dois: o registo por tipo é do Observer, e a entrega é pela fila do pygame.
  - *Porque não a forma de classes da p.13?* Obrigava a herdar de uma classe `Observer` só para ter um método; em Python, um método já serve de função.
- **Slides:** 24 e 25: «Observer: o problema» e «Observer: no código».
- **Mais:** [`p04_padroes.md`](../p04_padroes.md), «Observer».

### State (P4 pp.20–22)

- **Dizer:** «Cada ecrã (menu, partida, pausa, sala) é um objeto com os mesmos métodos: tecla, update, desenho. A janela fala sempre com o ecrã aberto, e o que ele faz muda quando o fluxo troca de ecrã, como se o objeto mudasse de classe. É o State, com uma tabela de transições, um DFA.»
- **Abrir:** `party/screens/screen.py:36` `Screen`; depois `party/app.py:213` `handle_event`, que manda a tecla ao `flow.screen`; depois `party/core/flow.py:159` `_change`: `exit`, troca, `enter`.
- **Todos os sítios:**
  - `party/screens/screen.py:36` `Screen`: `enter`, `exit`, `key_down`, `key_up`, `update` e `draw`.
  - `party/app.py:213` `handle_event`: a tecla vai para o ecrã aberto; o update e o desenho também (245 e 301).
  - `party/core/flow.py:10` `ScreenId`: os 14 estados.
  - `party/core/flow.py:30` `FlowEvent`: o alfabeto.
  - `party/core/flow.py:56` `TRANSITIONS`: a tabela δ; `next_screen` (104) lê-a.
  - `party/core/flow.py:119` `Flow`: o ecrã aberto, o `fire` (155) e o `_change` (159).
  - `party/app.py:126` `Flow`: os 14 objetos, um por estado.
  - `party/screens/menus.py:29` `MenuScreen`, e o `MainMenuScreen` na 129: os menus.
  - `party/screens/match.py:64` `PlayingScreen`, e o `PauseScreen` (154) e o `MatchOverScreen` (177): a partida contra a IA.
  - `party/screens/rooms.py:156` `HostRoomScreen`, e o `FindRoomScreen` (231), o `JoiningScreen` (292) e o `LobbyScreen` (319): as salas.
  - `party/screens/room_match.py:117` `RoomMatchScreen`, e o `RoomMenuScreen` (263) e o `RoomMatchOverScreen` (287): a partida em rede.
- **Como se muda:** um ecrã novo é uma subclasse de `Screen`, um valor em `ScreenId`, linhas no `TRANSITIONS` e uma entrada no `Flow({...})` de `party/app.py:126`.
- **Porquê assim:** um objeto por ecrã, e a tabela do DFA decide o seguinte. O `if/elif` da p.22 ficou de lado, porque espalhava cada ecrã por todos os métodos.
- **Perguntas:**
  - *Qual é a diferença para o `if/elif` da p.22?* Com `if/elif`, cada método tinha um ramo por ecrã; com objetos, cada ecrã tem o seu código num sítio.
  - *Os vossos estados devolvem o estado seguinte?* Não: dizem o que aconteceu (`FlowEvent`), e a tabela do DFA decide (P5 pp.20–24).
- **Slides:** 26 e 27: «State: o problema» e «State: no código».
- **Mais:** [`p04_padroes.md`](../p04_padroes.md), «State»; o DFA está na P5, abaixo.

### Service Locator (P4 pp.36–37)

- **Dizer:** «O som e as imagens pedem-se a um objeto global, `services`, que não diz que classe está por trás. Ao arrancar, o jogo dá-lhe o som verdadeiro; se falhar, fica um serviço nulo que não faz nada, e o jogo corre em silêncio. É o Service Locator.»
- **Abrir:** `party/core/services.py:91` `ServiceLocator`, com o `get_audio` na 111; depois `party/app.py:261` `provide_audio`.
- **Todos os sítios:**
  - `party/core/services.py:14` `Sound`: os 12 sons.
  - `party/core/services.py:33` `Audio` e `party/core/services.py:44` `NullAudio`: a interface do som e o serviço nulo.
  - `party/core/services.py:62` `Images` e `party/core/services.py:78` `NullImages`: o mesmo, para as imagens.
  - `party/core/services.py:91` `ServiceLocator`: `provide_audio`, `get_audio`, `provide_images` e `get_images`.
  - `party/core/services.py:124` `services`: o objeto global.
  - `party/app.py:176` `start_audio`, e o `start_images` na 190: carregam; se falharem, fica o nulo.
  - `party/app.py:261` `provide_audio`, e o `provide_images` na 263: entregam os serviços.
  - `party/screens/screen.py:19` `interface_sound`: o som de cada tecla dos menus.
  - `party/screens/screen.py:25` `draw_menu_background`: a imagem de fundo dos menus.
  - `party/minigames/hockey/sounds.py:16` `HockeySounds`: os sons do hóquei.
  - `party/minigames/hockey/renderer.py:169` `_start_spark`: a faísca pede as imagens.
  - `party/core/mixer_audio.py:34` `MixerAudio` e `party/core/images.py:40` `LoadedImages`: os fornecedores verdadeiros.
- **Como se muda:** para mudar um som, troca-se o WAV em `party/assets/sounds/` por outro com o mesmo nome. Um serviço novo leva `provide_x`, `get_x` e um nulo em `party/core/services.py`.
- **Porquê assim:** um locator com serviço nulo, em vez de um Singleton ou de uma variável global com a classe concreta: o fornecedor troca-se (nulo, verdadeiro, de teste) sem mexer em quem toca.
- **Perguntas:**
  - *Que diferença há para uma variável global com o objeto do som?* A global prende quem toca à classe concreta; o locator entrega uma interface, e o fornecedor troca-se.
  - *O que acontece se ninguém der o fornecedor?* Fica o `NullAudio`, e os sons não tocam.
- **Slides:** 28 e 29: «Service Locator: o problema» e «Service Locator: no código».
- **Mais:** [`p04_padroes.md`](../p04_padroes.md), «Service Locator».

### Singleton (P4 pp.18–19)

- **Dizer:** «Não usamos nenhum Singleton. Há coisas que são uma só no jogo, como o locator, a sala, os eventos e a janela, mas criam-se uma vez no arranque e passam pelo construtor, e a classe deixa criar outras, como fazem os testes.»
- **Abrir:** `party/core/services.py:124` `services` e a docstring do `ServiceLocator` (91), que diz «It is no Singleton»; depois `party/app.py:257` `RoomSession`, entregue pela `build_flow` aos ecrãs da sala.
- **Todos os sítios:**
  - `party/core/services.py:124` `services`: o mais tentador. É global, mas a classe deixa criar outros, e guarda só o som e as imagens.
  - `party/app.py:257` `RoomSession`: a sala, uma por PC, criada no `run`.
  - `party/app.py:86` `build_flow`: dá a sala pelo construtor aos 7 ecrãs da sala.
  - `party/app.py:275` `GameEvents`: um só objeto de eventos, passado a quem precisa.
  - `party/app.py:71` `open_window`: a janela, criada no `run` e passada ao desenho.
- **Como se muda:** um objeto único novo cria-se no `run` (`party/app.py:250` `run`) e passa-se pelo construtor, como a sala.
- **Porquê assim:** injeção pelo construtor (ADR 0028), e o locator só para o que é de todos. O Singleton ficou de lado: junta o acesso global a «só pode haver um» e esconde as dependências.
- **Perguntas:**
  - *Usam algum Singleton?* Não. A sala, os eventos e o locator são únicos no jogo, mas a classe deixa criar outros, e os testes criam.
  - *O `services` não é um Singleton com outro nome?* Partilha o acesso global, mas deixa criar outros e entrega uma interface, cujo fornecedor se troca com o jogo a correr.
- **Slides:** 30 e 31: «Singleton: o problema» e «Singleton: no código».
- **Mais:** [`p04_padroes.md`](../p04_padroes.md), «Singleton».

### Type Object (P4 pp.30–31)

- **Dizer:** «O mapa do hóquei está num JSON. Em cima, os tipos de obstáculo, a peça em L e a barra, cada um com o contorno, o ressalto e a cor; em baixo, os obstáculos, cada um com o tipo, a posição e o ângulo. Um tipo novo é uma entrada no ficheiro, não uma classe. É o Type Object.»
- **Abrir:** `party/minigames/hockey/obstacles.py:16` `ObstacleType`, `party/minigames/hockey/obstacles.py:29` `Obstacle` e `party/minigames/hockey/obstacles.py:39` `load_obstacles`; ao lado, o `obstacles.json`.
- **Todos os sítios:**
  - `party/minigames/hockey/obstacles.py:12` `OBSTACLES_FILE`: o caminho do JSON.
  - `party/minigames/hockey/obstacles.py:16` `ObstacleType`: o tipo, com o que todos partilham.
  - `party/minigames/hockey/obstacles.py:29` `Obstacle`: o objeto, com a posição, o ângulo e uma referência ao tipo.
  - `party/minigames/hockey/obstacles.py:39` `load_obstacles`: um tipo por nome, e cada obstáculo aponta para o seu.
  - `party/minigames/hockey/obstacles.py:68` `ARENA_OBSTACLES`: lido uma vez, ao importar.
  - `party/minigames/hockey/simulation.py:140` `add_arena`: um corpo parado por obstáculo, com o contorno e o ressalto do tipo.
  - `party/minigames/hockey/powerups.py:18` `PowerUpType`: cada power-up aponta para o seu tipo, com a cor e o programa.
  - `party/minigames/hockey/state.py:10` `NO_POWERUP`: o estado leva só o número do tipo.
- **Como se muda:** uma entrada no `types` de `party/minigames/hockey/obstacles.json`, e o nome usado na `arena`. O mapa é a lista `arena` do mesmo ficheiro.
- **Porquê assim:** tipos em dados, em vez de uma subclasse por tipo de obstáculo, que obrigava a escrever código para cada tipo novo.
- **Perguntas:**
  - *Qual é a diferença para uma subclasse por tipo?* Com subclasses, cada tipo novo é código; com o Type Object, é uma instância, e pode vir de dados.
  - *As pedras da petanca também são Type Object?* Não. São só dados num JSON, sem tipo partilhado; o Type Object está nos obstáculos e nos power-ups.
- **Slides:** 32 e 33: «Type Object: o problema» e «Type Object: no código».
- **Mais:** [`p04_padroes.md`](../p04_padroes.md), «Type Object».

### Bytecode (P4 p.27)

- **Dizer:** «O efeito de cada power-up é um pequeno programa no JSON, que corre numa máquina virtual de pilha. O `boost` lê a velocidade do disco, multiplica-a por 1,5 e volta a pô-la. O programa só mexe no que a máquina deixa: a velocidade do disco e a dos tacos. É o Bytecode.»
- **Abrir:** `party/minigames/hockey/bytecode.py:8` `Op`, as 8 instruções; `party/minigames/hockey/bytecode.py:49` `assemble`; `party/minigames/hockey/bytecode.py:74` `run`.
- **Todos os sítios:**
  - `party/minigames/hockey/bytecode.py:8` `Op`: as instruções.
  - `party/minigames/hockey/bytecode.py:21` `STACK_EFFECTS`: quanto cada instrução tira e põe na pilha.
  - `party/minigames/hockey/bytecode.py:33` `PowerUpTarget`: a única porta da máquina para o jogo.
  - `party/minigames/hockey/bytecode.py:49` `assemble`: de nomes para números, a contar a pilha.
  - `party/minigames/hockey/bytecode.py:74` `run`: o ciclo, a descodificação e o `match` de cada instrução.
  - `party/minigames/hockey/powerups.py:38` `load_powerups`: monta cada programa uma vez, ao carregar.
  - `party/minigames/hockey/simulation.py:333` `_update_powerup`: o disco apanha o power-up e o programa corre.
  - `party/minigames/hockey/simulation.py:371` `_Effects`: o `PowerUpTarget` do jogo.
  - `party/minigames/hockey/powerups.json`: os quatro programas, `boost`, `brake`, `quick` e `freeze`.
- **Como se muda:** um power-up mais forte é trocar o `["PUSH", 1.5]` no `powerups.json`. Uma instrução nova é um valor em `Op`, uma entrada em `STACK_EFFECTS` e um ramo no `match` do `run`.
- **Porquê assim:** uma máquina de pilha, com um montador que confere a pilha ao carregar, em vez de efeitos em Python: um efeito novo é só dados, numa caixa fechada.
- **Perguntas:**
  - *Como impedem um programa de partir o jogo?* O montador conta a pilha e recusa-o ao carregar, e o programa só usa as operações do `PowerUpTarget`.
  - *Qual é a diferença entre o Bytecode e o Type Object nos power-ups?* O Type Object diz que tipos há e o que partilham (a cor e o programa); o Bytecode é a forma do programa e a máquina que o corre.
- **Slides:** 34 e 35: «Bytecode: o problema» e «Bytecode: no código».
- **Mais:** [`p04_padroes.md`](../p04_padroes.md), «Bytecode».

### Component (P4 pp.32–33)

- **Dizer:** «O jogador da Pinta é feito de três peças: uma que anda, uma que roda a pontaria e uma que dispara. Cada uma faz uma coisa e muda-se sem tocar nas outras; o jogador só as junta. É o Component.»
- **Abrir:** `party/minigames/paint/player.py:129` `Painter`: os componentes e o `update` (144), que os chama por ordem.
- **Todos os sítios:**
  - `party/minigames/paint/player.py:30` `Movement`: anda.
  - `party/minigames/paint/player.py:61` `Aim`: roda a pontaria.
  - `party/minigames/paint/player.py:74` `Launcher`: a carga, o intervalo entre tiros e o protótipo do disparo.
  - `party/minigames/paint/player.py:129` `Painter`: a entidade, que junta os três.
  - `party/minigames/paint/simulation.py:153` `_shoot`: pede a bola ao `Launcher` e a direção ao `Aim`.
  - `party/minigames/paint/simulation.py:181` `_offer_pickup`: a apanha só fala com o `Launcher`.
- **Como se muda:** um componente novo é uma classe com `update` em `party/minigames/paint/player.py` e uma chamada no `Painter.update`.
- **Porquê assim:** componentes em vez de herança (um `Shooter` que herda de um `Walker`). Não há componente de desenho, porque a simulação não desenha (ADR 0008).
- **Perguntas:**
  - *Qual é a diferença para o ECS das gotas?* Aqui cada componente tem código e a entidade é um objeto; no ECS, a entidade é um número, os componentes são arrays e o código está nos sistemas.
  - *Os componentes falam uns com os outros?* Não: quem os junta é o `Painter`.
- **Slides:** 36 e 37: «Component: o problema» e «Component: no código».
- **Mais:** [`p04_padroes.md`](../p04_padroes.md), «Component».

### Flyweight (P4 pp.8–11)

- **Dizer:** «O chão da Pinta tem 1200 casas. Cada casa guarda só um byte, que aponta para uma de três tintas, feitas uma vez e partilhadas. No desenho, cada tinta tem um ladrilho feito uma vez, que se copia para todas as casas dessa tinta. É o Flyweight.»
- **Abrir:** `party/minigames/paint/state.py:38` `Ink` e `party/minigames/paint/state.py:48` `INKS`; depois `party/minigames/paint/renderer.py:84` `ink_tile`.
- **Todos os sítios:**
  - `party/minigames/paint/state.py:12` `COLUMNS`: a grelha, 40 por 30 casas.
  - `party/minigames/paint/state.py:38` `Ink`: o estado intrínseco, o byte e o dono.
  - `party/minigames/paint/state.py:48` `INKS`: as três tintas, indexadas pelo byte.
  - `party/minigames/paint/state.py:111` `PaintState`: o chão vai em `bytes`, um por casa.
  - `party/minigames/paint/simulation.py:207` `_splat`: uma casa pintada por cima é uma a menos para o dono da tinta que lá estava.
  - `party/minigames/paint/renderer.py:84` `ink_tile`: um ladrilho por tinta.
  - `party/minigames/paint/renderer.py:139` `use_palette`: os ladrilhos refazem-se só quando muda a paleta.
  - `party/minigames/paint/renderer.py:168` `_paint_floor`: copia o ladrilho partilhado só para as casas que mudaram.
  - `party/minigames/paint/codec.py:28` `PaintCodec`: pela rede, o chão vai em bytes.
- **Como se muda:** as cores mudam-se nas paletas (`party/minigames/paint/renderer.py:53` `PALETTES`), não no `Ink`.
- **Porquê assim:** um byte por casa, índice em `INKS`, em vez de um objeto e um ladrilho por casa: 4,7 KiB de píxeis contra 1875 KiB.
- **Perguntas:**
  - *Qual é o estado intrínseco e o extrínseco?* O intrínseco é o que todas as casas de uma tinta têm igual, o dono e o ladrilho; o extrínseco é a posição, que vem do lugar na grelha.
  - *Porque é que a grelha guarda bytes e não referências?* Um byte é uma referência, o índice na tabela: ocupa 1 byte em vez de 8, e é o formato que vai pela rede.
- **Slides:** 38 e 39: «Flyweight: o problema» e «Flyweight: no código».
- **Mais:** [`p04_padroes.md`](../p04_padroes.md), «Flyweight».

### Prototype (P4 pp.15–17)

- **Dizer:** «Há três disparos na Pinta: o normal, o rápido e o largo. Cada um faz-se uma vez a partir do ficheiro, com as contas feitas, e cada bola que sai leva uma cópia, com o lugar de quem atirou. Quem apanha uma marca no chão passa a disparar a partir de outro modelo. É o Prototype.»
- **Abrir:** `party/minigames/paint/shots.py:22` `Shot` e `party/minigames/paint/shots.py:38` `clone`; depois `party/minigames/paint/player.py:95` `shoot`, que faz cada bola com o clone.
- **Todos os sítios:**
  - `party/minigames/paint/shots.py:13` `SHOTS_FILE`: o caminho do JSON.
  - `party/minigames/paint/shots.py:22` `Shot`: o protótipo, que não é imutável, porque o clone muda o lugar.
  - `party/minigames/paint/shots.py:38` `clone`: cópia rasa e o lugar novo.
  - `party/minigames/paint/shots.py:47` `ShotSchedule`: os protótipos e as apanhas.
  - `party/minigames/paint/shots.py:77` `load_shots`: calcula o tempo de voo e as direções uma vez.
  - `party/minigames/paint/shots.py:106` `SHOTS`: lido uma vez, ao importar.
  - `party/minigames/paint/player.py:90` `load`: a apanha troca o protótipo na mão do `Launcher`.
  - `party/minigames/paint/simulation.py:169` `_splash`: as gotas seguem as direções do clone.
- **Como se muda:** um disparo novo é uma entrada no `types` de `party/minigames/paint/shots.json`.
- **Porquê assim:** clonar um modelo já calculado, em vez de uma classe por disparo ou de refazer as contas em cada tiro.
- **Perguntas:**
  - *Qual é a diferença entre o Prototype e o Type Object?* No Type Object, os objetos apontam para o tipo partilhado; no Prototype, cada objeto é uma cópia do modelo, com valores seus.
  - *A cópia é rasa. Isso não é perigoso?* Não: as direções são um tuplo, que não se pode mudar, e o clone só muda o lugar.
- **Slides:** 40 e 41: «Prototype: o problema» e «Prototype: no código».
- **Mais:** [`p04_padroes.md`](../p04_padroes.md), «Prototype».

## P5 Máquinas de estados

### FSM do NPC: a IA do hóquei (P5 pp.2–8, 16–27)

- **Dizer:** «Contra a IA, o taco da direita guarda a baliza, vai ao disco quando o tem perto e volta a casa depois de rematar. Está sempre num só destes modos e muda quando acontece uma coisa no jogo. É uma FSM: os estados são Defender, Atacar e Recuperar, e o δ é uma tabela (estado, evento) → estado seguinte.»
- **Abrir:** `party/minigames/hockey/ai.py:78` `TRANSITIONS`: as 7 regras; depois `party/minigames/hockey/ai.py:99` `step`.
- **Todos os sítios:**
  - `party/minigames/hockey/ai.py:61` `Mode`: Q, os três estados.
  - `party/minigames/hockey/ai.py:69` `Cue`: Σ, os quatro eventos.
  - `party/minigames/hockey/ai.py:78-86` `TRANSITIONS`: o δ como dicionário (P5 p.17).
  - `party/minigames/hockey/ai.py:99` `step`: fica o primeiro evento com regra; sem regra, o modo fica.
  - `party/minigames/hockey/ai.py:156` `HockeyAI`: q0 é o Defender.
  - `party/minigames/hockey/ai.py:204` `poll`: um tick da FSM (P5 p.23).
  - `party/minigames/hockey/ai.py:225` `_cues`: os eventos lidos do estado, por prioridade (P5 p.26).
  - `party/minigames/hockey/ai.py:31-33` `COMING_SPEED`: os limiares dos eventos, com o `AWAY_SPEED` e o `HOME_RADIUS`.
  - `party/matches.py:43` `HockeyAI`: onde se cria a IA da partida.
- **Números:** a condição «depois de passar o taco» baixou os autogolos com o disco a deslizar de 53 para 3 em 2400 jogadas.
- **Como se muda:** uma regra nova é uma linha no `TRANSITIONS`. Um evento novo é um membro em `Cue` e um `yield` no `_cues`, no lugar da sua prioridade. Os limiares estão nas linhas 31 a 33.
- **Porquê assim:** uma tabela, e não objetos de estado (ADR 0019): os três modos só mudam o alvo do taco, e três classes com `enter` e `exit` não acrescentavam nada.
- **Perguntas:**
  - *A vossa IA é um DFA?* Sim. Um par que não está na tabela fica no mesmo estado (o `.get`), e isso vale por um laço.
  - *E se dois eventos valerem no mesmo tick?* Ganha o primeiro com regra, por uma ordem fixa (P5 p.26).
- **Slides:** 42: «FSM do NPC: os modos da IA do hóquei».
- **Mais:** [`p05_fsm.md`](../p05_fsm.md), «FSM de um NPC».

### Moore e Mealy (P5 pp.14–15)

- **Dizer:** «Quando a IA decide atacar, ouve-se um som a subir; quando um remate a manda defender, ouve-se um alarme. O que o taco faz depende só do modo: isso é Moore. O som depende do modo e do evento que causou a mudança: isso é Mealy.»
- **Abrir:** `party/minigames/hockey/ai.py:89` `OUTPUTS`: a tabela λ, com a mesma chave (modo, evento) do δ.
- **Todos os sítios:**
  - `party/minigames/hockey/ai.py:89-96` `OUTPUTS`: o λ de Mealy, com o `AI_ATTACK` e o `AI_ALARM`.
  - `party/minigames/hockey/ai.py:99` `step`: devolve o modo seguinte e a saída da transição.
  - `party/minigames/hockey/ai.py:247` `_aim`: Moore; o `match` sobre o modo escolhe o alvo do taco.
  - `party/core/services.py:29` `AI_ATTACK`, e o `AI_ALARM` na 30: os dois sons.
  - `party/minigames/petanque/renderer.py:107`: Moore na petanca; a mira só aparece a apontar e o anel dos pontos só no fim da ronda.
- **Como se muda:** um som noutra transição é uma linha no `OUTPUTS` e um membro em `Sound` (`party/core/services.py:14` `Sound`).
- **Porquê assim:** o δ e o λ em duas tabelas, como na definição. Ficou de fora um som por estado de chegada, que era Moore disfarçado.
- **Perguntas:**
  - *Como provam que o som é Mealy?* Recuperar → Defender tem duas regras: por «em casa» não soa, por «remate» soa o alarme. O estado de chegada é o mesmo e a saída muda.
  - *O alvo do Defender muda com o disco. Não é Mealy?* Não. A entrada da máquina é o evento, e o alvo não depende dele: o disco é um dado que a regra do modo lê.
- **Slides:** 43: «Moore e Mealy: o que o taco faz e o que soa».
- **Mais:** [`p05_fsm.md`](../p05_fsm.md), «Moore e Mealy».

### Os ecrãs: um DFA com objetos de estado (P5 pp.7–10, 16–24)

- **Dizer:** «No menu escolhe-se o minijogo e o modo, e joga-se. O Esc abre a pausa, e no fim há revanche. Cada ecrã é um estado, cada tecla ou aviso é um símbolo, e uma tabela diz para onde se vai. É um DFA de 14 estados e 17 símbolos, e cada ecrã é um objeto com `enter` e `exit`.»
- **Abrir:** `party/core/flow.py:56` `TRANSITIONS`; depois `party/core/flow.py:104` `next_screen`, com o `.get` que devolve o próprio ecrã, e `party/core/flow.py:159` `_change`.
- **Todos os sítios:**
  - `party/core/flow.py:10` `ScreenId`: Q, 14 estados; o EXIT é terminal.
  - `party/core/flow.py:30` `FlowEvent`: Σ, 17 símbolos.
  - `party/core/flow.py:54` `START`: q0, o menu principal.
  - `party/core/flow.py:56-101` `TRANSITIONS`: 51 regras.
  - `party/core/flow.py:78`: (pausa, partida acabou) → ecrã do fim, para o fim chegar mesmo com a pausa aberta.
  - `party/core/flow.py:104` `next_screen`: δ completo, pelo `.get`.
  - `party/core/flow.py:111` `Lifecycle`: o `enter` e o `exit` (P5 p.19).
  - `party/core/flow.py:119` `Flow`: recusa um estado sem objeto e entra em q0.
  - `party/core/flow.py:159` `_change`: o único sítio que muda o estado; um laço não corre `exit` nem `enter`.
  - `party/app.py:86` `build_flow`: um objeto por estado.
  - `party/app.py:213` `handle_event`: as teclas, o sair e a perda de foco passam a símbolos.
  - `party/screens/screen.py:36` `Screen`: o estado, com `enter`, `exit`, `key_down`, `update` e `draw`.
  - `party/screens/rooms.py:105` `RoomScreen`: o `enter` abre a rede e o `exit` fecha-a.
  - `party/matches.py:108` `MinigameChoice`: a escolha do minijogo, guardada fora de Q.
- **Números:** 14 × 17 = 238 pares: 51 regras e 187 laços, todos verificados em `tests/test_flow.py`.
- **Como se muda:** um ecrã novo é um membro em `ScreenId`, as suas regras no `TRANSITIONS` e o seu objeto no `build_flow`. Se faltar o objeto, o `Flow` não arranca.
- **Porquê assim:** tabela e objetos juntos: a tabela lê-se num só sítio e testa-se sem pygame. Ficou de fora cada objeto devolver o estado seguinte, que espalhava as transições pelas classes.
- **Perguntas:**
  - *É um DFA completo?* Sim. Os 187 pares fora da tabela dão o próprio estado, e um teste verifica-os todos.
  - *Qual é o F?* Não se aplica, porque o fluxo não reconhece palavras. O EXIT é terminal, não de aceitação.
- **Slides:** 44: «Ecrãs: um DFA completo».
- **Mais:** [`p05_fsm.md`](../p05_fsm.md), «O fluxo do jogo»; o padrão State, na P4, acima.

### A ronda da petanca: um DFA de três estados (P5 pp.7–8, 14–15)

- **Dizer:** «Na petanca aponta-se, a bola voa e rola, e quando tudo para passa a vez. Quando acabam as bolas, mostra-se quem ganhou a ronda. São três fases, uma de cada vez: um DFA com AIMING, MOVING e ROUND_OVER, que começa em AIMING.»
- **Abrir:** `party/minigames/petanque/simulation.py:278` `_play`: a fase decide o que o tick faz.
- **Todos os sítios:**
  - `party/minigames/petanque/state.py:23` `Phase`: Q, as três fases.
  - `party/minigames/petanque/simulation.py:186` `AIMING`: q0.
  - `party/minigames/petanque/simulation.py:322` `_throw`: AIMING → MOVING (na 333).
  - `party/minigames/petanque/simulation.py:386` `_pass_turn`: com tudo parado, volta a AIMING, ou acaba a ronda se não há bolas ou o bolim saiu.
  - `party/minigames/petanque/simulation.py:401` `_end_round`: passa a ROUND_OVER e dá os pontos um a um.
  - `party/minigames/petanque/simulation.py:412` `_new_round`: acabada a pausa, volta a AIMING.
  - `party/minigames/petanque/simulation.py:347` `_undo`: um laço AIMING → AIMING.
  - `party/minigames/petanque/ai.py:118`: a IA só joga na AIMING e na sua vez.
  - `party/minigames/petanque/room.py:31`: o convidado só manda o lançamento na AIMING; só o anfitrião simula.
- **Como se muda:** a pausa entre rondas é o `ROUND_PAUSE_TICKS` (`party/minigames/petanque/simulation.py:46` `ROUND_PAUSE_TICKS`); os pontos para ganhar, o `POINTS_TO_WIN` (linha 45).
- **Porquê assim:** sem tabela, ao contrário dos ecrãs e da IA: cada transição faz trabalho próprio (lançar, passar a vez, dar pontos), e com quatro regras os `if` leem-se de uma vez.
- **Perguntas:**
  - *E se o jogador largar a bola durante a MOVING?* Nada acontece, porque só a AIMING lê a intenção. É um laço, e há um teste.
  - *Como sabem que a MOVING acaba?* O atrito leva a velocidade exatamente a 0, e os choques nunca acrescentam energia (ADR 0012).
- **Slides:** 45: «Petanca: as três fases da ronda».
- **Mais:** [`p05_fsm.md`](../p05_fsm.md), «A ronda da petanca».

### Os códigos do menu: um NDFA (P5 pp.11–13)

- **Dizer:** «No menu principal, escrever "coral", "cobre" ou "ciano" muda as cores da Pinta neste PC. As letras passam por uma máquina que segue vários caminhos ao mesmo tempo, porque um C pode começar qualquer dos três. É um NDFA, simulado com o conjunto dos estados ativos.»
- **Abrir:** `party/core/codes.py:80` `read`: a união dos estados seguintes e a aceitação; depois `party/core/codes.py:24` `build_transitions`, onde a célula (q0, c) tem 4 estados.
- **Todos os sítios:**
  - `party/core/codes.py:10` `ALPHABET`: Σ, 26 letras e um símbolo para as outras teclas.
  - `party/core/codes.py:13` `CodeState`: um estado é (código, letras certas).
  - `party/core/codes.py:21` `START`: q0.
  - `party/core/codes.py:24` `build_transitions`: δ com conjuntos nas células (P5 p.12); q0 tem laço em todos os símbolos, e cada código é um ramo.
  - `party/core/codes.py:53` `CodeRecogniser`: o reconhecedor, com `reset` e `read`.
  - `party/screens/menus.py:122` `key_symbol`: a tecla passa a símbolo.
  - `party/screens/menus.py:129` `MainMenuScreen`: o `enter` põe o reconhecedor a zero; um código aceite muda a paleta, toca o som e mostra o aviso.
  - `party/matches.py:287` `paint_codes`: um código por paleta.
  - `party/minigames/paint/renderer.py:53` `PALETTES`: as paletas; o nome é o código.
- **Números:** 16 estados, 27 símbolos e 39 entradas na tabela; no máximo 4 estados ativos, logo a seguir a um C.
- **Como se muda:** um código novo é uma paleta nova em `PALETTES`. Não pode ter W nem S, que movem a escolha do menu (o código não o verifica).
- **Porquê assim:** um ramo por código, e não uma árvore de prefixos (ADR 0061). A árvore dava um DFA, mas perdia «cocoral»; o laço de q0 recomeça um caminho em cada letra.
- **Perguntas:**
  - *O que faz disto um NDFA?* A célula (q0, c) tem quatro estados seguintes, e há pares sem nenhum (P5 pp.8 e 11).
  - *Podiam ter usado um DFA?* Sim, pela construção dos subconjuntos. A simulação com o conjunto faz isso à medida, só para os conjuntos que aparecem.
- **Slides:** 46: «Códigos do menu: um NDFA».
- **Mais:** [`p05_fsm.md`](../p05_fsm.md), «Os códigos do menu».

## P6 Física

### Leis de Newton, atrito e impulso (P6 p.2)

- **Dizer:** «O disco desliza no gelo e vai travando. Quando bate no taco, o taco quase não se mexe e o disco ressalta. Sem atrito, a velocidade mantém-se (1.ª lei). No choque, os dois recebem o mesmo impulso em sentidos opostos (3.ª), e cada um muda de velocidade na proporção de 1 a dividir pela massa (2.ª).»
- **Abrir:** `party/physics/world.py:198` `_resolve`: a restituição, o impulso e o ± nos dois corpos.
- **Todos os sítios:**
  - `party/physics/world.py:65` `step`: aplica o atrito, move com a velocidade já atualizada (Euler semi-implícito), encontra os contactos e resolve-os.
  - `party/physics/world.py:185` `_apply_friction`: travagem constante até 0.
  - `party/physics/world.py:198` `_resolve`: o impulso e a separação dos corpos.
  - `party/physics/body.py:107` `Body`: o atrito e a massa inversa, que é 0 nos corpos parados.
  - `party/core/minigame.py:77` `_step_physics`: o minijogo avança a física.
  - `party/minigames/hockey/simulation.py:41-44` `PUCK_FRICTION`: as massas, o ressalto e o atrito do hóquei.
  - `party/minigames/petanque/simulation.py:33-35` `GROUND_FRICTION`: o mesmo na petanca; `stop_distance` (62) dá v²/2f.
  - `party/minigames/petanque/search.py:45` `formula_inverse`: a IA inverte a travagem.
- **Como se muda:** o gelo é o `PUCK_FRICTION` (`party/minigames/hockey/simulation.py:44` `PUCK_FRICTION`) e o ressalto o `PUCK_RESTITUTION` (linha 43). Na petanca, o `GROUND_FRICTION` e o `RESTITUTION`.
- **Porquê assim:** atrito constante, e não um fator que multiplica a velocidade. Com o fator, a velocidade nunca chega a 0, e a petanca precisa de saber quando tudo parou (ADR 0012).
- **Perguntas:**
  - *Onde está cada lei?* A 1.ª no movimento sem atrito; a 2.ª no impulso vezes 1 a dividir pela massa; a 3.ª no mesmo impulso com sinais opostos.
  - *Porque é que uma parede não se mexe?* Tem massa inversa 0, e o impulso vezes 0 dá 0.
- **Slides:** 47: «Newton: o impulso no choque».
- **Mais:** [`p06_fisica.md`](../p06_fisica.md), «Leis de Newton».

### Broad phase: AABB e grelha uniforme (P6 pp.4–8)

- **Dizer:** «Com o F3, no hóquei, aparecem caixas à volta de cada peça e as células de uma grelha. Antes de ver se duas peças se tocam, a física vê se as caixas delas estão na mesma célula e se sobrepõem; os outros pares nem se testam. É a broad phase, com AABB e uma grelha uniforme.»
- **Abrir:** `party/physics/broadphase.py:124` `find_pairs`: o teste das caixas e a regra do canto.
- **Todos os sítios:**
  - `party/physics/broadphase.py:13` `UniformGrid`: a grelha, com a margem `BOX_MARGIN` (9).
  - `party/physics/broadphase.py:101` `add_shape`: a caixa da forma; numa forma composta, a do hull.
  - `party/physics/broadphase.py:124` `find_pairs`: um par só conta na célula do canto da sobreposição, para não se repetir.
  - `party/physics/broadphase.py:162` `occupied_cells`: as células ocupadas, para o F3.
  - `party/physics/world.py:13` `CELL_SIZE`: 64 píxeis.
  - `party/physics/world.py:164` `_fill_grid`: só entram os corpos no chão; a caixa cresce o que o corpo anda no passo.
  - `party/physics/world.py:145` `_find_contacts` e `party/physics/world.py:112` `_find_impacts`: os dois usam a grelha.
  - `party/minigames/hockey/debug.py:58` `draw_broad_phase`: o F3 desenha as células e as caixas.
- **Números:** com 1000 bolas e as 4 paredes, os pares passam de 503 506 para 614 e o passo de 784 para 9,1 ms; a célula de 64 é a melhor. No hóquei, com 15 corpos, o tick subiu de 157–165 para 261–266 µs, 1,6% do frame.
- **Como se muda:** o tamanho da célula é o `CELL_SIZE` (`party/physics/world.py:13` `CELL_SIZE`); a margem das caixas, o `BOX_MARGIN` (`party/physics/broadphase.py:9` `BOX_MARGIN`).
- **Porquê assim:** grelha, e não quadtree nem sweep and prune (ADR 0044): as peças são parecidas no tamanho e estão espalhadas.
- **Perguntas:**
  - *Como não repetem um par que partilha várias células?* O par só conta na célula do canto onde as caixas começam a sobrepor-se.
  - *Qual é o pior caso?* Tudo na mesma célula, e volta a ser O(n²).
- **Slides:** 48: «Broad e narrow phase: só os pares perto».
- **Mais:** [`p06_fisica.md`](../p06_fisica.md), «Broad phase».

### Narrow phase (P6 p.9)

- **Dizer:** «Quando o disco bate na parede ou no taco, ressalta na direção certa e não fica enterrado. Para cada par que a broad phase deixa passar, a física confirma se se tocam e calcula a normal e a profundidade. É a narrow phase, com um teste para cada par de formas.»
- **Abrir:** `party/physics/collision.py:23` `_shapes`: a escolha do teste pelo par de formas.
- **Todos os sítios:**
  - `party/physics/collision.py:17` `collide`: a entrada da narrow phase; a normal vai sempre de a para b.
  - `party/physics/collision.py:60` `_circle_circle`: círculo contra círculo.
  - `party/physics/collision.py:84` `_polygon_circle`: a distância vem do GJK; com o centro lá dentro, usa o `_polygon_point`.
  - `party/physics/collision.py:98` `_polygon_point`: roda o ponto para o referencial do polígono.
  - `party/physics/collision.py:142` `_polygon_polygon`: o SAT.
  - `party/physics/world.py:145` `_find_contacts`: salta os pares de dois corpos parados e chama o `collide`.
  - `party/minigames/hockey/simulation.py:64` `_walls`: seis retângulos parados, com a boca das balizas aberta.
- **Números:** um disco batido por um taco a 400 sai a 690,9 por segundo, o valor da fórmula.
- **Como se muda:** o teste de um par novo de formas entra no `_shapes`.
- **Porquê assim:** um módulo só para a narrow phase (ADR 0013): o mundo não sabe de formas, e o `collide` não sabe de impulsos.
- **Perguntas:**
  - *Qual é a diferença entre broad e narrow phase?* A broad descarta depressa os pares que não podem tocar-se; a narrow confirma os que sobram e dá a normal e a profundidade.
  - *E se o centro do disco já estiver dentro de uma barra?* Sai pela aresta mais perto; a profundidade é o raio mais a distância do centro a essa aresta.
- **Slides:** 48: «Broad e narrow phase: só os pares perto».
- **Mais:** [`p06_fisica.md`](../p06_fisica.md), «Narrow phase».

### SAT (P6 pp.13–15)

- **Dizer:** «Com o F3, no hóquei, veem-se setas nas arestas das paredes e do L: são os eixos que o SAT experimentaria. Dois convexos não se tocam se houver um eixo em que as sombras deles não se sobrepõem, e chega testar as normais das arestas. No jogo de hoje o SAT não chega a correr, porque tudo o que se mexe é redondo; fica na física, testado, para dois polígonos.»
- **Abrir:** `party/physics/collision.py:142` `_polygon_polygon`: os eixos de a, depois os de b.
- **Todos os sítios:**
  - `party/physics/collision.py:36`: o único caminho até ao SAT, um par de dois polígonos.
  - `party/physics/collision.py:162` `_least_overlap`: sai mal um eixo separa.
  - `party/physics/collision.py:191` `_project`: a sombra do polígono num eixo.
  - `party/physics/body.py:52` `Polygon`: recusa formas côncavas, porque o SAT só serve para convexas.
  - `party/physics/outline.py:23` `edge_normals`: as normais de fora, os eixos do SAT (P6 p.15), para o desenho.
  - `party/minigames/hockey/debug.py:81` `draw_static`: o F3 desenha esses eixos.
- **Números:** 0 chamadas num minuto de cada minijogo, IA contra IA. Em 20 000 pares, o SAT leva 4,5 µs e o GJK 9,5 µs, com a mesma resposta.
- **Como se muda:** para o SAT correr, era precisa uma peça poligonal que se mexesse, como um taco retangular.
- **Porquê assim:** o SAT fica nos pares de polígonos porque dá a normal e a profundidade; o GJK ficou no círculo contra polígono (ADR 0049).
- **Perguntas:**
  - *Porque é que basta testar as normais das arestas?* Para dois convexos, se houver um eixo separador, uma das normais das arestas também separa (P6 p.15).
  - *Se não corre, porque está lá?* É a matéria, e está testado; corre assim que houver uma peça poligonal a mexer-se.
- **Slides:** 49: «SAT: o eixo que separa».
- **Mais:** [`p06_fisica.md`](../p06_fisica.md), «SAT».

### Convexo e côncavo, convex hull e decomposição (P6 pp.10–12)

- **Dizer:** «No hóquei há um obstáculo em L. Com o F3, vê-se o L partido em dois retângulos e um contorno amarelo à volta, o hull. O L é côncavo e os testes da física só servem para convexos, por isso parte-se em pedaços convexos, e o hull serve de teste rápido.»
- **Abrir:** `party/physics/collision.py:39` `_compound`: testa primeiro o hull e só depois as partes.
- **Todos os sítios:**
  - `party/physics/body.py:25` `_is_strictly_convex`: o teste de convexidade.
  - `party/physics/body.py:86` `Compound`: o hull e as partes.
  - `party/physics/concave.py:10` `convex_hull`: o quickhull.
  - `party/physics/concave.py:40` `convex_parts`: corta em cada canto de dentro.
  - `party/physics/concave.py:59` `make_compound`: junta o hull e as partes.
  - `party/minigames/hockey/obstacles.py:55` `_kind`: um contorno convexo dá um `Polygon`, um côncavo dá um `Compound`; calcula-se uma vez, ao ler o JSON.
  - `party/physics/broadphase.py:111`: a caixa de uma forma composta é a do hull.
- **Números:** com o disco longe, o teste custa 4,4 µs pelo hull e 11,1 µs só pelas partes; com o L, o tick do hóquei passou de 73,8 para 83,7 µs.
- **Como se muda:** um obstáculo novo é um tipo novo no `obstacles.json`; se for côncavo, o `_kind` decompõe-o sozinho.
- **Porquê assim:** corta-se nos cantos de dentro, e não por triangulação, para o L dar dois retângulos.
- **Perguntas:**
  - *Para que serve o hull, se as partes já dão a resposta?* Evita testar as partes quando a peça está longe: 4,4 µs contra 11,1 µs.
  - *E quando o hull toca mas a peça não?* Acontece no canto de dentro: o hull diz «talvez» e as partes dizem «não». Há um teste para esse caso.
- **Slides:** 50: «Convex hull: o L em dois convexos».
- **Mais:** [`p06_fisica.md`](../p06_fisica.md), «Convexo e côncavo».

### GJK (P6 p.16)

- **Dizer:** «Na petanca há pedras no campo, e uma bola a rolar bate nelas e desvia-se. Para saber se a bola toca a pedra, a física mede a distância do centro da bola à pedra com o GJK. O algoritmo procura o ponto da diferença de Minkowski mais perto da origem, e só precisa do ponto mais longe numa direção, a função de suporte.»
- **Abrir:** `party/physics/gjk.py:72` `gjk`; depois `party/physics/collision.py:84` `_polygon_circle`, que o chama.
- **Todos os sítios:**
  - `party/physics/gjk.py:15` `polygon_support`: a função de suporte de um polígono rodado.
  - `party/physics/gjk.py:39` `_reduce`: o passo do simplex.
  - `party/physics/gjk.py:72` `gjk`: a procura, com as constantes `MAX_ITERATIONS`, `TOLERANCE` e `TOUCHING`.
  - `party/physics/gjk.py:98` `gjk_point`: ponto contra polígono, a pergunta que o jogo faz.
  - `party/physics/collision.py:84` `_polygon_circle`: todos os choques de um círculo com um polígono: as paredes e as barras do hóquei, as pedras da petanca, os blocos da Pinta.
  - `party/physics/collision.py:262` `_circle_distance`: a distância da deteção contínua contra polígonos.
  - `party/minigames/petanque/stones.py:24` `load_stones`: as pedras, que têm de ser convexas.
  - `party/minigames/petanque/simulation.py:264` `_place_stones`: as pedras são corpos parados; o GJK confirma a folga ao círculo e ao bolim.
- **Números:** ponto contra polígono, 3,8 µs aresta a aresta e 4,9 µs com o GJK, a mesma resposta em 20 000 pares. O tick da petanca passou de 43 para 88 µs com as pedras.
- **Como se muda:** as pedras estão em `party/minigames/petanque/stones.json`; uma côncava é recusada ao carregar.
- **Porquê assim:** GJK no círculo contra polígono e SAT nos pares de polígonos, porque o SAT dá a profundidade. Não há EPA, que não vem nos slides: com o centro lá dentro, a profundidade vem da aresta mais perto.
- **Perguntas:**
  - *Qual é a diferença entre o GJK e o SAT?* O SAT procura um eixo que separe as formas e dá a profundidade; o GJK dá a distância e os pontos mais próximos, mesmo com as formas afastadas.
  - *Uma bola no ar bate numa pedra?* Não. Só os corpos no chão entram na grelha, e a bola passa por cima.
- **Slides:** 51: «GJK: a distância da bola à pedra».
- **Mais:** [`p06_fisica.md`](../p06_fisica.md), «GJK».

### Deteção contínua e time of impact (P6 pp.17–18)

- **Dizer:** «O disco chega a quase 700 por segundo e nunca atravessa uma barra fina. Com a física aos passos, uma coisa rápida podia estar antes da barra num passo e depois dela no seguinte. Por isso, cada círculo rápido só anda até ao instante em que toca: é a deteção contínua, e esse instante é o time of impact.»
- **Abrir:** `party/physics/world.py:133` `_impact`: o teste de velocidade e a chamada ao `time_of_impact`.
- **Todos os sítios:**
  - `party/physics/world.py:11` `CONTINUOUS_TRAVEL`: meio raio por passo; abaixo disso, fica a deteção discreta.
  - `party/physics/world.py:112` `_find_impacts`: os candidatos vêm da grelha, com a caixa alargada.
  - `party/physics/world.py:133` `_impact`: só para círculos que se mexem; guarda o impacto mais cedo.
  - `party/physics/collision.py:12` `CONTACT_SKIN`: a pele de contacto, com o `TOI_TOLERANCE` e o `MAX_TOI_ITERATIONS`.
  - `party/physics/collision.py:212` `time_of_impact`: o avanço conservador.
  - `party/minigames/hockey/ai.py:129` `shot_is_clear`: a IA do hóquei usa o mesmo `time_of_impact` para ver se a linha de tiro está tapada.
- **Números:** uma bola a 100 por passo contra uma parede de 0,5 atravessava e agora ressalta. Com o disco a voar, o tick do hóquei passou de 97 para 110 µs (0,66% do frame).
- **Como se muda:** o limiar é o `CONTINUOUS_TRAVEL`; a pele, o `CONTACT_SKIN`.
- **Porquê assim:** avanço conservador, e não bisseção: a bisseção precisa de sobreposição no fim do passo, e num túnel não há.
- **Perguntas:**
  - *Como encontram o instante do choque?* Salta-se no tempo a distância a dividir pela velocidade relativa e mede-se de novo. Nunca se passa o choque.
  - *Porquê só os círculos?* São as peças rápidas. Os tacos andam 6,7 por tick, menos de meio raio, e ficam na deteção discreta.
- **Slides:** 52: «Time of impact: o disco não atravessa a barra».
- **Mais:** [`p06_fisica.md`](../p06_fisica.md), «Deteção contínua».

### Balística e gravidade: o voo em arco (ficha da UC)

- **Dizer:** «Na Pinta e na petanca, a bola sobe e desce num arco, e a sombra no chão mostra onde vai cair. A altura segue a gravidade, uma aceleração constante, por isso há uma fórmula exata, e a bola cai exatamente onde a sombra previa. É a balística, que a ficha da UC junta à física.»
- **Abrir:** `party/physics/world.py:91` `_fly`: a fórmula exata e a aterragem.
- **Todos os sítios:**
  - `party/physics/world.py:12` `GRAVITY`: 980.
  - `party/physics/world.py:178` `time_to_land`: a raiz positiva da parábola.
  - `party/physics/world.py:49` `landings`: os corpos que aterraram no passo.
  - `party/physics/world.py:164` `_fill_grid`: no ar, o corpo não entra na grelha, por isso não toca em nada.
  - `party/physics/body.py:147` `is_airborne`: se o corpo está no ar.
  - `party/minigames/paint/simulation.py:153` `_shoot`: o tiro da Pinta; a bola que aterra pinta, larga gotas e sai do mundo.
  - `party/minigames/paint/drops.py:65` `fly`: as gotas usam as mesmas fórmulas.
  - `party/minigames/petanque/simulation.py:322` `_throw`: o lançamento da petanca; ao aterrar, a bola guarda só parte da velocidade.
- **Números:** com o Euler semi-implícito, uma bola lançada a 300 para cima e 300 de lado caía 5 px ao lado, um tick antes.
- **Como se muda:** a gravidade é o `GRAVITY` (`party/physics/world.py:12` `GRAVITY`). Na petanca, a força para cima é o `LAUNCH_SPEED` (`party/minigames/petanque/simulation.py:36` `LAUNCH_SPEED`); na Pinta, o `launch_speed` de cada tiro no `shots.json`.
- **Porquê assim:** fórmula exata, e não o Euler semi-implícito do resto da física (ADR 0036): esse perde g·dt²/2 por passo e a bola caía um tick antes do previsto.
- **Perguntas:**
  - *Como calculam o ponto de queda?* O tempo no ar pela fórmula resolvente, vezes a velocidade de lado, que no ar não muda.
  - *Uma bola no ar choca com o quê?* Com nada; só choca ao aterrar. Por isso o tiro da IA da petanca à bola do outro nem sempre lhe acerta.
- **Slides:** 53: «Balística: o voo em arco».
- **Mais:** [`p06_fisica.md`](../p06_fisica.md), «Balística e gravidade».

## P7 Eventos

O registo dos handlers e a fila são o Observer e a Event Queue da P4, acima. A P7 acrescenta quem produz os eventos, quando são entregues e quem se inscreve e quando.

### Produtor, evento e handler (P7 pp.2–5)

- **Dizer:** «Quando há golo, o número de quem marcou cresce e encolhe e ouve-se o som do golo; no fim da partida aparece o ecrã de fim. Um objeto vê o golo e avisa, e quem quer saber ouve. O produtor é o `MatchEvents`, os eventos são o golo e o fim, e os handlers são o HUD, os sons e o fluxo.»
- **Abrir:** `party/core/events.py:92` `watch`: compara o estado novo com o anterior.
- **Todos os sítios:**
  - `party/core/events.py:72` `MatchEvents`: o produtor (P7 p.3).
  - `party/core/state.py:80` `SCORE_KIND`: só há golos onde o marcador conta pontos, no hóquei e na petanca; a Pinta conta percentagem.
  - `party/screens/match.py:139` `watch`: contra a IA, o produtor olha para cada frame.
  - `party/screens/room_match.py:245` `watch`: em rede, o mesmo, a partir dos estados recebidos.
  - `party/core/hud.py:125` `goal`, `party/app.py:146` `end_match` e `party/app.py:156` `play_goal`: os handlers.
- **Números:** o `goal` do HUD leva cerca de 40 µs, uma vez por golo.
- **Porquê assim:** o produtor olha para os estados, e não para dentro da simulação: a simulação só corre no anfitrião, e o convidado só tem os estados.
- **Perguntas:**
  - *Quem decide que houve golo?* A simulação conta-o no marcador; o `MatchEvents` vê o marcador subir e publica.
  - *Qual é a diferença entre um comando e um evento?* O comando é a intenção do jogador num tick; o evento é o que já aconteceu, o golo já contado.
- **Mais:** [`p07_eventos.md`](../p07_eventos.md), «Produtor, evento e handler».

### Entrega em fila, e em que frame (P7 pp.6–7, 12–13)

- **Dizer:** «O golo acontece num frame, e o número só pulsa no início do frame seguinte, 8 a 17 ms depois, o que não se nota. Quem publica não chama ninguém: põe o evento na fila do pygame, e o loop esvazia a fila uma vez, no início de cada frame. É a entrega em fila da P7 p.13.»
- **Abrir:** `party/app.py:297` `deliver_events`; depois `party/app.py:229` `deliver_events`.
- **Todos os sítios:**
  - `party/core/events.py:34` `publish`: põe o evento na fila do pygame.
  - `party/app.py:229` `deliver_events`: cada evento vai ao `dispatch`, depois ao F3, e o resto ao fluxo.
  - `party/core/events.py:52` `dispatch`: entrega aos handlers do tipo.
  - `party/core/flow.py:78`: o fim chega ao ecrã de fim mesmo que a pausa abra antes dele.
- **Como se muda:** para um despacho imediato, o `publish` chamava o `dispatch` em vez do `post`; o fim mudava então de ecrã a meio do `update` da partida.
- **Porquê assim:** a fila, para o handler do fim mudar de ecrã no início do frame seguinte, com os estados desse frame já feitos. Usa-se a fila do pygame porque já existe e já se esvazia uma vez por frame.
- **Mais:** [`p07_eventos.md`](../p07_eventos.md), «Entrega em fila».

### Eventos próprios no pygame (P7 pp.16–20)

- **Dizer:** «O golo e o fim da partida viajam na mesma fila que as teclas. Para isso, cada um tem um tipo que o pygame reserva só para ele, com o `custom_type` da P7 p.16.»
- **Abrir:** `party/core/events.py:12` `GOAL_SCORED`, e o `MATCH_OVER` na 13.
- **Todos os sítios:**
  - `party/core/events.py:12` `custom_type`: os dois tipos, reservados ao importar o módulo.
  - `party/core/events.py:65` `_handlers_of`: um tipo que não é de jogo dá erro, por isso um tipo errado falha logo no `publish`.
  - `party/core/hud.py:132` `seat`: o handler lê o campo do evento.
- **Porquê assim:** o loop não tem um `elif` por tipo como no slide; os handlers inscrevem-se à parte, e um handler novo não mexe no loop.
- **Mais:** [`p07_eventos.md`](../p07_eventos.md), «Eventos próprios no pygame».

### A vida de um listener (P7 pp.24–26)

- **Dizer:** «O número só pulsa com a partida à vista. Quem se inscreve é quem sai: o ecrã da partida inscreve o HUD quando entra e tira-o quando sai, e inscrever duas vezes dá erro.»
- **Abrir:** `party/screens/match.py:114` `subscribe` e `party/screens/match.py:121` `unsubscribe`.
- **Todos os sítios:**
  - `party/core/events.py:39` `subscribe`: recusa um handler repetido, o bug da P7 p.25.
  - `party/core/events.py:47` `unsubscribe`: dá erro se o handler não estava inscrito.
  - `party/core/events.py:61` `tuple`: o `dispatch` percorre uma cópia da lista.
  - `party/screens/room_match.py:205` `subscribe`: em rede, o mesmo.
  - `party/app.py:168` `subscribe_sounds`: os sons e o fim ficam inscritos o jogo todo.
- **Porquê assim:** do `enter` ao `exit`, e não uma vez para o jogo todo; senão o HUD pulsava por baixo dos menus, sem dono para o tirar.
- **Mais:** [`p07_eventos.md`](../p07_eventos.md), «A vida de um listener».

## P8 Rede

A P8 tem duas versões: a original e a «Expanded», de 15 nov. As páginas sem nome são da original.

### Salas por multicast (P8 pp.4, 10, 13 e 18–20)

- **Dizer:** «Num PC escolhe-se «Criar sala» e no outro «Procurar sala»: a sala aparece na lista sem ninguém escrever IPs. O anfitrião diz «estou aqui» de meio em meio segundo para um endereço de grupo. Quem procura entrou nesse grupo e lê o IP do anfitrião no próprio pacote. É multicast UDP, num grupo de classe D, com TTL 1 para o anúncio não sair da rede local.»
- **Abrir:** `party/net/rooms.py:123` `RoomAnnouncer`: o TTL (139) e o ciclo por placa, com `IP_MULTICAST_IF` e `sendto((GROUP, PORT))` (152–155). Depois `party/net/rooms.py:169` `RoomFinder`: o `bind(("", PORT))` (184) e o `IP_ADD_MEMBERSHIP` (190).
- **Todos os sítios:**
  - `party/net/rooms.py:13` `VERSION`: o anúncio leva a versão do protocolo do lobby.
  - `party/net/rooms.py:15–17` `GROUP`, `PORT` e `TTL`: o grupo 239.255.42.99 (classe D, p.4), a porta 50000 e o TTL 1 (p.10).
  - `party/net/rooms.py:19–20` `MAGIC` e `ANNOUNCEMENT`: a marca `TPJR` e o formato `"!4sBB"`, 6 bytes.
  - `party/net/rooms.py:22–24` `MAX_READS_PER_FRAME`, `ANNOUNCE_INTERVAL_NS` e `ROOM_TIMEOUT_NS`: 32 leituras por frame, um anúncio a cada 0,5 s, e a sala sai ao fim de 5 s calada.
  - `party/net/rooms.py:27` `pack_announcement`: monta o anúncio.
  - `party/net/rooms.py:32` `unpack_announcement`: confere o tamanho, a marca e a versão; se algo falhar, dá `ValueError`.
  - `party/net/rooms.py:46` `Room`: uma sala ouvida (IP e minijogo).
  - `party/net/rooms.py:53` `RoomList`: a lista de salas; o `heard` (71) acrescenta, o `advance` (78) e o `drop_silent` (82) tiram as caladas.
  - `party/net/rooms.py:95` `DatagramSocket`: um Protocol, para os testes trocarem o socket.
  - `party/net/rooms.py:112` `local_addresses` e `:118` `_interfaces`: as placas de rede do PC.
  - `party/net/rooms.py:140` `setblocking`: o socket do `RoomAnnouncer` não bloqueia; o `update` (142) manda o anúncio quando chega a hora.
  - `party/net/rooms.py:183` `SO_REUSEADDR` e `:196`: a porta partilhada e o socket sem bloquear do `RoomFinder`.
  - `party/net/rooms.py:207` `update`: o `RoomFinder` lê até 32 anúncios por frame.
  - `party/net/rooms.py:214` `recvfrom_into`: o IP do anfitrião vem da origem do datagrama.
  - `party/net/rooms.py:229` `open_announcer` e `:239` `open_finder`: criam os sockets.
  - `party/screens/rooms.py:105` `RoomScreen`: o `update` chama `self._network.update(frame_ns)` uma vez por frame (138).
  - `party/screens/rooms.py:156` `HostRoomScreen`: abre o anunciador.
  - `party/screens/rooms.py:231` `FindRoomScreen`: mostra `network.rooms` (267 e 280).
  - `party/app.py:49`: o import; `:133–134`: os dois ecrãs; `:287`: `open_announcer(choice.chosen)` e `open_finder`.
- **Números:** o anúncio tem 6 bytes e sai a cada 0,5 s, por placa de rede. O prazo é de 5 s; no hotspot, a descoberta mais lenta levou 3 s (ADR 0007).
- **Como se muda:** o grupo, a porta, o TTL, o intervalo e o prazo são as constantes de `party/net/rooms.py:15–24`. O formato do anúncio é o `ANNOUNCEMENT` (20).
- **Porquê assim:** multicast e não broadcast, porque só recebe quem entrou no grupo (ADR 0028). O TCP não serve aqui: não tem multicast e precisava já do IP.
- **Perguntas:**
  - *O que é multicast?* Um envio para um endereço de grupo (classe D), que só recebe quem entrou no grupo. No unicast recebe um PC; no broadcast, todos (P8 p.13).
  - *Para que serve o TTL 1?* Para o anúncio não sair da rede local: o primeiro router deita-o fora (p.10).
  - *Porque é que o `bind` não é ao grupo, como no slide?* No Windows dá `WinError 10049`. Na porta sem endereço funciona, e a entrada no grupo faz o resto.
- **Slides:** 55: «Rede: salas por multicast».
- **Mais:** [`p08_rede.md`](../p08_rede.md), «Salas por multicast».

### Protocolo binário com `struct` (P8 p.20)

- **Dizer:** «Cada tecla que o convidado carrega e cada fotografia do jogo que o anfitrião manda são bytes de tamanho fixo, e não texto. O primeiro byte diz o que chegou, e esse tipo dá o tamanho do resto. É a regra da P8 p.20, protocolos binários, feita com o `struct` do Python.»
- **Abrir:** `party/core/commands.py:13` `_HEADER`: `struct.Struct("!BI")`; depois `party/core/commands.py:75` `Move`, com o seu `"!ff"` (82). Depois `party/core/state.py:18` `_HEADER`: `struct.Struct("!BIHBBB")`, e o `pack` (111).
- **Todos os sítios:**
  - `party/core/commands.py:44` `_check_axis`: um eixo fora de [-1, 1] dá `ValueError`.
  - `party/core/commands.py:50` `Command`: a base; o `pack` (69) põe o comando em bytes.
  - `party/core/commands.py:75` `Move`, `:94` `Aim` (`"!f"`, 100), `:110` `Charge`, `:121` `Release`, `:133` `Neutral` e `:145` `Undo`: um formato por tipo.
  - `party/core/commands.py:156` `COMMAND_TYPES` e `:160` `unpack_command`: o primeiro byte escolhe a classe.
  - `party/core/state.py:27` `MinigameId`: o primeiro byte do estado.
  - `party/core/state.py:91`: recusa NaN e infinito.
  - `party/core/state.py:108` `packed_size`, `:111` `pack` e `:117` `unpack`: este último confere o tamanho e o minijogo.
  - `party/minigames/hockey/state.py:63` `BODY`: `"!4f4fB2f"`, o corpo do estado do hóquei.
  - `party/minigames/petanque/state.py:81` `BODY`: o corpo do estado da petanca.
  - `party/minigames/paint/state.py:131` `BODY`: o corpo da Pinta, com a semente no `_SEED` (28).
  - `party/net/match.py:5` `MATCH_HEADER` e `:9` `match_header`: o byte do número da partida.
  - `party/net/lobby.py:46–51` `JOIN`, `WELCOME`, `START`, `THROW`, `ONLY_TYPE` e `SIZES`: os formatos do lobby, com o comentário «P8 p.20: binary» (45).
  - `party/net/lobby.py:142` `pack`, `:159` `message_size` e `:168` `unpack_from`: os tamanhos e as conversões do lobby.
  - `party/net/rooms.py:20` `ANNOUNCEMENT`: o anúncio das salas.
  - `party/minigames/paint/codec.py:20–21` `_COUNT` e `_CHANGE`: `"!H"` e `"!HB"`, o formato das mudanças da Pinta.
  - `party/net/remote_state.py:55` `PackCodec`: o estado inteiro, no hóquei e na petanca.
- **Números:** o `Charge`, o `Release` e o `Neutral` têm 5 bytes (33 no datagrama IP); o `Aim` tem 9 (37); o `Move` tem 13 (41). O `HockeyState` tem 51 bytes (79), contra 199 (227) em JSON: o JSON é 3,9 vezes maior. O hóquei gasta cerca de 4,8 kB/s a 60 estados por segundo.
- **Como se muda:** um comando novo é uma classe em `party/core/commands.py`, com o seu `Struct` e uma entrada no `COMMAND_TYPES` (156). É um contrato (ROADMAP), por isso sobe o `party/net/lobby.py:24` `VERSION`; as salas usam o mesmo número.
- **Porquê assim:** o JSON ficou de lado, porque é maior e mais lento de interpretar. O tamanho é fixo por tipo, por isso não há campo de comprimento.
- **Perguntas:**
  - *O que faz o `struct`?* Passa números do Python para bytes, e de volta, com um formato fixo (`!ff` são dois float32 em ordem de rede).
  - *Porque binário e não texto?* A p.20 recomenda-o: 51 bytes contra 199 em JSON, e lê-se sem interpretar texto.
  - *Porque `!` no formato?* É a ordem de bytes da rede (big-endian), sem bytes de enchimento.
- **Slides:** 57: «Rede: comandos por UDP, repetidos».
- **Mais:** [`p08_rede.md`](../p08_rede.md), «Protocolo binário com `struct`».

### Lobby por TCP (P8 pp.11 e 14–17; Expanded pp.11, 14–15, 23–25, 28, 42 e 43)

- **Dizer:** «Depois de escolher a sala, os dois PCs ligam-se e cada um diz que está pronto. Quando os dois disserem, a partida começa nos dois. Estas mensagens têm de chegar todas e pela ordem, e uns milissegundos de atraso não se notam, por isso vão por TCP. O TCP entrega bytes e não mensagens, por isso o primeiro byte é o tipo e dá o tamanho: é o *framing*.»
- **Abrir:** `party/net/lobby.py:457` `HostLobby`: o `_start_if_both` (495), com os dois sins, tira o número da partida e a semente (497) e manda o `Start`. Depois `party/net/link.py:29` `TcpLink`, com a thread (54) e o `reader.feed` (111).
- **Todos os sítios:**
  - `party/net/link.py:13–16` `LOBBY_PORT`, `BACKLOG` e `CONNECT_TIMEOUT_S`: a porta 50001, uma ligação de cada vez e 5 s para ligar.
  - `party/net/link.py:17` `RECV_SIZE`: lê até 4096 bytes de cada vez. O comentário diz que uma mensagem tem no máximo 8 bytes, mas o `Throw` tem 10.
  - `party/net/link.py:22` `MAX_QUEUED`: 16, o teto da fila (Expanded p.28).
  - `party/net/link.py:29` `TcpLink`: uma thread daemon por ligação (54); o `send` (62) usa `sendall`, o `poll` (67) é chamado pelo ciclo do jogo e o `close` (76) fecha.
  - `party/net/link.py:88` `_run`: corre na thread. O `connect` (95), o `recv_into` (105), o `size == 0` (108), que quer dizer ligação fechada, o `feed` (111) e o teto da fila (114).
  - `party/net/link.py:121` `LobbyListener`: o `bind` (135), o `listen` (136), sem bloquear (137), e o `accept` (141), como na Expanded p.24.
  - `party/net/link.py:158` `open_listener` e `:168` `connect`.
  - `party/net/lobby.py:20` `MAGIC`, `:24` `VERSION` e `:31` `JOIN_TIMEOUT_NS`: a marca, a versão 6 e o prazo de 5 s.
  - `party/net/lobby.py:34` `MessageType`: `JOIN`, `WELCOME`, `READY`, `START`, `LEAVE` e `THROW`.
  - `party/net/lobby.py:72` `Join`, `:82` `Welcome`, `:94` `Ready`, `:99` `Start`, `:114` `Leave` e `:119` `Throw`: uma classe por mensagem.
  - `party/net/lobby.py:192` `MessageReader`: o framing; o `feed` (204) só entrega mensagens inteiras.
  - `party/net/lobby.py:272` `MatchNumbers`: o `next` (287) dá o número seguinte; o `follow` (293) segue o do outro PC.
  - `party/net/lobby.py:299` `Lobby`: os estados da P8 p.15; cada mensagem é validada contra o estado (Expanded p.42). O `update` (344) conta o prazo (Expanded p.43); o `ready` (372), o `leave` (385), o `drop` (398), o `_begin` (433) e o `_fall` (444).
  - `party/net/lobby.py:457` `HostLobby`, o árbitro: o `draw_seed` (466) e o `_on_message` (475); qualquer outra mensagem fecha a ligação (489).
  - `party/net/lobby.py:503` `GuestLobby`: o `_on_link` (514) manda o `Join` (517); só aceita o `Start` depois dos dois `Ready` e com um número novo (529–533).
  - `party/net/session.py:52` `RoomSession`: a sala, partilhada pelos ecrãs. O `host` (117), o `join` (134), o `update` (150), o `leave` (160) e o `lose` (173); o `_handle_events` (184), no `JOINED`, aponta a porta UDP ao outro PC (192).
  - `party/screens/rooms.py:189–200` `HostRoomScreen.update`: chama o `accept` (194) e depois o `session.host(link)` (200).
  - `party/screens/rooms.py:260` `session.join`: no `FindRoomScreen`.
  - `party/screens/rooms.py:292` `JoiningScreen` e `:319` `LobbyScreen`: os ecrãs de espera e do lobby.
  - `party/app.py:256` `MatchNumbers` e `:257` `RoomSession`: criados uma vez.
- **Números:** o `Join` tem 8 bytes, o `Welcome` 4, o `Start` 6, o `Throw` 10, e o `Ready` e o `Leave` 1. O `close` solta a thread em 0,5 ms; um `connect` recusado leva 2,0 s (loopback, 27 nov).
- **Como se muda:** a porta e os prazos estão em `party/net/link.py:13–22` e `party/net/lobby.py:31`. Uma mensagem nova pede quatro coisas: um `MessageType` (34), um `Struct` (46–50), uma classe e os ramos dos `_on_message` (475 e 521). Depois sobe o `VERSION` (24).
- **Porquê assim:** TCP, porque cada mensagem tem de chegar, e pela ordem (a Expanded p.15 aceita aí o fluxo fiável). Por UDP era preciso repetir e confirmar, ou seja, refazer o TCP. A thread existe porque o `connect` e o `recv` bloqueiam; um socket sem bloquear lido por frame ficou de lado (ADR 0029).
- **Perguntas:**
  - *Qual é a diferença entre TCP e UDP?* O TCP tem ligação e entrega tudo, pela ordem, como um fluxo de bytes. O UDP manda datagramas soltos, sem garantias, e não espera (P8 p.11).
  - *Como sabe quem recebe onde acaba cada mensagem?* Pelo primeiro byte, o tipo, que dá o tamanho. O `MessageReader` guarda o resto até a mensagem estar inteira.
  - *Quem decide quando começa a partida?* O anfitrião, que é o árbitro. Manda o `Start` com o número da partida.
- **Slides:** 56: «Rede: o lobby e os lançamentos por TCP».
- **Mais:** [`p08_rede.md`](../p08_rede.md), «Lobby por TCP».

### Comandos por UDP, repetidos (P8 pp.11 e 20; Expanded p.3)

- **Dizer:** «Quando o convidado mexe o taco, o anfitrião vê-o logo. As teclas vão por UDP, e cada pacote repete o `Charge`, o `Release` e o `Neutral` do último segundo, e o `Move` e o `Aim` vão só com o valor atual: se um se perder, o seguinte traz os mesmos. Cada comando leva o seu tick, e o anfitrião só aceita os mais novos do que o último que aceitou, por isso um pacote repetido ou fora de ordem não conta duas vezes. A perda, a duplicação e a troca de ordem estão na P8 Expanded p.3.»
- **Abrir:** `party/net/remote_commands.py:35` `CommandSender.datagram`. Depois `party/net/remote_commands.py:112` `NetworkController._take`, com o filtro `if command.tick > floor` (135).
- **Todos os sítios:**
  - `party/net/remote_commands.py:13` `RESEND_TICKS`: igual ao `TICK_RATE`, um segundo de repetição.
  - `party/net/remote_commands.py:16` `CommandSender`: o lado do convidado. O `datagram` (35) monta o pacote; deita fora os comandos com mais de 1 s (46–48) e, sem nada para mandar, devolve `b""` (49–50); o `_keep` (60) guarda só o último `Move` e o último `Aim`.
  - `party/net/remote_commands.py:75` `NetworkController`: o lado do anfitrião, um Command e uma Event Queue. O `receive` (98) e o `poll` (102); o número de outra partida conta em `other_match` (121); um comando inválido deita fora o datagrama inteiro (126–132); a marca de água do último tick aceite (133–135).
  - `party/net/match.py:5` `MATCH_HEADER` e `:9` `match_header`: o número da partida à frente.
  - `party/net/datagrams.py:54` `UdpPort.send` e `:65` `receive`: a porta.
  - `party/net/remote_match.py:71` `NetworkController`: criado no `HostMatch`.
  - `party/net/remote_match.py:73` `GameLoop(simulation, (keyboard, self._guest), FixedStep())`: o convidado é mais um controlador.
  - `party/net/remote_match.py:138` `CommandSender`: criado no `GuestMatch`; o `_alive` (141) é o datagrama de presença.
  - `party/net/remote_match.py:191`: manda os comandos ou o `_alive`.
- **Números:** só o `Move`: 14 bytes de dados, 42 no datagrama IP, 2,5 kB/s a 60 por segundo. O `Move` e o `Aim`: 23, 51 e 3,1 kB/s. Com o `Charge` e o `Release`: 33, 61 e 3,7 kB/s. Montar um datagrama custa 0,20 µs; receber e filtrar um custa 1,0 µs.
- **Como se muda:** a janela de repetição é `party/net/remote_commands.py:13` `RESEND_TICKS`.
- **Porquê assim:** no TCP, um segmento perdido segura todos os que vêm atrás (head-of-line, Expanded p.15). Confirmar a receção ficou de lado: pedia um campo novo no estado, que é um contrato.
- **Perguntas:**
  - *Porque UDP, se o UDP perde pacotes?* A repetição em cada datagrama cobre as perdas, e um comando nunca espera por um reenvio.
  - *Como é que o anfitrião não aplica um comando duas vezes?* Pelo tick. Recusa os comandos com tick igual ou mais antigo do que o último que aceitou.
  - *E na revanche, com os ticks de volta ao 0?* O número da partida vai à frente, e os datagramas de outra partida vão fora.
- **Slides:** 57: «Rede: comandos por UDP, repetidos».
- **Mais:** [`p08_rede.md`](../p08_rede.md), «Comandos por UDP, repetidos».

### Estado por UDP, desenhado com atraso: interpolação (P8 pp.11 e 20; Expanded pp.31–33)

- **Dizer:** «No convidado, o disco anda suave mesmo quando se perdem pacotes. O anfitrião manda uma fotografia do jogo em cada tick. O convidado guarda algumas e desenha 3 ticks atrás da mais recente, a passar suavemente de uma para a seguinte, como um vídeo em direto com reserva. É a replicação de snapshots com um buffer de interpolação (P8 Expanded p.33).»
- **Abrir:** `party/net/remote_state.py:89` `RemoteStates`: o `PLAYOUT_DELAY_TICKS` (12), o `advance` (154) e o `frame` (222), que devolve o estado anterior, o atual e o alpha.
- **Todos os sítios:**
  - `party/net/remote_state.py:12–16` `PLAYOUT_DELAY_TICKS`, `CHECK_SAMPLES`, `JUMP_LAG_TICKS`, `MAX_READ_PER_TICK` e `OPENING_TICKS`: a reserva e o seu acerto.
  - `party/net/remote_state.py:19` `PlayoutCounts`: os contadores (holds, saltos, recomeços).
  - `party/net/remote_state.py:43` `StateCodec`: o codec que cada minijogo escolhe (ADR 0048).
  - `party/net/remote_state.py:55` `PackCodec`: o estado inteiro.
  - `party/net/remote_state.py:71` `StateSender`: o `datagram` (82) junta o cabeçalho e o codec.
  - `party/net/remote_state.py:89` `RemoteStates`: o lado do convidado. O `receive` (141) e o `begin_frame` (145); o `advance` (154) e o `frame` (222), um Double Buffer (P4 p.23); o `_check` (239) salta ou espera para voltar aos 3 ticks (254–259); o `_start_over` (261), o `_prune` (278) e o `_take` (284).
  - `party/net/remote_match.py:74` `StateSender`: criado no `HostMatch`.
  - `party/net/remote_match.py:104` `HostMatch.advance`: manda um estado por tick.
  - `party/net/remote_match.py:139` `RemoteStates`: criado no `GuestMatch`.
  - `party/net/remote_match.py:177` `GuestMatch.advance` e `:183` `begin_frame`.
  - `party/net/remote_match.py:192–193`: `self._states.advance()` e `self._states.frame(self._step.alpha)`.
  - `party/core/interpolation.py:4` `lerp`: a conta da interpolação. Usam-na `party/minigames/hockey/renderer.py:137–138` e `:200–201`, `party/minigames/paint/renderer.py:182` e `party/minigames/petanque/renderer.py:149` e `:153–154`.
  - `party/screens/room_match.py:71` `playout_lines` e `:80` `PlayoutCountsPanel`: os contadores aparecem com o F3 (253–255).
- **Números:** o datagrama do estado do hóquei tem 52 bytes de dados (80 no datagrama IP): 4,8 kB/s. O anfitrião gasta 0,3 µs por tick; o convidado gasta 3,7 a 3,9 µs por tick, e o `frame` 0,1 µs. O taco do convidado tem 84 a 117 ms de atraso (contas); a 30 estados por segundo seriam 150 a 184 ms.
- **Como se muda:** `party/net/remote_state.py:12` `PLAYOUT_DELAY_TICKS`. Com 1, interpola só entre os dois últimos estados, sem reserva.
- **Porquê assim:** interpolar só entre os dois últimos dava um solavanco em cada perda. Extrapolar falhava nas colisões: o disco atravessava a parede. O estado vai a 60 por segundo e não a 30, porque o convidado não prevê o próprio taco (ADR 0027).
- **Perguntas:**
  - *O que é interpolar?* Desenhar um ponto entre duas posições conhecidas, pela fração do tempo que passou (`lerp`).
  - *Porquê 3 ticks de atraso?* Para aguentar dois estados perdidos seguidos. Cada tick a mais custa 16,7 ms no taco do convidado.
  - *Isto está nos slides?* Sim: o buffer de interpolação está na P8 Expanded p.33, e a previsão e a reconciliação nas pp.34–35. Estas duas não as fizemos.
- **Slides:** 58: «Rede: interpolação no convidado».
- **Mais:** [`p08_rede.md`](../p08_rede.md), «Estado por UDP, desenhado com atraso».

### A Pinta em rede: só as casas que mudaram, abaixo do MTU (P8 pp.7 e 20; Expanded p.40)

- **Dizer:** «Na Pinta em rede, o chão do convidado fica igual ao do anfitrião, mesmo com metade dos pacotes perdidos. O chão tem 1200 casas: mandá-lo inteiro em cada tick dava 1468 bytes, quase o limite de um pacote. Por isso vão só as casas que mudaram nos últimos 8 ticks, e o chão inteiro uma vez por segundo. São as diferenças da P8 p.20, sempre abaixo do MTU da p.7.»
- **Abrir:** `party/minigames/paint/codec.py:28` `PaintCodec`: o `encode` (48) escolhe entre o chão inteiro e as mudanças (61–65). Depois `party/minigames/paint/codec.py:94` `_apply_changes`, com o `if ticks[cell] < tick` (105).
- **Todos os sítios:**
  - `party/minigames/paint/codec.py:9` `MATCH_HEADER`: a Pinta importa o cabeçalho da rede.
  - `party/minigames/paint/codec.py:11–12` `MAX_UDP_PAYLOAD` e `MAX_PAYLOAD`: 1472 bytes, o limite de um pacote.
  - `party/minigames/paint/codec.py:13` `REPEAT_TICKS`: cada mudança vai em 8 pacotes.
  - `party/minigames/paint/codec.py:14` `KEYFRAME_TICKS`: o chão inteiro a cada 60 ticks, um segundo.
  - `party/minigames/paint/codec.py:15–16` `KEYFRAME` e `CHANGES`: os dois tipos de pacote.
  - `party/minigames/paint/codec.py:20–24` `_COUNT`, `_CHANGE` (`"!HB"`, 3 bytes: a casa e a cor), `HEAD_SIZE` e `MAX_CHANGES`.
  - `party/minigames/paint/codec.py:48` `encode`: no anfitrião.
  - `party/minigames/paint/codec.py:67` `decode`, `:85` `_apply_floor` e `:94` `_apply_changes`: no convidado.
  - `party/net/remote_state.py:43` `StateCodec`: o Protocol que o `PaintCodec` cumpre.
  - `party/net/datagrams.py:12` `MAX_DATAGRAM`: o mesmo 1472, escrito outra vez.
  - `party/net/datagrams.py:84–91` `EMSGSIZE`: um datagrama grande demais conta em `dropped`.
  - `party/minigames/paint/state.py:12–14` `COLUMNS`, `ROWS` e `CELLS`: 40 × 30 casas.
  - `party/minigames/paint/state.py:126` `seed` e `:171`: a semente vai em todos os estados, 4 bytes.
  - `party/net/lobby.py:48` `START`: leva a semente por TCP, no começo da partida.
  - `party/net/lobby.py:466` `draw_seed`, `:497` e `:435`: o anfitrião tira a semente; os dois guardam o `match_seed`.
  - `party/matches.py:252` `match_seed`: o `paint_in_room` passa `partial(PaintSimulation, lobby.match_seed)` e o `PaintCodec`.
  - `party/minigames/paint/renderer.py:151` e `:197–201` `_draw_blocks`: o desenho gera a arena a partir da semente do estado.
- **Números:** medido a 1 dez, numa partida de 60 s, IA contra IA. O datagrama médio passa de 1468 bytes (chão inteiro) para 300 (só as mudanças); o maior tem 1469, um keyframe, abaixo dos 1472. O débito passa de 88 para 18 kB/s. Com 10, 30 e 50% de perdas, o chão do convidado ficou igual ao do anfitrião. Montar um pacote custa 14 µs; ler um custa 62 µs.
- **Como se muda:** `party/minigames/paint/codec.py:13` `REPEAT_TICKS` e `:14` `KEYFRAME_TICKS`.
- **Porquê assim:** a diferença para o último estado confirmado pelo convidado ficou de lado: pedia confirmações nos comandos e um estado por convidado no anfitrião. Comprimir o chão também ficou de lado: no pior caso passava o MTU.
- **Perguntas:**
  - *O que é o MTU?* O maior pacote que a rede passa sem o partir: 1500 bytes na Ethernet. Tirando os cabeçalhos IP (20) e UDP (8), sobram 1472 para os dados (P8 p.7).
  - *Porque não mandar só o que mudou desde o tick anterior?* Se esse pacote se perdesse, o convidado nunca sabia da mudança. Por isso cada mudança vai em 8 pacotes.
  - *Como é que os dois PCs têm a mesma arena?* A semente vai no `Start` do lobby, por TCP, e também em todos os estados (4 bytes). Cada PC gera os mesmos blocos a partir dela.
- **Slides:** 59: «Rede: o chão da Pinta abaixo do MTU».
- **Mais:** [`p08_rede.md`](../p08_rede.md), «A Pinta em rede».

### Partida em rede: quem simula, previsão, batota (P8 p.11; Expanded pp.28, 30, 34–35, 42 e 43)

- **Dizer:** «Numa partida em rede, só o PC que criou a sala corre o jogo. O outro manda as teclas e desenha o que recebe. O anfitrião é a autoridade: o convidado propõe, o anfitrião decide (P8 Expanded p.30), e por isso o convidado não consegue fazer batota com o estado. O convidado não prevê o próprio taco; a previsão está na Expanded pp.34–35 e ficou de fora.»
- **Abrir:** `party/net/remote_match.py:73` `GameLoop`, dentro do `HostMatch` (55): `GameLoop(simulation, (keyboard, self._guest), FixedStep())`, onde o convidado é só mais um controlador. Depois `party/net/remote_match.py:118` `GuestMatch`, que não corre o minijogo.
- **Todos os sítios:**
  - `party/net/remote_match.py:18–20` `PEER_SILENCE_NS`, `HOST_SEAT` e `GUEST_SEAT`: o prazo da queda (3 s) e os lugares.
  - `party/net/remote_match.py:23` `MatchPort`: a porta que a partida usa.
  - `party/net/remote_match.py:31` `PeerSilence`: a queda vê-se pelo silêncio (Expanded p.43); o `update` (44).
  - `party/net/remote_match.py:55` `HostMatch`: corre o minijogo, com o `NetworkController` (71), o `GameLoop` (73) e o `StateSender` (74); o `advance` (104) manda um estado por tick.
  - `party/net/remote_match.py:118` `GuestMatch`: não corre o minijogo. O `CommandSender` (138), o `RemoteStates` (139) e o `_alive` (141); o `advance` (177), com o envio (191) e o desenho dos estados (192–193).
  - `party/matches.py:222` `match_in_room`: o anfitrião recebe um `HostMatch`; o convidado, um `GuestMatch`, que só usa o `initial_state()` (236–238).
  - `party/matches.py:241` `hockey_in_room`, `:246` `paint_in_room` e `:255` `petanque_in_room`: uma partida por minijogo.
  - `party/matches.py:271` `ROOM_MATCHES` e `:278` `room_match`: a escolha do minijogo.
  - `party/net/datagrams.py:15` `MAX_READ_PER_FRAME`: 30 leituras por frame (Expanded p.28).
  - `party/net/datagrams.py:18` `UdpPort`: o `bind` (38), sem bloquear (39), o `aim` (50), o `send` (54) e o `receive` (65). Um `ConnectionResetError` (78) conta em `resets`; um `EMSGSIZE`, em `dropped` (84–91); um remetente que não é o outro PC (93), em `strangers`.
  - `party/net/datagrams.py:104` `open_port`.
  - `party/net/session.py:87` `hosting`: diz quem é o anfitrião.
  - `party/screens/room_match.py:117` `RoomMatchScreen`: o `match.advance(frame_ns)` (241); se o outro se calar, `session.lose()` (242–243).
  - `party/app.py:283` `room_match`.
  - Contra a batota: `party/core/commands.py:44` `_check_axis` põe os eixos em [-1, 1]; `party/core/state.py:91` e `:117` recusam estados inválidos; `party/net/remote_commands.py:126–135` deita fora os comandos inválidos ou velhos; `party/net/datagrams.py:93` só aceita o IP e a porta do outro PC.
- **Números:** uma leitura vazia custa 1,7 µs, e um `sendto` 4,1 µs. O máximo é de 30 leituras por frame; o prazo de 3 s são 180 datagramas. O datagrama de presença tem 1 byte (29 no datagrama IP). O frame do anfitrião custa 89,5 µs, dos quais 78,3 são o tick do hóquei; o do convidado, 8,7 µs.
- **Como se muda:** o prazo da queda é `party/net/remote_match.py:18` `PEER_SILENCE_NS`; as leituras por frame, `party/net/datagrams.py:15` `MAX_READ_PER_FRAME`.
- **Porquê assim:** o `HostMatch` tem um `GameLoop` (composição); um modo de rede dentro do ciclo enchia de `if` o jogo contra a IA. Não há thread no UDP, porque a leitura vazia custa 1,7 µs (ADR 0031). Sem previsão, o estado vai a 60 por segundo para baixar o atraso (ADR 0026 e 0027).
- **Perguntas:**
  - *O que é a autoridade do servidor?* Só um lado corre as regras. O outro manda pedidos (comandos), e o servidor decide e devolve o resultado (P8 Expanded p.30).
  - *Como sabem que o outro PC saiu, se o UDP não tem ligação?* Pelo silêncio: os dois mandam em todos os ticks, e 3 s sem nada é uma queda.
  - *O convidado pode fazer batota?* Só manda comandos, validados pelo anfitrião, que corre as regras. A porta só aceita o outro PC, mas isto não é autenticação: quem forjar o endereço de origem passa.
- **Slides:** 54: «Rede: quem corre o jogo».
- **Mais:** [`p08_rede.md`](../p08_rede.md), «Partida em rede».

### A petanca em rede: os lançamentos por TCP (P8 pp.11, 14–17 e 20)

- **Dizer:** «Na petanca em rede, quando o convidado larga a tecla, a bola sai no anfitrião com a mira e a força que o convidado via no ecrã. O lançamento tem de chegar uma vez e exato, por isso vai por TCP, pela ligação do lobby. O rodar da mira e o estado continuam por UDP. É a escolha entre TCP e UDP da P8 p.11, mensagem a mensagem.»
- **Abrir:** `party/minigames/petanque/room.py:10` `ThrowSender`: o `poll` (28), que no `Release` manda `self._send(state.aim, state.charge)` (33–35). Depois, no anfitrião, `party/minigames/petanque/simulation.py:335` `_remote_throw`.
- **Todos os sítios:**
  - `party/minigames/petanque/room.py:10` `ThrowSender` e `:28` `poll`: um lançamento por vez (33–35).
  - `party/net/lobby.py:49` `THROW`: `"!BBff"`, 10 bytes.
  - `party/net/lobby.py:119` `Throw`: recusa uma mira que não seja finita e uma carga fora de [0, 1].
  - `party/net/lobby.py:221` `ThrowInbox`: o `put` (231), o `take` (234) e o `clear` (238), uma Event Queue.
  - `party/net/lobby.py:473` `throws`: a caixa do anfitrião.
  - `party/net/lobby.py:486–488`: só aceita o `Throw` com o número da partida.
  - `party/net/lobby.py:499` `clear`: esvazia a caixa no `Start`.
  - `party/net/lobby.py:539` `throw`: o `GuestLobby` manda o `Throw` por TCP.
  - `party/minigames/petanque/simulation.py:131` `ThrowSource`: o Protocol da caixa.
  - `party/minigames/petanque/simulation.py:167`: o construtor, com o `remote_seat` e o `throws`.
  - `party/minigames/petanque/simulation.py:247` `start_throw`: prende a mira no `AIM_LIMIT` (253).
  - `party/minigames/petanque/simulation.py:278` `_play`: tira o lançamento remoto (283) e lança-o (288–289).
  - `party/minigames/petanque/simulation.py:314`: o `Release` do lugar remoto não lança.
  - `party/minigames/petanque/simulation.py:335` `_remote_throw`: o `take` (341); um lançamento fora de vez vai fora (342); a carga fica em [0, 1] (345).
  - `party/matches.py:255` `petanque_in_room`: o anfitrião passa `throws=lobby.throws` (263); o convidado embrulha o teclado no `ThrowSender` (266). Em rede não há desfazer.
- **Números:** o `Throw` tem 10 bytes, uma vez por lançamento. O estado tem 111 bytes (110 mais o número da partida), 60 por segundo. Na rede junta-se meia ida e volta: 60 a 277 ms no hotspot.
- **Como se muda:** o formato está em `party/net/lobby.py:49` `THROW` e na classe `Throw` (119). As regras que o anfitrião confere estão em `party/minigames/petanque/simulation.py:335–345`.
- **Porquê assim:** o `Release` por UDP, como no hóquei, ficou de lado: o anfitrião lançava com a carga que tivesse quando ele chegasse (ADR 0054). A petanca toda por TCP também: os estados ficavam presos atrás de um segmento perdido.
- **Perguntas:**
  - *Porque não tudo por TCP, se é por turnos?* Porque as bolas rolam em tempo real, e um segmento perdido atrasava todos os estados a seguir.
  - *E se o convidado largar duas vezes?* O `ThrowSender` só manda um por vez, e o anfitrião deita fora o que chegar fora de vez.
  - *O convidado pode fazer batota com a força?* Pode escolher qualquer força entre 0 e 1, como o jogador do anfitrião. O anfitrião confere a vez e o limite da mira, que são as regras.
- **Slides:** 56: «Rede: o lobby e os lançamentos por TCP».
- **Mais:** [`p08_rede.md`](../p08_rede.md), «A petanca em rede».

## P9 Game engines

### Scene graph: a interface como uma árvore (P9 p.16)

- **Dizer:** «O menu e o marcador são uma árvore de nós. Cada nó guarda a posição em relação ao pai, e mexer no pai leva os filhos: o «>» do menu é filho da linha escolhida, por isso mudar a escolha é mudá-lo de pai. É o scene graph da P9 p.16.»
- **Abrir:** `party/ui/node.py:12` `Node`: o deslocamento ao pai, os filhos e o `draw`, que soma os deslocamentos enquanto desce da raiz.
- **Todos os sítios:**
  - `party/ui/node.py:12` `Node`: o nó, com o pai, os filhos e o desenho em árvore.
  - `party/ui/node.py:87` `ImageNode`: um nó que mostra uma imagem, como um texto já escrito.
  - `party/ui/node.py:105` `BoxNode`: um nó que pinta um retângulo de uma cor.
  - `party/ui/panel.py:16` `column`: um painel, o fundo com as linhas penduradas, cada uma centrada.
  - `party/screens/menu_panel.py:21` `MenuPanel`: o painel dos menus; o «>» é filho da linha escolhida.
  - `party/core/hud.py:105` `_root`: a árvore do marcador, montada uma vez, ao nascer; o «TU» é filho do lado do número.
  - `party/screens/room_match.py:106` `column`: com o F3 em rede, o painel dos contadores do convidado.
- **Como se muda:** a distância do «>» à linha é o `MARKER_GAP`, em `party/screens/menu_panel.py:16` `MARKER_GAP`; muda-se o número e o marcador anda em todos os menus.
- **Porquê assim:** mexer no pai leva os filhos, por isso mudar a escolha ou o tamanho de um número não obriga a recalcular as outras posições. O ecrã ficou igual ao de antes, píxel a píxel, e o desenho custa menos de 1% do frame.
- **Perguntas:**
  - *As posições relativas ao pai estão no slide?* Não. É como os engines usam a árvore, por exemplo o `Node2D` do Godot.
  - *Um nó pode ter dois pais?* Não. Pô-lo debaixo de outro tira-o do primeiro; pô-lo debaixo de si próprio dá erro, porque a árvore dava a volta e o desenho nunca acabava.
- **Mais:** [`p09_engines.md`](../p09_engines.md), «Scene graph».

### ECS e data oriented design: as gotas da Pinta (P9 pp.7–8)

- **Dizer:** «Quando uma bola de tinta cai, salta em gotas. Cada gota é só um índice; cada característica, como a posição ou a velocidade, é um array com a de todas as gotas. Duas funções, `fly` e `land`, correm sobre os arrays de uma vez. É um ECS com data oriented design, da P9 pp.7–8.»
- **Abrir:** `party/minigames/paint/drops.py:11` `Drops`: os componentes `seat`, `x`, `y`, `z`, `vx`, `vy` e `vz`, um `array` cada.
- **Todos os sítios:**
  - `party/minigames/paint/drops.py:11` `Drops`: os componentes, feitos uma vez; uma gota que sai troca com a última, por isso nenhum tick cria objetos.
  - `party/minigames/paint/drops.py:65` `fly`: o sistema do voo em arco.
  - `party/minigames/paint/drops.py:88` `land`: o sistema da gota que chega ao chão, pinta e sai.
  - `party/minigames/paint/simulation.py:169` `_splash`: a bola que cai lança uma gota por cada direção do tiro.
  - `party/minigames/paint/simulation.py:134` `fly`: em cada tick, o `_play` corre os dois sistemas.
  - `party/minigames/paint/state.py:18` `MAX_DROPS`: no máximo 16 gotas no ar, para o estado caber num datagrama.
- **Números:** o ECS é 8 vezes mais rápido do que um `Sprite` do pygame por gota e gasta metade da memória de um objeto por gota, mas em Python é 2 vezes mais lento do que esse objeto, porque cada leitura de um array cria um `float`. No jogo, o tick da Pinta passou de 69–73 para 94–96 µs (medido na #25, quando o máximo era 18 gotas).
- **Como se muda:** quantas gotas salta cada bola é o número de direções do tiro, no JSON dos tiros (ver Prototype); o máximo no ar é o `MAX_DROPS`.
- **Porquê assim:** é a matéria, não cria objetos em cada tick e gasta metade da memória. Ficou de lado tratar o array inteiro com `map`: a 10 000 gotas dava 4,6 ms, ainda mais lento do que os objetos (3,6 ms).
- **Perguntas:**
  - *Se é mais lento do que objetos, porque o usam?* Porque é a matéria, não cria objetos e gasta metade da memória. Com poucas gotas, a diferença é de microssegundos, bem abaixo de 1% do frame. O DOD ganha velocidade em C; em Python, ganha memória.
  - *As bolas também são ECS?* Não. São `Body` da física, um objeto cada: são poucas e chocam com os jogadores.
- **Mais:** [`p09_engines.md`](../p09_engines.md), «ECS e data oriented design».

### Subsistemas e dependências (P9 pp.4–6 e 9–16)

- **Dizer:** «O jogo divide-se em pacotes que só dependem para baixo: a física e a interface não conhecem o jogo, a rede só conhece o núcleo, e a `app.py` monta tudo.»
- **Abrir:** a árvore de `party/` no explorador do VS Code, e `party/app.py:250` `run`, onde tudo se monta.
- **Mais:** [`p09_engines.md`](../p09_engines.md), «Subsistemas e dependências»; [`visita/02_pastas.md`](visita/02_pastas.md).

## P10 IA

A FSM do NPC do hóquei está na P5, acima. Aqui fica como ele decide onde defender, e as outras IAs.

### NPC do hóquei: prevê o disco simulando a física (P10 pp.4–5)

- **Dizer:** «Contra a IA no hóquei, a IA defende onde o disco vai chegar, e não onde ele está. Para o saber, corre a física do próprio jogo num mundo à parte, só com o disco, até ele cruzar a linha de guarda. A atacar, remata para o lado da baliza longe do taco do jogador. É um NPC da P10 pp.4–5, com uma máquina de estados.»
- **Abrir:** `party/minigames/hockey/ai.py:115` `LookAhead`: o `crossing_y` (143), com o ciclo `self._world.step(STEP)` (149–152).
- **Todos os sítios:**
  - `party/minigames/hockey/ai.py:45` `LEAD_SECONDS` e `:47` `POST_AIMS`: a antecipação e as miras aos postes.
  - `party/minigames/hockey/ai.py:51–53` `LOOK_AHEAD_SECONDS`, `LOOK_AHEAD_STEPS` e `STEP`: até onde a previsão olha, 1,5 s.
  - `party/minigames/hockey/ai.py:56` `TRAJECTORY_EVENTS`: os eventos que mudam o caminho do disco.
  - `party/minigames/hockey/ai.py:61` `Mode`, `:69` `Cue`, `:78` `TRANSITIONS`, `:89` `OUTPUTS` e `:99` `step`: a FSM (P5, acima).
  - `party/minigames/hockey/ai.py:122` `__init__`: o `LookAhead` monta um `PhysicsWorld` só com o disco e a arena.
  - `party/minigames/hockey/ai.py:129` `shot_is_clear`: a linha de tiro está livre? Usa o `time_of_impact`.
  - `party/minigames/hockey/ai.py:156` `HockeyAI`: o NPC. O `_look_ahead` (186) e o `poll` (204), que recalcula uma vez por remate (213); o `_cues` (225), o `_aim` (247) e o `_guard` (259); o `_guard_y` (282) chama o `crossing_y` (288); o `_strike_point` (294), o `_round_the_puck` (336), o `_retreat` (370) e o `_lead` (448); o `_post` (381) escolhe o poste longe do taco do rival.
  - `party/minigames/hockey/simulation.py:133` `new_puck` e `:140` `add_arena`: os mesmos corpos da partida.
  - `party/physics/collision.py:212` `time_of_impact`.
  - `party/matches.py:43` `HockeyAI(seat=1)`: o NPC no lugar 1.
- **Números:** a previsão custa 3,7 a 4,8 ms, uma vez por remate. Em 200 000 ticks, a IA marca 156 golos, com 0 autogolos. Os autogolos passaram de 374 para 0 com o disco parado, e de 409 para 3 a deslizar. A atacar, o tick passou de ~4,8 para ~6,8 µs.
- **Como se muda:** o horizonte é `party/minigames/hockey/ai.py:51` `LOOK_AHEAD_SECONDS` e a antecipação `party/minigames/hockey/ai.py:45` `LEAD_SECONDS`. As transições estão no `TRANSITIONS` (78).
- **Porquê assim:** correr a física, e não fazer contas de reflexão, que só viam as paredes retas (ADR 0019).
- **Perguntas:**
  - *O que é um NPC?* Uma personagem que o computador controla (P10 pp.4–5). Percebe o estado, decide e age; esta divisão não vem dos slides.
  - *Como é que a IA sabe onde defender?* Corre a física do jogo num mundo à parte até o disco cruzar a linha de guarda.
  - *A IA é justa?* Lê o mesmo estado que o ecrã mostra, mas com exatidão. Não tem erro nem tempo de reação.
- **Slides:** 60: «NPC do hóquei: prever o disco».
- **Mais:** [`p10_ia.md`](../p10_ia.md), «NPC: a IA do hóquei».

### NPC simples da petanca: inverte a física (P10 pp.4–5)

- **Dizer:** «O NPC simples da petanca rola cada bola para parar mesmo antes do bolim. Em vez de procurar, inverte a física: a bola para a d = r + a·r², e a IA resolve essa equação de 2.º grau para saber a força. Não está no menu, porque os três níveis usam a procura. Serve de adversário de referência e de fórmula para comparar com a rede neuronal.»
- **Abrir:** `party/minigames/petanque/ai.py:39` `charge_for`: a fórmula resolvente (47) e a passagem do alcance à carga (48). Depois `party/minigames/petanque/ai.py:74` `PointingPlanner`.
- **Todos os sítios:**
  - `party/minigames/petanque/ai.py:26` `THINK_TICKS`: meio segundo de espera, para o jogador ver de quem é a vez.
  - `party/minigames/petanque/ai.py:33` `SHORT_OF_JACK`: quanto antes do bolim a bola deve parar.
  - `party/minigames/petanque/ai.py:36` `MISTAKES`: os erros de propósito, numa lista que roda.
  - `party/minigames/petanque/ai.py:39` `charge_for`: a inversa da travagem.
  - `party/minigames/petanque/ai.py:52` `plan_throw`: a mira por `atan2` e a carga.
  - `party/minigames/petanque/ai.py:74` `PointingPlanner`: o NPC simples; tira o erro seguinte (85).
  - `party/minigames/petanque/ai.py:91` `PetanqueAI`: o `PointingPlanner` é o planeador por omissão (106); o `poll` (114) e o `_think` (147).
  - `party/minigames/petanque/search.py:45` `formula_inverse`: a mesma fórmula, como inversa da procura quando não se usa a rede.
  - `party/minigames/petanque/simulation.py:62` `stop_distance`: a física que a fórmula inverte.
- **Números:** a 1.ª bola para a 27,5 do bolim, com 28 planeado. Dois NPC um contra o outro acabam aos 105 s, 5–2. Os três níveis ganham-lhe 10–0.
- **Como se muda:** a distância ao bolim é `party/minigames/petanque/ai.py:33` `SHORT_OF_JACK`, e os erros são `party/minigames/petanque/ai.py:36` `MISTAKES`.
- **Porquê assim:** para um lançamento num campo vazio, a física tem solução exata. A procura só entra quando a IA escolhe entre jogadas.
- **Perguntas:**
  - *Porque é que o NPC simples não usa o MINIMAX?* Só tem uma jogada possível, por isso não há nada a escolher. Os níveis do menu usam a procura.
  - *Os erros são ao acaso?* Não: vêm de uma lista que roda, para o mesmo jogo correr igual nos testes.
- **Slides:** 65: «Rede neuronal: a mira e a força da petanca», que compara a rede com o NPC simples.
- **Mais:** [`p10_ia.md`](../p10_ia.md), «NPC simples: a IA da petanca».

### PCG: a arena da Pinta gerada por semente (P10 p.6)

- **Dizer:** «Cada partida da Pinta contra a IA tem os blocos noutros sítios. Um gerador de números ao calhas, começado por uma semente, põe três blocos na metade esquerda, com regras (folgas, longe das partidas), e espelha-os na direita. A mesma semente dá a mesma arena em qualquer PC. É geração procedural de conteúdo (PCG), na P10 p.6.»
- **Abrir:** `party/minigames/paint/arena.py:87` `generate_arena`: o `random.Random(seed)` (99), as tentativas (100–110) e o espelho (111).
- **Todos os sítios:**
  - `party/minigames/paint/arena.py:23` `CELL_SIZE` e `:27` `START`: o tamanho das casas e as partidas.
  - `party/minigames/paint/arena.py:31–36` `BLOCKS_PER_SIDE`: as regras. Três blocos por lado, de 2 a 4 casas (`MIN_BLOCK_CELLS`, `MAX_BLOCK_CELLS`), 2 casas de folga (`MIN_GAP`), 60 unidades longe das partidas (`CLEARANCE`) e até 200 tentativas (`MAX_TRIES`).
  - `party/minigames/paint/arena.py:41` `Block`: o `mirrored` (49), o `apart_from` (53) e o `distance_to` (62).
  - `party/minigames/paint/arena.py:71` `Arena` e `:81` `_clear`.
  - `party/minigames/paint/arena.py:98` `OPEN_SEED`: a semente 0 dá o chão sem blocos.
  - `party/minigames/paint/arena.py:112–117` `blocked`: a grelha das casas tapadas, um byte por casa.
  - `party/minigames/paint/state.py:20–21` `OPEN_SEED` e `MAX_SEED`, `:28` `_SEED`, `:126` `seed`, `:150` (a validação) e `:171`: a semente vai no estado.
  - `party/minigames/paint/simulation.py:67` `_block_body`: os blocos são corpos parados da física.
  - `party/minigames/paint/simulation.py:100` e `:103`: o `PaintSimulation(seed)` gera a arena.
  - `party/minigames/paint/simulation.py:120–121`: os blocos entram no mundo da física; a `:248` põe a semente no estado.
  - `party/physics/world.py:149` e `:171–172`: um corpo no ar não toca em nada, por isso as bolas voam por cima dos blocos.
  - `party/minigames/paint/renderer.py:128`, `:151` e `:197–201` `_draw_blocks`: o desenho gera a arena a partir da semente.
  - `party/minigames/paint/ai.py:83` e `:137–138`: a IA também a gera, a partir da semente do estado.
  - `party/matches.py:50` `seed`: `random.randint(OPEN_SEED + 1, MAX_SEED)`, contra a IA.
  - `party/matches.py:252`, `party/net/lobby.py:466` e `:497`: em rede.
- **Números:** gerar uma arena custa cerca de 50 µs, uma vez por partida. O tick da Pinta passa de 116–123 µs sem blocos para 167–176 µs com os blocos da semente 5, cerca de 1% do frame. Um flood fill confirma, em 200 sementes, que o chão fica ligado.
- **Como se muda:** o número, o tamanho e as folgas dos blocos estão em `party/minigames/paint/arena.py:31–36`. Para uma arena fixa, usa-se sempre a mesma semente em `party/matches.py:50` `seed`; com 0, não há blocos.
- **Porquê assim:** vai a semente e não os blocos, que eram mais 1200 bytes por estado. As folgas garantem um chão jogável por construção; gerar e depois confirmar com uma procura ficou de lado.
- **Perguntas:**
  - *O que é PCG?* Fazer o conteúdo do jogo com um programa, em vez de o desenhar à mão (P10 p.6).
  - *O que é uma semente?* O número com que começa a sequência ao calhas. A mesma semente dá a mesma sequência, e por isso a mesma arena.
  - *Como garantem que a arena é jogável?* Com 2 casas de folga e 60 unidades longe das partidas e das marcas. Os testes provam-no com um flood fill em 200 sementes.
- **Slides:** 61: «PCG: a arena da Pinta».
- **Mais:** [`p10_ia.md`](../p10_ia.md), «PCG».

### A*: a IA da Pinta contorna os blocos (P10 p.13; peças da procura na p.9)

- **Dizer:** «Na Pinta contra a IA, com o F3 vê-se a linha do caminho que a IA vai andar à volta dos blocos. É o A* da P10 p.13: na grelha de casas, tira sempre a casa com o menor f = g + h, o custo desde a partida mais uma estimativa do que falta. A estimativa, a distância octil, nunca exagera, por isso o caminho é o mais curto.»
- **Abrir:** `party/minigames/paint/pathfinding.py:33` `find_path`: a fronteira num heap (43–45), a chegada (46–52) e as vizinhas (56–70).
- **Todos os sítios:**
  - `party/minigames/paint/pathfinding.py:9–10` `STRAIGHT` e `DIAGONAL`: 1 e √2.
  - `party/minigames/paint/pathfinding.py:12` `STEPS`: as 8 vizinhas.
  - `party/minigames/paint/pathfinding.py:15` `octile`: a heurística, admissível.
  - `party/minigames/paint/pathfinding.py:25` `path_cost`: o custo de um caminho.
  - `party/minigames/paint/pathfinding.py:33` `find_path`: o `best`, que é o g (41), e o `came_from` (42); a fronteira guarda (f, g, casa) (43) e salta as entradas velhas (53); não corta cantos de blocos (64); mete na fila com f = g + h (70).
  - `party/minigames/paint/ai.py:15` `RETARGET_TICKS`: volta a escolher duas vezes por segundo.
  - `party/minigames/paint/ai.py:44` `AIPaths`: o caminho, para o desenho.
  - `party/minigames/paint/ai.py:55` `PaintAI`: o NPC da Pinta.
  - `party/minigames/paint/ai.py:134` `_choose`: só anda por A* se a casa a pintar estiver fora de alcance (146–148); escreve o caminho em `self._paths` (150), o `AIPaths`.
  - `party/minigames/paint/ai.py:152` `_pickup_path`: compara o seu caminho até à marca com o do adversário (159–163).
  - `party/minigames/paint/ai.py:167` `_follow`: anda casa a casa.
  - `party/minigames/paint/renderer.py:224` `_draw_grid`: desenha o caminho (235–238).
  - `party/core/keyboard.py:13` `DEBUG_KEY`: o F3, que liga o debug em `party/app.py:206–209`.
  - `party/app.py:267` `AIPaths` e `party/matches.py:51` `PaintAI(1, paths)`.
- **Números:** medidos 1000 caminhos: 0,26 ms cada, de mediana, 0,41 ms em média e 3,5 ms no pior caso. Há 48 caminhos numa partida de 60 s, e o tick sobe 4 a 6 µs. A IA acaba com 37% do chão (35% com blocos), contra 25% antes. Na semente 7, o A* tira 36 casas da fila e o Dijkstra 1091 ([`visita/06_pinta.md`](visita/06_pinta.md), experiência 8).
- **Como se muda:** os custos e as vizinhas estão em `party/minigames/paint/pathfinding.py:9–12`. De quanto em quanto tempo recalcula: `party/minigames/paint/ai.py:15` `RETARGET_TICKS`.
- **Porquê assim:** a distância octil, e não a de Manhattan, que exagerava com diagonais. Recalcula duas vezes por segundo, e não em cada tick.
- **Perguntas:**
  - *O que é o A\*?* Uma procura informada: escolhe sempre a casa com menor f = g + h (P10 p.13).
  - *O que são g, h e f?* g é o custo desde a partida; h é a estimativa do que falta; f = g + h.
  - *Porque é que o caminho é o mais curto?* A heurística nunca diz mais do que o custo real (admissível; isto não vem do slide). Com h = 0, é o Dijkstra.
- **Slides:** 62: «A\*: a IA da Pinta contorna os blocos».
- **Mais:** [`p10_ia.md`](../p10_ia.md), «A\*».

### Agente que resolve problemas, árvore de jogo e MINIMAX: a petanca média e difícil (P10 pp.9–11)

- **Dizer:** «Na petanca, nos níveis médio e difícil, a IA escolhe entre aproximar-se do bolim e tirar uma bola do adversário. Experimenta 9 ou 10 lançamentos na física do próprio jogo: 9 pontos à volta do bolim e, se o outro tiver bola em jogo, um tiro. No difícil, simula também o lançamento seguinte, que é do adversário se a IA ficou com o ponto, e fica com o lançamento que deixa a melhor mesa no pior caso. É um agente que resolve problemas (P10 pp.8–9), numa árvore de jogo com MINIMAX (p.11) e uma função de avaliação (p.10).»
- **Abrir:** `party/minigames/petanque/search.py:168` `minimax`: a folha (175) e o `max` ou o `min` conforme quem lança (185). Depois `party/minigames/petanque/search.py:65` `throws`, os operadores, e `party/minigames/petanque/search.py:153` `LookAhead.throw`, o sucessor.
- **Todos os sítios:**
  - `party/minigames/petanque/simulation.py:115` `Table`: o estado (P10 p.9); o `table` (205) e o `set_table` (214) leem-no e põem-no.
  - `party/minigames/petanque/search.py:26–28` `ROLL_TICKS`, `MEDIUM_DEPTH` e `HARD_DEPTH`: 60 ticks, profundidade 1 e profundidade 2.
  - `party/minigames/petanque/search.py:36–38` `DRAW_ALONG`, `DRAW_ACROSS` e `SHOOT_PAST`.
  - `party/minigames/petanque/search.py:42` `Inverse` e `:45` `formula_inverse`.
  - `party/minigames/petanque/search.py:54` `throw_toward`.
  - `party/minigames/petanque/search.py:65` `throws`: os operadores.
  - `party/minigames/petanque/search.py:71` `target_points`: 9 pontos à volta do bolim e 1 tiro à bola do adversário. O comentário das linhas 73–74 diz que o tiro bate na bola; medido, passa por cima dela em 5 de 10 casos, porque uma bola no ar não toca em nada.
  - `party/minigames/petanque/search.py:92` `last_word`: a avaliação, a «última palavra».
  - `party/minigames/petanque/search.py:113` `evaluate` e `:131` `voids`.
  - `party/minigames/petanque/search.py:138` `LookAhead`: o sucessor; o `throw` (153) é um gerador que cede a cada `ROLL_TICKS`.
  - `party/minigames/petanque/search.py:168` `minimax` e `:188` `best_throw`, a raiz.
  - `party/minigames/petanque/search.py:207` `release_plan` e `:214` `SearchPlanner`.
  - `party/minigames/petanque/search.py:243` `MinimaxPlanner` e `:257` `plan`.
  - `party/minigames/petanque/ai.py:65` `ThrowPlanner`, `:91` `PetanqueAI` e `:147` `_think`: um passo da procura por tick.
  - `party/matches.py:76–77` `MEDIUM_PLANNER` e `HARD_PLANNER`, `:80` `petanque_levels` e `:86–87`: as opções do menu, por ordem de força medida (ADR 0066).
- **Números:** medido a 20 dez, com a rede neuronal, 10 partidas por confronto. O médio simula 9 ou 10 lançamentos (10 quando o outro tem bola em jogo) e pensa 0,21 s; o difícil simula 81 em média (110 no máximo) e pensa 1,8 s (2,5 no máximo). Um lançamento simulado custa 3,4 ms; o tick fica nos 5,4 ms no percentil 99 (1 dez). Os dois ganham 10–0 ao NPC simples e ao fácil (MCTS); o difícil ganha 8–2 ao médio: 5–0 quando o médio abre a partida, 3–2 quando a abre o difícil. Com a avaliação antiga, a profundidade 2 perdia 0–10 à 1, por efeito de horizonte.
- **Como se muda:** a profundidade é `party/minigames/petanque/search.py:27–28` `MEDIUM_DEPTH` e `HARD_DEPTH`. Os operadores estão em `throws` e `target_points` (65 e 71); a avaliação, em `last_word` e `evaluate` (92 e 113).
- **Porquê assim:** simular e não calcular, porque os choques e as pedras não têm fórmula simples. Não há alpha-beta: não está nos slides.
- **Perguntas:**
  - *O que é o MINIMAX?* Numa árvore de jogo, sobe-se das folhas para a raiz. Nos nós nossos fica o maior valor (MAX); nos do adversário, o menor (MIN), porque ele escolhe o pior para nós (P10 p.11).
  - *O que é o efeito de horizonte?* Não vem dos slides. A procura para numa profundidade, e a avaliação não vê o que vem depois.
  - *Como é que a IA não congela o jogo?* A procura é um gerador: avança 60 ticks simulados por tick do jogo.
- **Slides:** 63: «MINIMAX: a petanca média e difícil».
- **Mais:** [`p10_ia.md`](../p10_ia.md), «Agente que resolve problemas, árvore de jogo e MINIMAX».

### MCTS: a petanca fácil (P10 pp.12 e 15)

- **Dizer:** «No fácil, a IA não avalia a mesa com uma fórmula. Para cada lançamento possível, joga o resto da ronda ao calhas muitas vezes, na física do jogo, e conta quantas vezes ganha. É Monte Carlo (P10 p.15) numa árvore, o MCTS (P10 p.12). Cada volta da procura tem quatro fases: seleção, expansão, rollout e retropropagação. Medimos que perde 0–10 aos dois MINIMAX, e por isso é o fácil.»
- **Abrir:** `party/minigames/petanque/mcts.py:111` `grow`: a seleção (130–133), a expansão (134–142), o rollout (143–145) e a retropropagação (147–149).
- **Todos os sítios:**
  - `party/minigames/petanque/mcts.py:24` `ITERATIONS`, `:27` `EXPLORATION`, `:28` `ROLLOUT_SPREAD` e `:29` `SEED`: 60 iterações, exploração 0,7, dispersão 60 e semente 36.
  - `party/minigames/petanque/mcts.py:30–32` `WIN`, `LOSS` e `DRAW`: 1, 0 e 0,5.
  - `party/minigames/petanque/mcts.py:36` `reward` e `:47` `random_throw`: o prémio e o lançamento ao calhas dos rollouts.
  - `party/minigames/petanque/mcts.py:57` `Node` e `:71` `ucb`: o UCB1, que não está nos slides.
  - `party/minigames/petanque/mcts.py:79` `MctsTargets`: a última procura, para o F3.
  - `party/minigames/petanque/mcts.py:153` `mcts`: escolhe o filho mais visitado (166).
  - `party/minigames/petanque/mcts.py:172` `MctsPlanner`: o `random.Random(seed)` (188) e o `plan` (191).
  - `party/minigames/petanque/search.py:65` `throws` e `:138` `LookAhead`: os mesmos operadores e o mesmo sucessor do MINIMAX.
  - `party/matches.py:75` `EASY_PLANNER`, `:83` e `:85`: o nível fácil, que escreve a última procura no `targets`.
  - `party/app.py:269` `MctsTargets`.
  - `party/minigames/petanque/renderer.py:88`, `:120–121` e `:123` `_draw_targets`: no F3, os pontos tentados e um anel no escolhido. Só o fácil desenha os seus pontos; o médio e o difícil não desenham nada.
- **Números:** a IA simula 153 lançamentos por jogada (307 no máximo) e pensa 3,3 s (6,5 no máximo). Medido a 20 dez, com a rede neuronal: ganha 10–0 ao NPC simples e perde 0–10 ao médio e ao difícil. A 1 dez, com a fórmula, perdia 0–10 à profundidade 1 e 1–9 à 2. Perde porque os rollouts ao calhas imaginam jogadores que falham muito: as IAs quase não falham, e o MINIMAX sabe, pela última palavra, que ganha quem tem a última bola (ADR 0051).
- **Como se muda:** `party/minigames/petanque/mcts.py:24` `ITERATIONS`, `:27` `EXPLORATION` e `:28` `ROLLOUT_SPREAD`.
- **Porquê assim:** é o MCTS dos slides, com rollouts ao calhas até ao fim (ADR 0051). A variante que corta o rollout e usa a avaliação do MINIMAX ficava ao nível da profundidade 2, mas saía dos slides. É o fácil porque os níveis do menu seguem a força medida, e não o método (ADR 0066).
- **Perguntas:**
  - *O que é o MCTS?* Uma procura em árvore que estima cada jogada pela média de muitos jogos ao calhas, a partir dela.
  - *Quais são as quatro fases?* Seleção (pelo UCB1), expansão de um lançamento novo, rollout ao calhas até ao fim da ronda e retropropagação do resultado. As fases não estão no slide: a P10 p.12 só define a árvore.
  - *Porque é que o MCTS é o fácil?* Perde aos dois MINIMAX. Os rollouts ao calhas são jogadores maus, e o MINIMAX tem uma avaliação feita para o nosso jogo.
  - *E contra uma pessoa, que falha mais?* Pode ficar mais forte, mas não se mediu: as partidas foram só IA contra IA.
- **Slides:** 64: «MCTS: a petanca fácil».
- **Mais:** [`p10_ia.md`](../p10_ia.md), «MCTS e Monte Carlo».

### Rede neuronal: a mira e a força da petanca (P10 p.14)

- **Dizer:** «Na petanca, a procura escolhe onde pôr a bola, e uma rede neuronal diz com que mira e força lá chegar. Aprendeu com 3000 lançamentos simulados na física do jogo, ao contrário: do sítio onde a bola parou para o lançamento que a levou lá. É um perceptrão multicamada, um nome que não vem dos slides (a P10 p.14 só diz que as redes imitam o cérebro e aprendem com dados), escrito à mão, com 2 entradas, duas camadas de 12 com tanh e 2 saídas.»
- **Abrir:** `party/minigames/petanque/net.py:78` `NeuralNet._activations`: a soma pesada mais o viés (84) e o tanh nas camadas escondidas (85). Depois `party/minigames/petanque/net.py:147` `NetInverse` e `party/minigames/petanque/net.py:161` `NET_INVERSE`.
- **Todos os sítios:**
  - `party/minigames/petanque/net.py:13` `NET_FILE`: os pesos estão no `net.json`.
  - `party/minigames/petanque/net.py:14` `REACH`, `:15` `INPUTS` e `:16` `OUTPUTS`: 2 entradas e 2 saídas.
  - `party/minigames/petanque/net.py:20` `Layer`: uma camada.
  - `party/minigames/petanque/net.py:28` `NeuralNet`: o `__init__` (36) confere as formas; o `at_random` (54) só é usado no treino; o `forward` (73) e o `_activations` (78) são a passagem para a frente; o `learn` (88) é o SGD com retropropagação, que só a ferramenta de treino corre; o `to_json` (112) guarda os pesos.
  - `party/minigames/petanque/net.py:118` `load_net`: lê os pesos.
  - `party/minigames/petanque/net.py:130` `encode`, `:135` `encode_throw` e `:141` `decode_throw`: põem as entradas e as saídas em [-1, 1].
  - `party/minigames/petanque/net.py:147` `NetInverse`, com o `__call__` (156).
  - `party/minigames/petanque/net.py:160` `NET` e `:161` `NET_INVERSE`: carregados uma vez.
  - `party/minigames/petanque/net.json`: os 218 pesos e vieses.
  - `party/minigames/petanque/search.py:42` `Inverse` e `:45` `formula_inverse`: a alternativa calculada da física, que é o valor por omissão.
  - `party/matches.py:28` `NET_INVERSE` (o import) e `:75–77` `inverse=NET_INVERSE`: os três níveis usam a rede.
- **Números:** a rede é 2-12-12-2, com 218 pesos, em Python puro, sem NumPy. O treino usa 3000 lançamentos e 600 épocas de SGD, e leva ~2,5 min. Em 500 lançamentos que nunca viu, erra 1,61 em média, 3,26 no percentil 90 e 9,2 no máximo; a fórmula erra 1,17, 2,49 e 4,11. Uma passagem custa 28,5 µs.
- **Como se muda:** treina-se outra vez com `python -m tools.train_petanque_net`, que reescreve o `net.json`. Tirar o `inverse=NET_INVERSE` em `party/matches.py:75–77` volta à fórmula (`formula_inverse`).
- **Porquê assim:** à mão e sem NumPy, como a issue pedia. A fórmula, calculada da física, é mais certa; fica como referência para medir a rede.
- **Perguntas:**
  - *O que é uma rede neuronal?* Neurónios em camadas. Cada um soma as entradas vezes os pesos, mais o viés, e passa a soma por uma função de ativação. A P10 p.14 só diz que as redes imitam o cérebro e aprendem com dados; as contas não vêm dos slides.
  - *O que é a retropropagação?* Levar o erro da saída para trás, camada a camada, para saber quanto cada peso contribuiu. Depois cada peso anda um passo contra isso (descida do gradiente).
  - *Porque é que a rede precisa do tanh?* Sem ativação, várias camadas somadas são uma reta. O tanh dobra a soma, e a rede aprende a curva da travagem.
- **Slides:** 65: «Rede neuronal: a mira e a força da petanca».
- **Mais:** [`p10_ia.md`](../p10_ia.md), «Redes neuronais».

## Os outros tópicos

### P3 OOP: objetos, coesão, acoplamento, encapsulamento, abstração e herança (pp.2–12)

- **Objetos (pp.2–4):** «Um objeto junta estado e comportamento: um nó da interface tem a posição, o pai e os filhos, e sabe pendurar filhos e desenhar-se.» Abrir `party/ui/node.py:12` `Node`.
- **Coesão (pp.5–7):** «Cada peça faz uma só coisa. O `landing_point` só calcula onde a bola cai (coesão funcional); o `PhysicsWorld` junta os corpos e as operações sobre eles (informacional). A `run` tem coesão temporal, de propósito: arranca, corre e fecha o jogo.» Abrir `party/minigames/petanque/simulation.py:73` `landing_point`, `party/physics/world.py:27` `PhysicsWorld` e `party/app.py:250` `run`.
- **Acoplamento (pp.8–9):** «O nosso é sobretudo de dados: comandos para dentro do minijogo, um estado imutável para fora. O mais apertado é o common do Service Locator, aceite só para o áudio e as imagens.» Abrir `party/core/controller.py:9` `Controller` e `party/core/services.py:91` `ServiceLocator`.
- **Encapsulamento (p.10):** «Os minijogos não mexem no marcador: pedem à base que dê um ponto, e a base decide se a partida acabou. O que garante mesmo é o estado imutável.» Abrir `party/core/minigame.py:94` `_award_point`.
- **Abstração (p.11):** «O teclado, a IA e a rede só têm em comum dar comandos, e o `Controller` é isso. O game loop só conhece o `Controller`, e por isso a rede entrou como mais um controlador.» Abrir `party/core/controller.py:9` `Controller` (um `Protocol`) e `party/core/services.py:33` `Audio` (uma classe abstrata).
- **Herança (p.12):** «Hierarquias curtas: os três minijogos herdam a física e o marcador do `Minigame`, e os nós da interface herdam o desenho em árvore do `Node`. Onde as variantes se combinam, como no jogador da Pinta, usámos composição.» Abrir `party/core/minigame.py:16` `Minigame`, `party/minigames/paint/player.py:129` `Painter` e, para a herança múltipla, `party/screens/rooms.py:54` `PanelScreen`.
- **Mais:** [`p03_oop.md`](../p03_oop.md), com perguntas em cada secção.

### P2 Hardware (pp.5–7, 9, 11)

- **Dizer:** «No nosso PC, o limite é o tempo de cada frame: 16,67 ms a 60 Hz. Por isso o game loop corre em passo fixo e a IA da petanca pensa aos bocados, com um gerador, para o jogo não congelar. E a Pinta manda datagramas de 1472 bytes ou menos, o máximo que passa na Ethernet sem ser partido.»
- **Abrir:** `party/core/loop.py:11` `TICK_RATE` e `party/minigames/petanque/ai.py:62` `Thinking`, o gerador.
- **Mais:** [`p02_hardware.md`](../p02_hardware.md).

### P11 Engines e bibliotecas (pp.2–10, 14)

- **Dizer:** «Usámos o pygame-ce, que embrulha o SDL, uma biblioteca de base. O SDL dá a janela, o vsync, a fila de eventos, o desenho 2D e o som; o motor do jogo é nosso. Um engine como o Godot trazia feito o que a cadeira pede para fazer: o game loop, a física, a árvore de nós e a rede.»
- **Abrir:** `requirements.txt`, com o `pygame-ce` 2.5.8.
- **Mais:** [`p11_bibliotecas.md`](../p11_bibliotecas.md).

### Multimédia: som, imagens e animação (ficha; PyGame 101 pp.5–9 e 14)

- **Dizer:** «Os sons são WAV, lidos uma vez no arranque com `mixer.Sound`; um script nosso fá-los, fora do jogo. As imagens são PNG, lidas depois de abrir a janela e convertidas para o formato dela, por isso cada `blit` só copia. A faísca do hóquei é um `Sprite` com seis frames cortados de uma sprite sheet, escolhidos pelo tempo do jogo.»
- **Todos os sítios:**
  - `party/core/mixer_audio.py:34` `MixerAudio`: o fornecedor do áudio, que lê os WAV.
  - `party/core/mixer_audio.py:22` `sound_file`: o ficheiro de cada som.
  - `party/core/images.py:65` `load_images`: lê os PNG e converte-os (`convert` no fundo, `convert_alpha` na folha da faísca).
  - `party/core/images.py:22` `slice_sheet`: corta a sprite sheet com `subsurface`, sem copiar píxeis.
  - `party/core/images.py:30` `frame_at`: o frame pelo tempo, por isso a animação dura o mesmo a 60 e a 240 Hz.
  - `party/minigames/hockey/renderer.py:44` `SparkSprite`: a faísca de cada toque do disco.
- **Mais:** [`multimedia.md`](../multimedia.md).
