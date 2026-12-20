# Party game 2D: desenho

Resumo: party game 2D em PyGame com três minijogos de arena vista de cima (hóquei, pinta a arena,
petanca), todos jogáveis contra outro PC na rede ou contra a IA. Partilham a física e os controlos e,
entre eles, cobrem a matéria lecionada toda. A escolha dos minijogos está nos ADR 0001 e 0002 e a
estrutura do jogo no ADR 0005, em `docs/decisoes/`.

## A ideia

Como os jogos de dois jogadores de telemóvel: escolhe-se o minijogo, escolhe-se o modo (em rede,
contra outro PC, ou contra a IA) e joga-se; no fim há revanche ou sair. Não há dois jogadores no
mesmo PC. Controlo por teclado. O tema é livre; na defesa avaliam-se os tópicos e as decisões (ver
`docs/defesa/` e `docs/decisoes/`).

## O que os três partilham

- Vista de cima, arena fechada, câmara fixa.
- A física do motor: corpos circulares com atrito e impulsos (hóquei e petanca) e voo em arco com
  sombra no chão (Pinta e petanca).
- Controlos: mover no hóquei e na Pinta; apontar e carregar a força enquanto a tecla está premida
  na Pinta e na petanca. Na petanca lança-se sempre do círculo, por isso não se anda.
- Modo em rede e modo contra a IA em todos, com a mesma arquitetura: o anfitrião simula, o estado
  e os comandos de tempo real seguem por UDP, e o lobby, a revanche e os turnos da petanca por TCP
  (ADR 0026); a IA entra como mais um controlador.

## 1. Hóquei no gelo (tempo real, UDP)

Vista de cima. Cada jogador tem um taco redondo, como no hóquei de mesa (ADR 0020), e defende uma baliza. O
disco é muito rápido. A meio da pista há barras rodadas e uma peça em forma de L. Aparecem
power-ups no gelo. Ganha quem marcar primeiro 5 golos. O golo conta quando o disco passa a linha
inteiro; depois, o mundo para 1 s e serve quem sofreu. Um disco parado 3 s volta a ser servido (ADR 0022).

| Matéria | Como entra |
|---|---|
| P6 p.2, leis de Newton | inércia e atrito do disco; massas diferentes no impulso taco-disco; ação-reação no choque |
| P6 pp.9–10, narrow phase | disco contra taco e barras: ponto do polígono mais próximo do centro, normal e penetração |
| P6 pp.13–15, SAT | polígono contra polígono, pelas normais das arestas; na física e nos testes. Com os tacos redondos (ADR 0020), já não corre durante a partida: entra no jogo na petanca, comparado com o GJK |
| P6 pp.10–12, convexo/côncavo, hull, decomposição | a peça em L é côncava: o convex hull (quickhull) serve de teste rápido e a decomposição em dois retângulos de teste exato |
| P6 pp.17–18, deteção contínua | à velocidade máxima o disco atravessa uma barra num frame (tunneling); calcula-se o time of impact |
| P4 p.27, Bytecode | cada power-up é um programa pequeno em dados, corrido por uma VM de pilha |
| P4 pp.30–31, Type Object | tipos de obstáculo e de power-up definidos em JSON |
| P5 e P10, FSM e NPC | IA com Defender, Atacar e Recuperar; prevê a trajetória do disco simulando a física para a frente |
| P5 pp.14–15, Moore/Mealy | o comportamento da IA (guardar a linha, rematar, voltar ao sítio) depende só do estado (Moore): o alvo do taco e o comando saem do modo, mesmo lendo o disco e os tacos. O som na transição é a única saída de Mealy do jogo, numa tabela por (modo, evento): Recuperar → Defender soa com um remate e cala-se com «em casa» (ADR 0019, 0056 e 0062) |

É o primeiro minijogo: obriga a montar o motor, e a matéria (P4 a P6) é a das próximas aulas.

## 2. Pinta a arena (tempo real, UDP)

Vista de cima. Cada jogador dispara bolas de tinta que voam em arco e pintam o chão onde caem; quanto
mais tempo carrega o disparo, mais longe vão. Ao fim de 60 s ganha quem tem mais área pintada. Há centenas de bolas e salpicos no ar ao mesmo tempo. As
paredes e os obstáculos da arena são gerados a partir de uma semente.

