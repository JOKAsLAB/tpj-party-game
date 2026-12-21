# Deck da defesa: o que dizer

**Em resumo:** o que se diz em cada slide do deck da defesa, em voz alta, e as perguntas que podem vir a seguir, com uma resposta curta. Os 5 primeiros slides abrem a defesa; os outros são de apoio e explicam tudo do zero, para quem nunca ouviu falar da matéria. Cada fala começa pelo que se vê no ecrã e só depois dá o nome da matéria. O que cada slide mostra está no [`slides.md`](slides.md); a explicação completa de cada tópico, no ficheiro da aula (o dos padrões é o [`p04_padroes.md`](../p04_padroes.md)).

## Como usar

- **Para estudar:** lê a fala em voz alta com o slide à frente e, sem olhar, responde às perguntas. Depois confere. Se a resposta ficou fraca, a secção do padrão no `p04_padroes.md` tem a explicação toda e mais perguntas.
- **Para apresentar:** os 5 primeiros slides abrem a defesa, seguidos, em até 4 min (cerca de 20 s, 30 s, 65 s, 70 s e 15 s; 492 palavras, 3,3 min a 150 palavras por minuto e 3,8 min a 130), e o último, «Hora de jogar», fica no ecrã enquanto se joga. Os outros são de apoio: só se mostram quando a explicação do código não chega, e o [`roteiro.md`](roteiro.md) diz qual. Quem fala cada slide combina-se entre os dois; cada um explica de preferência o que o outro fez.
- **Termos:** os nomes dos padrões ficam em inglês, como nas aulas. Na primeira vez, diz-se também o que o nome quer dizer.
- Cada `##` tem o nome do slide no `slides.md`. No deck, as notas do orador de cada slide têm a fala e as perguntas daqui e, por baixo, o que o `slides.md` diz do slide e não vai no ecrã.

## O jogo

«O nosso projeto é um party game: três minijogos para dois jogadores, vistos de cima. O hóquei e a Pinta a arena jogam-se em tempo real: no hóquei ganha quem marca cinco golos, na Pinta quem pinta mais chão num minuto. A petanca joga-se por turnos, até cinco pontos.»

## Contra a IA ou em rede

«Cada minijogo joga-se de duas maneiras: contra a IA, num PC só, ou em rede, entre dois PCs. À esquerda, as duas IA do hóquei jogam uma contra a outra, com os mesmos comandos que o teclado dá. À direita, uma partida em rede: o PC que cria a sala, o anfitrião, corre as regras; o outro, o convidado, manda os seus comandos e desenha o que recebe. Os três minijogos correm no mesmo motor.»

**Se perguntarem:**
- *Porque é que as regras não usam o pygame?* Para correrem sem janela. A IA pode simular a física para prever o futuro, e o anfitrião de uma partida em rede corre as mesmas regras.
- *A IA vê mais do que o jogador?* Não. Lê a mesma fotografia do jogo que o desenho mostra e dá comandos como o teclado.

## O caminho de uma tecla

«Vamos seguir uma tecla. O jogo é um ciclo, no `app.py`, que dá uma volta por imagem: eventos, atualizar, desenhar. O jogador carrega no A. Nos eventos, a janela tira o A da fila do pygame e dá-o ao ecrã aberto, a partida, que o passa ao teclado. Ao atualizar, o ciclo da partida junta o tempo da imagem num acumulador e corre os ticks que couberem, sessenta por segundo. Em cada tick, o teclado transforma o A num comando, um `Move` para a esquerda, e as regras do hóquei mexem o taco. Sai uma fotografia nova do jogo, que já não muda. Ao desenhar, o desenho pinta-a e o `flip` mostra a imagem toda de uma vez. Se houver golo, os eventos põem-no na fila, e na volta seguinte quem ouve recebe-o; o som pede-se a um serviço. A IA e a rede dão comandos como o teclado, por isso usam o mesmo caminho. A amarelo, o padrão de cada paragem.»

**Se perguntarem:**
- *Porque é que o som do golo vem uma imagem depois?* O golo vai para a fila do pygame e só é entregue no início da volta seguinte, cerca de 17 ms depois a 60 imagens por segundo. Quem publica não espera por quem ouve: é a Event Queue (P4 pp.34–35; P7 p.13).
- *O que faz o acumulador?* Junta o tempo real de cada imagem, dá os ticks inteiros que couberem e guarda o resto para a imagem seguinte; esse resto dá o alpha com que o desenho fica entre as duas últimas fotografias. O acumulador não vem nos slides; o Game Loop está na P4 p.24.
- *Quem chama quem?* A janela, no `app.py`, chama o `update` do ecrã aberto. O ecrã da partida chama o `advance` do ciclo, no `loop.py`, que corre os ticks. Em cada tick, o ciclo pede os comandos aos controladores, executa-os e chama o `update` do minijogo.
- *Porque é que o teclado não mexe o taco diretamente?* Porque o taco também pode ser mexido pela IA ou pela rede. O teclado só diz o que o jogador quer; o hóquei decide o que isso faz.
- *Numa partida em rede, quem corre as regras?* O anfitrião, o PC que cria a sala. O convidado manda os comandos por UDP (na petanca, o lançamento vai por TCP) e desenha as fotografias que recebe.

## A matéria no jogo

«Dos 15 padrões da P4, 14 estão no código. Sete estão no motor e servem os três minijogos; o State está nos ecrãs, e o Subclass Sandbox é a base dos minijogos. Os outros estão no minijogo onde faziam falta, e o Singleton ficou de fora, de propósito. O resto da matéria também está no jogo. Da P5, a IA do hóquei é uma máquina de estados: o taco é Moore e o som é Mealy; os ecrãs e a ronda da petanca são DFA, e os códigos do menu, um NDFA. Da P6, a física é toda nossa, sem pygame: AABB e grelha, SAT, que só corre nos testes, GJK e deteção contínua. A P7 são os eventos; a P8, as salas por multicast, o lobby por TCP e a partida por UDP; a P9, o scene graph e as gotas da Pinta em ECS. Da P10, o A\* e a arena procedural da Pinta, e o MINIMAX, o MCTS e a rede neuronal da petanca.»

**Se perguntarem:**
- *Porque não há Singleton?* Porque esconde a dependência e nunca deixa haver dois: um teste de dois PCs cria duas salas, que falam por uma rede falsa. O único ponto global é o locator do som e das imagens, que deixa criar outro; a sala e os eventos de jogo chegam pelo construtor.

Cada tópico tem, no [`roteiro.md`](roteiro.md), o que dizer, onde está e as perguntas.

## Hora de jogar

«Agora joguem. As teclas estão aqui: W, A, S e D mexem; Q e E rodam a pontaria; o Espaço carrega e, ao largar, lança. O F3 mostra o modo de debug. Depois abrimos o código por onde quiserem.»

**Se perguntarem:**
- *E quem não consegue segurar uma tecla?* Corre-se o jogo com `--tap-to-charge`: o primeiro toque no Espaço começa a carregar e o segundo lança.

## As pastas: o motor

«Antes dos padrões, onde está cada coisa. O jogo está todo na pasta `party`, e aqui está cada ficheiro. O `__main__.py` é por onde o jogo arranca; o `app.py` abre a janela, liga as peças e tem o ciclo principal; o `matches.py` monta cada partida. O `core` é o motor que os três minijogos partilham: o ciclo de jogo, os comandos, o teclado, os eventos, o som e a base dos minijogos. A física está em `physics`, sem pygame: os corpos, o mundo e as colisões. A rede está em `net`: as salas por multicast, o lobby por TCP e a partida por UDP. Os ecrãs estão em `screens`, um objeto por ecrã, e os painéis da interface em `ui`.»

**Se perguntarem:**
- *O `core` sabe que minijogos há?* Só pelo número. O `core` nunca importa um minijogo; conhece apenas o número de cada um, o `MinigameId` em `core/state.py`, que vai no cabeçalho de cada estado pela rede. Um minijogo novo acrescenta lá uma linha, e o resto do motor fica igual.
- *O que é um pacote?* Uma pasta com ficheiros de Python e um `__init__.py`, que aqui está vazio. Cada ficheiro `.py` é um módulo.
- *E os testes?* Estão em `tests/`, fora do jogo, com um ficheiro por módulo, e correm sem janela.

## As pastas: os minijogos

«Cada minijogo tem a sua pasta dentro de `minigames`, e as três têm a mesma forma, como vamos ver a seguir. Cada uma tem também o que só ela usa: no hóquei, a máquina virtual dos power-ups e o modo de debug; na Pinta, o A\*, as gotas em ECS e o jogador feito de componentes; na petanca, o MINIMAX, o MCTS e a rede neuronal. Os ficheiros `.json` guardam em dados o que seria código: os tipos de coisas, o mapa, as pedras e os pesos da rede neuronal. O `.py` com o mesmo nome lê-os e verifica-os ao arrancar. Em `assets` estão as duas imagens e os doze sons, gerados por scripts nossos.»

**Se perguntarem:**
- *E se faltar um som ou uma imagem?* O jogo não para: sem as imagens desenha tudo por código, e sem os sons fica em silêncio, com um aviso no terminal.
- *Onde se muda um som?* Troca-se o ficheiro em `assets/sounds/`, com o mesmo nome, ou muda-se o script que o gera e corre-se outra vez.

## A forma de um minijogo

«Os três minijogos têm a mesma forma. As regras estão sempre no `simulation.py`, que avança o jogo um passo de cada vez. Cada passo deixa uma fotografia, o `state.py`, com o sítio de cada coisa. O `renderer.py` desenha essa fotografia, e o `ai.py` é a IA, que joga como se fosse mais um jogador. Os tipos de coisas, como os obstáculos ou as pedras, estão em ficheiros JSON. Quem sabe onde está uma coisa num minijogo sabe onde está nos outros dois.»

**Se perguntarem:**
- *Porque é que as regras não usam o pygame?* Para correrem sem janela. A IA pode simular a física para prever o futuro, e o anfitrião de uma partida em rede corre as mesmas regras.
- *O que é preciso para um quarto minijogo?* Uma pasta nova com a mesma forma, ligada em quatro ficheiros: `core/state.py`, `screens/texts.py`, `matches.py` e `app.py`.

