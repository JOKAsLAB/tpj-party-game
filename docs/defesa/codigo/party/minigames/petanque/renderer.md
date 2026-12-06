# `party/minigames/petanque/renderer.py`

**Em resumo:** desenha a petanca no ecrã: o campo de terra, o círculo de lançamento, as pedras, o bolim, as bolas com a sombra, a mira de quem lança e as bolas que faltam a cada um. No fim de uma ronda, um anel à volta do bolim mostra que bolas pontuaram, ou as palavras «SEM PONTOS», sobre um fundo escuro, quando ninguém pontua. Com a carga cheia, aparece um ponto claro no meio do anel do alvo. Só lê o estado; nunca o muda.

## A ideia, sem código

Pensa num árbitro que, no fim da jogada, estica um fio do bolim até à melhor bola de quem perdeu e roda-o à volta: tudo o que fica dentro do círculo é ponto do outro. O desenho faz esse fio com um anel.

## O código, bloco a bloco

### Constantes: cores e tamanhos

**Problema:** cada coisa no ecrã precisa de uma cor e de um tamanho com nome.

```python
FIELD_COLOUR: Colour = (112, 90, 64)  # earth
JACK_COLOUR: Colour = (240, 220, 90)
PLAYER_COLOURS: tuple[Colour, Colour] = ((230, 80, 80), (80, 150, 230))
MARKED_SEAT: int = 1  # its balls carry a dot, so the two seats differ by more than colour
```

- **As cores dos jogadores** são as do hóquei e da Pinta: vermelho à esquerda, azul à direita.
- **O ponto nas bolas do lugar 1:** quem não distingue vermelho de azul (daltonismo) distingue uma bola lisa de uma com um ponto. A informação não fica só na cor.
- `SPARE_GAP`, `SPARE_STEP` e `SPARE_SIDES` dizem onde ficam as bolas que faltam: ao lado do círculo, as do lugar 0 à esquerda e as do lugar 1 à direita, a 30 px umas das outras.

