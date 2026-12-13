# Deck dos padrões: o que dizer

**Em resumo:** o que se diz em cada slide do deck dos padrões, em voz alta, e as perguntas que o docente pode fazer a seguir, com uma resposta curta. Cada fala começa pelo que se vê no jogo e só depois dá o nome da matéria. O que cada slide mostra está no [`slides.md`](slides.md); a explicação completa de cada padrão, no [`p04_padroes.md`](../p04_padroes.md).

## Como usar

- **Para estudar:** lê a fala em voz alta com o slide à frente e, sem olhar, responde às perguntas. Depois confere. Se a resposta ficou fraca, a secção do padrão no `p04_padroes.md` tem a explicação toda e mais perguntas.
- **Para apresentar:** 11 min com os 20 slides, ou 6 min só com os marcados com ★ no `slides.md` (1, 2, 3, 7, 10, 11, 13, 15, 16, 18 e 20). Quem fala cada slide combina-se entre os dois; cada um explica de preferência o que o outro fez.
- **Termos:** os nomes dos padrões ficam em inglês, como nos slides das aulas.

## 1. Capa

«Este é o nosso party game: três minijogos para dois jogadores. Vamos mostrar os 15 padrões da aula 4 tal como estão no código.»

## 2. O jogo

«São três minijogos vistos de cima. O hóquei e a Pinta a arena jogam-se em tempo real. A petanca joga-se por turnos. Qualquer um dá para jogar contra a IA ou em rede, entre dois PCs. Os três correm no mesmo motor, e é nesse motor que está a maior parte dos padrões.»

## 3. O mapa dos padrões

«Dos 15 padrões da P4, usamos 14. Oito estão no motor e servem os três minijogos. O Subclass Sandbox é a base dos minijogos. Os outros ficam no minijogo onde faziam falta: o Type Object e o Bytecode no hóquei, o Component, o Flyweight e o Prototype na Pinta, e o desfazer do Command na petanca. O Singleton ficou de fora, de propósito, e explicamos porquê.»

## 4. Game Loop

«O jogo avança sempre em ticks de 1/60 de segundo, seja o PC rápido ou lento. Cada frame junta o tempo real que passou num acumulador, e o loop corre um tick por cada 1/60 s que lá cabe. O que sobra fica para o frame seguinte. Assim, a física dá o mesmo resultado a 30 ou a 144 FPS. Em rede, só o anfitrião simula, mas os dois PCs contam os ticks ao mesmo ritmo, e cada comando e cada estado levam o número do seu tick.»

**Se perguntarem:**
- *Porque não passo variável?* Porque um PC lento dava passos maiores: o disco podia atravessar paredes, e o mesmo lance dava resultados diferentes conforme o PC.
- *O que é a espiral da morte?* Quando um tick custa mais tempo do que simula, o loop nunca recupera. O limite de 0,25 s por frame corta essa dívida: o jogo abranda em vez de congelar.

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

## 7. Command

«Aqui a IA está a jogar hóquei. Não carrega em teclas: dá comandos, os mesmos que o teclado dá e que chegam pela rede. Cada pedido é um objeto com um `execute`. Em cada tick, o loop pede os comandos a cada controlador e executa-os. O comando não mexe no taco: escreve a intenção do jogador, e o minijogo decide o que isso dá na física.»

**Se perguntarem:**
- *Que problema resolve?* Há três fontes de comandos, o teclado, a IA e a rede, e um só minijogo. Sem o padrão, o minijogo tinha de saber de onde vem cada pedido.
- *Qual é a diferença para o slide?* O recetor. No slide é o ator; aqui é a intenção do jogador, por isso o comando não depende da física.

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

## 20. Fecho

«Isto é o que os padrões fazem no jogo. Agora abrimos o projeto: por que minijogo quer começar?»