## Se eu quiser mudar

«Uma pergunta prática: se eu quiser mudar alguma coisa, onde vou? Os tipos de coisas estão em JSON. O mapa do hóquei, por exemplo, é a lista `arena` do `obstacles.json`: mudar uma linha muda a pista, sem tocar no código. Os números têm nome e estão no topo do ficheiro que os usa: a velocidade do taco é o `PADDLE_SPEED` do hóquei, e as teclas estão no `keyboard.py`.»

**Se perguntarem:**
- *E se o JSON tiver um erro?* Cada JSON é lido e verificado quando o jogo arranca, pelo `.py` com o mesmo nome. Um erro aparece logo, com a explicação.
- *Porquê JSON e não código?* Um tipo de obstáculo novo é uma entrada nova em `types`, sem classe nova. É o padrão Type Object, que vem mais à frente.
- *O jogador pode mudar as teclas?* No jogo, não. No código, sim: uma `KeyBindings` nova, que recusa teclas repetidas e as que o jogo guarda, o Esc e o F3. Para quem não consegue segurar uma tecla, há o `--tap-to-charge`: dois toques em vez de segurar o Espaço.

## Game Loop: o problema

«Um jogo é um ciclo que nunca para: lê as teclas, mexe as coisas, desenha. Cada volta é uma imagem. Um PC rápido dá 144 voltas por segundo; um lento, 30. Se cada volta mexesse o disco um bocadinho, no PC rápido o disco andava quase cinco vezes mais depressa. A solução é separar os dois relógios. O jogo anda sempre em passos iguais, de 1/60 de segundo, a que se chama ticks. Em cada volta, o ciclo junta o tempo que passou e corre os ticks que cabem nele. O que sobra fica para a volta seguinte. É como um mealheiro: cada volta mete lá o tempo que passou, por cada 1/60 de segundo inteiro o jogo dá um passo, e o troco fica guardado. No diagrama, o PC rápido corre um tick de vez em quando, e o lento corre dois de cada vez. Ao fim de 1/6 de segundo, os dois correram 10. Este padrão chama-se Game Loop: o ciclo do jogo. No jogo há um só ciclo de jogo: a janela dá uma volta por imagem, e cada partida, contra a IA ou em rede, corre os seus ticks com o mesmo passo fixo. Até o teste de fumo conta os ticks que o ciclo fez.»

**Se perguntarem:**
- *Porque não passos de tamanho variável?* Um PC lento dava passos maiores: o disco podia atravessar paredes, e o mesmo lance dava resultados diferentes conforme o PC.
- *O que é a espiral da morte?* Quando um tick custa mais tempo do que simula, o ciclo nunca recupera. O limite de 0,25 s por volta corta essa dívida: o jogo abranda em vez de congelar.

## Game Loop: no código

«O ciclo está no `app.py`. Enquanto o jogo não acaba, cada volta entrega os eventos de jogo a quem os ouve e as teclas ao ecrã aberto, mede o tempo que passou e passa-o ao ecrã, desenha e mostra a imagem. Numa partida, esse tempo vai para o acumulador, no `loop.py`, mas nunca mais de 0,25 s por volta: se o PC parar, o jogo abranda em vez de tentar recuperar tudo de uma vez. A linha do `divmod` é o coração do padrão: divide o tempo juntado pelo tamanho de um tick e dá duas coisas, quantos ticks correr e o resto, que fica guardado. No GIF, o hóquei corre a 60 ticks por segundo, seja o PC rápido ou lento.»

**Se perguntarem:**
- *O que muda o `TICK_RATE`?* Quantas vezes por segundo se simula, 60, no topo do `loop.py`: muda a precisão e o custo, não a velocidade. Cada tick avança 1/`TICK_RATE` de segundo, e as velocidades estão em unidades por segundo, como o `PADDLE_SPEED`.
- *E em rede?* Só o anfitrião simula, mas os dois PCs contam os ticks ao mesmo ritmo, e cada comando e cada estado levam o número do seu tick.
- *Se o jogo só muda de tick a tick, porque é que o movimento é suave a 144 imagens por segundo?* O desenho mistura os dois últimos estados conforme o que sobrou no acumulador. Chama-se interpolação.
- *Como controlam o ritmo das imagens?* Com o `clock.tick`, logo a seguir ao `flip`: no máximo 120 imagens por segundo sem vsync; com vsync, o ritmo do ecrã (ADR 0059).

## Command: o problema

«Quem mexe o taco? Pode ser o jogador, com o teclado, a IA, ou o outro PC, pela rede. Se o hóquei tivesse de saber de onde vem cada pedido, cada regra ficava escrita três vezes. A ideia do Command é transformar o pedido num objeto. Quem pede só cria o objeto; quem executa só chama o `execute`, sem saber quem o criou. É como o talão de um restaurante: o empregado escreve o pedido, e a cozinha faz o que lá está sem saber a que mesa vai. No diagrama, o teclado, a IA e a rede mandam o mesmo `Move`, e o hóquei só vê a intenção que ele escreve. No jogo, quem cria comandos é o teclado, a IA de cada minijogo e a rede, que os manda em bytes de um PC para o outro. O desfazer da petanca também é um comando, o `Undo`.»

**Se perguntarem:**
- *Que problema resolve?* Há três fontes de pedidos e um só minijogo. Sem o padrão, o minijogo tinha de saber de onde vem cada pedido.
- *Que mais se ganha por o pedido ser um objeto?* Pode guardar-se, pôr-se numa fila ou mandar-se pela rede, e a P4 mostra que também se pode desfazer (p.7). Na petanca, o pedido de desfazer é um comando, o `Undo`, mas o que se repõe é a mesa, e não o comando.

## Command: no código

«O `Move` é um comando: guarda a direção e tem um `execute`, que a escreve na intenção do jogador. Não mexe no taco. Em cada tick, o ciclo passa por cada jogador, pede os comandos ao seu controlador, seja o teclado, a IA ou a rede, e executa-os. Só depois chama as regras do minijogo, que leem as intenções e decidem a velocidade. No GIF, as duas IA jogam hóquei com os mesmos comandos que o teclado dá.»

**Se perguntarem:**
- *Qual é a diferença para o exemplo das aulas?* No exemplo das aulas, o comando mexe o boneco diretamente. Aqui escreve a intenção, por isso o comando não depende da física.
- *Onde estão os outros comandos?* No mesmo ficheiro, `commands.py`: `Aim`, `Charge`, `Release`, `Neutral` e `Undo`.

## Desfazer: o problema

«Na petanca contra a IA, o jogador lança e pode arrepender-se: carrega no U, e a mesa volta a como estava antes do lançamento dele. Mas uma bola mexe muita coisa: choca com outras, empurra o bolim, tira bolas do campo, e a IA pode já ter respondido. Na P4, o desfazer faz parte do Command: cada comando tem um `undo`, que repõe o que o `execute` mudou. Nós fizemos de outra maneira: antes de cada lançamento, a mesa toda vai para uma pilha. É como tirar uma fotografia ao tabuleiro antes de cada jogada: para voltar atrás, não se desfaz jogada a jogada, põe-se tudo como estava na fotografia. No diagrama, a mesa vai para a pilha antes do lançamento do jogador e antes do da IA. O U tira as duas, e a mesa volta a ser a de antes do lançamento do jogador. No jogo, a tecla U cria o comando `Undo`, como qualquer outro, e só a petanca contra a IA o usa. A IA larga a carga se a vez lhe sair a meio.»

**Se perguntarem:**
- *Porque não um `undo` em cada comando, como na P4?* Porque o nosso comando só diz «larga a carga». O que importa desfazer é o que a física fez depois, os choques e as bolas fora, e isso nenhum comando sabe (ADR 0053).
- *Porque só contra a IA?* Em rede, os dois PCs tinham de concordar em desfazer. Contra a IA, só há um jogador a decidir.
- *De onde vem a mesa?* Da procura da IA (P10, ADR 0050). A `Table` e o `set_table` já existiam para a IA experimentar lançamentos numa simulação à parte, sem tocar na partida; o desfazer reaproveitou-os.

## Desfazer: no código

«Quando alguém larga a carga, o jogador ou a IA, e se a partida tem desfazer, a mesa de agora vai para o topo da pilha `_history`, e só depois sai a bola. A mesa é o bolim, as bolas, as que faltam a cada um, quem lança e a pontaria. Quando chega o `Undo`, o `_undo` vê primeiro se o jogador já lançou nesta ronda; se não lançou, não faz nada. Depois tira do topo as mesas dos lançamentos da IA, até chegar à do último lançamento dele, e põe-na no campo; só a pontaria da IA não volta, fica ao centro. No GIF, o jogador lança, a IA responde, e o U repõe a mesa de antes.»

**Se perguntarem:**
- *Onde guardam o que se desfaz?* No `_history`, uma pilha de mesas, que se esvazia a cada ronda nova. Na P4 não há pilha: é o próprio comando que guarda o antes, como o `self.prev` do `Up`.
- *E se o jogador carregar no U com a bola ainda a rolar?* Nada acontece: o `_undo` só corre enquanto se aponta. Uma ronda acabada também não se desfaz, porque já deu os pontos.

## Update Method: o problema

«O ciclo do jogo corre três minijogos com regras diferentes. Se soubesse as regras de cada um, tinha um `if` por minijogo, e um minijogo novo obrigava a mexer nele. A ideia do Update Method é dar a cada minijogo um método, o `update`, que avança um tick sozinho. O ciclo chama-o em cada tick e não sabe qual dos três está a correr. É como um maestro: marca o compasso, e cada músico toca a sua parte; o maestro não precisa de saber tocar violino. No diagrama, o ciclo faz sempre a mesma chamada, e só o minijogo muda. Dentro do hóquei, o padrão repete-se: cada taco tem o seu `update`, que faz da intenção do jogador a velocidade do taco. No jogo, o padrão aparece a vários níveis: o jogador da Pinta chama o `update` de cada componente, cada faísca do hóquei escolhe a sua imagem no seu, e a janela chama, a cada imagem, o `update` do ecrã aberto, que nas salas faz avançar a rede.»

