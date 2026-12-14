# Deck dos padrões: o que dizer

**Em resumo:** o que se diz em cada slide do deck dos padrões, em voz alta, para quem nunca ouviu falar de padrões, e as perguntas que podem vir a seguir, com uma resposta curta. Cada fala começa pelo que se vê no ecrã e só depois dá o nome da matéria. O que cada slide mostra está no [`slides.md`](slides.md); a explicação completa de cada padrão, no [`p04_padroes.md`](../p04_padroes.md).

## Como usar

- **Para estudar:** lê a fala em voz alta com o slide à frente e, sem olhar, responde às perguntas. Depois confere. Se a resposta ficou fraca, a secção do padrão no `p04_padroes.md` tem a explicação toda e mais perguntas.
- **Para apresentar:** cerca de 30 min com o deck todo. Quem fala cada slide combina-se entre os dois; cada um explica de preferência o que o outro fez.
- **Termos:** os nomes dos padrões ficam em inglês, como nas aulas. Na primeira vez, diz-se também o que o nome quer dizer.
- Cada `##` tem o nome do slide no `slides.md`.

## Capa

«Este é o nosso party game: três minijogos para dois jogadores. Vamos explicar como está feito por dentro: primeiro como o projeto está arrumado, depois os padrões de programação que usámos, um a um, a partir do zero.»

## O jogo

«São três minijogos vistos de cima. O hóquei e a Pinta a arena jogam-se em tempo real; a petanca joga-se por turnos. Qualquer um dá para jogar contra a IA ou em rede, entre dois PCs. Os três correm no mesmo motor, o código que têm em comum.»

## O que é um padrão

«Quem faz jogos encontra sempre os mesmos problemas: pôr o jogo a andar à mesma velocidade em qualquer PC, deixar a IA jogar com os controlos do jogador, avisar o som de que houve um golo. Para cada um há uma solução que já se provou, com um nome. A isso chama-se um padrão. É como uma receita: diz os passos, e cada jogo põe os seus ingredientes. Vamos ver 15, cada um em dois slides: primeiro o problema e a ideia, depois o nosso código.»

**Se perguntarem:**
- *Um padrão é uma biblioteca?* Não se instala: é uma forma de escrever o código, que cada jogo adapta ao seu.
- *Para que serve saber o nome?* Para falar depressa. Dizer «aqui usamos um Observer» poupa uma explicação inteira a quem conhece o padrão.

## As pastas

«Antes dos padrões, onde está cada coisa. O jogo está todo na pasta `party`. O `__main__.py` é por onde o jogo arranca; o `app.py` abre a janela, liga as peças e tem o ciclo principal; o `matches.py` monta cada partida. O `core` é o motor que os três minijogos partilham. A física está em `physics`, a rede em `net`, os ecrãs em `screens` e os painéis da interface em `ui`. Cada minijogo tem a sua pasta dentro de `minigames`. Em `assets` estão as imagens e os sons.»

**Se perguntarem:**
- *O `core` sabe que minijogos há?* Não. O `core` nunca importa um minijogo, porque tem de servir qualquer um: um minijogo novo não obriga a mudar o motor.
- *O que é um pacote?* Uma pasta com ficheiros de Python. Cada ficheiro `.py` é um módulo.

## A forma de um minijogo

«Os três minijogos têm a mesma forma. As regras estão sempre no `simulation.py`, que avança o jogo um passo de cada vez. Cada passo deixa uma fotografia, o `state.py`, com o sítio de cada coisa. O `renderer.py` desenha essa fotografia, e o `ai.py` é a IA, que joga como se fosse mais um jogador. Os tipos de coisas, como os obstáculos ou as pedras, estão em ficheiros JSON. Quem sabe onde está uma coisa num minijogo sabe onde está nos outros dois.»

**Se perguntarem:**
- *Porque é que as regras não usam o pygame?* Para correrem sem janela. A IA pode simular a física para prever o futuro, e o anfitrião de uma partida em rede corre as mesmas regras.
- *O que é preciso para um quarto minijogo?* Uma pasta nova com a mesma forma, ligada em quatro ficheiros: `core/state.py`, `screens/texts.py`, `matches.py` e `app.py`.

## Se eu quiser mudar