**Problema:** a carga cheia e a ronda sem pontos têm de se ver. A petanca não tem sons próprios (#150, ADR 0062), por isso o ecrã é o único aviso.

```python
FULL_DOT_RADIUS: int = 4  # pixels: the dot in the target ring once the charge is full, as in the Pinta
FULL_DOT_COLOUR: Colour = (245, 245, 245)  # light: 3:1 or more against the earth and the stones (WCAG)
FULL_DOT_EDGE: int = 1  # pixels of a dark rim round it
FULL_DOT_EDGE_COLOUR: Colour = DOT_COLOUR  # dark: 3:1 or more against the balls and the jack, where light is not
NO_POINTS_TEXT: str = "SEM PONTOS"  # while a round with no points shows its end
NO_POINTS_SIZE: int = 56  # pixels: the default font's height; large text needs 3:1, which the earth and stones give
NO_POINTS_COLOUR: Colour = (245, 245, 245)  # as the HUD's text
NO_POINTS_Y: float = 120.0  # pixels from the top to the words' middle: under the score it did not change, above every jack spot
NO_POINTS_BACKDROP_COLOUR: Colour = (10, 12, 16)  # as the HUD's result: the words read over a ball or the jack too
NO_POINTS_PADDING: int = 12  # pixels of backdrop round the words
```

- **O ponto da carga cheia** é o da Pinta ([`paint/renderer.md`](../paint/renderer.md)): claro, com 4 px de raio, no meio do anel do alvo. Muda a forma do anel e não pisca.
- **Porquê um aro escuro à volta.** O contraste mede quanto duas cores se distinguem, de 1:1 (iguais) a 21:1 (preto e branco). Para gráficos, a WCAG 2.x pede pelo menos 3:1 (critério 1.4.11). O alvo pode cair na terra, numa pedra, numa bola ou no bolim. O claro dá ~6,0:1 contra a terra e ~3,8:1 contra a pedra, mas só ~2,8:1 contra a bola azul. O escuro (`DOT_COLOUR`, o do ponto das bolas) dá 4,4:1 a 11,8:1 contra as bolas e o bolim. Com os dois, há sempre um que passa os 3:1, seja qual for o fundo. Na Pinta bastou o claro, porque o anel cai sempre no chão ou na tinta.
- **As palavras da ronda sem pontos** têm 56 px, entre o «TU» (40) e o placar (72) do HUD, e são brancas como ele ([`hud.md`](../../core/hud.md)). Ficam a 120 px do topo: debaixo do placar, que não mudou, e acima de todos os sítios do bolim (o mais alto está a 170). Mas uma bola, ou o bolim empurrado, podem ter ido parar lá acima.
- **Porquê um fundo escuro.** Para texto, a WCAG pede 4,5:1, mas só 3:1 para texto grande (24 px ou mais). Sobre a terra, o branco dá ~6,0:1 e sobre uma pedra ~3,8:1, mas sobre uma bola azul só ~2,8:1 e sobre o bolim ~1,3:1. Com o fundo, o mesmo do resultado do HUD, dá 18:1 seja o que for que esteja por baixo. O `NO_POINTS_PADDING` deixa 12 px de fundo à volta das letras.

**Problema:** o modo de debug mostra a última procura do MCTS (#141), e cada ponto precisa de uma cor e de um tamanho.

```python
SEARCH_COLOUR: Colour = (90, 255, 140)  # the debug view's MCTS points: green, as the hockey's hitboxes, apart from both seats
SEARCH_EDGE: int = 1  # pixels of a dark rim round each dot and each side of the ring, as the full charge dot's
SEARCH_EDGE_COLOUR: Colour = DOT_COLOUR  # dark: 3:1 or more against the balls and the jack, where the green is not
SEARCH_MIN_RADIUS: float = 3.0  # pixels: where the dots' sizes start; every point drawn was tried, so none is this small
SEARCH_MAX_RADIUS: float = 10.0  # pixels: the point the most rollouts went through
SEARCH_CHOSEN_RADIUS: int = 15  # pixels: the ring round the point played, outside the largest dot and its rim
SEARCH_CHOSEN_WIDTH: int = 2
```

- **Verde**, como as caixas de colisão do debug do hóquei: não se confunde com o vermelho nem com o azul dos jogadores.
- **O tamanho diz as visitas:** de 3 px (poucas) a 10 px (o ponto mais experimentado). O anel de 15 px fica por fora do maior ponto e do seu aro.
- **O mesmo aro escuro** do ponto da carga cheia, pela mesma razão: o verde claro pode cair em cima de uma bola ou do bolim.

### `PetanqueRenderer` e `draw`: um frame

**Problema:** desenhar tudo, pela ordem certa, entre os dois últimos ticks.

```python
        surface.fill(FIELD_COLOUR)
        pygame.draw.circle(surface, CIRCLE_COLOUR, (CIRCLE_X, CIRCLE_Y), CIRCLE_RADIUS, CIRCLE_WIDTH)
        aiming = current.phase is Phase.AIMING
        self._draw_spares(surface, current.balls_left, current.thrower if aiming else None)
```

- Primeiro o campo, depois o círculo (só o contorno: o último argumento é a espessura), as pedras e as bolas que faltam. O que se desenha depois fica por cima.

**Problema:** as pedras desenham-se com a forma que a física testa, e os cantos no mundo não mudam.

```python
    def __init__(self, stones: Sequence[Stone] = STONES, targets: MctsTargets | None = None) -> None:
        self.debug: bool = False  # debug mode, switched by a key in app.py
        self._targets: MctsTargets | None = targets
        self._stones: tuple[tuple[tuple[float, float], ...], ...] = tuple(
            tuple((stone.x + x, stone.y + y) for x, y in stone.polygon.points) for stone in stones
        )  # each stone's corners where it lies, worked out once
        pygame.font.init()  # safe to call again; the renderer may be made before pygame.init()
        self._no_points: pygame.Surface = pygame.font.Font(None, NO_POINTS_SIZE).render(
            NO_POINTS_TEXT, True, NO_POINTS_COLOUR
        )  # drawn once, then only copied to the screen
        self._no_points_at: pygame.Rect = self._no_points.get_rect(center=(FIELD_WIDTH / 2, NO_POINTS_Y))
        self._no_points_box: pygame.Rect = self._no_points_at.inflate(2 * NO_POINTS_PADDING, 2 * NO_POINTS_PADDING)

        for corners in self._stones:
            pygame.draw.polygon(surface, STONE_COLOUR, corners)
            pygame.draw.polygon(surface, STONE_EDGE_COLOUR, corners, STONE_EDGE_WIDTH)
```

- Os cantos de cada pedra no campo calculam-se uma vez, no construtor: as pedras nunca se mexem, e assim não se cria nenhum tuplo por frame.
- Cinzento por dentro e um contorno mais escuro, por baixo do bolim e das bolas.
- Recebe as pedras como a simulação (por omissão as do `stones.json`; [`stones.md`](stones.md)): não vêm no estado, porque nunca mudam.
- **`targets`** (#141) é o `MctsTargets` que a procura do difícil enche ([`mcts.md`](mcts.md)). O `app.py` dá o mesmo objeto aos dois. Por omissão é `None`, e o modo de debug não desenha procura nenhuma.
- **As palavras «SEM PONTOS» desenham-se uma vez**, no construtor, numa `Surface` (uma imagem em memória). Em cada fim de ronda sem pontos só se copiam para o ecrã (`blit`). Escrever o texto com a fonte em cada frame criava uma imagem nova 60 vezes por segundo. O `pygame.font.init()` liga as fontes, caso o desenho se crie antes do `pygame.init()` (nos testes, por exemplo); chamá-lo outra vez não faz mal.
- **Os dois retângulos também se fazem uma vez.** O `get_rect(center=...)` dá o retângulo da imagem das palavras, com o meio no meio do campo, a 120 px do topo: é onde se copiam. O `inflate` dá um retângulo maior, com o mesmo meio, 12 px mais largo de cada lado: é o fundo escuro.
- Enquanto se aponta, a próxima bola de quem lança está na mão, no círculo, e não na fila (`_draw_aim`). O `None` diz que, nas outras fases, ninguém tem bola na mão.

**Problema:** o bolim e as bolas desenham-se entre os dois últimos ticks só quando estão a rolar. Numa ronda nova, ou com uma bola acabada de lançar, não há caminho entre os dois ticks.

```python
        rolling = previous.phase is Phase.MOVING
        jack = current.jack
        if jack.in_play:
            self._draw_jack(surface, previous.jack if rolling and previous.jack.in_play else jack, jack, alpha)
        same_balls = rolling and len(previous.balls) == len(current.balls)
        for before, after in zip(previous.balls if same_balls else current.balls, current.balls):
            self._draw_ball(surface, before, after, alpha)
```

- **Entre dois ticks** (Double Buffer do game loop, P4 p.23): o ecrã desenha ao seu ritmo (com vsync, ADR 0059) ou até 120 FPS, e a física corre a 60. Um frame a meio põe as bolas a meio do caminho entre os dois estados, com `alpha` entre 0 e 1.
- **Só depois de um tick de MOVING** os dois estados têm as mesmas bolas. Num lançamento aparece uma bola nova; numa ronda nova, o bolim salta para outro sítio. Nesses casos não há "a meio": desenha-se onde está o tick atual. Por isso, quando não interpola, o `zip` emparelha as bolas atuais consigo próprias.
- **Uma bola que sai do campo** muda o número de bolas: nesse tick também se desenha sem interpolar.
- O bolim fora do campo não se desenha.

**Problema:** cada fase mostra coisas diferentes: a mira na vez de lançar, os pontos no fim da ronda.

```python
        if aiming:
            self._draw_aim(surface, current)
        elif current.phase is Phase.ROUND_OVER:
            self._draw_round_over(surface, jack, current.balls)
        if self.debug and self._targets is not None:
            self._draw_targets(surface, self._targets)
```

- A fase decide o que se acrescenta: a mira enquanto se aponta; no fim da ronda, o anel dos pontos ou as palavras «SEM PONTOS».
- **No modo de debug, por cima de tudo,** a última procura do MCTS (`_draw_targets`, abaixo).

### `_draw_targets`: a procura do MCTS, no modo de debug (#141)

**Problema:** ver onde o difícil pensou atirar, quanto experimentou cada sítio e qual escolheu.

```python
        most = max(targets.visits, default=0)
        for index, (point, visits) in enumerate(zip(targets.points, targets.visits)):
            share = visits / most if most else 0.0
            radius = SEARCH_MIN_RADIUS + (SEARCH_MAX_RADIUS - SEARCH_MIN_RADIUS) * share
            pygame.draw.circle(surface, SEARCH_EDGE_COLOUR, point, radius + SEARCH_EDGE)
            pygame.draw.circle(surface, SEARCH_COLOUR, point, radius)
            if index == targets.chosen:
```

- **`most`:** as visitas do ponto mais experimentado. O `default=0` evita o erro do `max` numa lista vazia, que é o que há enquanto a IA pensa.
- **`share`** vai de 0 a 1: as visitas de cada ponto a dividir pelas do maior. O raio cresce em linha reta de 3 a 10 px com ela (uma interpolação linear).
- **Primeiro o aro, depois o ponto:** o círculo escuro, 1 px maior, fica por baixo do verde.
- **O jogado leva um anel** à volta (`index == targets.chosen`), também com aro. Com o MCTS, é o ponto maior; o anel diz isso sem ter de comparar tamanhos.
- Só lê o `MctsTargets`; nunca o muda. É o mesmo papel do caminho da IA da Pinta no F3 (ADR 0047).

### `_draw_spares`: as bolas que faltam

**Problema:** cada jogador tem de ver quantas bolas lhe faltam, sem ler números.

```python
        for seat, (left, side) in enumerate(zip(balls_left, SPARE_SIDES)):
            for index in range(left - 1 if seat == in_hand else left):
                x = CIRCLE_X + side * (CIRCLE_RADIUS + SPARE_GAP + BALL_RADIUS + index * SPARE_STEP)
                self._draw_body(surface, seat, x, CIRCLE_Y)
```

- `side` é −1 para o lugar 0 e +1 para o lugar 1: a mesma conta põe as bolas à esquerda ou à direita do círculo.
- Quem tem a bola na mão (`in_hand`) mostra uma a menos na fila: a bola passou para o círculo. Assim, as bolas no ecrã são sempre as que cada um tem, e quem as conta não vê uma a mais.
- A primeira fica a 20 px do círculo; as outras seguem para fora.

### `_draw_ball` e `_draw_body`: uma bola com sombra

**Problema:** uma bola no ar tem de parecer no ar, numa vista de cima.

```python
        x, y = lerp(before.x, after.x, alpha), lerp(before.y, after.y, alpha)
        z = lerp(before.z, after.z, alpha)
        pygame.draw.circle(surface, SHADOW_COLOUR, (x, y), BALL_RADIUS)
        self._draw_body(surface, after.seat, x, y - z * BALL_LIFT)
```

- A **sombra** fica onde a bola está por cima do chão; a **bola** sobe no ecrã meio píxel por unidade de altura (ADR 0036, igual à Pinta). Quanto mais alto voa, mais se separa da sombra. Onde vai cair mostra-o o anel da mira, enquanto se carrega.
- `lerp` (`core/interpolation.py`) dá o ponto a meio caminho.

**Problema:** as duas cores não chegam a quem não as distingue.

```python
        pygame.draw.circle(surface, PLAYER_COLOURS[seat], (x, y), BALL_RADIUS)
        if seat == MARKED_SEAT:
            pygame.draw.circle(surface, DOT_COLOUR, (x, y), DOT_RADIUS)
```

- A bola na cor do dono, e o ponto escuro ao centro nas do lugar 1.

### `_draw_aim`: a mira e onde a bola cai

**Problema:** quem lança tem de ver para onde aponta e, enquanto carrega, onde a bola vai cair.

```python
        colour = PLAYER_COLOURS[state.thrower]
        tip = (CIRCLE_X + AIM_LENGTH * math.cos(state.aim), CIRCLE_Y + AIM_LENGTH * math.sin(state.aim))
        pygame.draw.line(surface, colour, (CIRCLE_X, CIRCLE_Y), tip, AIM_WIDTH)
        self._draw_body(surface, state.thrower, CIRCLE_X, CIRCLE_Y)  # the ball in hand, the aim coming out of it
        if state.charge > 0.0 or self.debug:
            target = landing_point(state.aim, state.charge)
            pygame.draw.circle(surface, colour, target, TARGET_RADIUS, TARGET_WIDTH)
            if state.charge >= CHARGE_MAX:
                pygame.draw.circle(surface, FULL_DOT_EDGE_COLOUR, target, FULL_DOT_RADIUS + FULL_DOT_EDGE)
                pygame.draw.circle(surface, FULL_DOT_COLOUR, target, FULL_DOT_RADIUS)
```

- Uma linha de 60 px na cor de quem lança: diz para onde aponta.
- **A bola na mão**, no centro do círculo, desenhada por cima do início da linha, que parece sair dela. Lisa no lugar 0 e com o ponto no lugar 1: a vez lê-se pela forma e pelo lado da fila que tem uma bola a menos, e não só pela cor (acessibilidade: a cor nunca é o único sinal, Game Accessibility Guidelines, nível básico, https://gameaccessibilityguidelines.com/ensure-no-essential-information-is-conveyed-by-a-fixed-colour-alone/).
- O anel cai onde o `landing_point` da simulação diz: o desenho usa a mesma conta das regras, por isso nunca mente. No modo de debug (F3), o anel aparece sempre, mesmo sem carga.
- **Com a carga cheia** (`CHARGE_MAX`), primeiro um círculo escuro um píxel maior, depois o claro por cima: fica um ponto claro com aro escuro. Segurar mais já não leva a bola mais longe, e o ponto diz isso. O anel fica parado; o ponto não pisca.

### `_draw_round_over`: os pontos, ou nenhum

**Problema:** no fim da ronda, mostrar que bolas pontuaram, ou que ninguém pontuou.

```python
        holder = score_round(jack, balls)[0]
        if holder is None:
            surface.fill(NO_POINTS_BACKDROP_COLOUR, self._no_points_box)
            surface.blit(self._no_points, self._no_points_at)
            return
        distances = [math.hypot(ball.x - jack.x, ball.y - jack.y) for ball in balls if ball.seat != holder]
        if distances:
            pygame.draw.circle(surface, POINT_RING_COLOUR, (jack.x, jack.y), min(distances), POINT_RING_WIDTH)
```

- Usa o `score_round` da simulação para saber quem tem o ponto: as regras ficam num só sítio.
- O raio é a distância da melhor bola de quem perdeu. As bolas do vencedor com o centro dentro do anel são os pontos.
- **Sem anel:** numa ronda nula (bolim fora, ou empate) e quando quem perdeu não tem bolas em jogo, porque aí contam todas as do vencedor.
- **A ronda sem pontos** (#44): sem ninguém com o ponto, pinta-se o fundo escuro (o `fill` com um retângulo pinta só esse retângulo) e copiam-se as palavras «SEM PONTOS» por cima, para o meio do ecrã, na horizontal, a 120 px do topo. Os dois retângulos vêm feitos do construtor; o `blit` copia a imagem para lá. O fundo tapa a bola ou o bolim que estejam por baixo, e as letras leem-se sempre (o fundo veio da revisão do `qa`). Antes, a pausa de 3 s passava sem nada no ecrã, e o placar não mudava: quem não ouvia o som de então não sabia porquê. A pergunta é a do `score_round`: a ronda sem dono.
- O nome mudou de `_draw_point_ring` para `_draw_round_over`: já não desenha só o anel.

## Porquê assim, e o que ficou de fora

- **Desenho por código, a partir das formas da física:** o que se vê é o tamanho das bolas nas regras. A arte não conta para a nota; as imagens em PNG ficam para o M4.
- **O anel dos pontos em vez de números:** mostra a regra (mais perto do que a melhor do outro), em vez de só o resultado. O placar já está no HUD.
- **Interpolar só depois de um tick de MOVING:** mais simples do que seguir cada bola por um número próprio, e os únicos saltos (lançar, ronda nova, bola fora) ficam certos.
- **Sem animação de lançamento:** o lançamento, a aterragem, os choques e a bola fora veem-se no movimento das bolas. Só a carga cheia e a ronda sem pontos não tinham nada no ecrã, e ganharam o ponto e as palavras (#44, ADR 0058). Os sons da petanca saíram depois, na Simplificação (#150, ADR 0062); o ponto e as palavras ficaram, e são agora o único aviso.
- **A procura do MCTS num objeto à parte, e não no estado** (#141): o estado é o que o jogo e o outro PC precisam; a procura é só da IA deste PC. É a mesma escolha do caminho da IA da Pinta (ADR 0047).
- **«SEM PONTOS» em palavras, e não uma cruz onde o bolim saiu:** a cruz não servia o empate, em que o bolim fica no campo. As palavras servem os dois casos.

## Matéria usada

| Tópico | Slides | No código |
|---|---|---|
| Double Buffer e interpolação | P4 p.23 | as bolas e o bolim a meio entre dois ticks |
| Balística | ficha da UC | a sombra no chão e a bola acima dela; o anel de onde cai |
| Representação de artefactos multimédia | ficha da UC | formas desenhadas por código, sem imagens; o ponto da carga cheia e «SEM PONTOS» |
| MCTS (no modo de debug) | P10 p.12 | `_draw_targets`: os filhos da raiz, com o tamanho pelas visitas |
| Formas convexas | P6 p.10 | as pedras desenham-se com o polígono que a física testa |

Fora dos slides: o contraste da WCAG 2.x (3:1 para gráficos e texto grande), medido nos testes com a fórmula da norma.

## O que dizer na defesa

- "O desenho só lê o estado. Interpola as bolas entre dois ticks enquanto rolam, e não quando o número de bolas muda ou começa uma ronda."
- "No fim da ronda, um anel à volta do bolim passa pela melhor bola de quem perdeu: as bolas do vencedor lá dentro são os pontos. O anel usa o `score_round` das regras."
- "A carga cheia vê-se com um ponto claro de aro escuro, que tem pelo menos 3:1 contra tudo o que pode estar por baixo, e a ronda sem pontos em palavras, sobre um fundo escuro."
- "No F3, contra o difícil, vê-se a última procura do MCTS: um ponto verde por cada lançamento da raiz, maior quanto mais visitas teve, e um anel no que jogou."

## Perguntas que o docente pode fazer

1. **Porque é que as bolas do lugar 1 têm um ponto?** Para quem não distingue as cores: a informação não pode estar só na cor.
2. **Porque não interpolam as bolas logo a seguir a um lançamento?** O estado anterior não tem a bola nova; não há "a meio". Desenha-se onde está.
3. **O desenho pode mudar o jogo?** Não: o estado é imutável, e o desenho só lê funções puras da simulação (`landing_point`, `score_round`).
4. **Porque é que o ponto da carga cheia tem um aro e o da Pinta não?** Na Pinta, o alvo cai no chão ou na tinta, e o claro chega. Aqui pode cair numa bola azul, onde o claro só dá 2,8:1. O aro escuro dá 4,4:1 ou mais contra as bolas e o bolim, e o teste mede os dois contra cada fundo possível.
5. **O texto não tapa o jogo?** Fica a 120 px do topo, acima de todos os sítios do bolim, e só aparece nos 3 s de pausa de uma ronda sem pontos, quando não há nada a jogar. Pode tapar uma bola que tenha ido lá para cima; numa ronda sem pontos, onde ela está já não conta.
6. **Porque é que as palavras têm fundo?** Porque podem cair em cima de uma bola azul ou do bolim, onde o branco só dá 2,8:1 e 1,3:1. Com o fundo escuro dá 18:1 sobre qualquer coisa. Um teste põe as bolas e o bolim debaixo das palavras e confirma que nenhuma das cores deles aparece.

Testes: [`tests/test_petanque_renderer.py`](../../../tests/test_petanque_renderer.md).