**Se perguntarem:**
- *Porque é que o ciclo não chama os tacos diretamente?* Porque o ciclo serve os três minijogos e só sabe que cada um tem um `update`. Os tacos são coisa do hóquei.
- *Qual é a diferença para o Game Loop?* O Game Loop decide quando corre um tick; o Update Method diz o que cada objeto faz nesse tick.
- *E o `Group.update` do pygame, da P4 p.26?* Usamo-lo no desenho: cada faísca do hóquei é um `Sprite`, e o `Group` chama o `update` de todas. Nas regras não, porque não usam o pygame.

## Update Method: no código

«No `loop.py`, o `Simulation` diz tudo o que o ciclo sabe de um minijogo: tem um estado inicial e um `update`, que recebe o tick, as intenções dos jogadores e o tempo do passo, e devolve a fotografia do tick. Em cada tick, o ciclo chama esse `update`, e a linha é a mesma para os três minijogos. Dentro do hóquei, o `_play` passa por cada taco e chama o `update` dele; depois a física mexe tudo, e os choques do disco viram eventos. No GIF, a Pinta corre no mesmo ciclo que o hóquei.»

**Se perguntarem:**
- *Que acoplamento é este?* Stamp coupling, acoplamento por estrutura. Os dados entram por argumento e saem pelo retorno, mas o minijogo recebe as intenções inteiras e usa só uma parte: o hóquei lê 2 dos 6 campos.
- *O que é um `Protocol`?* A lista dos métodos que uma classe tem de ter. Serve qualquer classe que os tenha, sem herdar de nada.
- *Quem escreve o `update` de cada minijogo?* A base, `Minigame`, igual nos três: enquanto a partida não acabou, chama o `_play` do minijogo e devolve o estado. Os minijogos só escrevem o `_play`.

## Subclass Sandbox: o problema

«Os três minijogos mexem na física, nos eventos e no marcador. Se cada um mexesse nessas peças diretamente, a regra de quem ganha ficava escrita três vezes. A ideia do Subclass Sandbox é a base dar um conjunto de operações, como juntar um corpo, avançar a física ou dar um ponto, e cada minijogo escrever as suas regras num só método, só com essas operações. É como uma caixa de LEGO: cada um constrói o que quer, mas só com as peças que vêm na caixa. No diagrama, a base guarda o mundo, os eventos e o marcador, e dá oito operações. Cada minijogo usa as de que precisa. No jogo, os três minijogos são subclasses da mesma base: o hóquei dá o ponto de cada golo, a Pinta põe o marcador em percentagem e acaba a partida quando o tempo acaba, e a petanca dá os pontos de cada ronda. Nos testes, um minijogo mínimo serve para experimentar as oito operações sem nenhum dos três.»

**Se perguntarem:**
- *Qual é a diferença para o Template Method?* No Template Method, a base tem o algoritmo e a subclasse preenche passos. No Sandbox, a subclasse escreve o algoritmo, com as peças da base. O nosso `update` tem um pouco dos dois: é da base e chama o `_play`, mas o `_play` é todo do minijogo.
- *O que se ganha?* Se a física, os eventos ou o marcador mudarem, muda um método da base, e não os três minijogos.

## Subclass Sandbox: no código

«Em `minigame.py`, o `_play` é abstrato: a base não o escreve, e cada minijogo tem de o escrever. É o método sandbox, um tick das regras do minijogo. As operações levam `@final`: nenhum minijogo as deve reescrever. O `_award_point` é uma delas. Só a base mexe no marcador, por esta operação e pelo `_set_score`, o da Pinta. O `_award_point` dá o ponto, vê se ganha a partida e ignora pontos depois do fim. No hóquei, quando o disco entra numa baliza, o minijogo dá o ponto ao outro jogador e levanta o evento do golo, só com operações da base. No GIF, cada golo passa por esse `_award_point`.»

**Se perguntarem:**
- *O `@final` impede mesmo que se reescreva?* Não em Python: o programa corre na mesma. Quem o apanha é o verificador de tipos, que dá erro.
- *Quais são as oito operações?* Pôr e tirar corpos, avançar a física, saber o que aterrou, levantar eventos, dar um ponto, pôr o marcador e acabar a partida.

## Double Buffer: o problema

«Desenhar uma imagem leva tempo: o chão, as gotas, o marcador. Se o ecrã mostrasse a imagem enquanto se desenha, o jogador via-a aos bocados, a piscar. A ideia do Double Buffer é ter duas cópias: escreve-se na de trás, que ninguém vê, e mostra-se a da frente. Quando a de trás está pronta, trocam. É como no teatro: o cenário seguinte monta-se atrás da cortina, e a cortina só abre com ele pronto. No diagrama, em cima, a imagem desenha-se peça a peça atrás, e o `flip` passa-a inteira para a frente. Em baixo, o mesmo com o estado do jogo: o tick seguinte faz-se à parte, e quem lê só vê estados acabados. No jogo, o padrão está nesses dois sítios: no ecrã, e na fotografia de cada tick, que os três minijogos fazem nova e o desenho mistura com a anterior. Em rede, o convidado faz o mesmo com os estados que chegam do anfitrião.»

**Se perguntarem:**
- *O que acontece sem isto?* No ecrã, imagens meio desenhadas e cortes. No estado, a IA ou o desenho podiam ler o disco já mexido e o marcador ainda velho.
- *Porque duas cópias e não uma?* Com uma só, quem escreve e quem lê usavam a mesma ao mesmo tempo.

## Double Buffer: no código

«No `app.py`, cada volta desenha a imagem inteira na janela, e só depois o `flip` a mostra, de uma vez. No estado, fazemos o mesmo de outra forma. O `State` é `frozen`: depois de feito, não muda. Em cada tick, o minijogo faz um estado novo enquanto o atual continua intacto, e a troca só muda os nomes: o atual passa a anterior e o novo passa a atual. O ciclo guarda os dois, e o desenho mistura-os para o movimento ser suave. No GIF, a Pinta tem centenas de gotas, e nunca se vê uma imagem a meio.»

**Se perguntarem:**
- *É Double Buffer, se fazem um estado novo por tick?* No ecrã, é o padrão tal como foi dado. Nos estados, é a intenção do padrão, ninguém lê um estado a meio, com um objeto novo em vez de reutilizar o mesmo buffer. Um tick do hóquei inteiro, estado novo incluído, usa no pico 712 bytes temporários, e a memória retida não cresce.
- *Porque não reutilizar dois estados fixos?* Porque o estado também vai para a rede e para a IA. Um estado que nunca muda pode passar-se a quem for, sem cópias.
- *Para que servem o anterior e o atual?* Para o desenho interpolar entre eles, a qualquer número de imagens por segundo.
- *Só há uma thread: quem leria um estado a meio?* Ninguém ao mesmo tempo. O perigo é guardar uma referência: o desenho usa o anterior e o atual, e a rede e a IA guardam estados. Como os estados não mudam, guardam-se sem cópias.

## Event Queue: o problema

«As teclas chegam a cada imagem, mas o jogo só avança a cada tick. A 120 imagens por segundo, metade das imagens não corre nenhum tick. Se o jogador der um toque rápido no Espaço, carrega e larga entre dois ticks, e quando o tick corre a tecla já está solta: o lançamento perdia-se. A ideia da Event Queue é pôr uma fila entre quem envia e quem trata. Quem envia põe o pedido na fila e segue; quem trata tira tudo mais tarde, pela ordem. É como a caixa do correio: o carteiro deixa as cartas quando passa, e quem mora na casa lê-as todas quando chega, pela ordem em que chegaram. No diagrama, o toque cabe entre o tick 2 e o tick 3. A fila guarda o carregar e o largar, e o tick 3 recebe os dois, pela ordem. No jogo há filas em vários sítios: os toques do teclado, o golo e o fim da partida, que esperam na fila do pygame, as mensagens do lobby, que chegam numa thread, e os datagramas e os lançamentos que chegam do outro PC.»

**Se perguntarem:**
- *Qual é a diferença para o Observer?* No Observer, os interessados correm na hora. Na Event Queue, o pedido espera numa fila e trata-se mais tarde. O golo usa os dois: vai pela fila do pygame e, na imagem seguinte, avisa os inscritos.
- *Porque é que o teclado não usa uma fila para threads?* Porque no teclado quem põe e quem tira é o mesmo ciclo do jogo. No lobby, quem põe é a thread da ligação TCP, e aí a fila é uma `SimpleQueue`. As caixas dos datagramas também são `SimpleQueue`, mas sem thread: a porta UDP lê-se no ciclo do jogo (ADR 0031), e ali bastava uma lista.
- *Há mais filas?* Sim: a da ligação TCP do lobby, as caixas dos comandos e dos estados que chegam do outro PC, e os lançamentos do convidado na petanca.

## Event Queue: no código

«No `keyboard.py`, o `press` corre quando uma tecla desce, entre dois ticks. Se for o Espaço, a tecla de carregar, põe na fila o `Charge`. Põe a classe, ainda sem o número do tick, porque ainda não se sabe em que tick vai correr. O `release` faz o mesmo com o `Release`, quando a tecla sobe. No tick, o ciclo chama o `poll`, que tira tudo da fila, pela ordem, faz cada comando com o número deste tick e esvazia a fila. As teclas de andar não passam pela fila: conta a tecla que está carregada quando o tick corre. No GIF, entra-se na partida pelo teclado, vai-se à pausa e volta-se.»

**Se perguntarem:**
- *Porque é que o movimento não vai pela fila?* Porque no movimento conta a tecla que está em baixo agora, e não cada toque. Enquanto o jogador segura a seta, o jogador anda.
- *O que acontece à fila na pausa?* Quando o ecrã da partida sai, o teclado esquece as teclas e esvazia a fila. Põe lá só um `Neutral`, que para o jogador, para um toque antigo não disparar ao voltar.
- *Porque é que o `press` também pode pôr `Release`?* Para quem não consegue segurar uma tecla, há um modo de dois toques: o primeiro carrega e o segundo lança.

## Observer: o problema

