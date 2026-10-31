# P4 Padrões, no nosso código

Os padrões da P4 (Game Programming Patterns, de Robert Nystrom) tal como estão no party game. Cada secção entra quando o código entra; por agora há o Command (interfaces do M1) e o Game Loop, o Update Method e o Double Buffer (game loop do M1, ADR 0009).

## Command (pp.3–7)

### O conceito

Um pedido feito objeto. Na versão ingénua (p.4), o código que lê as teclas chama logo as ações (`if tecla == X: saltar()`). Isso prende as ações às teclas: a IA não carrega em teclas, e um comando que chega pela rede também não. Com o Command, cada pedido é um objeto com um método `execute`; quem cria o pedido (teclado, IA, rede) fica separado de quem o executa. O slide mostra depois os comandos numa tabela de teclas (p.5), os comandos que recebem o ator em que atuam (p.6) e os comandos que se desfazem (p.7).

Um exemplo pequeno, fora do nosso código:

```python
class Jump:
    def execute(self, actor: list[str]) -> None:
        actor.append("jump")

actor: list[str] = []
for command in [Jump(), Jump()]:  # podiam vir do teclado, da IA ou da rede
    command.execute(actor)
assert actor == ["jump", "jump"]
```

### Onde está no nosso código

- `party/core/commands.py`: os comandos `Move`, `Aim`, `Charge`, `Release` e `Neutral`. Explicação linha a linha em [`codigo/party/core/commands.md`](codigo/party/core/commands.md).
- `party/core/controller.py`: o `Controller`, o contrato de quem produz comandos. Explicação em [`codigo/party/core/controller.md`](codigo/party/core/controller.md).

```python
@dataclass(frozen=True, slots=True)
class Move(Command):
    """Move direction; each axis in [-1, 1]. The minigame decides the speed."""

    x: float
    y: float
    ...
    def execute(self, intent: PlayerIntent) -> None:
        intent.move_x = self.x
        intent.move_y = self.y
```

Em cada tick, o minijogo pede comandos aos dois controladores (`poll`) e executa-os. O teclado, a IA e a rede dão os mesmos objetos.

### Porquê assim, e o que ficou de fora

- **O recetor é a intenção do jogador, não o taco.** No slide (p.6), o comando mexe no ator. Aqui escreve numa `PlayerIntent` ("quero ir para a esquerda"), e o minijogo decide no passo fixo o que isso dá em física. O comando não conhece velocidades nem colisões, e as velocidades afinam-se num sítio só.
- **Os comandos são imutáveis e levam o tick.** São factos ("no tick 812, o jogador quis X"), que passam por uma fila e pela rede sem ninguém os poder mudar. O tick deixa o anfitrião descartar repetidos e atrasados no M2. Um replay também seria possível, com um cuidado: pela rede, os eixos passam a `float32` (0.1 chega como 0.100000001), por isso um replay tem de gravar os comandos já descodificados, e não os originais.
- **A intenção partilhada tem um custo.** Os comandos escrevem e o minijogo lê a mesma `PlayerIntent`: é common coupling (P3 p.9). Fica contido: uma estrutura de cinco campos, definida no mesmo ficheiro dos comandos, com quem a escreve e quem a lê conhecidos. É o preço de o comando não saber nada de física.
- **Largar o jogo também é um comando.** Na pausa ou no alt-tab, o controlador local manda um `Neutral`, que repõe a intenção neutra. Durante a pausa ninguém consulta os controladores, e o jogo não pode retomar com uma tecla dada como premida desde antes: a intenção recomeça limpa, faça o sistema o que fizer às teclas largadas fora da janela. Por ser comando, no M2 viaja pela rede e o anfitrião sabe que o convidado largou o jogo (ADR 0009).
- **Também são dados.** Cada comando sabe passar-se a bytes (`pack`), para ir pela rede (ver `p08_rede.md`).
- **Ficou de fora:** um comando por tecla, à maneira do slide (`JumpCommand`, `FireCommand`…). Os nossos três minijogos partilham os mesmos controlos (mover, apontar, carregar), por isso cinco comandos chegam para os três.
- **Ainda não está:** o desfazer (p.7). Entra na petanca, para desfazer o último lançamento contra a IA.