| Matéria | Como entra |
|---|---|
| Ficha, balística e gravidade | cada bola tem altura z com z'' = −g; a sombra no chão mostra onde vai cair |
| P6 pp.4–8, broad phase, AABB | testar todos os pares é O(n²); grelha uniforme com AABB. Medir antes e depois e pôr os números no README |
| P9 pp.7–8, ECS e data oriented design | as gotas são arrays de posições e velocidades processados por sistemas, em vez de um `Sprite` por gota. Comparar com a versão de sprites, com números |
| P4 pp.8–11, Flyweight | a grelha do chão guarda referências para um objeto de tinta por cor |
| P4 pp.15–17, Prototype | os tipos de disparo (normal, rápido, largo) são protótipos clonados |
| P10, PCG | a arena sai de uma semente; pela rede só segue a semente |
| P10 p.13, A* | a IA vai à zona por pintar mais próxima por A* na grelha |
| P8 p.20 e p.7, diferenças e MTU | só as casas que mudaram de cor seguem pela rede, em pacotes abaixo dos 1500 bytes |

## 3. Petanca (por turnos, TCP)

Vista de cima, num campo de terra com pedras. Cada jogador tem três bolas por ronda e lança-as do
círculo, em arco, para ficarem o mais perto possível do bolim. Depois de cair, a bola fica com 35%
da velocidade, rola com atrito e choca com as outras. Lança quem não tem o ponto (a bola mais perto
do bolim), até o tomar ou ficar sem bolas. No fim da ronda, pontua quem tem bolas mais perto do
bolim do que a melhor do adversário, e começa a ronda seguinte. O campo não tem paredes: uma bola
que sai está morta, e o bolim fora anula a ronda. Ganha quem chegar primeiro a 5 pontos (ADR 0045).

| Matéria | Como entra |
|---|---|
| P6 p.16, GJK | bola contra as pedras do campo, que são polígonos convexos irregulares (ADR 0049). É o teste círculo-polígono de toda a física; o SAT fica nos pares de polígonos, e o README compara os dois com medições |
| P10 pp.10–11, árvore de jogo e MINIMAX | cada jogada é um ponto-alvo numa grelha à volta do bolim, mais um tiro à bola do adversário; médio e difícil diferem na profundidade (1 e 2); a avaliação é o resultado da ronda se as bolas que faltam forem bem lançadas (ADR 0050, 0066) |
| P10 p.10, avaliação | a «última palavra»: o resultado da ronda se as bolas que faltam forem bem lançadas; a pontuação de agora dava efeito de horizonte (ADR 0050) |
| P10 p.12 e p.15, MCTS e Monte Carlo | nível fácil: rollouts com lançamentos ao acaso perto do bolim até acabarem as bolas; comparado com o MINIMAX em jogos IA contra IA, taxa de vitórias no README; é o fácil porque perde aos dois MINIMAX (ADR 0051, 0066) |
| P10 p.14, redes neuronais | uma rede pequena aprende, com lançamentos simulados, que direção e força põem a bola num ponto. A procura escolhe onde pôr a bola e a rede diz como lá chegar. Escrita à mão, sem numpy: 2 → 12 → 12 → 2 com tanh, treinada com 3000 lançamentos simulados; erra 1,6 unidades em média, contra 1,2 da fórmula (ADR 0052) |
| P10 p.9, agente que resolve problemas | README: estado, operadores, função sucessora e custo, aplicados a este jogo |
| P4 p.7, undo | contra a IA, desfazer o último lançamento (tecla U): a simulação guarda a mesa de antes de cada lançamento e repõe-na (ADR 0053) |

Cada nó da procura corre uma simulação física, por isso a IA é cara: a profundidade e o número de
iterações saem de medições. O corte alpha-beta está fora dos slides; se entrar, o README
apresenta-o como extensão.

## Motor (comum aos três)