«Quando há golo, toca um som e o marcador pulsa. Se a partida chamasse o som e o marcador diretamente, ficava presa a eles, e um aviso novo obrigava a mexer na partida. A ideia do Observer é uma lista de inscritos. Quem quer saber do golo inscreve-se; a partida só publica que houve golo, e quem está na lista é avisado, sem a partida saber quem são. É como um canal de vídeos: quem quer saber subscreve, e quando sai um vídeo todos os subscritores são avisados, sem o canal precisar de saber quem são. No diagrama, o som inscreve-se primeiro, o marcador depois, e quando há golo o `GameEvents` chama os dois, pela ordem em que se inscreveram. No jogo, ouvem os eventos o som do golo e do fim, o marcador, contra a IA e em rede, e a própria janela, que muda de ecrã quando a partida acaba.»

**Se perguntarem:**
- *Quem é o sujeito e quem são os observadores?* O sujeito é o `GameEvents`, com uma lista de inscritos por tipo de evento. Os observadores são o som do golo e o marcador.
- *O «GOLO» no meio também se inscreve?* Não. O desenho do hóquei escreve-o a partir do estado, enquanto o disco está na baliza. Só o pulso do marcador e o som vêm do evento.

## Observer: no código

«Ao arrancar, o jogo inscreve no golo a função que toca o som, para toda a vida do jogo. O ecrã da partida inscreve o marcador quando abre e tira-o quando fecha: quem se inscreve também sai. Quando há golo, a partida publica um evento na fila do pygame, e na imagem seguinte a janela entrega-o ao `dispatch`. O `dispatch` procura a lista dos inscritos nesse tipo de evento e chama cada um, pela ordem. Percorre uma cópia da lista, para um inscrito poder sair a meio sem baralhar a volta. No GIF, a IA marca e o marcador pulsa; no jogo, ouve-se também o golo.»

**Se perguntarem:**
- *Porque não a forma com classes, com uma classe `Observer`?* Porque obrigava o marcador a herdar de uma classe só para ter um método. Em Python, um método já serve de função e guarda-se numa lista.
- *E se o mesmo ouvinte se inscrever duas vezes?* O `subscribe` dá erro, porque senão o som tocava duas vezes.
- *Algum inscrito sai a meio da volta?* Hoje, não: o fim da partida tira o marcador da lista do golo, e não da do fim. A cópia é uma guarda para quando isso acontecer.
- *Quem vê o golo?* O `MatchEvents`: compara o marcador do estado novo com o do anterior e publica o golo quando ele sobe.

## State: o problema

«O S desce a escolha num menu, mexe o jogador numa partida e, na pausa, desce a escolha outra vez. Com um `if` por ecrã, cada tecla tinha um ramo para cada um dos 14 ecrãs. A ideia do State é fazer de cada ecrã um objeto, todos com os mesmos métodos: entrar, sair, tecla carregada, desenhar. A janela guarda só o ecrã aberto e chama o método dele. Mudar de ecrã é trocar de objeto, e o comportamento muda com ele. É como o botão «OK» do comando da televisão: no menu escolhe a opção; a ver um canal, mostra o que está a dar. O botão é o mesmo; quem decide o que faz é o ecrã aberto. No diagrama, a janela dá o S ao ecrã aberto, sem perguntar qual é, e cada ecrã faz a sua coisa. No jogo são 14 ecrãs, cada um um objeto: os menus, a partida, a pausa e o fim, as salas e o lobby, e a partida em rede, com o seu menu e o seu fim. A IA do hóquei também muda de comportamento com o modo, mas por uma tabela, sem um objeto por modo: é uma máquina de estados da P5, e não este padrão.»

**Se perguntarem:**
- *Qual é a diferença para um `if/elif` com o nome do ecrã?* Com 14 ecrãs e seis métodos, cada método tinha 14 ramos. Com objetos, o código de cada ecrã está num sítio, e um ecrã novo é uma classe nova.
- *O que é o «estado» aqui?* O ecrã aberto. A janela é o contexto: guarda-o e passa-lhe o trabalho.

## State: no código

«Em `screen.py`, a classe `Screen` é a base de todos os ecrãs. Tem seis métodos, e na base nenhum faz nada: cada ecrã reescreve só os de que precisa. No `app.py`, quando chega uma tecla, a janela dá-a ao ecrã aberto, sem perguntar qual é. Se a tecla quer dizer mudar de ecrã, como «Jogar», o ecrã devolve isso, e o `fire` procura numa tabela o ecrã seguinte. Mudar de ecrã é o `_change`: o que sai corre o `exit`, o novo corre o `enter`. É no `enter` que a partida inscreve o marcador no golo. No GIF, vai-se do menu principal à Pinta, sempre com as mesmas teclas.»

**Se perguntarem:**
- *Os ecrãs devolvem o ecrã seguinte?* Não. Devolvem o que aconteceu, e a tabela de transições do `flow.py` decide. Essa tabela é uma máquina de estados finitos.
- *Para que servem o `enter` e o `exit`?* Para cada ecrã arrumar o que é seu ao entrar e ao sair. A partida, ao sair, para o relógio, esquece as teclas e tira o marcador do golo.

## Service Locator: o problema

«O golo, os menus e a IA do hóquei tocam sons. Se cada um recebesse o áudio pelo construtor, o áudio tinha de passar por objetos que não o usam até lá chegar. A ideia do Service Locator é um sítio conhecido que guarda o serviço. Quem quer tocar um som pede o áudio ao locator; o arranque do jogo diz ao locator quem o faz. É como a receção de um hotel: o hóspede pede lá um táxi, e não precisa de saber que empresa vem. No diagrama, o locator começa com um áudio que não faz nada. O arranque dá-lhe o verdadeiro, e os pedidos vão para ele. Num PC sem placa de som, fica o mudo, e o jogo corre na mesma. No jogo, pedem ao locator os sons dos menus, do golo e do fim, os do hóquei e os da IA do hóquei, e as imagens do fundo dos menus e da faísca do disco. Nos testes, dá-se-lhe um áudio que só anota os sons pedidos.»

**Se perguntarem:**
- *Qual é a diferença para uma variável global com o objeto do som?* A variável prende quem toca à classe concreta. O locator entrega uma interface, e o fornecedor troca-se sem mexer em quem toca.
- *Porque é que o locator começa com um áudio que não faz nada?* Para nunca estar vazio: quem pede nunca recebe `None` e não precisa de nenhum `if`. Chama-se serviço nulo.

## Service Locator: no código

«Em `services.py`, o locator nasce com o `NullAudio`, o áudio mudo. O `provide_audio` troca o fornecedor e, se receber `None`, volta a pôr o mudo. O `get_audio` devolve o que lá estiver. No `app.py`, o arranque dá ao locator o áudio verdadeiro; num PC sem placa de som, o `start_audio` devolve `None`, e fica o mudo. Nos menus, quem toca um som pede o áudio ao locator e chama o `play`, sem saber que classe o faz. Nos testes, ninguém dá áudio nenhum, e tudo corre em silêncio. No GIF, cada choque do disco pede o seu som ao locator.»

**Se perguntarem:**
- *Porque não a rede no locator?* O objeto da sala vive o jogo todo, mas só os ecrãs da sala e da partida em rede o usam, e são montados no `build_flow`. Pelo construtor, chega lá sem passar por quem não o usa, e a dependência fica à vista. E os testes de dois PCs precisam de duas salas.
- *Como se testa que o golo toca o som?* Dá-se ao locator um fornecedor de teste que anota os sons pedidos, e vê-se se o do golo lá está.

## Singleton: o problema

«Há coisas de que o jogo só precisa de uma: a sala onde se joga em rede, o áudio, os eventos. O Singleton é o padrão que garante isso na própria classe: só deixa criar um objeto e dá um ponto global para o ir buscar. Não o usamos, de propósito. O custo é que quem usa um Singleton esconde essa dependência, e nunca pode haver dois. É como uma loja que, por regra, só pode ter uma caixa: no dia em que se quer treinar alguém numa segunda, não dá. No diagrama, à esquerda, um teste pede outra sala e recebe a mesma. À direita, o nosso jogo: um teste de dois PCs cria duas salas, que falam por uma rede falsa. No jogo, há várias coisas de que só existe uma, e nenhuma é Singleton. Três exemplos: o locator, que é global mas deixa criar outro; a sala e os eventos de jogo, que chegam pelo construtor a quem os usa.»

**Se perguntarem:**
- *Quando faria sentido um Singleton?* Quando é mesmo impossível haver dois e o acesso global não esconde nada importante. A janela do pygame é única por natureza, mas o nosso código recebe-a como argumento no `draw`, e não a vai buscar.
- *Então como chega a sala a quem a usa?* Pelo construtor: cada ecrã da sala recebe-a quando é criado.

## Singleton: no código

«O que mais se parece com um Singleton é o `services`, o locator do jogo. É um objeto global, criado uma vez, mas a classe é normal: qualquer código pode criar outro, e os testes criam. Por ser global, guarda só o áudio e as imagens. A sala é diferente: o `build_flow`, que monta os ecrãs, recebe-a como argumento e passa-a pelo construtor a cada ecrã da sala. Quem lê a classe de um ecrã vê logo que ele precisa de uma sala. Nos testes, dois PCs no mesmo programa têm cada um a sua.»

**Se perguntarem:**
- *O `services` não é um Singleton com outro nome?* Tem o acesso global, mas não o «só pode haver um». E entrega uma interface, cujo fornecedor se troca com o jogo a correr.
- *Que custo tem o `services` ser global?* O de qualquer global: quem o usa não o diz na assinatura, e um teste que lhe dá um fornecedor tem de repor o mudo no fim. Por isso guarda só o áudio e as imagens.

## Type Object: o problema

«A pista do hóquei tem obstáculos: um L e duas barras. Cada tipo tem a sua forma, o seu ressalto e a sua cor. Com uma subclasse por tipo, cada obstáculo novo era código novo. O Type Object faz do tipo um objeto, lido dos dados: o `ObstacleType` guarda o que todos os obstáculos desse tipo partilham, e cada `Obstacle` guarda só onde está e aponta para o seu tipo. É como as fichas de uma biblioteca: a ficha do livro, com o título e o autor, existe uma vez, e cada exemplar na estante só diz onde está e qual é a sua ficha. No diagrama, cada obstáculo aparece com uma seta para o seu tipo, e as duas barras apontam para o mesmo objeto. No jogo, a física, o desenho e o modo de debug leem a forma, o ressalto e a cor do tipo. Os power-ups do hóquei também são um Type Object: cada um aponta para o seu tipo, com a cor e o programa.»

