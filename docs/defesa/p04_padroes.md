# P4 Padrões, no nosso código

**Em resumo:** este ficheiro explica as receitas de organização de código da aula 4, os «padrões», e onde o jogo usa cada uma. Cada receita resolve um problema que se repete, como pôr o jogo a andar ao mesmo ritmo em PCs diferentes, ou fazer o som saber que houve um golo. Para cada uma, diz a ideia, mostra o código do jogo e explica o que ficou de fora e porquê.

Os padrões da P4 (Game Programming Patterns, de Robert Nystrom) tal como estão no party game. Cada secção entra quando o código entra; por agora há o Command (interfaces e controladores do M1, ADR 0008 e ADR 0010), o Game Loop, o Update Method e o Double Buffer (game loop do M1, ADR 0009), a Event Queue (fila do teclado, ADR 0010), o Observer (eventos de jogo, ADR 0033), o Type Object (obstáculos e power-ups do hóquei, ADR 0017 e ADR 0018), o Bytecode (efeitos dos power-ups, ADR 0018), o Subclass Sandbox (base dos minijogos, ADR 0021), o Component (o jogador da Pinta, ADR 0041), o Flyweight (a tinta do chão da Pinta, ADR 0042), o Prototype (os tipos de disparo da Pinta, ADR 0043) e o Service Locator (o áudio, ADR 0034, com o provider verdadeiro no ADR 0055, e as imagens, ADR 0060), com o Singleton, que não se usa, e porquê.

## Command (pp.3–7)

### O conceito

Um pedido feito objeto. Na versão ingénua (p.4), o código que lê as teclas chama logo as ações (`if tecla == X: saltar()`). Isso prende as ações às teclas: a IA não carrega em teclas, e um comando que chega pela rede também não. Com o Command, cada pedido é um objeto com um método `execute`; quem cria o pedido (teclado, IA, rede) fica separado de quem o executa. O slide mostra depois os comandos numa tabela de teclas (p.5), os comandos que recebem o ator em que atuam (p.6) e os comandos que se desfazem (p.7).

Um exemplo pequeno, fora do nosso código:

**Problema:** se o código que lê as teclas chamar as ações diretamente, a IA e a rede não as podem pedir; com cada pedido feito objeto, quem o cria e quem o executa ficam separados.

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

- `party/core/commands.py`: os comandos `Move`, `Aim`, `Charge`, `Release`, `Neutral` e `Undo`. Explicação linha a linha em [`codigo/party/core/commands.md`](codigo/party/core/commands.md).
- `party/core/controller.py`: o `Controller`, o contrato de quem produz comandos. Explicação em [`codigo/party/core/controller.md`](codigo/party/core/controller.md).
- `party/core/keyboard.py`: o `KeyboardController`, que transforma as teclas em comandos, e o `KeyBindings`, o mapa das teclas. Explicação em [`codigo/party/core/keyboard.md`](codigo/party/core/keyboard.md).
- `party/minigames/hockey/ai.py`: a `HockeyAI`, que dá os mesmos comandos a partir do estado do jogo. Explicação em [`codigo/party/minigames/hockey/ai.md`](codigo/party/minigames/hockey/ai.md).

**Problema:** o minijogo precisa de um pedido que chegue igual do teclado, da IA ou da rede, e que ninguém possa alterar pelo caminho.

```python
@dataclass(frozen=True, slots=True)
class Move(Command):
    """Move direction; each axis in [-1, 1]. The minigame decides the speed."""

    x: float
    y: float

    TYPE_ID = 1
    PAYLOAD = struct.Struct("!ff")

    def _validate(self) -> None:
        _check_axis("x", self.x)
        _check_axis("y", self.y)

    def execute(self, intent: PlayerIntent) -> None:
        intent.move_x = self.x
        intent.move_y = self.y
```

O `TYPE_ID` e o `PAYLOAD` dizem como o `Move` vai pela rede, em bytes ([`p08_rede.md`](p08_rede.md)). O `_validate` recusa logo ao criar o comando um eixo fora de [-1, 1], e também um NaN, que falha a comparação.

Em cada tick, o loop (`GameLoop._run_tick`) pede comandos aos dois controladores (`poll`) e executa-os. O teclado, a IA e a rede dão os mesmos objetos. O teclado faz-se assim:

**Problema:** as teclas premidas são só um estado, e alguém tem de o transformar num pedido de movimento, e só quando a direção muda, para não mandar 600 pedidos iguais em dez segundos.

```python
        move_x = self._axis(bindings.left, bindings.right)
        move_y = self._axis(bindings.up, bindings.down)
        if move_x != self._move_x or move_y != self._move_y:
            self._move_x, self._move_y = move_x, move_y
            commands.append(Move(tick, float(move_x), float(move_y)))
```

E a IA chega ao mesmo `Move` por outro caminho, a partir do alvo que a sua máquina de estados escolhe ([`codigo/party/minigames/hockey/ai.md`](codigo/party/minigames/hockey/ai.md)):

**Problema:** a IA decide para onde quer ir, mas o minijogo só percebe pedidos `Move`; este bloco traduz o alvo da IA no mesmo pedido que o teclado faz.

```python
        move_x, move_y = _stick(self._target[0] - paddle.x, self._target[1] - paddle.y)
        if move_x != self._move_x or move_y != self._move_y:
            self._move_x, self._move_y = move_x, move_y
            commands.append(Move(tick, move_x, move_y))
```

No teclado, os eixos são inteiros (uma tecla está premida ou não) e só passam a `float` no comando; a IA calcula-os já em `float`, porque pode empurrar o stick a meio. O minijogo não distingue um do outro. Montar IA contra IA, ou trocar o teclado pela rede, muda só os controladores que a `app.py` passa ao loop.

### Porquê assim, e o que ficou de fora