| Peça | Matéria | O que faz |
|---|---|---|
| Fluxo do jogo | P5 (5-tuplo, DFA), P4 State | Menu → Escolher minijogo → Modo → (em rede: Criar sala → Lobby, ou Procurar sala → A entrar → Lobby) → Minijogo → Fim → Revanche (volta ao Minijogo) ou Menu principal; em rede, a revanche espera pelo sim dos dois, e «Menu principal» passa a «Sair da sala». Contra a IA, o Esc ou a perda de foco abrem a Pausa (Continuar, Menu principal, Sair). Em rede não há pausa: abrem um menu por cima da partida, que continua (Continuar, Sair da sala), e uma sala que acaba a meio, porque o outro saiu ou a ligação caiu, volta ao lobby com o aviso (ADR 0032). δ é a tabela (estado, evento) → estado, e cada ecrã é um objeto (ADR 0024) |
| Controladores | P4 Command | teclado, IA e rede produzem os mesmos comandos; o minijogo não sabe de onde vêm |
| Game loop | P4 Game Loop, Update Method, Double Buffer; PyGame 101 | passo fixo de 1/60 s (16 666 666 ns) com acumulador, para a física (e a deteção contínua) não depender dos FPS; o loop chama o `update` do minijogo e o minijogo o de cada entidade; o desenho interpola entre os dois últimos estados; `display.flip` (ADR 0009) |
| Física | P6, ficha | um só módulo: corpos circulares com atrito e impulsos, voo em arco com sombra (z'' = −g pela fórmula exata; no ar não toca em nada; ADR 0036); usado pelos três minijogos |
| Base dos minijogos | P4 Subclass Sandbox | `Minigame` com operações dadas (`_add_body`, `_remove_body`, `_step_physics`, `_landings`, `_emit`, `_award_point`, `_set_score`, `_end_match`); cada minijogo escreve as regras de um tick no `_play`; a base guarda o marcador e acaba a partida por pontos ou quando o minijogo apita o fim (a Pinta, aos 60 s, com vitória do maior marcador ou empate); o desenho lê o estado e o som sai dos eventos (ADR 0021, 0037 e 0038) |
| Entidades | P4 Component, P9 actor | o jogador da Pinta feito de componentes (ADR 0021); o ECS fica só para as gotas da Pinta |
| Eventos | P7, P4 Observer e Event Queue | o golo e o fim da partida são eventos próprios do pygame (`custom_type`): o `MatchEvents` compara o estado de cada frame com o anterior e publica-os na fila, e o loop entrega-os no início do frame seguinte, pela ordem da fila, a quem se inscreveu no `GameEvents` (o HUD ouve o golo; o fluxo ouve o fim e muda de ecrã; o som ouve os dois) (ADR 0033); a thread do lobby mete as mensagens TCP numa fila que o loop esvazia uma vez por frame (ADR 0029); a porta UDP da partida lê-se no loop, uma vez por frame, sem thread (ADR 0031) |
| Serviços | P4 Service Locator e Singleton, P9 p.5 | o áudio e as imagens por locator, com o `NullAudio` e o `NullImages` por defeito, que é o que os testes usam; o golo e o fim pedem lá o seu som (ADR 0034), os menus o fundo e o hóquei a faísca (ADR 0060). A rede não passa pelo locator: abre e fecha com o seu ecrã, e a `app.py` entrega-a (ADR 0028). Nenhum Singleton, e o `docs/defesa/p04_padroes.md` explica porquê |
| UI | P9 p.16, scene graph | os menus, os painéis, o fim e o HUD como árvores de nós com posições relativas ao pai, em píxeis inteiros; cada ecrã monta a sua uma vez e desenha-a em cada frame, da raiz para baixo (ADR 0035) |
| Códigos no menu | P5, NDFA | vários códigos de teclas com prefixos comuns, reconhecidos por um NDFA simulado com um conjunto de estados; desbloqueiam cores de tinta |

## Aspeto

A arte não é avaliada e o esforço vai para o código (ADR 0003). O que colide desenha-se por código, a
partir das formas da física; o que não colide pode ser imagem. As imagens são PNG gerados por script,
uma por tópico da matéria (ADR 0060, que substitui o 0003).