«Uma pergunta prática: se eu quiser mudar alguma coisa, onde vou? Os tipos de coisas estão em JSON. O mapa do hóquei, por exemplo, é a lista `arena` do `obstacles.json`: mudar uma linha muda a pista, sem tocar no código. Os números têm nome e estão no topo do ficheiro que os usa: a velocidade do taco é o `PADDLE_SPEED` do hóquei, e as teclas estão no `keyboard.py`.»

**Se perguntarem:**
- *E se o JSON tiver um erro?* Cada JSON é lido e verificado quando o jogo arranca, pelo `.py` com o mesmo nome. Um erro aparece logo, com a explicação.
- *Porquê JSON e não código?* Um obstáculo novo é uma linha nova, sem classe nova. É o padrão Type Object, que vem mais à frente.

## O caminho de uma tecla

«Vamos seguir uma tecla. O jogador carrega no A. A tecla vai para o ecrã que está aberto, aqui a partida, que a passa ao teclado do jogador. No tick seguinte, o teclado transforma-a num comando, um `Move` para a esquerda. O ciclo do jogo executa esse comando e chama as regras do hóquei, que mexem o taco. Sai uma fotografia nova do jogo, o desenho pinta-a, e o ecrã mostra a imagem toda de uma vez. Se o disco entrar na baliza, os eventos veem o golo na fotografia e avisam quem está a ouvir, e o som do golo pede-se a um serviço. Cada paragem é um ficheiro, e a amarelo está o padrão que lá trabalha.»

**Se perguntarem:**
- *Quem chama quem?* Quem manda é o ciclo, no `loop.py`: em cada tick, pede os comandos ao teclado, executa-os e chama o `update` do minijogo.
- *Porque é que o teclado não mexe o taco diretamente?* Porque o taco também pode ser mexido pela IA ou pela rede. O teclado só diz o que o jogador quer; o hóquei decide o que isso faz.

## Onde vive cada padrão

«Dos 15 padrões, 14 estão no código. Sete estão no motor e servem os três minijogos. O State está nos ecrãs. O Subclass Sandbox é a base dos minijogos. Os outros estão no minijogo onde faziam falta: dois no hóquei, três na Pinta e o desfazer na petanca. O Singleton ficou de fora, de propósito, e vamos explicar porquê.»

## Game Loop: o problema

«Um jogo é um ciclo que nunca para: lê as teclas, mexe as coisas, desenha. Cada volta é uma imagem. Um PC rápido dá 144 voltas por segundo; um lento, 30. Se cada volta mexesse o disco um bocadinho, no PC rápido o disco andava quase cinco vezes mais depressa. A solução é separar os dois relógios. O jogo anda sempre em passos iguais, de 1/60 de segundo, a que se chama ticks. Em cada volta, o ciclo junta o tempo que passou e corre os ticks que cabem nele. O que sobra fica para a volta seguinte, como o troco num mealheiro. No diagrama, o PC rápido corre um tick de vez em quando, e o lento corre dois de cada vez. Ao fim de 1/6 de segundo, os dois correram 10. Este padrão chama-se Game Loop: o ciclo do jogo.»

**Se perguntarem:**
- *Porque não passos de tamanho variável?* Um PC lento dava passos maiores: o disco podia atravessar paredes, e o mesmo lance dava resultados diferentes conforme o PC.
- *O que é a espiral da morte?* Quando um tick custa mais tempo do que simula, o ciclo nunca recupera. O limite de 0,25 s por volta corta essa dívida: o jogo abranda em vez de congelar.

## Game Loop: no código

«O ciclo está no `app.py`. Enquanto o jogo não acaba, cada volta entrega as teclas ao ecrã aberto, mede o tempo que passou e passa-o ao ecrã, desenha e mostra a imagem. Numa partida, esse tempo vai para o acumulador, no `loop.py`, mas nunca mais de 0,25 s por volta: se o PC parar, o jogo abranda em vez de tentar recuperar tudo de uma vez. A linha do `divmod` é o coração do padrão: divide o tempo juntado pelo tamanho de um tick e dá duas coisas, quantos ticks correr e o resto, que fica guardado. No GIF, o hóquei corre a 60 ticks por segundo, seja o PC rápido ou lento.»

**Se perguntarem:**
- *Onde se muda a velocidade do jogo?* No `TICK_RATE`, no topo do `loop.py`: 60 ticks por segundo.
- *E em rede?* Só o anfitrião simula, mas os dois PCs contam os ticks ao mesmo ritmo, e cada comando e cada estado levam o número do seu tick.
- *Se o jogo só muda de tick a tick, porque é que o movimento é suave a 144 imagens por segundo?* O desenho mistura os dois últimos estados conforme o que sobrou no acumulador. Chama-se interpolação.

