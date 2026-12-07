# Apresentação da defesa: slides

Em resumo: o que aparece em cada slide da apresentação da defesa, pela ordem. Para cada slide: a mensagem, a matéria, o que aparece no slide, o visual, as armadilhas («Cuidado») e onde ler mais. A fala, a matéria explicada do zero e as perguntas de treino vão para o `guiao.md`, ao lado.

## Antes de tudo

- **Duração.** Ainda não sabemos quanto dura a apresentação: perguntem ao docente. Esta estrutura dá cerca de 13,5 min de fala e 2 min de demo. O guião vai trazer os cortes para 10 min.
- **Quem fala.** A combinar entre os dois. Na defesa, cada um explica sobretudo o que o outro escreveu (`docs/ROADMAP.md`, secção Defesa).
- **Língua.** Português, com os nomes dos padrões e dos algoritmos em inglês, como nos slides das aulas.
- **Demo.** Ao vivo, contra a IA, com o modo de debug (F3), que mostra a matéria no ecrã. A rede mostra-se num vídeo gravado no ensaio em dois PCs (#23), porque ao vivo depende da rede da sala.
- **Foco.** O docente foca-se nos padrões (P4), mas pode perguntar sobre tudo o que se disser.

## 1. Capa · ~15 s

- **Mensagem:** o jogo, a cadeira e os dois.
- **No slide:** «Party game 2D: três minijogos, um motor»; Tópicos de Programação para Jogos, 2026/27; os nomes dos dois.
- **Visual:** uma captura de cada minijogo, lado a lado.

## 2. O jogo · ~40 s, mais 30 s de demo

- **Mensagem:** três minijogos de arena vista de cima, para dois jogadores: hóquei, Pinta a arena e petanca. Cada um joga-se contra a IA ou em rede, entre dois PCs, e no fim há revanche.
- **Pilares:** a matéria toda, sem repetir tópicos; rede e IA em todos os minijogos, com o mesmo código; minijogos coerentes, com a mesma vista, a mesma física e os mesmos controlos.
- **Demo 1:** um pouco de hóquei contra a IA.
- **No slide:** «Hóquei, Pinta a arena e petanca, contra a IA ou em rede», e uma linha por minijogo:
  - Hóquei: tempo real; ganha quem marca primeiro 5 golos.
  - Pinta a arena: tempo real; ganha quem tem mais chão pintado ao fim de 60 s.
  - Petanca: por turnos; ganha quem chega primeiro a 5 pontos.
  - Em letra pequena, os três pilares.
- **Visual:** uma captura de cada minijogo. A demo arranca daqui.
- **Ler mais:** [`design.md`](../../design.md).

## 3. A matéria pelos minijogos · ~30 s

- **Mensagem:** cada minijogo leva tópicos diferentes. O hóquei monta o motor, a física e a primeira máquina de estados. A Pinta leva o ECS, o A*, a geração procedural e o envio de diferenças pela rede. A petanca leva o GJK, o MINIMAX, o MCTS e a rede neuronal.
- **No slide:** «Cada minijogo leva matéria diferente», a tabela abaixo e, por baixo, «O motor (Game Loop, Command, Double Buffer, Observer, State, Service Locator) serve os três.»
- **Visual:** só a tabela.
- **Ler mais:** [`design.md`](../../design.md), as tabelas «Matéria» de cada minijogo.

| | Hóquei | Pinta a arena | Petanca |
|---|---|---|---|
| Padrões (P4) | Type Object, Bytecode | Component, Prototype, Flyweight | desfazer (Command) |
| Estados (P5) | IA de Moore, com uma saída de Mealy | — | a ronda como DFA |
| Física (P6) | Newton, o L côncavo (hull e decomposição), deteção contínua | balística, broad phase | GJK, comparado com o SAT |
| IA (P10) | FSM que prevê o disco | A*, arena por semente | MINIMAX, MCTS, rede neuronal |
| Rede (P8) | o estado por UDP | só as casas que mudaram | o lançamento por TCP |
| Engines (P9) | — | ECS nas gotas | — |

## 4. Arquitetura: pacotes e subsistemas · ~50 s

- **Mensagem:** o motor é nosso, sobre uma biblioteca (pygame-ce, sobre o SDL) e não sobre um engine. Os pacotes só dependem para baixo, sem ciclos. As regras, a física e a IA correm sem pygame e testam-se sozinhas.
- **Matéria:** coesão, acoplamento, encapsulamento, abstração e herança (P3); os subsistemas de uma engine e o scene graph (P9); biblioteca e engine, o SDL (P11).
- **No slide:** «Um motor nosso, em pacotes que só dependem para baixo», o diagrama e duas linhas por baixo:
  - As regras, a física e a IA correm sem pygame.
  - pygame-ce: uma biblioteca sobre o SDL, não um engine.
- **Visual:** o diagrama de pacotes do `README.md`, simplificado a sete caixas: `app`, `screens`, `minigames`, `net`, `core`, `physics` e `ui`.
- **Cuidado:** os pontos fracos ficaram de propósito: o acoplamento common do Service Locator e o stamp dos renderers, que recebem o estado inteiro.
- **Ler mais:** [README, Pacotes, dependências e subsistemas](../../../README.md#pacotes-dependências-e-subsistemas), [`p03_oop.md`](../p03_oop.md), [`p09_engines.md`](../p09_engines.md), [`p11_bibliotecas.md`](../p11_bibliotecas.md).

## 5. O caminho de um tick · ~60 s

- **Mensagem:** tudo acontece num ciclo de 60 ticks por segundo. Uma tecla vira um comando, o game loop avança o minijogo um passo e sai um estado imutável. Quatro partes leem esse estado sem o mudar: o desenho, os eventos, a IA e a rede.
- **Matéria:** Game Loop, Update Method, Command, Double Buffer, Observer e Event Queue (P4); o event loop e os eventos próprios (P7).
- **No slide:** «Um tick: da tecla ao ecrã, 60 vezes por segundo», e o diagrama em caixas: teclado, IA ou rede → comando → game loop → minijogo → estado imutável → desenho, eventos, IA e rede. Cada caixa com o padrão ao lado.
- **Visual:** o diagrama do tick de `docs/defesa/README.md`, redesenhado em caixas.
- **Cuidado:** os eventos de jogo (o golo, o fim) não saem da simulação: saem da comparação do estado novo com o anterior, e chegam a quem os ouve no início do frame seguinte.
- **Ler mais:** [o caminho de um tick](../README.md#o-caminho-de-um-tick), [`p04_padroes.md`](../p04_padroes.md), [`p07_eventos.md`](../p07_eventos.md).

## 6. Duas regras do motor · ~55 s

- **Mensagem:** o minijogo não sabe quem joga, porque o teclado, a IA e a rede dão os mesmos comandos. E o tempo do jogo é fixo: a física avança em passos de 1/60 s, seja qual for o ritmo do ecrã, e o desenho interpola entre os dois últimos estados.
- **Matéria:** Command e desfazer (P4); abstração, o `Controller` (P3); passo fixo com acumulador e Double Buffer (P4); o tempo de um frame (P2).
- **No slide:** «O minijogo não sabe quem joga, e o tempo do jogo não depende do ecrã», em duas colunas:
  - Esquerda: teclado, IA e rede → os mesmos comandos, como `Move(tick, x=-1, y=0)`. Contra a IA, a tecla U desfaz o último lançamento da petanca.
  - Direita: passo fixo de 1/60 s, com acumulador; o desenho interpola entre os dois últimos estados; um frame a 60 Hz tem 16,67 ms, e um tick do hóquei gasta ~0,14 ms.
- **Visual:** à esquerda, três setas para uma caixa; à direita, uma linha do tempo com ticks regulares por cima e frames irregulares por baixo.
- **Ler mais:** [`controller.md`](../codigo/party/core/controller.md), [`loop.md`](../codigo/party/core/loop.md), [`p02_hardware.md`](../p02_hardware.md).

## 7. Os 15 padrões num mapa · ~45 s

- **Mensagem:** usamos 14 dos 15 padrões da P4, cada um onde resolve um problema concreto. O Singleton fica de fora de propósito.
- **Matéria:** a P4 toda.
- **No slide:** «14 dos 15 padrões da P4, cada um num problema concreto» e a tabela abaixo.
- **Visual:** só a tabela, com o Singleton a cinzento.
- **Cuidado:** o Service Locator também é um ponto global. A diferença: deixa trocar o serviço (o nulo nos testes, o verdadeiro no jogo) sem mexer em quem o pede.
- **Ler mais:** [`p04_padroes.md`](../p04_padroes.md).

| Padrão | Onde | O problema que resolve |
|---|---|---|
| Game Loop | `core/loop.py` | a física não depende dos FPS |
| Update Method | o `update` de cada minijogo e de cada taco | cada coisa avança o seu passo |
| Double Buffer | os estados `previous` e `current`; `display.flip` | ninguém vê um estado a meio |
| Command | teclado, IA e rede; o desfazer da petanca | o minijogo não sabe quem joga |
| State | um objeto por ecrã do fluxo | cada ecrã decide o que faz |
| Subclass Sandbox | a base `Minigame` | cada minijogo só escreve as regras |
| Component | o jogador da Pinta | movimento, pontaria e disparo separados |
| Observer | o golo e o fim da partida | quem publica não conhece quem ouve |
| Event Queue | o teclado, a thread do lobby, os comandos da rede | o que chega a meio espera pelo frame |
| Service Locator | o som e as imagens | um serviço que se troca, com o nulo por defeito |
| Singleton | não se usa | — |
| Type Object | obstáculos e power-ups em JSON | tipos novos sem classes novas |
| Bytecode | os power-ups do hóquei | efeitos como programas em dados |
| Flyweight | a tinta do chão da Pinta | 1200 casas partilham um objeto por cor |
| Prototype | os tipos de disparo da Pinta | cada bola é um clone do tipo em uso |

## 8. Padrões que põem o comportamento nos dados · ~60 s

- **Mensagem:** os obstáculos e os power-ups do hóquei são dados em JSON (Type Object). O efeito de cada power-up é um programa pequeno, corrido por uma máquina de pilha (Bytecode). Na Pinta, os tipos de disparo são protótipos clonados (Prototype), e a tinta do chão é um só objeto por cor (Flyweight).
- **Matéria:** Type Object, Bytecode, Prototype e Flyweight (P4).
- **No slide:** «Comportamento em dados», em quatro quadrantes:
  - Type Object: cada tipo de obstáculo e de power-up é uma entrada em JSON, não uma classe.
  - Bytecode: o efeito de um power-up é um programa para uma máquina de pilha.
  - Prototype: cada disparo da Pinta clona o protótipo do tipo em uso (normal, rápido, largo).
  - Flyweight: as 1200 casas do chão partilham um objeto de tinta por cor; 1,3 KiB de objetos, contra 314 KiB com um por casa.
- **Visual:** no quadrante do Bytecode, o programa do power-up `boost`, tal como está no `powerups.json`: `"PUCK_VX", ["PUSH", 1.5], "MUL", "PUCK_VY", ["PUSH", 1.5], "MUL", "SET_PUCK_VELOCITY"`.
- **Cuidado:** Type Object e Prototype confundem-se. O Type Object diz o que um tipo é; o Prototype faz objetos novos copiando um exemplar.
- **Ler mais:** [`p04_padroes.md`](../p04_padroes.md), [`bytecode.md`](../codigo/party/minigames/hockey/bytecode.md).

## 9. Padrões que organizam o código · ~55 s

- **Mensagem:** cada minijogo herda da base `Minigame`, que lhe dá a física, os eventos e o marcador (Subclass Sandbox). O jogador da Pinta é feito de componentes (Component), e as gotas de tinta vivem em arrays (ECS). O som e as imagens pedem-se a um Service Locator, com um serviço nulo por defeito, em vez de um Singleton.
- **Matéria:** Subclass Sandbox, Component, Service Locator e Singleton (P4); actor, ECS e data oriented design, singletons e as alternativas (P9).
- **No slide:** «Organizar o código», em quatro caixas:
  - Subclass Sandbox: a `Minigame` dá as operações (a física, os eventos, o marcador); cada minijogo escreve só as regras de um tick.
  - Component: o jogador da Pinta é movimento, pontaria e disparo.
  - ECS: as gotas de tinta vivem em arrays; com 10 000 gotas, 49 bytes por gota, contra 414 com sprites.
  - Service Locator: o som e as imagens, com um serviço nulo por defeito. Nenhum Singleton.
- **Visual:** as quatro caixas; na do ECS, uma tabela pequena com uma linha por array.
- **Cuidado:** o ECS ganha aos sprites em tempo e em memória, mas em Python perde em tempo para objetos simples (5,2 ms contra 2,8 ms com 10 000 gotas), porque cada leitura de um array cria um número novo. Digam-no antes que vo-lo perguntem.
- **Ler mais:** [`p04_padroes.md`](../p04_padroes.md), [`p09_engines.md`](../p09_engines.md).

## 10. Máquinas de estados · ~60 s

- **Mensagem:** o fluxo do jogo (menu, escolha, lobby, jogo, pausa, fim) é um DFA, com uma tabela (estado, evento) → estado e um objeto por ecrã. Os códigos de teclas no menu são um NDFA. A IA do hóquei é uma FSM de Moore, com uma só saída de Mealy, o som.
- **Matéria:** 5-tuplo, DFA, NDFA, Moore, Mealy e a FSM de um NPC (P5); State (P4).
- **No slide:** «Máquinas de estados: o fluxo, os códigos e a IA», em três blocos:
  - Fluxo do jogo: um DFA, com δ numa tabela (estado, evento) → estado, e um objeto por ecrã (State).
  - Códigos do menu (`coral`, `cobre`, `ciano`): um NDFA, com um conjunto de estados ativos.
  - IA do hóquei: Defender, Atacar e Recuperar; Moore, com o som como única saída de Mealy.
- **Visual:** o diagrama de estados do fluxo, desenhado a partir da tabela de `party/core/flow.py`; ao lado, o NDFA dos três códigos.
- **Cuidado:** a ronda da petanca também é um DFA, mas sem tabela, e o desenho depende só da fase (Moore).
- **Ler mais:** [`p05_fsm.md`](../p05_fsm.md).

## 11. Física: mover e filtrar · ~45 s, mais 30 s de demo

- **Mensagem:** os corpos seguem as leis de Newton (inércia, atrito, impulsos), e as bolas voam em arco, com gravidade. Para não testar todos os pares de corpos, uma grelha de caixas (AABB) escolhe só os que estão perto uns dos outros.
- **Demo 2:** o F3 no hóquei mostra as caixas, a grelha, o hull do L e as normais.
- **Matéria:** leis de Newton (P6); balística e gravidade (ficha); broad phase, AABB e grelha uniforme (P6).
- **No slide:** «Newton para mover, uma grelha para filtrar», com três linhas:
  - Inércia, atrito e impulsos no disco, nos tacos e nas bolas.
  - Voo em arco: z'' = −g, pela fórmula exata; a sombra mostra onde a bola cai.
  - Broad phase: com 1000 bolas, os pares testados descem de 503 506 para 614, e o passo da física de 784 ms para 9,1 ms.
- **Visual:** uma captura do hóquei com o F3, para o caso de a demo falhar.
- **Cuidado:** no hóquei, com 15 corpos, a grelha custa mais do que poupa (de 157–165 µs para 261–266 µs por tick). Está lá por ser matéria da P6, e a medição com 1000 bolas mostra o que poupa.
- **Ler mais:** [`p06_fisica.md`](../p06_fisica.md).

## 12. Física: o contacto exato · ~60 s

- **Mensagem:** depois do filtro, cada par testa-se a sério: o SAT entre polígonos e o GJK entre a bola e as pedras da petanca. A peça em L do hóquei é côncava: tem um convex hull para o teste rápido e é partida em dois retângulos para o exato. O disco rápido usa deteção contínua, para não atravessar as barras.
- **Matéria:** narrow phase, SAT, GJK, convexo e côncavo, convex hull, decomposição, deteção contínua e time of impact (P6).
- **No slide:** «O contacto exato», com quatro linhas:
  - SAT: dois polígonos convexos não se tocam se houver um eixo onde as sombras deles não se sobrepõem.
  - GJK: a distância entre dois convexos, pela diferença de Minkowski; a bola contra as pedras da petanca.
  - O L do hóquei: o convex hull para o teste rápido, dois retângulos para o exato.
  - Deteção contínua: o instante do choque (time of impact), para o disco não atravessar uma barra.
- **Visual:** três desenhos pequenos: o eixo do SAT, o L com o hull, o disco antes e depois de uma barra.
- **Cuidado:** o SAT já não corre durante a partida do hóquei, desde os tacos redondos (ADR 0020). Entre polígonos, o GJK é mais lento do que o SAT (9,5 µs contra 4,5 µs); é o teste círculo-polígono de toda a física.
- **Ler mais:** [`p06_fisica.md`](../p06_fisica.md), [`collision.md`](../codigo/party/physics/collision.md).

## 13. Rede · ~75 s, mais 20 s de vídeo

- **Mensagem:** as salas anunciam-se por multicast, e por isso ninguém escreve IPs. O lobby e a revanche vão por TCP, que garante a entrega. A partida vai por UDP: o anfitrião simula e manda um estado por tick, e o convidado manda os comandos, repetidos em cada datagrama, e desenha 3 ticks atrás, para um estado perdido não se notar.
- **Vídeo:** uma partida em dois PCs, gravada no ensaio.
- **Matéria:** IP, multicast, classe D, TTL, sockets, TCP, UDP, perdas e ordem trocada, protocolo binário com `struct`, MTU e envio de diferenças (P8); a thread do lobby e a sua fila (P7).
- **No slide:** «Multicast para encontrar, TCP para combinar, UDP para jogar», em três colunas:
  - Encontrar: o anfitrião anuncia a sala por multicast, e quem procura vê a lista.
  - Combinar: o lobby e a revanche por TCP, com o anfitrião a decidir.
  - Jogar: por UDP. O anfitrião simula e manda um estado por tick (51 bytes no hóquei); o convidado manda os comandos, repetidos em cada datagrama, e desenha 3 ticks atrás.
  - Rodapé: a Pinta manda só as casas que mudaram, 300 bytes por datagrama em média, em vez de 1468, e sempre abaixo dos 1472 que passam sem ser partidos.
- **Visual:** dois PCs com as três setas; depois, o vídeo do ensaio.
- **Cuidado:** a queda do outro PC vê-se por 3 s de silêncio.
- **Ler mais:** [`p08_rede.md`](../p08_rede.md).

## 14. IA em tempo real · ~50 s, mais 20 s de demo

- **Mensagem:** a IA do hóquei é uma FSM (Defender, Atacar, Recuperar) que prevê o disco correndo a física para a frente. A da Pinta anda por A* à volta dos blocos, até às marcas no chão e às zonas longe, e dispara para a casa por pintar mais próxima, numa arena gerada a partir de uma semente.
- **Demo 3:** o F3 na Pinta mostra o caminho do A*.
- **Matéria:** NPC, A* e geração procedural (P10); FSM (P5).
- **No slide:** «Uma FSM que prevê e um A* na grelha», com duas linhas:
  - Hóquei: Defender, Atacar e Recuperar; prevê o disco correndo a física para a frente.
  - Pinta: A* em 8 direções, com a distância octil como heurística, em 0,26 ms por caminho. A arena sai de uma semente, em espelho, e pela rede só vai a semente.
- **Visual:** uma captura do F3 na Pinta, com o caminho.
- **Ler mais:** [`p10_ia.md`](../p10_ia.md).

## 15. IA da petanca: procurar e aprender · ~75 s

- **Mensagem:** a petanca é um problema de procura: o estado é a mesa, os operadores são dez lançamentos, o sucessor sai da física verdadeira e o custo são os lançamentos simulados. O fácil e o médio fazem MINIMAX a 1 e a 2 lançamentos; o difícil faz MCTS. Uma rede neuronal pequena diz com que mira e força a bola chega ao ponto escolhido. O difícil ganha 10–0 ao NPC simples, mas perde 0–10 ao fácil e ao médio: o slide mostra o resultado e a razão (ADR 0051).
- **Matéria:** agente que resolve problemas, MINIMAX, função de avaliação, MCTS, Monte Carlo, redes neuronais e retropropagação (P10); o UCB1, que não está nos slides.
- **No slide:** «Procurar o melhor lançamento e aprender a fazê-lo», com quatro linhas:
  - O problema: o estado é a mesa, os operadores são 10 lançamentos, o sucessor sai da física verdadeira e o custo são os lançamentos simulados.
  - Fácil: MINIMAX a 1 lançamento (10 simulados, 0,21 s). Médio: MINIMAX a 2 (79, 1,73 s). Difícil: MCTS com 60 iterações (153, 3,2 s).
  - Rede neuronal 2 → 12 → 12 → 2: do ponto à mira e à força; falha por 1,6 unidades em média, contra 1,2 da fórmula.
  - O difícil ganha 10–0 ao NPC simples e perde 0–10 ao fácil e ao médio: os rollouts ao acaso avaliam a mesa como se os jogadores falhassem muito, e as nossas IAs quase não falham.
- **Visual:** a árvore do MINIMAX a dois níveis ao lado da do MCTS; a captura do F3 da petanca, com os pontos que o MCTS experimentou.
- **Cuidado:** o corte alpha-beta não está nos slides e ficou de fora. A rede neuronal falha mais do que a fórmula; está lá por ser matéria.
- **Ler mais:** [`p10_ia.md`](../p10_ia.md), [ADR 0051](../../decisoes/adr_0051_mcts_da_petanca.md).

## 16. Multimédia, medições e o que ficou de fora · ~40 s

- **Mensagem:** as imagens e os sons saem de scripts do projeto: uma faísca animada como sprite, o marcador meio transparente e os sons em WAV, tocados no mixer. Um tick do hóquei gasta menos de 1% de um frame a 60 FPS. Ficam de fora, de propósito, o corte alpha-beta e a previsão no cliente, que não são matéria dos slides.
- **Matéria:** sprites, transparência, animação e som (ficha; PyGame 101); o hardware (P2).
- **No slide:** «Multimédia, medições e o que ficou de fora», com quatro linhas:
  - Imagens: a faísca é uma folha de imagens, cortada e animada como `Sprite`; os números do marcador são meio transparentes.
  - Som: 12 WAV, lidos no arranque e tocados no mixer; os menus num canal só deles.
  - Um tick do hóquei gasta ~0,14 ms, menos de 1% de um frame a 60 FPS.
  - Fora, de propósito: o corte alpha-beta e a previsão no cliente.
- **Visual:** a folha da faísca, ampliada.
- **Ler mais:** [`multimedia.md`](../multimedia.md), [README, Medições](../../../README.md#medições).

## Cobertura da matéria

Cada tópico das aulas e o slide onde aparece. O que não couber num slide fica no guião, na secção da matéria fora dos slides.

| Aula | Tópicos | Slides |
|---|---|---|
| P2 Hardware | o tempo de um frame, o tamanho de um datagrama, a placa de som | 6, 13, 16 |
| P3 OOP | objetos, coesão, acoplamento, encapsulamento, abstração, herança | 4, 6 |
| P4 Padrões | os 15 padrões | 5 a 9; o mapa no 7 |
| P5 Máquinas de estados | 5-tuplo, DFA, NDFA, Moore, Mealy, a FSM de um NPC | 10, 14 |
| P6 Física | leis de Newton, broad phase, AABB, grelha, narrow phase, SAT, GJK, convexo e côncavo, hull, decomposição, deteção contínua | 11, 12 |
| Ficha | balística e gravidade; sprites, transparência, animação, som | 11, 16 |
| P7 Eventos | event loop, eventos próprios, handlers, filas, threads | 5, 13 |
| P8 Rede | IP, multicast, TTL, sockets, TCP, UDP, perdas, `struct`, MTU, diferenças | 13 |
| P9 Engines | subsistemas, actor e componentes, ECS, singletons e alternativas, scene graph, middleware | 4, 9 |
| P10 IA | NPC, geração procedural, A*, agente, MINIMAX, avaliação, MCTS, Monte Carlo, redes neuronais | 14, 15 |
| P11 Bibliotecas | biblioteca e engine, o SDL | 4 |