**Se perguntarem:**
- *O que guarda o tipo e o que guarda o objeto?* O tipo guarda o que todos partilham: forma, ressalto e cor. O objeto guarda o que é só seu: posição e ângulo.
- *Qual é a diferença para uma subclasse por tipo?* Uma subclasse é código: um tipo novo pedia um programador e um ficheiro `.py`. Um `ObstacleType` é dados: um tipo novo são umas linhas de JSON (ADR 0017).
- *Qual é a diferença para o Flyweight?* Os dois partilham um objeto. No Flyweight, a partilha serve para poupar memória em muitos objetos iguais. No Type Object, serve para os tipos viverem nos dados, sem uma classe por tipo. O `ObstacleType` também poupa, porque a forma se calcula uma vez, mas o que o faz Type Object é vir do JSON.

## Type Object: no código

«O `ObstacleType` tem a forma que a física testa, o ressalto e a cor. O `Obstacle` tem o tipo, a posição e o ângulo, e mais nada. Ao ler o JSON, o `load_obstacles` faz um `ObstacleType` por tipo, num dicionário, e cada obstáculo recebe o do seu tipo, sem cópia. No `obstacles.json`, as duas barras são duas linhas com o mesmo tipo, em sítios e ângulos diferentes. No GIF, o disco joga entre o L e as duas barras.»

**Se perguntarem:**
- *Como provam que as barras partilham o tipo?* Um teste confirma com `assertIs` que as duas barras têm o mesmo objeto `ObstacleType`, e não dois iguais.
- *E um ficheiro errado?* O `load_obstacles` recusa-o ao carregar, com um `ValueError`: um tipo que não existe, um campo em falta, um ressalto ou uma cor fora dos limites, ou um contorno que se cruza. O erro aparece ao abrir o jogo, não a meio de uma partida.

## Bytecode: o problema

«O disco apanha power-ups: um acelera-o, outro trava-o, outro acelera o taco de quem lhe bateu e outro abranda o do adversário. Com uma função Python por power-up, cada efeito novo era código novo dentro das regras. O Bytecode faz do efeito um dado: um programa curto, uma lista de instruções, que uma máquina virtual pequena corre. É como uma receita: a cozinha não precisa de saber que prato é, só segue os passos, um a um. No diagrama, o `boost` corre uma instrução de cada vez: lê a velocidade do disco, multiplica-a por 1,5 e escreve-a de volta. A pilha guarda os números pelo caminho. No jogo, os quatro programas estão no `powerups.json`, montados uma vez ao carregar, e a VM só mexe no jogo pelo `_Effects`.»

**Se perguntarem:**
- *Porquê uma VM de pilha?* Cada instrução tira do topo o que precisa e põe lá o resultado. Não há variáveis nem registos: é a VM mais simples.
- *O que é «montar» um programa?* Passar os nomes do JSON a números, uma vez, ao carregar: cada instrução vira o seu número, e o `PUSH` leva o seu valor a seguir. A VM só lê números.

## Bytecode: no código

«A VM lê o programa do princípio ao fim, uma instrução de cada vez. O `match` escolhe o que fazer com cada uma. O `MUL` tira dois números do topo da pilha e põe lá o produto. O `SET_PUCK_VELOCITY` tira a velocidade da pilha e entrega-a ao alvo, sem saber o que ele é. O alvo é o `_Effects`, a única porta da VM para o jogo: neste programa muda só a velocidade do disco; no `quick` e no `freeze`, a de um taco. No GIF, o disco apanha um power-up, e o programa dele corre.»

**Se perguntarem:**
- *Como impedem um programa de partir o jogo?* O montador conta a pilha e recusa, ao carregar, um programa que tirasse de uma pilha vazia ou deixasse números para trás. E a VM só mexe no jogo pelas operações do `PowerUpTarget`.
- *Porque não escrever os power-ups em Python, no JSON?* Correr Python lido de um ficheiro deixava o ficheiro fazer tudo. A VM só sabe 8 instruções, e nenhuma sai do `_Effects`.

## Component: o problema

«O jogador da Pinta anda, roda a pontaria, carrega e dispara. Se uma só classe fizesse tudo, o `update` misturava a física, a pontaria e o disparo. O Component divide a entidade em componentes, um por área, que não se conhecem. O `Painter` tem o corpo e três componentes: o `Movement`, o `Aim` e o `Launcher`. É como um carro: o motor, a direção e os travões são peças à parte, e trocar os travões não mexe no motor. No diagrama, a mesma intenção chega aos três, por ordem, e cada um mexe só na sua parte. No jogo, a partida da Pinta pede a bola ao `Launcher` e a direção ao `Aim`, e a apanha só fala com o `Launcher`.»

**Se perguntarem:**
- *Diferença para herança?* Com herança, um jogador que anda e dispara seria uma subclasse de um que anda. Aqui, o jogador tem as peças.
- *Diferença para o ECS das gotas?* Aqui, cada componente tem código. No ECS, a entidade é só um número, os componentes são arrays de dados e o código está nos sistemas.

## Component: no código

«O `Painter` cria os três componentes com ele, e só o `Movement` recebe o corpo: é o único que mexe nele. O `update` do jogador corre uma vez por tick e só passa a intenção a cada componente, por ordem. O `Launcher` devolve a carga do disparo deste tick, ou nada. Por dentro, um componente é pequeno: o `Aim` só lê o `turn` da intenção e roda o ângulo. No GIF, cada jogador anda, roda a pontaria e dispara.»

**Se perguntarem:**
- *Porque não há componente de desenho nem de input?* A simulação nunca desenha: o desenho lê o estado. E o input já chega como intenção, escrita pelos comandos.
- *O que ganharam com a divisão?* Cada componente testa-se sozinho, e o disparo mudou sem tocar no movimento.

## Flyweight: o problema

«O chão da Pinta tem 1200 casas, e cada uma está limpa, vermelha ou azul. Um objeto por casa repetia 1200 vezes as mesmas três coisas. O Flyweight separa o que se repete do que é de cada casa. O que uma tinta tem de comum guarda-se uma vez: o dono num `Ink`, nas regras, e o ladrilho no desenho, um por tinta. Cada casa guarda só um byte: qual das três tintas tem. É como uma caixa de lápis: para pintar um desenho com mil partes vermelhas, não se compram mil lápis vermelhos, usa-se o mesmo. No diagrama, cada casa aponta para uma das três tintas. No jogo, o desenho usa um ladrilho por tinta, os pontos contam pelo dono da tinta, e o chão vai pela rede nesses mesmos bytes.»

**Se perguntarem:**
- *O que é intrínseco e o que é extrínseco?* Intrínseco é o que todas as casas de uma tinta têm igual: o dono e o ladrilho. Extrínseco é a posição de cada casa, que vem do lugar dela na grelha.
- *O que se poupa?* Contra um objeto e um ladrilho por casa: 4,7 KiB de píxeis em vez de 1875 KiB. Contra desenhar os salpicos outra vez em cada casa, o chão desenha-se mais depressa: 2,2 ms em vez de 5,3 ms no ADR 0042. O tempo muda de PC para PC; se pedirem, corre-se ali o `python -m tools.measure_floor`.
- *Os dois tacos do hóquei partilham a mesma forma da física: é um Flyweight?* Só na aparência. É um objeto imutável partilhado, mas por dois corpos, e é só um raio. O Flyweight serve para muitos objetos, onde partilhar poupa.

## Flyweight: no código

«O `Ink` é a tinta: o seu byte e o dono, o lugar a quem ela dá pontos, ou nenhum, no chão limpo. Há três, na tabela `INKS`. O desenho faz um ladrilho por tinta, uma vez, e cada casa que mudou desenha-se com o ladrilho do seu byte, na posição que vem da grelha. Ao pintar por cima de uma casa, o byte dela diz de quem era a tinta, e esse dono perde uma casa. No GIF, o chão enche-se de tinta.»

**Se perguntarem:**
- *Porque um byte e não uma referência ao `Ink`?* O chão já tinha de ir em bytes pela rede, e 1200 bytes ocupam menos do que 1200 referências: 1,3 KiB contra 9,7 KiB (ADR 0042; o chão em bytes na rede é o ADR 0038).
- *Onde está a partilha no desenho?* Os 3 ladrilhos fazem-se uma vez, e cada casa usa o da sua tinta. Ao trocar a paleta, fazem-se outros 3, e o chão desenha-se outra vez.

## Prototype: o problema

«Na Pinta há três tipos de disparo: o normal e, nas apanhas do chão, o rápido e o largo. Cada um tem o seu tempo de voo, o tamanho da bola e as direções das gotas. O Prototype faz de cada tipo um objeto modelo, um protótipo, feito uma vez a partir do `shots.json`, já com tudo calculado. Cada bola nova é uma cópia do protótipo que o jogador tem. É como um carimbo: faz-se uma vez, e cada marca no papel é uma cópia dele. No diagrama, cada bola sai como cópia do protótipo que o `Launcher` tem; depois da apanha, as cópias passam a ser do largo. No jogo, o voo e o salpico de cada bola vêm do seu clone, e o desenho lê o tamanho e a cor dos protótipos.»

**Se perguntarem:**
- *Diferença entre Prototype e Type Object?* No Type Object, os objetos apontam para um tipo partilhado. No Prototype, cada objeto novo é uma cópia do modelo e pode ter valores seus.
- *Porque não uma classe por tipo?* `NormalShot`, `FastShot` e `WideShot` só difeririam nos números. Na p.16, cada monstro tem a sua classe e a sua classe de spawner; a p.17 tira os spawners, mas mantém uma classe por monstro. Nós temos três objetos da mesma classe `Shot`, lidos do `shots.json`.

## Prototype: no código

«O `clone` é o método do protótipo que faz a cópia: o `copy.copy` copia os valores já calculados, e a cópia só muda o lugar de quem atirou. O protótipo fica com o lugar -1, de ninguém. O `Launcher` guarda o protótipo que o jogador tem: a apanha dá-lhe outro, por uns segundos, e depois volta o normal. Cada bola nova é um clone desse protótipo. O `Launcher` faz o papel do `Spawner` da p.17: não sabe que tipos há. A diferença é que o da p.17 recebe o protótipo em cada chamada, e o nosso guarda-o e troca-o na apanha. No GIF, o anel à volta de um jogador é o disparo que apanhou.»

