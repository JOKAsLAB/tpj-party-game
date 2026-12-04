# Party game (TPJ)

Party game 2D em rede, em Python com pygame-ce, para a cadeira de Tópicos de Programação para Jogos do Mestrado em Desenvolvimento de Jogos Digitais da Universidade de Aveiro (2026/27). Tem três minijogos de arena vista de cima, hóquei no gelo, Pinta a arena e petanca, que se jogam contra outro PC na rede ou contra a IA.

Estado: em acabamento (M4). Os três minijogos jogam-se contra a IA e em rede. Faltam o ensaio em dois PCs (#23), a medição num ecrã de 60 Hz (ADR 0059) e a preparação da defesa (milestone Defesa). Os marcos estão no [docs/ROADMAP.md](docs/ROADMAP.md) e as tarefas nas issues.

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
python -m tools.measure_minigames            # tick e desenho da Pinta e da petanca, em partidas inteiras IA contra IA
python -m tools.measure_draw                 # tempo de desenhar os menus, o fim e o HUD
python -m tools.measure_own_goals            # autogolos, golos e custo da IA do hóquei (--rev <commit> para outra versão)
python -m tools.measure_drops                # gotas da Pinta: ECS contra sprites e objetos; o tick e o frame da Pinta na arena aberta, sem HUD
python -m tools.measure_floor                # chão da Pinta: memória e desenho com e sem Flyweight
python -m tools.measure_paint_network        # Pinta em rede: tamanho dos datagramas com e sem diferenças, e perdas
python -m tools.measure_broadphase           # passo da física com muitos corpos: todos os pares contra a grelha
python -m tools.measure_gjk                  # GJK contra o SAT e o teste antigo: tempo e concordância
python -m tools.measure_sounds               # sons: o tempo de os fazer no arranque e a memória que ocupam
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

No menu principal há três códigos secretos, `coral`, `cobre` e `ciano`, que se escrevem letra a letra. Cada um troca as cores dos jogadores e da tinta da Pinta, só neste PC e até se fechar o jogo, e o menu diz qual entrou. Um NDFA reconhece-os enquanto se escrevem ([ADR 0061](docs/decisoes/adr_0061_codigos_do_menu.md); [P5, NDFA](docs/defesa/p05_fsm.md#os-códigos-do-menu-um-ndfa-simulado-com-um-conjunto-de-estados-pp1113)).

As teclas do jogo estão num mapa (`KeyBindings`, em `party/core/keyboard.py`) e trocam-se sem mexer no resto do código. Ao perder o foco da janela, o jogo abre a pausa e larga todas as teclas, e a partida só continua quando o jogador o escolher. Em rede, perder o foco abre o menu por cima e larga as teclas na mesma, mas a partida não para, porque o relógio do outro PC também não para (ADR 0032).

## Arquitetura

Um tick passa por quatro partes:

1. **Controladores.** O teclado, a IA e, no M2, a rede dão os mesmos comandos, e o minijogo não sabe de onde vêm (padrão Command, [ADR 0010](docs/decisoes/adr_0010_controladores.md)).
2. **Game loop.** Corre em passo fixo, com um acumulador: em cada tick recolhe os comandos e avança o minijogo um passo, seja qual for o ritmo do desenho ([ADR 0009](docs/decisoes/adr_0009_game_loop.md)).
3. **Minijogo.** Uma simulação pura, com as regras e a física, que no fim de cada tick publica um `State` imutável ([ADR 0008](docs/decisoes/adr_0008_simulacao_e_estado.md)). Os três minijogos herdam do `Minigame`, que lhes dá a física, os eventos e o marcador como operações e acaba a partida quando alguém chega aos pontos da vitória (Subclass Sandbox, [ADR 0021](docs/decisoes/adr_0021_base_dos_minijogos.md)).
4. **Quem lê o estado.** O desenho, a IA e, no M2, a rede só leem o `State`, nunca o alteram. O desenho interpola entre os dois últimos estados, para o movimento ser suave a qualquer número de FPS.

À volta do tick está o fluxo do jogo, do menu à partida, à pausa e ao fim. É um DFA: uma tabela (estado, evento) → estado decide o ecrã seguinte, e um objeto por ecrã decide o que esse ecrã faz (padrão State, [ADR 0024](docs/decisoes/adr_0024_fluxo_do_jogo.md)).

O golo e o fim da partida são eventos de jogo. Em cada frame, o ecrã da partida compara o estado novo com o anterior e mete os factos na fila de eventos do pygame; no início do frame seguinte, o loop entrega-os a quem se inscreveu: o HUD faz pulsar o marcador, o fluxo passa ao ecrã de fim, e o som de cada um é pedido ao serviço de áudio. Quem publica não conhece quem ouve (padrão Observer, [ADR 0033](docs/decisoes/adr_0033_eventos_de_jogo.md)).

O áudio pede-se a um Service Locator (`party/core/services.py`), que começa com um serviço nulo, mudo: os testes correm sem placa de som. Ao arrancar, o jogo dá-lhe o som verdadeiro, o `MixerAudio`, sem mexer em quem pede os sons; num PC sem placa de som, fica o nulo, e o jogo corre mudo em vez de parar. Os sons não vêm de ficheiros: um sintetizador nosso, do tipo sfxr, faz as amostras no arranque a partir dos números de cada som no `party/core/sounds.json` (onda, tom, envelope e volume; Type Object), e o mixer do pygame toca-as. Os menus tocam num canal só deles, mais baixo do que o jogo ([ADR 0055](docs/decisoes/adr_0055_som_sintetizado.md)). As imagens pedem-se ao mesmo locator, também com um serviço nulo de partida: sem imagens, o jogo desenha-se só a partir das formas da física, como antes. O jogo dá-lhe as imagens verdadeiras depois de abrir a janela, porque o `convert` precisa do formato de píxeis dela. São quatro PNG feitos por um script nosso (`tools/make_images.py`): o fundo dos menus, um avatar por jogador ao lado do seu número no HUD e a folha da faísca que acende em cada toque do hóquei, um `Sprite` animado pelo tempo do jogo ([ADR 0060](docs/decisoes/adr_0060_imagens_geradas.md)). Não há Singletons. O locator é o único ponto global, só para o áudio e as imagens; a sala de rede chega pelo construtor ([ADR 0034](docs/decisoes/adr_0034_audio_por_service_locator.md), [ADR 0028](docs/decisoes/adr_0028_salas_por_multicast.md)).

Os sons do hóquei leem os estados de cada frame, como o desenho: cada toque soa no primeiro tick do contacto, e o serviço quando o disco passa a esperar, o que também se ouve no convidado que perdeu esse estado. Enquanto o disco espera, um anel na cor de quem serve afasta-se dele, para o serviço não depender só do som. A IA soa em algumas transições, com o som numa tabela por (modo, evento), uma máquina de Mealy ([ADR 0056](docs/decisoes/adr_0056_sons_do_hoquei.md)).

Os sons da Pinta também leem os estados. O disparo, a mancha e as gotas soam em cada estado que traz o seu bit, porque na Pinta cada bit é um facto de um só tick. O pick-up que aparece, é apanhado e acaba, e a carga cheia, leem-se do que o estado mostra, para o convidado os ouvir mesmo que perca o estado da mudança. A carga cheia também se vê: um ponto claro enche o meio do anel do alvo ([ADR 0057](docs/decisoes/adr_0057_sons_da_pinta.md)).

Os sons da petanca juntam as duas maneiras. Lançar, cair, sair e desfazer são factos de um tick e soam em cada estado que os traz. Os choques (bola contra bola, contra o bolim, contra uma pedra) vêm dos contactos que a física resolveu, a partir de 20 u/s, e soam na subida do bit, porque num monte de bolas o choque passa de uma para outra durante vários ticks. A carga cheia, a ronda sem pontos e a ronda nova leem-se da carga e da fase. A pedra, a ronda nova e a carga cheia usam os sons do hóquei e da Pinta, porque dizem o mesmo facto. Tudo o que tem som também se vê: a carga cheia num ponto claro com aro escuro, a ronda sem pontos nas palavras «SEM PONTOS» ([ADR 0058](docs/decisoes/adr_0058_sons_da_petanca.md)).

Os menus, os painéis e o HUD são árvores de nós (scene graph, P9). Cada nó guarda a posição em relação ao pai, e o desenho desce da raiz, cada nó antes dos filhos. Mexer num painel leva as linhas com ele, e o marcador da escolha é filho da linha escolhida ([ADR 0035](docs/decisoes/adr_0035_ui_como_scene_graph.md)).

A IA da petanca é um agente que resolve problemas (P10 p.9, [ADR 0050](docs/decisoes/adr_0050_minimax_da_petanca.md)). O **estado** é a mesa parada: o bolim, as bolas, quem lança e com que mira, as bolas que faltam e quem começou a ronda. Os **operadores** são dez lançamentos: nove para parar à volta do bolim e um tiro à bola do adversário mais perto dele. O **sucessor** é a mesa depois do lançamento, numa cópia da petanca com a física, as pedras e as regras verdadeiras. O **custo** são os lançamentos simulados: 10 por jogada no fácil, 79 em média no médio. O fácil escolhe o lançamento que deixa a melhor mesa; o médio faz MINIMAX com a resposta do adversário. Uma mesa vale o resultado da ronda se todas as bolas que faltam forem bem lançadas. O difícil faz MCTS com os mesmos operadores e o mesmo sucessor: 60 vezes por jogada, desce a árvore pelo UCB1, experimenta um lançamento novo, joga a ronda até ao fim com lançamentos ao acaso perto do bolim e soma o resultado de volta ([ADR 0051](docs/decisoes/adr_0051_mcts_da_petanca.md)). A procura é um gerador, e a IA dá-lhe um passo por tick, para o jogo não parar enquanto ela pensa. A procura escolhe onde pôr a bola, e uma rede neuronal escrita à mão (2 → 12 → 12 → 2, treinada com 3000 lançamentos simulados) diz com que mira e força ([ADR 0052](docs/decisoes/adr_0052_rede_neuronal_da_petanca.md)).

O pygame só entra na janela, no input, nos eventos, no desenho e no som (`party/__main__.py`, `party/app.py`, `party/screens.py`, `party/core/keyboard.py`, `party/core/events.py`, `party/core/hud.py`, `party/core/images.py`, `party/core/mixer_audio.py`, a árvore da interface em `party/ui/`, os `renderer.py` de cada minijogo e o `debug.py` do hóquei). As regras, a física, o game loop, a tabela do fluxo e o sintetizador testam-se sem ele. A explicação de cada parte, ficheiro a ficheiro, está em [docs/defesa/](docs/defesa/README.md).

### Pacotes, dependências e subsistemas

Cada seta diz que um pacote importa o outro: é o diagrama de relações da P3 p.8, onde uma seta liga um módulo a outro que o pode afetar. As setas só descem, e não há ciclos (verificado a 2026-12-03, com o módulo `ast` sobre todos os `import` de `party/`).

```mermaid
flowchart TD
    main["__main__.py: linha de comandos, smoke test"] --> app
    main --> core
    app["app.py: janela, montagem, ciclo"] --> screens["screens.py: um ecrã por estado do fluxo"]
    app --> hockey["minigames/hockey"]
    app --> paint["minigames/paint"]
    app --> petanque["minigames/petanque"]
    app --> net
    app --> core
    screens --> net
    screens --> ui
    screens --> core
    hockey --> core
    hockey --> physics
    paint --> core
    paint --> physics
    paint -- "codec.py" --> net
    petanque --> core
    petanque --> physics
    net["net: salas, lobby TCP, estados em UDP"] --> core
    core["core: game loop, comandos, estado, fluxo, eventos, serviços, HUD"] -- "minigame.py" --> physics["physics: corpos, mundo, colisões"]
    core -- "hud.py" --> ui["ui: árvore de nós"]
```

- A `physics` e a `ui` não importam nada do jogo: a física serve os três minijogos, e a árvore de nós serve os menus e o HUD. A `net` só importa o `core`, os comandos e os estados que leva.
- Os minijogos não se importam uns aos outros. Cada um importa o `core` (a base `Minigame`, os comandos, o estado) e a física. A exceção é o `codec.py` da Pinta, que põe o estado dela no formato da rede.
- O `core` importa a física num só ficheiro, o `minigame.py`, a base que a dá aos minijogos (Subclass Sandbox, P4 pp.28–29), e a `ui` noutro, o `hud.py`.
- A `app.py` é a única que conhece tudo: cria os objetos e entrega-os a quem precisa (injeção de dependências). Tem coesão temporal (P3 p.7): junta o que se faz ao arrancar e ao fechar.
- A herança (P3) está nas bases e nas interfaces: `Minigame`, `Screen`, `Audio`, `Images`. A cadeia mais funda é a dos ecrãs das salas: `Screen` → `PanelScreen` → `RoomScreen` → `HostRoomScreen`. Os controladores não herdam de nada: o `Controller` é um `Protocol`, e serve qualquer classe que tenha o método certo.

Os subsistemas de uma engine (P9 pp.9–16), no nosso código, com a coesão e o acoplamento de cada um (P3 pp.7 e 9):

| Subsistema (P9) | Onde está | Coesão | Acoplamento |
|---|---|---|---|
| Rendering (p.10) | o `renderer.py` de cada minijogo, o `hud.py`, o `core/images.py` | funcional: cada renderer desenha o estado de um minijogo e mais nada | stamp: recebe o `State` inteiro e usa uma parte. É o preço de um contrato só para o desenho, a IA, o som e a rede (ADR 0008) |
| Física (p.11) | `party/physics/` | informacional: o `World` guarda os corpos e as operações sobre eles | data: o minijogo dá-lhe corpos e recebe contactos |
| Som (p.12) | `core/synth.py` e `sounds.json`, `core/mixer_audio.py`, o `sounds.py` de cada minijogo | funcional: cada `sounds.py` só decide que sons um estado faz | common: o áudio pede-se ao Service Locator, um objeto global partilhado (ADR 0034) |
| Scripting (p.13) | os power-ups do hóquei: programas em `powerups.json`, corridos pela máquina de pilha do `hockey/bytecode.py` (Bytecode, P4 p.27) | funcional: a máquina só corre instruções | data: mexe só no que o minijogo lhe passa. É uma linguagem de baixo nível, e não de alto nível como a do slide |
| IA (p.14) | o `ai.py` de cada minijogo; na petanca, a procura, o MCTS e a rede neuronal (`search.py`, `net.py`) | funcional: cada IA escolhe os comandos de um lugar | data: lê o `State` e dá comandos, como o teclado (Command, P4 pp.3–7) |
| Rede (p.15) | `party/net/` (multicast, TCP, UDP) e o `codec.py` da Pinta | informacional: cada módulo guarda uma ligação e o que se faz com ela | message: os dois PCs só falam por mensagens; o jogo não sabe se os comandos vêm da rede |
| Scene graph (p.16) | `party/ui/`: os menus, os painéis e o HUD | informacional: cada nó guarda a posição e desenha-se a si e aos filhos | data: o pai só passa a posição aos filhos (ADR 0035) |

As três formas de organizar uma engine da P9 (p.4) aparecem aqui misturadas, como o slide admite. Actor feito de componentes: o jogador da Pinta (ADR 0041). Singleton: nenhum; o Service Locator é o único ponto global, só para o áudio e as imagens, com o custo da P9 p.5 (uma dependência escondida, testes que o repõem). Middleware a que se subscreve (p.6): os eventos de jogo, onde o HUD, o fluxo e o som se inscrevem (ADR 0033).

Os pontos fracos, que ficaram de propósito: o acoplamento common do locator, aceite para não passar o áudio e as imagens por objetos que não os usam; e o stamp dos renderers e da IA, que recebem o estado inteiro de um minijogo.

## Porquê PyGame e SDL

O jogo usa o pygame-ce 2.5.8, uma biblioteca de Python sobre o SDL 2.32, e não um engine. O SDL é uma biblioteca de base (P11 p.10 e p.14): dá a janela com vsync, a fila de eventos do teclado, o desenho 2D e o som. O resto do motor é nosso: o game loop, a física, a máquina de estados do fluxo, a rede, a IA, a árvore da interface e o sintetizador. Um engine como o Godot ou o Unity trazia feita a maior parte disto, e a matéria da cadeira é precisamente fazê-lo.

O pygame-ce e o pygame têm a mesma origem e a mesma API, e o código importa os dois com `import pygame`. O pygame-ce está no projeto desde o primeiro commit, a 30 set; a 3 dez verificámos que é também o único dos dois com versão compilada para Python 3.14 no Windows. O SDL corre em Windows, macOS e Linux; jogámos e medimos no Windows 11 do PC 1, e o sistema do PC 2 ainda não ficou registado. A explicação, com os slides, está em [docs/defesa/p11_bibliotecas.md](docs/defesa/p11_bibliotecas.md).

## Hardware

O jogo foi feito e medido em mais de um PC. O das medições de hoje, o PC 1, é um portátil com Windows 11, um Intel Core Ultra 9 285H, 64 GB e um ecrã de 240 Hz. Os limites que pesaram no desenho (P2 pp.5–9) são o tempo e a rede, não a memória:

- **O tempo de um frame:** 16,67 ms a 60 Hz e 4,17 ms a 240 Hz. O game loop corre em passo fixo, separado do desenho (ADR 0009). A IA da petanca, que precisa de segundos, pensa aos bocados, um passo por tick (ADR 0050). A 240 Hz com vsync, um passo do difícil leva 2,2 ms de mediana e cabe num frame: com o PC sem outro trabalho, nenhum frame que pensou perdeu um refresh (#114).
- **O tamanho de um datagrama:** numa rede Ethernet, um datagrama UDP passa sem ser partido com até 1472 bytes de dados, o MTU menos os cabeçalhos IPv4 e UDP. O IP aceita datagramas maiores, até 65 535 bytes, mas parte-os em fragmentos (P8 p.7). A Pinta manda só as casas do chão que mudaram (ADR 0048).
- **A placa de som:** pode ser mono, estéreo ou não existir. Sem ela, o jogo corre mudo (ADR 0055).
- **A memória** não aperta, com 64 GB. O Flyweight e o ECS entram por serem matéria, e as medições abaixo mostram o que poupam.

A explicação, com os slides, está em [docs/defesa/p02_hardware.md](docs/defesa/p02_hardware.md).

## Medições

O orçamento de um frame a 60 FPS é de 16,67 ms. Cada linha compara o antes e o depois no mesmo PC e na mesma altura; linhas de PCs ou dias diferentes não se comparam entre si.

### O jogo hoje

Medido a 2026-12-03 no PC 1, com o código da `main` em `1107ff0`, três corridas de cada ferramenta: `python -m tools.measure_tick` (o hóquei, com o teclado e a IA, 5 × 10 000 ticks) e `python -m tools.measure_minigames` (a Pinta na arena da semente 5, IA contra IA, e a petanca com dois NPC simples, em partidas inteiras). O tick é o mais rápido de 5; o desenho é de um frame fora do ecrã, com o HUD.

| Medida | Hóquei | Pinta | Petanca |
|---|---|---|---|
| Um tick (game loop, controladores, simulação, física e estado) | 139,6 a 143,2 µs | 93,1 a 96,0 µs | 46,5 a 48,5 µs |
| Parte do frame a 60 FPS | 0,84 a 0,86% | 0,56 a 0,58% | 0,28 a 0,29% |
| Desenho de um frame | 72,7 a 87,7 µs | 143,9 a 159,1 µs | 77,2 a 82,3 µs |
| Desenho, percentil 99 | — | 293,7 a 392,3 µs | 171,7 a 185,8 µs |
| Memória temporária por tick | 712 bytes | — | — |
| Memória retida depois de 10 000 ticks | 15,2 KiB | — | — |

O traço quer dizer que a ferramenta não mede esse valor. A memória retida não cresce com o número de ticks: no mesmo dia, o `_memory` do `measure_tick` com 10 000, 20 000 e 40 000 ticks, duas corridas de cada, deu 15,6 KiB em todas (a tabela tem os 15,2 KiB da corrida da ferramenta inteira). É memória que o jogo guarda uma vez, e não uma fuga. A 1 nov era de 0,5 KiB, com o hóquei de então, muito mais simples (4,4 µs por tick); de onde vem a diferença está por ver.

### Por tarefa

Uma linha por tarefa que mediu alguma coisa, agrupadas por tema; dentro de cada tema, da mais antiga para a mais recente. O nome da tarefa liga ao método e ao pormenor, quando há documento; senão, estão no ADR. Nem todas as linhas dizem em que PC se mediu; em cada uma, o antes e o depois são do mesmo PC.

#### O motor e a física

| Tarefa | O que se mediu | Antes → depois, ou resultado | Data |
|---|---|---|---|
| [O motor e o hóquei](docs/defesa/codigo/tools/measure_tick.md) (M1, ADR 0008) | Tick do hóquei com o teclado e a IA; memória; desenho fora do ecrã (`measure_tick`) | Tick 4,4 µs (0,03% do frame), 4,0 µs antes dos controladores; 648 bytes temporários por tick; 0,5 KiB retidos depois de 10 000 ticks, sem fuga; desenho 50 a 52,5 µs. Um estado imutável novo em cada tick não precisa de otimização | 2026-11-01 |
| Atrito e choques entre círculos (ADR 0012) | Tick do hóquei, noutro portátil | 8,9 → 9,7 µs; memória temporária nos 648 bytes | 2026-11-02 |
| Narrow phase, SAT e as quatro paredes (ADR 0013) | Tick do hóquei | → 71–72 µs (0,43% do frame), com a mesma memória | — |
| Peça em L (ADR 0014) | Tick, lado a lado, noutra altura | 73,8 → 83,7 µs (0,50% do frame) | — |
| Deteção contínua (ADR 0015) | Tick, lado a lado | 87 → 92 µs com o disco quase parado; 97 → 110 µs (0,66% do frame) com ele a voar | — |
| Obstáculos lidos de JSON e duas barras (ADR 0017) | Tick (`measure_tick`) | ~91 → ~111 µs | — |
| Power-ups (ADR 0018) | Tick; estado do hóquei | → ~117 µs (0,70% do frame); estado 49 → 58 bytes | — |
| Tacos redondos (ADR 0020) | Tick e desenho, lado a lado, num PC mais lento, o mais rápido de 5 × 10 000 ticks, três medições alternadas | Tick 321–329 → 340–366 µs, cerca de 2% do frame, porque os tacos, agora círculos, entram na deteção contínua; desenho igual, dentro do ruído (300 a 360 µs) | 2026-11-09 |
| Base dos minijogos (ADR 0021) | Tick, memória e estado, lado a lado | Tick nos ~65 µs; memória temporária 664 → 680 bytes e estado 58 → 59 bytes, com o resultado como campo novo | 2026-11-11 |
| [Voo em arco](docs/defesa/codigo/party/physics/world.md#números) (#22, ADR 0036) | Tick do hóquei, que não voa, três corridas antes e três depois | 83,6–84,0 → 86,7–87,1 µs, das perguntas «está no ar?» a cada corpo e a cada par; memória temporária nos 664 bytes | 2026-11-30 |
| [Broad phase com grelha](docs/defesa/codigo/tools/measure_broadphase.md) (#26, ADR 0044) | Passo da física com bolas a andar numa arena de 800 × 600, contra o mundo que testava todos os pares (`measure_broadphase`); o hóquei, lado a lado, três corridas de cada | 100 bolas 10,8 → 0,57 ms; 1000 bolas 784 → 9,1 ms (503 506 → 614 pares testados); células de 64, as mais rápidas de 8 a 256. O hóquei, com 15 corpos, paga a grelha sem precisar dela: 157–165 → 261–266 µs (1,0% → 1,6% do frame, num PC mais carregado do que na medição anterior), com os mesmos estados, tick a tick, em 10 partidas, e a mesma memória temporária | 2026-11-30 |
| [GJK e pedras](docs/defesa/p06_fisica.md) (#34, ADR 0049) | 20 000 pares ao calhas (`measure_gjk`); os ticks, lado a lado | Ponto-polígono: 3,8 µs aresta a aresta, 4,9 µs pelo GJK; polígono-polígono: 4,5 µs pelo SAT, 9,5 µs pelo GJK; a mesma resposta em todos. O GJK passou a ser o teste círculo-polígono de toda a física, e o tick do hóquei ficou igual (274,6 → 271,4 µs). As quatro pedras dobram o tick da petanca, 42–45 → 86–91 µs (0,5% do frame), porque a grelha volta a pôr os corpos parados em cada passo | 2026-12-01 |

#### A IA

| Tarefa | O que se mediu | Antes → depois, ou resultado | Data |
|---|---|---|---|
| [IA com FSM](docs/defesa/p10_ia.md) (ADR 0019) | Custo; remates contra um jogador ao acaso | ~5–9 µs por tick e 3,7 a 4,8 ms por previsão, uma vez por remate; o disco bate atrás do jogador 193 vezes e atrás da IA 8 (com a IA antiga, 22 e 9) | — |
| [IA sem autogolos](docs/defesa/codigo/tools/measure_own_goals.md) (ADR 0025) | Autogolos em 2400 jogadas contra um jogador ao acaso; tick da IA (`measure_own_goals`) | Com o disco parado atrás da linha de guarda, 374 → 0; com ele a deslizar para a baliza, 409 → 3 (415 → 7 com sementes que a afinação não viu); tick a atacar 1,7 → 2,3 µs | 2026-11-13 |
| [Os casos que a #12 deixou de fora](docs/defesa/codigo/party/minigames/hockey/ai.md#números) (#58) | A mesma ferramenta, noutro portátil; 20 partidas de 10 000 ticks | Com um remate que já passou o taco, 157 → 14 autogolos em 2400 jogadas; nas partidas, a IA marca 159 golos sem autogolos; tick a atacar ~4,8 → ~6,8 µs, com a linha de tiro verificada pela deteção contínua | 2026-11-30 |
| [IA da Pinta com A*](docs/defesa/p10_ia.md) (#31, ADR 0047) | Um caminho; a partida; o chão contra um jogador parado | 0,26 ms (mediana), 3,5 ms no pior de 1000 caminhos ao calhas; 48 por partida, e o tick médio sobe 4 a 6 µs; a IA acaba com 37% do chão (a anterior, 25%), porque vai buscar as marcas | 2026-12-01 |
| [MINIMAX da petanca](docs/defesa/p10_ia.md) (#35, ADR 0050) | 10 partidas por confronto, lados trocados (`measure_petanque_ai`) | Com a fórmula, antes da rede: o fácil e o médio 10–0 ao NPC simples, o médio 10–0 ao fácil (com a rede, na última linha, 8–2). Lançamento simulado 3,4 ms; o fácil simula 10 por jogada e pensa 0,21 s, o médio 79 (110 no máximo) e 1,73 s (2,57 s); tick 5,4 ms no percentil 99. A 1.ª versão, que avaliava pelos pontos que a ronda daria se acabasse ali, perdeu 0–10 ao fácil, com ticks até 38 ms | 2026-12-01 |
| [MCTS do difícil](docs/defesa/p10_ia.md) (#36, ADR 0051) | A mesma, com o PC mais carregado (3,8 ms por lançamento simulado) | Com a fórmula, antes da rede: 10–0 ao NPC simples, 0–10 ao fácil, 1–9 ao médio (com a rede, 0–10); 153 lançamentos por jogada (até 307), 3,2 s (até 6,7 s). Os rollouts ao calhas avaliam como se os jogadores falhassem muito, e as IAs quase não falham | 2026-12-01 |
| [Rede neuronal da petanca](docs/defesa/p10_ia.md) (#37, ADR 0052) | 500 lançamentos que nunca viu (`train_petanque_net`); confrontos | A 1,61 unidades do ponto em média (3,26 no percentil 90), contra 1,17 (2,49) com a fórmula; uma passagem 28,5 µs, o treino 146 s. Com a rede, o médio 8–2 ao fácil (10–0 com a fórmula), o difícil 0–10 ao médio, os três 10–0 ao NPC simples | 2026-12-01 |

#### A rede

| Tarefa | O que se mediu | Antes → depois, ou resultado | Data |
|---|---|---|---|
| [O convidado lê o estado](docs/defesa/codigo/party/net/remote_state.md) | O primeiro `advance` com 3600 datagramas na fila (`timeit`) | 0,2 ms; 11,4 ms se lesse a fila toda | 2026-11-14 |
| [Sem o ângulo dos tacos no estado](docs/defesa/p08_rede.md) (#14) | Estado, datagrama, memória e tick | Estado 59 → 51 bytes; datagrama IP 88 → 80 bytes (5,3 → 4,8 kB/s a 60 estados por segundo, em contas); memória temporária 680 → 664 bytes; tick nos 81 a 82 µs, dentro do ruído | 2026-11-27 |
| [Pinta em rede](docs/defesa/p08_rede.md) (#32, ADR 0048) | Datagramas numa partida IA contra IA (`measure_paint_network`) | 1468 → 300 bytes em média, 88 → 18 kB/s, o maior com 1469, abaixo dos 1472 que passam na Ethernet sem fragmentar; com 10% a 50% perdidos, o chão do convidado ficou sempre certo | 2026-12-01 |
| [Petanca em rede](docs/defesa/p08_rede.md) (#39, ADR 0054) | Mensagens; atraso nos dois PCs de mentira dos testes | Estado por UDP em 111 bytes; lançamento do convidado por TCP em 10 bytes; a bola sai no anfitrião no frame a seguir ao convidado largar a tecla | — |

#### A interface

| Tarefa | O que se mediu | Antes → depois, ou resultado | Data |
|---|---|---|---|
| [Pulso do marcador](docs/defesa/codigo/party/core/hud.md#números) (#15) | O HUD | Preparar os tamanhos do número: 40 a 42 µs, uma vez por golo; desenhar o HUD: 2,1 a 2,7 µs por frame, com ou sem pulso | 2026-11-28 |
| [Interface como scene graph](docs/defesa/codigo/tools/measure_draw.md) (#17, ADR 0035) | Desenho dos menus, do fim e do HUD (`measure_draw`) | Menu principal 70 → 90 µs; opções do fim 12,6 → 31,5 µs; HUD 2,0 → 2,7 µs (2,7 → 3,5 com «TU»); HUD com o resultado 25 → 86 µs, 0,5% do frame no pior caso. O texto passa a misturar-se com o fundo em cada frame; com este custo, não se otimiza | 2026-11-28 |
| [Imagens geradas](docs/defesa/codigo/tools/measure_draw.md#as-imagens-49) (#49, ADR 0060) | Desenho dos menus, do HUD e do hóquei logo a seguir a um toque, sem e com imagens na mesma corrida, numa janela escondida, três corridas, no PC 1 (`measure_draw`) | Menu principal 93,2–95,0 → 110,8–117,5 µs (0,70% de um frame a 60 Hz, 2,8% a 240 Hz); HUD 2,8–2,9 → 5,3–5,8 µs (3,7–3,8 → 6,1–6,5 com «TU»); HUD com o resultado 90,3–91,3 → 92,0–95,6 µs; hóquei com a faísca de 80 px 66,6–69,2 → 74,6–79,1 µs. Abaixo de 1% do frame a 60 Hz e de 3% a 240 Hz: não se otimiza | 2026-12-03 |

#### A Pinta

| Tarefa | O que se mediu | Antes → depois, ou resultado | Data |
|---|---|---|---|
| [Pinta a arena](docs/defesa/codigo/party/minigames/paint/simulation.md#números) (#24, ADR 0039) | Tick e desenho, IA contra IA, o mais rápido de 5 em três corridas | Tick 68 a 70 µs; a simulação sozinha, com os dois a disparar a cada 20 ticks, 41 a 42 µs; desenho 89 a 91 µs, porque o chão fica numa superfície guardada e só as casas que mudaram se pintam outra vez. É o «antes» da #25 | 2026-11-30 |
| [Gotas em ECS](docs/defesa/p09_engines.md) (#25, ADR 0040) | 10 000 gotas: arrays, `Sprite` + `Group` e objetos simples (`measure_drops`); o jogo, lado a lado com a #24 | 5,2, 41 e 2,8 ms por tick; 49, 414 e 97 bytes por gota. Em CPython, o ECS ganha aos sprites e em memória, mas perde em tempo para os objetos simples, porque cada leitura de um `array` cria um `float`. No jogo, até 18 gotas: tick 69–73 → 94–96 µs (6–7 µs do estado maior), desenho 88–92 → 108–113 µs | 2026-11-30 |
| Jogador com componentes (#27, ADR 0041) | Tick da Pinta | 92–93 → 93–95 µs, dentro do ruído | — |
| [Tinta como Flyweight](docs/defesa/p04_padroes.md) (#28, ADR 0042) | Memória e desenho das 1200 casas, ao lado de um objeto e um ladrilho por casa, a alternativa que o script também mede (`measure_floor`) | 1,3 KiB de objetos e 4,7 KiB de píxeis, contra 314 KiB e 1875 KiB; desenhar o chão com salpicos 2,2 ms, contra 5,3 ms a desenhar os salpicos em cada casa; o frame da Pinta igual | — |
| Disparos como protótipos (#29, ADR 0043) | Estado e tick, lado a lado | Estado 1460 → 1463 bytes (as gotas no ar baixaram de 18 para 16, para caberem os tipos e a marca); tick 95–98 → 97–104 µs; desenho igual | — |
| [Arena por semente](docs/defesa/p10_ia.md) (#30, ADR 0046) | Gerar a arena; tick com e sem blocos, lado a lado; estado | Gerar: cerca de 50 µs, uma vez por partida. Tick 116–123 → 167–176 µs com os 6 blocos da semente 5, cerca de 1% do frame, sobretudo da broad phase, que volta a pôr os blocos parados na sua grelha em cada passo; estado 1463 → 1467 bytes, com a semente | 2026-12-01 |

#### A petanca e as partidas inteiras

| Tarefa | O que se mediu | Antes → depois, ou resultado | Data |
|---|---|---|---|
| Petanca (#33) | Tick e desenho em 5 jogos IA contra IA (6326 ticks), com um script que não ficou no repositório | Tick 22,6 a 24,5 µs; desenho com as 6 bolas 44,5 a 46 µs (55 µs na 1.ª corrida, a frio) | 2026-11-30 |
| [Medir partidas inteiras](docs/defesa/codigo/tools/measure_minigames.md) (#90) | Pinta (semente 5, IA contra IA) e petanca (dois NPC simples, 6315 ticks), três corridas (`measure_minigames`): o tick é a média de uma partida, a mais rápida de 5; o desenho, com o HUD e fora do ecrã, a média mais baixa de 3 | Pinta: 87,8 a 89,0 µs por tick (0,53% do frame), 122 a 127 µs por frame (295 a 328 µs no percentil 99). Petanca: 44,9 a 46,2 µs (0,27%), 71,3 a 71,8 µs (154 a 165 µs) | 2026-12-02 |

#### O som

| Tarefa | O que se mediu | Antes → depois, ou resultado | Data |
|---|---|---|---|
| [Sons do menu](docs/defesa/multimedia.md#números) (#41, ADR 0055) | Fazer os sons no arranque, sem placa de som (driver `dummy`; `measure_sounds`) | 15 sons (5 em 3 tons, 4,08 s de som) em cerca de 20 ms; o `MixerAudio` inteiro 21 ms em mono e 30 ms em estéreo, onde cada amostra se copia para os dois lados; 176 e 352 KiB | 2026-12-02 |
| [Sons do hóquei](docs/defesa/codigo/tools/measure_sounds.md) (#42, ADR 0056) | Arranque com 11 sons; ler os estados; o anel do serviço | 37 a 41 ms e 295 KiB em mono, 53 a 63 ms e 590 KiB em estéreo; 1,4 µs por frame; o frame do hóquei 62,0 → 64,1 µs com o anel | 2026-12-02 |
| [Sons da Pinta](docs/defesa/codigo/tools/measure_sounds.md) (#43, ADR 0057) | Arranque de 11 para 17 sons, lado a lado no mesmo processo; ler os estados; o ponto da carga cheia | 37,8 → 53,5 ms em mono, 52,7 → 74,0 ms em estéreo, ainda abaixo dos 100 ms a partir dos quais se otimizava; 1,2 µs por frame; o ponto dentro do ruído (42,5 a 44,8 → 43,7 a 45,1 µs) | 2026-12-02 |
| [Sons da petanca](docs/defesa/codigo/tools/measure_sounds.md) (#44, ADR 0058) | Arranque com 24 sons em 3 tons | 74,3 ms e 544 KiB em mono, 105,3 ms e 1087 KiB em estéreo, que passa os 100 ms; ~31 ms desses 105 são a cópia para estéreo, em Python. São seis frames, uma vez, antes de a janela abrir, e não se otimizou | 2026-12-03 |
| [Som do código do menu](docs/defesa/codigo/tools/measure_sounds.md) (#40, ADR 0061) | Arranque de 24 para 25 sons, a `main` e o ramo no mesmo PC, mais lento do que o de cima | 12,62 → 13,69 s de som; 544 → 589 KiB em mono, 1087 → 1179 KiB em estéreo; o tempo variou mais entre corridas do que o som custa (`MixerAudio` em mono 164,6 → 171,9 ms) | 2026-12-03 |

#### A janela e o teclado

| Tarefa | O que se mediu | Antes → depois, ou resultado | Data |
|---|---|---|---|
| [Vsync](docs/defesa/codigo/tools/measure_vsync.md) (#47, ADR 0059) | Ritmo dos frames numa janela real, ecrã de 240 Hz, três minijogos IA contra IA, 9 corridas por modo (`measure_vsync`) | Sem vsync e com o limite de 120: 118 a 119 FPS, 7,4 a 9,9 ms entre frames (percentis 1 a 99), 4 a 9% de um núcleo. Com vsync: 240 FPS, 2,6 a 5,4 ms, no máximo 0,6% dos frames com um refresh perdido, 22 a 27% | 2026-12-03 |
| [IA da petanca a 240 Hz](docs/defesa/codigo/tools/measure_vsync.md#a-ia-difícil-da-petanca-a-pensar-114) (#114) | A petanca com o difícil (MCTS) contra o NPC simples, os primeiros 6 s de cada partida, vsync, ecrã de 240 Hz, 3 corridas por modo (`measure_vsync`) | Um passo da procura: 2,17 a 2,29 ms de mediana, 6,0 ms no máximo. Na ronda com o PC sem outro trabalho: 240 FPS, 3,48 a 4,88 ms entre frames (percentis 1 a 99), os frames que pensaram com 4,16 ms de mediana e nenhum com um refresh perdido. Com o PC ocupado, até 73% dos frames que pensaram perderam um, contra 18% dos outros | 2026-12-03 |
| [Teclas premidas num alt-tab](docs/defesa/codigo/tools/measure_focus_keys.md) (#48, ADR 0010) | O que o SDL manda ao perder o foco, com teclas simuladas, no Windows 11 com o SDL 2.32 (`measure_focus_keys`) | Em 6 de 6 perdas de foco, o `KEYUP` de cada tecla premida chega no frame da perda, antes dela | 2026-12-03 |

## Créditos

- **Sons:** feitos pelo código do projeto (`party/core/synth.py`), no arranque, a partir dos números de `party/core/sounds.json`. Não há ficheiros de som nem sons de terceiros ([ADR 0055](docs/decisoes/adr_0055_som_sintetizado.md)).
- **Imagens:** desenhadas por código, a partir das formas da física. As quatro em PNG, em `party/assets/images/` (o fundo dos menus, os dois avatares e a folha da faísca), são feitas pelo script do projeto `tools/make_images.py`, sempre iguais, e o repositório guarda-as já feitas ([ADR 0060](docs/decisoes/adr_0060_imagens_geradas.md)). Não há imagens de terceiros nem feitas por geradores de imagens.
- **Texto:** a fonte por defeito do pygame-ce, FreeSans Bold (`freesansbold.ttf`, © 2002 Free Software Foundation, sob a GNU GPL, segundo o próprio ficheiro). Vem com a biblioteca; o repositório não a copia.
- **Biblioteca:** [pygame-ce](https://github.com/pygame-community/pygame-ce) 2.5.8, sob a GNU LGPL 2.1 ou posterior.

## Defesa e decisões

A explicação de cada tópico e de cada decisão está em [docs/defesa/](docs/defesa/) e em [docs/decisoes/](docs/decisoes/).
