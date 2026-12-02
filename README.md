# Party game (TPJ)

Party game 2D em rede, em Python com pygame-ce, para a cadeira de Tópicos de Programação para Jogos do Mestrado em Desenvolvimento de Jogos Digitais da Universidade de Aveiro (2026/27). Tem três minijogos de arena vista de cima, hóquei no gelo, Pinta a arena e petanca, que se jogam contra outro PC na rede ou contra a IA.

Estado: em desenvolvimento. O M1, motor e hóquei contra a IA, está fechado; segue-se o M2, hóquei em rede. Os marcos estão no [docs/ROADMAP.md](docs/ROADMAP.md) e as tarefas nas issues.

## Grupo

- Joaquim Martins ([@JOKAsLAB](https://github.com/JOKAsLAB))
- [@AntoniovonHafe](https://github.com/AntoniovonHafe)

## Documentação

Está toda em [docs/](docs/):

- [design.md](docs/design.md): o jogo, os minijogos, o motor, a rede e onde entra cada tópico da matéria.
- [ROADMAP.md](docs/ROADMAP.md): marcos, datas, regras de trabalho e ordem de corte.
- [decisoes/](docs/decisoes/): decisões de desenho e de arquitetura, uma por ficheiro.
- [defesa/](docs/defesa/): a matéria da cadeira explicada tal como está no código.

## Como correr

Precisa de Python 3.14.

```
python -m venv .venv
.venv\Scripts\activate          # Windows
source .venv/bin/activate       # Linux e macOS
pip install -r requirements.txt
```

Com o `.venv` ativo, na raiz do repositório:

```
python -m party                              # jogar: abre no menu (os três minijogos contra a IA ou em rede)
python -m party --smoke 5                    # smoke test: para cada minijogo, entra numa partida pelo menu e joga 5 s sem janela real
python -m unittest discover -s tests -t .    # testes
python -m tools.measure_tick                 # medições do tick e do desenho
python -m tools.measure_draw                 # tempo de desenhar os menus, o fim e o HUD
python -m tools.measure_own_goals            # autogolos, golos e custo da IA do hóquei (--rev <commit> para outra versão)
python -m tools.measure_drops                # gotas da Pinta: ECS contra sprites e objetos; o tick e o frame da Pinta
python -m tools.measure_floor                # chão da Pinta: memória e desenho com e sem Flyweight
python -m tools.measure_paint_network        # Pinta em rede: tamanho dos datagramas com e sem diferenças, e perdas
python -m tools.measure_broadphase           # passo da física com muitos corpos: todos os pares contra a grelha
python -m tools.measure_gjk                  # GJK contra o SAT e o teste antigo: tempo e concordância
python -m tools.measure_petanque_ai          # os níveis da IA da petanca uns contra os outros (uns minutos)
python -m tools.train_petanque_net           # treina a rede neuronal da petanca e reescreve o net.json (uns minutos)
```

Nos três minijogos, o modo tem «Contra a IA» (na petanca, um por nível), que se joga já, e as salas. «Criar sala» anuncia a sala na rede local e «Procurar sala» lista as salas anunciadas, com o IP de cada anfitrião, sem escrever IPs. Com as setas e o Enter, o convidado entra numa sala, e os dois PCs passam ao lobby, onde cada jogador diz que sim com o Enter. Com os dois sins, a partida começa nos dois PCs: o anfitrião joga no lado esquerdo (no hóquei, o taco da esquerda) e o convidado no direito, e o HUD marca o lado de cada um com «TU». No fim, a revanche espera pelo sim dos dois, e «Sair da sala» volta ao modo. Se um jogador sair a meio, volta ao modo, e o outro vai ao lobby, que diz que ele saiu. Se a ligação cair, os dois vão ao lobby, que diz que a ligação caiu. Para experimentar, os dois PCs ligam-se à mesma rede (o hotspot de um telemóvel serve), um cria a sala e o outro procura-a. Na primeira vez, o Windows pode pedir para deixar o Python usar a rede: é preciso aceitar, e numa rede marcada como pública a firewall pode cortar os anúncios.

Na Pinta a arena, cada jogador anda com W, A, S, D, aponta com Q e E e carrega o disparo no Espaço: quanto mais tempo premido, mais longe cai a bola de tinta, que voa em arco, pinta o chão onde cai e rebenta em gotas que pintam um pouco mais longe. De 8 em 8 s aparece uma marca no chão: quem passa por cima fica 6 s com o disparo rápido (cai antes, mancha menos) ou com o largo (mancha mais), e um anel dessa cor à volta. A arena tem blocos, diferentes em cada partida, onde ninguém passa e que não se pintam; as bolas voam por cima deles. Aos 60 s ganha quem tem mais chão pintado, ou é empate. Joga-se contra a IA e em rede: na rede, os dois PCs jogam na mesma arena, da semente que o anfitrião sorteia, e só seguem as casas que mudaram.

Na petanca, cada jogador tem três bolas por ronda, e lança-as do círculo em baixo para ficarem perto do bolim. Quem lança roda a mira com Q e E e carrega a força no Espaço; enquanto carrega, um anel mostra onde a bola vai cair. A bola voa em arco, cai, rola um pouco e empurra as outras. Lança quem não tem a bola mais perto do bolim, até a ter ou ficar sem bolas. No fim da ronda, um anel à volta do bolim passa pela melhor bola de quem perdeu: as bolas do outro lá dentro são os pontos. Uma bola que sai do campo está morta; o bolim fora anula a ronda. Ganha quem chega a 5 pontos ([ADR 0045](docs/decisoes/adr_0045_regras_da_petanca.md)). As bolas da direita têm um ponto ao centro, para não se distinguirem só pela cor. Joga-se contra a IA, em três níveis («Contra a IA: fácil», «médio» e «difícil»), ou em rede; em rede, o lançamento do convidado vai por TCP, com a mira e a força que ele viu ([ADR 0054](docs/decisoes/adr_0054_petanca_em_rede.md)). O jogador começa a primeira ronda; nas seguintes, começa quem pontuou.

## Controlos

No jogo:

| Tecla | Ação |
|---|---|
| W, A, S, D | mover o taco (hóquei) ou o jogador (Pinta) |
| Q, E | rodar a pontaria (Pinta e petanca); no hóquei não fazem nada, porque o taco é redondo |
| Espaço | carregar a força enquanto está premido e lançar ao largar (Pinta e petanca) |
| U | na petanca contra a IA, desfazer o último lançamento, e a resposta da IA com ele |
| F3 | ligar e desligar o modo de debug: no hóquei, hitboxes, hull e partes do L, normais das arestas, velocidade do disco; na Pinta, a grelha do chão, o alvo de cada jogador e o caminho que a IA planeia; na petanca, onde a bola cai, mesmo sem carga |
| Esc | pausa; em rede, o menu por cima, sem pausa: a partida continua |

Para quem não consegue segurar uma tecla, `python -m party --tap-to-charge` muda o Espaço: o primeiro toque começa a carregar e o segundo lança.

Nos menus:

| Tecla | Ação |
|---|---|
| ↑, ↓ ou W, S | escolher a opção; em «Procurar sala», escolher a sala |
| Enter ou Espaço | confirmar; em «Procurar sala», entrar na sala escolhida; no lobby, dizer que sim |
| Esc | voltar ao ecrã anterior; na pausa, continuar a partida; no menu principal, escolher Sair; em «A entrar», desistir e voltar à lista; no lobby e no fim em rede, sair da sala e voltar ao modo, e o outro PC vê que saiu; no menu por cima da partida em rede, voltar a ela |

As teclas do jogo estão num mapa (`KeyBindings`, em `party/core/keyboard.py`) e trocam-se sem mexer no resto do código. Ao perder o foco da janela, o jogo abre a pausa e larga todas as teclas, e a partida só continua quando o jogador o escolher. Em rede, perder o foco abre o menu por cima e larga as teclas na mesma, mas a partida não para, porque o relógio do outro PC também não para (ADR 0032).

## Arquitetura

Um tick passa por quatro partes:

1. **Controladores.** O teclado, a IA e, no M2, a rede dão os mesmos comandos, e o minijogo não sabe de onde vêm (padrão Command, [ADR 0010](docs/decisoes/adr_0010_controladores.md)).
2. **Game loop.** Corre em passo fixo, com um acumulador: em cada tick recolhe os comandos e avança o minijogo um passo, seja qual for o ritmo do desenho ([ADR 0009](docs/decisoes/adr_0009_game_loop.md)).
3. **Minijogo.** Uma simulação pura, com as regras e a física, que no fim de cada tick publica um `State` imutável ([ADR 0008](docs/decisoes/adr_0008_simulacao_e_estado.md)). Os três minijogos herdam do `Minigame`, que lhes dá a física, os eventos e o marcador como operações e acaba a partida quando alguém chega aos pontos da vitória (Subclass Sandbox, [ADR 0021](docs/decisoes/adr_0021_base_dos_minijogos.md)).
4. **Quem lê o estado.** O desenho, a IA e, no M2, a rede só leem o `State`, nunca o alteram. O desenho interpola entre os dois últimos estados, para o movimento ser suave a qualquer número de FPS.

À volta do tick está o fluxo do jogo, do menu à partida, à pausa e ao fim. É um DFA: uma tabela (estado, evento) → estado decide o ecrã seguinte, e um objeto por ecrã decide o que esse ecrã faz (padrão State, [ADR 0024](docs/decisoes/adr_0024_fluxo_do_jogo.md)).

O golo e o fim da partida são eventos de jogo. Em cada frame, o ecrã da partida compara o estado novo com o anterior e mete os factos na fila de eventos do pygame; no início do frame seguinte, o loop entrega-os a quem se inscreveu: o HUD faz pulsar o marcador, o fluxo passa ao ecrã de fim, e o som de cada um é pedido ao serviço de áudio. Quem publica não conhece quem ouve (padrão Observer, [ADR 0033](docs/decisoes/adr_0033_eventos_de_jogo.md)).

O áudio pede-se a um Service Locator (`party/core/services.py`), que começa com um serviço nulo, mudo: os testes correm sem placa de som, e os sons verdadeiros entram no M4 sem mexer em quem os pede. Não há Singletons. O locator é o único ponto global, só para o áudio; a sala de rede chega pelo construtor ([ADR 0034](docs/decisoes/adr_0034_audio_por_service_locator.md), [ADR 0028](docs/decisoes/adr_0028_salas_por_multicast.md)).

Os menus, os painéis e o HUD são árvores de nós (scene graph, P9). Cada nó guarda a posição em relação ao pai, e o desenho desce da raiz, cada nó antes dos filhos. Mexer num painel leva as linhas com ele, e o marcador da escolha é filho da linha escolhida ([ADR 0035](docs/decisoes/adr_0035_ui_como_scene_graph.md)).

A IA da petanca é um agente que resolve problemas (P10 p.9, [ADR 0050](docs/decisoes/adr_0050_minimax_da_petanca.md)). O **estado** é a mesa parada: o bolim, as bolas, quem lança e com que mira, as bolas que faltam e quem começou a ronda. Os **operadores** são dez lançamentos: nove para parar à volta do bolim e um tiro à bola do adversário mais perto dele. O **sucessor** é a mesa depois do lançamento, numa cópia da petanca com a física, as pedras e as regras verdadeiras. O **custo** são os lançamentos simulados: 10 por jogada no fácil, 79 em média no médio. O fácil escolhe o lançamento que deixa a melhor mesa; o médio faz MINIMAX com a resposta do adversário. Uma mesa vale o resultado da ronda se todas as bolas que faltam forem bem lançadas. O difícil faz MCTS com os mesmos operadores e o mesmo sucessor: 60 vezes por jogada, desce a árvore pelo UCB1, experimenta um lançamento novo, joga a ronda até ao fim com lançamentos ao acaso perto do bolim e soma o resultado de volta ([ADR 0051](docs/decisoes/adr_0051_mcts_da_petanca.md)). A procura é um gerador, e a IA dá-lhe um passo por tick, para o jogo não parar enquanto ela pensa. A procura escolhe onde pôr a bola, e uma rede neuronal escrita à mão (2 → 12 → 12 → 2, treinada com 3000 lançamentos simulados) diz com que mira e força ([ADR 0052](docs/decisoes/adr_0052_rede_neuronal_da_petanca.md)).

O pygame só entra na janela, no input e no desenho (`party/app.py`, `party/screens.py`, `party/core/keyboard.py`, `party/core/hud.py`, a árvore da interface em `party/ui/` e os `renderer.py` de cada minijogo). As regras, a física, o game loop e a tabela do fluxo testam-se sem ele. A explicação de cada parte, ficheiro a ficheiro, está em [docs/defesa/](docs/defesa/README.md).

## Medições

Medido com `python -m tools.measure_tick` num portátil, com Python 3.14.7 e pygame-ce 2.5.8, a 2026-11-01, já com o teclado e a IA a jogar. O orçamento de um frame a 60 FPS é de 16,6 ms.

| Medida | Valor |
|---|---|
| Um tick do hóquei (game loop, controladores, simulação, física e estado) | 4,4 µs (0,03% do frame); 4,0 µs antes dos controladores |
| Memória temporária por tick | 648 bytes |
| Memória retida depois de 10 000 ticks | 0,5 KiB, sem fuga |
| Desenho de um frame, fora do ecrã | 50 a 52,5 µs |
| O primeiro `advance` do convidado com 3600 datagramas na fila | 0,2 ms; 11,4 ms se lesse a fila toda |
| Um tick da Pinta, IA contra IA, com o loop (2026-11-30) | 68 a 70 µs (0,4% do frame) |
| Desenho de um frame da Pinta, fora do ecrã (2026-11-30) | 89 a 91 µs |
| Um tick da petanca, IA contra IA, com o loop, média de um jogo inteiro (2026-11-30) | 22,6 a 24,5 µs (0,15% do frame) |
| Desenho de um frame da petanca com as 6 bolas, fora do ecrã (2026-11-30) | 44,5 a 46 µs (55 µs na 1.ª corrida, a frio) |
| Gotas da Pinta, 10 000 no ar: ECS com arrays, `Sprite` + `Group`, objetos simples | 5,2 ms, 41 ms e 2,8 ms por tick; 49, 414 e 97 bytes por gota |

Atrito e choques entre círculos (ADR 0012), medidos a 2026-11-02 noutro portátil, antes e depois no mesmo: o tick do hóquei passou de 8,9 para 9,7 µs e a memória temporária ficou nos 648 bytes. Com a narrow phase, o SAT e as quatro paredes (ADR 0013), passou para 71–72 µs, 0,43% do frame, com a mesma memória. Com a peça em L (ADR 0014), medido lado a lado noutra altura, passou de 73,8 para 83,7 µs, 0,50% do frame. Com a deteção contínua (ADR 0015), também lado a lado: de 87 para 92 µs com o disco quase parado, e de 97 para 110 µs (0,66% do frame) com ele a voar. Com os obstáculos lidos de JSON e as duas barras novas (ADR 0017), de ~91 para ~111 µs no `measure_tick`, e com os power-ups (ADR 0018) para ~117 µs, 0,70% do frame; o estado do hóquei passou de 49 para 58 bytes. A IA com FSM (ADR 0019) custa ~5–9 µs por tick e 3,7 a 4,8 ms por previsão, uma vez por remate; contra um jogador ao acaso, o disco bate atrás do jogador 193 vezes e atrás da IA 8 (com a IA antiga, 22 e 9) ([docs/defesa/p06_fisica.md](docs/defesa/p06_fisica.md)). Com os tacos redondos, medido lado a lado a 2026-11-09 noutro PC, mais lento (o mais rápido de 5 × 10 000 ticks, em três medições alternadas): o tick passou de 321–329 para 340–366 µs, cerca de 2% do frame. Os tacos, agora círculos, entram na procura da deteção contínua. O desenho ficou igual, dentro do ruído (300 a 360 µs nas duas versões). Com a base dos minijogos (ADR 0021), medido lado a lado a 2026-11-11 no mesmo PC: o tick ficou nos ~65 µs e a memória temporária passou de 664 para 680 bytes, com o resultado como campo novo do estado; o estado do hóquei passou de 58 para 59 bytes. Com a IA sem autogolos (ADR 0025), medido com `python -m tools.measure_own_goals` a 2026-11-13, antes e depois no mesmo portátil: em 2400 jogadas contra um jogador ao acaso, os autogolos com o disco parado atrás da linha de guarda passaram de 374 para 0, e com o disco a deslizar para a baliza de 409 para 3 (de 415 para 7 com sementes que a afinação não viu); um tick da IA a atacar passou de 1,7 para 2,3 µs ([docs/defesa/codigo/tools/measure_own_goals.md](docs/defesa/codigo/tools/measure_own_goals.md)). Com os casos que a #12 deixou de fora (#58), medido a 2026-11-30 noutro portátil, antes e depois no mesmo: com um remate que já passou o taco, os autogolos passaram de 157 para 14 em 2400 jogadas; em 200 000 ticks de partidas, a IA marca 159 golos sem autogolos; um tick a atacar passou de ~4,8 para ~6,8 µs, com a verificação da linha de tiro pela deteção contínua ([docs/defesa/codigo/party/minigames/hockey/ai.md](docs/defesa/codigo/party/minigames/hockey/ai.md#números)). Sem o ângulo dos tacos no estado (#14), medido a 2026-11-27, antes e depois no mesmo portátil: o estado do hóquei passou de 59 para 51 bytes, o datagrama IP de 88 para 80 bytes (de 5,3 para 4,8 kB/s a 60 estados por segundo, em contas), e a memória temporária de 680 para 664 bytes por tick; o tick ficou nos 81 a 82 µs, dentro do ruído ([docs/defesa/p08_rede.md](docs/defesa/p08_rede.md)). O pulso do marcador (#15), medido a 2026-11-28: o HUD prepara os tamanhos do número em 40 a 42 µs, uma vez por golo, e o desenho do HUD fica nos 2,1 a 2,7 µs por frame, com ou sem pulso ([docs/defesa/codigo/party/core/hud.md](docs/defesa/codigo/party/core/hud.md#números)). A interface como scene graph (#17, ADR 0035), medida com `python -m tools.measure_draw` a 2026-11-28, antes e depois no mesmo portátil: o menu principal passou de 70 para 90 µs, as opções do fim de 12,6 para 31,5 µs, o HUD de 2,0 para 2,7 µs (de 2,7 para 3,5 com «TU») e o HUD com o resultado de 25 para 86 µs, 0,5% do frame no pior caso. O texto passa a misturar-se com o fundo em cada frame; com este custo, não se otimiza ([docs/defesa/codigo/tools/measure_draw.md](docs/defesa/codigo/tools/measure_draw.md)). O voo em arco (#22, ADR 0036), medido a 2026-11-30, três corridas antes e três depois no mesmo PC: o tick do hóquei, que não voa, passou de 83,6–84,0 para 86,7–87,1 µs, das perguntas «está no ar?» a cada corpo e a cada par, e a memória temporária ficou nos 664 bytes ([docs/defesa/codigo/party/physics/world.md](docs/defesa/codigo/party/physics/world.md#números)). A Pinta a arena (#24, ADR 0039), medida a 2026-11-30 no mesmo PC, o mais rápido de 5 repetições em três corridas: um tick de uma partida IA contra IA custa 68 a 70 µs, a simulação sozinha, com os dois a disparar a cada 20 ticks, 41 a 42 µs, e o desenho 89 a 91 µs, porque o chão fica numa superfície guardada e só as casas que mudaram se pintam outra vez. São o «antes» da #25 ([docs/defesa/codigo/party/minigames/paint/simulation.md](docs/defesa/codigo/party/minigames/paint/simulation.md#números)). As gotas dos salpicos em ECS (#25, ADR 0040), medidas com `python -m tools.measure_drops` a 2026-11-30: a 10 000 gotas, os arrays custam 5,2 ms por tick, um `Sprite` por gota num `Group` 41 ms e um objeto Python simples por gota 2,8 ms; em memória, 49, 414 e 97 bytes por gota. Em CPython o ECS ganha aos sprites e em memória, mas perde em tempo para os objetos simples, porque cada leitura de um `array` cria um `float`. No jogo, com no máximo 18 gotas, o tick da Pinta passou de 69–73 para 94–96 µs (6–7 µs do estado maior) e o desenho de 88–92 para 108–113 µs, lado a lado com a versão da #24 ([docs/defesa/p09_engines.md](docs/defesa/p09_engines.md)). A broad phase com uma grelha uniforme (#26, ADR 0044), medida com `python -m tools.measure_broadphase` a 2026-11-30, no mesmo PC, contra o mundo que testava todos os pares: com bolas a andar numa arena de 800 × 600, o passo da física passou de 10,8 para 0,57 ms com 100 bolas e de 784 para 9,1 ms com 1000 (503 506 pares testados → 614); células de 64, as mais rápidas de 8 a 256. O hóquei, com 15 corpos, paga a grelha sem precisar dela: lado a lado, três corridas de cada, o tick passou de 157–165 para 261–266 µs (de 1,0% para 1,6% do frame, num PC mais carregado do que na medição anterior), com os mesmos estados, tick a tick, em 10 partidas, e a mesma memória temporária ([docs/defesa/codigo/tools/measure_broadphase.md](docs/defesa/codigo/tools/measure_broadphase.md)). O jogador da Pinta feito de componentes (#27, ADR 0041) deixou o tick dentro do ruído (92–93 µs antes, 93–95 µs depois). A tinta do chão como Flyweight (#28, ADR 0042), medida com `python -m tools.measure_floor`: com um objeto e um ladrilho por casa, a alternativa que o script mede ao lado, as 1200 casas gastariam 314 KiB de objetos e 1875 KiB de píxeis; com as 3 tintas e os 3 ladrilhos partilhados do jogo, gastam 1,3 KiB e 4,7 KiB. Desenhar o chão inteiro com salpicos leva 2,2 ms com o ladrilho partilhado, contra 5,3 ms a desenhar os salpicos em cada casa; o frame da Pinta ficou igual ([docs/defesa/p04_padroes.md](docs/defesa/p04_padroes.md)). Os tipos de disparo como protótipos (#29, ADR 0043): o estado da Pinta passou de 1460 para 1463 bytes (as gotas no ar baixaram de 18 para 16 para caberem os tipos e a marca), e o tick IA contra IA de 95–98 para 97–104 µs, lado a lado; o desenho ficou igual. A petanca (#33), medida a 2026-11-30 no mesmo PC com um script à parte, que não ficou no repositório: em 5 corridas de um jogo inteiro IA contra IA (6326 ticks), o tick médio ficou entre 22,6 e 24,5 µs; o desenho de um frame com as 6 bolas, fora do ecrã, entre 44,5 e 46 µs, com 55 µs na 1.ª corrida, a frio. Ao contrário das outras medições, estas ainda não se repetem com um comando de `tools/`. A arena da Pinta gerada por semente (#30, ADR 0046), medida a 2026-12-01: gerar uma arena custa cerca de 50 µs, uma vez por partida; o tick IA contra IA passou de 116–123 µs sem blocos para 167–176 µs com os 6 blocos da semente 5, lado a lado, cerca de 1% do frame, sobretudo da broad phase, que volta a pôr os blocos parados na sua grelha em cada passo; o estado passou de 1463 para 1467 bytes, com a semente ([docs/defesa/p10_ia.md](docs/defesa/p10_ia.md)). A IA da Pinta com A* (#31, ADR 0047), medida a 2026-12-01: um caminho custa 0,26 ms (mediana) e 3,5 ms no pior de 1000 caminhos ao calhas; numa partida IA contra IA calculam-se 48, e o tick médio subiu 4 a 6 µs. Contra um jogador parado, a IA acaba com 37% do chão (a anterior, 25%), porque vai buscar as marcas ([docs/defesa/p10_ia.md](docs/defesa/p10_ia.md)). A Pinta em rede (#32, ADR 0048), medida com `python -m tools.measure_paint_network` a 2026-12-01 numa partida IA contra IA: só com as casas que mudaram, cada datagrama tem 300 bytes em média (1468 com o estado inteiro), 18 kB/s em vez de 88, e o maior 1469 bytes, abaixo dos 1472 do MTU; com 10% a 50% dos datagramas perdidos, o chão do convidado ficou sempre certo ([docs/defesa/p08_rede.md](docs/defesa/p08_rede.md)). O GJK contra as pedras da petanca (#34, ADR 0049), medido com `python -m tools.measure_gjk` a 2026-12-01, em 20 000 pares ao calhas: a distância de um ponto a um polígono custa 4,9 µs pelo GJK contra 3,8 µs aresta a aresta, e saber se dois polígonos se tocam custa 9,5 µs pelo GJK contra 4,5 µs pelo SAT; dão a mesma resposta em todos. O GJK passou a ser o teste círculo-polígono de toda a física, e o tick do hóquei ficou igual (274,6 µs antes, 271,4 µs depois, lado a lado). As quatro pedras dobram o tick da petanca, de 42–45 para 86–91 µs num jogo IA contra IA (0,5% do frame), porque a grelha volta a pôr os corpos parados em cada passo ([docs/defesa/p06_fisica.md](docs/defesa/p06_fisica.md)). A petanca em rede (#39, ADR 0054): o estado vai por UDP em datagramas de 111 bytes, e o lançamento do convidado por TCP, em 10 bytes; nos dois PCs de mentira dos testes, a bola sai no anfitrião no frame a seguir ao convidado largar a tecla ([docs/defesa/p08_rede.md](docs/defesa/p08_rede.md)). O MINIMAX da petanca (#35, ADR 0050), medido com `python -m tools.measure_petanque_ai` a 2026-12-01, 10 partidas por confronto com os lados trocados: o fácil e o médio ganham 10–0 ao NPC simples, e o médio 10–0 ao fácil. Um lançamento simulado custa 3,4 ms; o fácil simula 10 por jogada e pensa 0,21 s, o médio 79 em média (110 no máximo) e pensa 1,73 s (2,57 s no máximo). Com a IA a pensar, o tick fica nos 5,4 ms no percentil 99. A primeira versão, que avaliava pelos pontos que a ronda daria se acabasse agora, perdeu 0–10 ao fácil, com ticks até 38 ms ([docs/defesa/p10_ia.md](docs/defesa/p10_ia.md)). O MCTS do difícil (#36, ADR 0051), medido com a mesma ferramenta e no mesmo dia, com o PC mais carregado (3,8 ms por lançamento simulado): taxa de vitórias de 100% contra o NPC simples (10–0), 0% contra o fácil (0–10) e 10% contra o médio (1–9). Simula 153 lançamentos por jogada (até 307) e pensa 3,2 s (até 6,7 s). Os rollouts ao calhas avaliam as mesas como se os jogadores falhassem muito, e as IAs quase não falham. A rede neuronal da petanca (#37, ADR 0052), treinada com `python -m tools.train_petanque_net` a 2026-12-01: em 500 lançamentos que nunca viu, a bola para a 1,61 unidades do ponto pedido em média (3,26 no percentil 90), contra 1,17 (2,49) com a fórmula; uma passagem custa 28,5 µs e o treino 146 s. Com a rede nos três níveis, o médio ganha 8–2 ao fácil (10–0 com a fórmula), o difícil perde 0–10 ao médio, e os três ganham 10–0 ao NPC simples.

Com estes valores, criar um estado imutável novo em cada tick (ADR 0008) não precisa de otimização. A explicação está em [docs/defesa/codigo/tools/measure_tick.md](docs/defesa/codigo/tools/measure_tick.md). O `advance` do convidado mediu-se a 2026-11-14 com `timeit`, com 3600 datagramas na fila; a explicação está em [docs/defesa/codigo/party/net/remote_state.md](docs/defesa/codigo/party/net/remote_state.md).

## Defesa e decisões

A explicação de cada tópico e de cada decisão está em [docs/defesa/](docs/defesa/) e em [docs/decisoes/](docs/decisoes/).
