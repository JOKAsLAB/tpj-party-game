# Defesa: comece aqui

**Em resumo:** esta pasta explica o projeto inteiro, e a matéria de TPJ tal como está no nosso código, para quem programa pouco. É daqui que se estuda para a defesa oral, onde os dois explicam tudo. Este ficheiro é a porta de entrada: o projeto em poucos minutos, o caminho de um tick, a ordem de leitura e o mapa de tudo o resto.

## O projeto em poucos minutos

- **O que é:** um party game 2D para dois jogadores, com três minijogos de arena vista de cima: hóquei, Pinta a arena e petanca. Escolhe-se o minijogo e o modo (contra a IA ou em rede, entre dois PCs), joga-se, e no fim há revanche ou sair (`docs/design.md`).
- **Para que serve, na cadeira:** cada minijogo carrega tópicos diferentes da matéria, sem repetir. O hóquei monta o motor e a física, a Pinta leva ECS, A* e geração procedural, a petanca leva GJK, MINIMAX e MCTS. As listas por aula, abaixo, dizem onde está cada tópico.
- **Onde está:** os três minijogos jogam-se contra a IA e em rede, entre dois PCs, com revanche; a petanca tem três níveis de IA. Falta ensaiar a rede em dois PCs a sério (#23). O que falta são as issues do GitHub, por milestone; os marcos estão no `docs/ROADMAP.md`.
- **Como está dividido:** ninguém é dono de nada. Cada tarefa é uma issue do GitHub, e quem tem tempo pega na seguinte (ADR 0023). Na defesa, os dois explicam tudo, também o que não escreveram.

## O caminho de um tick

Tudo no jogo acontece num ciclo que se repete 60 vezes por segundo (`TICK_RATE`), mais os frames desenhados ao ritmo do ecrã, com vsync, ou até 120 vezes por segundo sem ele (`MAX_FPS`, ADR 0059). Seguir um tick do princípio ao fim é a melhor forma de perceber como as peças encaixam:

```text
 tecla premida
     │   o pygame põe-na na sua fila de eventos
     ▼
 ecrã aberto (o do jogo)     party/screens.py            (State; P4. DFA; P5)
     │   o Esc abre a pausa; as outras teclas vão para o teclado
     ▼
 KeyboardController          party/core/keyboard.py      (Command, Event Queue; P4)
     │   transforma a tecla num comando: Move(tick, x=-1, y=0)
     ▼
 Command.execute(intent)     party/core/commands.py      (Command; P4)
     │   o comando escreve o que o jogador quer na PlayerIntent
     ▼
 GameLoop                    party/core/loop.py          (Game Loop, Update Method; P4)
     │   no passo fixo, chama simulation.update(tick, intenções, dt)
     ▼
 HockeySimulation            party/minigames/hockey/simulation.py   (Subclass Sandbox; P4)
     │   o update da base (party/core/minigame.py) chama o _play do hóquei, que aplica
     │   as regras (golo, pausa, serviço) e a física pelas operações da base; sai um
     │   HockeyState novo
     ▼
 HockeyState (imutável)      party/minigames/hockey/state.py   (Double Buffer; P4)
     │   a fotografia do tick, que quatro partes leem sem a mudar:
     ├──► HockeyRenderer     desenha entre os dois últimos estados (interpolação);
     │    e Hud              por cima, o marcador e, no fim, quem ganhou
     ├──► MatchEvents        compara com o estado anterior: um golo ou o fim vão para
     │                       a fila, e o frame seguinte entrega-os ao Hud e ao fluxo
     │                       (Observer, Event Queue; P4. Eventos; P7)
     ├──► HockeyAI           decide o próximo comando da IA, como se fosse um jogador
     └──► rede (M2)          state.pack() → bytes → o outro PC
```

A IA e a rede entram pela mesma porta do teclado: são **controladores** e dão os mesmos comandos. É por isso que o minijogo não sabe quem está a jogar, e é a ideia mais importante do motor (`codigo/party/core/controller.md`).

## Ordem de leitura

1. [`bases.md`](bases.md): o Python que o código usa, do zero. Salta o que já souberes.
2. Este ficheiro, até ao fim: o mapa do código e as listas por aula.
3. [`p04_padroes.md`](p04_padroes.md), Game Loop e Command: os dois padrões em que tudo assenta.
4. Os ficheiros de código pela ordem do tick, em [`codigo/`](codigo/): `commands` → `controller` → `state` → `loop` → `minigame` → `keyboard` → `interpolation` → hóquei (`state`, `data`, `obstacles`, `bytecode`, `powerups`, `simulation`, `ai`, `renderer`, `sounds`, `debug`) → Pinta (`shots`, `state`, `arena`, `pathfinding`, `codec`, `drops`, `player`, `simulation`, `ai`, `renderer`, `sounds`) → petanca (`state`, `stones`, `simulation`, `ai`, `search`, `mcts`, `net`, `room`, `renderer`) → `flow` → `events` → a árvore da interface (`node`, `panel`) → `hud` → o som (`services`, `synth`, `mixer_audio`) → as imagens (`images`) → `screens` → `app` → `__main__`; depois a rede (`rooms`, `match`, `remote_commands`, `remote_state`, `lobby`, `link`, `session`, `datagrams`, `remote_match`); depois a física (`body`, `world`, `broadphase`, `collision`, `gjk`, `concave`, `outline`), os testes, `tools/measure_tick`, `tools/measure_draw`, `tools/measure_own_goals`, `tools/measure_drops`, `tools/measure_floor`, `tools/measure_broadphase`, `tools/measure_gjk`, `tools/measure_paint_network`, `tools/measure_petanque_ai`, `tools/measure_sounds`, `tools/measure_focus_keys`, `tools/train_petanque_net` e `tools/make_images`.
5. [`p02_hardware.md`](p02_hardware.md), [`p03_oop.md`](p03_oop.md), [`p05_fsm.md`](p05_fsm.md), [`p06_fisica.md`](p06_fisica.md), [`p07_eventos.md`](p07_eventos.md), [`p08_rede.md`](p08_rede.md), [`p09_engines.md`](p09_engines.md), [`p10_ia.md`](p10_ia.md), [`p11_bibliotecas.md`](p11_bibliotecas.md), [`multimedia.md`](multimedia.md) e os outros ficheiros por aula, à medida que forem existindo.

## Como estudar para a defesa

- Cada tópico acaba com **"O que dizer na defesa"**: lê-o em voz alta até o conseguires dizer sem olhar.
- Cada ficheiro acaba com **perguntas que o docente pode fazer**: tapa a resposta e responde primeiro.
- Nas simulações da defesa, cada um explica sobretudo o que o outro escreveu.

## Como esta pasta está organizada

- **Por aula** (`p04_padroes.md`, `p08_rede.md`…): um ficheiro por aula, criado quando entra o primeiro código dessa aula. Para cada tópico: o conceito de raiz com a página do slide, onde está no código, porquê assim e a alternativa, números, "O que dizer na defesa" e perguntas com resposta. Uma caixa marcada nas listas abaixo quer dizer que o tópico já está explicado.
- **Por ficheiro de código** (`codigo/`): um `.md` para cada `.py`, no mesmo caminho, explicado bloco a bloco, quase linha a linha.
- Os dois lados apontam um para o outro, e tudo se atualiza no mesmo PR que muda o código.

Tudo está a ser reescrito para quem programa pouco (regra do `CLAUDE.md`, 2026-11-02), por lotes:

- [X] `bases.md` e este ficheiro
- [X] Contratos: `codigo/party/core/commands.md`, `controller.md`, `state.md`, `loop.md`, `minigame.md`
- [X] Resto do motor: `keyboard.md`, `interpolation.md`, `app.md`, `__main__.md`
- [X] Hóquei e física: `codigo/party/minigames/hockey/*.md`, `codigo/party/physics/*.md`
- [X] Testes e medição: `codigo/tests/*.md`, `codigo/tools/measure_tick.md`, `codigo/tools/measure_own_goals.md`
- [X] Por aula: `p04_padroes.md`, `p08_rede.md`; e o README do protótipo de rede

## Mapa do código

| Módulo | O que faz | Tópicos |
|---|---|---|
| `party/__main__.py` | ponto de entrada: jogar e o smoke test | — |
| `party/app.py` | monta a partida e um objeto por ecrã; o fim da partida muda o ecrã; dá o som verdadeiro ao arrancar, ou o nulo num PC sem placa; o golo e o fim pedem o seu som; os sons de cada minijogo (`MinigameSounds`); janela, eventos (os de jogo vão para quem os ouve, as teclas para o ecrã aberto), relógio e desenho de cada frame | Game Loop, Double Buffer (`flip`), State, Observer, Service Locator (P4); DFA (P5); event loop (P7) |
| `party/core/commands.py` | comandos dos jogadores e o seu formato binário; o `Undo`, que pede para desfazer | Command, desfazer (P4), protocolo binário (P8) |
| `party/core/controller.py` | contrato de quem produz comandos: teclado, IA, rede | Command (P4) |
| `party/core/events.py` | eventos de jogo: o golo e o fim da partida, tirados da comparação de cada estado com o anterior, metidos na fila do pygame e entregues no início do frame seguinte a quem se inscreveu | Observer, Event Queue (P4); produtor e handler, `custom_type`, fila e ordem no frame (P7) |
| `party/core/flow.py` | fluxo do jogo: os ecrãs, os acontecimentos, a tabela de transições e quem a percorre | 5-tuplo, DFA, objetos de estado (P5); State (P4) |
| `party/core/codes.py` | os códigos do menu principal: a tabela com um conjunto de estados em cada célula, e a simulação com o conjunto dos estados ativos, que diz que código acabou de ser escrito (ADR 0061) | NDFA, simulação com um conjunto de estados (P5) |
| `party/core/hud.py` | o que todos os minijogos mostram por cima: o marcador, cujo número pulsa a cada golo, a imagem de cada jogador ao lado do seu número, e, no fim, quem ganhou, numa árvore montada uma vez | Double Buffer (P4): só lê o estado; Observer (P4) e handler (P7): ouve o golo; scene graph (P9); Service Locator (P4): os avatares; transparência (ficha) |
| `party/core/images.py` | as imagens verdadeiras: lê os PNG no arranque, depois da janela, converte-os para o formato dela, corta a folha da faísca em imagens e escolhe a imagem de cada momento pelo tempo | Service Locator (P4); Surface e `convert` (PyGame 101 pp.5 e 7); transparência e animação (ficha) |
| `party/core/interpolation.py` | valores entre dois estados, para desenhar entre ticks | Double Buffer (P4) |
| `party/core/keyboard.py` | controlador do teclado: teclas premidas viram comandos; o mapa das teclas (U desfaz); as teclas já premidas ao voltar ao jogo | Command, Event Queue (P4) |
| `party/core/loop.py` | game loop de passo fixo com acumulador; os dois últimos estados | Game Loop, Update Method, Double Buffer (P4) |
| `party/core/services.py` | os serviços de áudio e de imagens: os nomes dos sons e das faíscas, as interfaces, os serviços nulos, que não fazem nada e são os de partida, e o locator a que se pedem | Service Locator; Singleton, que não se usa (P4); P9 p.5 |
| `party/core/synth.py` | o sintetizador: lê os sons do `sounds.json` (onda, tom do início e do fim, envelope, volume, grupo) e faz as amostras de 16 bits de cada um | Type Object (P4); som (PyGame 101, ficha) |
| `party/core/mixer_audio.py` | o som verdadeiro: faz cada som em três tons no arranque e toca-os no mixer do pygame, a interface num canal só dela e mais baixo do que o jogo | Service Locator (P4); som (PyGame 101 p.14, ficha) |
| `party/core/minigame.py` | base dos minijogos: a física, os eventos e o marcador como operações; o fim da partida | Subclass Sandbox, Update Method (P4) |
| `party/core/state.py` | estado de um tick, imutável, e o seu formato binário; o marcador e o resultado | Double Buffer (P4), protocolo binário (P8) |
| `party/net/rooms.py` | salas: o anfitrião anuncia por multicast em cada placa, quem procura entra no grupo e lista as salas ouvidas; uma sala calada sai | multicast, classe D, TTL, sockets UDP, protocolo binário (P8) |
| `party/minigames/hockey/ai.py` | IA do hóquei como controlador: FSM com Defender, Atacar e Recuperar, que prevê o disco correndo a física e, a atacar, dá a volta ao disco pelo lado onde cabe e remata do ponto de toque para o poste livre; um som em algumas transições, de uma tabela de saídas por (modo, evento) | Command (P4), FSM, Moore e Mealy (P5), Service Locator (P4), NPC (P10) |
| `party/minigames/hockey/renderer.py` | desenho do hóquei, interpolado, menos no serviço, que é um salto (lido do evento ou do disco que passou a esperar); o L, que não se mexe; as bocas das balizas e o «GOLO» da pausa; o anel na cor de quem serve enquanto o disco espera; a faísca de cada toque num taco ou numa parede, um sprite animado num grupo; liga o modo de debug | Double Buffer (P4); Sprite e Group (PyGame 101 pp.6–9); animação (ficha) |
| `party/minigames/hockey/sounds.py` | os sons do hóquei, lidos dos estados de cada frame: um som por tipo de toque no primeiro tick do contacto, no máximo um por frame, e o do serviço quando o disco passa a esperar | Game Loop, Service Locator (P4); som (PyGame 101 p.14, ficha) |
| `party/minigames/hockey/debug.py` | modo de debug: hitboxes, hull e partes do L, normais das arestas, velocidade do disco, caixas (AABB) e células ocupadas da grelha | hull, decomposição, SAT, broad phase (P6) |
| `party/core/data.py` | o que os ficheiros JSON partilham: campos obrigatórios e cores; usado pelo hóquei e pela Pinta | — |
| `party/minigames/hockey/obstacles.py` | tipos de obstáculo e pista, lidos de `obstacles.json` | Type Object (P4) |
| `party/minigames/hockey/bytecode.py` | VM de pilha e montador dos efeitos dos power-ups | Bytecode (P4) |
| `party/minigames/hockey/powerups.py` | tipos de power-up e calendário, lidos de `powerups.json` | Type Object, Bytecode (P4) |
| `party/minigames/hockey/simulation.py` | regras do hóquei: tacos, metades, paredes com as bocas das balizas, obstáculos, choques do disco, golos, pausa e serviço, disco parado, power-ups, fotografia do tick | Subclass Sandbox, Update Method, Bytecode (P4), Mealy (P5) |
| `party/minigames/hockey/state.py` | estado do hóquei e os seus eventos | Mealy (P5), MTU (P8) |
| `party/minigames/paint/simulation.py` | regras da Pinta: jogadores que andam, apontam e carregam; bolas de tinta em arco, que pintam as casas à volta de onde caem; área de cada um; fim aos 60 s, com empate | Subclass Sandbox, Update Method (P4); balística (ficha) |
| `party/minigames/paint/codec.py` | a Pinta pela rede: o estado sem o chão e as casas que mudaram nos últimos 8 ticks, ou o chão inteiro de 60 em 60; o convidado junta-as sem desfazer tinta mais nova | diferenças e MTU (P8) |
| `party/minigames/paint/pathfinding.py` | o A* na grelha de casas: 8 vizinhas, a diagonal a √2, a distância octil como heurística, sem cortar cantos | A* (P10) |
| `party/minigames/paint/arena.py` | a arena da Pinta: o tamanho, as partidas e os blocos que uma semente dá, em espelho e com folgas; a mesma semente, a mesma arena | PCG (P10) |
| `party/minigames/paint/state.py` | estado da Pinta: jogadores, bolas no ar, tempo que falta e a grelha do chão, um byte por casa | Double Buffer (P4), protocolo binário (P8) |
| `party/minigames/paint/renderer.py` | desenho da Pinta: o chão guardado numa superfície e repintado só nas casas que mudaram, as bolas com a sombra, a pontaria, o ponto de queda (com um ponto no meio quando a carga está cheia) e o tempo; no debug, a grelha e os alvos; as paletas que os códigos do menu desbloqueiam | Double Buffer (P4); balística (ficha) |
| `party/minigames/paint/sounds.py` | os sons da Pinta, lidos dos estados de cada frame: o disparo, a mancha e as gotas em cada estado que traz o bit, no máximo um de cada por frame; o pick-up que aparece, é apanhado e acaba, e a carga cheia, lidos do que o estado mostra | Game Loop, Service Locator (P4); som (PyGame 101 p.14, ficha) |
| `party/minigames/paint/player.py` | o jogador da Pinta como entidade com três componentes: o movimento (o corpo da física), a pontaria e o disparo (a carga e o intervalo) | Component, Update Method (P4); actor (P9) |
| `party/minigames/paint/shots.py` | os tipos de disparo como protótipos lidos de `shots.json`, o clone de cada bola, e o calendário das marcas no chão | Prototype, Type Object (P4); balística (ficha) |
| `party/minigames/paint/drops.py` | as gotas dos salpicos em ECS: um array por componente, feitos uma vez, e os sistemas do voo e da aterragem | ECS e data oriented design (P9); balística (ficha) |
| `party/minigames/paint/ai.py` | IA da Pinta como controlador: vai à casa por pintar mais próxima e carrega o que faz a bola lá cair | Command (P4), NPC (P10) |
| `party/minigames/petanque/state.py` | estado da petanca: a fase da ronda, quem lança, a mira e a carga, as bolas que faltam, o bolim e as bolas em jogo, em 110 bytes fixos | máquina de estados (P5), Double Buffer (P4), MTU (P8) |
| `party/minigames/petanque/stones.py` | as pedras do campo, polígonos convexos irregulares lidos do `stones.json`, com o erro no ficheiro apanhado ao ler | convexo (P6); dados fora do código |
| `party/minigames/petanque/simulation.py` | regras da petanca: um lança de cada vez, a bola voa, cai com 35% da velocidade e rola com atrito, e bate nas pedras; lança quem não tem o ponto; pontos no fim da ronda; fim aos 5 (ADR 0045); recusa pedras em cima do círculo ou do bolim (ADR 0049); põe uma mesa e joga um lançamento para a procura (ADR 0050); contra a IA, desfaz o último lançamento do jogador (ADR 0053); liga os bits dos choques a partir dos contactos da física (ADR 0058) | Subclass Sandbox, Update Method (P4); leis de Newton, GJK (P6); balística (ficha) |
| `party/minigames/petanque/ai.py` | IA da petanca como controlador: pede o lançamento a um planeador, um passo por tick, roda e carrega até à força planeada; o planeador simples aponta para antes do bolim, pela inversa da travagem, com um erro pequeno em ciclo | Command (P4), NPC (P10), leis de Newton (P6) |
| `party/minigames/petanque/mcts.py` | o nível difícil: MCTS com as quatro fases, UCB1 e rollouts de lançamentos ao acaso perto do bolim até acabarem as bolas; os mesmos operadores e sucessor do MINIMAX (ADR 0051) | MCTS, Monte Carlo (P10) |
| `party/minigames/petanque/net.py` | a rede neuronal da petanca, escrita à mão: 2 → 12 → 12 → 2 com tanh; a passagem para a frente, a retropropagação com SGD e os pesos no `net.json`; dá à procura a mira e a força para um ponto (ADR 0052) | redes neuronais, retropropagação (P10) |
| `party/minigames/petanque/room.py` | a petanca em rede, no convidado: o `ThrowSender` deixa passar as teclas por UDP e manda o lançamento por TCP, com a mira e a força do ecrã, uma vez por vez (ADR 0054) | TCP e UDP (P8), Command (P4) |
| `party/minigames/petanque/search.py` | a procura da petanca: dez lançamentos por mesa, cada um simulado com a física e as regras verdadeiras; avaliação pela última bola; MINIMAX a 1 (fácil) ou 2 (médio) lançamentos; um gerador, para o jogo não parar (ADR 0050) | agente, MINIMAX, função de avaliação (P10) |
| `party/minigames/petanque/renderer.py` | desenho da petanca: o campo, o círculo, as pedras, o bolim, as bolas com a sombra e um ponto nas do lugar 1, a mira, o anel de onde cai, com um ponto claro de aro escuro na carga cheia, as bolas que faltam e o anel dos pontos no fim da ronda, ou «SEM PONTOS» | Double Buffer (P4); balística (ficha) |
| `party/minigames/petanque/sounds.py` | os sons da petanca, lidos dos estados de cada frame: lançar, cair, sair e desfazer em cada estado que traz o bit; os choques (bola, bolim, pedra) na subida do bit; a carga cheia, a ronda sem pontos e a ronda nova lidas da carga e da fase (ADR 0058) | Game Loop, Service Locator (P4); som (PyGame 101 p.14, ficha) |
| `party/net/link.py` | a ligação TCP do lobby: uma thread por ligação, que mete o que chega numa fila lida uma vez por frame; o socket do anfitrião que espera pelo convidado | sockets e TCP (P8); Event Queue (P4); trabalhadores (P7) |
| `party/net/lobby.py` | as regras do lobby, sem rede: as seis mensagens (o `Throw` da petanca incluído, e a caixa onde o anfitrião o guarda), o corte do fluxo em mensagens, o anfitrião árbitro dos dois sins e o número de cada partida | TCP, framing, validação, protocolo binário (P8) |
| `party/net/match.py` | o número da partida, no início de cada datagrama, para um datagrama atrasado da partida anterior não entrar na nova | UDP, protocolo binário (P8) |
| `party/net/remote_commands.py` | os comandos do convidado por UDP, repetidos em cada datagrama, e o filtro do anfitrião pelo tick e pelo número da partida | Command, Event Queue (P4); UDP, protocolo binário (P8) |
| `party/net/remote_state.py` | o estado do anfitrião por UDP, um por tick; o convidado desenha 3 ticks atrás, e um estado perdido não se nota | Double Buffer (P4); UDP, perdas e ordem trocada (P8) |
| `party/net/session.py` | a sala em que este PC está: o seu lado do lobby, a sua porta UDP, apontada ao outro PC quando o lobby abre, e o papel, num objeto que os ecrãs das salas partilham | TCP e UDP (P8); injeção de dependências |
| `party/net/datagrams.py` | a porta UDP da sala: numa porta livre que o lobby diz ao outro PC, lida sem bloquear, no máximo 30 datagramas por frame, e só do outro PC | sockets UDP, sem bloquear, orçamento de leitura (P8) |
| `party/net/remote_match.py` | a partida em rede: o anfitrião corre o minijogo e manda os estados, o convidado manda os comandos e desenha; a queda vê-se por 3 s de silêncio | autoridade do anfitrião, UDP sem ligação, timeout (P8); Command, Game Loop (P4) |
| `party/physics/body.py` | corpos, círculos, polígonos convexos e formas compostas (hull e partes); massa, restituição, atrito e altura | Newton, convexo e côncavo, hull, decomposição (P6); balística (ficha) |
| `party/physics/world.py` | mundo da física, passo fixo: atrito, movimento até ao time of impact, voo em arco até aterrar, pares pela grelha e impulsos | Game Loop (P4); Newton, broad phase, deteção contínua (P6); balística e gravidade (ficha) |
| `party/physics/broadphase.py` | broad phase: a caixa (AABB) de cada forma numa grelha uniforme; os pares de caixas que se tocam, cada um uma vez, pela ordem de um ciclo duplo | broad phase, AABB, grelha uniforme (P6) |
| `party/physics/collision.py` | narrow phase: círculo-círculo, círculo-polígono (pelo GJK), SAT e formas compostas; time of impact | narrow phase, SAT, GJK, deteção contínua (P6) |
| `party/physics/gjk.py` | GJK: a distância entre dois convexos e o ponto mais próximo, pela função de suporte da diferença de Minkowski e um simplex de 1 a 3 pontos (ADR 0049) | GJK, convexo (P6) |
| `party/physics/concave.py` | peças côncavas: convex hull (quickhull) e decomposição convexa | convexo e côncavo, hull, decomposição (P6) |
| `party/physics/outline.py` | formas no mundo (rotação 2D) e normais das arestas, para desenhar | SAT: as normais das arestas (P6) |
| `party/screens.py` | um objeto por ecrã: os menus, criar e procurar sala (que abrem a rede ao entrar e a fecham ao sair), a entrada na sala e o lobby, o jogo (que guarda a partida, publica o golo e o fim, inscreve o HUD enquanto está no ecrã e dá os estados de cada frame aos sons do minijogo, por defeito o `Silent`), a pausa e o fim; o painel dos menus, com o marcador filho da linha escolhida; o som de cada tecla que muda alguma coisa num menu; a imagem de fundo dos menus fora da partida; os códigos do menu principal, lidos pelo NDFA | State, Observer, Service Locator (P4); objetos de estado, ciclo de vida, NDFA (P5); produtor, vida de um listener (P7); scene graph (P9) |
| `party/ui/node.py` | a árvore da interface: nós com a posição em relação ao pai, desenhados da raiz para baixo, cada um antes dos filhos; nós que mostram uma imagem ou pintam um retângulo | scene graph (P9); herança (P3) |
| `party/ui/panel.py` | centrar em píxeis inteiros, e o painel: um fundo com as linhas por cima, centradas, umas por baixo das outras | scene graph (P9) |
| `tools/measure_tick.py` | medição do tick e do desenho, com o HUD: tempo, perfil e memória | Game Loop (P4): orçamento do frame |
| `tools/measure_minigames.py` | o tick e o desenho da Pinta e da petanca, em partidas inteiras IA contra IA: os números das Medições do README | Game Loop (P4): orçamento do frame |
| `tools/measure_draw.py` | tempo de desenhar os menus, o fim, o HUD e o hóquei depois de um toque, sem e com imagens, antes e depois de uma mudança na interface | Game Loop (P4): orçamento do frame; scene graph (P9) |
| `tools/measure_paint_network.py` | o tamanho dos datagramas da Pinta com o estado inteiro e só com as casas, o custo de escrever e ler, e o chão do convidado com perdas | diferenças e MTU (P8) |
| `tools/measure_floor.py` | a tinta do chão com e sem partilha: a memória de um objeto e um ladrilho por casa contra 3 partilhados, e o tempo de desenhar o chão inteiro | Flyweight (P4) |
| `tools/measure_drops.py` | as gotas em ECS contra um `Sprite` e contra um objeto por gota, de 18 a 10 000 gotas, em tempo e memória; o tick e o frame da Pinta | ECS e data oriented design (P9) |
| `tools/measure_own_goals.py` | autogolos, golos e custo da IA do hóquei contra um jogador ao acaso, antes e depois de uma mudança | NPC (P10): medir o comportamento |
| `tools/measure_broadphase.py` | passo da física com 10 a 1000 bolas, com todos os pares (outro commit) e com a grelha; a grelha com células de 8 a 256 | broad phase (P6); orçamento do frame (P4) |
| `tools/measure_gjk.py` | o GJK contra o teste aresta a aresta e contra o SAT, em 20 000 pares ao calhas: tempo por teste e em quantos dão o mesmo | GJK, SAT (P6) |
| `tools/train_petanque_net.py` | treina a rede com 3000 lançamentos simulados, grava o `net.json` e mede, em 500 lançamentos novos, quão perto do ponto a bola para, com a rede e com a fórmula | redes neuronais (P10) |
| `tools/make_images.py` | faz os quatro PNG do jogo por código, sempre iguais: o fundo dos menus, os dois avatares e a folha da faísca, desenhados em ponto grande e reduzidos para suavizar as bordas (ADR 0060) | transparência e animação (ficha); Surface (PyGame 101 p.5) |
| `tools/measure_sounds.py` | quanto custam os sons no arranque: o tempo do sintetizador e do `MixerAudio` inteiro, e a memória que os sons ocupam | som (ficha); Game Loop (P4): o arranque |
| `tools/measure_focus_keys.py` | o que o SDL manda num alt-tab com teclas premidas: se cada `KEYUP` chega, em que frame e antes ou depois da perda de foco (#48, ADR 0010) | Event Queue (P4); eventos no início do frame (P7 p.13) |
| `tools/measure_vsync.py` | o ritmo dos frames numa janela real, com e sem vsync, nos três minijogos: o FPS, a regularidade e o processador (ADR 0059) | Game Loop (P4) e limitar o ritmo (P7 p.6); Double Buffer (P4 p.23) |
| `tools/measure_petanque_ai.py` | os níveis da petanca uns contra os outros e contra o NPC simples, 10 partidas por confronto: vitórias, lançamentos simulados, tempo a pensar e tick | MINIMAX, MCTS (P10) |

## P2 História e hardware: `p02_hardware.md`

- [X] Limitações do hardware: o tempo de um frame, o tamanho de um datagrama e a placa de som; a memória não aperta (README, secção Hardware)

## P3 OOP: `p03_oop.md`

- [X] Objetos, estado e comportamento: o nó da interface ([`p03_oop.md`](p03_oop.md#objetos-estado-e-comportamento-pp24))
- [X] Coesão e acoplamento, com os tipos de cada e um exemplo nosso: [`p03_oop.md`](p03_oop.md#coesão-pp57) e [`p03_oop.md`](p03_oop.md#acoplamento-pp89); coincidental nenhuma, content só em alguns testes. O diagrama e a tabela por subsistema estão no README (#45)
- [X] Encapsulamento (o marcador na base, `@property`, estado imutável), abstração (o `Controller`) e herança (o `Node`, os minijogos, os ecrãs, a MRO): [`p03_oop.md`](p03_oop.md#encapsulamento-p10)

## P4 Padrões: `p04_padroes.md`

- [X] Game Loop: passo fixo com acumulador
- [X] Update Method: o loop chama o `update` do minijogo, e o `_play` do minijogo o de cada taco
- [X] Double Buffer: `display.flip`, e os estados `previous` e `current` com interpolação
- [X] Command: teclado, IA e rede dão os mesmos comandos (no anfitrião, a rede é mais um controlador, o `NetworkController`); desfazer na petanca, guardando a mesa de antes de cada lançamento (ADR 0053)
- [X] State: fluxo do jogo, um objeto por ecrã
- [X] Subclass Sandbox: `Minigame`, com o hóquei a primeira subclasse; o fim por pontos ou pelo apito do minijogo, com empate (ADR 0037)
- [X] Component: o jogador da Pinta feito de componentes, movimento, pontaria e disparo (ADR 0021 e 0041)
- [X] Observer: o golo e o fim da partida, com os handlers inscritos no `GameEvents`; o HUD ouve o golo e o fluxo ouve o fim
- [X] Event Queue: a fila do teclado; a thread da ligação TCP do lobby mete as mensagens numa `SimpleQueue`, e o loop tira-as uma vez por frame; a caixa de entrada dos comandos da rede
- [X] Service Locator: o áudio, com o `NullAudio` por defeito, nos testes e num PC sem placa, e o `MixerAudio` como provider verdadeiro; o golo, o fim, os menus, os sons do hóquei, da Pinta e da petanca e a IA pedem o seu som. A rede chega pelo construtor (ADR 0028, 0034, 0055, 0056 e 0057)
- [X] Singleton: não se usa, e o ficheiro explica porquê
- [X] Type Object: obstáculos e power-ups do hóquei em JSON; os sons, no `sounds.json` (ADR 0055)
- [X] Bytecode: power-ups do hóquei numa VM de pilha
- [X] Flyweight: a tinta do chão da Pinta, um objeto por cor na simulação e um ladrilho por cor no desenho (ADR 0042)
- [X] Prototype: os tipos de disparo da Pinta (normal, rápido, largo), clonados em cada disparo e trocados ao apanhar uma marca no chão (ADR 0043)

## P5 Máquinas de estados: `p05_fsm.md`

- [X] 5-tuplo e DFA: fluxo do jogo (menu, escolha, modo, criar ou procurar sala, a entrar, lobby, jogo, pausa, fim, revanche), com δ numa tabela (estado, evento) → estado e um objeto por ecrã
- [X] DFA sem tabela: a ronda da petanca (a apontar, a rolar, o fim da ronda), com o desenho a depender só da fase (Moore) e o THROW na transição (Mealy)
- [X] NDFA: códigos de teclas no menu principal (`coral`, `cobre`, `ciano`), com uma tabela de conjuntos e um conjunto de estados ativos; trocam as cores da Pinta (ADR 0061)
- [X] Moore e Mealy: IA do hóquei, em que o comportamento depende só do estado, e o alvo e o comando também do disco e dos tacos; o som da IA é uma saída de Mealy, numa tabela por (modo, evento): Recuperar → Defender soa com um remate e cala-se com «em casa» (ADR 0056)
- [X] FSM de um NPC: IA do hóquei com Defender, Atacar e Recuperar

## P6 e ficha, física e colisões: `p06_fisica.md`

- [X] Leis de Newton: disco, tacos e bolas (inércia, atrito, impulsos); na petanca, onde a bola para (v²/2f) e o bolim mais leve que foge
- [X] Balística e gravidade: voo em arco no módulo da física, z'' = −g pela fórmula exata (ADR 0036); o ponto de queda prevê-se em cada minijogo, antes do lançamento (`landing_point`); a sombra desenha-se com a Pinta e a petanca
- [X] Broad phase, AABB e grelha uniforme: no mundo da física, para os contactos e a deteção contínua, medida antes e depois com 10 a 1000 bolas (ADR 0044), e no modo de debug do hóquei; falta medir com as gotas da Pinta
- [X] Narrow phase: disco contra taco e barras
- [X] SAT: polígono contra polígono, na física e nos testes. Desde os tacos redondos (ADR 0020), não corre durante a partida; volta ao jogo na petanca, comparado com o GJK
- [X] Convexo e côncavo, convex hull e decomposição: a peça em L do hóquei
- [X] GJK: bola contra as pedras da petanca, e o círculo contra polígono de toda a física (ADR 0049); comparado com o SAT e com o teste antigo em 20 000 pares, com `tools/measure_gjk`
- [X] Deteção contínua e time of impact: o disco rápido que atravessaria uma barra; a IA do hóquei usa-a para ver se a linha de tiro bate num obstáculo

## P7 Eventos: `p07_eventos.md`

- [X] Event loop: o game loop consome os eventos PyGame, e os eventos de jogo entregam-se no início do frame seguinte, pela ordem da fila
- [X] Eventos próprios com `pygame.event.custom_type()`: o golo e o fim da partida (`GOAL_SCORED`, `MATCH_OVER`), que o `MatchEvents` tira da comparação dos estados
- [X] Eventos da rede: a thread do lobby alimenta o loop por uma fila, e a porta UDP da partida lê-se no loop, uma vez por frame (a thread do lobby no `p04_padroes.md`, na Event Queue, e em `codigo/party/net/link.md`; a porta UDP no `p08_rede.md`, na "Partida em rede"; o resumo no `p07_eventos.md`, p.27)

## P8 Rede: `p08_rede.md`

- [X] IP, multicast (classe D) e TTL: as salas anunciam-se com o minijogo e ninguém escreve IPs (falta o ensaio em dois PCs no hotspot)
- [X] Sockets e TCP: lobby, revanche e lançamentos da petanca: o lobby por TCP, com o framing, a thread, o prazo, o anfitrião árbitro, os ecrãs, a partida e a revanche em rede; e o lançamento do convidado da petanca, numa mensagem `Throw` pelo lobby, com a mira e a força que ele viu (ADR 0054); cinco testes do `LobbyTest` provam que o `Throw` da partida chega à caixa do anfitrião e que um `Throw` fora de sítio cai ou fecha o lobby ([`test_lobby.md`](codigo/tests/test_lobby.md))
- [X] UDP: o estado dos três minijogos, um por tick, que o convidado desenha 3 ticks atrás (ADR 0027); a Pinta manda só as casas que mudaram (ADR 0048), e a petanca roda a mira por UDP e manda o lançamento por TCP (ADR 0054)
- [X] Perdas, repetidos e ordem trocada do UDP: os comandos do convidado repetem-se em cada datagrama, e o anfitrião filtra-os pelo tick (ADR 0026); o convidado desenha o estado 3 ticks atrás, e um estado perdido não se nota (ADR 0027); a partida em rede lê a porta da sala uma vez por frame, só do outro PC, e vê a queda pelo silêncio (ADR 0031); o silêncio fecha a sala, e o lobby diz que a ligação caiu (ADR 0032)
- [X] Protocolo binário com `struct`: comandos e estado do hóquei, com os tamanhos medidos
- [X] MTU e envio de diferenças: a Pinta em rede manda só as casas que mudaram, repetidas 8 ticks, e o chão inteiro uma vez por segundo, sempre abaixo dos 1472 bytes (ADR 0048)

## P9 Game engines: `p09_engines.md`

- [X] Actor e componentes: o jogador da Pinta, feito de três componentes (movimento, pontaria e disparo), explicado no Component da P4 e ligado na P9, em Subsistemas (ADR 0041)
- [X] ECS e data oriented design: gotas da Pinta, comparadas com sprites e com objetos (ADR 0040)
- [X] Singletons e alternativas: nenhum Singleton; o áudio e as imagens pedem-se ao Service Locator, e a rede chega pelo construtor (P9, em Subsistemas; ADR 0028 e 0034)
- [X] Scene graph: os menus, os painéis, o fim e o HUD são árvores de nós com posições relativas ao pai (ADR 0035)
- [X] Subsistemas: que módulo faz de rendering, física, som, scripting, IA, rede e scene graph, com a coesão e o acoplamento de cada um (README, secção Pacotes, dependências e subsistemas; #45)

## P10 IA: `p10_ia.md`

- [X] NPC: IA do hóquei, que prevê o disco simulando a física; IA simples da petanca, que calcula a força pela inversa da travagem
- [X] PCG: arena da Pinta gerada por semente, em espelho e com folgas; o estado só leva a semente (ADR 0046)
- [X] A*: a IA da Pinta anda à volta dos blocos até às marcas e às zonas longe; o caminho vê-se no F3 (ADR 0047)
- [X] Agente que resolve problemas: estado, operadores, sucessores e custo, na petanca (a mesa, dez lançamentos, a simulação da própria petanca, os lançamentos simulados)
- [X] MINIMAX e função de avaliação: petanca, níveis fácil e médio, com a avaliação pela última bola (ADR 0050); medido com `tools/measure_petanque_ai`
- [X] MCTS e Monte Carlo: petanca, nível difícil, comparado com o MINIMAX em 10 partidas por confronto (ADR 0051): ganha 10–0 ao NPC simples e, com a rede neuronal, perde 0–10 ao fácil e ao médio (1–9 ao médio com a fórmula)
- [X] Redes neuronais: petanca, direção e força para pôr a bola num ponto (ADR 0052); treinada com `tools/train_petanque_net`, erra 1,6 unidades em média contra 1,2 da fórmula

## P11 Engines e bibliotecas: `p11_bibliotecas.md`

- [X] Porquê PyGame e SDL: uma biblioteca de base e não um engine, para o motor ser nosso; pygame-ce desde o primeiro commit, e hoje o único dos dois com versão compilada para Python 3.14 no Windows (README, secção Porquê PyGame e SDL)

## Multimédia, ficha e PyGame 101: `multimedia.md`

- [X] Sprites, imagens e transparência: o fundo dos menus com `convert`, os avatares do HUD e a faísca com `convert_alpha`, o avatar meio transparente com `set_alpha`; sem texturas, porque o jogo desenha-se a partir das formas da física (ADR 0060)
- [X] Animação: a folha da faísca, feita por script (`tools/make_images.py`), cortada com `subsurface` e animada pelo tempo do jogo num `Sprite` dentro de um `Group` (ADR 0060)
- [X] Som: um efeito por ação (o sintetizador, o mixer e os sons do menu e da interface, ADR 0055; os do hóquei, com o sinal do serviço que se vê e se ouve, ADR 0056; os da Pinta, com o ponto da carga cheia, ADR 0057; os da petanca, com o ponto da carga cheia e «SEM PONTOS», ADR 0058)

## Fora do projeto

- "Predictive state updates" (P8 p.21): tema de investigação dos slides, não matéria. A previsão no cliente também fica de fora, e não está nos slides.
- Vídeo (ficha): só se o docente o exigir.