## Command: o problema

«Quem mexe o taco? Pode ser o jogador, com o teclado, a IA, ou o outro PC, pela rede. Se o hóquei tivesse de saber de onde vem cada pedido, cada regra ficava escrita três vezes. A ideia do Command é transformar o pedido num objeto. Quem pede só cria o objeto; quem executa só chama o `execute`, sem saber quem o criou. É como o talão de um restaurante: o empregado escreve o pedido, e a cozinha faz o que lá está sem saber a que mesa vai. No diagrama, o teclado, a IA e a rede mandam o mesmo `Move`, e o hóquei só vê a intenção que ele escreve.»

**Se perguntarem:**
- *Que problema resolve?* Há três fontes de pedidos e um só minijogo. Sem o padrão, o minijogo tinha de saber de onde vem cada pedido.
- *Que mais se ganha por o pedido ser um objeto?* Pode guardar-se, mandar-se pela rede ou desfazer-se. O desfazer está na petanca.

## Command: no código

«O `Move` é um comando: guarda a direção e tem um `execute`, que a escreve na intenção do jogador. Não mexe no taco. Em cada tick, o ciclo passa por cada jogador, pede os comandos ao seu controlador, seja o teclado, a IA ou a rede, e executa-os. Só depois chama as regras do minijogo, que leem as intenções e decidem a velocidade. No GIF, as duas IA jogam hóquei com os mesmos comandos que o teclado dá.»

**Se perguntarem:**
- *Qual é a diferença para o exemplo das aulas?* No exemplo das aulas, o comando mexe o boneco diretamente. Aqui escreve a intenção, por isso o comando não depende da física.
- *Onde estão os outros comandos?* No mesmo ficheiro, `commands.py`: `Aim`, `Charge`, `Release`, `Neutral` e `Undo`.

## Fecho

«Isto é o que os padrões fazem no jogo. Agora abrimos o projeto: por que minijogo querem começar?»

# Por converter

As falas abaixo são da versão anterior do deck. Passam para o formato novo nas próximas fases.

## 5. Update Method

«Em cada tick, o loop chama o `update` do minijogo e não sabe qual dos três está a correr. Esse `update` é da base `Minigame`: enquanto ninguém ganhou, corre as regras do minijogo e devolve o estado do tick. Dentro do hóquei, o mesmo se repete com cada taco.»

**Se perguntarem:**
- *Porque é que o loop não chama os tacos diretamente?* Porque o loop serve os três minijogos e só sabe que cada um tem um `update`.
- *Que acoplamento é este?* Stamp coupling (P3 p.9). Os dados entram por argumento e saem pelo retorno, mas o minijogo recebe as intenções inteiras e usa só uma parte: o hóquei lê 2 dos 6 campos.

## 6. Double Buffer

«O que se vê no ecrã nunca está a meio. Desenha-se tudo numa imagem escondida e o `flip` mostra-a de uma vez. Fazemos o mesmo com o estado: no fim de cada tick, o minijogo faz um `State` que já não muda, e o desenho, a IA e a rede leem esse. O loop guarda os dois últimos, o `previous` e o `current`, e o desenho interpola entre eles para o movimento ser suave.»

**Se perguntarem:**
- *Isto é Double Buffer, se fazem um estado novo por tick?* No ecrã é o padrão do slide. Nos estados é a intenção do padrão, ninguém lê um estado a meio, com uma cópia nova em vez de reutilizar o buffer. Custa 712 bytes por tick.
- *Para que servem dois estados?* Para interpolar entre eles a qualquer frequência de ecrã.

## 8. Desfazer

«Na petanca, contra a IA, o jogador lança, a IA responde, e o U põe a mesa como estava antes do lançamento do jogador. A resposta da IA vai com ele. Antes de cada lançamento, a simulação guarda a mesa numa pilha. Desfazer é tirar da pilha até à última mesa de onde o jogador lançou e repô-la.»

**Se perguntarem:**
- *Porque não um `undo()` em cada comando, como no slide?* Porque o comando só diz «larga a carga». O que importa desfazer é o que a física fez depois, os choques e as bolas fora, e isso nenhum comando sabe (ADR 0053).
- *Onde guardam o que se desfaz?* No `_history`, uma pilha de mesas. Na p.7 não há pilha: é o próprio comando que guarda o antes (o `self.prev` do `Up`).