### Números

Um comando tem 5 bytes de cabeçalho (tipo e tick), mais 8 no `Move`, 4 no `Aim` e 0 no `Charge`, no `Release` e no `Neutral`.

### Perguntas que o júri pode fazer

1. **Que problema resolve o Command aqui?** Há três fontes de comandos (teclado, IA, rede) e um só minijogo. Sem o padrão, o minijogo teria de saber de onde vem cada pedido.
2. **Qual é a diferença para o slide?** O recetor: no slide é o ator, aqui é a intenção do jogador. Assim, o comando não depende da física.
3. **Onde está o desfazer?** Ainda não: entra na petanca (M3).

## Game Loop (p.24)

### O conceito

O slide mostra o ciclo **process input → update game → render**, com um relógio antes de voltar ao início. Um game loop tem três exigências:

1. Não bloquear à espera de input: o jogo continua a mexer mesmo sem o jogador tocar em nada.
2. Controlar o ritmo: sem isso, o jogo anda mais depressa num PC mais rápido.
3. Separar o tempo de jogo do tempo real.

A terceira tem duas soluções. Com passo variável, cada frame multiplica as velocidades pelo tempo que passou: é simples, mas a física dá resultados diferentes conforme os FPS. Com passo fixo, a física avança sempre em fatias iguais, e um acumulador decide quantas fatias cabem em cada frame. O slide não detalha o acumulador; a técnica é de Glenn Fiedler, "Fix Your Timestep!" (2004), https://gafferongames.com/post/fix_your_timestep/.

### Onde está no nosso código

- `party/core/loop.py`: o `FixedStep` (o acumulador) e o `GameLoop` (input e update, tick a tick). Explicação em [`codigo/party/core/loop.md`](codigo/party/core/loop.md).
- `party/app.py`: a janela, a fila de eventos, o relógio e o render, uma vez por frame. Explicação em [`codigo/party/app.md`](codigo/party/app.md).

```python
    def advance(self, frame_ns: int) -> int:
        """Add one frame of real time; returns how many ticks to run now."""
        ...
        self._accumulator_ns += min(frame_ns, self._max_frame_ns)
        ticks, self._accumulator_ns = divmod(self._accumulator_ns, self._tick_ns)
        return ticks
```

```python
        while running:
            for event in pygame.event.get():  # never waits: the game keeps moving without input
                ...
            now = time.perf_counter_ns()
            loop.advance(now - last)
            last = now
            renderer.draw(screen, loop.previous, loop.current, loop.alpha)
            pygame.display.flip()  # Double Buffer (P4 p.23): the finished frame goes on screen at once
            clock.tick(MAX_FPS)
```

As três exigências: o `event.get()` não bloqueia; o `clock.tick(120)` controla o ritmo do desenho; o acumulador separa o tempo de jogo (ticks de 1/60 s, arredondados a 16 666 666 ns) do tempo real (frames do tamanho que tiverem).

### Porquê assim, e o que ficou de fora