**Se perguntarem:**
- *A cópia é rasa. Não é perigoso?* As direções das gotas são um tuplo, que não muda, e o clone só muda o lugar, que é dele. Um teste confirma que mudar um clone não mexe no protótipo.
- *O que se poupa por copiar?* O tempo de voo e as direções das gotas calculam-se uma vez, ao ler o ficheiro. Um teste confirma que o clone usa as mesmas direções do protótipo, sem as calcular outra vez.

## FSM do NPC: os modos da IA do hóquei

«Contra a IA, o taco da direita guarda a baliza, vai ao disco quando o tem perto e volta a casa depois de rematar. No GIF, em baixo, está o modo da IA da direita. Está sempre num só modo e muda quando acontece uma coisa no jogo: é uma FSM (P5 pp.2–8). Q são os três modos, e q0 é o Defender. Σ são os quatro eventos que a IA lê no estado do jogo em cada tick: em alcance, remate, longe e em casa. O δ é o dicionário `TRANSITIONS`, com 7 regras: a chave é o par (modo, evento) e o valor é o modo seguinte, como na p.17. O `step` fica com o primeiro evento que tem regra, por uma ordem fixa; se nenhum tiver, o modo fica.»

**Se perguntarem:**
- *A vossa IA é um DFA?* Sim. Um par que não está na tabela fica no mesmo estado (o `.get`), e isso vale por um laço (P5 p.8).
- *E se dois eventos valerem no mesmo tick?* Ganha o primeiro com regra, por uma ordem fixa (P5 p.26). O remate vem à frente de tudo, por isso Defender com remate é um laço.
- *Porque uma tabela e não objetos de estado?* Os três modos só mudam o alvo do taco, e três classes com `enter` e `exit` não acrescentavam nada (ADR 0019).

## Moore e Mealy: o que o taco faz e o que soa

«Quando a IA decide atacar, ouve-se um som a subir; quando um remate a manda defender, ouve-se um alarme. O que o taco faz depende só do modo: a defender guarda a baliza, a atacar vai ao disco, a recuperar volta a casa. Uma saída que depende só do estado é Moore. O som sai na transição, e depende do modo e do evento que a causou: isso é Mealy (P5 pp.14–15). No código, o `OUTPUTS` é a tabela λ, com a mesma chave (modo, evento) do δ, e o `step` devolve juntos o modo seguinte e o som. No diagrama está a prova: de Recuperar a Defender há duas regras; por «em casa» não soa, por «remate» soa o alarme. No GIF, em baixo, o modo e o último som: o alarme soa quando um remate manda a IA defender.»

**Se perguntarem:**
- *Como provam que o som é Mealy?* Recuperar → Defender tem duas regras: por «em casa» não soa, por «remate» soa o alarme. O estado de chegada é o mesmo e a saída muda.
- *O alvo do Defender muda com o disco. Não é Mealy?* Não. A entrada da máquina é o evento, e o alvo não depende dele: o disco é um dado que a regra do modo lê.
- *Onde está o Moore no código?* No `_aim`: um `match` sobre o modo escolhe o alvo do taco.

## Ecrãs: um DFA completo

«No menu escolhe-se o minijogo e o modo, e joga-se; o Esc abre a pausa, e no fim há revanche. Cada ecrã é um estado e cada tecla ou aviso é um símbolo: é um DFA de 14 estados e 17 símbolos, com q0 no menu principal (P5 pp.7–10). O δ é o dicionário `TRANSITIONS`, com 51 regras. O `next_screen` usa o `.get` com o próprio ecrã como resposta por defeito, por isso um par sem regra é um laço e o DFA é completo: os 238 pares têm destino, e um teste confere-os todos. O `_change` é o único sítio que muda de ecrã: chama o `exit` do que sai e o `enter` do que entra (P5 pp.19 e 22); num laço, não chama nenhum. No GIF, em baixo, o estado do fluxo em cada ecrã.»

**Se perguntarem:**
- *É um DFA completo?* Sim. Os 187 pares fora da tabela dão o próprio estado, e um teste verifica os 238.
- *Qual é o F?* Não se aplica, porque o fluxo não reconhece palavras. O EXIT é terminal, não de aceitação.
- *Onde está o padrão State?* Cada ecrã é um objeto com `enter`, `exit`, `update` e `draw`, e o `app.py` chama sempre o ecrã atual, que o `Flow` guarda. A tabela diz para onde se vai; o objeto, o que se faz lá.

## Petanca: as três fases da ronda

«Na petanca aponta-se, a bola voa e rola, e quando tudo para passa a vez. Quando acabam as bolas, mostra-se quem ganhou a ronda. São três fases, uma de cada vez: um DFA com AIMING, MOVING e ROUND_OVER, que começa em AIMING (P5 pp.7–8). No `_play`, a fase decide o que o tick faz: só a AIMING lê a mira e a força, a MOVING só deixa a física mexer as bolas e espera que tudo pare, e a ROUND_OVER conta a pausa até à ronda nova. As mudanças estão no `_throw`, no `_pass_turn`, no `_end_round` e no `_new_round`. No diagrama, largar a bola na MOVING não faz nada, e o U na AIMING repõe a mesa: são dois laços. No GIF, em baixo, a fase da ronda.»

**Se perguntarem:**
- *Porque não uma tabela, como nos ecrãs?* Cada transição faz trabalho próprio (lançar, passar a vez, dar pontos), e com quatro regras os `if` leem-se de uma vez.
- *E se o jogador largar a bola durante a MOVING?* Nada acontece, porque só a AIMING lê a intenção. É um laço, e há um teste.
- *Como sabem que a MOVING acaba?* O atrito leva a velocidade exatamente a 0, e os choques nunca acrescentam energia (ADR 0012).

## Códigos do menu: um NDFA

«No menu principal, escrever "coral", "cobre" ou "ciano" muda as cores da Pinta neste PC. No GIF escreve-se "coral", e em baixo veem-se os estados ativos: depois do C são quatro, porque o C pode começar qualquer dos três códigos. É um NDFA (P5 pp.11–13): a célula (q0, c) tem vários estados seguintes, e há pares sem nenhum. O `build_transitions` faz a tabela: q0 tem um laço em todas as letras, por isso fica sempre ativo, e cada código é um ramo. O `read` simula o NDFA como o exemplo da p.13: cada letra leva cada estado ativo pela tabela, e o conjunto novo é a união de onde vão; os caminhos sem regra morrem. Quando o fim de um ramo está no conjunto, o código é aceite, e a Pinta passa às cores CORAL.»

**Se perguntarem:**
- *O que faz disto um NDFA?* A célula (q0, c) tem quatro estados seguintes, e há pares sem nenhum (P5 pp.8 e 11).
- *Podiam ter usado um DFA?* Sim, pela construção dos subconjuntos. A simulação com o conjunto faz isso à medida, só para os conjuntos que aparecem.
- *Porque um ramo por código, e não uma árvore de prefixos?* A árvore dava um DFA, mas perdia «cocoral»; o laço de q0 recomeça um caminho em cada letra (ADR 0061).

## Newton: o impulso no choque

«O disco desliza no gelo e vai travando. Quando bate no taco, o taco quase não se mexe e o disco ressalta. No GIF, com o F3, a linha azul-clara é a velocidade do disco: muda de sentido em cada choque e encurta com o atrito. Sem forças, a velocidade mantém-se (1.ª lei). No choque, o `_resolve` dá aos dois o mesmo impulso, em sentidos opostos (3.ª lei), e cada um muda de velocidade o impulso a dividir pela massa (2.ª lei). No diagrama, com as massas do hóquei, o disco muda 518 e o taco 52, porque o disco pesa um décimo do taco. A parede tem 1 a dividir pela massa igual a 0: recebe o impulso e não se mexe. É a P6 p.2; a fórmula do impulso não vem nos slides.»

**Se perguntarem:**
- *Onde está cada lei?* A 1.ª no movimento sem atrito; a 2.ª no impulso vezes 1 a dividir pela massa; a 3.ª no mesmo impulso com sinais opostos.
- *Porque é que uma parede não se mexe?* Tem massa inversa 0, e o impulso vezes 0 dá 0.
- *Porquê atrito constante?* Com um fator que multiplica a velocidade, ela nunca chega a 0, e a petanca precisa de saber quando tudo parou (ADR 0012).

## Broad e narrow phase: só os pares perto

«Com o F3, no hóquei, aparecem caixas a laranja à volta de cada peça e as células da grelha que elas ocupam. Testar tudo com tudo custa n(n-1)/2 pares, O(n²): no diagrama, 8 peças são 28 pares. Por isso a física procura os choques em duas fases. Na broad phase, cada corpo põe a sua caixa (AABB) numa grelha uniforme, e só seguem os pares na mesma célula e com as caixas sobrepostas: no diagrama, 3 (P6 pp.4–8). Na narrow phase, o `collide` confirma cada um com a forma exata e dá a normal e a profundidade (p.9). No `_find_contacts`, um par de dois corpos parados nem se testa.»

**Se perguntarem:**
- *Quanto se poupa?* Com 1000 bolas e as 4 paredes, os pares passam de 503 506 para 614 e o passo de 784 para 9,1 ms. A célula de 64 foi a melhor medida.
- *Como não repetem um par que partilha várias células?* O par só conta na célula do canto onde as caixas começam a sobrepor-se.
- *Porque grelha e não quadtree?* As peças são parecidas no tamanho e estão espalhadas (ADR 0044). No pior caso, tudo na mesma célula, volta a ser O(n²).

## SAT: o eixo que separa

«Com o F3, no hóquei, veem-se riscos a rosa nas arestas das paredes, das barras e do L: são os eixos que o SAT experimentaria. Dois polígonos convexos não se tocam se houver um eixo em que as sombras deles não se sobrepõem, e chega testar as normais das arestas dos dois (P6 pp.13–15). No `_least_overlap`, para cada aresta faz-se a normal, projeta-se cada polígono nela e comparam-se as sombras: mal um eixo separa, sai. Se nenhum separar, a menor sobreposição dá a normal e a profundidade, como no diagrama. No jogo de hoje o SAT não chega a correr, porque tudo o que se mexe é redondo: o disco contra a barra usa o GJK. Fica na física, testado, para dois polígonos.»

