# Visita guiada ao projeto

**Em resumo:** a defesa dura 30 minutos. Abre com 5 slides, até 4 min (o [`roteiro.md`](../roteiro.md) tem o formato); depois joga-se, e depois abre-se o projeto e explica-se tudo, das pastas ao código, com o docente a perguntar «onde está isto e como se muda». Esta pasta é para estudar: percorre o projeto paragem a paragem, explicado do zero, com muitas perguntas e respostas para treinar.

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

Os tempos são de treino, de quando a visita era a defesa. Desde o ADR 0067, a parte do código segue as perguntas do docente e o [`roteiro.md`](../roteiro.md).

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

> Tudo o que se vê no ecrã sai de um ciclo. As regras avançam 60 vezes por segundo, em **ticks**: em cada um, o teclado, a IA ou a rede dão **comandos**, e o minijogo aplica as regras e tira uma **fotografia** do estado. Em cada frame, o desenho lê a fotografia; o som, a IA e a rede também a leem, sem a mudar. Os três minijogos são três conjuntos de regras em cima do mesmo motor.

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

Cada uma liga para a sua resposta.

- Jogar: [como se corre o jogo](01_jogar.md#p1-correr), [onde se mudam as teclas](01_jogar.md#p1-teclas), [o que faz o F3](01_jogar.md#p1-f3), [o que são os códigos do menu](01_jogar.md#p1-codigos).
- Pastas: [como está arrumado o projeto](02_pastas.md#p2-arrumacao-pergunta), [porque é que as regras não usam o pygame](02_pastas.md#p2-sem-pygame-pergunta), [para que servem os JSON](02_pastas.md#p2-json-pergunta), [um quarto minijogo](02_pastas.md#p2-quarto-minijogo).
- Tick: [o que acontece quando se carrega numa tecla](03_tick.md#p3-tecla), [o que é o passo fixo](03_tick.md#p3-passo-fixo-pergunta), [como se põe o jogo mais rápido ou mais lento](03_tick.md#p3-tick-rate), [porque é que o estado não muda](03_tick.md#p3-imutavel-pergunta).
- Ecrãs e som: [onde está o fluxo dos menus](04_ecras.md#p4-fluxo), [porque é uma máquina de estados](04_ecras.md#p4-tuplo), [como funcionam os códigos](04_ecras.md#p4-codigos), [o que é o Service Locator](04_ecras.md#p4-locator).
- Hóquei: [onde está o mapa e como se muda](05_hoquei.md#p5-mapa-pergunta), [uma pista maior](05_hoquei.md#p5-pista), [como funcionam os power-ups](05_hoquei.md#p5-powerups), [como funciona a IA](05_hoquei.md#p5-ia-pergunta).
- Pinta a arena: [onde está o mapa e como se muda](06_pinta.md#p6-mapa), [o que é a semente](06_pinta.md#p6-semente), [como funciona o A\*](06_pinta.md#p6-astar-pergunta), [como voa a bola em arco](06_pinta.md#p6-arco), [porque é que as gotas estão em arrays](06_pinta.md#p6-gotas-pergunta), [o que é o Component](06_pinta.md#p6-component).
- Petanca: [onde está o campo e como se muda](07_petanca.md#p7-mapa), [como funciona o MINIMAX](07_petanca.md#p7-minimax-pergunta), [porque é que o MCTS é o fácil](07_petanca.md#p7-facil), [o que é o MCTS](07_petanca.md#p7-mcts-pergunta), [como funciona a rede neuronal](07_petanca.md#p7-rede-pergunta).
- Rede: [o que vai por TCP e por UDP](08_rede.md#p8-tcp-udp), [como se encontra a sala sem IP](08_rede.md#p8-salas-pergunta), [quem corre o jogo](08_rede.md#p8-autoridade), [o que acontece quando se perde um datagrama](08_rede.md#p8-perda), [porque é que o lançamento da petanca vai por TCP](08_rede.md#p8-petanca).
- Física: [onde está a física e o que faz num passo](09_fisica.md#p9-fisica-pergunta), [o que é a broad phase](09_fisica.md#p9-grelha-pergunta), [o que é o SAT e onde se usa](09_fisica.md#p9-sat-pergunta), [o que é o GJK](09_fisica.md#p9-gjk-pergunta), [como se choca com o L](09_fisica.md#p9-l-pergunta).

## Matéria fora do código

O docente pode perguntar matéria dada nas aulas que não está no código. Não há onde a mostrar no projeto, por isso fica aqui, por aula. Os limites do hardware que pesaram no jogo estão em [`p02_hardware.md`](../../p02_hardware.md), e os tópicos da P11 sem código em [`p11_bibliotecas.md`](../../p11_bibliotecas.md#tópicos-da-p11-que-não-estão-no-código).

**1. Como eram os primeiros jogos, e o que mudou com o microprocessador?**

<details><summary>Resposta</summary>

O primeiro jogo digital foi uma máquina eletromecânica de demonstração, em 1940, em Nova Iorque (P2 p.2). Nos mainframes havia jogos só de texto, em FORTRAN (p.3). Com o microprocessador, a Atari 2600 guarda o jogo numa ROM, e trocar de jogo passa a ser trocar de software (p.5). Mas tinha 2K de memória e nenhum framebuffer, a memória com a imagem inteira: o jogo desenhava ao ritmo do feixe do tubo catódico.

</details>

**2. O que trouxeram o PC e a rede aos jogos?**

<details><summary>Resposta</summary>

No PC, a placa VGA dá o Mode 13h: 320 × 200 píxeis, com 256 cores (P2 p.6). Os jogos em rede começam nas BBS, passam às redes locais com o IPX, antes de o TCP/IP chegar aos PCs, e chegam à Internet com o Windows 95, que já traz o TCP/IP (p.7).

</details>

**3. Que limites voltam no telemóvel, e para onde vai a programação de jogos?**

<details><summary>Resposta</summary>

No telemóvel voltam os limites antigos: CPU e memória curtas, ecrã de baixa resolução e bateria (P2 p.9). Para o futuro, a P2 aponta, entre outros, a AR e a VR, o 5G e os jogos na nuvem (p.10).

</details>

**4. Que desafios fizeram a indústria, e onde estão no vosso jogo?**

<details><summary>Resposta</summary>

A P2 p.11 dá quatro: aproveitar todo o hardware, fazer para várias plataformas, o multijogador como sistema distribuído, e o 3D e a VR/AR. No nosso, os limites do hardware que pesaram são o tempo de um frame, o tamanho de um datagrama e a placa de som. O multijogador são dois PCs, com o anfitrião como autoridade (paragem 8). O SDL corre em vários sistemas. O 3D fica de fora: o jogo é 2D.

</details>

**5. Quais são os temas de investigação da P8?**

<details><summary>Resposta</summary>

A P8 p.21 acaba com quatro temas, uma linha cada; as explicações não vêm nos slides. Numa **digital fountain**, quem envia gera pedaços codificados sem fim, e quem recebe reconstrói o ficheiro com quaisquer pedaços que cheguem, desde que bastantes, sem pedir reenvios. Uma **tabela de hash distribuída** reparte chaves e valores pelos PCs, e qualquer PC encontra quem guarda uma chave sem servidor central. Nos **predictive state updates**, os dois lados preveem o movimento da mesma maneira, e quem envia só manda quando a previsão se afasta do que aconteceu. No **P2P**, os jogadores falam diretamente, sem servidor.

</details>

**6. Porque não usam nenhum desses temas?**

<details><summary>Resposta</summary>

Porque um dos dois PCs, o anfitrião, faz de servidor: corre a simulação e decide tudo (paragem 8). Com dois jogadores numa rede local, um servidor repartido ou a previsão do estado não acrescentavam nada. Da Pinta, a rede já manda só as casas que mudaram, como pede a P8 p.20.

</details>

**7. Que papel tiveram os jogos na investigação em IA?**

<details><summary>Resposta</summary>

A P10 p.2 dá dois marcos: o Deep Blue, da IBM, no xadrez, e o AlphaGo, da Google DeepMind, no Go. O slide não o diz, mas são da família do que fizemos na petanca: os programas de xadrez assentam no MINIMAX, e o AlphaGo juntava o MCTS a redes neuronais.

</details>

**8. Que tipos de NPC dá a P10, e porque só têm adversários?**

<details><summary>Resposta</summary>

A P10 p.5 divide os NPC em inimigos e companheiros: o inimigo joga contra o jogador, o companheiro ajuda-o. Os nossos NPC são todos adversários, porque o jogo é de dois, um contra o outro.

</details>

**9. Que usos da PCG dá a P10, e quais usam?**

<details><summary>Resposta</summary>

Três (P10 p.6): gerar ambientes, criar assets e estimar a dificuldade. Usamos o primeiro: a arena da Pinta gera-se a partir de uma semente (paragem 6). A dificuldade não se estima, porque o espelho faz a arena igual para os dois. O segundo também, mas fora do jogo: as imagens e os sons são gerados antes, por scripts em `tools/` (ADR 0055 e 0060), e o jogo só carrega os ficheiros.

</details>

**10. Que outros usos da IA nos jogos nomeia a P10?**

<details><summary>Resposta</summary>

A p.7 nomeia três, sem os explicar. Modelar a experiência do jogador: perceber, pela forma como joga, o que sente e de que gosta. Minerar dados: procurar padrões nos dados de muitos jogadores. E a narrativa interativa: uma história que muda com as escolhas do jogador. O nosso jogo não usa nenhum.

</details>

**11. O que é uma rede bayesiana, e porque não a usam?**

<details><summary>Resposta</summary>

A P10 p.15 só a nomeia. É um grafo: cada nó é uma coisa incerta, e cada seta diz o que influencia o quê, com probabilidades. Quando se observa alguma coisa, a regra de Bayes atualiza as outras: um guarda que ouve um barulho acha mais provável o jogador estar perto. Serve uma IA que não vê tudo. As nossas leem o estado exato, sem nada escondido.

</details>

**12. O que é uma API gráfica, e quais dá a P11?**

<details><summary>Resposta</summary>

É a forma de um programa pedir à placa gráfica que desenhe (P11 p.10). O DirectX, da Microsoft (p.11). O OpenGL, que corre em vários sistemas e tem shaders em GLSL, pequenos programas que correm na placa (p.12). E o Vulkan, de mais baixo nível, que o Godot e o Unity usam (p.13). No nosso jogo, o SDL esconde-as.

</details>

**13. A ficha da UC fala de vídeo. O que é, e o vosso jogo tem?**

<details><summary>Resposta</summary>

A ficha põe o vídeo entre os artefactos multimédia, mas os slides não o tratam. Um vídeo é uma sequência de imagens a um ritmo fixo, quase sempre com som. Para não pesar, o codec guarda só o que muda de uma imagem para a seguinte, com uma imagem inteira de vez em quando, o keyframe. É a ideia do chão da Pinta em rede (paragem 6, pergunta 15). O jogo não tem vídeo.

</details>

## Para saber mais

- [`docs/defesa/README.md`](../../README.md): o mapa do código, ficheiro a ficheiro, e os tópicos por aula.
- [`docs/defesa/bases.md`](../../bases.md): o Python que o código usa, do zero.
- [`docs/defesa/codigo/`](../../codigo/): cada ficheiro de código explicado quase linha a linha, com mais perguntas no fim.
