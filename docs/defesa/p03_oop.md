# P3 Programação orientada a objetos, no nosso código

**Em resumo:** um programa grande arruma-se em objetos: cada um guarda os seus dados e sabe fazer as coisas que mexem neles, como uma pessoa que tem um nome e sabe ler. A P3 dá duas medidas para ver se a arrumação é boa. A coesão pergunta se cada peça faz uma só coisa; o acoplamento pergunta quanto uma peça depende das outras. Este ficheiro mostra cada tipo de coesão e de acoplamento no nosso jogo, e onde estão o encapsulamento, a abstração e a herança.

Os slides são os da P3, «Object Oriented Programming (OOP)», de Diogo Gomes (12 páginas). A tabela dos subsistemas, com a coesão e o acoplamento de cada um, está no README ([Pacotes, dependências e subsistemas](../../README.md#pacotes-dependências-e-subsistemas)) e explica-se na [P9](p09_engines.md#subsistemas-e-dependências-pp46-e-916-p3-pp79). Aqui fica cada tipo, com um exemplo nosso.

## Objetos: estado e comportamento (pp.2–4)

### O conceito

- **OOP** (p.2) é uma maneira de arrumar o código. Um jogo vai de milhares a milhões de linhas, e tem de ser fácil de mudar e de manter.
- **Um objeto** (p.3) junta **estado** e **comportamento**. O estado são as características, as palavras com que se descreve o objeto: um computador está ligado ou desligado, uma cadeira tem quatro pernas. O comportamento são as ações que o objeto faz: verbos.
- **Para quê** (p.4): código que se percebe, se adapta e se estende; código que se reutiliza, sem copiar e colar (DRY, *Don't Repeat Yourself*); e uma tradução dos objetos do mundo real para código.
- Em Python, a **classe** é o molde e o **objeto** é cada coisa feita a partir dele. O estado são os **atributos** e o comportamento são os **métodos** ([`bases.md`, Classes e objetos](bases.md#classes-e-objetos)).

### Onde está no nosso código

Um nó da interface ([`node.md`](codigo/party/ui/node.md)) é um objeto como o da p.3. Cada painel, cada linha de menu e cada número do marcador é um nó.

**Problema:** guardar, para cada peça da interface, onde está e de quem depende, e saber mexer nela.

```python
class Node:
    ...
    __slots__ = ("offset", "visible", "_parent", "_children")
    ...
    def add[N: Node](self, child: N) -> N:
    ...
    def remove(self, child: Node) -> None:
    ...
    def draw(self, surface: pygame.Surface, parent_x: int = 0, parent_y: int = 0) -> None:
```

- `__slots__` lista o estado: a posição em relação ao pai (`offset`), se se vê (`visible`), o pai e os filhos. O `__slots__` também impede que alguém acrescente um atributo que a classe não tem ([`bases.md`, Classes e objetos](bases.md#classes-e-objetos)).
- `add`, `remove` e `draw` são o comportamento: pendurar um filho, tirá-lo e desenhar-se com tudo o que tem por baixo.
- DRY (p.4): o `Node` e as duas filhas, o `ImageNode` e o `BoxNode`, servem os painéis dos menus, as linhas e o marcador. Escreveram-se uma vez.

### O que dizer na defesa

"Um objeto junta estado e comportamento. Um nó da interface tem a posição, o pai e os filhos, e sabe pendurar filhos e desenhar-se. Escrevemos a classe uma vez e serve todos os menus e o marcador."

## Coesão (pp.5–7)

### O conceito

- **Coesão** (p.6) é fazer uma coisa, e bem: juntar o código que serve uma só tarefa. Cada objeto tem uma responsabilidade, e cada comportamento dele faz uma tarefa.
- O slide compara com um pacote de jogos: cada um podia ser bom sozinho, mas juntos «lutam uns com os outros».
- **Coesão alta:** código arrumado pela função, objetos pequenos e focados, simples de perceber e de reutilizar. **Coesão baixa:** código arrumado ao calhas, objetos grandes e sem foco, difíceis de manter.
- **Os seis tipos** (p.7), do mais desejável ao menos, como o slide os põe:
  - **Funcional:** uma tarefa bem definida, sem efeitos inesperados. É a dos bons métodos.
  - **Informacional:** um conjunto de dados e as operações sobre esses dados. É a das boas classes.
  - **Procedimental:** tarefas que têm de correr por uma ordem.
  - **Temporal:** tarefas que se fazem à mesma altura, como ao arrancar ou ao fechar.
  - **Lógica:** tarefas parecidas, e quem chama escolhe qual corre.
  - **Coincidental:** tarefas sem ligação nenhuma, juntas por conveniência ou por acaso.

### Onde está no nosso código

#### Funcional: onde a bola da petanca vai cair

**Problema:** saber onde cai uma bola lançada agora, para o renderer marcar o alvo enquanto o jogador carrega.

```python
def landing_point(aim: float, charge: float) -> tuple[float, float]:
    """Where a throw let go now would land: its range from the circle, along the aim. The renderer
    marks it while the thrower charges."""
    reach = throw_range(charge)
    return CIRCLE_X + reach * math.cos(aim), CIRCLE_Y + reach * math.sin(aim)
```

- A função, na simulação da petanca ([`simulation.md`](codigo/party/minigames/petanque/simulation.md)), recebe a mira e a carga e devolve um ponto: o alcance da carga, na direção da mira.
- Não muda nada, nem a bola, nem a partida. Chamá-la duas vezes dá o mesmo. São os «sem consequências inesperadas» da p.7. Por isso o renderer e os testes podem chamá-la quando quiserem.

#### Informacional: o mundo da física

**Problema:** guardar os corpos de um minijogo e mexer neles sempre da mesma maneira.

```python
class PhysicsWorld:
    ...
    def __init__(self, gravity: float = GRAVITY) -> None:
    ...
        self._bodies: list[Body] = []
    ...
    def add(self, body: Body) -> None:
    ...
    def remove(self, body: Body) -> None:
    ...
    def step(self, dt: float) -> Sequence[Contact]:
```

- Os dados são a lista dos corpos (`_bodies`) e a gravidade. As operações são as que mexem neles: pôr um corpo, tirá-lo e avançar um passo.
- Tudo o que está na classe mexe nos mesmos dados, e nada do que mexe neles está fora dela. É a coesão das boas classes, na p.7.

#### Procedimental: um frame da janela

**Problema:** fazer, em cada frame, as cinco coisas pela ordem certa: os eventos, o avanço, o desenho, a troca de imagem e a espera.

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

- O ciclo da `run`, na `app.py` ([`app.md`](codigo/party/app.md)), é uma série de passos que só funciona por esta ordem.
- Primeiro os eventos, para o ecrã reagir às teclas deste frame. Depois o avanço, para o desenho mostrar o estado novo. O `flip` vem depois do desenho, porque mostra a imagem acabada (Double Buffer, [P4 p.23](p04_padroes.md#double-buffer-p23)).
- Os passos são diferentes uns dos outros. O que os junta é a ordem, e é isso que faz a coesão procedimental.

#### Temporal: arrancar e fechar o jogo

**Problema:** preparar tudo antes do primeiro frame e arrumar tudo quando a janela fecha, mesmo que o jogo rebente a meio.

```python
    ask_for_mixer()
    pygame.init()
    try:
        services.provide_audio(start_audio())
        window, frame_cap = open_window()
        services.provide_images(start_images())  # after the window: convert needs its pixel format
        ...
    finally:
        session.leave()  # closing the window is a way out of a room too: the other side is told
        services.provide_audio(None)  # the null service back: no sound of a closed mixer is left to play
        services.provide_images(None)  # and no picture of a closed window is left to draw
```

- O início da `run` junta o que se faz ao arrancar: o pygame, o som, a janela e as imagens. O `finally` junta o que se faz ao fechar: sair da sala e repor os serviços nulos ([`bases.md`, Erros](bases.md#erros-raise-try-e-with)).
- O som e a janela não têm nada a ver um com o outro. Estão juntos porque acontecem à mesma altura: é a coesão temporal da p.7.
- Ficou de propósito. A `app.py` é o único sítio que conhece tudo e monta o jogo, e por isso o resto pode ter coesão alta (README, [Pacotes](../../README.md#pacotes-dependências-e-subsistemas)).

#### Lógica: as instruções da máquina virtual dos power-ups

**Problema:** executar uma instrução de cada vez do programa de um power-up, entre várias operações parecidas: pôr um número na pilha, fazer uma conta, ler o jogo ou mudá-lo.

```python
def run(code: Sequence[float], target: PowerUpTarget) -> None:
    ...
        match op:
            case Op.PUSH:
                stack.append(code[position])
                position += 1
            case Op.MUL:
                right, left = stack.pop(), stack.pop()
                stack.append(left * right)
            case Op.PUCK_VX:
                stack.append(target.puck_vx())
            ...
```

- Várias tarefas parecidas numa função, e quem a usa escolhe qual corre: cada instrução do programa diz a sua operação, com o `op` ([`bytecode.md`](codigo/party/minigames/hockey/bytecode.md); o `match` em [`bases.md`](bases.md#match-escolher-pelo-valor)). É a coesão lógica da p.7.
- O slide põe-na perto do fundo. Aqui ficou, porque cada caso tem uma ou duas linhas e a escolha vem dos dados: cada power-up traz o seu programa no `powerups.json` (Bytecode, [P4 p.27](p04_padroes.md#bytecode-p27)). A alternativa era uma classe por instrução, com um método cada: mais classes do que linhas de código que fazem alguma coisa.

#### Coincidental: nenhuma

- Não há um módulo «utilidades» onde caia o que não tem sítio. Cada módulo diz numa frase o que faz, na primeira linha (a docstring).
- O mais perto é o `party/core/data.py`, com duas funções: uma lê um campo obrigatório, a outra lê uma cor. Não é coincidental, porque as duas validam valores lidos dos ficheiros JSON, e só isso.

### Porquê assim, e o que ficou de fora

- A maior parte do código tem coesão funcional ou informacional: o `sounds.py` do hóquei só decide que sons faz um estado, cada `renderer.py` só desenha um minijogo. A tabela do README diz a coesão de cada subsistema.
- A temporal e a procedimental estão juntas num sítio, a `run`. É o sítio que arranca, corre e fecha o jogo, e só faz isso.
- **(fora dos slides)** Outras listas têm mais dois tipos entre a funcional e a procedimental: a sequencial (a saída de um passo é a entrada do seguinte) e a comunicacional (os passos usam os mesmos dados). A P3 não os dá.

### O que dizer na defesa

"Coesão é cada peça fazer uma só coisa. A maior parte do nosso código é funcional ou informacional: o `landing_point` só calcula onde a bola cai, e o `PhysicsWorld` junta os corpos e as operações sobre eles. A coesão temporal e a procedimental ficaram de propósito na `run`, que arranca, corre e fecha o jogo; coincidental não temos."

### Perguntas que o júri pode fazer

1. **A `app.py` tem coesão baixa?** Tem coesão temporal, que o slide põe abaixo da funcional. É o preço de um só sítio que monta o jogo: cria os objetos e entrega-os a quem precisa. Graças a isso, os outros módulos não sabem de onde vêm as peças que recebem.
2. **Porque é que as instruções da VM não são uma classe cada uma?** Porque cada instrução tem uma ou duas linhas. Uma classe por instrução era mais código para ler, sem ganho. Se uma instrução precisasse de estado próprio, aí valia a pena.
3. **Qual é a diferença entre a funcional e a informacional?** A funcional é uma tarefa só, como um método que faz uma conta. A informacional é um conjunto de dados com as operações sobre eles, como uma classe. O `landing_point` é o primeiro caso, o `PhysicsWorld` o segundo.

## Acoplamento (pp.8–9)

### O conceito

- **Acoplamento** (p.8) mede quanto um objeto está ligado a outro. O princípio é a «separação de responsabilidades»: um objeto não muda diretamente o estado nem o comportamento de outro.
- **O diagrama de relações** (p.8): caixas para os objetos e setas para as ligações, onde uma seta diz que um objeto pode afetar o outro. O nosso está no README, por pacotes ([Pacotes](../../README.md#pacotes-dependências-e-subsistemas)).
- **Os sete tipos** (p.9):
  - **Content:** um módulo muda ou usa os detalhes internos de outro.
  - **Control:** um módulo controla o fluxo de outro, por exemplo com uma bandeira.
  - **Data:** um módulo passa dados a outro sem conhecer a estrutura interna dele.
  - **Stamp:** um módulo usa só uma parte do estado que recebe de outro.
  - **Common:** vários módulos partilham uma estrutura de dados.
  - **External:** um módulo depende de recursos de fora, como ficheiros ou bases de dados.
  - **Message:** os módulos falam por mensagens.
- **(fora dos slides)** A ordem habitual, do mais apertado ao mais solto, é content, common, external, control, stamp, data e message. O slide dá-os sem ordem.

### Onde está no nosso código

#### Content: nenhum no jogo; alguns nos testes

- Procurámos no `party/` todos os acessos `objeto._nome` em que o objeto não é o próprio `self`. Nenhum mexe no interior de outro módulo.
- Nos `tests/` há alguns, e são content coupling a sério. O teste do hóquei põe o disco onde quer com `simulation._puck`, e o do HUD confirma, com `hud._pulse`, que os tamanhos do pulso não se recalculam em cada frame. Se o interior mudar, estes testes partem, mesmo que o jogo continue certo. É o preço de testar por dentro o que não se vê por fora.
- No jogo, o único caso parecido é dentro de uma classe: um nó muda o pai e os filhos de outro nó ([`node.md`](codigo/party/ui/node.md)).

**Problema:** pendurar um nó noutro, tirando-o do pai que tinha antes.

```python
        if child._parent is not None:
            child._parent._children.remove(child)
        child._parent = self
        self._children.append(child)
```

- O `child` é outro objeto da mesma classe `Node`. Em Java ou C++, o privado é-o para a classe, e não para cada objeto: a classe conhece os seus próprios detalhes. O `_` do Python segue a mesma ideia.
- Não é content coupling: é um módulo só. Ninguém fora do `node.py` mexe no `_parent`, e a classe garante que o pai e a lista de filhos ficam sempre a bater certo.

#### Control: o F3 liga a vista de debug

**Problema:** ligar e desligar, com uma tecla, o desenho da física por cima do jogo.

```python
    if event.type == pygame.KEYDOWN:
        renderer.debug = not renderer.debug
```

- A `app.py` muda uma bandeira, o `debug` ([`app.md`](codigo/party/app.md)). O `MinigameRenderers` passa-a aos renderers dos três minijogos ([`matches.md`](codigo/party/matches.md)).

**Problema:** desenhar a física só quando a vista de debug está ligada.

```python
        if self.debug:
            self._debug_view.draw_broad_phase(surface, current)
            self._debug_view.draw_static(surface)
```

- No renderer do hóquei ([`renderer.md`](codigo/party/minigames/hockey/renderer.md)), a bandeira decide que ramos do desenho correm. Quem a muda controla o fluxo de outro módulo: é a definição de control coupling.
- É o modo de debug do M1, para mostrar a física. Fica só no desenho: as regras e a física nunca veem a bandeira.

#### Data: o minijogo e a física

**Problema:** avançar a física um passo e saber que corpos se tocaram, sem o minijogo saber como a física os encontra.

```python
    @final
    def _step_physics(self, dt: float) -> Sequence[Contact]:
        """Move every body one step and resolve the hits (P6). Returns the step's contacts, in a
        list the next step reuses."""
        return self._world.step(dt)
```

- O minijogo passa um número, o `dt`, e recebe os contactos ([`minigame.md`](codigo/party/core/minigame.md)). Não sabe que a física usa uma grelha, nem como resolve os choques.
- A física também não sabe nada do minijogo: só conhece corpos. Por isso serve os três.

#### Stamp: o renderer recebe o estado inteiro

**Problema:** desenhar um frame do hóquei a partir dos dois últimos estados da partida.

```python
    def draw(
        self, surface: pygame.Surface, previous: HockeyState, current: HockeyState, alpha: float
    ) -> None:
        ...
        puck_x = lerp(previous.puck.x, current.puck.x, alpha)
        puck_y = lerp(previous.puck.y, current.puck.y, alpha)
```

- O renderer recebe o `HockeyState` inteiro e usa uma parte: o disco, os tacos, o power-up, os eventos e o tick. O marcador nem o lê, porque é o HUD que o desenha.
- Ficou de propósito. Um só contrato, o `State` imutável, serve o desenho, a IA, o som e a rede (ADR 0008). Um contrato por leitor dava quatro formatos para manter iguais. A IA tem o mesmo acoplamento stamp.
- **Num sítio, o stamp reduziu-se: o painel dos contadores da rede.** No F3 do convidado, o painel lê seis números do `RemoteStates`, o buffer que guarda os estados que chegam. Não recebe a classe inteira: recebe um `PlayoutCounts`, um contrato só com esses seis números, em propriedades de leitura ([`remote_state.md`](codigo/party/net/remote_state.md)). O stamp fica reduzido no tipo, mais perto do data coupling, como o do minijogo com a física (acima). Em execução, o objeto é o mesmo `RemoteStates`.
- **Porquê ao contrário do `State`.** O `RemoteStates` muda a cada tick e tem o `advance`, que o ecrã não pode chamar: com a classe inteira, o ecrã podia estragar o buffer sem o verificador se queixar. E tem um leitor só, por isso o contrato é um. O `State` é imutável, e ler o resto dele não estraga nada; e tem quatro leitores, que pediam quatro contratos.

#### Common: o Service Locator

**Problema:** tocar o som do golo sem o handler saber que classe faz o som.

```python
def play_goal(_event: pygame.event.Event) -> None:
    ...
    services.get_audio().play(Sound.GOAL)
```

- O `services` é um objeto global, criado na última linha do `services.py` ([`services.md`](codigo/party/core/services.md)). Os handlers, os ecrãs, o renderer, os sons e a IA do hóquei pedem-lhe o áudio e as imagens. Todos partilham o mesmo objeto: é acoplamento common.
- É o acoplamento mais apertado que temos, e foi aceite de propósito (ADR 0034). A alternativa era passar o áudio pelo construtor de objetos que não o usam, só para o entregarem a outros. Está explicado na [P4, Service Locator](p04_padroes.md#service-locator-pp3637).

#### External: os sons vêm de ficheiros

**Problema:** tocar sons que vivem em ficheiros WAV, fora do código, num formato que o código não escolhe.

```python
SOUNDS_DIR: Path = Path(__file__).resolve().parent.parent / "assets" / "sounds"
...
        self._sounds: dict[Sound, pygame.mixer.Sound] = {
            sound: pygame.mixer.Sound(directory / sound_file(sound)) for sound in Sound
        }
```

- O `MixerAudio` depende de um WAV por som, em `party/assets/sounds/`, com o nome do som ([`mixer_audio.md`](codigo/party/core/mixer_audio.md)). Se um faltar ou estiver estragado, o jogo arranca na mesma, mudo, e o terminal diz como refazer os sons (o `start_audio`, na `app.py`).
- Há mais acoplamento external: os obstáculos e os power-ups do hóquei (`obstacles.json`, `powerups.json`), as imagens em PNG e as sockets da rede. As imagens têm a mesma saída: se faltarem, o jogo desenha por código (ADR 0060).

#### Message: os eventos de jogo

**Problema:** avisar que houve golo sem saber quem quer saber.

```python
    def publish(self, event: pygame.event.Event) -> None:
        """Queue a game event for the next frame's handlers."""
        self._handlers_of(event.type)  # only game events: a typo in a type fails here, not in silence
        self._post(event)
```

- Quem publica põe uma mensagem na fila e não conhece quem a ouve ([`events.md`](codigo/party/core/events.md)). O HUD, o fluxo e o som inscrevem-se para a receber (Observer e Event Queue, [P4](p04_padroes.md#observer-pp1214)).
- A rede é o mesmo tipo de acoplamento: os dois PCs só falam por mensagens, em TCP e UDP ([P8](p08_rede.md)).

### Porquê assim, e o que ficou de fora

- As setas do diagrama do README só descem, e não há ciclos: a física e a árvore de nós não sabem nada do jogo. É isso que deixa testar a física sozinha e usá-la nos três minijogos.
- Dois pontos fracos ficaram de propósito, com a razão escrita: o common do Service Locator (ADR 0034) e o stamp do `State` (ADR 0008). O stamp do `RemoteStates`, que é mutável e tem o `advance`, reduziu-se no tipo com o contrato `PlayoutCounts`.
- Os contratos entre pacotes estão fixos no ROADMAP: os comandos, o estado, a física e a base dos minijogos. Mudar um é um PR só com essa mudança, lido pelos dois. Assim o acoplamento não cresce sem ninguém dar por isso.

### O que dizer na defesa

"Acoplamento é quanto uma peça depende de outra. O nosso é sobretudo de dados: comandos para dentro do minijogo, um estado imutável para fora. O mais apertado no jogo é o common do Service Locator, que aceitámos para o áudio e as imagens. Content só há em alguns testes, que espreitam o interior do hóquei e do HUD."

### Perguntas que o júri pode fazer

1. **Que acoplamento há entre a IA e o minijogo?** Stamp: a IA recebe o estado inteiro e usa uma parte, e devolve comandos, como o teclado. O minijogo nem sabe que do outro lado está uma IA.
2. **O Service Locator não é um Singleton disfarçado?** É global como um Singleton, e por isso é acoplamento common. A diferença é que dá uma interface e não uma classe, e o fornecedor troca-se com o jogo a correr: os testes usam o som nulo. Por isso guarda só o áudio e as imagens.
3. **O F3 não é acoplamento de controlo? Isso não é mau?** É control coupling, e fica num sítio só: o desenho. A bandeira escolhe o que se desenha por cima, e não muda nenhuma regra. As regras e a física nunca a veem.
4. **Como sabem que não há content coupling no jogo?** Procurámos no código todos os acessos a atributos com `_` de outro objeto. No `party/` só aparecem dentro da mesma classe, como no `Node`. Nos testes há alguns, de propósito, para pôr o jogo num caso difícil ou ver uma cache.

## Encapsulamento (p.10)

### O conceito

- **Encapsulamento** é esconder a informação: o resto do programa não vê como o objeto está feito por dentro. O slide compara com o computador: não é preciso saber como funcionam o CPU e a memória, porque o sistema operativo dá abstrações.
- Ajuda a ter acoplamento solto: como os detalhes estão escondidos, os outros objetos não lhes mexem diretamente.
- Ajuda quando muda o tipo de um dado. O exemplo do slide: o tempo começa por ser um texto e passa a ser segundos. Sem encapsulamento, muda-se todo o programa; com **getters** e **setters**, funções pequenas que leem e mudam o valor, muda-se só o objeto.
- **Em Python** não há privado a sério. Um `_` à frente do nome é uma convenção: «não mexer de fora». O getter e o setter escrevem-se com `@property`, e leem-se como um atributo ([`bases.md`, property](bases.md#da-classe-e-não-do-objeto-classvar-classmethod-property-self)).

Um exemplo pequeno, o do slide: o tempo passa de texto a segundos, e quem o mostra não muda.

**Problema:** guardar o tempo de uma partida em segundos e mostrá-lo como «m:ss», sem quem o mostra saber como está guardado.

```python
class MatchClock:
    """The time left, kept in seconds; it used to be a "mm:ss" string."""

    def __init__(self, seconds: float) -> None:
        self._seconds: float = seconds  # hidden: only this class knows the type

    @property
    def text(self) -> str:  # getter: whoever shows the time asks for this
        minutes, seconds = divmod(int(self._seconds), 60)
        return f"{minutes}:{seconds:02d}"

    def tick(self, dt: float) -> None:  # the only way to change it
        self._seconds = max(0.0, self._seconds - dt)


clock = MatchClock(90.0)
clock.tick(0.5)
print(clock.text)  # 1:29
```

- `_seconds` é o dado escondido. Se fosse um texto, mudavam o `__init__`, o `text` e o `tick`, e mais nada.
- `text` é o getter: lê-se `clock.text`, sem parênteses.
- `tick` é a única forma de mudar o tempo, e nunca o deixa ficar abaixo de zero.

### Onde está no nosso código

**Problema:** dar um ponto a um jogador e acabar a partida quando ele chega aos pontos da vitória, sem cada minijogo mexer no marcador.

```python
    @final
    def _award_point(self, seat: int) -> None:
        ...
        first, second = self._score
        self._score = (first + 1, second) if seat == 0 else (first, second + 1)
        if self._points_to_win is not None and self._score[seat] >= self._points_to_win:
            self._outcome = WON_BY[seat]
```

- O marcador (`_score`) e o resultado (`_outcome`) vivem só na base dos minijogos ([`minigame.md`](codigo/party/core/minigame.md)). Os três minijogos mudam-nos com `_award_point` ou `_set_score`, e nunca diretamente.
- É o argumento da p.10, dito na docstring da classe: mudar o marcador muda um método da base, e não os três minijogos.

**Problema:** ligar a vista de debug nos três renderers de uma vez, com uma só atribuição.

```python
    @property
    def debug(self) -> bool:
        return self._debug

    @debug.setter
    def debug(self, on: bool) -> None:
        self._debug = on
        for renderer in self._renderers.values():
            renderer.debug = on
```

- Um getter e um setter, como os da p.10, no `MinigameRenderers` ([`matches.md`](codigo/party/matches.md)). Quem escreve `renderer.debug = True` não sabe que há três renderers por trás.
- O setter faz mais do que guardar: passa o valor a todos. Assim, o F3 fica ligado de um minijogo para o seguinte.

Mais três formas de encapsular que o código usa:

- **Estado imutável.** O `State` de cada minijogo é uma dataclass congelada: ninguém o muda depois de feito, nem o desenho, nem a IA, nem a rede (ADR 0008; [`bases.md`, Dataclasses](bases.md#dataclasses)).
- **Getter sem setter.** O reconhecedor dos códigos do menu deixa ler os estados ativos (`active`) e só os muda quando lê uma tecla (`read`) ou recomeça (`reset`) ([`codes.md`](codigo/party/core/codes.md)).
- **`__slots__`** em quase todas as classes: um erro de escrita num atributo (`self.scroe = 1`) dá erro logo, em vez de criar um atributo novo em silêncio.

### O que dizer na defesa

"Encapsular é esconder como o objeto está feito. Os minijogos não mexem no marcador: pedem à base que dê um ponto, e a base decide se a partida acabou. Em Python o privado é uma convenção, o `_`; o que garante mesmo é o estado imutável, que ninguém consegue mudar."

### Perguntas que o júri pode fazer

1. **Python não tem `private`. Como encapsulam?** Com três coisas: o `_` para dizer «não mexer de fora», os `@property` para dar só leitura, e as dataclasses congeladas para o estado, que não deixam mudar nada. O código do jogo respeita o `_`; só alguns testes o furam, de propósito (ver Acoplamento, Content).
2. **Porque usam `@property` e não `get_score()`?** Lê-se como um atributo e pode passar a ser calculado sem mudar quem o lê. É a vantagem do getter da p.10, sem parênteses.
3. **O que ganharam por o marcador viver na base?** A regra da vitória escreveu-se uma vez. A Pinta mede o marcador pela área pintada e usa o `_set_score`; o hóquei conta golos com o `_award_point`. Nenhum dos três sabe como a base guarda o marcador.

## Abstração (p.11)

### O conceito

- **Abstração** é generalizar: passar de uma coisa concreta para a ideia geral, com só a informação e as funções essenciais.
- O exemplo do slide: quando se ouve «consola», um pensa numa PS5 e outro numa Xbox. Nenhum está errado, porque «consola» é um conceito geral.
- A abstração pega em muitos objetos concretos, tira o que têm em comum e faz um conceito que os descreve a todos.
- Em Python, uma abstração escreve-se como uma **classe abstrata** (ABC), de que as outras herdam, ou como um **Protocol**, que serve qualquer classe com os métodos certos, sem herdar ([`bases.md`, Protocol](bases.md#protocol-contrato-sem-herança)).

### Onde está no nosso código

**Problema:** o minijogo tem de pedir os comandos de um jogador da mesma maneira, venham do teclado, da IA ou do outro PC.

```python
class Controller[S: State[Any]](Protocol):
    """Keyboard, AI or network (Command, P4): the minigame asks each one the same way.
    `S` is the minigame's state, so the hockey AI reads a `HockeyState` without a cast."""

    def poll(self, tick: int, state: S) -> list[Command]:
        """Commands for `tick`, given the last state this player has seen. The minigame makes
        the tick-0 state before the first poll, so there is always one."""
        ...
```

- O teclado, as IAs e a rede são coisas muito diferentes. O que têm em comum é dar comandos para um tick. O `Controller` ([`controller.md`](codigo/party/core/controller.md)) é essa ideia geral, como a «consola» do slide.
- O game loop pede os comandos a cada `Controller` com o `poll` e dá-os ao minijogo. Nem um nem outro sabe de onde vêm. Por isso a rede entrou como mais um controlador, o `NetworkController` ([P4, Command](p04_padroes.md#command-pp37)).
- O mesmo para o som: quem toca um som conhece só o `Audio`, uma classe abstrata. O som verdadeiro (`MixerAudio`) e o nulo (`NullAudio`) são dois casos concretos.

### O que dizer na defesa

"Abstrair é ficar com o que as coisas têm em comum. O teclado, a IA e a rede só têm em comum dar comandos, e o `Controller` é isso. O game loop só conhece o `Controller`, e por isso a rede entrou como mais um controlador."

### Perguntas que o júri pode fazer

1. **Porque é que o `Controller` é um `Protocol` e o `Audio` uma classe abstrata?** O `Protocol` serve qualquer classe com um `poll`, sem herdar, e os controladores não têm nada para partilhar. O `Audio` é a interface que o Service Locator entrega, e os fornecedores herdam dela: o Python recusa criar um a que falte o `play`.
2. **Qual é a diferença entre abstração e encapsulamento?** A abstração escolhe o que se mostra: as operações essenciais. O encapsulamento esconde o resto: como estão feitas. O `Controller` é uma abstração; o `_score` escondido na base é encapsulamento.

## Herança (p.12)

### O conceito

- **Herança** é a hierarquia de classes: um objeto fica com o estado, o comportamento e as funções de outro. O slide compara com os genes: recebemos dos pais e somos diferentes deles.
- Uma **superclasse** (a mãe) tem **subclasses** (as filhas), que ficam com o que a mãe tem e acrescentam o seu.
- Reduz a repetição entre objetos parecidos: o que têm em comum vai para a superclasse. Ajuda o DRY e evita o efeito dominó, em que uma mudança obriga a mudar muitos sítios.
- **Herança múltipla** (p.12, conceito avançado): uma classe com mais do que uma mãe. **(fora dos slides)** Em Python, a ordem em que se procura um método nas mães é a MRO (*method resolution order*), que se vê em `Classe.__mro__` ([`bases.md`, Herança](bases.md#herança-e-classes-abstratas)).

### Onde está no nosso código

**Problema:** um nó que mostra uma imagem tem de se pendurar e desenhar como qualquer nó, e só desenhar-se a si de outra maneira.

```python
class ImageNode(Node):
    ...
    def __init__(self, image: pygame.Surface, offset: Position = ORIGIN) -> None:
        super().__init__(offset)
        self.image: pygame.Surface = image
    ...
    def _draw_self(self, surface: pygame.Surface, x: int, y: int) -> None:
        surface.blit(self.image, (x, y))
```

- O `ImageNode` herda do `Node` o estado e o comportamento: os filhos, o `add`, o `draw` ([`node.md`](codigo/party/ui/node.md)).
- `super().__init__(offset)` chama o construtor da mãe, que prepara o pai e os filhos. Depois, a filha acrescenta o seu estado, a imagem.
- Só reescreve o `_draw_self`. O `draw` da mãe desce a árvore e chama o `_draw_self` de cada nó: num `Node` não desenha nada, num `ImageNode` desenha a imagem, num `BoxNode` pinta um retângulo.

As outras hierarquias do jogo:

- **Os minijogos.** O hóquei, a Pinta e a petanca herdam do `Minigame`, que lhes dá a física, os eventos e o marcador como operações (Subclass Sandbox, [P4 pp.28–29](p04_padroes.md#subclass-sandbox-pp2829)).
- **Os ecrãs.** A cadeia mais funda: `Screen` → `PanelScreen` → `RoomScreen` → `HostRoomScreen` ([`screen.md`](codigo/party/screens/screen.md), [`rooms.md`](codigo/party/screens/rooms.md)).
- **Herança múltipla**, a da p.12: `PanelScreen(Screen, ABC)` herda de um ecrã e marca-se abstrata; `DebugRenderer(MatchRenderer, Debuggable, Protocol)` junta dois contratos num.

Um exemplo pequeno: a MRO do ecrã da sala do anfitrião. Corre na raiz do repositório, com o `.venv`.

**Problema:** ver por que ordem o Python procura um método nas mães de uma classe com herança múltipla na cadeia.

```python
from party.screens.rooms import HostRoomScreen

print([cls.__name__ for cls in HostRoomScreen.__mro__])
# ['HostRoomScreen', 'RoomScreen', 'PanelScreen', 'Screen', 'ABC', 'Generic', 'object']
```

- O Python procura um método primeiro na própria classe, depois na mãe, e assim por diante até ao `object`.
- O `ABC` vem das classes abstratas. O `Generic` vem do `RoomScreen[N]`, que é genérico na rede que usa ([`bases.md`, Genéricos](bases.md#genéricos)).

### Porquê assim, e o que ficou de fora

- **Herança curta, para partilhar comportamento.** As hierarquias têm dois ou três níveis, e a mãe dá operações às filhas. A mais funda, a dos ecrãs das salas, tem quatro.
- **Composição onde as variantes se combinam.** O jogador da Pinta é feito de três componentes (mover, apontar, disparar) em vez de uma árvore de classes ([P4, Component](p04_padroes.md#component-pp3233); ADR 0041). Com herança, cada combinação de tiro e movimento era uma classe nova.
- **Sem herança onde não há nada a partilhar.** Os controladores não herdam de nada: o `Controller` é um `Protocol`.

### O que dizer na defesa

"Usamos herança para partilhar comportamento, em hierarquias curtas: os três minijogos herdam a física e o marcador do `Minigame`, e os nós da interface herdam o desenho em árvore do `Node`. Onde as variantes se combinam, como no jogador da Pinta, usámos composição. Há herança múltipla nos ecrãs, e o Python resolve a ordem pela MRO."

### Perguntas que o júri pode fazer

1. **Porque não herança para os controladores?** Não têm nada em comum para herdar: o teclado lê teclas, a IA procura, a rede lê datagramas. Só partilham a forma do pedido, o `poll`, e isso é um `Protocol`.
2. **Herança ou composição: como escolheram?** Herança quando a filha é um caso da mãe e usa o que ela dá: o hóquei é um minijogo. Composição quando as partes variam umas sem as outras: o tiro da Pinta muda sem mudar o movimento.
3. **O que é a MRO?** A ordem em que o Python procura um método nas classes mães. Com herança múltipla, vai da filha para as mães, da esquerda para a direita, e cada classe aparece uma só vez, antes das suas mães.
