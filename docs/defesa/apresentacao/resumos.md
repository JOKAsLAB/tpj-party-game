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

### Erros encontrados nos documentos, por corrigir

1. Visita, paragem 1, pergunta ★4: depois de «co», a máquina dos códigos está em três estados e não em dois, porque o q0 fica sempre ativo ([`codes.py`](../../../party/core/codes.py), linha 57).
2. [`03_tick.md`](visita/03_tick.md), resposta ★1: o `Move` não sai em cada tick, só no tick em que a direção muda ([`keyboard.py`](../../../party/core/keyboard.py), linhas 125 a 129).
3. [`02_pastas.md`](visita/02_pastas.md), pergunta ★3: inclui os pesos da rede neuronal no Type Object, mas os pesos são só dados e não tipos de coisas.
