# Resumos de estudo para a defesa

**Em resumo:** o que se foi esclarecendo ao estudar para a defesa, em frases curtas. Serve para rever depois da [visita guiada](visita/README.md).

## 7 de dezembro

### O ciclo do jogo

**Teclado, IA ou rede → comando → intenção → simulação → estado → renderer → ecrã**

| Palavra | Em simples | O que fixar |
|---|---|---|
| **Estado** | a «fotografia» em números no fim de um tick | nunca muda depois de feito |
| **Tick** | o jogo calcula | 60 por segundo |
| **Frame** | uma volta do ciclo, que acaba numa imagem | o frame contém os ticks, que podem ser zero, um ou vários |
| **Acumulador** | o tempo junto e ainda não gasto | quando chega a um tick, corre um tick |
| **Alpha** | a parte de um tick que sobrou | de 0 a quase 1; só serve para desenhar |
| **FPS** | frames por segundo | sem vsync (esperar pelo monitor), máximo 120; com vsync segue o monitor, com um travão a 500 |
| **Dois double buffers** | o dos estados e o do ecrã | são diferentes e não trocam ao mesmo tempo |
| **Flow** | em que ecrã se está (menu, partida, pausa) | não é o tick |

### Um frame, por ordem

Exemplo com números inventados: 1 tick = 10 ms, e passaram 25 ms desde o frame anterior.

1. Ler os eventos do pygame (que teclas mudaram).
2. Juntar os 25 ms ao acumulador.
3. Correr 2 ticks (20 ms). Em cada um: comandos → intenção → simulação → estado novo.
4. Sobram 5 ms, meio tick: alpha = 0,5.
5. O renderer desenha a meio caminho entre os dois últimos estados.
6. Mostrar a imagem no ecrã.

Se a bola estava em x = 100 no estado anterior e em x = 110 no atual, desenha-se em 105. O estado continua a dizer 110.

**Dizer:** «Cada frame lê os eventos e corre os ticks que o tempo acumulado permite; em cada tick os comandos escrevem a intenção e a simulação cria um estado. No fim, o renderer usa o alpha para interpolar entre o estado anterior e o atual.» Interpolar é calcular um ponto entre dois. Game Loop na P4 p.24; o acumulador e o alpha não vêm dos slides.

**Código:** o frame em [`app.py`](../../../party/app.py), linhas 577 a 584; os ticks em [`loop.py`](../../../party/core/loop.py), `advance` (linha 125), `_run_tick` (linha 144) e `alpha` (linha 39).

### Teclado e intenção

- O **evento** avisa que uma tecla mudou. O **poll** é o tick a perguntar que comandos há.
- O **comando** é o pedido. A **intenção** é a ficha de cada jogador, onde o comando escreve.
- A ficha mantém-se entre ticks. Só `released` e `undo` se apagam no fim de cada tick (`clear_edges`, em [`commands.py`](../../../party/core/commands.py)).
- Na petanca, quem atira a bola é o largar da tecla.

### Simulação, renderer e JSON

- A **simulação** são as regras. O **renderer** só desenha.
- Pedras da petanca: `stones.json` guarda onde estão e a forma; `stones.py` lê, verifica e converte em objetos `Stone`; `simulation.py` põe-nas na física; `renderer.py` desenha-as.
- O JSON pode alterar-se: grava-se e volta-se a abrir o jogo. Uma pedra fora do campo, ou demasiado perto do círculo ou dos sítios do bolim, dá `ValueError`.

### Matéria fora do código