## 9. Event Queue

«Numa partida, as teclas chegam quando o jogador carrega, mas os comandos só se aplicam no tick. A 120 FPS, metade dos frames não corre tick nenhum. Por isso o teclado põe numa fila o carregar e o largar do Espaço, e o U, e o loop tira-os pela ordem no tick seguinte. Um toque no Espaço mais curto do que um tick não se perde. O movimento não vai pela fila: conta a tecla que está carregada quando o tick corre. Há mais duas filas na rede: a ligação TCP do lobby, com uma thread, como na p.35, e a caixa de entrada dos comandos do outro PC.»

**Se perguntarem:**
- *Porque é que o teclado não usa uma fila para threads?* Porque no teclado quem põe e quem tira é o mesmo ciclo do jogo. No lobby, quem põe é a thread da ligação, e aí a fila é uma `SimpleQueue`.
- *Diferença entre Event Queue e Observer?* No Observer, os interessados correm na hora. Na Event Queue, o pedido espera numa fila. O golo usa os dois.

## 10. Observer

«A IA marcou: o marcador pulsa e ouve-se o som. Quem vê o golo é o `MatchEvents`, que o encontra nos estados da partida e publica um evento. Não sabe quem está a ouvir. O HUD inscreveu-se no golo quando a partida abriu, e o som inscreveu-se ao arrancar o jogo. Cada ouvinte é uma função, sem herdar de uma classe `Observer`.»

**Se perguntarem:**
- *Onde está o Observer?* No `GameEvents`, em `core/events.py`: um dicionário com uma lista de handlers por tipo de evento.
- *Porque não a forma de classes da p.13?* Porque obrigava o HUD a herdar de uma classe só para ter um método. Em Python, um método já serve de função.
- *O «GOLO» no meio também se inscreve?* Não. O desenho do hóquei escreve-o a partir do estado, enquanto o disco está na baliza. Só o pulso do marcador e o som vêm do evento.

## 11. State

«Nos menus, o S desce a escolha. Numa partida da Pinta, a mesma tecla mexe o jogador para baixo. A janela não pergunta que ecrã está aberto: entrega a tecla ao ecrã atual, e cada ecrã sabe o que ela quer dizer. O menu trata-a ele próprio; o ecrã da partida passa-a ao teclado do jogador. Cada ecrã é um objeto com os mesmos métodos. É o State da aula 4, e as transições entre ecrãs são a DFA da aula 5.»

**Se perguntarem:**
- *Qual é a diferença para o `if/elif` da p.22?* Com 14 ecrãs e seis métodos, cada método tinha 14 ramos. Com objetos, cada ecrã tem o seu código num sítio.
- *Os ecrãs devolvem o ecrã seguinte?* Não. Devolvem o que aconteceu, e a tabela de transições decide.

## 12. Service Locator

«O som do golo pede-se ao locator: `services.get_audio().play`. Quem toca não sabe que classe faz o som. No arranque, o jogo dá ao locator o áudio verdadeiro. Se o PC não tiver placa de som, fica o serviço nulo, e o jogo corre mudo em vez de parar. Nos testes, um provider que anota os sons prova que o golo pede o seu som.»

**Se perguntarem:**
- *Diferença para uma variável global com o objeto do som?* A variável prende quem toca à classe concreta. O locator entrega uma interface, e o provider troca-se sem mexer em quem toca.
- *Porque não a rede no locator?* A sala abre e fecha com os seus ecrãs, e só sete dos 14 a usam, os da sala e os da partida em rede: vai pelo construtor (ADR 0028).

## 13. Singleton

«O Singleton junta duas coisas: só pode haver um objeto da classe, e qualquer código lá chega. Não o usamos. Há uma sala, um objeto dos eventos de jogo e um locator, mas as classes deixam criar outros, e os testes criam: dois PCs no mesmo teste precisam de duas salas. O locator é global, e por isso guarda só o áudio e as imagens.»

**Se perguntarem:**
- *O `services` não é um Singleton com outro nome?* Tem o acesso global, mas não o «só pode haver um». E entrega uma interface, cujo provider se troca com o jogo a correr.
- *Quando faria sentido um Singleton?* Quando é impossível haver dois e o acesso global não esconde nada importante. No nosso jogo, nem a janela precisa.

## 14. Subclass Sandbox