| O quê | Como | Matéria ou razão |
|---|---|---|
| Disco, tacos, barras, peça em L, bolas, bolim, pedras, obstáculos, grelha do chão pintado | desenhados por código a partir das formas da física | o que se vê é a hitbox; acompanha o JSON do Type Object e a semente |
| Modo de debug | uma tecla mostra hitboxes, normais, a grelha da broad phase, o caminho do A* e os alvos do MCTS | sai da mesma geometria; serve o desenvolvimento e a defesa |
| Fundo dos menus fora da partida | PNG gravado pelo `tools/make_images.py` e carregado com `convert`; chega pelo Service Locator | PyGame 101 pp.6–7: imagens |
| Faíscas nos toques do disco do hóquei | uma sprite sheet do mesmo script, carregada com `convert_alpha`; um `Sprite` por toque, num `Group`, com o frame tirado do tempo de jogo | PyGame 101 pp.6–9: sprites e grupos; ficha: transparência e animação |
| Som | um efeito por ação do hóquei e dos menus, mais o fim em todos os minijogos e o golo no hóquei e na petanca (aqui, a ronda com pontos); WAV gravados pelo `tools/make_sounds.py`, um sintetizador do tipo sfxr, e lidos no arranque (ADR 0055 e 0062) | PyGame 101 p.14 e ficha: som |
| Paleta | poucas cores fixas, incluindo as de tinta desbloqueáveis; a cor de cada jogador em tudo o que é dele (taco, tinta, bolas) | formas e imagens a condizer |
| Game feel | contorno e sombra; o número de quem marca pulsa no golo; faíscas nos toques do disco. O tremor de ecrã no golo e as bolas que achatam ao cair saíram na Simplificação (#148, ADR 0062) | Definition of Done: feedback visual e sonoro em todas as ações; o sonoro da Pinta e da petanca saiu na Simplificação (ADR 0062) |

A física não conhece imagens: o MCTS simula sem desenhar e o cliente só desenha o estado que recebe.
As formas, a paleta e o modo de debug entram com o motor; imagens, som e game feel entram depois de
os três minijogos jogarem. Imagens e sons gerados por IA ficam no `uso_de_ia.md` de quem os gerou e
nos créditos do README.

## Rede

| Matéria | Onde |
|---|---|
| P8 pp.4, 10, 13, 18–19: multicast, classe D, TTL | o anfitrião anuncia a sala e o minijogo por multicast; ninguém escreve IPs |
| P8 pp.14–17: sockets, TCP, estados | lobby, revanche e os lançamentos da petanca |
| P8 pp.11 e 20: UDP | estado dos três minijogos (na petanca, enquanto as bolas voam e rolam) e comandos do hóquei e da Pinta, repetidos em cada datagrama (ADR 0026) |
| P8 p.20: protocolo binário | mensagens com `struct` em vez de texto |

Autoridade (ADR 0026): o PC que cria a sala é o anfitrião e corre a simulação. O outro envia
comandos e recebe o estado. Assim há uma só versão da verdade sobre golos, área pintada e bolas
mais perto do bolim. O preço é o atraso do convidado, que vê o seu taco com um RTT de atraso, mais
a espera do estado e a interpolação; as contas e as alternativas estão no ADR.

Factos verificados:
- O `mc_client.py` do docente não corre no Windows: `bind` ao endereço do grupo dá WinError 10049;
  com `bind(('', porta))` funciona (testado a 2026-09-28).
- O servidor TCP da P8 p.16 não tem `bind` nem `listen` e está em Python 2.
- Os dois PCs são os nossos, ligados ao hotspot de um telemóvel (ADR 0007). Medido a 2026-10-12,
  na UA, com o `prototypes/network/net_probe.py`: multicast, TCP e UDP passam nos dois sentidos.
  Plano B, para redes sem multicast: o anfitrião aceita um IP escrito à mão.

| Anfitrião → join | Descoberta | TCP | RTT UDP, mediana | p95 | máximo | Sem resposta |
|---|---|---|---|---|---|---|
| A → B | 843 ms | 224,9 ms | 8,7 ms | 20,1 ms | 49,0 ms | 0 de 100 |
| A → B | 3000 ms | 277,3 ms | 27,3 ms | 400,2 ms | 500,1 ms | 2 de 100 |
| A → B | 77 ms | 239,7 ms | 41,8 ms | 342,1 ms | 477,4 ms | 0 de 100 |
| B → A | 49 ms | 128,8 ms | 17,5 ms | 112,0 ms | 225,7 ms | 0 de 100 |
| B → A | 348 ms | 60,5 ms | 15,6 ms | 90,7 ms | 215,8 ms | 0 de 100 |
| B → A | 58 ms | 125,5 ms | 17,0 ms | 81,1 ms | 181,7 ms | 0 de 100 |

A e B são os dois PCs. TCP: abrir a ligação e trocar uma mensagem. Sem resposta: sem eco em 500 ms.

## Fora do código

| Tópico | Onde fica | Porquê |
|---|---|---|
| P2, limitações do hardware | README | contexto, não mecânica |
| P3, coesão, acoplamento, herança | todo o código; README com diagrama | é critério de qualidade, não feature |
| P9, subsistemas de um engine | README: que módulo faz de rendering, física, som, IA e rede | |
| P11, engines e bibliotecas | README: porquê PyGame/SDL | |
| P8 p.21, "predictive state updates" (poupar dados) | não entra | é tema de investigação dos slides, não matéria. A previsão no cliente também não entra, e não está nos slides |
| Ficha, vídeo | não entra | só se o docente o exigir |

## Ordem de trabalho

Marcos, datas e o que se corta se o tempo apertar estão no `docs/ROADMAP.md`. As tarefas são as issues do GitHub (ADR 0023).