- **O recetor é a intenção do jogador, não o taco.** No slide (p.6), o comando mexe no ator. Aqui escreve numa `PlayerIntent` ("quero ir para a esquerda"), e o minijogo decide no passo fixo o que isso dá em física. O comando não conhece velocidades nem colisões, e as velocidades afinam-se num sítio só.
- **Os comandos são imutáveis e levam o tick.** São factos ("no tick 812, o jogador quis X"), que passam por uma fila e pela rede sem ninguém os poder mudar. O tick deixa o anfitrião descartar repetidos e atrasados no M2. Um replay também seria possível, com um cuidado: pela rede, os eixos passam a `float32` (0.1 chega como 0.100000001), por isso um replay tem de gravar os comandos já descodificados, e não os originais.
- **A intenção partilhada tem um custo.** Os comandos escrevem e o minijogo lê a mesma `PlayerIntent`: é common coupling (P3 p.9). Fica contido: uma estrutura de seis campos, definida no mesmo ficheiro dos comandos, com quem a escreve e quem a lê conhecidos. É o preço de o comando não saber nada de física.
- **Largar o jogo também é um comando.** Na pausa ou no alt-tab, o controlador local manda um `Neutral`, que repõe a intenção neutra. Durante a pausa ninguém consulta os controladores, e o jogo não pode retomar com uma tecla dada como premida desde antes: a intenção recomeça limpa, faça o sistema o que fizer às teclas largadas fora da janela. Por ser comando, no M2 viaja pela rede e o anfitrião sabe que o convidado largou o jogo (ADR 0009).
- **Também são dados.** Cada comando sabe passar-se a bytes (`pack`), para ir pela rede (ver `p08_rede.md`).
- **A rede é mais um controlador.** No anfitrião, o `NetworkController` dá ao minijogo os comandos do outro PC: os mesmos objetos do teclado, tirados dos datagramas e filtrados pelo tick. O minijogo não sabe que vieram da rede ([`remote_commands.md`](codigo/party/net/remote_commands.md); [`p08_rede.md`](p08_rede.md#comandos-por-udp-repetidos-pp11-e-20)).
- **A tabela de teclas está ao contrário do slide.** Na p.5, um dicionário vai da tecla para o comando (`w` dá `Up`). O nosso `KeyBindings` vai da ação para a tecla, porque um eixo sai de duas teclas ao mesmo tempo: A e D premidas dão zero, e numa tabela tecla → comando cada tecla não sabe das outras. As teclas continuam a ser dados: trocá-las é criar outro `KeyBindings`.
- **As teclas esperam numa fila pelo tick.** O slide executa o comando no momento em que lê a tecla. Aqui, as teclas chegam ao ritmo dos frames e os comandos aplicam-se ao ritmo dos ticks, por isso o teclado guarda-as numa fila até ao `poll` seguinte. Assim, um toque mais curto do que um frame continua a dar `Charge` e `Release`. É a Event Queue da mesma aula (ver abaixo) e o "pôr pedidos em fila" da definição do Command (p.3).
- **Os eixos só se mandam quando mudam.** A intenção guarda o último `Move` e o último `Aim`, por isso o teclado e a IA só criam um comando quando o valor muda. Com o D premido durante dez segundos, sai um `Move` e não 600.
- **Ficou de fora:** um comando por tecla, à maneira do slide (`JumpCommand`, `FireCommand`…). Os nossos três minijogos partilham os mesmos controlos (mover, apontar, carregar), por isso seis comandos chegam para os três.
- **Ficou de fora:** ler o teclado com `pygame.key.get_pressed()` em cada tick. Era mais curto, mas perdia os toques curtos e prendia o controlador ao estado global do pygame (ADR 0010).
- **O desfazer (p.7) guarda o estado, e não desfaz comandos.** No slide, cada comando tem um `undo()` que desfaz o seu `execute`. Na petanca, o que se desfaz é um lançamento e tudo o que a física fez depois: choques, o bolim empurrado, bolas fora. Desfazer o `Release` não traz nada disso de volta. Por isso a simulação guarda a mesa de antes de cada lançamento, e o comando `Undo` pede-lhe para a repor (ADR 0053). Guardar o estado para o repor é o padrão Memento, que não está nos slides.

### Números

Um comando tem 5 bytes de cabeçalho (tipo e tick), mais 8 no `Move`, 4 no `Aim` e 0 no `Charge`, no `Release`, no `Neutral` e no `Undo`.

O teclado e a IA juntos acrescentaram 0,4 µs a cada tick (de 4,0 para 4,4 µs, medido antes e depois no mesmo dia), e a memória temporária por tick ficou nos 648 bytes. A IA, a 200 unidades do alvo, chega em 46 ticks (0,77 s) e manda 22 comandos pelo caminho.

### Perguntas que o júri pode fazer

1. **Que problema resolve o Command aqui?** Há três fontes de comandos (teclado, IA, rede) e um só minijogo. Sem o padrão, o minijogo teria de saber de onde vem cada pedido.
2. **Qual é a diferença para o slide?** O recetor: no slide é o ator, aqui é a intenção do jogador. Assim, o comando não depende da física. E a tabela de teclas vai da ação para a tecla, porque os eixos dependem de duas teclas.
3. **Onde está o desfazer?** Na petanca, contra a IA: a tecla U manda um `Undo`, e a simulação repõe a mesa de antes do último lançamento do jogador, com a resposta da IA também desfeita (secção seguinte).
4. **Como provam que o minijogo não sabe quem joga?** O loop recebe uma lista de controladores e só lhes chama o `poll`. A `app.py` põe o teclado num lugar e a IA no outro, e um jogo IA contra IA é só trocar o teclado por outra `HockeyAI`. Os testes do teclado e da IA comparam os mesmos objetos `Move`.
5. **Porque é que o teclado não manda um `Move` em cada tick?** Porque a intenção guarda o último. Mandar só quando muda dá o mesmo resultado com menos objetos e, no M2, com menos mensagens na rede.
6. **Como mudaram a forma de carregar sem mexer nos minijogos?** Com o modo de dois toques (`--tap-to-charge`, #80), para quem não consegue segurar uma tecla: o primeiro toque no Espaço manda `Charge` e o segundo `Release`. Só o teclado muda ([`codigo/party/core/keyboard.md`](codigo/party/core/keyboard.md)). Os comandos são os mesmos, e a simulação, a IA e a rede não sabem do modo. É o Command a separar quem pede de quem executa.

## Desfazer: o último lançamento da petanca (p.7)

### O conceito

- **Desfazer** é voltar ao estado de antes de uma ação. A P4 p.7 fá-lo com o Command: cada comando sabe desfazer-se. O `Up` guarda a posição anterior (`self.prev`) antes de mexer no ator, e o `undo()` repõe-na. O slide não tem pilha: para desfazer mais do que um passo, guardam-se os comandos executados e tira-se sempre o último (fora dos slides).
- Isto funciona quando cada comando sabe o seu contrário (mover para a direita ↔ mover para a esquerda). Quando a ação tem consequências que o comando não controla, como uma bola que bate noutras, o contrário não existe. Então guarda-se o estado de antes e repõe-se: é o padrão **Memento**, que não está nos slides.

Um exemplo pequeno, fora do nosso código (testado):

**Problema:** uma ação pode mexer em tudo, e desfazê-la passo a passo não repunha o que estava; guarda-se uma cópia do estado antes de cada ação, e desfazer é voltar à última cópia.

```python
history: list[list[int]] = []
field = [1, 2]
history.append(list(field)); field.append(3)   # antes de cada ação, uma cópia do estado
history.append(list(field)); field.remove(1)   # mesmo que a ação mexa em tudo
field = history.pop()                          # desfazer: repor a cópia
print(field)                                   # [1, 2, 3]
```

### Onde está no nosso código

- O pedido é o comando `Undo` (`party/core/commands.py`), que o teclado manda com a tecla U ([`codigo/party/core/commands.md`](codigo/party/core/commands.md), [`codigo/party/core/keyboard.md`](codigo/party/core/keyboard.md)).
- O desfazer está no `PetanqueSimulation._undo` (`party/minigames/petanque/simulation.py`, [`codigo/party/minigames/petanque/simulation.md`](codigo/party/minigames/petanque/simulation.md)).

**Problema:** depois de um lançamento, os choques e os lançamentos da IA mexem na mesa toda, e desfazer só o lançamento não trazia as bolas de volta; por isso a simulação repõe a mesa guardada antes do último lançamento do jogador.

```python
        history = self._history
        if not any(table.thrower == seat for table in history):
            return
        while history[-1].thrower != seat:
            history.pop()
        self.set_table(history.pop())
```

- **A pilha** é o `_history`: antes de cada lançamento da ronda, a simulação guarda a `Table` (a mesa parada: bolim, bolas, quem lança, bolas que faltam). A `Table` e o `set_table` vêm da procura da IA (ADR 0050, P10), que os usa numa simulação à parte, só dela; o desfazer reaproveita-os na simulação da partida.
- **Desfazer** tira da pilha até à última mesa em que o jogador lançou, e repõe-na. As mesas de cima são as respostas da IA, e vão com ela: desfazer o lançamento do jogador desfaz também o que a IA fez depois.
- Só contra a IA (`undo_seat=0`, na `matches.py`), só enquanto se aponta, e só na ronda em curso.

### Porquê assim, e o que ficou de fora

- **Guardar o estado, e não desfazer comandos** (ADR 0053): o `undo()` de cada comando não traz de volta os choques nem as bolas fora.
- **O pedido é um comando**, como no slide, e não uma tecla tratada à parte: passa pela mesma fila e pelo mesmo `execute`, e o minijogo não sabe se veio do teclado.
- **Ficou de fora:** refazer (redo). A pilha permitia-o, mas a issue não o pede, e contra a IA o jogador lança outra vez.
- **Ficou de fora:** desfazer em rede. Os dois PCs teriam de concordar com o desfazer; contra a IA, só há um jogador a decidir.

### Perguntas que o júri pode fazer

1. **Onde guardam o que se desfaz?** No `_history`, uma pilha de mesas. Na p.7 não há pilha: cada comando guarda o seu antes (`self.prev`). Aqui guarda-se a mesa inteira, e desfazer é repô-la, e não chamar um `undo()`.
2. **Porque não um `undo()` em cada comando, como no slide?** Porque o comando só escreve na intenção («larga a carga»). O que importa desfazer é o que a física fez depois, e isso nenhum comando sabe.
3. **E a jogada da IA?** Sai com o desfazer: a pilha tira as mesas até à do último lançamento do jogador. Se a IA estava a meio de uma carga, manda um `Neutral` para a largar.

## Game Loop (p.24)

### O conceito

O slide mostra o ciclo **process input → update game → render**, com um relógio antes de voltar ao início. As três exigências seguintes não estão no slide. Vêm do livro que a P4 diz seguir (p.2), Robert Nystrom, *Game Programming Patterns*, capítulo "Game Loop" (https://gameprogrammingpatterns.com/game-loop.html): o loop "processes user input without blocking" e "tracks the passage of time to control the rate of gameplay", para "decouple the progression of game time from user input and processor speed".

1. Não bloquear à espera de input: o jogo continua a mexer mesmo sem o jogador tocar em nada.
2. Controlar o ritmo: sem isso, o jogo anda mais depressa num PC mais rápido.
3. Separar o tempo de jogo do tempo real.

A terceira tem duas soluções. Com passo variável, cada frame multiplica as velocidades pelo tempo que passou: é simples, mas a física dá resultados diferentes conforme os FPS. Com passo fixo, a física avança sempre em fatias iguais, e um acumulador decide quantas fatias cabem em cada frame. O slide não detalha o acumulador. O mesmo capítulo do Nystrom descreve-o na secção "Play catch up" (uma variável `lag` que junta o tempo real, e um `while (lag >= MS_PER_UPDATE)` que corre os passos fixos) e a interpolação em "Stuck in the middle" (`render(lag / MS_PER_UPDATE)`). A versão mais citada é a de Glenn Fiedler, "Fix Your Timestep!" (2004), https://gafferongames.com/post/fix_your_timestep/.

### Onde está no nosso código

- `party/core/loop.py`: o `FixedStep` (o acumulador) e o `GameLoop` (input e update, tick a tick). Explicação em [`codigo/party/core/loop.md`](codigo/party/core/loop.md).
- `party/app.py`: a janela, a fila de eventos, o relógio e o render, uma vez por frame. Explicação em [`codigo/party/app.md`](codigo/party/app.md).
- `party/screens/match.py`: o ecrã do jogo, que entrega cada frame à partida. Explicação em [`codigo/party/screens/match.md`](codigo/party/screens/match.md).

**Problema:** o jogo tem de andar à mesma velocidade num PC lento e num rápido, por isso o tempo real de cada frame tem de virar ticks inteiros de tamanho fixo, e um frame muito longo não pode juntar segundos de jogo.

```python
    def advance(self, frame_ns: int) -> int:
        """Add one frame of real time; returns how many ticks to run now."""
        if frame_ns < 0:
            raise ValueError(f"frame_ns must not be negative, got {frame_ns}")
        if self._paused:
            return 0
        self._accumulator_ns += min(frame_ns, self._max_frame_ns)
        ticks, self._accumulator_ns = divmod(self._accumulator_ns, self._tick_ns)
        return ticks
```

Um frame com tempo negativo é um erro de quem chama, e dá erro logo. Em pausa, o acumulador não recebe nada: nenhum tick corre, e ao voltar não há tempo atrasado para recuperar. Um frame mais longo do que `MAX_FRAME_NS` (250 ms, por exemplo ao arrastar a janela) conta só como 250 ms.

O ciclo da janela passa cada frame ao ecrã que estiver aberto (o padrão State, mais abaixo):

**Problema:** o jogo tem de desenhar e avançar sem nunca esperar por uma tecla, e a imagem acabada tem de aparecer no ecrã de uma vez.

```python
        while not flow.finished:
            deliver_events(pygame.event.get(), events, flow, renderer)  # never waits: the game moves without input
            now = time.perf_counter_ns()
            update_screen(flow, now - last)  # the match advances only on its own screen
            last = now
            flow.screen.draw(window)
            pygame.display.flip()  # Double Buffer (P4 p.23): the finished frame goes on screen at once
            clock.tick(frame_cap)
```

O `events.dispatch` fica com os eventos de jogo (o golo e o fim, [`p07_eventos.md`](p07_eventos.md)), o `switch_debug` com o F3 do modo de debug, e os outros eventos vão para o fluxo pelo `handle_event` ([`app.md`](codigo/party/app.md)). O `update_screen` chama o `update` do ecrã aberto. No ecrã do jogo, o `update` avança a partida, publica o que mudou nela e passa aos sons os estados dos ticks do frame; o `draw` desenha-a, com o placar por cima:

**Problema:** o ecrã da partida tem de a fazer avançar, avisar os eventos e os sons do que mudou nela, e desenhá-la, sem o ciclo da janela saber como.

```python
    def update(self, frame_ns: int) -> FlowEvent | None:
        """The match's frame, then what changed in it goes out as game events (P7 p.3), and its
        states to the sounds. The screen says nothing to the flow: the end reaches it as an event,
        at the start of the next frame."""
        loop = self._loop()
        loop.advance(frame_ns)
        self._match_events.watch(loop.current)
        self._sounds.hear(loop.frame_states)
        return None

    def draw(self, surface: pygame.Surface) -> None:
        loop = self._loop()
        self._renderer.draw(surface, loop.previous, loop.current, loop.alpha)
        self._hud.draw(surface, loop.current)  # over the minigame: the score, and who won at the end
```

As três exigências: o `event.get()` não bloqueia; o `clock.tick(frame_cap)` controla o ritmo do desenho (120 FPS sem vsync; com vsync, o ritmo é o do ecrã, e o limite é só uma guarda, ADR 0059); o acumulador separa o tempo de jogo (ticks de 1/60 s, arredondados a 16 666 666 ns) do tempo real (frames do tamanho que tiverem). Nos menus e na pausa, o `update` do ecrã não avança a partida, e o tempo do jogo fica parado.

### Porquê assim, e o que ficou de fora

- **Passo fixo, e não variável.** Com passo variável, um PC lento dava passos maiores: o disco atravessava paredes mais vezes, a deteção contínua (P6 pp.17–18) trabalhava com intervalos diferentes, e o mesmo lance dava resultados diferentes conforme o PC. Com passo fixo, o resultado é o mesmo a 30 ou a 144 FPS. Em rede, só o anfitrião simula, mas o convidado também tem um passo fixo: os dois contam os ticks ao mesmo ritmo, e os comandos e os estados levam o número do tick ([`p08_rede.md`](p08_rede.md)).
- **Tempo em nanossegundos inteiros.** Somar 1/60 em `float` acumula erro de arredondamento; com inteiros, a soma é exata.
- **Limite de 0,25 s por frame.** A "espiral da morte" acontece quando um tick custa mais tempo real do que o tempo que simula: cada frame deixa mais tempo por simular do que o anterior, o loop corre cada vez mais ticks e o jogo congela. O limite corta essa dívida: nunca entram mais de 0,25 s por frame (15 ou 16 ticks, conforme o resto do acumulador), e um PC lento demais vê o jogo abrandar em vez de congelar. Com 140 µs por tick, menos de 1% do frame, estamos longe disso. Aqui, o limite serve sobretudo para uma janela parada (arrastada, num breakpoint, num engasgo do PC) não avançar segundos de jogo num só frame. O alt-tab já é tratado pela pausa.
- **Ficou de fora:** um tick por frame preso aos 60 FPS (`clock.tick(60)`, como no snake da aula 1). É o mais simples, mas o jogo abranda quando o PC não chega aos 60 (ADR 0009).

### Números

Um tick do hóquei, com o teclado e a IA, demora 139,6 a 143,2 µs: 0,84 a 0,86% dos 16,7 ms de um frame a 60 FPS (`python -m tools.measure_tick`, ver `tools/measure_tick.py`). Medido a 2026-12-03 no PC 1; é a tabela «O jogo hoje» do README.

Os outros dois minijogos medem-se com `python -m tools.measure_minigames`, em partidas inteiras IA contra IA, porque o custo da petanca muda com a fase da vez. Na mesma medição: um tick da Pinta custa 93,1 a 96,0 µs (0,56 a 0,58% do frame) e um da petanca 46,5 a 48,5 µs (0,28 a 0,29%); desenhar um frame, 143,9 a 159,1 µs e 77,2 a 82,3 µs (`tools/measure_minigames.py`).

### Perguntas que o júri pode fazer

1. **Porque passo fixo?** Para a física não depender dos FPS. Com passo variável, um PC lento simula outra coisa.
2. **O que é o acumulador?** O tempo real que ainda não foi simulado. Cada frame junta o seu tempo, e o loop tira fatias de 1/60 s enquanto houver; o resto fica para o frame seguinte.
3. **O que é a espiral da morte, e como a evitam?** Quando um tick custa mais tempo real do que os 16,7 ms que simula, cada frame fica com mais tempo por simular do que o anterior, e o loop nunca recupera. O limite de 0,25 s por frame corta a dívida: o jogo abranda em vez de congelar. Com 140 µs por tick, menos de 1% do frame, isso não nos acontece; um engasgo do PC dá só uma rajada de ticks, que o limite também encurta.
4. **E se não houver input?** O `pygame.event.get()` devolve uma lista vazia e o jogo continua.

## Update Method (pp.25–26)

### O conceito

O mundo tem uma coleção de objetos, e cada um tem um método `update` que simula um frame (aqui, um tick) do seu comportamento. O loop chama o `update` de todos sem saber o que cada um faz. É o que liga o Game Loop aos objetos do jogo.

### Onde está no nosso código

Em dois níveis:

- O `GameLoop` chama o `update` do minijogo, uma vez por tick, através do contrato `Simulation` (`party/core/loop.py`, ver [`codigo/party/core/loop.md`](codigo/party/core/loop.md)). Esse `update` é o da base `Minigame`, o mesmo nos três minijogos: corre as regras do minijogo, no `_play`, enquanto ninguém ganhou, e devolve o estado do tick (`party/core/minigame.py`, ver [`codigo/party/core/minigame.md`](codigo/party/core/minigame.md)).
- O `_play` do hóquei chama o `update` de cada taco (`party/minigames/hockey/simulation.py`, ver [`codigo/party/minigames/hockey/simulation.md`](codigo/party/minigames/hockey/simulation.md)).

**Problema:** o loop tem de avançar qualquer minijogo sem saber como ele guarda as coisas, e a partida não pode continuar a andar depois de alguém ganhar.

```python
    def update(self, tick: int, intents: Sequence[PlayerIntent], dt: float) -> S:
        """One tick: the minigame plays it, unless the match is already over, and the tick's
        state comes out with the events raised while it was played."""
        if len(intents) != PLAYERS:
            raise ValueError(f"a minigame takes {PLAYERS} intents, got {len(intents)}")
        self._events = self._no_events
        if self._outcome is Outcome.PLAYING:
            self._play(intents, dt)
        return self._snapshot(tick, self._events)
```

Um minijogo de dois recebe sempre duas intenções, e com outro número dá erro logo. Os eventos começam vazios em cada tick. As regras (`_play`) só correm enquanto a partida está a decorrer (`Outcome.PLAYING`), e o estado sai sempre, também depois do fim.

**Problema:** o loop só chama o `update` do minijogo, mas cada taco também tem de ter a sua vez de se atualizar em cada tick.

```python
        for paddle, intent in zip(self._paddles, intents):
            paddle.update(intent, dt)
```

O `Paddle.update` transforma a intenção do jogador em velocidade; a física move o corpo a seguir. O `_play` inteiro está mais abaixo, no Subclass Sandbox.

### Porquê assim, e a diferença para o slide

- O `update` do minijogo recebe o tick, as intenções e o dt, e devolve o `State`: os dados entram por argumento e saem pelo retorno, e o loop não precisa de saber como o minijogo guarda as coisas. É stamp coupling (P3 p.9): o minijogo recebe as intenções inteiras e usa só uma parte (o hóquei lê 2 dos 6 campos da `PlayerIntent`).
- O taco muda a velocidade, não a posição. Mover corpos é trabalho da física, que vai precisar da velocidade do taco para os choques.
- **O `pygame.sprite.Group.update` (P4 p.26) está no desenho**, nas faíscas do hóquei: cada faísca é um `SparkSprite` num `Group`, e o `HockeyRenderer` chama o `update` e o `draw` do grupo em cada frame. O `update` de cada faísca escolhe a imagem do momento e tira-a do grupo quando acaba ([`codigo/party/minigames/hockey/renderer.md`](codigo/party/minigames/hockey/renderer.md)). Os tacos e o disco não são sprites: são Python puro, sem pygame, para se testarem sem janela (regra do `CLAUDE.md`).
- Os componentes (P4 pp.32–33) ficaram para o jogador da Pinta (ADR 0021 e 0041; secção Component, abaixo). No hóquei, o segundo nível continua a ser o `update` de cada taco; na Pinta, o `update` do jogador chama o de cada componente.

### Perguntas que o júri pode fazer

1. **Onde está o Update Method?** O loop chama `Simulation.update` uma vez por tick. Esse `update` é da base `Minigame` e corre o `_play` do hóquei, que chama `Paddle.update` em cada taco.
2. **Porque é que o loop não chama os tacos diretamente?** Porque o loop serve os três minijogos e não sabe o que há dentro de cada um. Só sabe que o minijogo tem um `update`.

## Double Buffer (p.23)

### O conceito

Quando um sistema lê um estado enquanto outro o escreve, quem lê pode apanhá-lo a meio. O Double Buffer usa dois: escreve-se no de trás, lê-se o da frente, e no fim trocam-se. O caso clássico é o ecrã: desenha-se numa imagem escondida e mostra-se de uma vez.

### Onde está no nosso código

Em três sítios:

- **No ecrã:** o desenho é feito na superfície da janela, que não se vê até ao `pygame.display.flip()` (`party/app.py`). Sem isso, o monitor podia mostrar um frame a meio.
- **No estado:** o minijogo atualiza o seu mundo (o buffer de trás) e, no fim do tick, faz um `State` imutável (o da frente) que o desenho, a IA e a rede leem (`party/core/state.py`, ver [`codigo/party/core/state.md`](codigo/party/core/state.md)).
- **No loop:** o `GameLoop` guarda os dois últimos estados, `previous` e `current`. A simulação faz o próximo enquanto o desenho lê estes dois, e a troca é mudar duas referências (`party/core/loop.py`).

**Problema:** o desenho precisa de dois estados acabados para interpolar entre eles, e nunca de um a meio; o loop guarda os dois últimos e, a cada tick, troca-os mudando duas referências.

```python
        self._previous, self._current = self._current, state
```

O desenho usa os dois para interpolar: desenha `previous + (current − previous) × alpha`, em que `alpha` é a fração de tick que sobrou no acumulador (`party/minigames/hockey/renderer.py`, ver [`codigo/party/minigames/hockey/renderer.md`](codigo/party/minigames/hockey/renderer.md)).

### Porquê assim, e a diferença para o slide

- No slide, os dois buffers reutilizam-se e trocam. Aqui, cada tick faz um `State` novo, porque o estado também vai para a rede e para a IA, e um objeto imutável pode ser lido por todos sem cuidados. O custo está medido: 712 bytes temporários por tick, sem fuga (tabela abaixo).
- A interpolação deixa o movimento suave a qualquer ritmo de desenho, com a simulação a 60: a 240 FPS num ecrã de 240 Hz, cada frame mostra o disco num ponto novo. Sem ela, o disco parava em alguns frames e saltava noutros. O preço é ver o jogo até um tick atrás (cerca de 17 ms). A interpolação não resolve tudo: o ecrã também tem de receber os frames a ritmo certo. A 120 FPS sem vsync, num ecrã de 240 Hz, os frames chegavam com intervalos de 7,4 a 9,9 ms e ficavam no ecrã 2 ou 3 refreshes. Por isso o `flip` espera pelo fim do refresh (o **vsync**, que não vem nos slides): um frame por refresh, a ritmo certo ([ADR 0059](../decisoes/adr_0059_vsync.md), medido com o `measure_vsync`). Em rede, o PC que não é anfitrião interpola da mesma maneira os estados que recebe, 3 ticks atrás do mais recente, para um estado perdido não se notar (ADR 0027, [explicação](codigo/party/net/remote_state.md)).
- Num frame com vários ticks, o golo de um tick do meio não está no `current`. Por isso o loop entrega os estados de todos os ticks do frame (`frame_states`), e o som percorre-os todos.

### Números

| Medida | Valor |
|---|---|
| Memória temporária por tick (um `State` novo e o resto) | 712 bytes |
| Memória retida depois de 10 000 ticks | 15,2 KiB |
| Desenho de um frame, com interpolação, fora do ecrã | 72,7 a 87,7 µs |

O hóquei, medido a 2026-12-03 no PC 1 com `python -m tools.measure_tick` (tabela «O jogo hoje» do README).

### Perguntas que o júri pode fazer

1. **Onde está o Double Buffer?** No `display.flip` do ecrã, e no par `previous`/`current` de estados imutáveis do loop.
2. **Isto é mesmo Double Buffer, se fazem um estado novo por tick?** No ecrã é o padrão tal como no slide. Nos estados, é a intenção do padrão (ninguém lê um estado a meio), com uma cópia nova em vez de reutilizar o buffer. A cópia mede-se em 712 bytes por tick.
3. **Para que servem dois estados, se o desenho podia ler só o último?** Para interpolar entre eles e o movimento ser suave a qualquer frequência de ecrã.
4. **Como é que um golo não se perde quando correm dois ticks num frame?** O loop guarda os estados de todos os ticks do frame em `frame_states`.

## Observer (pp.12–14)

### O conceito

Quando uma coisa muda, vários interessados querem saber, e quem muda não os deve conhecer (definição, p.12: uma dependência de um para muitos, em que todos os dependentes são avisados quando um objeto muda). O exemplo do slide: a física vê uma personagem começar a cair; as conquistas, o áudio e as estatísticas querem saber. Se a física chamasse cada um, ficava presa a sistemas que nada têm a ver com física.

A P4 mostra duas formas. Na de classes (p.13), quem avisa (o *subject*) guarda uma lista de objetos `Observer` e chama o `on_notify` de cada um. Na funcional (p.14), um dicionário guarda, para cada tipo de evento, uma lista de funções, e avisar é chamar as funções desse tipo. Em Python uma função já é um objeto, por isso a segunda forma dispensa a classe `Observer`.

Um exemplo pequeno, fora do nosso código:

**Problema:** a física não pode chamar uma a uma as conquistas e o som quando algo cai, senão fica presa a sistemas que nada têm a ver com ela; com o Observer, só avisa uma lista de interessados.

```python
from collections.abc import Callable

Handler = Callable[[int], None]


class Subject:
    def __init__(self) -> None:
        self.handlers: dict[str, list[Handler]] = {"fall": []}

    def subscribe(self, event: str, handler: Handler) -> None:
        self.handlers[event].append(handler)

    def notify(self, event: str, entity: int) -> None:
        for handler in tuple(self.handlers[event]):
            handler(entity)


heard: list[str] = []
physics = Subject()
physics.subscribe("fall", lambda entity: heard.append(f"achievement {entity}"))
physics.subscribe("fall", lambda entity: heard.append(f"scream {entity}"))
physics.notify("fall", 7)
assert heard == ["achievement 7", "scream 7"]
```

### No nosso código

O `GameEvents`, em `party/core/events.py` ([explicação](codigo/party/core/events.md)), é a forma funcional da p.14: um dicionário com uma lista de handlers por tipo (`GOAL_SCORED`, `MATCH_OVER`), com `subscribe`, `unsubscribe` e `dispatch`. Quem publica é o `MatchEvents`, que vê o golo e o fim nos estados da partida.

**Problema:** um ouvinte inscrito duas vezes receberia o aviso duas vezes, e um engano destes é difícil de ver; por isso inscrever o mesmo handler outra vez dá erro logo.

```python
    def subscribe(self, event_type: int, handler: Handler) -> None:
        handlers = self._handlers_of(event_type)
        if handler in handlers:
            raise ValueError(f"{handler!r} already hears event type {event_type}")
        handlers.append(handler)
```

Os ouvintes: o `goal` do HUD, inscrito pelo ecrã da partida enquanto ela está no ecrã ([`match.md`](codigo/party/screens/match.md)), e o handler do fim, que a `build_flow` inscreve e que passa o fluxo ao ecrã de fim ([`app.md`](codigo/party/app.md)).

### Porquê assim

- **A forma funcional:** o HUD só precisa de um método, sem herdar de uma classe `Observer`. O handler do fim é uma função de três linhas dentro da `build_flow`.
- **Com uma diferença para o slide: a entrega é em fila.** No slide, o `notify` chama os observadores na hora. Aqui, o `publish` mete o evento na fila do pygame, e o `dispatch` só corre no início do frame seguinte (P7 pp.12–13). É o Observer junto com a Event Queue da secção seguinte: o registo por tipo vem do Observer, e o «mais tarde» vem da fila. Com a entrega na hora, o handler do fim mudava de ecrã a meio do `update` do ecrã que publicou.
- **Mais rigoroso do que o slide:** inscrever o mesmo handler duas vezes dá erro, e tirar um que não está inscrito também (o bug comum da P7 p.25).
- **Ficou de fora** a chamada direta: o ecrã da partida podia chamar o HUD quando visse um golo. Para um ouvinte chegava, mas o golo vai ter o som (M4), e o fim já tem o fluxo.

### O que dizer na defesa

- "O `GameEvents` é o Observer na forma funcional da p.14: uma lista de handlers por tipo de evento. Quem publica o golo não sabe que o HUD existe; o ecrã da partida inscreve o HUD quando entra e tira-o quando sai."
- "A diferença para o slide é que a entrega é em fila, a do pygame: o handler corre no início do frame seguinte, e não dentro de quem publicou. É o Observer com a Event Queue."

### Perguntas que o júri pode fazer

1. **Onde está o Observer?** No `GameEvents` (`core/events.py`). Os observadores são o `goal` do HUD e o handler do fim na `build_flow`.
2. **Qual é a diferença entre Observer e Event Queue, e qual usaram?** No Observer do slide, os observadores correm na hora, dentro do `notify`. Na Event Queue, o pedido espera numa fila. Usámos os dois: o registo por tipo é do Observer, a entrega é pela fila do pygame.
3. **Porque não a forma de classes da p.13?** Porque obrigava o HUD a herdar de uma classe `Observer` só para ter um método. Em Python um método já serve de função.

## Event Queue (pp.34–35)

### O conceito

Separar o momento em que uma mensagem ou um evento é enviado do momento em que é processado (p.34). Quem envia põe o pedido numa fila e volta logo; quem processa tira os pedidos da fila mais tarde, pela ordem em que entraram (FIFO: o primeiro a entrar é o primeiro a sair). O emissor e o recetor ficam separados no código e no tempo. A versão ingénua do slide (p.35) usa uma `queue.Queue` entre duas threads: uma fica parada no `get()` até a outra pôr uma mensagem com `put()`.

A própria fila de eventos do pygame é uma Event Queue: o SDL põe lá as teclas quando elas acontecem, e o jogo tira-as com `pygame.event.get()` quando chega a vez dele.

Um exemplo pequeno, fora do nosso código:

**Problema:** quem envia não pode esperar por quem processa, e quem processa tem de receber os pedidos pela ordem em que chegaram; a fila guarda-os entre os dois.

```python
from collections import deque

queue: deque[str] = deque()
queue.append("tecla A")  # quem envia não espera
queue.append("tecla B")
processed = [queue.popleft() for _ in range(len(queue))]  # mais tarde, por ordem
assert processed == ["tecla A", "tecla B"]
```

### Onde está no nosso código

Em três sítios, todos com a mesma ideia: quem envia põe e volta, e o loop tira mais tarde, por ordem.

**A fila do teclado** (`party/core/keyboard.py`, explicado em [`codigo/party/core/keyboard.md`](codigo/party/core/keyboard.md)). As teclas chegam ao ritmo dos frames, e os comandos aplicam-se ao ritmo dos ticks:

**Problema:** as teclas chegam ao ritmo dos frames e os comandos aplicam-se ao ritmo dos ticks, e sem uma fila no meio um toque mais curto do que um tick perdia-se.

```python
    def press(self, key: int) -> None:
        """A key went down. Keys this player does not use, and repeats of a held key, do nothing."""
        if key not in self._keys or key in self._held:
            return
        self._held.add(key)
        if key == self._bindings.undo:
            self._queue.append(Undo)
            return
        if key != self._bindings.charge:
            return
        self._queue.append(Release if self._charging else Charge)
        self._charging = self._tap_to_charge and not self._charging  # always False when the key is held

    def poll(self, tick: int, state: State[Any]) -> list[Command]:
        """The queued commands for `tick`, oldest first, then Move and Aim if the held keys changed
        them. The keyboard does not read the state. The list is reused on the next poll: copy it
        to keep it."""
        commands = self._commands
        commands.clear()
        for make in self._queue:
            commands.append(make(tick))
        self._queue.clear()
```

O `press` é quem envia: põe o pedido na fila e volta. O `Undo` da petanca também passa pela fila. A tecla da carga põe um `Charge`, e o `Release` vem quando ela se larga. No modo de dois toques (`--tap-to-charge`), o primeiro toque carrega e o segundo solta: o `_charging` lembra-se de que a carga começou. O `poll` é quem processa, uma vez por tick, por ordem. Os eixos não passam pela fila, porque são estado (que teclas estão premidas) e não acontecimentos.

**A ligação TCP do lobby** (`party/net/link.py`, explicado em [`codigo/party/net/link.md`](codigo/party/net/link.md)). É a forma da p.35, com duas threads. Uma **thread** é um segundo trabalhador dentro do mesmo programa, que corre ao mesmo tempo que o loop. A thread da ligação fica parada no `recv` até chegarem bytes, e mete cada mensagem inteira numa `queue.SimpleQueue`, uma fila feita para duas threads. O loop tira-as uma vez por frame, sem nunca esperar:

**Problema:** a thread da ligação e o loop trabalham em tempos diferentes, e se o outro lado mandasse mensagens sem parar a fila crescia sem limite; acima de um teto, a ligação acaba.

```python
            if self._inbox.qsize() + len(messages) > MAX_QUEUED:
                break  # more than the game ever sends between two frames: drop them and end
            for message in messages:
                self._inbox.put(message)
```

**Problema:** o loop não pode ficar parado à espera de mensagens, por isso tira da fila só o que lá está, sem esperar, uma vez por frame.

```python
    def poll(self) -> list[Message | LinkEvent]:
        """What the thread queued before this call, oldest first: the queue keeps the stream's
        order. The list is reused on the next poll."""
        items = self._items
        items.clear()
        for _ in range(self._inbox.qsize()):  # only this thread takes, so they are all still there
            items.append(self._inbox.get_nowait())
        return items
```

O `put` é quem envia, na thread da ligação, e só mete se a fila não passar de `MAX_QUEUED` (16); acima disso, a ligação acaba. O `poll` é quem processa, na thread do loop: conta o que está na fila e tira só isso, com `get_nowait`, que não espera. O lobby chama-o uma vez por frame e trata as mensagens pela ordem em que chegaram ([`lobby.md`](codigo/party/net/lobby.md)). Os eventos da ligação (ligou, foi recusada, fechou) vão na mesma fila, por isso nunca passam à frente das mensagens.

**A caixa de entrada dos comandos da rede** (`party/net/remote_commands.py`, explicado em [`codigo/party/net/remote_commands.md`](codigo/party/net/remote_commands.md)). O `receive` mete cada datagrama do convidado numa `SimpleQueue`, e o `poll` do `NetworkController` tira-os uma vez por tick. Quem chama o `receive` é a partida em rede, que lê a porta UDP uma vez por frame, na thread do loop, sem thread de rede (ADR 0031). A `SimpleQueue` ficou de quando se previa essa thread: continua a ser uma fila certa, e aqui serve só a ordem, não as duas threads.

### Porquê assim, e o que ficou de fora

- **Os frames e os ticks não coincidem.** A 120 FPS, metade dos frames não corre nenhum tick; num frame lento correm dois. Sem a fila, um toque no espaço premido e largado entre dois ticks perdia-se. Com ela, o `Charge` e o `Release` esperam pelo tick seguinte. Um toque no W, A, S ou D tão curto perde-se na mesma, porque os eixos não passam pela fila. Num taco, um tick de movimento são 6,7 unidades e não se nota; num lançamento, perder o toque era perder a jogada.
- **A fila guarda o tipo do comando, e não o comando.** Quando a tecla chega, ainda não se sabe o tick em que vai ser aplicada. O `poll` cria o comando já com o tick certo.
- **Numa pausa, a fila esvazia-se.** O `let_go` tira o que lá estava e põe só um `Neutral`, porque o `Neutral` desfazia o resto no mesmo tick.
- **Na rede, o loop nunca espera.** Na versão ingénua da p.35, quem processa fica parado no `get()` até chegar alguma coisa. O loop não pode parar: um frame tem 16,7 ms (P7 Expanded p.22). Por isso tira só o que lá está, com `get_nowait`, numa fase fixa do frame, como a P7 Expanded p.27 manda fazer com o resultado de um trabalhador. Quem fica parado à espera é a thread da ligação.
- **Sem lock.** A thread da ligação só mexe no socket e na fila, e a fila é feita para duas threads. O lobby e o resto do jogo vivem só na thread do loop, por isso não há nada a proteger. O socket é partilhado, e o modo dele também: com o `connect` a meio, um envio ficava à espera de poder escrever até ao fim do prazo do socket, 5 s. Por isso o lobby não manda nada antes de a thread avisar que ligou; depois disso, o envio volta logo, com prazo ou sem ele ([`link.md`](codigo/party/net/link.md)).
- **O trabalho de cada frame tem limite.** O `poll` conta a fila ao começar e tira só isso; o que chegar entretanto fica para o frame seguinte (P7 Expanded p.23). E a fila nunca passa de 16, mais o aviso do fim, porque a thread acaba a ligação antes disso (P8 Expanded p.28: «Bound receive and send queues»). Um PC com este jogo deixa no máximo 5 coisas entre dois frames.
- **`SimpleQueue` e não `Queue`.** A p.35 usa a classe `Queue`, criada sem tamanho máximo (`Queue()`). A classe aceita um (`maxsize`), mas com a fila cheia o `put` fica à espera de espaço, e a thread parava de ler. Aqui, uma fila cheia quer dizer que do outro lado não está este jogo, e a resposta é acabar a ligação, por isso a thread conta ela própria. O registo das tarefas acabadas da `Queue` (`task_done`, `join`) também não faz falta. A `SimpleQueue` é a mais simples das filas para threads da biblioteca padrão.
- **Ficou de fora:** um `deque` em vez da lista, no teclado. A fila do teclado esvazia-se toda de uma vez, e a lista chega. O `deque` serve quando se tira um elemento de cada vez do início.

### O que dizer na defesa

- "A Event Queue separa quem envia de quem processa, no código e no tempo (p.34). No teclado, as teclas esperam numa fila pelo tick seguinte, e assim um toque mais curto do que um tick não se perde."
- "Na rede é a forma da p.35, com duas threads: a thread da ligação fica parada no `recv` e mete cada mensagem numa `SimpleQueue`; o loop tira o que lá está uma vez por frame, sem esperar. É por isso que o lobby não precisa de lock."

### Perguntas que o júri pode fazer

1. **Onde está a Event Queue no vosso código?** Na fila do teclado: o `press` põe e o `poll` tira, por ordem, uma vez por tick. Na ligação TCP do lobby, entre a thread que lê o socket e o loop. Na caixa de entrada dos comandos da rede. E na fila de eventos do pygame, que o `run` esvazia em cada frame, e onde esperam também os nossos eventos de jogo, o golo e o fim, até ao frame seguinte ([Observer](#observer-pp1214)).
2. **Que problema resolve?** O input chega quando o jogador carrega, e o jogo aplica-o ao seu ritmo. Sem a fila, os toques no espaço mais curtos do que um tick perdiam-se.
3. **Porque é que o teclado não usa uma fila para threads, como a rede?** Porque no teclado só há uma thread: quem põe e quem tira são o mesmo ciclo do jogo. No lobby, quem põe é a thread da ligação, e aí a fila é uma `SimpleQueue`. Na partida em rede também há uma só thread (ADR 0031).
4. **E um toque rápido no W também espera na fila?** Não. Os eixos são estado e não passam pela fila, por isso um toque mais curto do que um tick não mexe o taco. É de propósito, e há um teste a fixá-lo (`test_a_movement_tap_between_two_ticks_moves_nothing`).

## Type Object (pp.30–31)

### O conceito

Num jogo há muitas coisas do mesmo "tipo" que só diferem em poucos dados: dois obstáculos iguais em sítios diferentes, dez inimigos da mesma raça. A maneira ingénua é uma subclasse por tipo (`class LPiece(Obstacle)`, `class Bar(Obstacle)`), o que obriga a escrever código para cada tipo novo.

O **Type Object** troca isso por dados (P4 p.30): uma **classe de tipo**, em que cada instância é um tipo lógico diferente, e uma **classe de objeto com tipo**, em que cada objeto guarda uma referência para o tipo que o descreve. O que é igual em todos os objetos de um tipo guarda-se uma vez, no tipo; o objeto só guarda o que é seu. Um tipo novo é uma instância nova, e pode vir de um ficheiro.

Um exemplo pequeno, fora do nosso código (testado):

**Problema:** dez monstros iguais não devem ter dez cópias dos mesmos dados nem uma classe por tipo; os dados comuns ficam num tipo partilhado, e cada monstro só guarda o que é seu.

```python
from dataclasses import dataclass

@dataclass(frozen=True)
class Breed:            # a classe de tipo
    name: str
    health: int

@dataclass
class Monster:          # o objeto com tipo
    breed: Breed
    x: float

troll = Breed("troll", 50)
pack = [Monster(troll, 1.0), Monster(troll, 5.0)]
assert pack[0].breed is pack[1].breed   # o mesmo tipo, partilhado
```

### Onde está no nosso código

- `party/minigames/hockey/obstacles.py`: o `ObstacleType` (a classe de tipo: contorno, forma, restituição, cor) e o `Obstacle` (o objeto com tipo: o tipo, a posição, o ângulo). Explicação linha a linha em [`codigo/party/minigames/hockey/obstacles.md`](codigo/party/minigames/hockey/obstacles.md).
- `party/minigames/hockey/obstacles.json`: os tipos (o L e a barra) e a pista (um L e duas barras rodadas), em dados.
- `party/minigames/hockey/simulation.py`: um corpo por obstáculo, com a forma e a restituição do tipo e a posição e o ângulo do obstáculo. Explicação em [`codigo/party/minigames/hockey/simulation.md`](codigo/party/minigames/hockey/simulation.md).

**Problema:** um obstáculo novo não deve obrigar a escrever código; os tipos leem-se de um ficheiro e cada obstáculo da arena aponta para o seu, com erro claro se o ficheiro disser um tipo que não existe.

```python
    kinds = {name: _kind(name, fields) for name, fields in field(data, "types").items()}
    obstacles: list[Obstacle] = []
    for placed in field(data, "arena"):
        name = field(placed, "type")
        if name not in kinds:
            raise ValueError(f"unknown obstacle type {name!r}")
        x, y, angle = (float(field(placed, key)) for key in ("x", "y", "angle"))
        obstacles.append(Obstacle(kinds[name], x, y, angle))
```

- Primeiro lêem-se os tipos, um objeto por tipo. Depois cada obstáculo da pista vai buscar o seu tipo ao dicionário: as duas barras ficam com o mesmo objeto `ObstacleType`.

### Porquê assim, e o que ficou de fora

- **Type Object, e não uma subclasse por obstáculo** (ADR 0017): um obstáculo novo é uma entrada no JSON, sem código.
- **A forma descobre-se do contorno**: convexo dá `Polygon`, côncavo dá `Compound` (P6 pp.10–12). Quem escreve o ficheiro não precisa de saber.
- **Validação ao carregar**: um erro no ficheiro dá `ValueError` com a mensagem certa, não um choque estranho a meio do jogo.
- **Os power-ups** também são Type Object (`PowerUpType`, em `powerups.json`), com uma diferença: o power-up no gelo aponta para o seu tipo por um número, e não pelo objeto, porque vai no estado pela rede, num byte (ADR 0018). O efeito de cada tipo é Bytecode (tópico seguinte).
- **Os sons já não são Type Object no jogo.** Eram (#41, ADR 0055): cada som era uma forma lida de um JSON, e um sintetizador fazia as amostras no arranque. Na Simplificação, o sintetizador saiu do jogo para o `tools/make_sounds.py`, que grava os WAV (#154, ADR 0062), e o jogo só os lê. O Type Object fica coberto pelos obstáculos e pelos power-ups.

### O que dizer na defesa

- "Os obstáculos do hóquei usam Type Object: o `ObstacleType` é a classe de tipo, com a forma, a restituição e a cor, e cada `Obstacle` aponta para o seu tipo e só guarda a posição e o ângulo (P4 p.30)."
- "Os tipos e a pista estão num JSON. Pôr um obstáculo novo é escrever dados, não código, e um erro no ficheiro é apanhado ao carregar."

### Perguntas que o júri pode fazer

1. **Qual é a diferença entre o Type Object e uma subclasse por tipo?** Com subclasses, cada tipo novo é código novo. Com o Type Object, cada tipo é uma instância, e pode vir de dados.
2. **O que guarda o tipo e o que guarda o objeto?** O tipo guarda o que todos partilham (forma, restituição, cor); o objeto guarda o que é só seu (posição, ângulo) e uma referência para o tipo.
3. **Como provam a partilha?** Um teste confirma com `assertIs` que as duas barras têm o mesmo objeto tipo.

## Bytecode (p.27)

### O conceito

O slide diz três coisas: "Data > Code", transformar comportamentos de código em dados, e criar uma máquina virtual (VM) que interpreta e executa esse bytecode (P4 p.27).

A ideia: em vez de escrever cada comportamento (o efeito de um feitiço, de um power-up) como código, escreve-se como uma lista de instruções simples, guardada em dados. Uma pequena máquina, escrita uma vez, lê as instruções e executa-as. Um comportamento novo é uma lista nova, sem tocar no código.

A maneira mais simples de fazer essa máquina é com uma **pilha**, como uma calculadora de bolso das antigas: cada instrução tira do topo os números de que precisa e põe lá o resultado. Fora dos slides: a VM de pilha vem do capítulo "Bytecode" do livro que a P4 segue (Nystrom, *Game Programming Patterns*).

Um exemplo pequeno, fora do nosso código (testado):

**Problema:** escrever cada efeito de um power-up como código obriga a mexer no programa a cada efeito novo; uma pequena máquina que lê instruções guardadas em dados faz todos os efeitos com o mesmo código.

```python
def run(code: list[object]) -> list[float]:
    stack: list[float] = []
    position = 0
    while position < len(code):
        op = code[position]
        position += 1
        if op == "PUSH":
            stack.append(float(code[position]))  # o número vem a seguir à instrução
            position += 1
        elif op == "MUL":
            right, left = stack.pop(), stack.pop()
            stack.append(left * right)
    return stack

print(run(["PUSH", 100, "PUSH", 1.5, "MUL"]))   # [150.0]
```

### Onde está no nosso código

- `party/minigames/hockey/bytecode.py`: as 8 instruções (`Op`), o montador (`assemble`), que traduz os nomes para números e verifica a pilha, e a VM (`run`). Explicação linha a linha em [`codigo/party/minigames/hockey/bytecode.md`](codigo/party/minigames/hockey/bytecode.md).
- `party/minigames/hockey/powerups.json`: o programa de cada power-up, em dados. Explicação em [`codigo/party/minigames/hockey/powerups.md`](codigo/party/minigames/hockey/powerups.md).
- `party/minigames/hockey/simulation.py`: o `_update_powerup` corre o programa quando o disco apanha o power-up, e o `_Effects` é a única porta da VM para o jogo. Explicação em [`codigo/party/minigames/hockey/simulation.md`](codigo/party/minigames/hockey/simulation.md).

O efeito do `boost`, no JSON:

**Problema:** o efeito do power-up tem de poder mudar sem tocar no código; aqui o efeito `boost` é só a lista de instruções que a máquina corre.

```json
"program": ["PUCK_VX", ["PUSH", 1.5], "MUL", "PUCK_VY", ["PUSH", 1.5], "MUL", "SET_PUCK_VELOCITY"]
```

- Lê a velocidade x do disco, multiplica por 1,5; o mesmo com a y; e escreve as duas de volta. A VM executa isto sem saber o que é um `boost`.

### Porquê assim, e o que ficou de fora

- **Bytecode, e não uma função Python por power-up** (ADR 0018): um power-up novo é uma entrada no JSON.
- **Verificação ao carregar:** o montador conta a pilha e recusa um programa que tiraria de uma pilha vazia ou deixaria valores. A VM nunca falha a meio do jogo por um programa mal escrito.
- **Uma porta estreita para o jogo:** o programa só lê e muda o que o `PowerUpTarget` deixa (a velocidade do disco e dos tacos). É a ideia das "operações dadas", a mesma do Subclass Sandbox (p.28, secção seguinte).
- **Só 8 instruções:** as que os quatro power-ups usam. Sem saltos nem condições: os efeitos não precisam, e cada instrução a mais era código sem uso.
- **Ficou de fora uma linguagem de texto** com o seu parser: dava trabalho sem acrescentar matéria. Os programas escrevem-se como listas JSON.

### Números

Os quatro programas têm entre 4 e 7 instruções e correm só quando o disco apanha um power-up, de 6 em 6 segundos no máximo; não pesam no tick. Com os power-ups, o tick do hóquei passou de ~111 para ~117 µs, sobretudo pelo calendário e pela distância testada em cada tick.

### O que dizer na defesa

- "Os efeitos dos power-ups são Bytecode (P4 p.27): programas em dados, numa lista JSON, corridos por uma VM de pilha com 8 instruções. Um power-up novo é dados, não código."
- "O montador conta a pilha ao carregar e recusa programas que iam partir; a VM só chega ao jogo pelas operações do `PowerUpTarget`."

### Perguntas que o júri pode fazer

1. **O que é o padrão Bytecode?** Pôr comportamento em dados e ter uma máquina virtual que o interpreta (P4 p.27).
2. **Porque uma VM de pilha?** Cada instrução tira o que precisa do topo e põe o resultado; não há variáveis nem registos. É a forma mais simples de VM.
3. **Como impedem um programa de partir o jogo?** O montador conta a pilha e recusa-o ao carregar; e o programa só pode usar as operações do `PowerUpTarget`.
4. **Qual é a diferença entre o Bytecode e o Type Object nos power-ups?** O Type Object diz que tipos há e o que cada um partilha (cor e programa); o Bytecode é a forma do programa e a máquina que o corre.

## Subclass Sandbox (pp.28–29)

### O conceito

Um jogo tem muitas coisas parecidas que usam os mesmos sistemas do motor: dezenas de superpoderes, por exemplo, cada um com física e som. Se cada poder falar diretamente com esses sistemas, há dezenas de classes presas ao motor inteiro, e mudar o sistema de som obriga a mexer em todas.

O **Subclass Sandbox** resolve isto com herança (P4 p.28). A classe base define um método abstrato, o **método sandbox**, e várias **operações dadas**, marcadas como *protected* para deixar claro que são para as subclasses. Cada subclasse escreve o método sandbox só com essas operações. É como uma caixa de areia: a subclasse brinca à vontade, mas só com os brinquedos que a base lá pôs. Só a base fala com os sistemas do motor.

No slide (p.29), a base é `Superpower`, o método sandbox é `activate()` e as operações são `move()` e `play_sound()`. Um exemplo pequeno no mesmo molde, fora do nosso código (testado):

**Problema:** se cada poder falasse diretamente com a física e o som, mudar um destes sistemas obrigava a mexer em todos os poderes; a base dá as operações, e cada poder só usa essas.

```python
from abc import ABC, abstractmethod


class Superpower(ABC):
    def __init__(self) -> None:
        self.height = 0
        self.sounds: list[str] = []

    @abstractmethod
    def activate(self) -> None:
        """O sandbox: cada poder escreve o seu."""

    def _move(self, dy: int) -> None:            # operação dada
        self.height += dy

    def _play_sound(self, name: str) -> None:    # operação dada
        self.sounds.append(name)                 # aqui estaria o sistema de som


class SkyLaunch(Superpower):
    def activate(self) -> None:
        self._play_sound("sprong")
        self._move(5)


power = SkyLaunch()
power.activate()
print(power.height, power.sounds)   # 5 ['sprong']
```

- O `SkyLaunch` não sabe como se move o herói nem como se toca um som: pede à base.
- O `Superpower` sozinho não se pode criar, porque o `activate` é abstrato: o Python dá `TypeError` ([bases: Herança e classes abstratas](bases.md#herança-e-classes-abstratas)).
- O `_` à frente das operações faz de *protected*: quer dizer "para as subclasses" ([bases: Classes e objetos](bases.md#classes-e-objetos)).

### Onde está no nosso código

- `party/core/minigame.py`: a base `Minigame`. O método sandbox é o `_play`, e as operações dadas são oito: `_add_body`, `_remove_body`, `_step_physics` e `_landings` para a física, `_emit` para os eventos do tick, `_award_point` e `_set_score` para o marcador, e `_end_match` para acabar a partida. Explicação linha a linha em [`codigo/party/core/minigame.md`](codigo/party/core/minigame.md).
- `party/minigames/hockey/simulation.py`: o `HockeySimulation`, a primeira subclasse. O seu `_play` são as regras de um tick de hóquei. Explicação em [`codigo/party/minigames/hockey/simulation.md`](codigo/party/minigames/hockey/simulation.md).

O sandbox do hóquei:

**Problema:** o hóquei tem de escrever as regras de um tick sem tocar no mundo da física, nos eventos nem no marcador, que são da base; só os usa pelas operações que ela dá.

```python
    def _play(self, intents: Sequence[PlayerIntent], dt: float) -> None:
        """One tick of hockey. While the puck is in play: the paddles follow their intents, the
        physics moves everything, the paddles go back inside their halves, a puck wholly in a goal
        scores, the power-up appears or is taken, and a puck that has stopped is served again.
        After a goal the world stands still for GOAL_PAUSE, with the puck in the goal and the
        intents ignored, and then the seat that conceded serves."""
        if self._serve_wait > 0:
            self._serve_wait -= 1
            if self._serve_wait == 0:
                self._serve(self._server)
            return
        for paddle, intent in zip(self._paddles, intents):
            paddle.update(intent, dt)
        self._emit(self._puck_hits(self._step_physics(dt)))
        for paddle in self._paddles:
            paddle.confine()
        if self._score_goal(dt):
            return
        self._emit(self._update_powerup(dt))
        self._serve_stopped_puck(dt)
```

- O hóquei não toca no mundo da física (o `PhysicsWorld`): pede um passo com `_step_physics` e recebe os choques desse passo.
- Também não escreve no estado: levanta os eventos com `_emit`, e a base junta-os aos do tick. O marcador muda pelo `_award_point`, que o `_score_goal` chama quando o disco entra numa baliza.
- O resto é só do hóquei: os tacos, o disco, os power-ups, a pausa depois do golo e o serviço. Os corpos são seus, e muda-lhes a velocidade e a posição pela API dos corpos (ADR 0008).
- A pausa e o serviço ficaram no hóquei e não na base, porque só ele os usa. Sobem para a base quando a petanca precisar de uma pausa entre rondas, que é o segundo uso (ADR 0022).

O `update` da base, que o loop chama, só corre o `_play` enquanto a partida não acabou (excerto no Update Method, acima). Acaba de duas maneiras. No hóquei, quando um lugar chega a `points_to_win` pontos: o `_award_point` muda o resultado e os pontos seguintes deixam de contar. Na Pinta, que acaba aos 60 s, quando o minijogo chama o `_end_match`: ganha o maior marcador, e com o marcador igual é empate (ADR 0037). Nos dois casos, a partir do tick seguinte o `_play` deixa de correr. O `update` e as operações são `@final`: um minijogo usa-os, mas o Pyright recusa que os redefina.

### Porquê assim, e o que ficou de fora

- **Só a base guarda o mundo da física, os eventos e o marcador.** Se a forma de tratar um deles mudar, muda um método da base, e não os três minijogos.
- **A regra do fim da partida está num só sítio:** é o `update` da base que decide se o `_play` corre. Com composição, cada minijogo teria de a verificar.
- **Herança numa só camada** (`Minigame` → minijogo), longe das cadeias de herança de que a P9 p.8 fala.
- **Uma operação só entra na base quando um minijogo a usa** (fora dos slides). O risco deste padrão é a base crescer, porque junta as operações de todas as subclasses. Hoje são oito. O `_award_point` entrou um PR antes do primeiro uso, porque é contrato; o primeiro uso são as balizas do hóquei (`_score_goal`). O `_set_score`, o `_end_match`, o `_remove_body` e o `_landings` entraram da mesma maneira, num PR de contrato antes da Pinta, que é o seu primeiro uso (ADR 0037 e 0038).
- **Diferença para o slide: a base não desenha nem toca sons.** O minijogo é uma simulação pura (ADR 0008). Em rede, o outro PC não corre a simulação, mas desenha e toca o mesmo. O desenho lê o estado, e o som vai reagir aos eventos (Observer, semana do M2).
- **O marcador e o resultado ficam na base e vão no estado** (`party/core/state.py`, ver [`codigo/party/core/state.md`](codigo/party/core/state.md)): os três minijogos têm marcador, e o outro PC fica a saber pelo estado que a partida acabou. A base acaba a partida por pontos, como o hóquei e a petanca, ou quando o minijogo apita o fim (`_end_match`), como a Pinta aos 60 s, por área. Quem conta o tempo é a Pinta: a base só sabe acabar a partida pelo marcador, e não ganha um relógio que só um minijogo usa (ADR 0037).
- **Ficaram de fora** (ADR 0021): a composição, com um objeto de partida dentro de cada minijogo e sem base, que deixava o Subclass Sandbox sem casa no projeto; e o taco e o disco já feitos de componentes, que mexia muito no hóquei a quatro dias do M1, para dois tipos de entidade. Os componentes ficam para o jogador da Pinta (P4 pp.32–33).
- **Sandbox ou Template Method?** (Gang of Four, fora dos slides) O `update` da base chama o `_play` da filha, e isso, sozinho, seria um Template Method: a base tem o algoritmo e a filha preenche um passo. O que faz disto um Sandbox é que, dentro do `_play`, o minijogo só chega aos sistemas pelas operações da base.

### Números

Medido com o `measure_tick` a 2026-11-11, antes e depois da base, no mesmo PC: o tick do hóquei ficou nos ~65 µs, e a memória temporária passou de 664 para 680 bytes por tick. O estado ganhou um campo, o resultado; o marcador já lá estava e só mudou de lugar. A tabela está em [`codigo/party/core/minigame.md`](codigo/party/core/minigame.md#números).

### O que dizer na defesa

- "A base dos minijogos é um Subclass Sandbox (P4 p.28): o `Minigame` dá as operações protegidas `_add_body`, `_remove_body`, `_step_physics`, `_landings`, `_emit`, `_award_point`, `_set_score` e `_end_match`, e cada minijogo escreve as suas regras no `_play`, o método sandbox, só com elas."
- "Só a base guarda o mundo da física, os eventos e o marcador. Se a forma de tratar um deles mudar, muda um método da base, e não cada minijogo."
- "A base também acaba a partida: quando alguém chega aos pontos para ganhar, como no hóquei, ou quando o minijogo apita o fim, como a Pinta aos 60 s, com vitória do maior marcador ou empate. Depois disso o `update` deixa de chamar o `_play`."

### Perguntas que o júri pode fazer

1. **O que é o Subclass Sandbox?** Uma classe base com um método abstrato, o sandbox, e operações protegidas; cada subclasse escreve o sandbox só com essas operações (P4 p.28).
2. **Qual é o método sandbox e quais são as operações?** O `_play`; e `_add_body`, `_remove_body`, `_step_physics`, `_landings`, `_emit`, `_award_point`, `_set_score` e `_end_match`.
3. **Qual é a diferença para o Template Method?** No Template Method, a base tem o algoritmo e a filha preenche passos. No Sandbox, é a filha que escreve o algoritmo, com as peças que a base lhe dá.
4. **A P9 aponta os problemas da herança. Porque é que usaram herança?** Porque é numa só camada, sem netos nem herança múltipla, e é a forma do padrão no slide. Os componentes ficaram para o jogador da Pinta (ADR 0021).
5. **A base não acaba enorme?** É o risco do padrão. Por isso só entra uma operação quando um minijogo a usa; hoje são oito, e quatro entraram com a Pinta.
6. **Porque é que a base não toca sons, como o `play_sound` do slide?** Porque o minijogo é uma simulação pura (ADR 0008). Em rede, o outro PC não corre a simulação, mas tem de tocar os mesmos sons; por isso o som vai sair dos eventos do estado.
7. **O que impede um minijogo de fugir ao sandbox, redefinindo o `update`?** O `@final`: o `update`, o `initial_state` e as oito operações estão marcados, e o Pyright recusa quem os redefina. O Python não o verifica a correr, por isso não custa nada.
8. **Como é que a mesma base acaba o hóquei por pontos e a Pinta por tempo?** O hóquei dá à base os pontos para ganhar, e o `_award_point` acaba a partida no ponto da vitória. A Pinta não dá (`None`): conta os seus ticks e chama o `_end_match` no último, e a base decide pelo marcador, com empate se for igual (ADR 0037).

## Component (pp.32–33)

### O conceito

- Uma entidade do jogo costuma tocar em várias áreas: anda (física), aponta, dispara, desenha-se. Se tudo isso estiver numa classe só, a classe cresce e as áreas ficam presas umas às outras.
- A P4 p.32 diz o objetivo do **Component**: deixar uma entidade estender-se por vários domínios sem prender os domínios uns aos outros. Um domínio é uma área do jogo, como a física ou o desenho.
- Uma imagem do dia a dia: um telemóvel não é uma peça só. Tem câmara, bateria e ecrã, cada uma feita por quem percebe dela. Trocar a câmara não mexe na bateria.
- A p.33 mostra o código: um `GameObject` tem um `_input`, um `_physics` e um `_graphics`, cada um com o seu `update`. O `update` do objeto só chama o de cada componente, por ordem.
- **Diferença para o ECS** (P9 pp.7–8, [`p09_engines.md`](p09_engines.md)): aqui cada componente é um objeto com dados e código, e a entidade continua a ser um objeto. No ECS, a entidade é só um número, os componentes são só dados, e o código está nos sistemas. A Pinta tem os dois: o jogador é feito de componentes, e as gotas são um ECS.

Um exemplo pequeno, com duas entidades feitas de peças diferentes:

**Problema:** com herança, cada combinação de capacidades (andar, andar e saltar) pedia uma classe nova; com componentes, a mesma classe leva as peças que se quiserem.

```python
class Walk:
    def update(self, entity: "Entity") -> None:
        entity.x += 1


class Jump:
    def update(self, entity: "Entity") -> None:
        entity.y += 5


class Entity:
    def __init__(self, *components: Walk | Jump) -> None:
        self.x, self.y = 0, 0
        self.components = components

    def update(self) -> None:
        for component in self.components:
            component.update(self)


walker = Entity(Walk())
jumper = Entity(Walk(), Jump())
walker.update()
jumper.update()
print((walker.x, walker.y), (jumper.x, jumper.y))  # (1, 0) (1, 5)
```

- As duas entidades são da mesma classe. O que as faz diferentes são as peças que levam.
- Com herança, seriam precisas classes `Walker` e `WalkerJumper`, e cada combinação nova era mais uma classe.
- O `*components` junta num tuplo todos os argumentos que vierem ([bases: Funções](bases.md#funções)).

### Onde está no nosso código

- **`party/minigames/paint/player.py`:** o jogador da Pinta, o `Painter`, é a entidade. Tem o corpo da física e três componentes, um por domínio. Explicação em [`codigo/party/minigames/paint/player.md`](codigo/party/minigames/paint/player.md).

**Problema:** mover, apontar e disparar misturados num só `update` prendiam-se uns aos outros; o jogador passa a ter uma peça para cada, e o `Painter` só as chama por ordem.

```python
class Painter:
    __slots__ = ("body", "movement", "aim", "launcher")

    def __init__(self, x: float, y: float, aim: float, width: float, height: float, usual: Shot) -> None:
        self.body: Body = Body(Circle(PLAYER_RADIUS), x, y, mass=PLAYER_MASS, restitution=PLAYER_RESTITUTION)
        self.movement: Movement = Movement(self.body, width, height)
        self.aim: Aim = Aim(aim)
        self.launcher: Launcher = Launcher(usual)

    def update(self, intent: PlayerIntent, dt: float) -> float | None:
        self.movement.update(intent, dt)
        self.aim.update(intent, dt)
        return self.launcher.update(intent, dt)
```

- **`Movement`**, o domínio da física: põe a velocidade do corpo a partir do stick e mantém o corpo dentro da arena. É o único que mexe no corpo.
- **`Aim`**, a pontaria: roda o ângulo.
- **`Launcher`**, o disparo: a carga, o intervalo entre disparos e o tipo de disparo que o jogador tem (o protótipo, que começa no `usual` que o `Painter` lhe passa e muda por algum tempo quando o jogador apanha outro). Diz com que carga se dispara; a bola é a simulação que a faz, porque vai para o mundo da física.
- Os três não se conhecem. O `Launcher` não sabe onde o jogador está, e o `Movement` não sabe que há disparos.
- O `update` do `Painter` é o da p.33: passa a intenção a cada componente, por ordem. A simulação chama-o uma vez por tick (Update Method, secção acima).
- **Os testes:** o `tests/test_paint_player.py` testa cada componente sozinho, sem a Pinta à volta. Os testes da simulação passaram sem mudar uma linha das regras: o jogador portou-se igual.

### Porquê assim, e o que ficou de fora

- **Antes (#24), o `Painter` fazia tudo num `update`.** Mover, apontar e carregar estavam misturados no mesmo método. Agora cada parte testa-se sozinha, e o disparo pode mudar (os tipos de disparo da #29) sem tocar no movimento.
- **Não há componente de desenho**, ao contrário do `_graphics` da p.33. A simulação nunca desenha: o desenho lê o estado (ADR 0008), e assim a simulação corre sem pygame e o outro PC desenha o mesmo estado.
- **Não há componente de input.** A intenção (`PlayerIntent`), que os comandos escrevem (Command, pp.3–7), já é o input. Venha do teclado, da IA ou da rede, os componentes recebem a mesma coisa.
- **O hóquei não mudou** (ADR 0021): os tacos só se movem, e um taco com um componente só não ganhava nada.

### Números

O tick da Pinta, IA contra IA, medido lado a lado antes e depois, em três corridas alternadas: 92–93 µs antes e 93–95 µs depois. Fica dentro do ruído: uma chamada a mais por componente não se nota.

### O que dizer na defesa

- "O jogador da Pinta é feito de componentes, da P4 pp.32–33: o `Movement`, para a física, o `Aim`, para a pontaria, e o `Launcher`, para o disparo. O `update` do jogador passa a intenção a cada um, como o `GameObject` do slide."
- "Não há componente de desenho, como no slide, porque a nossa simulação nunca desenha: o desenho lê o estado. E o input já chega como intenção, pelos comandos."

### Perguntas que o júri pode fazer

1. **Qual é a diferença entre isto e herança?** Com herança, um jogador que anda e dispara seria uma subclasse de um que anda. Aqui, o jogador tem as peças: cada uma faz uma coisa e muda-se sem tocar nas outras.
2. **Qual é a diferença para o ECS das gotas?** Aqui, cada componente tem código e a entidade é um objeto. No ECS, a entidade é só um número, os componentes são só arrays de dados, e o código está nos sistemas.
3. **Porque não há `Graphics`, como no slide?** Porque a simulação não desenha (ADR 0008): o renderer lê o estado. Assim a simulação corre sem janela, e o outro PC desenha o mesmo estado.
4. **Os componentes falam uns com os outros?** Não. O `Movement` só conhece o corpo, o `Aim` só o ângulo, e o `Launcher` só a carga, o intervalo e o protótipo que guarda. Quem junta tudo é o `Painter`, no `snapshot`.

## Flyweight (pp.8–11)

### O conceito

- A P4 p.8 cita o livro dos padrões: **usar a partilha para ter muitos objetos pequenos sem gastar demais**. O nome vem do boxe: peso-mosca, a categoria mais leve.
- **O problema** (p.9, «Tree to Forest»): numa floresta, cada árvore guarda a malha, a casca e as folhas, que são iguais em todas. Mil árvores são mil cópias dos mesmos dados pesados.
- **A solução** (p.10): separar o que é igual em todas (o **estado intrínseco**: a malha e as texturas, num `TreeModel`) do que muda de árvore para árvore (o **estado extrínseco**: a posição, a altura, a cor). Cada árvore guarda só o seu e uma referência ao modelo, que é um só.
- **No chão** (p.11, «Where to place the roots»): um mapa de terreno guarda, em cada casa, uma referência a um de três objetos `Terrain` (relva, colina, rio), com o custo de andar, se é água e a textura. Milhares de casas, três objetos.
- Uma imagem do dia a dia: numa sala de aula, cada aluno não tem o seu quadro. Há um quadro, e todos olham para ele.

Um exemplo pequeno, como o do slide:

**Problema:** milhares de casas de um mapa não precisam de um objeto cada; guardam só uma referência para um de poucos objetos de terreno, partilhados.

```python
class Terrain:
    def __init__(self, name: str, cost: int) -> None:
        self.name, self.cost = name, cost


GRASS = Terrain("grass", 1)
HILL = Terrain("hill", 3)

grid = [GRASS, GRASS, HILL, GRASS]  # four cells, two Terrain objects
print(sum(cell.cost for cell in grid))  # 6
print(grid[0] is grid[1])               # True: the same object
```

- A lista tem quatro casas, mas só dois objetos `Terrain`. As casas guardam referências.
- O `is` pergunta se é o mesmo objeto, e não só um objeto igual ([bases.md](bases.md)).

### Onde está no nosso código

- **`party/minigames/paint/state.py`:** o `Ink` é o estado intrínseco de uma tinta: o byte que a representa e o lugar a que conta (`owner`, ou `None` no chão limpo). Há três, na tabela `INKS`, pela ordem do byte. Explicação em [`codigo/party/minigames/paint/state.md`](codigo/party/minigames/paint/state.md).

**Problema:** o chão são 1200 casas, e cada uma só precisa de saber de que tinta é; o que as casas da mesma tinta têm em comum fica num objeto `Ink`, e cada casa guarda um byte que diz qual.

```python
@dataclass(frozen=True, slots=True)
class Ink:
    byte: int
    owner: int | None


INKS: tuple[Ink, ...] = (Ink(NO_PAINT, None), *(Ink(paint_of(seat), seat) for seat in range(PLAYERS)))  # by byte
```

- **A grelha guarda referências de 1 byte.** O chão continua a ser 1200 bytes, e cada byte é o índice do seu `Ink` na tabela. Em C seria um ponteiro de 8 bytes; um índice de 1 byte é uma referência mais pequena, e é o que vai pela rede.
- **A simulação conta pelo dono:** quando uma mancha tapa uma casa, o `_splat` pergunta à tinta de antes a quem contava (`INKS[before].owner`) e tira-lhe uma casa ([`simulation.md`](codigo/party/minigames/paint/simulation.md)).
- **`party/minigames/paint/renderer.py`:** cada tinta tem um ladrilho, uma imagem de 20 × 20 píxeis com a cor e uns salpicos mais escuros, desenhado por código uma vez (`ink_tile`). Todas as casas dessa tinta desenham-se com o mesmo ladrilho. É a textura partilhada da árvore da p.10 ([`renderer.md`](codigo/party/minigames/paint/renderer.md)).
- **A medição:** a ferramenta `tools/measure_floor.py` compara a memória e o tempo de desenho com e sem partilha (`tools/measure_floor.py`).

### Porquê assim, e o que ficou de fora

- **A grelha ficou em bytes, e não numa lista de 1200 referências** a objetos `Ink`, como o `self.map` do slide. Uma lista de referências ocupa 9,7 KiB; os bytes ocupam 1,3 KiB. E o chão já tem de ir em bytes para a rede (ADR 0038).
- **O intrínseco da simulação é pouco** (o dono). O que pesa é a imagem, por isso a partilha que mais poupa está no desenho, como na árvore do slide.
- **Ficou de lado guardar a cor no `Ink`:** a cor é do desenho, e a simulação não sabe de pygame (regra do `CLAUDE.md`). O desenho tem a sua tabela, pelo mesmo byte.

### Números

Medido com `python -m tools.measure_floor` a 2026-11-30, no PC do António, em duas corridas:

| A tinta das 1200 casas | Objetos Python | Píxeis |
|---|---|---|
| Um `Ink` e um ladrilho por casa | 314 KiB | 1875 KiB |
| Uma lista de referências a 3 `Ink` | 9,7 KiB | 4,7 KiB |
| Bytes, índices para 3 `Ink` (o jogo) | 1,3 KiB | 4,7 KiB |

| Desenhar o chão inteiro uma vez | Tempo |
|---|---|
| Só a cor, sem salpicos (como na #24) | 2,4–2,6 ms |
| Os salpicos desenhados em cada casa, sem partilha | 5,3–5,5 ms |
| O ladrilho partilhado (o jogo) | 2,2 ms |

- Sem partilha, cada casa teria o seu ladrilho: 1875 KiB de píxeis contra 4,7 KiB. Com 3 ladrilhos, o chão com salpicos desenha-se mais depressa do que a cor sozinha.
- No jogo, o desenho só repinta as casas que mudaram. O frame da Pinta ficou igual, medido lado a lado (106–108 µs antes, 106–110 µs depois).

### O que dizer na defesa

- "O chão da Pinta é um Flyweight, da P4 pp.8–11, como o terreno da p.11: cada casa guarda só um byte, que é a referência a um de três objetos `Ink`, com o que todas as casas dessa tinta têm em comum."
- "No desenho, cada tinta tem um ladrilho feito uma vez, partilhado por todas as casas, como a textura da árvore. Sem partilha, os píxeis seriam 1875 KiB; com partilha, 4,7 KiB."

### Perguntas que o júri pode fazer

1. **Qual é o estado intrínseco e o extrínseco?** O intrínseco é o que todas as casas de uma tinta têm igual: o dono, na simulação, e o ladrilho, no desenho. O extrínseco é a posição de cada casa, que vem do lugar dela na grelha.
2. **Porque é que a grelha guarda bytes e não referências a objetos, como o slide?** Um byte é uma referência: o índice na tabela. Ocupa 1 byte por casa, contra os 8 de uma referência numa lista, e é o formato que vai pela rede.
3. **O que se poupa?** Contra a alternativa de um objeto e um ladrilho por casa, que o `measure_floor` mede ao lado: na memória, 4,7 KiB de píxeis em vez de 1875 KiB, e 1,3 KiB de objetos em vez de 314 KiB. No tempo, desenhar o chão inteiro com salpicos leva 2,2 ms em vez de 5,3 ms.
4. **Os objetos `Ink` podem mudar?** Não: são `frozen`. Um Flyweight tem de ser imutável, porque é partilhado; mudar um mudava todas as casas que apontam para ele.

## Prototype (pp.15–17)

### O conceito

- A P4 p.15 cita o livro dos padrões: **dizer que tipos de objetos se criam com uma instância que serve de modelo, e criar objetos novos copiando esse modelo**. O modelo chama-se **protótipo**.
- **A versão ingénua** (p.16): para cada tipo de monstro, uma classe (`Ghost`, `Sorceror`) e uma classe que o cria (`Ghost_Spawner`, `Sorceror_Spawner`). Cada tipo novo são duas classes novas.
- **Com o Prototype** (p.17): cada monstro sabe copiar-se (`clone`). Há um só `Spawner`, que recebe um protótipo e devolve `prototype.clone()`. Um tipo novo é só outro objeto-modelo, com outros valores.
- Uma imagem do dia a dia: um carimbo. Fazes o desenho uma vez, e cada carimbadela é uma cópia. Para outro desenho, trocas de carimbo, e não de máquina.

Um exemplo pequeno:

**Problema:** criar cada tipo de monstro com uma classe e um criador próprios dá duas classes por tipo; com o protótipo, um monstro modelo é copiado, e outro tipo é só outro modelo.

```python
import copy


class Ghost:
    def __init__(self, health: int, speed: float) -> None:
        self.health, self.speed = health, speed

    def clone(self) -> "Ghost":
        return copy.copy(self)


fast_ghost = Ghost(health=10, speed=3.0)  # the prototype
spawned = [fast_ghost.clone() for _ in range(3)]
spawned[0].health -= 4
print([ghost.health for ghost in spawned], fast_ghost.health)  # [6, 10, 10] 10
```

- Os três fantasmas nascem iguais ao protótipo, e cada um é um objeto seu: tirar vida a um não mexe nos outros nem no modelo.
- `copy.copy` faz uma cópia rasa (*shallow*): um objeto novo com os mesmos valores, e os objetos lá dentro partilhados, não copiados.

### Onde está no nosso código

- **`party/minigames/paint/shots.py`:** o `Shot` é o protótipo de um tipo de disparo: normal, rápido e largo. Faz-se uma vez, a partir do `shots.json`, já com tudo calculado (o tempo de voo, as direções das gotas). Explicação em [`codigo/party/minigames/paint/shots.md`](codigo/party/minigames/paint/shots.md).

**Problema:** cada bola precisa dos valores do tipo de disparo e do lugar de quem a atirou, sem recalcular o que é do tipo; o clone copia o protótipo e só muda o lugar.

```python
    def clone(self, seat: int) -> "Shot":
        shot = copy.copy(self)
        shot.seat = seat
        return shot
```

- **O clone** é a cópia do protótipo para uma bola de um jogador: os mesmos valores, mais o lugar de quem a atirou. Não volta a calcular nada; as direções das gotas são o mesmo tuplo.
- **`party/minigames/paint/player.py`:** o `Launcher`, o componente do disparo do jogador (secção Component, acima), faz de `Spawner` da p.17. Guarda o protótipo que o jogador tem, e cada disparo é um clone dele (`shoot`). Explicação em [`codigo/party/minigames/paint/player.md`](codigo/party/minigames/paint/player.md).

**Problema:** a simulação não deve perguntar que tipo de disparo o jogador tem; pede um disparo ao `Launcher`, que devolve um clone do protótipo que guarda.

```python
    def shoot(self, seat: int) -> Shot:
        return self.prototype.clone(seat)
```

- **Como se troca de protótipo:** no chão aparecem apanhas. O jogador que passa por cima fica com esse tipo durante uns segundos (`load`), e depois volta ao normal. A simulação nunca pergunta que tipo é: pede um disparo ao `Launcher`, e o clone traz o raio da bola, a velocidade para cima, o raio da mancha e as gotas ([`simulation.md`](codigo/party/minigames/paint/simulation.md)).
- **Os tipos são dados:** os três estão no `shots.json`. Um tipo novo é mais uma entrada no ficheiro, sem código novo (como o Type Object do hóquei, secção acima).

### Porquê assim, e o que ficou de fora

- **Ficou de lado a versão ingénua da p.16**, que tem uma classe de spawner por monstro (`GhostSpawner`, `SorcerorSpawner`). Aqui seria uma classe por tipo de disparo, e os três só diferem nos números.
- **Ficou de lado uma tecla para trocar de tipo.** Era um comando novo, e o contrato dos comandos (`core/commands.py`) só muda num PR à parte, lido pelos dois. As apanhas no chão não precisam de input novo, e dão jogo.
- **Porquê clonar, se um `Shot` frozen podia ser partilhado?** Porque cada bola leva coisas suas: o lugar de quem a atirou. O clone junta o que é do tipo, partilhado, e o que é da bola.
- **A IA não vai buscar as apanhas:** procurar o caminho até elas é a #31 (A*). Usa o tipo que tiver.

### Números

- O estado passou de 1460 para 1463 bytes, abaixo dos 1472 de um datagrama. Entraram o tipo de cada jogador e de cada bola e a apanha (5 bytes); para caberem, as gotas no ar baixaram de 18 para 16.
- O tick da Pinta, IA contra IA, lado a lado com a versão anterior em três corridas: 95–98 µs antes e 97–104 µs depois. O desenho ficou igual.

### O que dizer na defesa

- "Os tipos de disparo da Pinta são protótipos, da P4 pp.15–17: o normal, o rápido e o largo são três objetos `Shot`, lidos do JSON. Cada bola leva um clone do protótipo que o jogador tem, com o lugar de quem a atirou."
- "O componente de disparo do jogador faz o papel do `Spawner` da p.17. No slide há um só `Spawner`, que recebe o protótipo em cada chamada; o nosso `Launcher` guarda o protótipo do jogador e devolve um clone em cada disparo. Para mudar de tipo, apanha-se uma marca no chão, e o `Launcher` passa a guardar outro protótipo."

### Perguntas que o júri pode fazer

1. **Qual é a diferença entre o Prototype e o Type Object?** No Type Object, os objetos apontam para o seu tipo, partilhado. No Prototype, cada objeto novo é uma cópia do modelo, e pode ter valores seus: a bola leva uma cópia do tipo com o lugar de quem a atirou.
2. **O que ganharam com o clone?** O tempo de voo e as direções das gotas calculam-se uma vez, ao ler o ficheiro. Cada disparo só copia. E um tipo novo é uma entrada no JSON, não duas classes.
3. **A cópia é rasa. Isso não é perigoso?** Seria, se alguém mudasse o que é partilhado. As direções são um tuplo, que não se pode mudar, e o clone só muda o lugar, que é dele. Um teste confirma que mudar um clone não mexe no protótipo.
4. **Como sabem que um disparo largo pinta mais?** Um teste apanha o largo no chão, dispara, e compara as casas pintadas com as de um disparo normal.

## State (pp.20–22)

### O conceito

- **A definição** (P4 p.20): um objeto muda de comportamento quando o seu estado interno muda, e parece mudar de classe.
- **O diagrama** (p.21): uma heroína que, de pé, salta com o B e se agacha com a seta para baixo, e que no ar mergulha. Cada estado só aceita certas entradas.
- **Um estado de cada vez** (p.22): um só campo com o estado atual e um `if/elif` por estado. Com uma flag por situação, nada impede duas de estarem ligadas ao mesmo tempo, parado e a andar (P5 p.5).
- **O padrão em si:** cada estado é um objeto com os mesmos métodos, e quem guarda o estado entrega-lhe o trabalho. A mesma chamada faz coisas diferentes consoante o estado, sem nenhum `if` sobre qual é (P5 p.21). A P5 mostra-o em código (pp.20–24), com uma classe base de métodos vazios. O exemplo pequeno está em [`p05_fsm.md`](p05_fsm.md), no fluxo do jogo.

### Onde está no nosso código

- `party/screens/`: a base `Screen`, com os métodos vazios, no `screen.py`, e um objeto por ecrã do fluxo, nos outros ficheiros da pasta. Explicação em [`codigo/party/screens/screen.md`](codigo/party/screens/screen.md).
- `party/app.py`: o `handle_event` entrega cada tecla ao ecrã aberto, sem perguntar qual é ([`codigo/party/app.md`](codigo/party/app.md)):

**Problema:** a janela recebe uma tecla sem saber que ecrã está aberto, e o Esc faz coisas diferentes em cada um; entrega-a ao ecrã aberto, que decide.

```python
    elif event.type == pygame.KEYDOWN:
        meaning = flow.screen.key_down(event.key)
        if meaning is not None:
            flow.fire(meaning)
```

A mesma tecla, o Esc, em cada ecrã:

| Ecrã | O Esc |
|---|---|
| Escolher minijogo, Escolher modo | volta um ecrã |
| Criar sala, Procurar sala | volta à escolha do modo e fecha o socket |
| Menu principal | leva a escolha para Sair, sem sair |
| Jogo | abre a pausa |
| Pausa | volta ao jogo |
| Fim | vai ao menu principal, depois de meio segundo |

### Porquê assim, e o que ficou de fora

- **Ficou de fora o `if/elif` da p.22.** Com 14 ecrãs e seis métodos (premir e largar teclas, tempo, desenho, entrar e sair), cada método teria 14 ramos, e um ecrã novo obrigava a mexer em todos. Com objetos, o código de cada ecrã está num sítio, e um ecrã novo é uma classe nova: os dois ecrãs das salas da #18 entraram sem mexer nos outros.
- **Ficou de fora cada estado devolver o seguinte**, como no livro que a P4 segue (Nystrom, *Game Programming Patterns*, P4 p.2). Os nossos objetos dizem só o que aconteceu (um `FlowEvent`), e a tabela do DFA decide para onde se vai, num só sítio (P5 p.16; ver [`p05_fsm.md`](p05_fsm.md)).
- Os menus que só diferem nas opções são objetos da mesma classe, `MenuScreen`. Só os ecrãs com comportamento próprio são subclasses.

### O que dizer na defesa

- "Cada ecrã é um objeto com os mesmos métodos. A janela chama `flow.screen.key_down(tecla)` sem saber que ecrã está aberto: o Esc recua num menu, abre a pausa no jogo e leva a escolha para Sair no menu principal."
- "Os objetos dizem o que aconteceu, e a tabela do DFA diz para onde se vai."

### Perguntas que o júri pode fazer

1. **Onde está o State?** Nos ecrãs: um objeto por estado do fluxo, todos com os mesmos métodos, e a janela fala sempre com o que está aberto.
2. **Qual é a diferença para o `if/elif` da p.22?** Com o `if/elif`, cada método tinha um ramo por ecrã. Com objetos, cada ecrã tem o seu código num sítio.
3. **Os vossos estados devolvem o estado seguinte?** Não: devolvem o que aconteceu, e a tabela do DFA decide. É a forma da P5 pp.20–24.
4. **O objeto "parece mudar de classe" (p.20). Onde se vê isso?** No `flow.screen`: a janela chama-o sempre da mesma maneira, e o que ele faz muda quando o fluxo muda de ecrã, como se fosse outro objeto.

## Service Locator (pp.36–37)

### O conceito

- **O problema:** há coisas de que meio jogo precisa e que duram o jogo todo, como o som. Quem toca um som está em todo o lado (a IA, os menus, os eventos) e não deve saber que classe faz o som.
- **A definição** (P4 p.36): "provide a global point of access to a service without coupling users to the concrete class that implements it". Um ponto de acesso global a um serviço, sem prender quem o usa à classe que o faz.
- **As três peças** (p.36): a **interface** do serviço, uma lista de operações sem código; um ou mais **providers**, classes que cumprem a interface; e o **locator**, que encontra o provider certo e esconde a classe dele e a maneira como foi escolhido. É como uma tomada: o aparelho só conhece a forma da ficha, e quem decide a central que dá a eletricidade é outro.
- **O código do slide** (p.37). Testado:

**Problema:** quem usa um serviço pode estar em qualquer sítio do código e não deve saber que classe o faz; um ponto de acesso entrega o serviço sem prender quem o usa à classe concreta.

```python
class Monster:
    def roar(self) -> None:
        print("AARRRRR")


class ServiceLocator:
    def set_monsters(self, monster_service: Monster) -> None:
        self.monsters = monster_service

    def get_monsters(self) -> Monster:
        return self.monsters


services = ServiceLocator()
services.set_monsters(Monster())

monster = services.get_monsters()   # noutra classe, longe de quem o criou
monster.roar()                       # AARRRRR
```

- **O serviço nulo** (fora dos slides): no livro que a P4 segue (Nystrom, capítulo «Service Locator», https://gameprogrammingpatterns.com/service-locator.html), o locator começa com um provider que não faz nada, o *null service*. Assim, pedir o serviço nunca dá `None`, e ninguém tem de verificar antes de o usar. No slide, pedir os monstros antes do `set_monsters` rebenta, porque o atributo ainda não existe.

### Onde está no nosso código

- `party/core/services.py`: a interface `Audio`, com um `play`; o serviço nulo, `NullAudio`; a interface `Images` e o serviço nulo `NullImages` (ADR 0060); o `ServiceLocator`, com `provide_audio`, `get_audio`, `provide_images` e `get_images`; e o locator do jogo, `services`. Explicação em [`codigo/party/core/services.md`](codigo/party/core/services.md).

**Problema:** os serviços de que o jogo todo precisa, como o som e as imagens, têm de estar à mão de qualquer sítio sem que quem os usa saiba que classe os faz, e sem falhar se ninguém os der.

```python
class ServiceLocator:
    """Service Locator (P4 pp.36-37): a global point of access to the services, which hides the
    class of each provider and how it was chosen. It is no Singleton (P4 pp.18-19): the class does
    not forbid a second locator, and what it hands out is an interface, whose provider can be
    swapped while the game runs. The game's locator is still global state, with the cost P9 p.5
    puts on Singletons (a hidden dependency, tests that must put it back), so it holds only the
    audio and the images, which the menus and the renderers draw from (ADR 0060). It
    starts with the null services, so code that provides nothing, as the tests, runs silent and
    draws with no pictures."""

    __slots__ = ("_audio", "_images")

    def __init__(self) -> None:
        self._audio: Audio = NullAudio()
        self._images: Images = NullImages()

    def provide_audio(self, audio: Audio | None) -> None:
        """Make `audio` the provider; None puts the null service back."""
        self._audio = NullAudio() if audio is None else audio

    def get_audio(self) -> Audio:
        """The provider of the audio, never None."""
        return self._audio

    def provide_images(self, images: Images | None) -> None:
        """Make `images` the provider; None puts the null service back."""
        self._images = NullImages() if images is None else images

    def get_images(self) -> Images:
        """The provider of the images, never None."""
        return self._images


services: ServiceLocator = ServiceLocator()  # the game's: whoever plays a sound asks this one
```

- `party/app.py`: os primeiros pedidos. O golo e o fim pedem o seu som ao locator, quando são entregues ([`codigo/party/app.md`](codigo/party/app.md), `play_goal` e `subscribe_sounds`):

**Problema:** quando há um golo alguém tem de tocar o som, mas o handler não pode saber que classe o faz, porque o fornecedor do som pode ser trocado a meio do jogo.

```python
def play_goal(_event: pygame.event.Event) -> None:
    """Handler of GOAL_SCORED (Observer, P4 p.14): asks the Service Locator for the audio as it
    plays (P4 pp.36-37), so it never knows which provider makes the sound, and a provider swapped
    mid-game is heard from the next sound on (ADR 0034)."""
    services.get_audio().play(Sound.GOAL)
```

- `party/core/mixer_audio.py`: o provider verdadeiro, `MixerAudio`, com o mixer do pygame (#41). Lê os WAV no arranque, e o `play` só começa um (#154). A interface toca num canal só dela. Explicação em [`codigo/party/core/mixer_audio.md`](codigo/party/core/mixer_audio.md).
- `party/app.py`: o `run` dá o provider ao locator logo ao arrancar, com o `start_audio`, e repõe o nulo ao sair. Num PC sem mixer, ou com um WAV em falta ou estragado, o `start_audio` devolve `None`, e o locator fica no nulo: o jogo corre mudo em vez de parar (ADR 0055).

**Problema:** num PC sem mixer, ou sem os ficheiros dos sons, o arranque do som falha, e o jogo não deve parar por isso; o `start_audio` devolve `None`, o locator fica no serviço nulo e o jogo corre mudo.

```python
def start_audio(directory: Path = SOUNDS_DIR) -> Audio | None:
    """The real audio service, after pygame.init; None, which leaves the null service, when this PC
    has no mixer to give or a sound file is missing or broken: the game then runs silent instead
    of stopping (ADR 0055). A file that failed gets a warning in the terminal, with how to make the
    sounds again; a PC with no mixer, none."""
    if pygame.mixer.get_init() is None:
        return None
    try:
        return MixerAudio(directory)
    except (FileNotFoundError, pygame.error) as error:
        print(f"{SOUNDS_NOT_LOADED} ({error})", file=sys.stderr)
        return None
```

- Sem mixer não há aviso: é um PC sem placa de som, e o jogo foi feito para correr assim. Um ficheiro em falta já é um erro de instalação, e o terminal diz como refazer os sons.

- `party/screens/screen.py`: os menus pedem os seus sons pelo mesmo caminho, com o `interface_sound`, que é só `services.get_audio().play(sound)`. Os ecrãs não sabem se toca o `MixerAudio`, o nulo ou o que anota ([`codigo/party/screens/screen.md`](codigo/party/screens/screen.md)).
- **Os handlers não mudaram** quando o provider verdadeiro entrou. O golo pedia o seu som desde a #16; só passou a ouvir-se.
- **Nos testes:** um provider que anota os sons (`RecordingAudio`) prova que o golo pede o som do golo; à saída, cada teste repõe o nulo, e um teste confirma que a suite corre com ele (`tests/test_services.py`).

### Porquê assim, e o que ficou de fora

- **Ficou de fora entregar o áudio pelo construtor**, como a sala de rede. O som é pedido da transição da FSM da IA, dos sons do hóquei (#42) e dos menus (#41), que estão longe da `app.py`. Pelo construtor, o áudio tinha de passar por objetos que não o usam, só para chegar lá. A sala, o `RoomSession`, vive o jogo todo (`party/net/session.py`), mas só sete dos 14 ecrãs a usam, os da sala e os da partida em rede; por isso chega pelo construtor só a esses (ADR 0028).
- **Ficou de fora a rede no locator**, que a issue #16 também pedia: a rede das salas não vive o jogo todo (ADR 0028). Como o locator é estado global, fica só com o áudio e as imagens (ADR 0060).
- **O locator começa no nulo.** Por isso, os testes não fazem nada para correrem sem placa de som, e um PC sem som recua para o nulo (o `start_audio`). O custo: se o arranque se esquecer de dar o provider verdadeiro, o jogo fica mudo sem aviso (Nystrom aponta-o no mesmo capítulo). Por isso, um teste corre o `run` até à janela e vê que o locator já tem o `MixerAudio`, e que o nulo volta no fim; outros quatro provam que o `start_audio` dá o `MixerAudio` com mixer, e nada sem mixer ou com um WAV em falta ou estragado (`tests/test_app.py`).
- **Ficou de fora o middleware da P9 p.6**, a outra alternativa ao Singleton nos slides: os atores inscrevem-se num middleware e leem dele o que é partilhado, sem nada global. Para o som, era um segundo mecanismo de inscrição ao lado do `GameEvents`, e os atores teriam de guardar o que subscrevem. O locator faz o mesmo com uma linha, pelo preço de um ponto global (P9 ainda não dada; sai explicada no `p09_engines.md`).
- **O provider pede-se a cada som**, e não uma vez. Uma troca a meio do jogo, como uma opção para desligar o som, ouve-se logo no som seguinte.
- **A forma é a do slide**: uma classe `ServiceLocator` e um objeto `services` ao nível do módulo, com `provide_audio` e `get_audio` no lugar do `set_monsters` e do `get_monsters`.

### O que dizer na defesa

- "O áudio é um Service Locator, como na P4 p.36: quem toca um som pede-o ao `services` e só conhece a interface `Audio`. O arranque escolhe o provider; os testes dão um que anota."
- "O locator começa com o `NullAudio`, um serviço que não faz nada. Nunca devolve `None`, e os testes correm em silêncio sem fazer nada para isso."
- "Só o áudio e as imagens estão no locator, porque são estado global. A sala de rede chega pelo construtor."

### Perguntas que o júri pode fazer

1. **Onde está o Service Locator?** No `party/core/services.py`. O golo e o fim, na `app.py`, e os menus, no `screens/screen.py`, pedem lá o som com `services.get_audio().play(...)`. O provider verdadeiro é o `MixerAudio`, em `party/core/mixer_audio.py`.
2. **Que diferença há para uma variável global com o objeto do som?** A variável global prende quem toca à classe concreta. O locator entrega uma interface, e o provider troca-se (nulo, verdadeiro, um que anota) sem mexer em quem toca.
3. **Porque não está a rede no locator, como dizia o plano?** Porque nada da rede é de todos os ecrãs. Os sockets das salas abrem e fecham com o seu ecrã, e a `app.py` dá a cada ecrã a função que os abre (ADR 0028). A sala, o `RoomSession`, vive o jogo todo, mas só sete dos 14 ecrãs a usam, os da sala e os da partida em rede, e a `app.py` entrega-a pelo construtor só a esses. O locator é global, e por isso fica só com o que é mesmo de todos.
4. **O que acontece se ninguém der o provider?** O locator devolve o `NullAudio`, e os sons não tocam. É o que acontece nos testes e num PC sem placa de som. É também o custo do nulo: um esquecimento no arranque não dá erro, só silêncio. Por isso, um teste corre o `run` até à janela e prova que o locator já tem o `MixerAudio`.

## Singleton (pp.18–19)

### O conceito

- **A definição** (P4 p.18): garantir que uma classe tem uma só instância e dar um ponto de acesso global a ela. São duas coisas juntas: «só pode haver um» e «qualquer código chega lá».
- **O código do slide** (p.19): a classe guarda a instância num atributo da classe, o `getInstance` cria-a na primeira chamada e devolve sempre a mesma, e o construtor rebenta se já houver uma. Testado:

**Problema:** o Singleton quer garantir que só existe um objeto da classe e que qualquer código lá chega: guarda a instância na classe e rebenta se alguém criar uma segunda.

```python
class Singleton:
    __instance = None

    @staticmethod
    def getInstance() -> "Singleton":
        if Singleton.__instance is None:
            Singleton()
        return Singleton.__instance

    def __init__(self) -> None:
        if Singleton.__instance is not None:
            raise Exception("This class is a singleton!")
        Singleton.__instance = self


print(Singleton.getInstance() is Singleton.getInstance())   # True
try:
    Singleton()
except Exception as error:
    print(error)                                             # This class is a singleton!
```

- **O custo** (P9 p.5, um deck que ainda não foi dado): qualquer sistema chega aos dados de um Singleton, mas fica difícil saber onde estão as dependências, e isso dificulta os testes unitários e os grafos de dependências. A dependência não aparece na assinatura de quem a usa.

### No nosso código: não se usa

Decidimos não usar Singletons (ADR 0028): a rede das salas chega pelo construtor, por injeção de dependências, e o áudio pelo Service Locator. Há objetos de que o jogo só tem um, mas nenhum é Singleton:

| Objeto | Só há um porque | Como chega a quem precisa |
|---|---|---|
| `RoomSession`, a sala | a `app.py` só cria uma | pelo construtor dos sete ecrãs da sala e da partida em rede ([`codigo/party/net/session.md`](codigo/party/net/session.md)) |
| `GameEvents`, os eventos de jogo | a `app.py` só cria um | pelo construtor dos ecrãs da partida e do `build_flow` ([`codigo/party/app.md`](codigo/party/app.md)) |
| `services`, o locator | o módulo só cria um | por importação; entrega uma interface, e o provider troca-se (secção anterior) |

- Nas três classes, criar um segundo objeto é permitido, e os testes fazem-no: duas salas fazem de dois PCs no mesmo teste, cada teste tem a sua fila de eventos, e os testes do locator criam o seu.

### Porquê assim

- **Os testes.** Com um Singleton, todos os testes partilhavam o mesmo objeto, e o que um deixasse lá estragava o seguinte. É o problema da P9 p.5. Os testes de dois PCs nem se podiam escrever: precisam de duas salas no mesmo processo.
- **As dependências à vista.** Um ecrã que recebe a sala no construtor diz na assinatura que precisa dela. Com um Singleton, a dependência estava escondida dentro do código.
- **O locator é a exceção, e sabe-se o que custa.** Também é global, e por isso tem o custo da P9 p.5: a dependência do áudio não aparece na assinatura de quem toca, e os testes que lhe dão um provider têm de o repor à saída. O que ele tira ao Singleton é a ligação à classe concreta (entrega uma interface, e o provider troca-se com o `provide_audio`, sem truques nos testes) e a regra de «só pode haver um». Nystrom chama-lhe um primo mais flexível do Singleton e manda usá-lo pouco. Por isso só tem o áudio e as imagens, que são pedidos de todo o lado e vivem o jogo todo.

### O que dizer na defesa

- "Não usamos Singletons. Há objetos de que só existe um, como a sala, mas porque a `app.py` só cria um, e não porque a classe o proíba. Chegam a quem precisa pelo construtor, e os testes criam os seus."
- "A P9 p.5 diz o porquê: o Singleton esconde as dependências e estraga os testes unitários. Os nossos testes de dois PCs usam duas salas no mesmo processo, o que um Singleton não deixava."

### Perguntas que o júri pode fazer

1. **Usam algum Singleton?** Não. A sala, os eventos de jogo e o locator do áudio são únicos no jogo, mas a classe deixa criar outros, e os testes criam.
2. **O `services` não é um Singleton com outro nome?** Partilha o acesso global, e é por isso que só tem o áudio e as imagens. Mas o Singleton junta o acesso global a «só pode haver um da mesma classe». O locator deixa criar outros, e o que entrega é uma interface: o provider troca-se com o jogo a correr.
3. **Quando é que um Singleton faria sentido?** Quando é mesmo impossível haver dois e o acesso global não esconde nada importante. É raro: até o exemplo clássico, o log, costuma acabar a precisar de vários ficheiros. No nosso jogo, nem a janela precisa: o `run` cria-a e passa a superfície ao desenho.