«Os três minijogos são subclasses da `Minigame`. Cada um escreve as suas regras num só método, o `_play`, e só com as oito operações que a base lhe dá: pôr e tirar corpos, avançar a física, saber o que aterrou, levantar eventos, dar pontos e acabar a partida. O hóquei nunca toca no mundo da física nem no marcador diretamente.»

**Se perguntarem:**
- *Diferença para o Template Method?* No Template Method, a base tem o algoritmo e a filha preenche passos. No Sandbox, a filha escreve o algoritmo com as peças da base.
- *O que se ganha?* Se a física, os eventos ou o marcador mudarem, muda um método da base, e não os três minijogos.

## 15. Type Object

«Os obstáculos do hóquei, o L e as duas barras, não são classes. São dados. O `obstacles.json` diz que tipos há, com a forma, o ressalto e a cor, e onde fica cada obstáculo. Cada obstáculo guarda a posição, o ângulo e uma referência para o seu tipo. As duas barras apontam para o mesmo objeto. Um obstáculo novo é uma linha no JSON.»

**Se perguntarem:**
- *O que guarda o tipo e o que guarda o objeto?* O tipo guarda o que todos partilham: forma, restituição e cor. O objeto guarda o que é só seu: posição e ângulo.
- *Como provam a partilha?* Um teste confirma com `assertIs` que as duas barras têm o mesmo objeto tipo.

## 16. Bytecode

«O disco apanhou um power-up. O que ele faz não está escrito em Python: é um programa no `powerups.json`, que uma máquina virtual pequena corre. O `boost` lê a velocidade do disco, multiplica-a por 1,5 e escreve-a de volta. A VM tem oito instruções e uma pilha de números, e não sabe o que é um boost.»

**Se perguntarem:**
- *Porquê uma VM de pilha?* Cada instrução tira do topo o que precisa e põe lá o resultado. Não há variáveis nem registos: é a VM mais simples.
- *Como impedem um programa de partir o jogo?* O montador conta a pilha e recusa o programa ao carregar, e a VM só mexe no jogo pelas operações do `PowerUpTarget`.

## 17. Component

«O jogador da Pinta anda, aponta e dispara. Cada uma destas coisas é um componente: o `Movement`, o `Aim` e o `Launcher`. Não se conhecem. O `update` do jogador passa a intenção a cada um, por ordem. Antes, um só `update` fazia tudo; agora cada componente testa-se sozinho, e o disparo mudou sem tocar no movimento.»

**Se perguntarem:**
- *Diferença para herança?* Com herança, um jogador que anda e dispara seria uma subclasse de um que anda. Aqui, o jogador tem as peças.
- *Diferença para o ECS das gotas?* Aqui, cada componente tem código. No ECS, a entidade é só um número, os componentes são arrays de dados e o código está nos sistemas.

## 18. Flyweight

«O chão da Pinta tem 1200 casas, mas só três tintas: chão limpo, vermelho e azul. O que cada tinta tem de comum, o dono e o desenho, guarda-se uma vez. Cada casa guarda só um byte, o índice da sua tinta. No desenho, todas as casas de uma tinta usam o mesmo ladrilho. E esses bytes são o que vai pela rede.»

**Se perguntarem:**
- *O que é intrínseco e o que é extrínseco?* Intrínseco é o que todas as casas de uma tinta têm igual: o dono e o ladrilho. Extrínseco é a posição de cada casa, que vem do lugar dela na grelha.
- *O que se poupa?* Contra um objeto e um ladrilho por casa: 4,7 KiB de píxeis em vez de 1875 KiB. Contra desenhar os salpicos outra vez em cada casa: o chão desenha-se em 2,2 ms em vez de 5,3 ms (medido com `tools/measure_floor.py`).

## 19. Prototype

«No chão aparecem apanhas. Quem passa por cima fica uns segundos com outro tipo de disparo: é o anel à volta do jogador. Cada tipo de disparo é um protótipo, feito uma vez a partir do `shots.json`, já com tudo calculado. Cada bola que sai é um clone desse protótipo, com o lugar de quem a atirou.»

**Se perguntarem:**
- *Diferença entre Prototype e Type Object?* No Type Object, os objetos apontam para um tipo partilhado. No Prototype, cada objeto novo é uma cópia do modelo e pode ter valores seus.
- *A cópia é rasa. Não é perigoso?* As direções das gotas são um tuplo, que não muda, e o clone só muda o lugar, que é dele. Um teste confirma que mudar um clone não mexe no protótipo.