- **Passo fixo, e não variável.** Com passo variável, um PC lento dava passos maiores: o disco atravessava paredes mais vezes, a deteção contínua (P6 pp.17–18) trabalhava com intervalos diferentes, e em rede os dois PCs simulavam coisas diferentes. Com passo fixo, o resultado é o mesmo a 30 ou a 144 FPS.
- **Tempo em nanossegundos inteiros.** Somar 1/60 em `float` acumula erro de arredondamento; com inteiros, a soma é exata.
- **Limite de 0,25 s por frame.** A "espiral da morte" acontece quando um tick custa mais tempo real do que o tempo que simula: cada frame deixa mais tempo por simular do que o anterior, o loop corre cada vez mais ticks e o jogo congela. O limite corta essa dívida: nunca entram mais de 0,25 s por frame (15 ou 16 ticks, conforme o resto do acumulador), e um PC lento demais vê o jogo abrandar em vez de congelar. Com 4 µs por tick estamos longe disso. Aqui, o limite serve sobretudo para uma janela parada (arrastada, num breakpoint, num engasgo do PC) não avançar segundos de jogo num só frame. O alt-tab já é tratado pela pausa.
- **Ficou de fora:** um tick por frame preso aos 60 FPS (`clock.tick(60)`, como no snake da aula 1). É o mais simples, mas o jogo abranda quando o PC não chega aos 60 (ADR 0009).

### Números

Um tick do hóquei demora 4,0 µs: 0,02% dos 16,6 ms de um frame a 60 FPS (`python -m tools.measure_tick`, ver [`codigo/tools/measure_tick.md`](codigo/tools/measure_tick.md)).

### Perguntas que o júri pode fazer

1. **Porque passo fixo?** Para a física não depender dos FPS. Com passo variável, um PC lento simula outra coisa.
2. **O que é o acumulador?** O tempo real que ainda não foi simulado. Cada frame junta o seu tempo, e o loop tira fatias de 1/60 s enquanto houver; o resto fica para o frame seguinte.
3. **O que é a espiral da morte, e como a evitam?** Quando um tick custa mais tempo real do que os 16,7 ms que simula, cada frame fica com mais tempo por simular do que o anterior, e o loop nunca recupera. O limite de 0,25 s por frame corta a dívida: o jogo abranda em vez de congelar. Com 4 µs por tick isso não nos acontece; um engasgo do PC dá só uma rajada de ticks, que o limite também encurta.
4. **E se não houver input?** O `pygame.event.get()` devolve uma lista vazia e o jogo continua.

## Update Method (pp.25–26)

### O conceito

O mundo tem uma coleção de objetos, e cada um tem um método `update` que simula um frame (aqui, um tick) do seu comportamento. O loop chama o `update` de todos sem saber o que cada um faz. É o que liga o Game Loop aos objetos do jogo.

### Onde está no nosso código

Em dois níveis:

- O `GameLoop` chama o `update` do minijogo, uma vez por tick, através do contrato `Simulation` (`party/core/loop.py`, ver [`codigo/party/core/loop.md`](codigo/party/core/loop.md)).
- O `HockeySimulation` chama o `update` de cada taco (`party/minigames/hockey/simulation.py`, ver [`codigo/party/minigames/hockey/simulation.md`](codigo/party/minigames/hockey/simulation.md)).

```python
    def update(self, tick: int, intents: Sequence[PlayerIntent], dt: float) -> HockeyState:
        ...
        for paddle, intent in zip(self._paddles, intents):
            paddle.update(intent, dt)
        self._world.step(dt)
        for paddle in self._paddles:
            paddle.confine()
        return self._snapshot(tick, HockeyEvent(0))
```

O `Paddle.update` transforma a intenção do jogador em velocidade e ângulo; a física move o corpo a seguir.

### Porquê assim, e a diferença para o slide

- O `update` do minijogo recebe o tick, as intenções e o dt, e devolve o `State`: os dados entram por argumento e saem pelo retorno (data coupling, P3 p.9), e o loop não precisa de saber como o minijogo guarda as coisas.
- O taco muda a velocidade, não a posição. Mover corpos é trabalho da física, que vai precisar da velocidade do taco para os choques.
- **Ficou de fora:** o `pygame.sprite.Group.update` que o `design.md` previa. Os objetos do jogo são Python puro, sem pygame, para se testarem sem janela (regra do `CLAUDE.md`).
- Quando entrar o `Minigame` com Subclass Sandbox e os componentes (P4, P9), o segundo nível passa a ser o `update` de cada componente.

### Perguntas que o júri pode fazer

