# Visita guiada ao projeto

**Em resumo:** a defesa dura 30 minutos. Primeiro joga-se, depois abre-se o projeto e explica-se tudo, das pastas ao código, com o docente a perguntar «onde está isto e como se muda». Esta pasta é o percurso dessa visita, paragem a paragem, explicado do zero, com muitas perguntas e respostas para treinar.

## Como usar esta pasta

- **Para estudar:** uma paragem de cada vez, pela ordem. Em cada pergunta, tapa a resposta e responde primeiro em voz alta; só depois abre a resposta. As perguntas com ★ são as mais prováveis: se o tempo apertar, estudam-se essas primeiro.
- **Para treinar:** cada paragem tem uma secção «Experimenta», com mudanças pequenas ao código. Faz-se cada uma à mão: muda-se, corre-se o jogo, vê-se o que mudou e desfaz-se. Todas foram testadas: o jogo corre com cada uma, menos as que dizem que não corre, e essas existem para veres porquê.
- **Na defesa:** não há documentos abertos. Navega-se pelo código, com os atalhos de baixo.

Cada paragem tem sempre as mesmas partes:

- **Abrir:** o ficheiro e a linha a mostrar no ecrã.
- **Dizer:** o texto para dizer em voz alta. Vai sempre pela mesma ordem: onde está, como funciona, como se muda e porque está feito assim. Dizer o «como se muda» antes de o docente perguntar mostra que se conhece o mecanismo, não só a localização.
- **Perceber:** a explicação para ti, do zero, com as palavras novas explicadas.
- **Experimenta:** as mudanças para treinar.
- **Perguntas:** com a resposta escondida.

## O percurso e o tempo

| Paragem | Tempo | O que se mostra |
|---|---|---|
| [1. Jogar](01_jogar.md) | 6 min | os três minijogos, os controlos, o F3 e os códigos do menu |
| [2. As pastas](02_pastas.md) | 2 min | como o projeto está arrumado e porquê |
| [3. Um tick](03_tick.md) | 4 min | uma tecla seguida até ao ecrã: o fio que liga tudo |
| [4. Ecrãs e som](04_ecras.md) | 2 min | os menus como máquina de estados, o HUD, os sons e as imagens |
| [5. Hóquei](05_hoquei.md) | 4 min | a pista, os obstáculos, os power-ups e a IA |
| [6. Pinta a arena](06_pinta.md) | 3 min | a arena gerada, o A\*, as bolas de tinta e as gotas |
| [7. Petanca](07_petanca.md) | 4 min | as pedras, a procura (MINIMAX e MCTS), a rede neuronal e o desfazer |
| [8. Rede](08_rede.md) | 3 min | salas, lobby, o que vai por TCP e por UDP |
| [9. Física](09_fisica.md) | 2 min | corpos, broad phase, SAT, GJK e o L |

O docente vai interromper com perguntas, e isso é bom: quer dizer que a visita está a correr. Se o tempo fugir, encurtam-se as paragens 5 a 9. A paragem 3 nunca se corta, porque é ela que explica como as outras encaixam.

## O fio condutor

Esta é a frase a que se volta em todas as paragens:

> Tudo o que se vê no ecrã sai de um ciclo que se repete 60 vezes por segundo. Em cada volta, o teclado, a IA ou a rede dão **comandos**; o minijogo aplica as regras durante um **tick** e tira uma **fotografia** do estado; o desenho, o som, a IA e a rede leem essa fotografia, sem a mudar. Os três minijogos são três conjuntos de regras em cima do mesmo motor.

Se perceberes esta frase, cada paragem é só mais um pormenor dela.

## Palavras que vão aparecer em todas as paragens

- **Tick:** uma volta da simulação, sempre com a mesma duração: 1/60 de segundo. É o «relógio» das regras.
- **Frame:** uma imagem desenhada no ecrã. Pode haver mais frames do que ticks (o ecrã desenha a 120 por segundo ou ao ritmo do monitor), e o desenho preenche o meio.
- **Estado:** a fotografia de um tick: onde está cada coisa, o marcador, os eventos. Depois de feito, nunca muda.
- **Comando:** um pedido de um jogador, como «andar para a esquerda». É o mesmo objeto venha do teclado, da IA ou da rede.
- **Intenção:** o que um jogador quer neste momento (para onde anda, se está a carregar). Os comandos escrevem-na, o minijogo lê-a.
- **Controlador:** quem produz comandos: o teclado, a IA ou a rede. O minijogo não sabe qual deles está a jogar.
- **Simulação:** as regras de um minijogo. Recebe as intenções, avança um tick e devolve o estado.
- **Renderer:** o código que desenha um minijogo a partir dos estados.
- **Constante:** um valor com nome, escrito em MAIÚSCULAS no topo de um ficheiro, como `TICK_RATE = 60`.
- **JSON:** um ficheiro de texto com dados (números, listas, nomes), lido pelo jogo ao arrancar. Muda-se sem tocar no código.

## A regra que responde a metade das perguntas

O projeto tem uma regra: **nada de números soltos no meio do código**. Cada valor que se afina (velocidades, tempos, tamanhos, cores) é uma constante em MAIÚSCULAS no topo do ficheiro onde é usado, com um comentário que diz a unidade. Os tipos de coisas (obstáculos, power-ups, disparos, pedras) estão em ficheiros `.json`, ao lado do código do minijogo.

Por isso, quando o docente pergunta «como mudo X», a resposta segue quase sempre o mesmo caminho:

1. Qual é o minijogo? Abre-se a pasta dele, em `party/minigames/`.
2. É uma regra ou um valor? Os valores estão no topo do `simulation.py`; o desenho, no topo do `renderer.py`; a IA, no topo do `ai.py`.
3. É um tipo de coisa? Está no `.json` da pasta.

## Atalhos do VS Code para navegar ao vivo

| Atalho | O que faz | Exemplo |
|---|---|---|
| Ctrl+P | abre um ficheiro pelo nome | escreve `loop` e Enter |
| Ctrl+G | vai para uma linha | `11` |
| Ctrl+Shift+F | procura em todo o projeto | `TICK_RATE`, `MINIMAX` |
| F12 | vai para onde um nome é criado | cursor em `PADDLE_SPEED`, F12 |
| Shift+F12 | mostra onde um nome é usado | cursor em `TICK_RATE`, Shift+F12 |
| Ctrl+Shift+O | lista as classes e funções do ficheiro aberto | |
| Alt+← | volta ao sítio anterior | depois de um F12 |

## A saída de emergência

Se o docente perguntar por alguma coisa que não está nesta visita:

1. **Procura o nome do tópico** com Ctrl+Shift+F. Cada classe que implementa um padrão ou um algoritmo da matéria diz qual é e de que aula vem na sua docstring, o texto entre aspas triplas logo abaixo do nome. Procurar `Command (P4` leva ao comando, procurar `MINIMAX` leva à procura da petanca.
2. **Procura a constante.** Se é um valor, está em MAIÚSCULAS no topo de um ficheiro: procura uma palavra provável em inglês (`SPEED`, `RADIUS`, `SECONDS`, `COLOUR`).
3. **Diz o que estás a fazer enquanto procuras.** «Isto é um valor de afinação, por isso está numa constante; vou procurá-la.» Mostrar como se procura também mostra que se conhece a arrumação.

## Perguntas ★, por paragem

A lista cresce à medida que as paragens ficam prontas. Cada uma liga para a sua resposta.

- Jogar: [como se corre o jogo](01_jogar.md#como-se-corre), [onde se mudam as teclas](01_jogar.md#p1-teclas), [o que faz o F3](01_jogar.md#p1-f3), [o que são os códigos do menu](01_jogar.md#p1-codigos).
- Pastas: [como está arrumado o projeto](02_pastas.md#p2-arrumacao), [porque é que as regras não usam o pygame](02_pastas.md#p2-sem-pygame), [para que servem os JSON](02_pastas.md#p2-json), [como se correm os testes](02_pastas.md#p2-testes).
- Tick: [o que acontece quando se carrega numa tecla](03_tick.md#p3-tecla), [o que é o passo fixo](03_tick.md#p3-passo-fixo), [como se põe o jogo mais rápido ou mais lento](03_tick.md#p3-tick-rate), [porque é que o estado não muda](03_tick.md#p3-imutavel).
- Ecrãs e som: [onde está o fluxo dos menus](04_ecras.md#p4-fluxo), [porque é uma máquina de estados](04_ecras.md#p4-tuplo), [como funcionam os códigos](04_ecras.md#p4-codigos), [o que é o Service Locator](04_ecras.md#p4-locator).
- Hóquei: [onde está o mapa e como se muda](05_hoquei.md#p5-mapa-pergunta), [uma pista maior](05_hoquei.md#p5-pista), [como funcionam os power-ups](05_hoquei.md#p5-powerups), [como funciona a IA](05_hoquei.md#p5-ia-pergunta).
- Pinta a arena: [onde está o mapa e como se muda](06_pinta.md#p6-mapa), [o que é a semente](06_pinta.md#p6-semente), [como funciona o A\*](06_pinta.md#p6-astar-pergunta), [como voa a bola em arco](06_pinta.md#p6-arco), [porque é que as gotas estão em arrays](06_pinta.md#p6-gotas-pergunta).
- Petanca: [onde está o campo e como se muda](07_petanca.md#p7-mapa), [como funciona o MINIMAX](07_petanca.md#p7-minimax-pergunta), [porque é que o difícil perde ao médio](07_petanca.md#p7-dificil), [o que é o MCTS](07_petanca.md#p7-mcts-pergunta), [como funciona a rede neuronal](07_petanca.md#p7-rede-pergunta).
- Rede: [o que vai por TCP e por UDP](08_rede.md#p8-tcp-udp), [como se encontra a sala sem IP](08_rede.md#p8-salas-pergunta), [quem corre o jogo](08_rede.md#p8-autoridade), [o que acontece quando se perde um datagrama](08_rede.md#p8-perda), [porque é que o lançamento da petanca vai por TCP](08_rede.md#p8-petanca).
- Física: [onde está a física e o que faz num passo](09_fisica.md#p9-fisica-pergunta), [o que é a broad phase](09_fisica.md#p9-grelha-pergunta), [o que é o SAT e onde se usa](09_fisica.md#p9-sat-pergunta), [o que é o GJK](09_fisica.md#p9-gjk-pergunta), [como se choca com o L](09_fisica.md#p9-l-pergunta).

## Para saber mais

- [`docs/defesa/README.md`](../../README.md): o mapa do código, ficheiro a ficheiro, e os tópicos por aula.
- [`docs/defesa/bases.md`](../../bases.md): o Python que o código usa, do zero.
- [`docs/defesa/codigo/`](../../codigo/): cada ficheiro de código explicado quase linha a linha, com mais perguntas no fim.
