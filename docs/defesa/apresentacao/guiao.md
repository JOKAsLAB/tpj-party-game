# Apresentação da defesa: guião

Em resumo: o que dizer em cada slide, a matéria por trás, explicada do zero, e as perguntas de treino. «Dizer» é a fala, em tópicos. «Perceber» é para estudar e para as perguntas: cada termo que a fala usa, do zero, com a aula, a página do slide e onde ler mais; não se diz, a não ser que perguntem. «Perguntas» são as que o docente pode fazer, cinco por slide, do básico de cada termo ao porquê das decisões, com a resposta escondida. No fim, a matéria que pode sair e não está nos slides, também com perguntas. O que aparece em cada slide está no [`slides.md`](slides.md), ao lado.

## Antes de ensaiar

- **Tempo.** Ainda não sabemos quanto dura a apresentação: perguntem ao docente. O tempo de cada slide está no título, a ~140 palavras por minuto, com o extra dos tópicos marcados *(se houver tempo)* entre parênteses. Ao todo, ~13,8 min de fala e ~1,7 min de demos, ~15,5 min; com todos os opcionais, ~20,6 min. Cronometrem o primeiro ensaio: em voz alta, a fala pode não dar 140 palavras por minuto.
- **Se tiverem 10 min.** Sigam o plano para 10 min, no fim desta secção. Saltam os tópicos *(se houver tempo)* e as três demos, porque os slides 2, 11 e 14 têm capturas. Fica o vídeo do slide 13, porque a rede não se mostra de outra maneira. Dá ~9 min 25 s de fala e 20 s de vídeo, com ~15 s de folga para as trocas de slide e de quem fala. Se o primeiro ensaio passar dos 10 min, cortem o vídeo antes de cortar matéria.
- **Quem fala.** A combinar entre os dois. Cada um apresenta sobretudo o que o outro escreveu (`docs/ROADMAP.md`, secção Defesa), e os dois respondem sobre tudo.
- **Ordem.** A do `slides.md`. Se o deck mudar a ordem ou o que aparece num slide, sigam o deck; onde a fala diz «no slide», confirmem que ainda lá está.
- **Como se diz um conceito.** Uma frase a dizer o que é, outra a dizer onde está no nosso jogo e porquê. Os nomes dos padrões e dos algoritmos dizem-se em inglês, como nos slides das aulas. Não leiam o slide: ele tem a frase curta, e a fala explica-a.
- **Os pontos fracos.** Os «Cuidado» do `slides.md` (pontos fracos e diferenças para os slides das aulas) já estão na fala. Digam-nos antes de vos perguntarem, com a razão.
- **Números.** Digam-nos como estão no slide. A data, o PC e a ferramenta de cada medição estão no «Perceber», para as perguntas. Números de PCs ou de dias diferentes não se comparam ([README, Medições](../../../README.md#medições)).
- **Demos.** Quem não está a falar conduz o jogo. Abram-no antes de começar (`python -m party`, na raiz do repositório, com o `.venv` ativo); o F3 liga e desliga o modo de debug. Se uma demo falhar, passem à captura do slide e sigam.
- **Perguntas de treino.** Um lê a pergunta, o outro responde sem olhar, e só depois se abre a resposta (clicar em «Resposta») e se confere pela resposta e pela ligação. A resposta é o mínimo a dizer; o resto do «Perceber» fica para quando o docente insistir.

**Plano para 10 min.** Os tópicos contam-se pela ordem do «Dizer», sem os *(se houver tempo)*.

| Slide | Completo | Em 10 min | Tópicos que ficam |
|---|---|---|---|
| 1 | 16 s | 16 s | os dois |
| 2 | 40 s e 30 s de demo | 28 s | 2.º a 4.º (as regras de cada minijogo); sem demo |
| 3 | 32 s | 10 s | 1.º e 5.º; a tabela fica no ecrã |
| 4 | 57 s | 34 s | 3.º e 4.º (as setas e os pontos fracos) |
| 5 | 63 s | 63 s | todos |
| 6 | 57 s | 33 s | 1.º, 2.º e 3.º (as duas regras) |
| 7 | 43 s | 20 s | 4.º e 5.º (o Singleton e o Service Locator) |
| 8 | 60 s | 46 s | 1.º, 2.º, 3.º e 5.º (sem o Flyweight) |
| 9 | 57 s | 46 s | 1.º, 3.º e 4.º (o Subclass Sandbox e o ECS) |
| 10 | 62 s | 42 s | 1.º, 2.º e 4.º (o DFA, o State, Moore e Mealy) |
| 11 | 46 s e 30 s de demo | 29 s | 3.º e 4.º (a broad phase e o custo no hóquei); sem demo, apontem a captura do F3 |
| 12 | 60 s | 34 s | 2.º e 3.º (o SAT e o GJK) |
| 13 | 75 s e 20 s de vídeo | 46 s e 20 s de vídeo | 1.º, 2.º, 3.º e 6.º (encontrar, combinar, jogar e o silêncio) |
| 14 | 50 s e 20 s de demo | 34 s | 2.º e 3.º (o A\* e a semente); sem demo, apontem a captura do F3 |
| 15 | 71 s | 58 s | 2.º a 6.º (sem o problema de procura) |
| 16 | 40 s | 27 s | 2.º, 3.º, 4.º e o fecho |
| **Total** | 13,8 min e 1,7 min de demos | 9,4 min e 20 s de vídeo | |

## 1. Capa · ~15 s

**Dizer**

- Bom dia. Somos o Joaquim Martins e o António von Hafe.
- Apresentamos o nosso projeto de Tópicos de Programação para Jogos: um party game 2D com três minijogos, que correm todos sobre o mesmo motor, um motor nosso.

**Perceber**

- **Party game.** Um jogo para jogar com outras pessoas, feito de partidas curtas e regras simples. O nosso é para dois jogadores, cada um no seu PC, ou um jogador contra a IA: não há dois jogadores no mesmo PC ([`design.md`](../../design.md), A ideia).
- **Minijogo.** Um jogo pequeno e completo dentro do jogo maior, com as suas regras e a sua forma de ganhar. Temos três: o hóquei, a Pinta a arena e a petanca, que se escolhem no menu.
- **Motor.** O código que os três minijogos partilham e que faz o jogo andar: o ciclo que se repete 60 vezes por segundo, a leitura das teclas, a física, o desenho, os eventos e a rede. Um engine, como o Godot ou o Unity, é um motor já feito, com editor. O nosso é código nosso, sobre uma biblioteca (slide 4; [README, Arquitetura](../../../README.md#arquitetura)).
- **2D, vista de cima.** O jogo vê-se de cima, como um tabuleiro, com a câmara fixa: cada objeto tem uma posição x e y no chão. A altura (z) só existe nas bolas que voam em arco (slide 11).

**Perguntas**

1. **O que é um party game?**
   <details><summary>Resposta</summary>

   - «Um jogo para jogar com outras pessoas, feito de partidas curtas e regras simples. O nosso é para dois jogadores, cada um no seu PC, ou para um jogador contra a IA.»
   </details>

2. **O que é um minijogo, e quais são os vossos?**
   <details><summary>Resposta</summary>

   - «Um jogo pequeno e completo dentro do jogo maior, com as suas regras e a sua forma de ganhar. Temos três, que se escolhem no menu: o hóquei, a Pinta a arena e a petanca.»
   </details>

3. **Os dois jogadores jogam no mesmo PC?**
   <details><summary>Resposta</summary>

   - «Não. Cada jogador está no seu PC, e os dois jogam em rede; ou joga-se sozinho contra a IA. Não há dois jogadores no mesmo PC.»
   </details>

4. **O que quer dizer 2D, vista de cima?**
   <details><summary>Resposta</summary>

   - «O jogo vê-se de cima, como um tabuleiro, com a câmara fixa. Cada objeto tem uma posição x e y no chão. A altura, o z, só existe nas bolas que voam em arco, que vêm no slide 11.»
   </details>

5. **O que é o motor do jogo? Porque não usaram um engine, como o Godot?**
   <details><summary>Resposta</summary>

   - «O motor é o código que os três minijogos partilham e que faz o jogo andar: o ciclo de 60 vezes por segundo, as teclas, a física, o desenho, os eventos e a rede. Um engine traz isso já feito, com editor. Nós escrevemos o motor sobre uma biblioteca de base, o pygame-ce, para cada tópico da matéria estar em código nosso.»
   - Ler: [`p11_bibliotecas.md`](../p11_bibliotecas.md)
   </details>

## 2. O jogo · ~40 s (+15 s), mais 30 s de demo

**Dizer**

- São três minijogos para dois jogadores, numa arena vista de cima.
- O hóquei é em tempo real, e ganha quem marcar primeiro 5 golos.
- A Pinta a arena também é em tempo real: cada um dispara bolas de tinta que pintam o chão, e ao fim de 60 segundos ganha quem tiver mais chão pintado.
- A petanca é por turnos: lança-se a bola para ficar perto do bolim, e ganha quem chegar primeiro a 5 pontos.
- Cada minijogo joga-se contra a IA ou em rede, entre dois PCs, e no fim há revanche.
- *(se houver tempo)* Os três pilares estão em baixo: a matéria toda, sem repetir tópicos; rede e IA em todos os minijogos, com o mesmo código; e minijogos coerentes, com a mesma vista, a mesma física e os mesmos controlos.
- **Demo 1:** um pouco de hóquei contra a IA. Quem fala aponta três coisas: o disco trava aos poucos, com o atrito; a IA ora guarda a baliza, ora vai ao disco; um golo faz pulsar o número do marcador.

**Perceber**

- **Tempo real e por turnos.** Em tempo real, os dois jogam ao mesmo tempo e o jogo não espera por ninguém. Por turnos, joga um de cada vez: na petanca, lança quem não tem o ponto, até o tomar ou ficar sem bolas. Isto decide a rede: o que é em tempo real vai por UDP, e o lançamento da petanca por TCP (slide 13; [`design.md`](../../design.md)).
- **Petanca e bolim.** Cada jogador tem três bolas por ronda e lança-as de um círculo, em arco, para ficarem o mais perto possível de uma bola pequena, o bolim. No fim da ronda, pontua quem tem bolas mais perto do bolim do que a melhor do adversário ([`design.md`](../../design.md), Petanca; ADR 0045).
- **IA.** Aqui, o código que joga no lugar de uma pessoa. Uma personagem controlada pelo computador chama-se NPC (*non-player character*, P10). A nossa IA dá os mesmos comandos que o teclado (slide 6). A petanca tem três níveis de IA: fácil, médio e difícil (slide 15).
- **Em rede.** Dois PCs na mesma rede local. Quem cria a sala é o anfitrião: corre o jogo e manda o resultado ao outro, o convidado. Ninguém escreve endereços IP, porque as salas anunciam-se sozinhas (slide 13; [`p08_rede.md`](../p08_rede.md)).
- **Revanche.** No fim, joga-se outra vez o mesmo minijogo. Em rede, só se os dois disserem que sim, e é o anfitrião que junta os dois sins ([`design.md`](../../design.md), Motor).
- **Pilares.** Poucas frases que dizem o que o jogo tem de ser; cada decisão serve pelo menos uma. O primeiro vem da cadeira: o projeto existe para mostrar a matéria, e por isso cada minijogo leva tópicos diferentes (slide 3).
- **A mesma física e os mesmos controlos.** Os três minijogos usam um só módulo de física (`party/physics/`): corpos redondos com atrito e choques, e voo em arco com sombra no chão. Os controlos também são os mesmos: mover, apontar e carregar a força enquanto a tecla está premida ([`design.md`](../../design.md), O que os três partilham).
- **O que a demo mostra.** O atrito trava o disco aos poucos (leis de Newton, slide 11). A IA muda de modo, entre Defender, Atacar e Recuperar (máquina de estados, slides 10 e 14). O número que pulsa é o HUD a ouvir o evento do golo (Observer, slide 5).

**Perguntas**

1. **O que é a petanca, e o que é o bolim?**
   <details><summary>Resposta</summary>

   - «Cada jogador tem três bolas por ronda e lança-as em arco, de um círculo, para ficarem o mais perto possível de uma bola pequena, o bolim. No fim da ronda, pontua quem tem bolas mais perto do bolim do que a melhor do adversário. Ganha quem chegar primeiro a 5 pontos.»
   - Ler: [ADR 0045](../../decisoes/adr_0045_regras_da_petanca.md)
   </details>

2. **Qual é a diferença entre tempo real e por turnos, e o que muda no vosso jogo?**
   <details><summary>Resposta</summary>

   - «Em tempo real, os dois jogam ao mesmo tempo e o jogo não espera por ninguém: são o hóquei e a Pinta. Por turnos, joga um de cada vez: é a petanca. Isto decide a rede: o que é em tempo real vai por UDP, e o lançamento da petanca vai por TCP.»
   - Ler: [`p08_rede.md`](../p08_rede.md)
   </details>

3. **Como se joga em rede? Quem corre o jogo, e como se encontram os PCs?**
   <details><summary>Resposta</summary>

   - «Os dois PCs estão na mesma rede local. Quem cria a sala é o anfitrião: corre o jogo e manda o resultado ao convidado. Ninguém escreve endereços IP, porque as salas anunciam-se sozinhas. Em rede, a revanche só acontece se os dois disserem que sim, e é o anfitrião que junta os dois sins.»
   - Ler: [`p08_rede.md`](../p08_rede.md)
   </details>

4. **O que são os pilares, e porque é que o primeiro é a matéria toda?**
   <details><summary>Resposta</summary>

   - «São poucas frases que dizem o que o jogo tem de ser, e cada decisão serve pelo menos uma. O primeiro vem da cadeira: o projeto existe para mostrar a matéria, e por isso cada minijogo leva tópicos diferentes. Os outros dois são rede e IA em todos os minijogos, e minijogos coerentes entre si.»
   </details>

5. **Que matéria se vê na demo do hóquei?**
   <details><summary>Resposta</summary>

   - «O disco trava aos poucos com o atrito: são as leis de Newton, do slide 11. A IA muda de modo, entre Defender, Atacar e Recuperar: é uma máquina de estados, nos slides 10 e 14. E o número do marcador pulsa porque o HUD ouve o evento do golo: é o Observer, do slide 5.»
   </details>

## 3. A matéria pelos minijogos · ~30 s

**Dizer**

- Cada minijogo leva matéria diferente, para não repetir tópicos.
- O hóquei foi o primeiro e montou o motor, a física e a primeira máquina de estados, a da IA.
- A Pinta leva o ECS, o A*, a geração procedural e o envio pela rede só do que mudou.
- A petanca leva o GJK, o MINIMAX, o MCTS e uma rede neuronal.
- O motor serve os três, com os padrões que estão por baixo da tabela.

**Perceber**

Aqui fica cada termo da fala numa ou duas frases, para o caso de o docente perguntar logo. A explicação completa vem no slide onde o tópico se apresenta.

- **As aulas, de P2 a P11.** Cada P é um conjunto de slides da cadeira: P2 história e hardware, P3 programação orientada a objetos, P4 padrões, P5 máquinas de estados, P6 física e colisões, P7 eventos, P8 rede, P9 game engines, P10 IA, P11 engines e bibliotecas. A ficha da cadeira acrescenta a balística e a multimédia. O tópico a tópico está no fim do [`slides.md`](slides.md#cobertura-da-matéria) e no [`README.md`](../README.md) desta pasta.
- **Padrão (*design pattern*).** Uma receita com nome para um problema de organização de código que se repete. A P4 dá 15, do livro *Game Programming Patterns*, de Robert Nystrom. Slides 5 a 9.
- **Máquina de estados (FSM, *finite state machine*).** Um sistema que está sempre num de poucos estados e muda quando acontece um evento, como um semáforo. A IA do hóquei tem três: Defender, Atacar e Recuperar. Slide 10.
- **ECS (*Entity Component System*).** Em vez de um objeto por coisa, guarda-se cada característica numa lista: todas as posições numa, todas as velocidades noutra; um sistema percorre as listas. São as gotas de tinta da Pinta. Slide 9.
- **A\*.** Um algoritmo que acha o caminho mais curto numa grelha, à volta dos obstáculos, experimentando primeiro as casas que parecem mais perto do destino. É a IA da Pinta. Slide 14.
- **Geração procedural (PCG).** O computador faz o conteúdo a partir de regras e de um número, a semente; a mesma semente dá sempre o mesmo resultado. É a arena da Pinta. Slide 14.
- **Enviar só o que mudou.** O chão da Pinta tem 1200 casas; cada mensagem leva só as que mudaram de cor, e não o chão inteiro. Slide 13.
- **GJK.** Um algoritmo que calcula a distância entre duas formas convexas; distância zero quer dizer que se tocam. É a bola contra as pedras da petanca. Slide 12.
- **MINIMAX.** Uma procura que escolhe a jogada a contar com a melhor resposta do adversário. É a IA fácil e a média da petanca. Slide 15.
- **MCTS (*Monte Carlo Tree Search*).** Uma procura que experimenta jogadas, joga a ronda até ao fim ao acaso a partir de cada uma, muitas vezes, e escolhe a que dá melhor resultado. É a IA difícil da petanca. Slide 15.
- **Rede neuronal.** Uma função com muitos números ajustáveis, os pesos, que aprende com exemplos. A nossa aprende com que mira e com que força a bola chega a um ponto. Slide 15.
- **O resto da tabela** explica-se no slide onde se apresenta: Type Object, Bytecode, Prototype e Flyweight no 8; Component no 9; Moore, Mealy e DFA no 10; Newton, balística e broad phase no 11; o L côncavo, o hull, a decomposição, a deteção contínua e o SAT no 12; UDP e TCP no 13.

**Perguntas**

1. **O que é um padrão de desenho, e de onde vêm os 15 da P4?**
   <details><summary>Resposta</summary>

   - «Uma receita com nome para um problema de organização de código que se repete. Os 15 da P4 vêm do livro *Game Programming Patterns*, de Robert Nystrom. No nosso jogo, o motor usa o Game Loop, o Command, o Double Buffer, o Observer, o State e o Service Locator, e cada minijogo junta os seus.»
   - Ler: [`p04_padroes.md`](../p04_padroes.md)
   </details>

2. **O que é uma máquina de estados? Deem um exemplo do jogo.**
   <details><summary>Resposta</summary>

   - «Um sistema que está sempre num de poucos estados e muda quando acontece um evento, como um semáforo. A IA do hóquei tem três: Defender, Atacar e Recuperar. A ronda da petanca também é uma máquina de estados, um DFA.»
   - Ler: [`p05_fsm.md`, a IA do hóquei](../p05_fsm.md#fsm-de-um-npc-a-ia-do-hóquei-pp28-1627)
   </details>

3. **O que é o ECS, e onde está no jogo?**
   <details><summary>Resposta</summary>

   - «É o *Entity Component System*. Em vez de um objeto por coisa, guarda-se cada característica numa lista: todas as posições numa, todas as velocidades noutra, e um sistema percorre as listas. São as gotas de tinta da Pinta.»
   - Ler: [`p09_engines.md`, ECS](../p09_engines.md#ecs-e-data-oriented-design-as-gotas-da-pinta-pp78)
   </details>

4. **O que é o A\*, e o que é a geração procedural com semente?**
   <details><summary>Resposta</summary>

   - «O A\* acha o caminho mais curto numa grelha, à volta dos obstáculos, e experimenta primeiro as casas que parecem mais perto do destino: é a IA da Pinta. Na geração procedural, o computador faz o conteúdo a partir de regras e de um número, a semente. A mesma semente dá sempre a mesma arena da Pinta.»
   - Ler: [`p10_ia.md`, PCG](../p10_ia.md#pcg-a-arena-da-pinta-gerada-por-semente)
   </details>

5. **O que fazem o MINIMAX, o MCTS e a rede neuronal na petanca?**
   <details><summary>Resposta</summary>

   - «O MINIMAX escolhe a jogada a contar com a melhor resposta do adversário: é a IA fácil e a média. O MCTS experimenta jogadas, joga a ronda até ao fim ao acaso a partir de cada uma, muitas vezes, e escolhe a que dá melhor resultado: é a difícil. A rede neuronal aprende, com exemplos, que mira e que força levam a bola a um ponto.»
   - Ler: [`p10_ia.md`](../p10_ia.md)
   </details>

## 4. Arquitetura: pacotes e subsistemas · ~55 s (+30 s)

**Dizer**

- O motor é nosso. Usamos o pygame-ce, uma biblioteca de Python sobre o SDL, e não um engine.
- Um engine, como o Godot, traz quase tudo feito. O SDL só nos dá a janela, o teclado, o desenho 2D e o som. O resto é código nosso, porque é essa a matéria da cadeira.
- Cada seta do diagrama quer dizer que um pacote importa o outro. As setas só descem, sem ciclos: a física e a interface não sabem nada do jogo. Por isso as regras, a física e a IA correm sem pygame e testam-se sozinhas.
- Ficaram dois pontos fracos, de propósito. O Service Locator é acoplamento common, um objeto global, só para o som e as imagens. E os renderers têm acoplamento stamp: recebem o estado inteiro e usam uma parte.
- *(se houver tempo)* O resto do acoplamento é sobretudo de dados: os comandos entram no minijogo, e sai um estado. O stamp é o preço de um só contrato para todos os que leem a partida.
- *(se houver tempo)* Cada subsistema de uma engine, da P9, tem o seu sítio: o desenho nos renderers, a física no `physics`, a rede no `net`, o scene graph no `ui`.

**Perceber**

- **Engine e biblioteca de base (P11 pp.2–10).** Um engine é um programa que já traz feito quase tudo o que um jogo precisa, como uma cozinha montada: o desenho, a física, o som e um editor. A P11 compara vários, entre eles o Unity, o Unreal e o Godot. Uma biblioteca de base é uma peça só, um dos «blocos com que se constroem os engines» (P11 p.10): gráficos, input, som ou física ([`p11_bibliotecas.md`](../p11_bibliotecas.md)).
- **SDL (P11 p.14).** *Simple DirectMedia Layer*: uma biblioteca multimédia escrita em C, que corre em Windows, macOS, Linux, Android e iOS. Dá o input do teclado, do rato e dos comandos, o desenho 2D e o som. O slide diz que serve jogos 2D simples e engines feitos à medida, que é o nosso caso.
- **pygame-ce** *(fora dos slides)*. Uma biblioteca de Python que embrulha o SDL: cada chamada ao `pygame.display`, ao `pygame.event` ou ao `pygame.mixer` acaba no SDL. Usamos o pygame-ce 2.5.8, sobre o SDL 2.32. Tem a mesma origem e a mesma API do pygame e está no projeto desde o primeiro commit; a 3 dez, era o único dos dois com versão compilada para Python 3.14 no Windows ([README, Porquê PyGame e SDL](../../../README.md#porquê-pygame-e-sdl)).
- **Pacote e importar.** Em Python, um módulo é um ficheiro de código, e um pacote é uma pasta de módulos. Importar é um módulo usar o código de outro, com `import` ([`bases.md`, Módulos e imports](../bases.md#módulos-e-imports)). Os nossos pacotes são o `core`, o `physics`, o `minigames`, o `net` e o `ui`, mais a `app.py` e os ecrãs.
- **Setas que só descem, sem ciclos.** O diagrama de relações (P3 p.8) desenha caixas e setas, e uma seta diz que um módulo pode afetar o outro. Um ciclo seria A importar B e B importar A: nenhum dos dois se percebia nem se testava sem o outro. Verificámo-lo a 3 dez, lendo todos os `import` de `party/` com o módulo `ast` do Python ([README, Pacotes](../../../README.md#pacotes-dependências-e-subsistemas)).
- **A `app.py`.** É a única que conhece tudo: cria os objetos e entrega-os a quem precisa (injeção de dependências). Tem coesão temporal, porque junta o que se faz ao arrancar e ao fechar.
- **Correr sem pygame e testar sozinho.** As regras, a física e a IA são Python puro: não abrem janela nem leem teclas. Um teste, um pequeno programa que corre uma peça e confere o resultado, corre-as por isso sem ecrã. O pygame só entra na janela, no input, nos eventos, no desenho e no som ([README, Arquitetura](../../../README.md#arquitetura)).
- **Subsistemas (P9 pp.9–16).** As partes de uma engine, cada uma com uma tarefa: rendering (o desenho), física, som, scripting, IA, rede e scene graph. O README tem uma tabela com o sítio de cada um no nosso código, a coesão e o acoplamento ([`p09_engines.md`](../p09_engines.md#subsistemas-e-dependências-pp46-e-916-p3-pp79)).
- **Renderer.** O código que desenha um minijogo a partir do estado, um `renderer.py` por minijogo. Só lê o estado, nunca o muda.
- **Scene graph (P9 p.16).** Uma árvore de nós, como as pastas de um computador: cada nó guarda a posição em relação ao pai, e mexer no pai leva os filhos. Os menus, os painéis e o marcador são árvores destas (ADR 0035; [`p09_engines.md`](../p09_engines.md#scene-graph-a-interface-como-uma-árvore-de-nós-p16)).
- **Coesão (P3 pp.5–7).** Quanto cada peça faz uma só coisa. A P3 dá seis tipos, do mais desejável ao menos: funcional (uma tarefa), informacional (uns dados e as operações sobre eles), procedimental (tarefas que correm por ordem), temporal (tarefas da mesma altura), lógica (tarefas parecidas, e quem chama escolhe qual) e coincidental (sem ligação nenhuma). No nosso: o `landing_point`, que só calcula onde a bola cai, é funcional; o `PhysicsWorld`, os corpos e as operações sobre eles, é informacional; a `app.py` é temporal ([`p03_oop.md`](../p03_oop.md#coesão-pp57)).
- **Acoplamento (P3 pp.8–9).** Quanto uma peça depende de outra. Os sete tipos: content (mexe no interior de outro), control (controla o fluxo de outro, por exemplo com uma bandeira), data (passa-lhe dados), stamp (recebe uma estrutura e usa só uma parte), common (partilha uma estrutura global), external (depende de recursos de fora, como ficheiros) e message (fala por mensagens). O nosso é sobretudo data; a rede é message ([`p03_oop.md`](../p03_oop.md#acoplamento-pp89)).
- **Contrato.** O que dois pedaços de código combinam um com o outro. Aqui, o `State`: o formato que o desenho, a IA, o som e a rede leem (ADR 0008). Um contrato só para todos dá o stamp: cada leitor recebe o estado inteiro e usa a parte de que precisa.
- **Service Locator (P4 pp.36–37).** Um sítio global a que se pede um serviço, como o som, sem saber quem o fornece. Começa com um serviço nulo, mudo, e o jogo dá-lhe o verdadeiro ao arrancar. Por ser global, é acoplamento common. A diferença para um Singleton vem no slide 9.
- **Encapsulamento, abstração e herança (P3 pp.10–12).** Encapsular é esconder como um objeto está feito: o marcador vive só na base `Minigame`, e os minijogos pedem-lhe um ponto (`_award_point`) em vez de lhe mexerem. Abstrair é ficar com o que coisas diferentes têm em comum: o `Controller` (slide 6). Herdar é uma classe filha ficar com o que a mãe tem e acrescentar o seu: os três minijogos herdam da `Minigame`, e a cadeia mais funda é a dos ecrãs das salas, `Screen` → `PanelScreen` → `RoomScreen` → `HostRoomScreen` ([`p03_oop.md`](../p03_oop.md#encapsulamento-p10)).

**Perguntas**

1. **O que é o SDL, e porquê o pygame-ce?**
   <details><summary>Resposta</summary>

   - «O SDL é uma biblioteca multimédia escrita em C: dá a janela, o teclado, o desenho 2D e o som. O pygame-ce é uma biblioteca de Python que embrulha o SDL. Tem a mesma origem e a mesma API do pygame e, a 3 dez, era o único dos dois com versão compilada para Python 3.14 no Windows.»
   - Ler: [`p11_bibliotecas.md`](../p11_bibliotecas.md) · [README, Porquê PyGame e SDL](../../../README.md#porquê-pygame-e-sdl)
   </details>

2. **O que quer dizer uma seta do diagrama, e porque não há ciclos?**
   <details><summary>Resposta</summary>

   - «Cada seta quer dizer que um pacote importa o outro. As setas só descem: a física e a interface não sabem nada do jogo. Um ciclo seria A importar B e B importar A, e nenhum dos dois se percebia nem se testava sem o outro. Verificámo-lo a 3 dez, lendo todos os `import` de `party/` com o módulo `ast` do Python.»
   - Ler: [README, Pacotes](../../../README.md#pacotes-dependências-e-subsistemas)
   </details>

3. **O que ganham por as regras, a física e a IA correrem sem pygame?**
   <details><summary>Resposta</summary>

   - «São Python puro: não abrem janela nem leem teclas. Por isso um teste, um pequeno programa que corre uma peça e confere o resultado, corre-as sem ecrã. O pygame só entra na janela, no input, nos eventos, no desenho e no som.»
   - Ler: [README, Arquitetura](../../../README.md#arquitetura)
   </details>

4. **O que é acoplamento, e quais são os vossos pontos fracos?**
   <details><summary>Resposta</summary>

   - «É quanto uma peça depende de outra. O nosso é sobretudo de dados: entram comandos no minijogo e sai um estado. Os pontos fracos ficaram de propósito. O Service Locator é common, um objeto global, só para o som e as imagens. Os renderers são stamp: recebem o estado inteiro e usam uma parte, o preço de um só contrato para todos.»
   - Ler: [`p03_oop.md`, Acoplamento](../p03_oop.md#acoplamento-pp89)
   </details>

5. **O que são os subsistemas de uma engine, e onde estão no vosso código?**
   <details><summary>Resposta</summary>

   - «São as partes de uma engine, cada uma com uma tarefa; a P9 dá o desenho, a física, o som, o scripting, a IA, a rede e o scene graph. No nosso, o desenho está nos renderers, a física no `physics`, a rede no `net` e o scene graph no `ui`: uma árvore de nós, que dá os menus e o marcador.»
   - Ler: [`p09_engines.md`, Subsistemas](../p09_engines.md#subsistemas-e-dependências-pp46-e-916-p3-pp79) · [`p09_engines.md`, Scene graph](../p09_engines.md#scene-graph-a-interface-como-uma-árvore-de-nós-p16)
   </details>

## 5. O caminho de um tick · ~60 s (+15 s)

**Dizer**

- Tudo acontece num ciclo de 60 ticks por segundo. Vamos seguir uma tecla.
- O teclado transforma-a num comando, por exemplo um Move para a esquerda: é o Command.
- O game loop pede os comandos aos dois jogadores e chama o update do minijogo, que avança um passo: o Game Loop e o Update Method.
- Sai um estado novo e imutável, uma fotografia do tick. O desenho, os eventos, a IA e a rede leem-no, e nenhum o altera. O loop guarda os dois últimos, e o ecrã troca de imagem de uma vez: é o Double Buffer.
- Os eventos de jogo, como o golo, não saem da simulação. Saem da comparação do estado novo com o anterior: se o marcador subiu, houve golo. O evento vai para a fila e chega a quem o ouve no início do frame seguinte: é o Observer com a Event Queue.
- *(se houver tempo)* Quem ouve são o marcador, o fluxo e o som. E o golo ouve-se da mesma maneira no anfitrião e no convidado, que em rede só recebe estados.

**Perceber**

- **Tick e frame.** Um tick é um passo da simulação: 1/60 s de jogo, sempre do mesmo tamanho (`TICK_RATE`). Um frame é uma imagem desenhada no ecrã, ao ritmo do ecrã com vsync, ou até 120 por segundo sem ele (`MAX_FPS`, ADR 0059). Os dois não coincidem: a 120 FPS, metade dos frames não corre nenhum tick, e num frame lento correm dois ([o caminho de um tick](../README.md#o-caminho-de-um-tick)).
- **Game Loop (P4 p.24).** O ciclo ler o input, atualizar o jogo e desenhar, que se repete sem nunca esperar por uma tecla e controla o próprio ritmo. O nosso está no `run` da `app.py`: o `pygame.event.get()` devolve uma lista vazia se não houver teclas, e o jogo continua. O passo fixo vem no slide 6 ([`p04_padroes.md`](../p04_padroes.md#game-loop-p24)).
- **Update Method (P4 pp.25–26).** Cada objeto do jogo tem um método `update` que avança um passo, e o loop chama-o sem saber o que ele faz. No nosso, em dois níveis: o loop chama o `update` do minijogo, que é o da base `Minigame` e corre as regras (`_play`); o `_play` do hóquei chama o `update` de cada taco ([`p04_padroes.md`](../p04_padroes.md#update-method-pp2526)).
- **Command (P4 pp.3–7).** Um pedido feito objeto: quem pede (o teclado, a IA, a rede) fica separado de quem executa (o minijogo). Os nossos são seis: `Move`, `Aim`, `Charge`, `Release`, `Neutral` e `Undo`. São imutáveis e levam o tick: «no tick 812, o jogador quis ir para a esquerda». O comando escreve só a intenção do jogador (`PlayerIntent`), e o minijogo decide o que isso dá na física. A diferença para o slide: lá, o comando mexe na personagem ([`p04_padroes.md`](../p04_padroes.md#command-pp37)).
- **Só quando muda.** O teclado e a IA só criam um `Move` quando a direção muda. Com o D premido dez segundos, sai um `Move`, e não 600.
- **Estado imutável.** O `State` de cada tick é uma dataclass congelada: depois de feito, ninguém o pode mudar. Por isso o desenho, a IA, o som e a rede leem-no sem cuidados, e é ele que vai pela rede (ADR 0008; [`bases.md`, Dataclasses](../bases.md#dataclasses)). Fazer um novo em cada tick custa pouco: no hóquei, 712 bytes de memória temporária por tick ([README, Medições](../../../README.md#medições), 3 dez).
- **Double Buffer (P4 p.23).** Dois buffers: escreve-se no de trás enquanto se lê o da frente, e no fim trocam, para ninguém ver nada a meio. No ecrã, desenha-se numa imagem escondida, e o `pygame.display.flip()` mostra-a de uma vez. Nos estados, o loop guarda o `previous` e o `current`, e a troca é mudar duas referências. A diferença para o slide: lá, os buffers reutilizam-se; aqui, cada tick faz um estado novo ([`p04_padroes.md`](../p04_padroes.md#double-buffer-p23)).
- **Observer (P4 pp.12–14).** Quando uma coisa muda, vários interessados querem saber, e quem muda não os deve conhecer: guarda uma lista de interessados e avisa-os a todos. O nosso `GameEvents` é a forma funcional da p.14: um dicionário com uma lista de funções (handlers) por tipo de evento. O HUD ouve o golo, e o fluxo ouve o fim ([`p04_padroes.md`](../p04_padroes.md#observer-pp1214)).
- **Event Queue (P4 pp.34–35).** Separa o momento em que um pedido se envia do momento em que se processa: quem envia põe-no numa fila e volta logo, e quem processa tira-o mais tarde, pela ordem de chegada (FIFO: o primeiro a entrar é o primeiro a sair). A fila de eventos do pygame é uma Event Queue, e temos mais três: a do teclado, a da ligação TCP do lobby e a dos comandos da rede ([`p04_padroes.md`](../p04_padroes.md#event-queue-pp3435)).
- **Observer com Event Queue.** No slide do Observer, os interessados correm na hora. Aqui, o evento espera na fila e é entregue no início do frame seguinte. Com a entrega na hora, o fim da partida mudava de ecrã a meio do `update` do ecrã que o publicou.
- **Produtor, evento e handler (P7 pp.2–5).** O produtor deteta que algo aconteceu: o `MatchEvents`. O evento é o facto, com os dados de que quem ouve precisa: `GOAL_SCORED` (lugar, marcador, tick) e `MATCH_OVER` (resultado, marcador, tick). O handler é o código que reage: o `goal` do HUD, que faz pulsar o número. A P7 p.4 separa três coisas: um comando é um pedido, que o jogo pode recusar; um evento é um facto, que já aconteceu; um estado é um valor que dura ([`p07_eventos.md`](../p07_eventos.md#produtor-evento-e-handler-pp25)).
- **Event loop e entrega no frame seguinte (P7 pp.6–7 e 12–13).** Cada frame tem três fases: tratar os eventos pendentes, avançar a simulação, desenhar e esperar. A política da p.13 é esvaziar a fila uma vez, no início do frame. O golo publicado no frame 10 ouve-se no início do frame 11. O ecrã de fim aparece um frame depois do último da partida, 8 a 17 ms conforme os FPS, e não se nota ([`p07_eventos.md`](../p07_eventos.md#entrega-em-fila-e-em-que-frame-pp67-1213)).
- **Eventos próprios (P7 pp.16–20).** O `pygame.event.custom_type()` reserva um número de tipo para um evento nosso, que vai para a mesma fila das teclas. Temos dois: o golo e o fim.
- **Porque o golo sai da comparação dos estados.** Em rede, a simulação só corre no anfitrião, e o convidado só tem os estados que lhe chegam. Comparar estados funciona igual nos dois. E lê-se do marcador, que está em todos os estados seguintes, e não de um aviso que só existe no estado do tick do golo, que o convidado pode perder ([`p07_eventos.md`](../p07_eventos.md#produtor-evento-e-handler-pp25)).

**Perguntas**

1. **Qual é a diferença entre um tick e um frame?**
   <details><summary>Resposta</summary>

   - «Um tick é um passo da simulação, sempre de 1/60 s de jogo. Um frame é uma imagem desenhada no ecrã, ao ritmo do ecrã com vsync, ou até 120 por segundo sem ele. Não coincidem: a 120 FPS, metade dos frames não corre nenhum tick, e num frame lento correm dois.»
   - Ler: [o caminho de um tick](../README.md#o-caminho-de-um-tick)
   </details>

2. **O que é o padrão Command, e que comandos têm?**
   <details><summary>Resposta</summary>

   - «Um pedido feito objeto: quem pede, o teclado, a IA ou a rede, fica separado de quem executa, o minijogo. Temos seis: `Move`, `Aim`, `Charge`, `Release`, `Neutral` e `Undo`, imutáveis e com o tick. A diferença para o slide da aula: lá, o comando mexe na personagem; aqui, escreve só a intenção do jogador, e o minijogo decide o que isso dá na física.»
   - Ler: [`p04_padroes.md`, Command](../p04_padroes.md#command-pp37)
   </details>

3. **O que são o Game Loop e o Update Method?**
   <details><summary>Resposta</summary>

   - «O Game Loop é o ciclo ler o input, atualizar e desenhar, que nunca espera por uma tecla e controla o próprio ritmo: é o `run` da `app.py`. No Update Method, cada objeto tem um `update` que avança um passo, e o loop chama-o sem saber o que faz. Há dois níveis: o loop chama o `update` do minijogo, e as regras do hóquei chamam o de cada taco.»
   - Ler: [`p04_padroes.md`, Game Loop](../p04_padroes.md#game-loop-p24) · [`p04_padroes.md`, Update Method](../p04_padroes.md#update-method-pp2526)
   </details>

4. **Porque é que o estado é imutável, e onde está o Double Buffer?**
   <details><summary>Resposta</summary>

   - «O `State` é uma dataclass congelada: ninguém o muda depois de feito, e por isso o desenho, a IA e a rede leem-no sem cuidados. O Double Buffer está no ecrã, que desenha numa imagem escondida e a mostra de uma vez, e nos estados: o loop guarda o anterior e o atual. No slide, os buffers reutilizam-se; aqui, cada tick faz um estado novo.»
   - Ler: [`p04_padroes.md`, Double Buffer](../p04_padroes.md#double-buffer-p23) · [ADR 0008](../../decisoes/adr_0008_simulacao_e_estado.md)
   </details>

5. **O que são o Observer e a Event Queue, e porque é que o golo sai da comparação dos estados?**
   <details><summary>Resposta</summary>

   - «O Observer avisa uma lista de interessados quando algo muda, sem quem muda os conhecer. A Event Queue põe o pedido numa fila, para se processar mais tarde. O golo sai da comparação porque, em rede, o convidado só recebe estados: se o marcador subiu, houve golo, e isto funciona igual nos dois PCs. O evento espera na fila até ao início do frame seguinte.»
   - Ler: [`p04_padroes.md`, Observer](../p04_padroes.md#observer-pp1214) · [`p07_eventos.md`](../p07_eventos.md#produtor-evento-e-handler-pp25)
   </details>

## 6. Duas regras do motor · ~55 s (+20 s)

**Dizer**

- Primeira regra: o minijogo não sabe quem joga. O teclado, a IA e a rede dão os mesmos comandos.
- O game loop só conhece o Controller, uma abstração: qualquer coisa que dê comandos. Por isso a rede entrou como mais um controlador.
- *(se houver tempo)* O Command também dá o desfazer. Contra a IA, a tecla U desfaz o último lançamento da petanca. Um lançamento mexe na mesa toda, e não há um contrário para cada comando: por isso a simulação guarda a mesa de antes de cada lançamento e repõe-na.
- Segunda regra: o tempo do jogo não depende do ecrã. A física avança sempre em passos de 1/60 de segundo: um acumulador junta o tempo real de cada frame e corre os passos que couberem.
- Assim, o resultado é o mesmo a 30 ou a 144 FPS. O desenho interpola entre os dois últimos estados, e o movimento fica suave a qualquer ritmo de ecrã.
- E o tempo chega: um frame a 60 Hz tem 16,67 ms, e um tick do hóquei gasta cerca de 0,14 ms, menos de 1% do frame.

**Perceber**

- **Controller e abstração (P3 p.11).** Abstrair é ficar com o que coisas diferentes têm em comum, como a palavra «consola» serve para várias marcas. O teclado, as IAs e a rede só têm em comum dar comandos para um tick, e o `Controller` é isso: um contrato com um método, `poll(tick, state)`, que devolve a lista de comandos. Em Python escreve-se como um `Protocol`, que serve qualquer classe com o método certo, sem ter de herdar de nada ([`controller.md`](../codigo/party/core/controller.md); [`bases.md`, Protocol](../bases.md#protocol-contrato-sem-herança)).
- **A rede como controlador.** No anfitrião, o `NetworkController` dá ao minijogo os comandos do outro PC, tirados das mensagens da rede e filtrados pelo tick. São os mesmos objetos do teclado, e o minijogo não sabe que vieram da rede (slide 13).
- **Desfazer (P4 p.7) e Memento.** No slide, cada comando sabe desfazer-se (`undo()`), e uma pilha guarda os que correram. Na petanca isso não chega: depois de um lançamento, a física mexe nas outras bolas e no bolim, e nenhum comando sabe desfazer isso. Por isso a simulação guarda numa pilha a mesa parada de antes de cada lançamento, e o comando `Undo` pede-lhe para repor a do último lançamento do jogador; as jogadas da IA que vieram depois saem com ela. Guardar o estado para o repor é o padrão Memento, que não está nos slides. Só contra a IA, só enquanto se aponta e só na ronda em curso (ADR 0053; [`p04_padroes.md`](../p04_padroes.md#desfazer-o-último-lançamento-da-petanca-p7)).
- **Passo fixo e passo variável.** Com passo variável, cada frame multiplica as velocidades pelo tempo que passou: é simples, mas um PC lento dá passos maiores, e a física dá outro resultado (o disco atravessava paredes mais vezes). Com passo fixo, a física avança sempre em fatias iguais, de 1/60 s. O tempo conta-se em nanossegundos inteiros, 16 666 666 por tick, porque somar 1/60 em vírgula flutuante acumula erros de arredondamento (ADR 0009; [`loop.md`](../codigo/party/core/loop.md)).
- **Acumulador.** O tempo real que ainda não foi simulado. Cada frame junta-lhe o seu tempo, e o loop tira fatias de 1/60 s enquanto houver; o resto fica para o frame seguinte. Um frame mais longo do que 0,25 s, por exemplo ao arrastar a janela, conta só como 0,25 s. Em pausa, o acumulador não recebe nada ([`p04_padroes.md`](../p04_padroes.md#game-loop-p24)).
- **Espiral da morte.** Acontece quando um tick custa mais tempo real do que o tempo que simula: cada frame deixa mais tempo por simular do que o anterior, e o jogo congela. O limite de 0,25 s por frame corta-a: um PC lento demais vê o jogo abrandar, em vez de congelar.
- **Interpolação.** Desenhar entre os dois últimos estados: a posição é `previous + (current − previous) × alpha`, em que `alpha` é a fração de tick que sobrou no acumulador. Sem ela, num ecrã de 240 Hz o disco ficava parado em alguns frames e saltava noutros. O preço é ver o jogo até um tick atrás, cerca de 17 ms.
- **FPS, Hz e o tempo de um frame (P2).** FPS são as imagens que o jogo desenha por segundo; Hz são as vezes que o ecrã se refresca por segundo. A 60 Hz, cada frame tem 1000 / 60 = 16,67 ms para ficar pronto; a 240 Hz, 4,17 ms. A P2 mostra que os jogos sempre tiveram de caber no hardware; no nosso PC, o limite é o tempo de cada frame, e não a memória ([`p02_hardware.md`](../p02_hardware.md)).
- **Vsync** *(fora dos slides)*. O jogo só entrega a imagem nova quando o ecrã acaba de mostrar a anterior, e o ecrã passa a marcar o ritmo dos frames. Sem vsync, o jogo desenha até 120 FPS (ADR 0059).
- **O número do tick.** No hóquei, 139,6 a 143,2 µs: o mais rápido de 5 corridas de 10 000 ticks, medido a 3 dez no PC 1 com `python -m tools.measure_tick`, ou seja, 0,84 a 0,86% de um frame a 60 FPS. Um µs é um milionésimo de segundo, e 140 µs são 0,14 ms. Na Pinta, 93,1 a 96,0 µs; na petanca, 46,5 a 48,5 µs ([README, Medições](../../../README.md#medições)). Os 4,4 µs dos números do Game Loop, no `p04_padroes.md`, são de 1 nov, com o hóquei de então, muito mais simples: não os misturem com estes.

**Perguntas**

1. **O que é o Controller, e porque dizem que é uma abstração?**
   <details><summary>Resposta</summary>

   - «Abstrair é ficar com o que coisas diferentes têm em comum. O teclado, as IAs e a rede só têm em comum dar comandos para um tick, e o `Controller` é isso: um contrato com um método, `poll`, que devolve a lista de comandos. É um `Protocol` do Python, que serve qualquer classe com esse método. Por isso a rede entrou como mais um controlador.»
   - Ler: [`controller.md`](../codigo/party/core/controller.md) · [`bases.md`, Protocol](../bases.md#protocol-contrato-sem-herança)
   </details>

2. **Porque é que a física avança em passo fixo, e não em passo variável?**
   <details><summary>Resposta</summary>

   - «Com passo variável, cada frame multiplica as velocidades pelo tempo que passou, e um PC lento dá passos maiores: a física dá outro resultado, e o disco atravessava paredes mais vezes. Com passo fixo, a física avança sempre em fatias de 1/60 s. Um acumulador junta o tempo real de cada frame e corre os passos que couberem; o resto fica para o frame seguinte.»
   - Ler: [`loop.md`](../codigo/party/core/loop.md) · [ADR 0009](../../decisoes/adr_0009_game_loop.md)
   </details>

3. **O que é a interpolação, e que preço tem?**
   <details><summary>Resposta</summary>

   - «É desenhar entre os dois últimos estados, conforme a fração de tick que sobrou no acumulador. Sem ela, num ecrã de 240 Hz o disco ficava parado em alguns frames e saltava noutros. O preço é ver o jogo até um tick atrás, cerca de 17 ms.»
   - Ler: [`loop.md`](../codigo/party/core/loop.md)
   </details>

4. **De onde vêm os 16,67 ms e os 0,14 ms do slide?**
   <details><summary>Resposta</summary>

   - «A 60 Hz, o ecrã refresca-se 60 vezes por segundo, e cada frame tem 1000 a dividir por 60, 16,67 ms, para ficar pronto. Os 0,14 ms são o tick do hóquei: o mais rápido de 5 corridas de 10 000 ticks, medido a 3 dez no PC 1. Dá menos de 1% do frame.»
   - Ler: [README, Medições](../../../README.md#medições) · [`p02_hardware.md`](../p02_hardware.md)
   </details>

5. **Como funciona o desfazer da petanca, e porque não usaram o `undo()` do slide?**
   <details><summary>Resposta</summary>

   - «No slide, cada comando sabe desfazer-se. Na petanca não chega: um lançamento mexe nas outras bolas e no bolim, e nenhum comando sabe desfazer isso. Por isso a simulação guarda numa pilha a mesa parada de antes de cada lançamento, e o `Undo` repõe a do último lançamento do jogador. Guardar o estado para o repor é o padrão Memento, que não está nos slides.»
   - Ler: [`p04_padroes.md`, Desfazer](../p04_padroes.md#desfazer-o-último-lançamento-da-petanca-p7) · [ADR 0053](../../decisoes/adr_0053_desfazer_na_petanca.md)
   </details>

## 7. Os 15 padrões num mapa · ~45 s (+15 s)

**Dizer**

- A P4 dá 15 padrões, e usamos 14. Cada um está onde resolve um problema do nosso jogo, e a terceira coluna diz qual.
- Seis já os vimos no tick: Game Loop, Update Method, Double Buffer, Command, Observer e Event Queue.
- Os outros vêm nos slides seguintes, e o State nas máquinas de estados.
- O Singleton fica de fora, de propósito: esconde as dependências e estraga os testes.
- O Service Locator também é um ponto de acesso global. A diferença é que deixa trocar o serviço sem mexer em quem o pede: o nulo nos testes, o verdadeiro no jogo.
- *(se houver tempo)* Para achar um padrão no código, procura-se o nome: a docstring da classe ou da função que o implementa diz qual é e de que aula vem, como «Command (P4)».

**Perceber**

- **O mapa.** Uma linha por padrão da P4: o nome, onde está no nosso código e o problema que resolve ali. Os 15 são os da P4, que segue o livro *Game Programming Patterns*, de Robert Nystrom (P4 p.2). Cada padrão tem a sua secção no [`p04_padroes.md`](../p04_padroes.md), com o conceito, o código, a alternativa que ficou de lado e as perguntas.
- **Onde se explica cada um.** No slide 4, o Service Locator. No 5, o Game Loop, o Update Method, o Double Buffer, o Command, o Observer e a Event Queue. No 6, o Command outra vez, com o desfazer. No 8, o Type Object, o Bytecode, o Flyweight e o Prototype. No 9, o Subclass Sandbox, o Component e o Singleton. No 10, o State.
- **State, numa linha (P4 pp.20–22).** Um objeto muda de comportamento quando o seu estado interno muda, e parece mudar de classe. Nos nossos ecrãs, o Esc recua num menu e abre a pausa no jogo, sem um `if` sobre o ecrã que está aberto. Slide 10.
- **Singleton (P4 pp.18–19).** Uma classe que garante que só tem um objeto e dá a qualquer código acesso a ele. São duas coisas juntas: «só pode haver um» e «qualquer código lá chega». No código do slide, a classe guarda o objeto num atributo seu, o `getInstance` cria-o na primeira chamada e devolve sempre o mesmo, e criar um segundo dá erro. Porque não o usamos, e o que há no lugar dele, vem no slide 9 ([`p04_padroes.md`](../p04_padroes.md#singleton-pp1819)).
- **Ponto de acesso global.** Um objeto a que qualquer parte do código chega sem o receber de ninguém, por exemplo importando-o. É cómodo, mas quem o usa não o diz na assinatura, e um teste que lhe mexe tem de o repor à saída (P9 p.5).
- **Service Locator contra Singleton.** Os dois dão um ponto de acesso global. O Singleton junta-lhe «só pode haver um» e prende quem o usa à classe concreta. O nosso locator, o `services` de `party/core/services.py`, deixa criar outros, e os testes criam os seus. O que entrega é uma interface, uma lista de operações sem código: a `Audio`, com o `play`, e a `Images`. Quem a cumpre, o provider, troca-se com o `provide_audio` sem mexer em quem toca: o `NullAudio`, que não faz nada, por defeito e nos testes; o `MixerAudio`, que toca no mixer do pygame, no jogo; e um que anota os sons, nos testes que verificam o som do golo. Fica o custo de ser global, e por isso só tem o som e as imagens (ADR 0028 e 0060; [`p04_padroes.md`](../p04_padroes.md#service-locator-pp3637)).
- **Achar um padrão no código.** A docstring, o texto entre aspas no início de uma classe ou função, diz que padrão ou algoritmo ela implementa e de que aula vem, como `Command (P4).` Uma pesquisa pelo nome do padrão, no editor, leva ao código de cada um dos 14.

**Perguntas**

1. **O que é um Singleton?**
   <details><summary>Resposta</summary>

   - «Uma classe que garante que só tem um objeto e dá a qualquer código acesso a ele: só pode haver um, e qualquer código lá chega. No código do slide da aula, a classe guarda o objeto num atributo seu, o `getInstance` cria-o na primeira chamada e devolve sempre o mesmo, e criar um segundo dá erro.»
   - Ler: [`p04_padroes.md`, Singleton](../p04_padroes.md#singleton-pp1819)
   </details>

2. **Porque é que não usam o Singleton?**
   <details><summary>Resposta</summary>

   - «A P9 aponta o custo: qualquer sistema lhe chega, mas fica difícil saber onde estão as dependências, e isso dificulta os testes. Há objetos de que o jogo só tem um, como a sala e os eventos de jogo, mas a classe deixa criar outros: num teste, duas salas fazem de dois PCs. E chegam a quem precisa pelo construtor, com a dependência à vista.»
   - Ler: [slide 9](#9-padrões-que-organizam-o-código--55-s-25-s) · [`p04_padroes.md`, Singleton](../p04_padroes.md#singleton-pp1819)
   </details>

3. **O que é um ponto de acesso global, e que custo tem?**
   <details><summary>Resposta</summary>

   - «Um objeto a que qualquer parte do código chega sem o receber de ninguém, por exemplo importando-o. É cómodo, mas quem o usa não o diz na assinatura, e um teste que lhe mexe tem de o repor à saída. Por isso o nosso único ponto global, o Service Locator, só tem o som e as imagens.»
   </details>

4. **Qual é a diferença entre o Service Locator e o Singleton?**
   <details><summary>Resposta</summary>

   - «Os dois dão um ponto de acesso global. O Singleton junta-lhe “só pode haver um” e prende quem o usa à classe concreta. O nosso locator entrega uma interface, a `Audio`, e quem a cumpre troca-se sem mexer em quem toca: o `NullAudio`, que não faz nada, por defeito e nos testes, e o `MixerAudio`, no jogo.»
   - Ler: [`p04_padroes.md`, Service Locator](../p04_padroes.md#service-locator-pp3637)
   </details>

5. **Como se encontra no código cada padrão da tabela?**
   <details><summary>Resposta</summary>

   - «Pelo nome. A docstring de cada classe ou função que implementa um padrão ou um algoritmo diz qual é e de que aula vem, como “Command (P4).”. Uma pesquisa pelo nome do padrão, no editor, leva ao código de cada um dos 14.»
   - Ler: [`p04_padroes.md`](../p04_padroes.md)
   </details>

## 8. Padrões que põem o comportamento nos dados · ~60 s (+25 s)

**Dizer**

- Os obstáculos e os power-ups do hóquei são Type Object: cada tipo é uma entrada num JSON, e cada obstáculo só guarda onde está e aponta para o seu tipo. Um obstáculo novo é dados, sem classe nova.
- O efeito de cada power-up é Bytecode: um programa em dados, corrido por uma máquina virtual de pilha. O do boost multiplica por 1,5 a velocidade do disco.
- Na Pinta, cada disparo clona o protótipo do tipo que o jogador tem: é o Prototype.
- A tinta do chão é um Flyweight: as 1200 casas partilham um objeto por cor, e cada uma guarda só um byte. São 1,3 KiB, contra 314 KiB com um objeto por casa.
- O Type Object e o Prototype confundem-se: no primeiro, o objeto aponta para o seu tipo; no segundo, é uma cópia do exemplar, com valores seus.
- *(se houver tempo)* A máquina só tem 8 instruções, e o montador conta a pilha ao carregar: um programa que ia falhar é recusado logo, e não a meio do jogo.
- *(se houver tempo)* No desenho, cada tinta tem um ladrilho, desenhado uma vez e partilhado por todas as casas dessa cor: 4,7 KiB de píxeis, contra 1875 KiB com um por casa.

**Perceber**

- **Comportamento em dados.** O que muda de um tipo para outro (números, uma lista de passos) fica num ficheiro que o jogo lê, e o código que o usa é um só para todos os tipos. Um tipo novo é uma entrada nova no ficheiro, sem programar.
- **JSON** *(fora dos slides)*. Um formato de texto para guardar dados: listas entre `[ ]` e pares nome–valor entre `{ }`. O Python lê-o com o módulo `json`. Os nossos são o `obstacles.json` e o `powerups.json`, no hóquei, e o `shots.json`, na Pinta.
- **Type Object (P4 pp.30–31).** Em vez de uma subclasse por tipo, duas classes: a classe de tipo, em que cada objeto é um tipo, e a classe do objeto com tipo, em que cada objeto guarda uma referência para o seu tipo. O que todos os objetos de um tipo têm igual guarda-se uma vez, no tipo. No hóquei, o `ObstacleType` (o contorno, a forma, a restituição e a cor) e o `Obstacle` (o tipo, a posição e o ângulo), em `party/minigames/hockey/obstacles.py`. Os tipos são o L e a barra, e a pista tem um L e duas barras rodadas. As duas barras apontam para o mesmo `ObstacleType`, e um teste prova-o com `assertIs`. Um tipo que o ficheiro não define dá erro ao carregar, e não um choque estranho a meio do jogo. A alternativa rejeitada: uma subclasse por obstáculo (ADR 0017; [`p04_padroes.md`](../p04_padroes.md#type-object-pp3031), [`obstacles.md`](../codigo/party/minigames/hockey/obstacles.md)).
- **Restituição** *(fora dos slides)*. Quanto um choque devolve da velocidade: 1 numa bola ideal, 0 no barro ([`p06_fisica.md`](../p06_fisica.md#leis-de-newton-inércia-atrito-e-impulsos-p2)).
- **Os power-ups também são Type Object.** O `PowerUpType` guarda a cor e o programa do efeito, lidos do `powerups.json`. O power-up no gelo aponta para o seu tipo por um número, e não pelo objeto, porque vai no estado pela rede, num byte (ADR 0018).
- **Bytecode (P4 p.27).** O slide diz «Data > Code»: transformar comportamento em dados e ter uma máquina virtual que os interpreta. Uma máquina virtual (VM) é um programa que lê instruções simples, uma a uma, e as executa: um computador de brincar dentro do jogo. A nossa é de pilha, como uma pilha de pratos, em que só se mexe no de cima: cada instrução tira do topo os números de que precisa e põe lá o resultado. Fora dos slides: a VM de pilha vem do capítulo «Bytecode» do livro que a P4 segue. A alternativa rejeitada: uma função Python por power-up (ADR 0018; [`p04_padroes.md`](../p04_padroes.md#bytecode-p27), [`bytecode.md`](../codigo/party/minigames/hockey/bytecode.md)).
- **As 8 instruções e os 4 power-ups.** As instruções são o `Op`, em `party/minigames/hockey/bytecode.py`: o `PUSH` põe um número, o `MUL` multiplica os dois de cima, o `PUCK_VX` e o `PUCK_VY` põem a velocidade do disco, o `SET_PUCK_VELOCITY` escreve-a, o `HITTER` e o `RIVAL` põem o taco de quem bateu por último e o do adversário, e o `SET_PADDLE_SPEED` muda a velocidade de um taco. Os power-ups são o `boost`, que põe o disco 1,5 vezes mais rápido; o `brake`, que lhe tira metade da velocidade; o `quick`, que põe o taco de quem bateu por último 1,5 vezes mais rápido, durante 5 s ou até ao próximo serviço; e o `freeze`, que põe o taco do adversário a um quarto da velocidade, durante 3 s ou até ao próximo serviço. Os programas têm entre 4 e 7 instruções ([`powerups.md`](../codigo/party/minigames/hockey/powerups.md)).
- **O `boost`, passo a passo.** O `PUCK_VX` põe na pilha a velocidade x do disco, o `PUSH 1.5` põe 1,5, e o `MUL` tira os dois e põe o produto. O mesmo para a y. O `SET_PUCK_VELOCITY` tira os dois resultados e escreve-os no disco, e a pilha acaba vazia. A VM corre isto sem saber o que é um `boost`.
- **O montador e a porta estreita.** O montador (`assemble`) traduz os nomes para números e conta a pilha: recusa, ao carregar, um programa que tiraria de uma pilha vazia ou deixaria lá valores. Assim a VM nunca falha a meio do jogo. O programa só mexe no jogo pelo `PowerUpTarget`, que dá a velocidade do disco e a dos tacos: é a ideia das operações dadas do Subclass Sandbox (slide 9). Ficaram de fora os saltos e as condições, que nenhum efeito usa, e uma linguagem de texto com o seu parser, que dava trabalho sem acrescentar matéria.
- **Scripting (P9 p.13).** Um dos subsistemas de uma engine (slide 4). Se perguntarem onde está o nosso: nos power-ups, que são programas numa linguagem de baixo nível, de instruções, e não de alto nível como a do slide ([`p09_engines.md`](../p09_engines.md#subsistemas-e-dependências-pp46-e-916-p3-pp79)).
- **Prototype (P4 pp.15–17).** Dizer que tipos de objetos se criam com um exemplar, o protótipo, e fazer objetos novos copiando-o. A versão ingénua (p.16) tem, para cada monstro, uma classe e outra que o cria (`Ghost` e `Ghost_Spawner`). Com o padrão (p.17), cada monstro sabe copiar-se (`clone`), e há um só `Spawner`, que devolve `prototype.clone()`. Como um carimbo: para outro desenho troca-se o carimbo, e não a máquina ([`p04_padroes.md`](../p04_padroes.md#prototype-pp1517)).
- **O Prototype na Pinta.** O `Shot`, em `party/minigames/paint/shots.py`, é o protótipo de um tipo de disparo: o normal, o rápido e o largo, lidos do `shots.json` já com o tempo de voo e as direções das gotas calculados. O `clone(seat)` copia o protótipo e só lhe muda o lugar de quem atirou. O `Launcher`, o componente do disparo do jogador (slide 9), faz de `Spawner`: guarda o protótipo que o jogador tem, e cada disparo é um clone dele. O jogador troca de protótipo ao passar por uma marca no chão, e volta ao normal ao fim de uns segundos. A alternativa rejeitada: uma classe por tipo (`NormalShot`, `FastShot`, `WideShot`), que só diferiam nos números (ADR 0043; [`shots.md`](../codigo/party/minigames/paint/shots.md)).
- **Clone e cópia rasa.** O `copy.copy` faz uma cópia rasa (*shallow*): um objeto novo com os mesmos valores, e os objetos lá dentro partilhados, e não copiados. Aqui é seguro: as direções das gotas são um tuplo, que não se pode mudar, e o clone só muda o lugar, que é dele. Um teste confirma que mudar um clone não mexe no protótipo.
- **Flyweight (P4 pp.8–11).** Usar a partilha para ter muitos objetos pequenos sem gastar demais; o nome vem do boxe, o peso-mosca. Separa-se o que é igual em todos, o estado intrínseco, que fica num objeto partilhado, do que muda de um para outro, o estado extrínseco, que cada um guarda. Na floresta do slide (p.10), as árvores partilham a malha e as texturas e guardam só a posição; no terreno (p.11), cada casa aponta para um de três objetos `Terrain` ([`p04_padroes.md`](../p04_padroes.md#flyweight-pp811)).
- **O Flyweight na Pinta.** O `Ink`, em `party/minigames/paint/state.py`, é o intrínseco de uma tinta: o byte que a representa e o lugar a que conta (`owner`, ou `None` no chão limpo). Há três, na tabela `INKS`: o chão limpo e a tinta de cada jogador. O chão são 1200 bytes, e cada byte é o índice do seu `Ink` na tabela: uma referência de 1 byte, que é o que vai pela rede. O extrínseco é a posição da casa, que vem do lugar dela na grelha. No desenho, cada tinta tem um ladrilho de 20 × 20 píxeis, desenhado uma vez, que todas as casas dessa tinta usam (ADR 0042; [`state.md`](../codigo/party/minigames/paint/state.md)).
- **Porque o `Ink` é imutável.** É `frozen`, porque é partilhado: mudar um mudava todas as casas que apontam para ele.
- **Os números do Flyweight.** Medidos a 30 nov, no PC do António, com `python -m tools.measure_floor`, duas corridas. Objetos: 314 KiB com um `Ink` por casa, 9,7 KiB com uma lista de referências a três, 1,3 KiB com os bytes do jogo. Píxeis: 1875 KiB com um ladrilho por casa, 4,7 KiB com três. Desenhar o chão inteiro com salpicos: 5,3 a 5,5 ms sem partilha, 2,2 ms com o ladrilho partilhado. Um KiB são 1024 bytes ([`p04_padroes.md`](../p04_padroes.md#flyweight-pp811); [README, Medições](../../../README.md#medições)).
- **Type Object, Prototype e Flyweight.** Os três partilham dados entre muitos objetos, e por isso confundem-se. O Type Object (p.30) quer tipos em dados, sem classes novas: cada objeto aponta para o seu tipo. O Prototype (p.15) faz objetos novos copiando um exemplar: a cópia é um objeto seu e pode mudar valores, como o lugar da bola. O Flyweight (p.8) quer poupar memória com milhares de objetos iguais: o que é comum fica num só objeto, imutável.

**Perguntas**

1. **O que é o Type Object, e onde o usam?**
   <details><summary>Resposta</summary>

   - «Em vez de uma subclasse por tipo, duas classes: a do tipo e a do objeto, que guarda uma referência para o seu tipo. No hóquei, o `ObstacleType` guarda o contorno, a restituição e a cor, e o `Obstacle` só o tipo, a posição e o ângulo. As duas barras da pista apontam para o mesmo tipo. Um obstáculo novo é uma entrada no JSON, sem classe nova.»
   - Ler: [`p04_padroes.md`, Type Object](../p04_padroes.md#type-object-pp3031) · [ADR 0017](../../decisoes/adr_0017_obstaculos_em_json.md)
   </details>

2. **O que é o Bytecode? Expliquem o programa do `boost` que está no slide.**
   <details><summary>Resposta</summary>

   - «É pôr o comportamento em dados e ter uma máquina virtual que os interpreta. A nossa é de pilha: cada instrução tira do topo os números de que precisa e põe lá o resultado. No `boost`, o `PUCK_VX` põe a velocidade x do disco, o `PUSH` põe 1,5 e o `MUL` multiplica os dois; o mesmo para a y, e o `SET_PUCK_VELOCITY` escreve as duas no disco.»
   - Ler: [`p04_padroes.md`, Bytecode](../p04_padroes.md#bytecode-p27) · [`bytecode.md`](../codigo/party/minigames/hockey/bytecode.md)
   </details>

3. **O que é o Prototype, e como o usam na Pinta?**
   <details><summary>Resposta</summary>

   - «É fazer objetos novos copiando um exemplar, o protótipo. Na Pinta, o `Shot` é o protótipo de um tipo de disparo: o normal, o rápido e o largo, lidos do `shots.json`. O `clone` copia-o e só muda o lugar de quem atirou, e o `Launcher` do jogador guarda o protótipo em uso. A alternativa era uma classe por tipo de disparo, que só diferiam nos números.»
   - Ler: [`p04_padroes.md`, Prototype](../p04_padroes.md#prototype-pp1517) · [ADR 0043](../../decisoes/adr_0043_disparos_prototype.md)
   </details>

4. **O que é o Flyweight, e quanto poupa no chão da Pinta?**
   <details><summary>Resposta</summary>

   - «É partilhar para ter muitos objetos pequenos sem gastar demais. O que é igual em todos, o estado intrínseco, fica num objeto partilhado; o que muda, o extrínseco, cada um guarda. Na Pinta há três objetos de tinta, e cada uma das 1200 casas guarda só um byte, o índice da sua tinta. São 1,3 KiB, contra 314 KiB com um objeto por casa, medidos a 30 nov.»
   - Ler: [`p04_padroes.md`, Flyweight](../p04_padroes.md#flyweight-pp811) · [ADR 0042](../../decisoes/adr_0042_tinta_flyweight.md)
   </details>

5. **O Type Object, o Prototype e o Flyweight parecem o mesmo. Qual é a diferença?**
   <details><summary>Resposta</summary>

   - «Os três partilham dados entre muitos objetos. O Type Object quer tipos em dados, sem classes novas: cada objeto aponta para o seu tipo. O Prototype faz objetos novos copiando um exemplar, e a cópia é sua e pode mudar valores, como o lugar de quem atirou. O Flyweight quer poupar memória com milhares de objetos iguais: o comum fica num só objeto, imutável.»
   </details>

## 9. Padrões que organizam o código · ~55 s (+25 s)

**Dizer**

- Os minijogos herdam da base `Minigame`, um Subclass Sandbox: a base dá a física, os eventos e o marcador, e cada minijogo escreve só as regras de um tick.
- O jogador da Pinta é feito de componentes: movimento, pontaria e disparo.
- As gotas de tinta são um ECS: cada gota é um índice, cada campo um array, e os sistemas correm sobre todas. No Component, cada peça tem dados e código; aqui, os componentes são só dados.
- Com 10 000 gotas, gastam 49 bytes cada, contra 414 com sprites, e correm 8 vezes mais depressa. Mas, em Python, o ECS perde em tempo para objetos simples, 5,2 contra 2,8 ms, porque cada leitura de um array cria um número novo.
- O som e as imagens pedem-se ao Service Locator, e não há nenhum Singleton.
- *(se houver tempo)* Se a forma de tratar a física, os eventos ou o marcador mudar, muda a base, e não os três minijogos.
- *(se houver tempo)* A P9 dá três formas de ligar as partes de uma engine: atores com componentes, Singletons e middleware. O ator com componentes é o jogador da Pinta, e o middleware são os eventos de jogo, onde o HUD, o fluxo e o som se inscrevem.

**Perceber**

- **Subclass Sandbox (P4 pp.28–29).** Uma classe base com um método abstrato, o método sandbox, e várias operações dadas, protegidas, para as subclasses. Cada subclasse escreve o método sandbox só com essas operações, e só a base fala com os sistemas do motor. Como uma caixa de areia: a subclasse brinca à vontade, mas só com os brinquedos que a base lá pôs. No slide (p.29), a base é `Superpower`, o sandbox é `activate()` e as operações são `move()` e `play_sound()` ([`p04_padroes.md`](../p04_padroes.md#subclass-sandbox-pp2829)).
- **Método abstrato e protegido.** Um método abstrato só tem o nome na base, e cada subclasse tem de o escrever; a base sozinha não se pode criar. Protegido (*protected*) quer dizer «para as subclasses», e em Python marca-se com um `_` à frente do nome ([`bases.md`, Herança e classes abstratas](../bases.md#herança-e-classes-abstratas)).
- **A nossa base.** O `Minigame`, em `party/core/minigame.py`. O método sandbox é o `_play`, as regras de um tick. As operações dadas são oito: `_add_body`, `_remove_body`, `_step_physics` e `_landings`, para a física; `_emit`, para os eventos; `_award_point` e `_set_score`, para o marcador; e `_end_match`, para acabar a partida. O `update` da base, que o loop chama, só corre o `_play` enquanto a partida não acabou. A base acaba-a por pontos, no hóquei e na petanca, ou quando o minijogo chama o `_end_match`, como a Pinta aos 60 s. O `update` e as operações são `@final`: o Pyright, o verificador de tipos, recusa um minijogo que os redefina ([`minigame.md`](../codigo/party/core/minigame.md)).
- **As diferenças para o slide e o que ficou de fora.** A nossa base não desenha nem toca sons: o minijogo é uma simulação pura, e em rede o outro PC desenha e toca a partir do estado (ADR 0008). A herança tem uma só camada, `Minigame` → minijogo, longe das cadeias de herança de que a P9 p.8 fala. O risco do padrão é a base crescer, porque junta as operações de todas as subclasses; por isso uma operação só entra quando um minijogo a usa. Ficou de fora a composição, com um objeto de partida dentro de cada minijogo, que deixava o padrão sem casa no projeto (ADR 0021).
- **Sandbox e Template Method** *(fora dos slides)*. No Template Method, do livro da Gang of Four, a base tem o algoritmo e a filha preenche um passo. O `update` a chamar o `_play`, sozinho, seria isso. O que faz disto um Sandbox é que, dentro do `_play`, o minijogo só chega aos sistemas pelas operações da base.
- **Component (P4 pp.32–33).** Deixar uma entidade estender-se por vários domínios, como a física e o desenho, sem prender os domínios uns aos outros. Como um telemóvel: a câmara, a bateria e o ecrã são peças à parte, e trocar a câmara não mexe na bateria. No slide (p.33), um `GameObject` tem um `_input`, um `_physics` e um `_graphics`, e o seu `update` chama o de cada um, por ordem ([`p04_padroes.md`](../p04_padroes.md#component-pp3233)).
- **O Component na Pinta.** O jogador, o `Painter` de `party/minigames/paint/player.py`, tem o corpo da física e três componentes: o `Movement` põe a velocidade do corpo e mantém-no na arena, o `Aim` roda a pontaria, e o `Launcher` trata da carga, do intervalo entre disparos e do protótipo (slide 8). O `update` do `Painter` passa a intenção do jogador a cada um, por ordem. Os três não se conhecem, e cada um tem os seus testes. Não há componente de desenho, porque a simulação nunca desenha, nem de input, porque a intenção que os comandos escrevem já é o input. O tick da Pinta ficou dentro do ruído: 92–93 µs antes, 93–95 µs depois (ADR 0041; [`player.md`](../codigo/party/minigames/paint/player.md)).
- **Actor e as duas maneiras de o fazer (P9 pp.7–8).** Cada coisa que existe no jogo é uma entidade, a que a P9 chama actor. Numa hierarquia de classes, cada entidade é um objeto com dados e código, e as classes herdam umas das outras, com o *diamond problem* (uma classe que herda de duas que herdam da mesma) e as cadeias sem fim. No ECS (*Entity Component System*), a entidade não tem código: tem componentes, que são só dados, e o trabalho é feito por sistemas, que correm sobre os componentes de todas as entidades. Como uma pauta por disciplina, em vez de uma ficha por aluno ([`p09_engines.md`](../p09_engines.md#ecs-e-data-oriented-design-as-gotas-da-pinta-pp78)).
- **O ECS nas gotas.** A `Drops`, em `party/minigames/paint/drops.py`, guarda os componentes de todas as gotas no ar, um array por campo: `seat`, `x`, `y`, `z`, `vx`, `vy` e `vz`. A gota 3 é o índice 3 de todos os arrays. Os sistemas são duas funções: o `fly`, o voo em arco, e o `land`, que pinta e tira a gota que chegou ao chão. Os arrays fazem-se uma vez, com lugar para 16 gotas, e uma gota que sai troca com a última, por isso nenhum tick cria objetos. As bolas e os jogadores ficam como corpos da física, porque são poucos e chocam (ADR 0040; [`drops.md`](../codigo/party/minigames/paint/drops.md)).
- **Array.** O `array` da biblioteca padrão guarda números seguidos na memória, 8 bytes por `double`, sem um objeto por número.
- **Componentes no Component e no ECS.** No Component, cada componente é um objeto com dados e código, e a entidade continua a ser um objeto. No ECS, a entidade é só um número, os componentes são só dados, e o código está nos sistemas. A Pinta tem os dois.
- **Data oriented design e cache (P9 p.8).** Arrumar os dados pela forma como o código os lê: os campos iguais de todas as entidades seguidos na memória. A cache é a memória pequena e rápida ao lado do processador; com os dados seguidos, o processador lê-os de enfiada e falha menos a cache. O slide diz que o ECS encaixa bem nesta ideia.
- **Porque perde em tempo em Python** *(fora dos slides)*. Em C ou C++, o data oriented design é o que dá velocidade ao ECS. Em Python, cada número lido de um array passa a ser um objeto `float` novo, e esse trabalho do interpretador pesa mais do que a cache. Num objeto simples, o `float` já existe. O NumPy, que faz as contas sobre o array inteiro em C, ganhava de longe, mas era uma dependência nova, e o grupo preferiu Python puro.
- **Os sprites da comparação.** A maneira habitual do pygame: um objeto `pygame.sprite.Sprite` por gota, guardado num `Group`, que os guarda num dicionário. O que é um sprite vem no slide 16.
- **Os números do ECS.** Medidos a 30 nov, no PC do António, com `python -m tools.measure_drops`, o mais rápido de 3, com as gotas sempre no ar. Com 10 000 gotas: 5,2 ms por tick com o ECS, 41 ms com sprites e 2,8 ms com objetos simples; 49, 414 e 97 bytes por gota. Os 49 bytes são 6 `double` e 1 byte, sem nada à volta. No jogo, com as 18 gotas que cabiam quando se mediu (hoje 16), a diferença para os objetos é de cerca de 4 µs por tick, 0,03% de um frame ([README, Medições](../../../README.md#medições)).
- **O Service Locator e o serviço nulo.** Explicados nos slides 4 e 7. O serviço nulo (`NullAudio`, `NullImages`) não faz nada: pedir o serviço nunca dá `None`, e num PC sem placa de som o jogo corre mudo em vez de parar. Vem do livro que a P4 segue, e não dos slides (ADR 0055).
- **Porque não há Singletons (P9 p.5).** A P9 p.5 aponta o custo: qualquer sistema chega aos dados de um Singleton, mas fica difícil saber onde estão as dependências, e isso dificulta os testes unitários. Há objetos de que o jogo só tem um, a sala (`RoomSession`), os eventos de jogo (`GameEvents`) e o locator, mas a classe deixa criar outros, e os testes criam: duas salas no mesmo teste fazem de dois PCs, o que um Singleton não deixava. A sala e os eventos chegam a quem precisa pelo construtor, e a dependência fica à vista na assinatura (ADR 0028; [`p04_padroes.md`](../p04_padroes.md#singleton-pp1819)).
- **As três formas de ligar os subsistemas (P9 pp.4–6).** Atores com componentes: o jogador da Pinta. Singletons que todos leem: nenhum, e o locator é o único ponto global. Middleware, a que cada parte se inscreve (p.6): os eventos de jogo, o `GameEvents`, onde o HUD, o fluxo e o som se inscrevem (ADR 0033; [`p09_engines.md`](../p09_engines.md#subsistemas-e-dependências-pp46-e-916-p3-pp79)).

**Perguntas**

1. **O que é o Subclass Sandbox, e onde está?**
   <details><summary>Resposta</summary>

   - «Uma base com um método abstrato, o sandbox, e operações protegidas que as subclasses usam; só a base fala com os sistemas do motor. A nossa é a `Minigame`: o sandbox é o `_play`, as regras de um tick, e as oito operações dão a física, os eventos, o marcador e o fim da partida. Se a física ou o marcador mudarem, muda a base, e não os três minijogos.»
   - Ler: [`p04_padroes.md`, Subclass Sandbox](../p04_padroes.md#subclass-sandbox-pp2829) · [`minigame.md`](../codigo/party/core/minigame.md)
   </details>

2. **O que é o Component, e como é o jogador da Pinta?**
   <details><summary>Resposta</summary>

   - «É deixar uma entidade estender-se por vários domínios sem prender os domínios uns aos outros. O jogador da Pinta tem o corpo da física e três componentes: o `Movement`, o `Aim` e o `Launcher`. O `update` do jogador passa a intenção a cada um, por ordem. Os três não se conhecem, e cada um tem os seus testes.»
   - Ler: [`p04_padroes.md`, Component](../p04_padroes.md#component-pp3233) · [ADR 0041](../../decisoes/adr_0041_jogador_com_componentes.md)
   </details>

3. **A Pinta tem Component e ECS. Qual é a diferença?**
   <details><summary>Resposta</summary>

   - «No Component, cada componente é um objeto com dados e código, e a entidade continua a ser um objeto. No ECS, a entidade é só um número, os componentes são só dados, e o código está nos sistemas. Nas gotas, cada gota é um índice, cada campo um array, e dois sistemas, o `fly` e o `land`, correm sobre todas.»
   - Ler: [`p09_engines.md`, ECS](../p09_engines.md#ecs-e-data-oriented-design-as-gotas-da-pinta-pp78) · [ADR 0040](../../decisoes/adr_0040_gotas_em_ecs.md)
   </details>

4. **Porque é que o ECS perde em tempo para objetos simples?**
   <details><summary>Resposta</summary>

   - «Em C ou C++, o ECS ganha porque os dados seguidos na memória falham menos a cache, a memória rápida ao lado do processador. Em Python, cada número lido de um array passa a ser um objeto `float` novo, e esse trabalho pesa mais do que a cache. Com 10 000 gotas, um tick gasta 5,2 ms com o ECS, 2,8 com objetos simples e 41 com sprites.»
   - Ler: [README, Medições](../../../README.md#medições)
   </details>

5. **Que formas dá a P9 para ligar as partes de uma engine, e quais usam?**
   <details><summary>Resposta</summary>

   - «Três: atores com componentes, Singletons que todos leem e middleware, a que cada parte se inscreve. O ator com componentes é o jogador da Pinta. Singletons não há, e o locator é o único ponto global. O middleware são os eventos de jogo, o `GameEvents`, onde o HUD, o fluxo e o som se inscrevem.»
   - Ler: [`p09_engines.md`, Subsistemas](../p09_engines.md#subsistemas-e-dependências-pp46-e-916-p3-pp79) · [ADR 0033](../../decisoes/adr_0033_eventos_de_jogo.md)
   </details>

## 10. Máquinas de estados · ~60 s (+20 s)

**Dizer**

- O fluxo do jogo é um DFA: 14 ecrãs, 17 acontecimentos e uma tabela de (estado, evento) para o próximo estado. Sem regra, fica, e assim cada par tem resultado.
- Cada ecrã é um objeto: é o State. A tabela diz para onde se vai, e o objeto o que se faz.
- Os códigos do menu, coral, cobre e ciano, são um NDFA: depois do C, a máquina guarda o conjunto dos estados possíveis, até uma letra os separar.
- A IA do hóquei é Moore: o que o taco faz depende só do estado. O som é a única saída de Mealy: de Recuperar para Defender, chegar a casa é silêncio, e um remate toca o alarme: o mesmo estado de chegada, com sons diferentes.
- A ronda da petanca também é um DFA, mas sem tabela, e o desenho depende só da fase: é Moore.
- *(se houver tempo)* No fluxo há 238 pares (estado, evento): 51 regras na tabela e 187 laços, e os testes verificam os 238.
- *(se houver tempo)* O estado inicial dos códigos volta sempre a si próprio, por isso um código pode começar em qualquer letra: «cocoral» é reconhecido.

**Perceber**

- **Máquina de estados (P5 pp.2–5).** Algo que está sempre num de poucos modos com nome, os estados, como uma porta Fechada ou Aberta. Um evento é algo que acontece («abrir»), uma transição muda de estado, e uma ação faz trabalho, como tocar um som. Há sempre um só estado atual, e isso evita combinações impossíveis de flags, como «parado» e «a andar» ao mesmo tempo (p.5) ([`p05_fsm.md`](../p05_fsm.md#fsm-de-um-npc-a-ia-do-hóquei-pp28-1627)).
- **O 5-tuplo (P5 p.7).** A definição formal: Q, os estados; Σ, o alfabeto, as entradas possíveis; δ, a função de transição, que dá o próximo estado a partir do estado e da entrada; q₀, o estado inicial; F, os estados de aceitação. O F só faz sentido num reconhecedor, uma máquina que lê uma palavra e diz se a aceita.
- **DFA e laço (P5 p.8).** *Deterministic finite automaton*: cada par (estado, entrada) tem exatamente um próximo estado. Um laço é uma regra que fica no mesmo estado. Num jogo, escreve-se com «sem regra, fica», o `dict.get` com o estado atual por omissão (p.17).
- **O fluxo como DFA.** Em `party/core/flow.py`. Q é o `ScreenId`, com 14 estados: menu principal, escolher minijogo, escolher modo, criar sala, procurar sala, a entrar, lobby, jogo, pausa, fim, partida em rede, menu por cima, fim em rede e saída. Σ é o `FlowEvent`, com 17: jogar, escolheu, contra a IA, criar sala, procurar sala, escolheu uma sala, os dois conhecem-se, a partida começou, a sala acabou, sair da sala, voltar, perdeu o foco, a partida acabou, continuar, revanche, menu principal e sair. δ é a tabela `TRANSITIONS`, e q₀ é o menu principal. O F não se aplica: a saída é um estado terminal, sem regras que saiam dele, e não de aceitação (p.7). São 14 × 17 = 238 pares, 51 regras e 187 laços, e os testes verificam os 238 (ADR 0024; [`p05_fsm.md`](../p05_fsm.md#o-fluxo-do-jogo-um-dfa-com-objetos-de-estado-pp710-1624), [`flow.md`](../codigo/party/core/flow.md)).
- **Tabela e objetos de estado (P5 pp.16–24).** A P5 dá duas formas de escrever uma FSM: um dicionário de transições, (estado, evento) → próximo estado, ou objetos de estado com `enter`, `update` e `exit`. O fluxo junta as duas: a tabela diz para onde se vai, e o objeto de cada ecrã diz o que se faz lá. Um só sítio muda o estado, o `_change` (p.22): corre o `exit` do ecrã antigo, troca e corre o `enter` do novo, e num laço não corre nada. O `enter` corre uma vez ao entrar, o `update` em cada tick e o `exit` uma vez ao sair (p.19).
- **State (P4 pp.20–22).** Um objeto muda de comportamento quando muda o estado interno, e parece mudar de classe. Os ecrãs, em `party/screens.py`, têm todos os mesmos métodos, e a janela entrega cada tecla ao ecrã aberto sem perguntar qual é: o Esc volta um ecrã num menu, abre a pausa no jogo e volta ao jogo na pausa. Ficaram de fora o `if/elif` da p.22, com um ramo por ecrã em cada método, e cada estado devolver o seguinte, como no livro, que espalhava as transições pelas classes: os nossos dizem o que aconteceu, e a tabela decide ([`p04_padroes.md`](../p04_padroes.md#state-pp2022), [`screens.md`](../codigo/party/screens.md)).
- **NDFA (P5 pp.11–13).** *Nondeterministic finite automaton*: um par (estado, símbolo) pode ter zero, um ou vários próximos estados, e cada célula da tabela é um conjunto (p.12). Corre-se por simulação: guarda-se o conjunto dos estados onde a máquina pode estar, e cada símbolo leva-os todos pela tabela; o conjunto novo é a união de onde vão. Aceita se pelo menos um caminho chega a um estado do F. Como ouvir alguém soletrar: depois do C e do O, ainda pode ser CORAL ou COBRE, e só se deita uma hipótese fora quando chega a letra que a contradiz ([`p05_fsm.md`](../p05_fsm.md#os-códigos-do-menu-um-ndfa-simulado-com-um-conjunto-de-estados-pp1113)).
- **Os códigos do menu.** Em `party/core/codes.py`, o `CodeRecogniser`. Σ são as 26 letras e um `?` para qualquer outra tecla: 27 símbolos. Q são o q₀ e um estado por letra certa de cada código: 1 + 3 × 5 = 16. F são os três estados com o código todo escrito; aqui o F aplica-se, porque a máquina reconhece palavras. A tabela tem 39 entradas, e nunca há mais de 4 estados ativos, o que acontece logo a seguir a um C. O traço de «cob»: {q₀}, depois {q₀, coral:1, cobre:1, ciano:1}, depois {q₀, coral:2, cobre:2}, depois {q₀, cobre:3}. Um código reconhecido troca as cores da Pinta, só neste PC (ADR 0061; [`codes.md`](../codigo/party/core/codes.md)).
- **Porque um NDFA, e não um DFA.** Com os prefixos partilhados numa árvore (uma *trie*), a máquina era um DFA, mas, quando uma letra falha, tinha de recomeçar à mão e não sabia recomeçar a meio: em «cocoral», o segundo C estragava o «co». No NDFA, o q₀ tem um laço em todos os símbolos e começa um caminho novo em cada letra. Fora dos slides: qualquer NDFA tem um DFA equivalente, em que cada estado é um conjunto de estados do NDFA (a construção dos subconjuntos), e a simulação faz isso à medida.
- **A IA do hóquei como FSM (P5 pp.2–8, 16–27).** Em `party/minigames/hockey/ai.py`. Q = {Defender, Atacar, Recuperar}; Σ = {remate, disco a ir-se, disco ao alcance, em casa}; q₀ = Defender; δ é a tabela `TRANSITIONS`, com 7 regras. Os eventos leem-se do estado do jogo em cada tick, por uma prioridade fixa (p.26): remate, disco a ir-se, disco ao alcance e em casa; fica o primeiro com regra no estado atual. O laço Defender → Defender faz o remate ganhar aos outros. A IA usa só a tabela, sem objetos de estado, porque os três estados só mudam o alvo do taco (ADR 0019; [`ai.md`](../codigo/party/minigames/hockey/ai.md)).
- **Moore e Mealy (P5 pp.14–15).** Moore: a saída depende só do estado, saída = g(estado). Mealy: depende do estado e da entrada, saída = g(estado, entrada), como a porta trancada da p.15, que toca um som quando alguém tenta abrir uma porta fechada ([`p05_fsm.md`](../p05_fsm.md#moore-e-mealy-pp1415)).
- **Moore e Mealy na IA.** Moore: o `_aim` escolhe o comportamento só pelo modo (Defender guarda a linha, Atacar remata ao poste livre, Recuperar volta a casa). O alvo lê o disco e os tacos, mas não o evento, que é a entrada da máquina: entrar em Defender por «remate» ou por «em casa» dá a mesma regra. Mealy: o som, numa segunda tabela, `OUTPUTS`, a função de saída λ, com a mesma chave de δ, (modo, evento). A prova está em Recuperar → Defender: por «em casa», silêncio; por «remate», o alarme. As entradas em Atacar tocam todas o mesmo som e, sozinhas, também se faziam com Moore; se o júri apontar para elas, responde-se com o alarme. Um teste prova-o, o `MealyOutputTest` (ADR 0056).
- **O alvo já se chamou Mealy.** Na #12, o alvo do Defender passou a Mealy, porque muda com o disco sem o modo mudar. Na #159 voltou a Moore, e é o certo: o disco é um dado que a regra do modo lê, e não a entrada da máquina.
- **A ronda da petanca (P5 pp.7–8, 14–15).** Em `party/minigames/petanque/`. Q = {AIMING, a apontar; MOVING, a rolar; ROUND_OVER, fim da ronda}, e q₀ = AIMING. As entradas são condições que a simulação verifica em cada tick: largou a bola, está tudo parado, a pausa acabou. Há quatro regras: AIMING → MOVING ao largar; MOVING → AIMING quando tudo para, com o bolim dentro e ainda com bolas; MOVING → ROUND_OVER quando tudo para sem bolas ou com o bolim fora; ROUND_OVER → AIMING quando a pausa acaba. Não tem tabela porque cada transição faz trabalho diferente (lançar, passar a vez, dar os pontos, arrumar a ronda), e uma tabela só daria o estado seguinte. É Moore: a mira só se desenha na AIMING, e o anel dos pontos só na ROUND_OVER. Mealy não há: o evento do lançamento só servia o som, que saiu na Simplificação (ADR 0045 e 0062; [`p05_fsm.md`](../p05_fsm.md#a-ronda-da-petanca-um-dfa-de-três-estados-pp78-1415)).
- **Porque cada máquina está escrita de outra maneira.** O fluxo usa a tabela e os objetos, porque os ecrãs fazem coisas muito diferentes. A IA do hóquei usa só a tabela, porque os estados só mudam o alvo. A ronda usa só `if`, porque as quatro transições fazem trabalho próprio. Os códigos usam uma tabela de conjuntos, montada a partir da lista dos códigos. Uma FSM hierárquica, com superestados (p.36), ficou de fora: com catorze estados, os das salas não partilham regras que um superestado poupasse.

**Perguntas**

1. **O que é o 5-tuplo de uma máquina de estados? Apliquem-no à IA do hóquei.**
   <details><summary>Resposta</summary>

   - «É a definição formal: Q, os estados; Σ, as entradas; δ, a função de transição; q0, o estado inicial; F, os estados de aceitação. Na IA do hóquei, Q são Defender, Atacar e Recuperar; Σ são remate, disco a ir-se, disco ao alcance e em casa; q0 é Defender; e δ é uma tabela com 7 regras. O F não se aplica, porque a IA não reconhece palavras.»
   - Ler: [`p05_fsm.md`, a IA do hóquei](../p05_fsm.md#fsm-de-um-npc-a-ia-do-hóquei-pp28-1627) · [ADR 0019](../../decisoes/adr_0019_ia_com_fsm.md)
   </details>

2. **O que é um DFA, e onde os têm?**
   <details><summary>Resposta</summary>

   - «Num DFA, cada par (estado, entrada) tem exatamente um próximo estado. O fluxo é um: 14 ecrãs, 17 eventos e a tabela `TRANSITIONS`; o que não tem regra fica, num laço, e assim os 238 pares têm resultado. A ronda da petanca também é um DFA, de três estados, mas sem tabela, porque cada transição faz trabalho diferente, e uma tabela só daria o estado seguinte.»
   - Ler: [`p05_fsm.md`, o fluxo](../p05_fsm.md#o-fluxo-do-jogo-um-dfa-com-objetos-de-estado-pp710-1624) · [`p05_fsm.md`, a ronda](../p05_fsm.md#a-ronda-da-petanca-um-dfa-de-três-estados-pp78-1415)
   </details>

3. **Onde está o padrão State, e o que fica na tabela e o que fica no objeto?**
   <details><summary>Resposta</summary>

   - «Cada ecrã é um objeto com os mesmos métodos, e a janela entrega a tecla ao ecrã aberto sem perguntar qual é: o Esc volta atrás num menu e abre a pausa no jogo. A tabela diz para onde se vai, e o objeto diz o que se faz lá. Um só sítio muda o estado, o `_change`: corre o `exit` do ecrã antigo e o `enter` do novo.»
   - Ler: [`p04_padroes.md`, State](../p04_padroes.md#state-pp2022) · [ADR 0024](../../decisoes/adr_0024_fluxo_do_jogo.md)
   </details>

4. **O que é um NDFA, e porque é que os códigos do menu são um?**
   <details><summary>Resposta</summary>

   - «Num NDFA, um par (estado, símbolo) pode dar vários próximos estados, e corre-se com o conjunto dos estados possíveis. Depois do C, ainda pode ser coral, cobre ou ciano, até uma letra os separar. Um DFA com uma árvore de prefixos não sabia recomeçar a meio: em “cocoral”, o segundo C estragava o “co”. No NDFA, o q0 começa um caminho novo em cada letra.»
   - Ler: [`p05_fsm.md`, os códigos](../p05_fsm.md#os-códigos-do-menu-um-ndfa-simulado-com-um-conjunto-de-estados-pp1113) · [ADR 0061](../../decisoes/adr_0061_codigos_do_menu.md)
   </details>

5. **Qual é a diferença entre Moore e Mealy, e onde está cada uma na IA do hóquei?**
   <details><summary>Resposta</summary>

   - «Em Moore, a saída depende só do estado; em Mealy, do estado e da entrada. O que o taco faz depende só do modo: é Moore. O som é Mealy, numa segunda tabela com a chave (modo, evento). De Recuperar para Defender, chegar a casa é silêncio, e um remate toca o alarme: o mesmo estado de chegada, com sons diferentes.»
   - Ler: [`p05_fsm.md`, Moore e Mealy](../p05_fsm.md#moore-e-mealy-pp1415) · [ADR 0056](../../decisoes/adr_0056_sons_do_hoquei.md)
   </details>

## 11. Física: mover e filtrar · ~45 s (+25 s), mais 30 s de demo

**Dizer**

- Os corpos seguem Newton: sem forças, mantêm a velocidade; o atrito trava-os; num choque, os dois levam o mesmo impulso, em sentidos contrários.
- As bolas voam em arco, pela fórmula exata da gravidade, e a sombra mostra onde caem.
- A broad phase põe cada corpo numa caixa, a AABB, e as caixas numa grelha, e só compara as da mesma célula. Com 1000 bolas, os pares descem de meio milhão para 614, e o passo de 784 para 9,1 ms.
- No hóquei, com 15 corpos, a grelha custa mais do que poupa: o tick passou de uns 160 para uns 265 µs. Está lá por ser matéria.
- *(se houver tempo)* Foi feita para as gotas da Pinta, que acabaram em arrays e não chocam com nada. Por isso a medição usa uma arena com mil bolas.
- *(se houver tempo)* A altura usa a fórmula exata, e não o Euler do resto da física: com o Euler, a bola caía um tick antes, 5 píxeis ao lado da sombra.
- **Demo 2:** o hóquei com o F3. Quem fala aponta as caixas à volta de cada corpo, as células da grelha onde há caixas, o hull e as duas partes do L, e as normais das arestas. O hull e as normais explicam-se no slide seguinte.

**Perceber**

- **Leis de Newton (P6 p.2).** A 1.ª, a inércia: sem forças, a velocidade de um corpo não muda, nem a rapidez nem a direção; um disco num gelo perfeito deslizava para sempre. A 2.ª: F = m·a, e a mesma força acelera menos um corpo mais pesado. A 3.ª, ação e reação: quem empurra leva um empurrão igual, em sentido contrário. Num jogo, aplicam-se aos bocadinhos, um passo de 1/60 s de cada vez. Estão no `step` de `party/physics/world.py`, que aplica o atrito, move os corpos, procura os choques e resolve-os; cada `Body`, em `body.py`, tem a massa, a restituição e o atrito ([`p06_fisica.md`](../p06_fisica.md#leis-de-newton-inércia-atrito-e-impulsos-p2), [`world.md`](../codigo/party/physics/world.md)).
- **Atrito** *(fora dos slides)*. Uma força que trava. O nosso tira sempre a mesma velocidade por segundo, até o corpo parar mesmo, em 0 (atrito de Coulomb, no `_apply_friction`). Um fator que multiplicasse a velocidade nunca a punha a 0, e a petanca precisa de saber quando todas as bolas pararam para passar a vez (ADR 0012).
- **Impulso e restituição** *(fora dos slides)*. A P6 dá a deteção dos choques, mas não a resposta. Um impulso é uma mudança de velocidade instantânea, como uma tacada. Pela 3.ª lei, os dois corpos levam o mesmo impulso, em sentidos opostos; pela 2.ª, cada um muda de velocidade em impulso ÷ massa. Uma parede tem `inverse_mass` 0, como se a massa fosse infinita, e não se mexe, sem casos especiais. A restituição diz quanto o choque devolve: 1 numa bola ideal, 0 no barro; usa-se a menor dos dois corpos (ADR 0012). O momento linear, massa × velocidade somado nos dois corpos, fica igual em qualquer choque, e os testes confirmam-no. Na petanca, o bolim pesa 0,3 e a bola 1: num choque de frente, o bolim sai a cerca de 1,23 vezes a velocidade da bola, e a bola segue com cerca de 63% da sua.
- **Balística e gravidade (ficha da UC).** A gravidade é uma aceleração constante para baixo, z'' = −g, e por isso a altura desenha uma parábola: z(t) = z₀ + v·t − g·t²/2. Vista de cima, a altura não se vê: o x e o y são a sombra no chão, e a bola desenha-se acima dela, mais alto quanto maior o z; cai onde a sombra estiver quando o z chega a 0. O `_fly` de `world.py` avança a altura pelas fórmulas exatas, passo a passo, e o `time_to_land` dá o tempo até ao chão. No ar não há atrito nem choques: a bola passa por cima de tudo. Ao aterrar, a Pinta rebenta-a e a petanca deixa-a rolar (ADR 0036; [`p06_fisica.md`](../p06_fisica.md#balística-e-gravidade-o-voo-em-arco-ficha)).
- **Fórmula exata e Euler semi-implícito** *(fora dos slides)*. O resto da física usa o Euler semi-implícito: em cada passo, muda primeiro a velocidade e depois a posição, já com a velocidade nova. Na altura, o Euler perde g·dt²/2 por passo, e a bola caía um tick antes do previsto: 5 píxeis ao lado, lançada a 300 para cima e 300 de lado. Com a fórmula exata, a sombra diz a verdade, e a IA e o jogador podem confiar nela (ADR 0036).
- **Broad phase e narrow phase (P6 pp.4–5).** Para saber que peças chocam, a P6 divide o trabalho em duas fases. A broad phase, a fase larga, deita fora depressa os pares que não se podem estar a tocar. A narrow phase, a fase fina, confirma os que sobram (slide 12). Como procurar alguém numa cidade: primeiro o bairro, depois a casa.
- **O(n²) (P6 p.4).** Testar cada peça com todas as outras dá n × (n − 1) ÷ 2 testes: 10 peças dão 45, 1000 dão quase meio milhão. Com o dobro das peças, o quádruplo do trabalho. Com a grelha e peças pequenas e espalhadas, fica perto de O(n): com o dobro das peças, o dobro do trabalho.
- **AABB (P6 pp.6–8).** *Axis-aligned bounding box*: a caixa mais pequena, com os lados na horizontal e na vertical, que contém a peça. Duas caixas tocam-se se se tocarem em x e em y: quatro comparações. Se as caixas não se tocam, as peças também não.
- **Grelha uniforme (P6 pp.4–8).** O chão dividido em quadrados iguais, as células. Cada caixa entra nas células que cobre, e só se comparam as caixas da mesma célula, como se compara só quem está no mesmo quarteirão. Um par que partilha várias células conta só numa, a do canto onde as caixas começam a sobrepor-se. Os pares saem pela ordem de um ciclo duplo, e por isso a física dá os mesmos resultados de antes, número a número: um teste compara-os em 20 cenas ao acaso, e 10 partidas de hóquei deram os mesmos estados, tick a tick. A grelha serve também a deteção contínua (slide 12), com a caixa de cada corpo alargada pelo que ele pode andar no passo. É a `UniformGrid`, em `party/physics/broadphase.py`, e o `_fill_grid` do `world.py` enche-a. Ficaram de fora a quadtree e o sweep and prune, que servem melhor peças de tamanhos muito diferentes ou juntas num canto (ADR 0044; [`p06_fisica.md`](../p06_fisica.md#broad-phase-aabb-e-grelha-uniforme-pp48), [`broadphase.md`](../codigo/party/physics/broadphase.md)).
- **Os números da grelha.** Medidos a 30 nov, no PC do António, com `python -m tools.measure_broadphase`: bolas de raio 6 numa arena de 800 × 600 com 4 paredes, o mais rápido de 5 × 60 passos. Com 1000 bolas, 784 ms por passo e 503 506 pares testados com todos os pares, contra 9,1 ms e 614 pares com a grelha. Com 200 bolas, todos os pares já não cabiam num frame de 16,7 ms: 35,9 ms, contra 1,1 ms. As células de 64, pouco mais do que um taco, foram as mais rápidas entre 8 e 256 ([README, Medições](../../../README.md#medições)).
- **Porque o hóquei paga a grelha.** Medido a 30 nov com `python -m tools.measure_tick`, três corridas antes e três depois, no mesmo PC, mais carregado do que noutras medições: 157 a 165 µs por tick antes, 261 a 266 µs depois, 1,0% e 1,6% de um frame. O perfil mostra o tempo quase todo a encher as células: as paredes e os obstáculos são compridos e cobrem muitas, e a grelha enche-se duas vezes por passo, para a deteção contínua e para os contactos. Com 15 corpos, isto custa mais do que testar os 105 pares todos. Com 1,6% do frame, não se otimiza. Os ~140 µs do slide 6 são de outro dia: não se comparam com estes ([`p06_fisica.md`](../p06_fisica.md#broad-phase-aabb-e-grelha-uniforme-pp48)).
- **Para que serve a grelha, se nenhum minijogo tem centenas de corpos.** Foi feita para as gotas da Pinta (ADR 0044), mas as gotas acabaram em arrays, no ECS (slide 9), e não chocam com nada: voam e aterram. O código das gotas não usa a grelha; usam-na só o mundo da física, nos três minijogos, e o F3 do hóquei. Ficou por ser matéria da P6, e a arena com mil bolas mostra o que poupa quando há muitos corpos. Na Pinta, os blocos da arena são corpos parados do mundo da física, e com eles o tick sobe de 116–123 para 167–176 µs, cerca de 1% do frame (ADR 0046); não se mediu quanto disso é da grelha.
- **O F3 (demo 2).** O modo de debug do hóquei desenha por cima as caixas de cada corpo, as células da grelha onde há caixas, o hull e as partes do L, as normais das arestas, que são os eixos do SAT, e a velocidade do disco (ADR 0016; [`debug.md`](../codigo/party/minigames/hockey/debug.md)).

**Perguntas**

1. **Quais são as três leis de Newton, e onde estão no jogo?**
   <details><summary>Resposta</summary>

   - «A 1.ª é a inércia: sem forças, a velocidade não muda. A 2.ª é F = m·a: a mesma força acelera menos um corpo mais pesado. A 3.ª é a ação e reação: quem empurra leva um empurrão igual, em sentido contrário. Aplicam-se aos bocadinhos, um passo de 1/60 s de cada vez, no `step` do mundo da física.»
   - Ler: [`p06_fisica.md`, Newton](../p06_fisica.md#leis-de-newton-inércia-atrito-e-impulsos-p2) · [`world.md`](../codigo/party/physics/world.md)
   </details>

2. **Como travam os corpos, e o que acontece num choque?**
   <details><summary>Resposta</summary>

   - «O atrito tira sempre a mesma velocidade por segundo, até o corpo parar mesmo, em 0. Um fator que multiplicasse a velocidade nunca chegava a 0, e a petanca precisa de saber quando tudo parou. Num choque, os dois corpos levam o mesmo impulso, em sentidos opostos, e cada um muda de velocidade em impulso a dividir pela massa. A restituição diz quanto o choque devolve.»
   - Ler: [`p06_fisica.md`, Newton](../p06_fisica.md#leis-de-newton-inércia-atrito-e-impulsos-p2)
   </details>

3. **Como voam as bolas em arco, e porque não usam o Euler do resto da física?**
   <details><summary>Resposta</summary>

   - «A gravidade é uma aceleração constante para baixo, por isso a altura desenha uma parábola. Vista de cima, o x e o y são a sombra no chão, e a bola cai onde a sombra estiver quando a altura chega a 0. Com o Euler, a bola caía um tick antes, 5 píxeis ao lado da sombra; com a fórmula exata, a sombra diz a verdade.»
   - Ler: [`p06_fisica.md`, Balística](../p06_fisica.md#balística-e-gravidade-o-voo-em-arco-ficha)
   </details>

4. **O que é a broad phase, e o que é uma AABB?**
   <details><summary>Resposta</summary>

   - «Testar cada corpo com todos os outros é O(n²). A broad phase deita fora os pares que não se podem tocar. Cada corpo fica numa caixa com os lados na horizontal e na vertical, a AABB, e as caixas entram numa grelha; só se comparam as da mesma célula. Com 1000 bolas, sobram 614 pares de meio milhão, e o passo desce de 784 para 9,1 ms.»
   - Ler: [`p06_fisica.md`, Broad phase](../p06_fisica.md#broad-phase-aabb-e-grelha-uniforme-pp48)
   </details>

5. **Se a grelha torna o hóquei mais lento, porque está lá?**
   <details><summary>Resposta</summary>

   - «Com 15 corpos, encher as células custa mais do que testar os 105 pares: o tick passou de 157–165 para 261–266 µs, 1,6% do frame, e com isso não se otimiza. A grelha foi feita para as gotas da Pinta, que acabaram em arrays e não chocam. Ficou por ser matéria da P6, e a arena com mil bolas mostra o que poupa.»
   - Ler: [README, Medições](../../../README.md#medições)
   </details>

## 12. Física: o contacto exato · ~60 s (+25 s)

**Dizer**

- Depois do filtro, cada par testa-se a sério, e o teste dá a normal e a profundidade do choque.
- O SAT: dois polígonos convexos não se tocam se houver um eixo onde as sombras não se sobrepõem. Com os tacos redondos, já não corre na partida do hóquei: tudo o que se mexe é um círculo.
- O GJK dá a distância entre dois convexos, pela diferença de Minkowski. É o teste da bola contra um polígono em toda a física, com as pedras da petanca. Entre polígonos, é mais lento do que o SAT: 9,5 contra 4,5 µs.
- O L do hóquei é côncavo: tem um convex hull para o teste rápido e dois retângulos para o exato.
- O disco rápido podia atravessar uma barra entre dois passos; a deteção contínua calcula o instante do choque, o time of impact.
- *(se houver tempo)* Com o disco longe do L, que é quase sempre, o hull poupa 60%; no canto de dentro, custa um teste a mais.
- *(se houver tempo)* O instante acha-se por avanço conservador: a distância não encolhe mais depressa do que a velocidade a que se aproximam, por isso saltar a distância a dividir pela velocidade nunca passa o choque.

**Perceber**

- **Narrow phase (P6 p.9).** A fase fina: pega nos pares que a broad phase deixou e confirma se se tocam mesmo. Para cada choque, calcula a normal, a direção em que os separar, com comprimento 1, e a profundidade, quanto se sobrepõem: é o que o impulso precisa (slide 11). O teste depende do par de formas. Dois círculos tocam-se se a distância entre os centros for menor do que a soma dos raios; um círculo e um polígono testam-se pelo GJK; dois polígonos, pelo SAT. É o `collide(a, b)` de `party/physics/collision.py`, que o `_find_contacts` do `world.py` chama para cada par. As paredes são corpos parados, e as balizas são aberturas entre retângulos (ADR 0013 e 0022; [`p06_fisica.md`](../p06_fisica.md#narrow-phase-os-pares-que-se-tocam-mesmo-p9), [`collision.md`](../codigo/party/physics/collision.md)).
- **Convexo e côncavo (P6 p.10).** Uma forma é convexa quando o segmento entre dois pontos quaisquer dela fica todo lá dentro, e côncava quando há algum que sai. Uma bola é convexa; um L ou uma banana, não. O SAT e o GJK só servem formas convexas.
- **SAT, o teorema do eixo separador (P6 pp.13–15).** Dois polígonos convexos não se tocam se, e só se, houver uma direção em que as suas sombras não se sobrepõem. Como uma lanterna a projetar duas peças de cartão numa parede: se alguma posição da lanterna separa as sombras, há uma folga entre as peças (p.14). Para polígonos, basta experimentar as normais das arestas de cada um, as setas perpendiculares a cada lado (p.15): dois retângulos dão no máximo 8 eixos. A sombra num eixo é a projeção dos cantos: o produto escalar de cada canto com o eixo, de que se guardam o mínimo e o máximo. Fora dos slides: se nenhum eixo separa, o de menor sobreposição é a normal do contacto, e essa sobreposição é a profundidade. Está no `_polygon_polygon` de `collision.py` ([`p06_fisica.md`](../p06_fisica.md#sat-o-teorema-do-eixo-separador-pp1315)).
- **Produto escalar.** a · b = ax·bx + ay·by: quanto de um vetor vai na direção do outro. Com um eixo de comprimento 1, dá o sítio onde o canto cai sobre o eixo.
- **Porque o SAT já não corre na partida (ADR 0020).** Os tacos passaram a ser círculos, como no hóquei de mesa. Desde então, tudo o que se mexe, o disco e os tacos, é um círculo, e tudo o que é polígono, as paredes, o L e as barras, está parado; dois corpos parados não se testam. O SAT continua na física, testado, para os pares de polígonos. Quando os tacos eram retângulos que rodavam, corria entre eles e as paredes ou as barras.
- **GJK (P6 p.16).** De Gilbert, Johnson e Keerthi. O SAT responde «tocam-se, e quanto?»; o GJK responde «a que distância estão?». A diferença de Minkowski junta todos os pontos a − b, com a numa forma e b na outra: as duas tocam-se se essa forma nova tiver a origem, o ponto (0, 0), e a distância entre elas é a distância da origem a essa forma. É como encolher uma pedra até um ponto e engordar a outra com a forma da primeira. A forma nova nunca se constrói: a função de suporte dá o seu ponto mais longe numa direção, que é o ponto de A mais longe nessa direção menos o de B mais longe na contrária. O GJK guarda 1 a 3 desses pontos, o simplex, e em cada passo junta o ponto mais longe na direção da origem e fica só com os que estão mais perto dela. Está em `party/physics/gjk.py` (ADR 0049; [`p06_fisica.md`](../p06_fisica.md#gjk-a-distância-entre-dois-convexos-p16), [`gjk.md`](../codigo/party/physics/gjk.md)).
- **O GJK no nosso jogo.** É o teste círculo contra polígono de toda a física: a distância do centro da bola ao polígono (`gjk_point`), com choque se for menor do que o raio. Serve as pedras da petanca, quatro polígonos convexos irregulares, parados, lidos do `stones.json`, e as paredes e as barras do hóquei. Com o centro já dentro do polígono, o GJK só diz «sobrepõem-se», e a profundidade vem da aresta mais perto. Ficaram de fora o EPA, o algoritmo que calcula a sobreposição a partir do GJK e que não está nos slides, e pedras geradas, porque a geração procedural é o tópico da Pinta (ADR 0046).
- **Os números do GJK.** Medidos a 1 dez com `python -m tools.measure_gjk`, 20 000 pares ao acaso, o mais rápido de 5. Ponto contra polígono: 3,8 µs aresta a aresta, 4,9 µs pelo GJK. Polígono contra polígono: 4,5 µs pelo SAT, 9,5 µs pelo GJK. As respostas foram iguais nos 20 000. Em Python, com polígonos de 3 a 7 cantos, o GJK perde, porque chama a função de suporte em cada passo, e cada chamada custa; ganha com formas de muitos cantos ou curvas, que não temos. O SAT fica nos pares de polígonos porque dá a normal e a profundidade. O tick do hóquei ficou igual, 274,6 → 271,4 µs ([README, Medições](../../../README.md#medições)).
- **Convex hull e quickhull (P6 p.11).** O invólucro convexo é a menor forma convexa que contém a peça, como um elástico esticado à volta dela. O slide recomenda o quickhull, com custo médio O(n log n): em cada passo, o ponto mais afastado de uma reta é um canto do hull. No jogo, o hull é o teste rápido: o que não toca o elástico não toca a peça.
- **Decomposição convexa (P6 p.12).** Partir uma forma côncava em pedaços convexos cuja união é exatamente a forma. O slide avisa que algumas formas precisam de muitos pedaços e cita o V-HACD, que aproxima malhas 3D. O nosso corte faz-se em cada canto de dentro, pelo prolongamento da aresta que lá chega; o L tem um, e dá dois retângulos. Ficaram de fora o V-HACD, aproximado e para 3D, e triangular e juntar triângulos (Hertel-Mehlhorn), que dá mais pedaços.
- **O L no código.** O `Compound`, em `party/physics/body.py`, guarda o hull e as partes; o `convex_hull`, o `convex_parts` e o `make_compound` estão em `party/physics/concave.py`. O L do hóquei calcula-se uma vez, quando o jogo arranca, e a colisão testa o hull primeiro e as partes só se o hull tocar. Com o disco longe do L, que é quase sempre, o hull poupa 60% (4,4 contra 11,1 µs); no canto de dentro, sem tocar, custa um teste a mais (50 contra 35 µs) (ADR 0014; [`p06_fisica.md`](../p06_fisica.md#convexo-e-côncavo-convex-hull-e-decomposição-pp1012), [`concave.md`](../codigo/party/physics/concave.md)).
- **Deteção discreta e tunneling (P6 p.17).** A física testa os choques só no fim de cada passo, como fotografias tiradas a intervalos. Uma coisa rápida contra uma coisa fina pode estar antes dela numa fotografia e depois dela na seguinte, sem nunca aparecer a tocar-lhe: atravessa-a. Uma bola a 100 por passo atravessava uma parede de 0,5; com a deteção contínua, ressalta.
- **Deteção contínua e time of impact (P6 pp.17–18).** Procura quando, entre os dois passos, os corpos se tocaram. Esse instante é o time of impact: a menor raiz da distância entre os dois em função do tempo (p.18). Fora dos slides, a raiz acha-se por avanço conservador: a distância não encolhe mais depressa do que a velocidade a que os dois se aproximam, por isso, a 5 de distância e a 100 por segundo, durante 0,05 s é impossível tocarem-se; salta-se esse tempo, mede-se outra vez e repete-se até a distância ser quase zero. O corpo anda só até esse instante e fica 0,01 dentro do outro, e a fase discreta de sempre faz o impulso; o resto do passo, no máximo 1/60 s, perde-se. Está no `time_of_impact` de `collision.py` e no `_find_impacts` do `world.py` (ADR 0015; [`p06_fisica.md`](../p06_fisica.md#deteção-contínua-e-time-of-impact-pp1718)).
- **Quem usa a deteção contínua.** Só os círculos rápidos, o disco e as bolas da petanca: os que andam mais de meio raio num passo em relação ao outro corpo. Os tacos andam 6,7 por tick, 10 com o power-up `quick`, menos do que meio raio (15). Ficaram de fora a bisseção, que precisa de sobreposição no fim do passo, e num tunneling não há, e passos mais pequenos para o mundo todo, que multiplicavam o custo de tudo. A IA do hóquei usa o mesmo `time_of_impact` para saber se um remate bate logo num obstáculo (slide 14). Custa 13 µs por tick com o disco a voar: 97 → 110 µs, 0,66% do frame.

**Perguntas**

1. **O que é a narrow phase, e o que dá cada teste?**
   <details><summary>Resposta</summary>

   - «É a fase fina: confirma se os pares que a broad phase deixou se tocam mesmo. Para cada choque, dá a normal, a direção em que os separar, e a profundidade, quanto se sobrepõem, que é o que o impulso precisa. Dois círculos testam-se pela distância entre os centros; um círculo e um polígono, pelo GJK; dois polígonos, pelo SAT.»
   - Ler: [`p06_fisica.md`, Narrow phase](../p06_fisica.md#narrow-phase-os-pares-que-se-tocam-mesmo-p9)
   </details>

2. **O que diz o SAT, e porque já não corre na partida do hóquei?**
   <details><summary>Resposta</summary>

   - «Dois polígonos convexos não se tocam se houver um eixo onde as sombras deles não se sobrepõem; basta experimentar as normais das arestas. Os tacos passaram a ser círculos, como no hóquei de mesa. Desde então, tudo o que se mexe é um círculo, e os polígonos estão parados; dois corpos parados não se testam. O SAT continua na física, testado.»
   - Ler: [`p06_fisica.md`, SAT](../p06_fisica.md#sat-o-teorema-do-eixo-separador-pp1315)
   </details>

3. **Como funciona o GJK, e porque é mais lento do que o SAT?**
   <details><summary>Resposta</summary>

   - «O GJK dá a distância entre dois convexos. A diferença de Minkowski junta os pontos a − b das duas formas, e elas tocam-se se a forma nova tiver a origem. Nunca se constrói: a função de suporte dá o seu ponto mais longe numa direção. Entre polígonos, gasta 9,5 µs contra 4,5 do SAT, porque chama a função de suporte em cada passo, e em Python cada chamada custa.»
   - Ler: [`p06_fisica.md`, GJK](../p06_fisica.md#gjk-a-distância-entre-dois-convexos-p16) · [`gjk.md`](../codigo/party/physics/gjk.md)
   </details>

4. **O que é uma forma côncava, e como tratam o L do hóquei?**
   <details><summary>Resposta</summary>

   - «Uma forma é côncava quando há um segmento entre dois pontos dela que sai para fora, como num L; o SAT e o GJK só servem formas convexas. O L tem um convex hull, como um elástico esticado à volta, para o teste rápido, e é partido em dois retângulos para o exato. Com o disco longe do L, que é quase sempre, o hull poupa 60%.»
   - Ler: [`p06_fisica.md`, Convexo e côncavo](../p06_fisica.md#convexo-e-côncavo-convex-hull-e-decomposição-pp1012)
   </details>

5. **O que é o tunneling, e como o evitam?**
   <details><summary>Resposta</summary>

   - «A física testa os choques só no fim de cada passo, como fotografias. Um disco rápido pode estar antes da barra numa e depois dela na seguinte, sem nunca aparecer a tocar-lhe. A deteção contínua calcula o instante do choque, o time of impact, por avanço conservador: salta a distância a dividir pela velocidade a que se aproximam, um salto que nunca passa o choque.»
   - Ler: [`p06_fisica.md`, Deteção contínua](../p06_fisica.md#deteção-contínua-e-time-of-impact-pp1718)
   </details>

## 13. Rede · ~75 s (+25 s), mais 20 s de vídeo

**Dizer**

- Encontrar: o anfitrião anuncia a sala por multicast, num grupo de classe D, e quem procura lê o IP no próprio datagrama. Ninguém escreve IPs.
- Combinar: o lobby e a revanche vão por TCP, porque cada mensagem tem de chegar, e pela ordem. O anfitrião é o árbitro: com os dois sins, manda o início da partida.
- Jogar: por UDP, porque um pacote atrasado já não serve. O anfitrião é a autoridade: corre a simulação e manda um estado por tick, 51 bytes no hóquei.
- O convidado manda os comandos, repetidos em cada datagrama e com o tick de cada um: um pacote perdido custa um tick, e um repetido não entra duas vezes. E desenha 3 ticks atrás, para um estado perdido não se notar.
- A Pinta manda só as casas que mudaram: 300 bytes por datagrama em média, em vez de 1468, e sempre abaixo dos 1472 que passam sem ser partidos.
- O UDP não tem ligação, por isso a queda do outro PC só se vê pelo silêncio: 3 s sem nada dele.
- *(se houver tempo)* Na petanca, o lançamento do convidado vai por TCP: tem de chegar, uma vez, e com a força que ele viu no ecrã.
- *(se houver tempo)* O lobby tem uma thread por ligação, porque o `connect` e o `recv` ficam à espera, e o loop não pode esperar. A thread põe o que chega numa fila, e o loop tira-a uma vez por frame.
- **Demo em vídeo:** a partida em dois PCs, gravada no ensaio da #23. Quem fala aponta os dois ecrãs a mostrar a mesma partida.

**Perceber**

- **Endereço IP e porta (P8 pp.4 e 18–19).** O endereço IP identifica um PC na rede; a porta, um número, identifica o programa dentro dele, como o número de um apartamento num prédio. Os exemplos das pp.18–19 mandam para um endereço e uma porta.
- **Unicast, broadcast e multicast (P8 p.13).** O unicast vai para um PC só, e por isso já precisa do IP. O broadcast vai para todos os PCs da rede, e cada um tem de o ler, mesmo os que não jogam. O multicast vai para um grupo, e só o recebem os PCs que entraram nele, como um canal de rádio. A P8 p.20 manda usar multicast sempre que se possa, e o broadcast ficou de fora (ADR 0028). O multicast só existe em UDP, porque o TCP é uma ligação entre dois (p.11).
- **Classe D e TTL (P8 pp.4 e 10).** Um grupo multicast é um endereço de classe D, de 224.0.0.0 a 239.255.255.255, com os quatro primeiros bits a 1110 (p.4). O TTL (*time to live*) diz quantos routers um datagrama pode passar antes de ser deitado fora (p.10). O nosso grupo é o 239.255.42.99, porta 50000, com TTL 1: o anúncio não passa do primeiro router e fica na rede local.
- **As salas.** Em `party/net/rooms.py`. O anúncio são 6 bytes, a marca `TPJR`, a versão e o minijogo, de meio em meio segundo, por cada placa de rede do PC: o WSL e as VPN criam placas onde o outro PC não está (fora dos slides). O IP do anfitrião não vai no anúncio: vem no próprio datagrama. Quem procura faz `bind` à porta, entra no grupo com `IP_ADD_MEMBERSHIP` e lê uma vez por frame, sem thread. A P8 p.18 faz `bind` ao endereço do grupo, mas no Windows isso dá `WinError 10049`. Uma sala calada há 5 s sai da lista: no ensaio do M0, a descoberta mais lenta levou 3 s (ADR 0007; [`p08_rede.md`](../p08_rede.md#salas-por-multicast-pp4-10-13-e-1820), [`rooms.md`](../codigo/party/net/rooms.md)).
- **Socket (P8 p.14).** A ponta de uma ligação: o programa entrega-lhe dados, e o sistema manda-os pela rede. Há dois tipos: o `SOCK_STREAM`, que é TCP, e o `SOCK_DGRAM`, que é UDP.
- **TCP e UDP (P8 p.11).** O TCP liga dois PCs, como uma chamada telefónica: entrega tudo, uma vez e pela ordem, e reenvia o que se perde. Mas entrega um fluxo de bytes, sem marcar onde acaba cada mensagem, e um segmento perdido segura os que vêm atrás até ser reenviado (*head-of-line blocking*, P8 Expanded p.15). O UDP não tem ligação: cada datagrama chega inteiro ou não chega, e pode chegar repetido ou fora de ordem; a troca de ordem não está no slide. A regra da p.20: «Use UDP whenever possible (faster)» e «Use TCP when reliability is required».
- **O lobby por TCP (P8 pp.14–17).** O servidor faz `bind`, `listen` e `accept`, e o cliente faz `connect` (pp.16–17). O nosso lobby tem seis mensagens: `Join`, `Welcome`, `Ready`, `Start`, `Leave` e `Throw`. O primeiro byte é o tipo, e o tipo dá o tamanho: o `MessageReader` junta os bocados e só entrega mensagens inteiras, o *framing* da P8 Expanded p.25. «Começar» e «Revanche» são o mesmo `Ready`. O anfitrião é o árbitro: com os dois sins, manda o `Start`, com o número da partida e a semente da arena da Pinta. Se cada lado começasse sozinho, os sins podiam cruzar-se (ADR 0029). Está em `party/net/lobby.py` e `link.py` ([`p08_rede.md`](../p08_rede.md#lobby-por-tcp-pp11-e-1417-expanded-pp11-15-2325-28-42-e-43), [`lobby.md`](../codigo/party/net/lobby.md)).
- **A thread do lobby e a fila (P7 p.27; P4 pp.34–35).** O `connect` e o `recv` ficam parados à espera, e o loop não pode esperar: um frame tem 16,7 ms. Uma thread é outro trabalhador dentro do mesmo programa, que corre ao mesmo tempo. Cada ligação TCP tem a sua, no `TcpLink`, que lê o socket e mete as mensagens inteiras numa fila com teto de 16 (P8 Expanded p.28); o loop tira-as uma vez por frame: é uma Event Queue (slide 5). A porta UDP não tem thread: uma leitura vazia custa 1,7 µs, e lê-se uma vez por frame, até 30 datagramas (ADR 0031; [`link.md`](../codigo/party/net/link.md)).
- **O anfitrião como autoridade (P8 Expanded p.30).** O cliente propõe, e o servidor decide e publica o estado. O anfitrião corre o minijogo, com o jogador do outro PC como mais um controlador (slide 6), e o convidado só manda comandos e desenha o que recebe. Ficaram de fora o lockstep, em que os dois PCs simulam e trocam só os comandos, que exigia uma física igual bit a bit nos dois e parava em cada atraso, e cada PC mandar no seu taco, que decidia os choques com posições velhas (ADR 0026).
- **Os comandos repetidos (P8 pp.11 e 20).** Cada datagrama do convidado leva o `Move` e o `Aim` atuais e os `Charge`, `Release` e `Neutral` do último segundo, e cada comando leva o seu tick. O anfitrião guarda o tick mais recente que já aceitou e só deixa entrar comandos mais novos: um pacote perdido custa um tick, porque o seguinte repete o que ele levava, e um repetido ou atrasado não entra duas vezes. À frente de cada datagrama vai o número da partida, porque na revanche os ticks voltam a 0. Só com o `Move`, são 14 bytes, 2,5 kB/s a 60 por segundo, em contas. Está no `CommandSender` e no `NetworkController`, em `party/net/remote_commands.py` ([`p08_rede.md`](../p08_rede.md#comandos-por-udp-repetidos-pp11-e-20)).
- **O estado com 3 ticks de reserva** *(fora dos slides)*. O anfitrião manda o estado de cada tick, e um perdido não se reenvia: o seguinte diz tudo. O convidado desenha 3 ticks, 50 ms, atrás do mais recente, como um vídeo em direto que guarda uma reserva: se um estado se perde, o seguinte já lá está, e o desenho passa por cima do buraco. Nunca inventa onde o disco está: se a reserva acaba, a imagem para. De 30 em 30 ticks, acerta a reserva pela distância a que os estados chegam. A ideia vem de G. Fiedler, «Snapshot Interpolation», e de G. Gambetta, «Entity Interpolation». O estado vai a 60 por segundo e não a 30: como o convidado não prevê o seu taco, a 30 a reserva custava-lhe 150 a 184 ms entre a tecla e o ecrã, contra 84 a 117. São contas com o RTT, o tempo de ida e volta, medido no hotspot do ensaio do M0 (medianas de 8,7 a 41,8 ms, ADR 0007) (ADR 0027; [`p08_rede.md`](../p08_rede.md#estado-por-udp-desenhado-com-atraso-pp11-e-20)).
- **Protocolo binário com `struct` (P8 p.20).** A p.20 manda usar protocolos binários, porque as mensagens ficam menores. O `struct` do Python passa números a bytes com um formato fixo: `!` é a ordem de bytes da rede, `B` um inteiro de 1 byte, `I` um de 4 e `f` um número com vírgula de 4 bytes. O estado do hóquei tem 51 bytes; com o número da partida, o cabeçalho UDP (8 bytes) e o IP (20 bytes), são 80 no datagrama, 4,8 kB/s a 60 por segundo, em contas. Em JSON teria 199. Tudo se valida ao chegar, e uma mensagem errada dá erro, em vez de se ignorar ([`p08_rede.md`](../p08_rede.md#protocolo-binário-com-struct-p20)).
- **MTU e fragmentação (P8 p.7; P2).** O MTU (*maximum transmission unit*) é o maior pacote que uma rede leva de uma vez: 1500 bytes em Ethernet. Um datagrama maior parte-se em bocados, e perder um bocado perde o datagrama inteiro. Sem os cabeçalhos IP e UDP, cabem 1472 bytes. É um dos limites do hardware que pesaram no desenho ([README, Hardware](../../../README.md#hardware)).
- **Enviar só o que mudou (P8 p.20).** «Optimize data transferred (send only differences)». O chão da Pinta tem 1200 casas, e o estado inteiro tinha 1468 bytes, no limite. Cada datagrama leva o estado sem o chão e, ou o chão inteiro, no primeiro tick e de 60 em 60, ou as casas que mudaram nos últimos 8 ticks, 3 bytes cada. Fora do slide: com UDP, uma diferença só serve a quem recebeu a anterior, por isso cada casa vai em 8 datagramas seguidos, com a cor que tem, e o chão inteiro vai de vez em quando, como o *keyframe* de um vídeo. Medido a 1 dez com `python -m tools.measure_paint_network`, numa partida IA contra IA: 300 bytes em média, contra 1468, e o maior com 1469, um keyframe; com 10%, 30% e 50% dos datagramas perdidos, o chão do convidado ficou sempre igual ao do anfitrião. É o `PaintCodec`, em `party/minigames/paint/codec.py` (ADR 0048; [`p08_rede.md`](../p08_rede.md#a-pinta-em-rede-só-as-casas-que-mudaram-abaixo-do-mtu-pp7-e-20)).
- **A queda pelo silêncio (P8 p.11; P8 Expanded p.43).** O UDP não tem ligação, por isso não há ligação que caia: um PC que fechou o jogo ou saiu da rede só deixa de mandar. Quanto silêncio conta como queda é uma decisão de política, como a P8 Expanded p.43 diz dos timeouts: aqui, 3 s, 180 datagramas seguidos (`PEER_SILENCE_NS`). Para o silêncio querer dizer alguma coisa, o convidado, num tick sem comandos, manda só o número da partida, um byte: o datagrama de presença. Ficaram de fora o `ConnectionResetError`, que só o Windows dá, e só com o outro PC ainda na rede, e o TCP do lobby, que pode levar muito mais do que 3 s a dar pela queda ([`p08_rede.md`](../p08_rede.md#partida-em-rede-p11-expanded-pp2728-30-e-43)).
- **A petanca em rede.** O lançamento do convidado vai por TCP, na mensagem `Throw`, de 10 bytes, com a mira e a carga que ele viu no ecrã: tem de chegar, uma vez, e com essa força. O resto, o estado de 110 bytes e o rodar da mira, vai por UDP, como no hóquei. Ficou de fora o `Release` por UDP, com que o anfitrião lançava com a carga que tivesse quando ele chegasse (ADR 0054; [`p08_rede.md`](../p08_rede.md#a-petanca-em-rede-os-lançamentos-por-tcp-pp11-1417-e-20)).
- **O vídeo.** Grava-se no ensaio em dois PCs da #23. Se não estiver pronto, o slide fica com os dois PCs e as três setas, e segue-se.

**Perguntas**

1. **Qual é a diferença entre unicast, broadcast e multicast, e qual usam?**
   <details><summary>Resposta</summary>

   - «O unicast vai para um PC só, e por isso precisa do IP. O broadcast vai para todos os PCs da rede, mesmo os que não jogam. O multicast vai só para os PCs que entraram num grupo, como um canal de rádio. O anfitrião anuncia a sala por multicast, num grupo de classe D com TTL 1, e quem procura lê o IP no próprio datagrama.»
   - Ler: [`p08_rede.md`, Salas](../p08_rede.md#salas-por-multicast-pp4-10-13-e-1820)
   </details>

2. **Qual é a diferença entre TCP e UDP, e onde usam cada um?**
   <details><summary>Resposta</summary>

   - «O TCP liga dois PCs e entrega tudo, uma vez e pela ordem, mas um segmento perdido segura os que vêm atrás. O UDP não tem ligação: cada datagrama chega inteiro ou não chega. O lobby e a revanche vão por TCP, porque cada mensagem tem de chegar. A partida vai por UDP, porque um estado atrasado já não serve: o seguinte diz tudo.»
   - Ler: [`p08_rede.md`, Lobby](../p08_rede.md#lobby-por-tcp-pp11-e-1417-expanded-pp11-15-2325-28-42-e-43)
   </details>

3. **Quem manda na partida, e o que acontece quando se perde um pacote?**
   <details><summary>Resposta</summary>

   - «O anfitrião é a autoridade: corre a simulação e manda um estado por tick. O convidado manda os comandos, repetidos em cada datagrama e com o tick de cada um: um pacote perdido custa um tick, e um repetido não entra duas vezes. E desenha 3 ticks atrás, para que, se um estado se perde, o seguinte já lá esteja.»
   - Ler: [`p08_rede.md`, Comandos](../p08_rede.md#comandos-por-udp-repetidos-pp11-e-20) · [`p08_rede.md`, Estado](../p08_rede.md#estado-por-udp-desenhado-com-atraso-pp11-e-20)
   </details>

4. **Porque é que a Pinta manda só as casas que mudaram?**
   <details><summary>Resposta</summary>

   - «O chão tem 1200 casas, e o estado inteiro tinha 1468 bytes, no limite dos 1472 que cabem num datagrama sem ser partido; perder um bocado perde o datagrama todo. Cada datagrama leva só as casas que mudaram nos últimos 8 ticks, e o chão inteiro de 60 em 60, como o keyframe de um vídeo. Em média, são 300 bytes.»
   - Ler: [`p08_rede.md`, A Pinta em rede](../p08_rede.md#a-pinta-em-rede-só-as-casas-que-mudaram-abaixo-do-mtu-pp7-e-20)
   </details>

5. **Como sabem que o outro PC caiu, se o UDP não tem ligação?**
   <details><summary>Resposta</summary>

   - «Pelo silêncio. Um PC que fechou o jogo só deixa de mandar, e quanto silêncio conta como queda é uma decisão nossa: 3 s, 180 datagramas seguidos. Para o silêncio querer dizer alguma coisa, o convidado, num tick sem comandos, manda na mesma um byte, o número da partida.»
   - Ler: [`p08_rede.md`, Partida em rede](../p08_rede.md#partida-em-rede-p11-expanded-pp2728-30-e-43)
   </details>

## 14. IA em tempo real · ~50 s (+25 s), mais 20 s de demo

**Dizer**

- A IA do hóquei é a FSM do slide 10: Defender, Atacar e Recuperar. Para defender, prevê onde o disco vai cruzar a sua linha, correndo a física do próprio jogo para a frente, com os ressaltos todos.
- A IA da Pinta anda com o A*, na grelha de casas, em 8 direções: tira sempre a casa com menor custo andado mais o que falta, estimado. A estimativa é a distância octil, que nunca exagera, por isso o caminho é o mais curto. Um caminho leva 0,26 ms.
- A arena sai de uma semente, em espelho, para ser justa para os dois. A mesma semente dá a mesma arena, por isso pela rede só vai a semente.
- *(se houver tempo)* A atacar, a IA do hóquei olha para o taco do jogador e remata para o lado livre da baliza. Antes rematava ao meio, e um jogador parado nunca sofria golo.
- *(se houver tempo)* A IA da Pinta só vai a uma marca de disparo se o seu caminho não custar mais do que o do adversário.
- **Demo 3:** a Pinta contra a IA, com o F3. Quem fala aponta o caminho da IA, desenhado na cor dela, a contornar os blocos.

**Perceber**

- **NPC (P10 pp.4–5).** Uma personagem que o jogador não controla. A p.4 diz o que se pede à IA de um NPC: não ser pré-programada, ser menos previsível, ficar mais esperta e imitar os melhores jogadores. A p.5, sobre os inimigos: dar credibilidade aos movimentos e reagir a qualquer situação que o jogador crie. A IA do hóquei reage; ser menos previsível não entrou, e os níveis de dificuldade ficaram para a petanca, para não repetir o tópico ([`p10_ia.md`](../p10_ia.md#npc-a-ia-do-hóquei-que-prevê-o-disco-simulando-a-física-pp45)).
- **A FSM do hóquei.** Os três estados, os eventos, a tabela e o som de Mealy estão no slide 10.
- **Prever correndo a física.** Para defender, a IA tem de saber onde o disco vai cruzar a sua linha de guarda, com os ressaltos todos. O `LookAhead`, em `party/minigames/hockey/ai.py`, corre a física do próprio jogo num mundo à parte, com a mesma pista, o mesmo disco e o mesmo passo, até o disco cruzar a linha. Os ressaltos nas paredes, nas barras e no L entram sem contas à parte. Corre uma vez por remate, porque entre dois choques o caminho não muda, e custa 3,7 a 4,8 ms. Ficaram de fora as contas de reflexão, que só viam as paredes retas. A IA só lê o estado, o mesmo que o jogador vê, mas lê números exatos e prevê na perfeição (ADR 0008 e 0019; [`ai.md`](../codigo/party/minigames/hockey/ai.md)).
- **A IA a atacar (#12).** Remata para o lado da baliza mais longe do taco do jogador. Antes rematava ao meio, e um jogador parado no meio da baliza nunca sofria golo: não reagia à situação que o jogador cria (P10 p.5). Antes de rematar, usa a deteção contínua (slide 12) para ver se o disco bate logo num obstáculo. Em 2400 jogadas de 3 s contra um jogador ao acaso, os autogolos com o disco parado entre a linha de guarda e a baliza desceram de 374 para 0. Na medição da #58, noutro portátil, em 20 partidas de 10 000 ticks, a IA marcou 159 golos, sem autogolos ([README, Medições](../../../README.md#medições)).
- **Problema de procura (P10 p.9).** As peças: o estado, os operadores, o custo do caminho e a solução. No A* da Pinta, o estado é uma casa da grelha, os operadores são os passos para as vizinhas, e a solução é o caminho até ao destino.
- **A\* (P10 p.13).** Uma procura informada: tira sempre da fronteira, as casas por explorar, a de menor f = g + h, em que g é o custo desde a partida e h é a heurística, uma estimativa do que falta. A figura do slide mostra os custos numa grelha com uma parede e o caminho à volta dela. Como atravessar uma cidade a pé sabendo para que lado fica o destino. Fora dos slides: a heurística tem de ser admissível, nunca dizer mais do que o custo real, e então o A* dá sempre o caminho mais barato; com h = 0 é o algoritmo de Dijkstra. A fronteira guarda-se numa fila de prioridade, o `heapq` ([`p10_ia.md`](../p10_ia.md#a-a-ia-da-pinta-encontra-o-caminho-à-volta-dos-blocos-p13)).
- **8 direções e distância octil.** A grelha da Pinta tem 40 × 30 casas, e cada casa tem 8 vizinhas; a diagonal custa √2. A distância octil é o custo num chão sem blocos: em diagonal até ficar alinhado, e a direito o resto. É exata num chão vazio e nunca exagera. A de Manhattan, que só conta passos a direito, exagerava com diagonais, e o caminho deixava de ser o mais curto. O caminho não corta cantos de blocos. É o `find_path` de `party/minigames/paint/pathfinding.py` (ADR 0047; [`pathfinding.md`](../codigo/party/minigames/paint/pathfinding.md)).
- **Onde a IA da Pinta usa o A\*.** Vai a uma marca de disparo só se o seu caminho não custar mais do que o do adversário, e anda pelo caminho até uma zona longe. Para pintar não precisa: o disparo voa por cima dos blocos. Recalcula só quando volta a escolher, duas vezes por segundo. O F3 desenha o caminho de cada IA, na cor dela; o caminho não vai no estado ([`ai.md`](../codigo/party/minigames/paint/ai.md)).
- **Os números do A\*.** Medidos a 1 dez: 1000 caminhos entre casas ao acaso, em 50 arenas, 0,26 ms de mediana, 0,41 ms em média e 3,5 ms no pior. Numa partida de 60 s, 48 caminhos, e o tick médio sobe 4 a 6 µs. Contra um jogador parado, a IA acaba com 37% do chão, contra 25% da anterior, porque vai buscar as marcas.
- **Geração procedural (PCG, P10 p.6).** Fazer conteúdo do jogo com um programa, em vez de à mão: níveis, mapas, objetos. A p.6 põe-na na IA para o desenho de níveis: gerar ambientes, criar assets e estimar a dificuldade. Os números «ao calhas» de um computador são uma sequência fixa que começa num número, a semente: a mesma semente dá sempre os mesmos números, e por isso o mesmo conteúdo. Como um baralho baralhado sempre da mesma maneira a partir de um código. Fora dos slides: é a semente que deixa usar PCG em rede ([`p10_ia.md`](../p10_ia.md#pcg-a-arena-da-pinta-gerada-por-semente)).
- **A arena da Pinta.** O `generate_arena(seed)`, em `party/minigames/paint/arena.py`, põe três blocos retangulares na metade esquerda, cada um com o seu espelho na direita, para a arena ser igual para os dois. As regras: 2 casas de folga entre blocos e às bordas, e longe das partidas e das marcas. Com 2 casas de folga, nenhum bloco fecha um canto, e um teste confirma, com um flood fill, que o chão fica ligado em 200 sementes. Gerar custa cerca de 50 µs, uma vez por partida. O estado leva só a semente, 4 bytes, e o lobby manda-a uma vez, no `Start`; os blocos como casas bloqueadas eram mais 1200 bytes por estado, que deixava de caber num datagrama. Contra a IA, cada partida sorteia uma semente (ADR 0046; [`arena.md`](../codigo/party/minigames/paint/arena.md)).

**Perguntas**

1. **O que é um NPC, e o que pede a P10 à sua IA?**
   <details><summary>Resposta</summary>

   - «Uma personagem que o jogador não controla. A P10 pede que não seja pré-programada, seja menos previsível, fique mais esperta e reaja a qualquer situação que o jogador crie. A IA do hóquei reage: antes rematava ao meio, e um jogador parado nunca sofria golo; agora remata para o lado livre da baliza.»
   - Ler: [`p10_ia.md`, NPC](../p10_ia.md#npc-a-ia-do-hóquei-que-prevê-o-disco-simulando-a-física-pp45)
   </details>

2. **Como é que a IA do hóquei prevê o disco?**
   <details><summary>Resposta</summary>

   - «Corre a física do próprio jogo num mundo à parte, com a mesma pista, o mesmo disco e o mesmo passo, até o disco cruzar a sua linha de guarda. Os ressaltos nas paredes, nas barras e no L entram sem contas à parte. Corre uma vez por remate, porque entre dois choques o caminho não muda, e custa 3,7 a 4,8 ms.»
   - Ler: [`ai.md`](../codigo/party/minigames/hockey/ai.md)
   </details>

3. **Como funciona o A\*?**
   <details><summary>Resposta</summary>

   - «É uma procura informada: tira sempre das casas por explorar a de menor f = g + h, em que g é o custo desde a partida e h é a heurística, uma estimativa do que falta. Se a heurística nunca exagera, o caminho é o mais barato. Com h = 0, é o algoritmo de Dijkstra.»
   - Ler: [`p10_ia.md`, A\*](../p10_ia.md#a-a-ia-da-pinta-encontra-o-caminho-à-volta-dos-blocos-p13)
   </details>

4. **Porque a distância octil, e não a de Manhattan?**
   <details><summary>Resposta</summary>

   - «A grelha da Pinta tem 8 direções, e a diagonal custa √2. A distância octil anda em diagonal até ficar alinhada e a direito o resto: é exata num chão vazio e nunca exagera. A de Manhattan só conta passos a direito e exagerava com diagonais, e o caminho deixava de ser o mais curto. Um caminho leva 0,26 ms de mediana.»
   - Ler: [`pathfinding.md`](../codigo/party/minigames/paint/pathfinding.md)
   </details>

5. **Como geram a arena, e porque só vai a semente pela rede?**
   <details><summary>Resposta</summary>

   - «O gerador põe três blocos na metade esquerda, cada um com o seu espelho na direita, para a arena ser justa para os dois. Os números ao acaso de um computador são uma sequência fixa que começa na semente, e a mesma semente dá sempre a mesma arena. Por isso basta mandar a semente, 4 bytes, uma vez, quando a partida começa.»
   - Ler: [`p10_ia.md`, PCG](../p10_ia.md#pcg-a-arena-da-pinta-gerada-por-semente) · [`arena.md`](../codigo/party/minigames/paint/arena.md)
   </details>

## 15. IA da petanca: procurar e aprender · ~75 s (+35 s)

**Dizer**

- A petanca é um problema de procura: o estado é a mesa, os operadores são dez lançamentos, o sucessor sai da física verdadeira e o custo são os lançamentos simulados.
- O fácil e o médio fazem MINIMAX, a 1 e a 2 lançamentos: o médio conta com a melhor resposta do adversário.
- O difícil faz MCTS, com 60 iterações: em vez de avaliar a mesa, joga a ronda até ao fim, com lançamentos ao acaso, e conta as vitórias.
- Medimos: o difícil ganha 10–0 ao NPC simples, mas perde 0–10 ao fácil e ao médio. Os rollouts ao acaso avaliam a mesa como se os jogadores falhassem muito, e as nossas IAs quase não falham.
- Uma rede neuronal, de 2 entradas, duas camadas de 12 e 2 saídas, diz com que mira e força a bola chega ao ponto escolhido. Falha 1,6 unidades em média, contra 1,2 da fórmula: está lá por ser matéria.
- O corte alpha-beta não está nos slides e ficou de fora.
- *(se houver tempo)* O MINIMAX avalia a folha pela última palavra: o resultado da ronda se as bolas que faltam forem todas bem lançadas. Entre jogadores que não falham, o ponto fica com quem tem a última bola, e o MCTS não o vê.
- *(se houver tempo)* O custo cresce com a procura: o fácil simula 10 lançamentos e pensa 0,21 s; o médio, 79 e 1,73 s; o difícil, 153 e 3,2 s. O jogo não para: a procura pensa aos bocados, um passo por tick.

**Perceber**

- **Agente que resolve problemas (P10 p.9).** Descreve-se em quatro peças: o estado, como está o mundo; os operadores, o que pode fazer; a função sucessora, em que estado fica depois de cada operador; e o custo. Procurar é experimentar operadores a partir do estado e ver onde se chega. Na petanca, o estado é a `Table` (o bolim, as bolas, quem lança, as bolas que faltam); os operadores são 10 lançamentos, 9 para parar à volta do bolim e 1 tiro à bola do adversário mais perto; o sucessor é o `LookAhead.throw`, que lança numa cópia do jogo, com a física, as pedras e as regras verdadeiras; o custo são os lançamentos simulados. Simula-se porque os choques, o bolim que foge e as pedras não têm fórmula simples (ADR 0050; [`p10_ia.md`](../p10_ia.md#agente-que-resolve-problemas-árvore-de-jogo-e-minimax-a-petanca-nos-níveis-fácil-e-médio-pp911), [`search.md`](../codigo/party/minigames/petanque/search.md)).
- **Árvore de jogo e MINIMAX (P10 p.11).** Num jogo a dois, o outro também joga, e contra nós. A árvore de jogo tem, em cada nível, as jogadas de quem joga. O MINIMAX sobe-a das folhas para a raiz: num nó nosso fica com o maior valor (MAX), num do adversário com o menor (MIN), porque ele escolhe o que é pior para nós. Escolhe a jogada cuja pior resposta é a menos má. O fácil olha 1 lançamento à frente, e o médio 2. Na petanca lança quem não tem o ponto (ADR 0045), por isso os nós MAX e MIN nem sempre alternam: pode haver dois MAX seguidos.
- **Função de avaliação (P10 p.10).** Dá um valor a uma folha da árvore sem jogar até ao fim, a «board evaluation» do slide. É uma estimativa, e quanto melhor, mais forte a IA. A nossa é a «última palavra» (`last_word`): o resultado da ronda se todas as bolas que faltam forem bem lançadas. O ponto troca de lado a cada bola e fica com quem tem a última; desempata a bola mais perto do bolim.
- **Efeito de horizonte** *(fora dos slides)*. A árvore acaba numa profundidade, e uma avaliação que ignora o que vem depois engana a procura. A primeira avaliação, os pontos que a ronda daria se acabasse ali, fez o médio perder 0–10 ao fácil: a árvore acabava na resposta do adversário, que parecia sempre um desastre, e o médio preferia anular a ronda. Com a última palavra, ganhou 10–0 (ADR 0050).
- **Corte alpha-beta** *(fora dos slides)*. Uma melhoria do MINIMAX que deixa de explorar um ramo assim que se sabe que ele não pode mudar a escolha, porque o outro lado nunca o deixaria acontecer. Dava o mesmo lançamento com menos nós. Ficou de fora por não estar nos slides.
- **Os números do MINIMAX.** Medidos a 1 dez com `python -m tools.measure_petanque_ai`, 10 partidas por confronto, com os lados trocados. O fácil simula 10 lançamentos por jogada e pensa 0,21 s; o médio simula 79 em média, 110 no máximo, e pensa 1,73 s. Um lançamento simulado custa 3,4 ms. A procura pensa aos bocados: é um gerador, que pausa a cada 60 ticks simulados, e a IA dá-lhe um passo por tick do jogo; o tick fica nos 5,4 ms no percentil 99, e o jogo não para ([`bases.md`, Geradores](../bases.md#geradores-yield-e-yield-from)).
- **Monte Carlo (P10 p.15).** Estimar um valor pela média de muitas tentativas ao acaso. Para saber quanto vale uma posição, joga-se até ao fim ao calhas muitas vezes e conta-se quantas se ganham. Como saber a probabilidade de tirar mais de 4 num dado, lançando-o muitas vezes.
- **MCTS (P10 p.12).** *Monte Carlo Tree Search*: uma árvore que cresce em quatro fases, repetidas muitas vezes. Seleção: desce pelos ramos que prometem. Expansão: junta um nó novo. Simulação, o rollout: joga dali até ao fim, ao calhas. Retropropagação: soma o resultado a cada nó do caminho. Ao contrário do MINIMAX, não precisa de função de avaliação, porque o fim da ronda diz quem ganhou; em troca, as estimativas são ruidosas. O nosso faz 60 iterações por jogada, com semente fixa, e escolhe o lançamento da raiz mais experimentado. Os rollouts lançam a pontos ao acaso perto do bolim, porque ao acaso a sério quase nenhuma bola lá chegava, e o prémio é 1, 0 ou 0,5 por ronda ganha, perdida ou sem pontos. Usa os mesmos operadores, o mesmo sucessor e a mesma mesa do MINIMAX, por isso a comparação mede o método. Está em `party/minigames/petanque/mcts.py` (ADR 0051; [`p10_ia.md`](../p10_ia.md#mcts-e-monte-carlo-a-petanca-no-nível-difícil-comparada-com-o-minimax-p12-p15), [`mcts.md`](../codigo/party/minigames/petanque/mcts.md)).
- **UCB1** *(fora dos slides)*. A regra da seleção: a média dos prémios de um ramo mais um bónus, C·√(ln N / n), em que N são as visitas ao pai e n as do ramo. O bónus é maior num ramo pouco experimentado. Usamos C = 0,7: com o √2 habitual, as 60 iterações espalhavam-se quase por igual pelos 10 lançamentos.
- **Porque o difícil perde.** Medido a 1 dez: o difícil ganha 10–0 ao NPC simples e perde 0–10 ao fácil e ao médio (1–9 ao médio com a fórmula, antes da rede). Os rollouts ao calhas avaliam cada mesa como se os jogadores falhassem muito. As nossas IAs quase não falham, e o MINIMAX avalia como se ninguém falhasse. Entre jogadores assim, ganha quem tem a última bola, e o MCTS não o vê. Ficou de fora uma variante com rollouts de um lançamento e depois a avaliação do MINIMAX, que chegava ao nível do médio mas saía dos slides; a escolha foi do António (ADR 0051). O difícil simula 153 lançamentos por jogada, até 307, e pensa 3,2 s, até 6,7 s.
- **Neurónio e rede neuronal (P10 p.14).** Um neurónio artificial soma as entradas, cada uma multiplicada por um peso, mais um número fixo, o viés, e passa a soma por uma função de ativação; a nossa é o `tanh`, uma curva em S entre −1 e 1. Sem ativação, a rede inteira seria uma reta. A rede põe os neurónios em camadas, a de entrada, as escondidas e a de saída, e cada camada recebe tudo o que a anterior dá. É um perceptrão multicamada (MLP).
- **A nossa rede.** 2 entradas, o ponto onde se quer a bola; duas camadas escondidas de 12, com `tanh`; e 2 saídas, a mira e a força: 218 pesos e vieses, escritos à mão em Python, sem NumPy. Está em `party/minigames/petanque/net.py`, com os pesos no `net.json`, e o jogo só corre a passagem para a frente, em 28,5 µs. A procura, MINIMAX ou MCTS, escolhe onde pôr a bola, e a rede diz como lá chegar (ADR 0052; [`p10_ia.md`](../p10_ia.md#redes-neuronais-a-mira-e-a-força-da-petanca-p14), [`net.md`](../codigo/party/minigames/petanque/net.md)).
- **Treinar: descida do gradiente e retropropagação (P10 p.14).** Treinar é ajustar os pesos com exemplos. Para cada exemplo, mede-se o erro entre a saída e o alvo, e cada peso anda um passo pequeno no sentido que baixa o erro: a descida do gradiente. A retropropagação é a forma de saber esse sentido para todos os pesos de uma vez, levando o erro da saída para trás, camada a camada. Os exemplos são 3000 lançamentos ao calhas, simulados na física do jogo, e a rede aprende o caminho inverso, do ponto onde a bola parou para o lançamento. O treino, 600 épocas, corre uma vez, fora do jogo, em cerca de 2,5 minutos.
- **Porque uma rede, se a fórmula acerta mais.** Para um lançamento num campo vazio, a física tem solução exata, e o NPC simples usa-a. A rede aproxima-a com exemplos, e por isso compara-se com ela. Em 500 lançamentos que nunca viu, falha por 1,61 unidades em média (3,26 no percentil 90), contra 1,17 (2,49) da fórmula. Com a rede, o médio ganha 8–2 ao fácil, contra 10–0 com a fórmula: os lançamentos ficam um pouco menos certos. Está lá por ser matéria, e seria a escolha certa se não houvesse fórmula, com vento ou com um chão irregular ([README, Medições](../../../README.md#medições)).
- **O NPC simples.** O adversário de referência das medições: calcula a carga pela inversa da travagem, v²/2f, e erra um pouco de cada vez, de uma lista fixa, para as medições se repetirem ([`p10_ia.md`](../p10_ia.md#npc-simples-a-ia-da-petanca-que-inverte-a-física-pp45)).

**Perguntas**

1. **Porque é que a petanca é um problema de procura?**
   <details><summary>Resposta</summary>

   - «Descreve-se nas quatro peças da P10. O estado é a mesa: o bolim, as bolas, quem lança e as bolas que faltam. Os operadores são 10 lançamentos: 9 para parar à volta do bolim e 1 tiro à bola do adversário mais perto. O sucessor lança numa cópia do jogo, com a física verdadeira. O custo são os lançamentos simulados.»
   - Ler: [`p10_ia.md`, MINIMAX](../p10_ia.md#agente-que-resolve-problemas-árvore-de-jogo-e-minimax-a-petanca-nos-níveis-fácil-e-médio-pp911)
   </details>

2. **Como funciona o MINIMAX, e o que é a função de avaliação?**
   <details><summary>Resposta</summary>

   - «O MINIMAX sobe a árvore de jogo: num nó nosso fica com o maior valor, num do adversário com o menor, e escolhe a jogada cuja pior resposta é a menos má. O fácil olha 1 lançamento à frente, e o médio 2. A função de avaliação dá valor a uma folha: a nossa é o resultado da ronda se todas as bolas que faltam forem bem lançadas.»
   - Ler: [`p10_ia.md`, MINIMAX](../p10_ia.md#agente-que-resolve-problemas-árvore-de-jogo-e-minimax-a-petanca-nos-níveis-fácil-e-médio-pp911)
   </details>

3. **O que é o MCTS?**
   <details><summary>Resposta</summary>

   - «É uma árvore que cresce em quatro fases, repetidas muitas vezes. A seleção desce pelos ramos que prometem; a expansão junta um nó; a simulação joga dali até ao fim, ao acaso; a retropropagação soma o resultado aos nós do caminho. Não precisa de função de avaliação, porque o fim da ronda diz quem ganhou. O nosso faz 60 iterações e escolhe o lançamento mais experimentado.»
   - Ler: [`p10_ia.md`, MCTS](../p10_ia.md#mcts-e-monte-carlo-a-petanca-no-nível-difícil-comparada-com-o-minimax-p12-p15)
   </details>

4. **Porque é que o difícil perde para o fácil e para o médio?**
   <details><summary>Resposta</summary>

   - «Medimos: ganha 10–0 ao NPC simples e perde 0–10 ao fácil e ao médio. Os rollouts ao acaso avaliam a mesa como se os jogadores falhassem muito, e as nossas IAs quase não falham. Entre jogadores que não falham, o ponto fica com quem tem a última bola, e o MCTS não o vê. Uma variante que chegava ao nível do médio ficou de fora, porque saía dos slides.»
   - Ler: [ADR 0051](../../decisoes/adr_0051_mcts_da_petanca.md)
   </details>

5. **O que é uma rede neuronal, e porque a usam, se a fórmula acerta mais?**
   <details><summary>Resposta</summary>

   - «Um neurónio soma as entradas, cada uma vezes um peso, mais um viés, e passa a soma por uma ativação, o `tanh`. A nossa tem 2 entradas, duas camadas de 12 e 2 saídas: do ponto à mira e à força. Treina-se com 3000 lançamentos simulados, por descida do gradiente e retropropagação. Falha 1,6 unidades, contra 1,2 da fórmula: está lá por ser matéria.»
   - Ler: [`p10_ia.md`, Redes neuronais](../p10_ia.md#redes-neuronais-a-mira-e-a-força-da-petanca-p14)
   </details>

## 16. Multimédia, medições e o que ficou de fora · ~40 s (+20 s)

**Dizer**

- As imagens e os sons fazem-nos scripts nossos, e o jogo carrega-os, como na PyGame 101.
- A faísca de um toque é uma folha de seis imagens, cortada e animada como Sprite. Os números do marcador são meio transparentes.
- São 12 sons em WAV, tocados no mixer, e os menus têm um canal só deles.
- Um tick do hóquei gasta cerca de 0,14 ms, menos de 1% de um frame a 60 FPS.
- Ficaram de fora o corte alpha-beta e a previsão no cliente, que não estão nos slides.
- *(se houver tempo)* A animação segue o tempo do jogo, e não os frames desenhados: a faísca dura 0,15 s a 60 e a 240 Hz.
- *(se houver tempo)* Sem placa de som, ou com um ficheiro em falta, o jogo corre mudo, pelo serviço nulo do Service Locator.
- Obrigado. Ficamos para as perguntas.

**Perceber**

- **Imagem, Surface e blit (PyGame 101 p.5).** Uma imagem é uma grelha de píxeis, e cada píxel guarda uma cor em três números de 0 a 255: vermelho, verde e azul. No pygame, uma imagem é uma `Surface`, e a janela também. Desenhar é copiar os píxeis de uma surface para outra, numa posição: o `blit` ([`multimedia.md`](../multimedia.md#imagens-transparência-e-animação-pygame-101-pp59-ficha)).
- **`convert` e `convert_alpha` (PyGame 101 p.7).** Cada surface guarda os píxeis num formato. Se o da imagem e o da janela forem diferentes, cada `blit` converte píxel a píxel, em cada frame. O `convert()` converte uma vez, ao carregar, e por isso precisa da janela já aberta. O fundo dos menus, opaco, usa o `convert()`; a folha da faísca, transparente, o `convert_alpha()`, que guarda o alfa de cada píxel. Está em `party/core/images.py` ([`images.md`](../codigo/party/core/images.md)).
- **Transparência e alfa** *(ficha; os slides não a explicam)*. Um quarto número por píxel, o alfa, diz quanto ele tapa: 0 é invisível, 255 tapa tudo, e no meio as cores misturam-se. O pygame tem três formas: a colorkey, uma cor que nunca se desenha, com as bordas em escada; o alfa da surface inteira, com o `set_alpha`; e o alfa por píxel. Os números do marcador usam o `set_alpha`, a 160 de 255, para o disco se ver quando passa por baixo ([`hud.md`](../codigo/party/core/hud.md)). A faísca usa o alfa por píxel, e a colorkey ficou de fora pelas bordas em escada.
- **Sprite e Group (PyGame 101 pp.6–9).** Um `Sprite` é um objeto que se desenha: o `image` diz o quê, o `rect` diz onde, e o `update` muda-o de um frame para o outro. Um `Group` junta sprites: o `update` do grupo chama o de cada um, e o `draw` desenha-os todos. O `kill` tira um sprite dos grupos. Cada toque do disco num taco ou numa parede cria uma `SparkSprite` no renderer do hóquei, no tick em que o toque começa, e o `kill` tira-a no fim ([`renderer.md`](../codigo/party/minigames/hockey/renderer.md)).
- **Animação e sprite sheet** *(ficha; fora dos slides)*. Uma animação 2D é uma lista de imagens mostradas uma a seguir à outra, como um livro de folhear. A sprite sheet, a folha de imagens, junta os frames lado a lado, e o jogo corta-a: a nossa tem 6 frames, cortados com `subsurface`, que não copia píxeis. O frame escolhe-se pelo tempo do jogo, 25 ms cada, e não pelos frames desenhados: a faísca dura 0,15 s a 60 e a 240 Hz. Pelos frames desenhados, a 240 Hz acabava quatro vezes mais depressa.
- **De onde vêm as imagens e os sons.** De dois scripts nossos, fora do jogo, o `tools/make_images.py` e o `tools/make_sounds.py`, que gravam PNG e WAV no repositório e dão sempre os mesmos ficheiros. Como as ferramentas de medição, não se explicam nem se entregam (ADR 0062). O jogo só os carrega, como na PyGame 101. Há uma imagem por tópico, o fundo dos menus e a folha da faísca, com 44 KiB ao todo (ADR 0060). Não há imagens nem sons de terceiros.
- **Som digital** *(ficha; fora dos slides)*. O som é o ar a vibrar, e guardá-lo é medir a vibração muitas vezes por segundo; cada medida é uma amostra. Os nossos WAV têm 22 050 amostras por segundo, de 16 bits, mono; um CD tem 44 100. Um WAV guarda as amostras, com a taxa, os bits e os canais num cabeçalho ([`multimedia.md`](../multimedia.md#som-pygame-101-p14-ficha)).
- **O mixer (PyGame 101 p.14).** O slide abre o mixer com `mixer.init()`, toca um som lido de um ficheiro com `Sound("filename").play()` e cala tudo com `mixer.stop()`. O mixer mistura vários sons ao mesmo tempo, cada um num canal seu. O nosso `MixerAudio`, em `party/core/mixer_audio.py`, pede ao mixer o formato dos WAV, para carregar não converter nada, e lê os 12 sons no arranque: o `play` só começa um som que já está em memória. Os menus têm um canal guardado só para eles, e tocam a 0,6 do volume, para nunca taparem um golo. Ler WAV, em vez de calcular as amostras no arranque, baixou o arranque do áudio de 44,2 para 0,5 ms (5 dez, PC 1; [`mixer_audio.md`](../codigo/party/core/mixer_audio.md)).
- **Os sons do hóquei.** Seis sons só dele, tirados dos estados, como o desenho: cada toque soa no primeiro tick do contacto, e ouvem-se nos dois PCs de uma partida em rede (ADR 0056). A Pinta e a petanca não têm sons próprios, porque repetiam o mesmo tópico (#150); os três têm o som do golo e do fim (#41).
- **Sem placa de som.** O mixer não abre, e o jogo fica com o serviço nulo do Service Locator (slide 7): corre mudo, em vez de parar. O mesmo se faltar um WAV, com um aviso no terminal (ADR 0055).
- **Hardware (P2 pp.5–9).** A P2 mostra que os jogos sempre tiveram de caber no hardware. No nosso PC, os limites que pesaram são o tempo de um frame (slide 6), o tamanho de um datagrama (slide 13) e a placa de som, que pode ser mono, estéreo ou não existir; a memória não aperta ([README, Hardware](../../../README.md#hardware), [`p02_hardware.md`](../p02_hardware.md)).
- **O tick, outra vez.** 139,6 a 143,2 µs no hóquei, medidos a 3 dez no PC 1: 0,84 a 0,86% de um frame a 60 FPS (slide 6; [README, Medições](../../../README.md#medições)).
- **Previsão no cliente** *(fora dos slides)*. O convidado mexeria o seu taco logo, sem esperar pelo estado do anfitrião, e corrigiria quando o estado chegasse. Não está nos slides: a P8 p.21 só lista os «predictive state updates», para poupar dados, entre os temas de investigação. Sem ela, o convidado vê o seu taco com 84 a 117 ms de atraso, em contas com o RTT do hotspot; o ensaio da #23 diz se se aceita (ADR 0026 e 0027; [`design.md`](../../design.md#fora-do-código)).
- **Corte alpha-beta.** Explicado no slide 15.

**Perguntas**

1. **O que é uma Surface, e o que faz o blit?**
   <details><summary>Resposta</summary>

   - «Uma imagem é uma grelha de píxeis, cada um com três números de 0 a 255: vermelho, verde e azul. No pygame, uma imagem é uma `Surface`, e a janela também. Desenhar é copiar os píxeis de uma surface para outra, numa posição: é o `blit`. O `convert`, ao carregar, põe a imagem no formato da janela, para o `blit` não converter em cada frame.»
   - Ler: [`multimedia.md`, Imagens](../multimedia.md#imagens-transparência-e-animação-pygame-101-pp59-ficha)
   </details>

2. **O que são um Sprite e uma sprite sheet, e como animam a faísca?**
   <details><summary>Resposta</summary>

   - «Um `Sprite` é um objeto que se desenha: o `image` diz o quê, o `rect` diz onde, e o `update` muda-o. A sprite sheet junta os frames de uma animação lado a lado; a da faísca tem 6, cortados com `subsurface`. O frame escolhe-se pelo tempo do jogo, 25 ms cada, e por isso a faísca dura 0,15 s a 60 e a 240 Hz.»
   - Ler: [`multimedia.md`, Imagens](../multimedia.md#imagens-transparência-e-animação-pygame-101-pp59-ficha)
   </details>

3. **O que é o alfa, e onde o usam?**
   <details><summary>Resposta</summary>

   - «Um quarto número por píxel diz quanto ele tapa: 0 é invisível, 255 tapa tudo, e no meio as cores misturam-se. Os números do marcador usam o alfa da surface inteira, a 160, para o disco se ver quando passa por baixo. A faísca usa o alfa por píxel; a colorkey ficou de fora pelas bordas em escada.»
   - Ler: [`multimedia.md`, Imagens](../multimedia.md#imagens-transparência-e-animação-pygame-101-pp59-ficha)
   </details>

4. **Como tocam o som, e o que acontece sem placa de som?**
   <details><summary>Resposta</summary>

   - «São 12 WAV, lidos no arranque e tocados no mixer, que mistura vários sons, cada um num canal; os menus têm um canal só deles. Sem placa de som, o mixer não abre, e o Service Locator fica com o serviço nulo: o jogo corre mudo, em vez de parar. O mesmo acontece se faltar um WAV.»
   - Ler: [`multimedia.md`, Som](../multimedia.md#som-pygame-101-p14-ficha) · [ADR 0055](../../decisoes/adr_0055_som_sintetizado.md)
   </details>

5. **O que são o corte alpha-beta e a previsão no cliente, e porque ficaram de fora?**
   <details><summary>Resposta</summary>

   - «O alpha-beta melhora o MINIMAX: deixa de explorar um ramo assim que se sabe que ele não pode mudar a escolha. Na previsão no cliente, o convidado mexia o seu taco logo e corrigia quando chegasse o estado. Ficaram de fora porque não estão nos slides. Sem a previsão, o convidado vê o taco com 84 a 117 ms de atraso, em contas.»
   - Ler: [slide 15](#15-ia-da-petanca-procurar-e-aprender--75-s-35-s)
   </details>

## Matéria que pode sair e não está nos slides

O docente pode perguntar qualquer matéria das aulas, mesmo a mais básica. O vocabulário da cadeira já está explicado no «Perceber» dos slides, e a tabela diz onde. Depois, por aula, a matéria que não aparece em nenhum slide: a que usamos sem a mostrar e a que as aulas dão e o jogo não usa, com a razão.

**Onde está o vocabulário da cadeira**

| Matéria | Slide |
|---|---|
| Coesão, acoplamento, encapsulamento, abstração e herança (P3); engine, biblioteca de base, subsistemas e scene graph (P9, P11) | 4 |
| Game Loop, Update Method, Double Buffer, Command, Observer e Event Queue (P4); event loop (P7) | 5 |
| Controller; passo fixo e passo variável | 6 |
| Singleton e Service Locator (P4) | 7 |
| Type Object, Bytecode, Prototype e Flyweight (P4) | 8 |
| Subclass Sandbox e Component (P4); actor, middleware e ECS (P9) | 9 |
| State (P4); FSM, 5-tuplo, DFA, NDFA, Moore e Mealy (P5) | 10 |
| Newton, balística, broad phase, AABB e grelha uniforme (P6, ficha) | 11 |
| Narrow phase, SAT, GJK, convexo e côncavo, deteção contínua e time of impact (P6) | 12 |
| IP, unicast, broadcast, multicast, sockets, TCP, UDP e MTU (P8) | 13 |
| NPC, A\* e PCG (P10) | 14 |
| Procura, MINIMAX, MCTS, Monte Carlo e redes neuronais (P10) | 15 |
| Imagens, transparência, Sprite, animação, som e hardware (PyGame 101, ficha, P2) | 16 |

### P2: a história da programação de jogos

- **Das primeiras máquinas ao microprocessador (P2 pp.2–5).** O primeiro jogo digital foi uma máquina eletromecânica, só de demonstração, para a feira mundial de 1940 em Nova Iorque (p.2). O primeiro aparelho para casa surge em 1967, e logo a seguir a Atari, conhecida como a primeira consola doméstica (p.2). Nos mainframes há jogos só de texto, escritos em FORTRAN (p.3); nas arcadas, os jogos são o próprio hardware, presos à resolução do ecrã de tubo, com um joystick (p.4). O microprocessador muda tudo: a Atari 2600 guarda o jogo numa ROM, e trocar de jogo passa a ser trocar de software. Mas tem 2 K de memória, 228 × 160 píxeis e nenhum framebuffer, a memória com a imagem inteira, por isso o jogo desenha ao ritmo do feixe do ecrã (p.5). Os computadores de casa trazem o BASIC, e os donos fazem os seus próprios jogos (p.5).
- **O PC e a rede (P2 pp.6–8).** No PC, o C aproveita melhor a máquina e a placa VGA: o Mode 13h dá 320 × 200 píxeis, 256 cores e um byte por píxel, numa memória de vídeo linear (p.6). Os jogos em rede começam nas BBS, passam às redes locais com o IPX, anterior ao TCP/IP, e chegam à Internet com o Windows 95, que já traz o TCP/IP (p.7). A primeira consola com modem é de 1998, e em 2001, segundo o slide, aparece o primeiro MMORPG, um jogo de papéis online com milhares de jogadores ao mesmo tempo (p.8).
- **O telemóvel e o futuro (P2 pp.9–10).** No telemóvel voltam os limites antigos: CPU e memória curtas, ecrã pequeno e bateria (p.9). Os caminhos que a p.10 aponta: AR/VR, 5G, jogos na nuvem, assistentes de voz e IA.
- **O que a história ensina (P2 p.11).** Quatro desafios fizeram a indústria: aproveitar todo o hardware, fazer para várias plataformas, o multijogador como sistema distribuído, e o 3D e a VR/AR. No nosso jogo, os limites do hardware estão no slide 16; o multijogador é um sistema distribuído de dois PCs, com o anfitrião como autoridade (slide 13); o SDL corre em vários sistemas (P11 p.14); e o 3D e a VR ficam de fora, porque o jogo é 2D ([`p02_hardware.md`](../p02_hardware.md)).

**Perguntas**

1. **Como eram os primeiros jogos, e o que mudou com o microprocessador?**
   <details><summary>Resposta</summary>

   - «O primeiro jogo digital foi uma máquina eletromecânica de demonstração, em 1940. Nos mainframes havia jogos só de texto, em FORTRAN; nas arcadas, o jogo era o próprio hardware. Com o microprocessador, a Atari 2600 guarda o jogo numa ROM, e trocar de jogo passa a ser trocar de software. Mas tinha 2 K de memória e nenhum framebuffer, a memória com a imagem inteira: desenhava ao ritmo do feixe do ecrã.»
   - Ler: [`p02_hardware.md`](../p02_hardware.md)
   </details>

2. **O que trouxeram o PC e a rede aos jogos?**
   <details><summary>Resposta</summary>

   - «No PC, o C aproveita melhor a máquina, e a placa VGA dá o Mode 13h: 320 × 200 píxeis, 256 cores e um byte por píxel, numa memória de vídeo linear. Os jogos em rede começam nas BBS, passam às redes locais com o IPX, anterior ao TCP/IP, e chegam à Internet com o Windows 95, que já traz o TCP/IP.»
   - Ler: [`p02_hardware.md`](../p02_hardware.md)
   </details>

3. **Que limites voltam no telemóvel, e para onde vai a programação de jogos?**
   <details><summary>Resposta</summary>

   - «No telemóvel voltam os limites antigos: CPU e memória curtas, ecrã pequeno e bateria. Para o futuro, a P2 aponta a AR e a VR, o 5G, os jogos na nuvem, os assistentes de voz e a IA.»
   - Ler: [`p02_hardware.md`](../p02_hardware.md)
   </details>

4. **Que desafios fizeram a indústria, segundo a P2, e onde estão no vosso jogo?**
   <details><summary>Resposta</summary>

   - «Aproveitar todo o hardware, fazer para várias plataformas, o multijogador como sistema distribuído, e o 3D e a VR/AR. No nosso, os limites do hardware que pesaram são o tempo de um frame, o tamanho de um datagrama e a placa de som. O multijogador são dois PCs, com o anfitrião como autoridade. O SDL corre em vários sistemas. O 3D fica de fora: o jogo é 2D.»
   - Ler: [slide 16](#16-multimédia-medições-e-o-que-ficou-de-fora--40-s-20-s) · [`p02_hardware.md`](../p02_hardware.md)
   </details>

### P3: o objeto

- **Objeto: estado e comportamento (P3 pp.2–4).** A OOP é uma maneira de arrumar o código para ele ser fácil de mudar e de manter (p.2). Um objeto junta estado, as características, e comportamento, as ações: um computador está ligado ou desligado, e liga-se ou desliga-se (p.3). Serve para ter código que se percebe, se estende e se reutiliza sem copiar e colar, o DRY, *Don't Repeat Yourself* (p.4). Em Python, a classe é o molde e o objeto cada coisa feita a partir dele; o estado são os atributos e o comportamento os métodos. No nosso jogo, um nó da interface guarda a posição em relação ao pai, se se vê, o pai e os filhos, e sabe pendurar um filho, tirá-lo e desenhar-se. A mesma classe serve os menus e o marcador ([`p03_oop.md`](../p03_oop.md#objetos-estado-e-comportamento-pp24)).

**Perguntas**

A coesão, o encapsulamento e a herança estão no «Perceber» do slide 4, mas nenhuma pergunta desse slide as trata; a abstração é a pergunta 1 do slide 6.

1. **O que é um objeto, e para que serve a OOP?**
   <details><summary>Resposta</summary>

   - «A OOP é uma maneira de arrumar o código para ser fácil de mudar e de manter. Um objeto junta estado e comportamento: um computador está ligado ou desligado, e liga-se ou desliga-se. Em Python, a classe é o molde, o estado são os atributos e o comportamento os métodos. Serve para reutilizar sem copiar e colar, o DRY. No nosso, um nó da interface guarda a posição e sabe desenhar-se.»
   - Ler: [`p03_oop.md`, Objetos](../p03_oop.md#objetos-estado-e-comportamento-pp24)
   </details>

2. **O que é a coesão, que tipos há, e onde estão no vosso código?**
   <details><summary>Resposta</summary>

   - «É quanto cada peça faz uma só coisa. A P3 dá seis tipos, do mais desejável ao menos: funcional, informacional, procedimental, temporal, lógica e coincidental. O `landing_point`, que só calcula onde a bola cai, é funcional. O `PhysicsWorld`, os corpos e as operações sobre eles, é informacional. A `app.py`, que junta o que se faz ao arrancar e ao fechar, é temporal. Coincidental, não temos.»
   - Ler: [slide 4](#4-arquitetura-pacotes-e-subsistemas--55-s-30-s) · [`p03_oop.md`, Coesão](../p03_oop.md#coesão-pp57)
   </details>

3. **O que é o encapsulamento, e como o fazem em Python, que não tem privado?**
   <details><summary>Resposta</summary>

   - «É esconder como um objeto está feito. Os minijogos não mexem no marcador: pedem um ponto à base `Minigame`, com o `_award_point`, e a base decide se a partida acabou. Em Python, o privado é uma convenção, o `_` à frente do nome, e os `@property` dão só leitura. O que garante mesmo é o estado imutável: uma dataclass congelada, que ninguém consegue mudar.»
   - Ler: [slide 4](#4-arquitetura-pacotes-e-subsistemas--55-s-30-s) · [`p03_oop.md`, Encapsulamento](../p03_oop.md#encapsulamento-p10)
   </details>

4. **O que é a herança, e quando escolheram composição?**
   <details><summary>Resposta</summary>

   - «Uma classe filha fica com o que a mãe tem e acrescenta o seu. Os três minijogos herdam da `Minigame`, e a cadeia mais funda, a dos ecrãs das salas, tem quatro níveis. Herança quando a filha é um caso da mãe: o hóquei é um minijogo. Composição quando as partes variam umas sem as outras: o jogador da Pinta junta mover, apontar e disparar.»
   - Ler: [slide 4](#4-arquitetura-pacotes-e-subsistemas--55-s-30-s) · [`p03_oop.md`, Herança](../p03_oop.md#herança-p12) · [ADR 0041](../../decisoes/adr_0041_jogador_com_componentes.md)
   </details>

### P7: o que os eventos dão e o jogo não usa

- **Handlers lentos (P7 p.22).** Um handler é o código que reage a um evento. A 60 FPS, um frame dura 16,7 ms, e um handler que grava um ficheiro em 50 ms já passa o frame: o jogo engasga. O slide dá três saídas: fazer menos, fazer aos bocados, ou dar o trabalho a um worker, outra thread. Nenhum handler nosso é lento. O trabalho lento que temos não está em handlers, e usa duas dessas saídas: a procura da petanca pensa aos bocados, um passo por tick (slide 15), e a espera da rede fica numa thread (slide 13).
- **Rajadas de eventos (P7 p.23).** O rato, as colisões ou a rede podem mandar eventos mais depressa do que o jogo os trata, e a fila cresce. O slide pede uma política para cada significado: das posições do rato, que se substituem umas às outras, fica só a última; os resultados do jogo nunca se perdem; e o trabalho por frame tem limite, com uma decisão para quando a fila transborda. Não usamos o rato nem temos rajadas de eventos de jogo. Na rede, os limites estão lá: a partida lê até 30 datagramas por frame, e uma fila do lobby com mais de 16 mensagens acaba a ligação (slide 13).
- **Replay de eventos (P7 p.28).** Voltar a jogar uma partida a partir dos eventos gravados. O slide avisa que isso exige o tempo controlado, o acaso controlado e o mesmo estado inicial. O nosso passo fixo dá o tempo controlado, e a física dá o mesmo resultado a qualquer FPS (slide 6). Mas o jogo não grava eventos nem os volta a jogar: o F3 mostra os estados ([`p07_eventos.md`](../p07_eventos.md#tópicos-da-p7-que-não-usamos)).

**Perguntas**

1. **O que é um handler lento, e o que se faz com ele?**
   <details><summary>Resposta</summary>

   - «Um handler é o código que reage a um evento. A 60 FPS, um frame dura 16,7 ms: um handler de 50 ms passa-o, e o jogo engasga. O slide dá três saídas: fazer menos, fazer aos bocados, ou dar o trabalho a um worker, outra thread. Nenhum handler nosso é lento; o trabalho lento usa duas saídas: a procura da petanca pensa aos bocados, e a espera da rede fica numa thread.»
   - Ler: [`p07_eventos.md`, Handlers lentos e rajadas](../p07_eventos.md#depurar-handlers-lentos-e-rajadas-pp2123)
   </details>

2. **O que se faz quando os eventos chegam em rajada?**
   <details><summary>Resposta</summary>

   - «Os eventos podem chegar mais depressa do que o jogo os trata. O slide pede uma política por significado: do rato fica a última posição; os resultados do jogo nunca se perdem; e o trabalho por frame tem limite. Não temos rato nem rajadas no jogo. Na rede há limites: a partida lê até 30 datagramas por frame, e uma fila do lobby com mais de 16 mensagens acaba a ligação.»
   - Ler: [`p07_eventos.md`, Handlers lentos e rajadas](../p07_eventos.md#depurar-handlers-lentos-e-rajadas-pp2123)
   </details>

3. **O que é o replay de eventos, e o vosso jogo tem?**
   <details><summary>Resposta</summary>

   - «É voltar a jogar uma partida a partir dos eventos gravados. O slide avisa que exige o tempo controlado, o acaso controlado e o mesmo estado inicial. O nosso passo fixo dá o tempo controlado, e a física dá o mesmo resultado a qualquer FPS. Mas o jogo não grava eventos nem os volta a jogar: o F3 mostra os estados.»
   - Ler: [`p07_eventos.md`, Tópicos que não usamos](../p07_eventos.md#tópicos-da-p7-que-não-usamos)
   </details>

### P8: os temas de investigação

- **Os quatro temas da P8 p.21.** A P8 acaba com quatro temas de investigação, que só nomeia e que não são matéria ([README da defesa, Fora do projeto](../README.md#fora-do-projeto)). Fora dos slides, o que são:
  - as *digital fountains*: quem envia gera pedaços codificados sem fim, e quem recebe reconstrói o ficheiro com quaisquer pedaços que lhe cheguem, desde que sejam bastantes, sem pedir reenvios. Servem o multicast, em que não se pode reenviar a cada um o que perdeu;
  - as tabelas de hash distribuídas: uma tabela de chaves e valores repartida pelos PCs, em que qualquer PC encontra em poucos saltos quem guarda uma chave, sem servidor central;
  - os *predictive state updates*: os dois lados preveem o movimento da mesma maneira, e quem envia só manda quando a previsão se afasta do que aconteceu, o que poupa dados;
  - os protocolos P2P: os jogadores falam diretamente uns com os outros, sem servidor.
- **No nosso jogo, nenhum.** Um dos dois PCs faz de servidor, o anfitrião, que corre a simulação e decide tudo (slide 13). Com dois jogadores numa rede local, um servidor central ou repartido não acrescentava nada.

**Perguntas**

1. **Quais são os temas de investigação da P8? Expliquem as digital fountains e as tabelas de hash distribuídas.**
   <details><summary>Resposta</summary>

   - «A P8 acaba com quatro temas, que só nomeia e não são matéria. Numa digital fountain, quem envia gera pedaços codificados sem fim, e quem recebe reconstrói o ficheiro com quaisquer pedaços que cheguem, desde que bastantes, sem pedir reenvios: serve o multicast. Uma tabela de hash distribuída reparte chaves e valores pelos PCs, e qualquer PC encontra em poucos saltos quem guarda uma chave, sem servidor central.»
   - Ler: [README da defesa, Fora do projeto](../README.md#fora-do-projeto)
   </details>

2. **O que são os predictive state updates e o P2P, e porque não usam nenhum dos quatro temas?**
   <details><summary>Resposta</summary>

   - «Nos predictive state updates, os dois lados preveem o movimento da mesma maneira, e quem envia só manda quando a previsão se afasta do que aconteceu: poupa dados. No P2P, os jogadores falam diretamente, sem servidor. Não usamos nenhum: um dos dois PCs, o anfitrião, faz de servidor, corre a simulação e decide tudo. Com dois jogadores numa rede local, um servidor central ou repartido não acrescentava nada.»
   - Ler: [slide 13](#13-rede--75-s-25-s-mais-20-s-de-vídeo) · [README da defesa, Fora do projeto](../README.md#fora-do-projeto)
   </details>

### P9: o que é um engine

- **As três coisas a que se chama engine (P9 pp.2–3).** A p.2 avisa que a palavra serve para coisas diferentes: motores de aplicações, para fazer apps, como o UIKit da Apple ou o React Native; motores de desenho, que só desenham, sem tratar do input, como o Falcor da NVIDIA ou o MiniEngine da Microsoft; e frameworks completos, como o Unreal, o Unity e o Godot. A p.3 define um engine como a plataforma onde uma equipa inteira contribui para o mesmo produto, em camadas. O nosso motor não é nenhum dos três: é o código que os três minijogos partilham, sem editor, sobre o pygame-ce (slide 4; [`p09_engines.md`](../p09_engines.md#subsistemas-e-dependências-pp46-e-916-p3-pp79)).

**Perguntas**

1. **A que se chama engine, e o vosso motor é um?**
   <details><summary>Resposta</summary>

   - «A palavra serve para três coisas: motores de aplicações, como o React Native; motores de desenho, que só desenham, como o Falcor; e frameworks completos, como o Unreal, o Unity e o Godot. A P9 define um engine como a plataforma onde uma equipa inteira contribui para o mesmo produto, em camadas. O nosso não é nenhum dos três: é o código que os três minijogos partilham, sem editor, sobre o pygame-ce.»
   - Ler: [`p09_engines.md`, Subsistemas](../p09_engines.md#subsistemas-e-dependências-pp46-e-916-p3-pp79)
   </details>

### P10: o que a IA dá e o jogo não usa

- **Os jogos na investigação em IA (P10 p.2).** Os jogos foram sempre um dos grandes temas da IA, e dois programas foram marcos: o Deep Blue, da IBM, no xadrez, e o AlphaGo, da Google DeepMind, no Go. *(Fora dos slides)* São da família do que fizemos na petanca: os programas de xadrez assentam no MINIMAX, e o AlphaGo juntava o MCTS a redes neuronais.
- **O NPC companheiro (P10 p.5).** A p.5 divide os NPC em inimigos e companheiros. O companheiro é uma cara amiga num mundo hostil: conversa, comporta-se, reage ao que o jogador faz, ajuda a navegar, a resolver puzzles e a combater, e faz companhia. Os nossos NPC são todos adversários, porque o jogo é de dois, um contra o outro.
- **Criar assets e estimar a dificuldade (P10 p.6).** A p.6 dá três usos da PCG: gerar ambientes, criar assets e estimar a dificuldade. Usamos o primeiro, a arena da Pinta (slide 14). A dificuldade não se estima: o espelho faz a arena igual para os dois. E as imagens e os sons não se geram no jogo: são ficheiros feitos antes (slide 16; [`p10_ia.md`](../p10_ia.md#pcg-a-arena-da-pinta-gerada-por-semente)).
- **A IA na história do jogo (P10 p.7).** A p.7 só nomeia três usos, e as explicações são de fora dos slides: modelar a experiência do jogador, perceber pela forma como joga o que sente e de que gosta; minerar dados, procurar padrões nos dados de muitos jogadores; e a narrativa interativa, uma história que muda com as escolhas do jogador. O nosso jogo não tem história.
- **Redes bayesianas (P10 p.15).** A p.15 só as nomeia, ao lado do MINIMAX e da simulação de Monte Carlo. *(Fora dos slides)* Uma rede bayesiana é um grafo em que cada nó é uma coisa incerta e cada seta diz o que influencia o quê, com as probabilidades de cada nó conforme os pais. Quando se observa alguma coisa, a regra de Bayes atualiza as probabilidades das outras: um guarda que ouve um barulho passa a achar mais provável que o jogador esteja perto. Serve uma IA que não vê tudo. As nossas IAs leem o estado exato, o mesmo que o jogador vê no ecrã (ADR 0008), e não há nada escondido para adivinhar.

**Perguntas**

1. **Que papel tiveram os jogos na investigação em IA?**
   <details><summary>Resposta</summary>

   - «Foram sempre um dos grandes temas da IA, e a P10 dá dois marcos: o Deep Blue, da IBM, no xadrez, e o AlphaGo, da Google DeepMind, no Go. O slide não o diz, mas são da família do que fizemos na petanca: os programas de xadrez assentam no MINIMAX, e o AlphaGo juntava o MCTS a redes neuronais.»
   - Ler: [slide 15](#15-ia-da-petanca-procurar-e-aprender--75-s-35-s)
   </details>

2. **Que tipos de NPC dá a P10, e porque só têm adversários?**
   <details><summary>Resposta</summary>

   - «A P10 divide os NPC em inimigos e companheiros. O companheiro é uma cara amiga num mundo hostil: conversa, reage ao que o jogador faz, ajuda a navegar, a resolver puzzles e a combater, e faz companhia. Os nossos NPC são todos adversários, porque o jogo é de dois, um contra o outro.»
   - Ler: [`p10_ia.md`, NPC](../p10_ia.md#npc-a-ia-do-hóquei-que-prevê-o-disco-simulando-a-física-pp45)
   </details>

3. **Que usos da PCG dá a P10, e quais usam?**
   <details><summary>Resposta</summary>

   - «Três: gerar ambientes, criar assets e estimar a dificuldade. Usamos o primeiro: a arena da Pinta gera-se a partir de uma semente. A dificuldade não se estima, porque o espelho faz a arena igual para os dois. E as imagens e os sons não se geram no jogo: são ficheiros feitos antes.»
   - Ler: [`p10_ia.md`, PCG](../p10_ia.md#pcg-a-arena-da-pinta-gerada-por-semente)
   </details>

4. **Que outros usos da IA nos jogos nomeia a P10?**
   <details><summary>Resposta</summary>

   - «A p.7 nomeia três, sem os explicar. Modelar a experiência do jogador: perceber, pela forma como joga, o que sente e de que gosta. Minerar dados: procurar padrões nos dados de muitos jogadores. E a narrativa interativa: uma história que muda com as escolhas do jogador. O nosso jogo não tem história.»
   </details>

5. **O que é uma rede bayesiana, e porque não a usam?**
   <details><summary>Resposta</summary>

   - «A P10 só a nomeia. É um grafo: cada nó é uma coisa incerta, e cada seta diz o que influencia o quê, com probabilidades. Quando se observa alguma coisa, a regra de Bayes atualiza as outras: um guarda que ouve um barulho acha mais provável o jogador estar perto. Serve uma IA que não vê tudo. As nossas leem o estado exato, sem nada escondido.»
   - Ler: [ADR 0008](../../decisoes/adr_0008_simulacao_e_estado.md)
   </details>

### P11: as APIs gráficas

- **API gráfica (P11 pp.10–13).** A forma de um programa pedir à placa gráfica que desenhe. A P11 dá três. O DirectX, da Microsoft, para Windows e Xbox, com o Direct3D para o 3D e partes para o som e o input (p.11). O OpenGL, do Khronos Group, que corre em vários sistemas, é a base do WebGL dos browsers e tem shaders em GLSL (p.12); um shader é um pequeno programa que corre na placa gráfica *(fora dos slides)*. E o Vulkan, também do Khronos, de mais baixo nível, que gasta menos CPU e GPU do que o OpenGL, desenha em várias threads e é usado pelo Godot e pelo Unity (p.13). No nosso jogo, o SDL esconde-as: desenhamos em surfaces, e o SDL trata do resto ([`p11_bibliotecas.md`](../p11_bibliotecas.md#tópicos-da-p11-que-não-estão-no-código)).
- **Os quatro tipos de biblioteca de base (P11 p.10).** Gráficos (DirectX, OpenGL, Vulkan), input (SDL, GLFW), som (OpenAL, FMOD) e física (Box2D, Bullet). Do SDL, pelo pygame-ce, usamos os gráficos, o input e o som. A física é nossa, porque é a matéria da P6 ([`p11_bibliotecas.md`](../p11_bibliotecas.md)).

**Perguntas**

1. **O que é uma API gráfica, e quais dá a P11?**
   <details><summary>Resposta</summary>

   - «É a forma de um programa pedir à placa gráfica que desenhe. O DirectX, da Microsoft, para Windows e Xbox. O OpenGL, do Khronos, que corre em vários sistemas, é a base do WebGL e tem shaders em GLSL, pequenos programas que correm na placa. E o Vulkan, de mais baixo nível, que gasta menos CPU e GPU do que o OpenGL e desenha em várias threads. No nosso, o SDL esconde-as.»
   - Ler: [`p11_bibliotecas.md`, Tópicos que não estão no código](../p11_bibliotecas.md#tópicos-da-p11-que-não-estão-no-código)
   </details>

2. **Que tipos de biblioteca de base há, e quais usam?**
   <details><summary>Resposta</summary>

   - «A P11 dá quatro: gráficos, como o DirectX, o OpenGL e o Vulkan; input, como o SDL e o GLFW; som, como o OpenAL e o FMOD; e física, como o Box2D e o Bullet. Do SDL, pelo pygame-ce, usamos os gráficos, o input e o som. A física é nossa, porque é a matéria da P6.»
   - Ler: [`p11_bibliotecas.md`](../p11_bibliotecas.md)
   </details>

### Ficha da UC e PyGame 101

- **Vídeo (ficha da UC).** A ficha põe o vídeo entre os artefactos multimédia, com as imagens, a animação e o som; os slides não o tratam. *(Fora dos slides)* Um vídeo é uma sequência de imagens mostradas a um ritmo fixo, quase sempre com som. Para não pesar, um codec guarda só o que muda de uma imagem para a seguinte, com uma imagem inteira de vez em quando, o keyframe: a mesma ideia do chão da Pinta em rede (slide 13). O jogo não tem vídeo; o único é o da rede, no slide 13 ([README da defesa, Fora do projeto](../README.md#fora-do-projeto)).
- **As colisões do pygame (PyGame 101 p.12).** O pygame testa colisões pelos retângulos: o `collidepoint` diz se um ponto está dentro de um retângulo, o `colliderect` se dois retângulos se sobrepõem, e o `spritecollide` que sprites de um grupo tocam num sprite. Um `Rect` tem os lados na horizontal e na vertical: é uma AABB (P6 pp.6–8). Não os usamos. As colisões são a matéria da P6, e as nossas formas são círculos e polígonos, que um retângulo não descreve. E a física corre sem pygame, para se testar sozinha (slide 4; [`p11_bibliotecas.md`](../p11_bibliotecas.md)).

**Perguntas**

1. **A ficha da UC fala de vídeo. O que é, e o vosso jogo tem?**
   <details><summary>Resposta</summary>

   - «A ficha põe o vídeo entre os artefactos multimédia, mas os slides não o tratam. Um vídeo é uma sequência de imagens a um ritmo fixo, quase sempre com som. Para não pesar, o codec guarda só o que muda de uma imagem para a seguinte, com uma imagem inteira de vez em quando, o keyframe: a ideia do chão da Pinta em rede. O jogo não tem vídeo.»
   - Ler: [slide 13](#13-rede--75-s-25-s-mais-20-s-de-vídeo) · [README da defesa, Fora do projeto](../README.md#fora-do-projeto)
   </details>

2. **O pygame tem funções de colisão. Porque não as usam?**
   <details><summary>Resposta</summary>

   - «O pygame testa colisões por retângulos: o `collidepoint` vê se um ponto está dentro, o `colliderect` se dois se sobrepõem, o `spritecollide` que sprites de um grupo tocam num sprite. Um `Rect` é uma AABB. Não os usamos: as colisões são a matéria da P6, as nossas formas são círculos e polígonos, que um retângulo não descreve, e a física corre sem pygame, para se testar sozinha.»
   - Ler: [`p11_bibliotecas.md`](../p11_bibliotecas.md) · [`p06_fisica.md`, Broad phase](../p06_fisica.md#broad-phase-aabb-e-grelha-uniforme-pp48)
   </details>