**Se perguntarem:**
- *Porque é que basta testar as normais das arestas?* Para dois convexos, se houver um eixo separador, uma das normais das arestas também separa (P6 p.15).
- *Se não corre, porque está lá?* É a matéria, e está testado: em 20 000 pares, 4,5 µs, contra 9,5 µs do GJK, com a mesma resposta. Corre assim que houver uma peça poligonal a mexer-se, como um taco retangular.

## Convex hull: o L em dois convexos

«No hóquei há um obstáculo em L. Com o F3, vê-se o L partido em dois retângulos e uma linha amarela à volta, o hull. O L é côncavo (P6 p.10), e os testes da física só servem para convexos (pp.13–16). Por isso corta-se no canto de dentro, em dois retângulos, que dão o teste exato (p.12). O hull é o menor convexo à volta do L e é o teste rápido (p.11): no `_compound`, se o hull não toca, não se testam as partes; se toca, fica a parte que entra mais fundo. No GIF, o disco bate na ponta do L e depois no canto de dentro, onde o hull já toca antes da peça e são as partes que decidem.»

**Se perguntarem:**
- *Para que serve o hull, se as partes já dão a resposta?* Evita testar as partes quando a peça está longe: 4,4 µs contra 11,1 µs.
- *E quando o hull toca mas a peça não?* Acontece no canto de dentro: o hull diz «talvez» e as partes dizem «não». Há um teste para esse caso.
- *Como cortam o L?* No canto de dentro, e não por triangulação, para o L dar dois retângulos.

## GJK: a distância da bola à pedra

«Na petanca há pedras no campo, e uma bola a rolar bate nelas. No GIF, a bola vermelha é empurrada contra a pedra e para nela. Para saber se a bola toca na pedra, a física mede a distância do centro da bola à pedra: se for menor do que o raio, tocam-se. Essa distância é a da origem à diferença de Minkowski, a pedra menos o centro. O GJK (P6 p.16) procura o ponto dessa diferença mais perto da origem. Guarda um simplex, de um a três pontos, e em cada volta pede o ponto de suporte, o mais longe na direção da origem; o `_reduce` fica com o ponto do simplex mais perto dela. Quando o suporte já não aproxima, essa é a distância. Só precisa da função de suporte, por isso serve para qualquer forma convexa.»

**Se perguntarem:**
- *Qual é a diferença entre o GJK e o SAT?* O SAT procura um eixo que separe as formas e dá a profundidade; o GJK dá a distância e os pontos mais próximos, mesmo com as formas afastadas.
- *E se o centro já estiver dentro da pedra?* O GJK dá distância 0, sem profundidade; a profundidade vem da aresta mais perto. Não há EPA, que não vem nos slides.
- *Onde mais corre?* Em todos os choques de um círculo com um polígono: as paredes e as barras do hóquei, as pedras da petanca e os blocos da Pinta.

## Time of impact: o disco não atravessa a barra

«O disco chega a quase 700 por segundo e nunca atravessa uma barra fina. No GIF, com o F3, o disco rápido bate nas barras e ressalta. Com a física aos passos, uma coisa rápida podia estar antes da barra num passo e depois dela no seguinte, sem nunca lhe tocar: é o túnel do diagrama. Por isso, um círculo que anda mais de meio raio num passo só avança até ao instante em que toca: é a deteção contínua, e esse instante é o time of impact (P6 pp.17–18). Encontra-se por avanço conservador, que não vem nos slides: avança-se a distância a dividir pela velocidade, o que nunca passa do choque, e mede-se outra vez, até a distância chegar à pele de contacto.»

**Se perguntarem:**
- *Como encontram o instante do choque?* Salta-se no tempo a distância a dividir pela velocidade relativa e mede-se de novo. A distância não encolhe mais depressa do que a velocidade, por isso nunca se passa o choque.
- *Porquê só os círculos?* São as peças rápidas. Os tacos andam 6,7 por tick, menos de meio raio, e ficam na deteção discreta.
- *Quanto custa?* Com o disco a voar, o tick do hóquei passou de 97 para 110 µs, 0,66% do frame.

## Balística: o voo em arco

«Na Pinta e na petanca, a bola sobe e desce num arco, e a sombra no chão mostra onde vai cair. No GIF, as bolas da Pinta sobem e descem por cima da sombra. No ar, a altura só sente a gravidade, uma aceleração constante, por isso há uma fórmula exata: o `_fly` usa z + vz·t − g·t²/2, que dá a altura da parábola em qualquer passo, e o `time_to_land` dá o tempo até ao chão pela raiz positiva. No diagrama, com o Euler semi-implícito, que soma a velocidade passo a passo, a bola caía um tick antes e 5 px ao lado. É a balística, que a ficha da UC junta à física.»

**Se perguntarem:**
- *Como calculam o ponto de queda?* O tempo no ar pela fórmula resolvente, vezes a velocidade de lado, que no ar não muda.
- *Uma bola no ar choca com o quê?* Com nada; só choca ao aterrar, porque no ar não entra na grelha.
- *Porque não o Euler?* O semi-implícito, o do resto da física, perde g·dt²/2 em cada passo, e a bola caía antes do previsto (ADR 0036).

## Rede: quem corre o jogo

«Numa partida em rede, só o PC que criou a sala corre o jogo. O outro manda as teclas e desenha o que recebe. No código, o anfitrião tem um `GameLoop` em que o convidado é só mais um controlador, o `NetworkController`. No diagrama, um `Move` com x = 5 sai de [-1, 1], e o anfitrião deita fora o datagrama inteiro: o convidado propõe, o anfitrião decide (P8 Expanded p.30). O GIF foi gravado do jogo com os dois lados no mesmo PC, por loopback: à esquerda o anfitrião, à direita o convidado. O convidado não prevê o próprio taco; a previsão está na Expanded pp.34–35 e ficou de fora.»

**Se perguntarem:**
- *O que é a autoridade do servidor?* Só um lado corre as regras. O outro manda pedidos (comandos), e o servidor decide e devolve o resultado (P8 Expanded p.30).
- *Como sabem que o outro PC saiu, se o UDP não tem ligação?* Pelo silêncio: os dois mandam em todos os ticks, e 3 s sem nada é uma queda.
- *O convidado pode fazer batota?* Só manda comandos, validados pelo anfitrião, que corre as regras. A porta só aceita o outro PC, mas isto não é autenticação: quem forjar o endereço de origem passa.

## Rede: salas por multicast

«Num PC escolhe-se «Criar sala» e no outro «Procurar sala»: a sala aparece na lista sem ninguém escrever IPs. O anfitrião diz «estou aqui» de meio em meio segundo para um endereço de grupo, num anúncio de 6 bytes. Quem procura entrou nesse grupo e lê o IP do anfitrião no próprio pacote. No GIF, a sala aparece no «Procurar sala» do convidado, e entra-se. É multicast UDP, num grupo de classe D (P8 p.4), com TTL 1 para o anúncio não sair da rede local (p.10).»

**Se perguntarem:**
- *O que é multicast?* Um envio para um endereço de grupo (classe D), que só recebe quem entrou no grupo. No unicast recebe um PC; no broadcast, todos (P8 p.13).
- *Para que serve o TTL 1?* Para o anúncio não sair da rede local: o primeiro router deita-o fora (p.10).
- *Porque é que o `bind` não é ao grupo, como no slide?* No Windows dá `WinError 10049`. Na porta sem endereço funciona, e a entrada no grupo faz o resto.

## Rede: o lobby e os lançamentos por TCP

«Depois de escolher a sala, os dois PCs ligam-se e cada um diz que está pronto. Quando os dois disserem, o anfitrião, que é o árbitro, manda o `Start`, e a partida começa nos dois. Estas mensagens têm de chegar todas e pela ordem, e uns milissegundos de atraso não se notam, por isso vão por TCP. Na petanca, o lançamento do convidado também: tem de chegar uma vez e exato, e vai pela ligação do lobby, num `Throw` de 10 bytes. No GIF, o convidado, a azul, lança duas vezes. O TCP entrega bytes e não mensagens: o primeiro byte é o tipo e dá o tamanho, e o `MessageReader` guarda o resto até a mensagem estar inteira. É o *framing* da Expanded p.25.»

**Se perguntarem:**
- *Qual é a diferença entre TCP e UDP?* O TCP tem ligação e entrega tudo, pela ordem, como um fluxo de bytes. O UDP manda datagramas soltos, sem garantias, e não espera (P8 p.11).
- *Como sabe quem recebe onde acaba cada mensagem?* Pelo primeiro byte, o tipo, que dá o tamanho. O `MessageReader` guarda o resto até a mensagem estar inteira.
- *Porque não a petanca toda por TCP, se é por turnos?* Porque as bolas rolam em tempo real, e um segmento perdido atrasava todos os estados a seguir.

## Rede: comandos por UDP, repetidos

«Quando o convidado mexe o taco, o anfitrião vê-o logo. As teclas vão por UDP, em binário com o `struct`: um `Move` tem 13 bytes, e o estado do hóquei 51, contra 199 em JSON (P8 p.20). Cada pacote repete o `Charge`, o `Release` e o `Neutral` do último segundo, e leva o `Move` e o `Aim` só com o valor atual: no diagrama, perde-se o pacote do tick 41, e o `Release` chega no do 42. Cada comando leva o seu tick, e o anfitrião só aceita os mais novos do que o último que aceitou, por isso um pacote repetido ou fora de ordem não conta duas vezes. O GIF foi gravado com 30% dos pacotes do convidado deitados fora de propósito, e o taco azul joga na mesma. A perda, a duplicação e a troca de ordem estão na P8 Expanded p.3.»

**Se perguntarem:**
- *Porque UDP, se o UDP perde pacotes?* A repetição em cada datagrama cobre as perdas, e um comando nunca espera por um reenvio.
- *Como é que o anfitrião não aplica um comando duas vezes?* Pelo tick. Recusa os comandos com tick igual ou mais antigo do que o último que aceitou.
- *Porque binário e não texto?* A p.20 recomenda-o: 51 bytes contra 199 em JSON, e lê-se sem interpretar texto.

