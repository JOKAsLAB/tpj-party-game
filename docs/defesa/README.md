# Defesa

A matéria de TPJ explicada tal como está no nosso código. É daqui que se estuda para a defesa oral, onde os dois explicam o projeto todo.

Cada aula tem um ficheiro, criado quando entra o primeiro código (ou a secção do README) dessa aula. Para cada tópico:

1. O conceito, explicado de raiz, com a página do slide.
2. Onde está no nosso código (ficheiro, classe, função), com um excerto das linhas que importam.
3. Porquê assim, e a alternativa que ficou de fora.
4. Números, quando há medições.
5. Perguntas que o júri pode fazer, com resposta.

O ficheiro atualiza-se no mesmo PR que muda o código. Uma caixa marcada abaixo quer dizer que o tópico já está explicado. O mapa do código, abaixo, diz o que faz cada módulo e que tópicos cobre.

Além dos ficheiros por aula, a pasta `codigo/` explica cada ficheiro de código quase linha a linha, no mesmo caminho do código, com a matéria e as perguntas que o docente pode fazer. Os dois lados apontam um para o outro.

## Mapa do código

| Módulo | O que faz | Tópicos |
|---|---|---|
| `party/__main__.py` | ponto de entrada: jogar e o smoke test | — |
| `party/app.py` | monta a partida; janela, eventos (as teclas vão para o teclado), relógio e desenho de cada frame | Game Loop, Double Buffer (`flip`) (P4) |
| `party/core/commands.py` | comandos dos jogadores e o seu formato binário | Command (P4), protocolo binário (P8) |
| `party/core/controller.py` | contrato de quem produz comandos: teclado, IA, rede | Command (P4) |
| `party/core/interpolation.py` | valores entre dois estados, para desenhar entre ticks | Double Buffer (P4) |
| `party/core/keyboard.py` | controlador do teclado: teclas premidas viram comandos; o mapa das teclas | Command, Event Queue (P4) |
| `party/core/loop.py` | game loop de passo fixo com acumulador; os dois últimos estados | Game Loop, Update Method, Double Buffer (P4) |
| `party/core/state.py` | estado de um tick, imutável, e o seu formato binário | Double Buffer (P4), protocolo binário (P8) |
| `party/minigames/hockey/ai.py` | IA do hóquei como controlador: guarda a baliza, à altura do disco | Command (P4), IA num adversário (P10) |
| `party/minigames/hockey/renderer.py` | desenho do hóquei, interpolado | Double Buffer (P4) |
| `party/minigames/hockey/simulation.py` | regras do hóquei: tacos, metades, fotografia do tick | Update Method (P4) |
| `party/minigames/hockey/state.py` | estado do hóquei e os seus eventos | Mealy (P5), MTU (P8) |
| `party/physics/body.py` | corpos, círculos e polígonos convexos | Newton, convexo e côncavo (P6) |
| `party/physics/world.py` | mundo da física, passo fixo; o `Contact` que a narrow phase vai preencher | Game Loop (P4) |
| `tools/measure_tick.py` | medição do tick e do desenho: tempo, perfil e memória | Game Loop (P4): orçamento do frame |

## P2 História e hardware: `p02_hardware.md`

- [ ] Limitações do hardware: contexto no README

## P3 OOP: `p03_oop.md`

- [ ] Coesão e acoplamento, com os tipos de cada: o código todo; README com diagrama
- [ ] Encapsulamento, abstração e herança: o código todo

## P4 Padrões: `p04_padroes.md`

- [X] Game Loop: passo fixo com acumulador
- [X] Update Method: o loop chama o `update` do minijogo, e o minijogo o de cada taco
- [X] Double Buffer: `display.flip`, e os estados `previous` e `current` com interpolação
- [ ] Command: teclado, IA e rede dão os mesmos comandos; desfazer na petanca (em parte: os comandos, o contrato e os controladores do teclado e da IA estão explicados; faltam o da rede e o desfazer)
- [ ] State: fluxo do jogo
- [ ] Subclass Sandbox: `Minigame`
- [ ] Component: entidades feitas de componentes
- [ ] Observer: golo e fim de ronda
- [ ] Event Queue: mensagens da rede num `queue.Queue` (em parte: a fila do teclado está explicada; falta a da rede)
- [ ] Service Locator: áudio e rede, com `NullAudio` nos testes
- [ ] Singleton: não se usa, e o ficheiro explica porquê
- [ ] Type Object: obstáculos e power-ups do hóquei em JSON
- [ ] Bytecode: power-ups do hóquei numa VM de pilha
- [ ] Flyweight: grelha do chão da Pinta
- [ ] Prototype: tipos de disparo da Pinta