1. **Onde está o Update Method?** O loop chama `Simulation.update` uma vez por tick; o hóquei chama `Paddle.update` em cada taco.
2. **Porque é que o loop não chama os tacos diretamente?** Porque o loop serve os três minijogos e não sabe o que há dentro de cada um. Só sabe que o minijogo tem um `update`.

## Double Buffer (p.23)

### O conceito

Quando um sistema lê um estado enquanto outro o escreve, quem lê pode apanhá-lo a meio. O Double Buffer usa dois: escreve-se no de trás, lê-se o da frente, e no fim trocam-se. O caso clássico é o ecrã: desenha-se numa imagem escondida e mostra-se de uma vez.

### Onde está no nosso código

Em três sítios:

- **No ecrã:** o desenho é feito na superfície da janela, que não se vê até ao `pygame.display.flip()` (`party/app.py`). Sem isso, o monitor podia mostrar um frame a meio.
- **No estado:** o minijogo atualiza o seu mundo (o buffer de trás) e, no fim do tick, faz um `State` imutável (o da frente) que o desenho, a IA e a rede leem (`party/core/state.py`, ver [`codigo/party/core/state.md`](codigo/party/core/state.md)).
- **No loop:** o `GameLoop` guarda os dois últimos estados, `previous` e `current`. A simulação faz o próximo enquanto o desenho lê estes dois, e a troca é mudar duas referências (`party/core/loop.py`).

```python
        self._previous, self._current = self._current, state
```

O desenho usa os dois para interpolar: desenha `previous + (current − previous) × alpha`, em que `alpha` é a fração de tick que sobrou no acumulador (`party/minigames/hockey/renderer.py`, ver [`codigo/party/minigames/hockey/renderer.md`](codigo/party/minigames/hockey/renderer.md)).

### Porquê assim, e a diferença para o slide

- No slide, os dois buffers reutilizam-se e trocam. Aqui, cada tick faz um `State` novo, porque o estado também vai para a rede e para a IA, e um objeto imutável pode ser lido por todos sem cuidados. O custo está medido: 648 bytes temporários por tick, sem fuga.
- A interpolação deixa o movimento suave a qualquer ritmo de desenho, com a simulação a 60: a 120 FPS (o limite da `app.py`), cada frame mostra o disco num ponto novo. Sem ela, o disco parava em alguns frames e saltava noutros. O preço é ver o jogo até um tick atrás (cerca de 17 ms). A interpolação não resolve tudo: sem vsync pode haver tearing, e um ecrã de 144 Hz recebe os 120 frames com cadência irregular. O vsync fica por decidir. No M2, o PC que não é anfitrião interpola da mesma maneira os estados que recebe a 30 por segundo.
- Num frame com vários ticks, o golo de um tick do meio não está no `current`. Por isso o loop entrega os estados de todos os ticks do frame (`frame_states`), e o som percorre-os todos.

### Números

| Medida | Valor |
|---|---|
| Memória temporária por tick (um `State` novo e o resto) | 648 bytes |
| Memória retida depois de 10 000 ticks | 0,5 KiB |
| Desenho de um frame, com interpolação, fora do ecrã | 54,7 µs |

### Perguntas que o júri pode fazer

1. **Onde está o Double Buffer?** No `display.flip` do ecrã, e no par `previous`/`current` de estados imutáveis do loop.
2. **Isto é mesmo Double Buffer, se fazem um estado novo por tick?** No ecrã é o padrão tal como no slide. Nos estados, é a intenção do padrão (ninguém lê um estado a meio), com uma cópia nova em vez de reutilizar o buffer. A cópia mede-se em 648 bytes por tick.
3. **Para que servem dois estados, se o desenho podia ler só o último?** Para interpolar entre eles e o movimento ser suave a qualquer frequência de ecrã.
4. **Como é que um golo não se perde quando correm dois ticks num frame?** O loop guarda os estados de todos os ticks do frame em `frame_states`.