As respostas completas estão no [README da visita](visita/README.md#matéria-fora-do-código).

| Pergunta | O essencial |
|---|---|
| 1 a 3, história (P2) | Nim em 1940; ROM na Atari 2600; VGA e Windows 95; limites do telemóvel |
| 4, desafios | hardware, várias plataformas, multijogador, 3D e VR/AR |
| 5 e 6, investigação (P8) | digital fountains, tabelas de hash distribuídas, predictive state updates, P2P; não se usam porque o anfitrião faz de servidor |
| 7 a 11, IA (P10) | Deep Blue e AlphaGo; NPC inimigos e companheiros; PCG; rede bayesiana |
| 12, API gráfica (P11) | DirectX, OpenGL, Vulkan; o pygame não é uma |
| 13, vídeo | imagens em sequência; o jogo não tem |

Pergunta a treinar, que não está no README: «Os dois PCs falam diretamente; isso não é P2P?» Falam diretamente, mas não têm o mesmo papel: o anfitrião decide, e o outro envia comandos e mostra o resultado.

### A rever

- O frame contém os ticks, e não o contrário.
- O alpha não faz comandos: aparece depois dos ticks e só serve para desenhar.
- Quem desenha é o renderer, não a simulação.
- É «tick», não «ticket».
- As perguntas 8 (NPC), 9 (PCG) e 12 (API gráfica).

## 8 de dezembro

Paragem 1, [jogar](visita/01_jogar.md). Falta explicar o A\* e os pontos da IA da petanca.

### Correr o jogo

| Comando | Para quê |
|---|---|
| `cd ...\party_game` | o Python procura o `party` a partir da pasta onde se está; na raiz do mestrado dá `No module named party` |
| `.venv\Scripts\python -m party` | o Python do projeto, que tem o pygame-ce; `-m party` corre o pacote, a começar em `party/__main__.py` |
| `python -m venv .venv` e `.venv\Scripts\python -m pip install -r requirements.txt` | uma vez em cada PC: cria o ambiente e instala o que está no `requirements.txt` |

O `.venv` não vai para o GitHub. O que se partilha é a lista, o `requirements.txt`.

**Dizer:** «Corremos `python -m party` na pasta do projeto, com o Python do ambiente virtual, para os dois PCs terem a mesma versão do pygame-ce sem mexer no Python do sistema.»

### Menus: um DFA

| Em simples | Matéria (P5) | No jogo |
|---|---|---|
| as salas | estados, Q | os ecrãs |
| o que acontece | alfabeto, Σ | `FlowEvent`: `PLAY`, `BACK`, `FOCUS_LOST`… |
| o mapa | transições, δ | `TRANSITIONS`, em `flow.py` |
| onde se começa | q0 | o menu principal |

- O ecrã diz o que a tecla **significa** (o `key_down` devolve um `FlowEvent`). A tabela diz para onde se **vai**. O `handle_event`, em `app.py`, leva um ao outro.
- Um par que não está na tabela deixa-nos no mesmo ecrã. Assim o DFA é completo.
- Não há «recuar» automático. `BACK` é só o que o Esc produz, e cada ecrã tem a sua linha na tabela: na partida, o Esc pausa; na pausa, volta à partida.
- A partida não se perde na pausa, porque fica guardada no objeto `PlayingScreen`.
- Cada ecrã herda de `Screen` (`enter`, `exit`, `key_down`, `key_up`, `update`, `draw`), que por defeito não faz nada. O `app.py` chama estas funções sem saber que ecrã é: padrão State (P4 pp.20–22).
- Sem teclas, o ciclo não para: o `pygame.event.get()` devolve uma lista vazia, e o `update` e o `draw` correm na mesma (Game Loop, P4 p.24).

**Dizer:** «Os ecrãs são os estados de um DFA. Cada ecrã traduz a tecla num símbolo, e uma tabela de transições decide o ecrã seguinte.»

**Código:** [`flow.py`](../../../party/core/flow.py), `TRANSITIONS` (linha 56); [`screens.py`](../../../party/screens.py), `Screen` (linha 96); [`app.py`](../../../party/app.py), `handle_event` (linha 492).

### Teclas

- As do jogo estão na `KeyBindings`, em [`keyboard.py`](../../../party/core/keyboard.py), linhas 17 a 29. Para jogar com as setas, `K_w` passa a `K_UP`, e assim nas outras três. Os minijogos recebem comandos, não teclas (Command, P4 pp.3–7).
- As dos menus são outras: `UP_KEYS`, `DOWN_KEYS` e `CONFIRM_KEYS`, em [`screens.py`](../../../party/screens.py), linhas 28 a 30.
- O Esc e o F3 são do jogo, não de um jogador. O `__post_init__` recusa-os numa ação, e recusa teclas repetidas, com um `ValueError`.
- O F3 é tratado pelo `switch_debug`, em `app.py`, linha 481, que troca o `renderer.debug`.
- Com `--tap-to-charge`, um toque dá `Charge` e o seguinte dá `Release`. Os comandos são os mesmos.
- Alt-tab contra a IA: o `FOCUS_LOST` leva à pausa, e o `let_go` esquece as teclas premidas.

### Códigos do menu: uma NDFA

No menu principal, `coral`, `cobre` e `ciano` mudam as cores da Pinta. O `key_down` do `MainMenuScreen` passa cada tecla ao `CodeRecogniser`, em [`codes.py`](../../../party/core/codes.py) (NDFA, P5 pp.11–13).

| Tecla | Estados ativos |
|---|---|
| `c` | q0, coral 1, cobre 1, ciano 1 |
| `o` | q0, coral 2, cobre 2 |
| `r` | q0, coral 3 |
| `a`, `l` | q0, coral 5: reconhecido |

O q0 fica sempre ativo, por isso um código pode começar em qualquer tecla.

### Rede e batota

- O **anfitrião** (quem cria a sala, sempre o lugar 0) corre a simulação. O **convidado** envia comandos, recebe o estado e desenha-o.
- Viajam comandos, não teclas: teclas diferentes nos dois PCs não mudam nada.
- Comandos e não posições: com posições, o convidado podia teletransportar-se. Um `Move` com um eixo fora de −1 a 1 é rejeitado.
- Os PCs só comparam o `VERSION`, em [`lobby.py`](../../../party/net/lobby.py), linha 24, que se muda à mão. Com código diferente e a mesma versão, o jogo corre.

| Quem põe no seu código «o meu taco anda ao dobro» | Corre? | Tem efeito? |
|---|---|---|
| o anfitrião | sim | sim, e os dois veem |
| o convidado | sim | não: em rede, a simulação dele não corre |

Contra a IA tem sempre efeito, porque é esse PC que simula. O convidado só consegue fazer batota com um programa que envia comandos válidos por ele. Contra o anfitrião não há defesa: seria preciso um servidor que não fosse de nenhum dos jogadores.

**Dizer:** «O anfitrião é a autoridade: o convidado envia comandos, que o anfitrião valida, e recebe estados. O jogo só compara a versão do protocolo, não o código.»

### A semente

- É um número sorteado por partida. `random.Random(seed)` dá sempre os mesmos números pela mesma ordem, por isso a mesma semente dá a mesma arena da Pinta ([`arena.py`](../../../party/minigames/paint/arena.py), linhas 86 a 94). É geração procedimental (PCG, P10).
- A arena nunca viaja, só a semente: no `START` e repetida em cada estado da Pinta. Cada PC só refaz a arena quando a semente muda. Uma revanche sorteia outra.
- Se o `arena.py` for diferente nos dois PCs, as arenas saem diferentes. Por isso, os dois fazem Pull da `main` antes de jogar.
- As cores são de cada PC: o `coral` só muda o teu ecrã. Quem pintou o quê vem do anfitrião e é igual nos dois.

### Colisões, do teste mais barato ao mais caro

Exemplo: o L vai de x = 360 a 440 e de y = 60 a 180; o disco tem raio 12.

1. **Broad phase** (P6 pp.4–8): uma caixa direita (AABB) à volta de cada coisa, numa grelha. Só passam os pares que partilham uma célula. Só diz «talvez». Um disco em (500, 300) fica por aqui.
2. **Invólucro** (P6 p.11): um «elástico» à volta do L, calculado uma vez, quando a peça é criada, pelo Quickhull (`convex_hull`, em [`concave.py`](../../../party/physics/concave.py)). Quem não toca no elástico não toca no L. Tocar no elástico ainda não é choque.
3. **GJK** (P6 p.16), contra cada retângulo do L: dá o ponto do retângulo mais próximo do centro do disco. Há choque se a distância for menor do que o raio.

| Disco em | Distância mais curta | Resultado |
|---|---|---|
| (388, 120) | 8, ao retângulo vertical | 8 < 12: bate, e é empurrado 4 para a direita |
| (395, 120), no canto de dentro | 15 | não bate, apesar de estar dentro do elástico |

- O L parte-se em dois retângulos (decomposição convexa, P6 p.12) porque o GJK e o SAT só funcionam com formas convexas.
- **O SAT não corre durante a partida.** Está feito e testado para polígono contra polígono, mas tudo o que se mexe é redondo. Disco contra o L: GJK. Disco contra taco: dois círculos, compara-se a distância entre os centros com a soma dos raios.
- **Impulso** (`_resolve`, em [`world.py`](../../../party/physics/world.py), linha 198): o disco vem a −100 contra o L, com restituição 0,9. O impulso é (1 + 0,9) × 100 = 190, e o disco sai a +90. Depois é tirado de dentro: passa de x = 388 para 392. O L conta como massa infinita. A fórmula não vem dos slides.
- F3 no hóquei: verde, a forma de choque; amarelo, o elástico; cor-de-rosa, as normais; azul claro, a velocidade do disco; laranja, as AABB; azul escuro, as células da grelha.

**Dizer:** «A broad phase usa uma grelha uniforme para escolher os pares. Na narrow phase, círculo contra polígono usa GJK; o L é decomposto em dois convexos, com o invólucro como teste rápido. Resolvemos com impulsos e depois desfazemos a sobreposição.»

**Código:** [`collision.py`](../../../party/physics/collision.py), linhas 89 a 95; [`world.py`](../../../party/physics/world.py), linhas 156 a 162 (os pares).

### O arco da Pinta

- O `z` é a **altura** da bola, não a força. A gravidade tira-lhe velocidade para cima em cada tick ([`world.py`](../../../party/physics/world.py), linhas 101 a 104).
- A **carga** cresce com o Espaço premido, até 1 s ([`player.py`](../../../party/minigames/paint/player.py), linha 116), e volta a 0 no disparo.
- A carga só muda a velocidade para a frente. A altura e o tempo de voo são sempre os mesmos. Mais carga, mais longe: de 80 a 400 (`MIN_RANGE` e `MAX_RANGE`).
- Desenha-se a sombra no chão, em (x, y), e a bola mais acima, em y − z × `BALL_LIFT`. No ar, a bola não bate em nada.

### A rever

- O `cd` é para a pasta `party_game`, a que tem a `party` lá dentro.
- As teclas dos menus não são as da `KeyBindings`: estão no `screens.py`.
- Os códigos do menu não passam pelo `flow`: estão no `codes.py`.
- O `--tap-to-charge` não tira o `Release`: ele sai no segundo toque.
- O U desfaz o vosso último lançamento, e só contra a IA.
- Na pergunta 14, o desenho explica-se com «o que se vê é o que colide».
- O `z` é a altura, não a força. O elástico não se desenha: calcula-se uma vez. A broad phase só diz «talvez».
- Repetir da paragem 1 as perguntas 4, 5, 7, 10, 11 e 13.

## Erros encontrados, por corrigir

1. Visita, paragem 1, pergunta ★4: depois de «co», a máquina dos códigos está em três estados e não em dois, porque o q0 fica sempre ativo ([`codes.py`](../../../party/core/codes.py), linha 57).
2. [`03_tick.md`](visita/03_tick.md), resposta ★1: o `Move` não sai em cada tick, só no tick em que a direção muda ([`keyboard.py`](../../../party/core/keyboard.py), linhas 125 a 129).
3. [`02_pastas.md`](visita/02_pastas.md), pergunta ★3: inclui os pesos da rede neuronal no Type Object, mas os pesos são só dados e não tipos de coisas.
4. [`01_jogar.md`](visita/01_jogar.md), linha 33: «No fim: Revanche ou Menu principal» só vale contra a IA. Em rede, é «Revanche» ou «Sair da sala».
5. [`lobby.py`](../../../party/net/lobby.py), linhas 101 e 102: a docstring diz que a semente viaja uma vez («once»), mas na Pinta ela vai também em cada estado.