## P5 Máquinas de estados: `p05_fsm.md`

- [ ] 5-tuplo e DFA: fluxo do jogo (menu, escolha, modo, jogo, fim, revanche), com δ numa tabela (estado, evento) → estado
- [ ] NDFA: códigos de teclas no menu, com um conjunto de estados ativos
- [ ] Moore e Mealy: IA do hóquei, em que o sprite depende do estado e o som sai na transição
- [ ] FSM de um NPC: IA do hóquei com Defender, Atacar e Recuperar

## P6 e ficha, física e colisões: `p06_fisica.md`

- [ ] Leis de Newton: disco, tacos e bolas (inércia, atrito, impulsos)
- [ ] Balística e gravidade: voo em arco com sombra na Pinta e na petanca
- [ ] Broad phase, AABB e grelha uniforme: gotas da Pinta, com medição antes e depois
- [ ] Narrow phase: disco contra taco e barras
- [ ] SAT: taco contra barras, ambos retângulos rodados
- [ ] Convexo e côncavo, convex hull e decomposição: a peça em L do hóquei
- [ ] GJK: bola contra as pedras da petanca, comparado com o SAT
- [ ] Deteção contínua e time of impact: o disco rápido que atravessaria uma barra

## P7 Eventos: `p07_eventos.md`

- [ ] Event loop: o game loop consome os eventos PyGame
- [ ] Eventos próprios com `pygame.event.custom_type()`: golo e fim de ronda
- [ ] Eventos da rede: a thread de rede alimenta o loop por uma fila

## P8 Rede: `p08_rede.md`

- [ ] IP, multicast (classe D) e TTL: as salas anunciam-se com o minijogo e ninguém escreve IPs
- [ ] Sockets e TCP: lobby, revanche e lançamentos da petanca
- [ ] UDP: estado dos três minijogos
- [X] Protocolo binário com `struct`: comandos e estado do hóquei, com os tamanhos medidos
- [ ] MTU e envio de diferenças: a grelha da Pinta

## P9 Game engines: `p09_engines.md`

- [ ] Actor e componentes: entidades
- [ ] ECS e data oriented design: gotas da Pinta, comparadas com sprites
- [ ] Singletons e alternativas: Service Locator
- [ ] Scene graph: menus, HUD e ecrã de fim
- [ ] Subsistemas: que módulo faz de rendering, física, som, IA e rede (README)

## P10 IA: `p10_ia.md`

- [ ] NPC: IA do hóquei, que prevê o disco simulando a física
- [ ] PCG: arena da Pinta gerada por semente; pela rede só vai a semente
- [ ] A*: a IA da Pinta vai à zona por pintar mais próxima
- [ ] Agente que resolve problemas: estado, operadores, sucessores e custo, na petanca
- [ ] MINIMAX e função de avaliação: petanca, níveis fácil e médio
- [ ] MCTS e Monte Carlo: petanca, nível difícil, comparado com o MINIMAX
- [ ] Redes neuronais: petanca, direção e força para pôr a bola num ponto

## P11 Engines e bibliotecas: `p11_bibliotecas.md`

- [ ] Porquê PyGame e SDL (README)

## Multimédia, ficha e PyGame 101: `multimedia.md`

- [ ] Sprites, imagens e transparência: texturas, fundos e avatares com `convert_alpha`
- [ ] Animação: sprite sheets feitas por script e animadas por tempo
- [ ] Som: um efeito por ação

## Fora do projeto

- Previsão no cliente (P8 p.21): tema de investigação dos slides, não matéria.
- Vídeo (ficha): só se o docente o exigir.