## Rede: interpolação no convidado

«No convidado, o disco anda suave mesmo quando se perdem pacotes. O anfitrião manda uma fotografia do jogo em cada tick. O convidado guarda algumas e desenha 3 ticks atrás da mais recente, a passar suavemente de uma para a seguinte, como um vídeo em direto com reserva. No diagrama, o estado 6 perde-se, e o disco vai do 5 ao 7 sem saltar. O GIF foi gravado com 20% dos estados deitados fora de propósito, e o disco do convidado, à direita, não salta. É a replicação de snapshots com um buffer de interpolação (P8 Expanded p.33).»

**Se perguntarem:**
- *O que é interpolar?* Desenhar um ponto entre duas posições conhecidas, pela fração do tempo que passou (`lerp`).
- *Porquê 3 ticks de atraso?* Para aguentar dois estados perdidos seguidos, como recomenda Fiedler, de fora dos slides. Cada tick a mais custa 16,7 ms no taco do convidado.
- *Isto está nos slides?* Sim: o buffer de interpolação está na P8 Expanded p.33, e a previsão e a reconciliação nas pp.34–35. Estas duas não as fizemos.

## Rede: o chão da Pinta abaixo do MTU

«Na Pinta em rede, o chão do convidado fica igual ao do anfitrião, mesmo com metade dos pacotes perdidos. O chão tem 1200 casas: mandá-lo inteiro em cada tick dava 1468 bytes, quase o limite de um pacote. Por isso vão só as casas que mudaram nos últimos 8 ticks, cerca de 300 bytes, e o chão inteiro uma vez por segundo. No diagrama, a amarelo, as casas que vão no pacote: um pacote perdido não faz falta, porque cada casa vai em mais 7. O GIF foi gravado com 30% dos pacotes perdidos de propósito, e as percentagens dos dois lados ficam iguais. São as diferenças da P8 p.20, sempre abaixo do MTU da p.7.»

**Se perguntarem:**
- *O que é o MTU?* O maior pacote que a rede passa sem o partir: 1500 bytes na Ethernet. Tirando os cabeçalhos IP (20) e UDP (8), sobram 1472 para os dados (P8 p.7).
- *Porque não mandar só o que mudou desde o tick anterior?* Se esse pacote se perdesse, o convidado nunca sabia da mudança. Por isso cada mudança vai em 8 pacotes.
- *Como é que os dois PCs têm a mesma arena?* A semente vai no `Start` do lobby, por TCP, e também em todos os estados (4 bytes). Cada PC gera os mesmos blocos a partir dela.

## NPC do hóquei: prever o disco

«Contra a IA no hóquei, a IA defende onde o disco vai chegar, e não onde ele está. Para o saber, corre a física do próprio jogo num mundo à parte, só com o disco, até ele cruzar a linha de guarda. No diagrama, os pontos amarelos são esse disco simulado: o taco vai para o cruzamento antes de o disco a sério lá chegar. A atacar, remata para o lado da baliza longe do taco do jogador. É um NPC, da P10 pp.4–5, e decide com a máquina de estados da P5.»

**Se perguntarem:**
- *O que é um NPC?* Uma personagem que o computador controla (P10 pp.4–5). Percebe o estado, decide e age; esta divisão não vem dos slides.
- *Porque não fazer as contas das reflexões?* Só viam as paredes retas. Correr a física vê tudo o que o jogo vê (ADR 0019).
- *A IA é justa?* Lê o mesmo estado que o ecrã mostra, mas com exatidão. Não tem erro nem tempo de reação.

## PCG: a arena da Pinta

«Cada partida da Pinta contra a IA tem os blocos noutros sítios. Um gerador de números ao calhas, começado por uma semente, põe três blocos na metade esquerda, com regras: folgas entre eles e longe das partidas. Depois espelha-os na direita. No diagrama, gravado do jogo, cada semente dá outra arena, e a linha a tracejado é o espelho; no GIF, três partidas seguidas dão três arenas. A mesma semente dá a mesma arena em qualquer PC, por isso em rede só viaja a semente. É geração procedural de conteúdo, a PCG da P10 p.6.»

**Se perguntarem:**
- *O que é uma semente?* O número com que começa a sequência ao calhas. A mesma semente dá a mesma sequência, e por isso a mesma arena.
- *Como garantem que a arena é jogável?* Pelas folgas: 2 casas entre blocos e 60 unidades longe das partidas. Um flood fill nos testes confirma, em 200 sementes, que o chão fica ligado.

## A*: a IA da Pinta contorna os blocos

«Na Pinta, quando a casa que a IA quer pintar está atrás de um bloco, ela anda pelo A* da P10 p.13. Na grelha, tira sempre da fila a casa com o menor f = g + h: g é o custo desde a partida, h é uma estimativa do que falta. No diagrama, à esquerda, o A* vai direito ao G; à direita, o Dijkstra, que é o mesmo com h = 0, espalha-se em todas as direções. Os dois acham o caminho mais curto, porque a estimativa, a distância octil, nunca exagera. Na arena da semente 7, de um lado ao outro, o A* tira 36 casas da fila e o Dijkstra 1091, para um caminho com o mesmo custo. No jogo, com o F3, vê-se o caminho da IA.»

**Se perguntarem:**
- *O que são g, h e f?* g é o custo desde a partida; h é a estimativa do que falta; f = g + h.
- *Porque é que o caminho é o mais curto?* A estimativa nunca diz mais do que o custo real: é admissível. Isto não vem do slide.
- *Porque não a distância de Manhattan?* Com diagonais, exagerava, e o caminho podia não ser o mais curto.

## MINIMAX: a petanca média e difícil

«Na petanca, nos níveis médio e difícil, a IA escolhe entre aproximar-se do bolim e tirar uma bola do adversário. Experimenta 9 ou 10 lançamentos na física do próprio jogo (9 pontos à volta do bolim e, se o outro tiver bola em jogo, um tiro) e avalia a mesa que fica. No diagrama, o médio fica com B, que vale 3 logo a seguir. O difícil simula também o lançamento seguinte: se for do adversário, ele escolhe o pior para nós, e B cai para -1. Por isso o difícil escolhe A. No GIF, o difícil, a vermelho, tira a bola azul do pé do bolim. É um agente que resolve problemas (P10 pp.8–9), numa árvore de jogo com MINIMAX (p.11) e uma função de avaliação (p.10).»

**Se perguntarem:**
- *O que é o MINIMAX?* Numa árvore de jogo, sobe-se das folhas para a raiz. Nos nós nossos fica o maior valor (MAX); nos do adversário, o menor (MIN), porque ele escolhe o pior para nós (P10 p.11).
- *O que é o efeito de horizonte?* Não vem dos slides. A procura para numa profundidade, e a avaliação não vê o que vem depois. Com a avaliação antiga, a profundidade 2 perdia 0–10 à 1; a «última palavra» resolveu-o.
- *Como é que a IA não congela o jogo?* A procura é um gerador: avança 60 ticks simulados por tick do jogo.

## MCTS: a petanca fácil

«No fácil, a IA não avalia a mesa com uma fórmula. Para cada lançamento, joga o resto da ronda ao calhas muitas vezes, na física do jogo, e conta quantas vezes ganha. É Monte Carlo (P10 p.15) numa árvore, o MCTS (p.12). No diagrama, uma volta: a seleção desce pela árvore, a expansão junta um lançamento novo, o rollout joga ao calhas até ao fim da ronda, e a retropropagação sobe o resultado e atualiza as contagens. Ao fim de 60 voltas, escolhe o lançamento mais visitado. No código, os três pontos escondem a seleção e a expansão; vê-se o rollout e a retropropagação. No GIF, com o F3, veem-se os pontos que tentou, maiores os mais visitados, e o anel no escolhido. Medimos que perde 0–10 aos dois MINIMAX, e por isso é o fácil.»

**Se perguntarem:**
- *Quais são as quatro fases?* Seleção pelo UCB1, expansão de um lançamento novo, rollout ao calhas e retropropagação. As fases não estão no slide: a P10 p.12 só define a árvore.
- *Porque é que o MCTS é o fácil?* Os rollouts ao calhas imaginam jogadores que falham muito, e o MINIMAX tem uma avaliação feita para o nosso jogo. Os níveis seguem a força medida (ADR 0066).
- *E contra uma pessoa?* Pode ficar mais forte, porque as pessoas falham mais. Não se mediu: as partidas foram só IA contra IA.

## Rede neuronal: a mira e a força da petanca

«Na petanca, a procura escolhe onde pôr a bola, e uma rede neuronal diz com que mira e força lá chegar. Aprendeu com 3000 lançamentos simulados na física do jogo, ao contrário: do sítio onde a bola parou para o lançamento que a levou lá. No diagrama, a entrada é o sítio onde parar e a saída é a mira e a força. No GIF, a bola para no anel que a procura escolheu. Cada neurónio soma as entradas vezes os pesos, mais o viés, e, nas camadas escondidas, passa a soma pelo tanh; a saída fica linear. É um perceptrão multicamada, um nome que não vem dos slides (a P10 p.14 só diz que as redes imitam o cérebro e aprendem com dados), escrito à mão, com 2 entradas, duas camadas de 12 e 2 saídas. A fórmula do NPC simples, calculada da física, erra menos: 1,17 contra 1,61 em média, em 500 lançamentos que a rede nunca viu, e fica como referência para medir a rede.»

**Se perguntarem:**
- *O que é uma rede neuronal?* Neurónios em camadas. Cada um soma as entradas vezes os pesos, mais o viés, e passa a soma por uma função de ativação. A P10 p.14 só diz que as redes imitam o cérebro e aprendem com dados; as contas não vêm dos slides.
- *O que é a retropropagação?* Levar o erro da saída para trás, camada a camada, para saber quanto cada peso contribuiu. Depois cada peso anda um passo contra isso (descida do gradiente).
- *Porque é que a rede precisa do tanh?* Sem ativação, várias camadas somadas são uma reta. O tanh dobra a soma, e a rede aprende a curva da travagem.
