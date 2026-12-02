# `party/minigames/petanque/renderer.py`

**Em resumo:** desenha a petanca no ecrã: o campo de terra, o círculo de lançamento, as pedras, o bolim, as bolas com a sombra, a mira de quem lança e as bolas que faltam a cada um. No fim de uma ronda, um anel à volta do bolim mostra que bolas pontuaram. Só lê o estado; nunca o muda.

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
    def __init__(self, stones: Sequence[Stone] = STONES) -> None:
        self.debug: bool = False  # debug mode, switched by a key in app.py
        self._stones: tuple[tuple[tuple[float, float], ...], ...] = tuple(
            tuple((stone.x + x, stone.y + y) for x, y in stone.polygon.points) for stone in stones
        )  # each stone's corners where it lies, worked out once

        for corners in self._stones:
            pygame.draw.polygon(surface, STONE_COLOUR, corners)
            pygame.draw.polygon(surface, STONE_EDGE_COLOUR, corners, STONE_EDGE_WIDTH)
```

- Os cantos de cada pedra no campo calculam-se uma vez, no construtor: as pedras nunca se mexem, e assim não se cria nenhum tuplo por frame.
- Cinzento por dentro e um contorno mais escuro, por baixo do bolim e das bolas.
- Recebe as pedras como a simulação (por omissão as do `stones.json`; [`stones.md`](stones.md)): não vêm no estado, porque nunca mudam.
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

- **Entre dois ticks** (Double Buffer do game loop, P4 p.23): o ecrã desenha até 120 FPS e a física corre a 60. Um frame a meio põe as bolas a meio do caminho entre os dois estados, com `alpha` entre 0 e 1.
- **Só depois de um tick de MOVING** os dois estados têm as mesmas bolas. Num lançamento aparece uma bola nova; numa ronda nova, o bolim salta para outro sítio. Nesses casos não há "a meio": desenha-se onde está o tick atual. Por isso, quando não interpola, o `zip` emparelha as bolas atuais consigo próprias.
- **Uma bola que sai do campo** muda o número de bolas: nesse tick também se desenha sem interpolar.
- O bolim fora do campo não se desenha.

**Problema:** cada fase mostra coisas diferentes: a mira na vez de lançar, o anel dos pontos no fim da ronda.

```python
        if aiming:
            self._draw_aim(surface, current)
        elif current.phase is Phase.ROUND_OVER:
            self._draw_point_ring(surface, jack, current.balls)
```

- A fase decide o que se acrescenta: a mira enquanto se aponta, o anel dos pontos no fim da ronda.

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
            pygame.draw.circle(surface, colour, landing_point(state.aim, state.charge), TARGET_RADIUS, TARGET_WIDTH)
```

- Uma linha de 60 px na cor de quem lança: diz para onde aponta.
- **A bola na mão**, no centro do círculo, desenhada por cima do início da linha, que parece sair dela. Lisa no lugar 0 e com o ponto no lugar 1: a vez lê-se pela forma e pelo lado da fila que tem uma bola a menos, e não só pela cor (acessibilidade: a cor nunca é o único sinal, Game Accessibility Guidelines, nível básico, https://gameaccessibilityguidelines.com/ensure-no-essential-information-is-conveyed-by-a-fixed-colour-alone/).
- O anel cai onde o `landing_point` da simulação diz: o desenho usa a mesma conta das regras, por isso nunca mente. No modo de debug (F3), o anel aparece sempre, mesmo sem carga.

### `_draw_point_ring`: o anel dos pontos

**Problema:** no fim da ronda, mostrar que bolas pontuaram.

```python
        holder = score_round(jack, balls)[0]
        if holder is None:
            return
        distances = [math.hypot(ball.x - jack.x, ball.y - jack.y) for ball in balls if ball.seat != holder]
        if distances:
            pygame.draw.circle(surface, POINT_RING_COLOUR, (jack.x, jack.y), min(distances), POINT_RING_WIDTH)
```

- Usa o `score_round` da simulação para saber quem tem o ponto: as regras ficam num só sítio.
- O raio é a distância da melhor bola de quem perdeu. As bolas do vencedor com o centro dentro do anel são os pontos.
- **Sem anel:** numa ronda nula (bolim fora, ou empate) e quando quem perdeu não tem bolas em jogo, porque aí contam todas as do vencedor.

## Porquê assim, e o que ficou de fora

- **Desenho por código, a partir das formas da física:** o que se vê é o tamanho das bolas nas regras. A arte não conta para a nota; as imagens em PNG ficam para o M4.
- **O anel dos pontos em vez de números:** mostra a regra (mais perto do que a melhor do outro), em vez de só o resultado. O placar já está no HUD.
- **Interpolar só depois de um tick de MOVING:** mais simples do que seguir cada bola por um número próprio, e os únicos saltos (lançar, ronda nova, bola fora) ficam certos.
- **Sem animação de lançamento nem som:** o som dos eventos (THROW, LAND, OUT) é do M4.

## Matéria usada

| Tópico | Slides | No código |
|---|---|---|
| Double Buffer e interpolação | P4 p.23 | as bolas e o bolim a meio entre dois ticks |
| Balística | ficha da UC | a sombra no chão e a bola acima dela; o anel de onde cai |
| Representação de artefactos multimédia | ficha da UC | formas desenhadas por código, sem imagens |
| Formas convexas | P6 p.10 | as pedras desenham-se com o polígono que a física testa |

## O que dizer na defesa

- "O desenho só lê o estado. Interpola as bolas entre dois ticks enquanto rolam, e não quando o número de bolas muda ou começa uma ronda."
- "No fim da ronda, um anel à volta do bolim passa pela melhor bola de quem perdeu: as bolas do vencedor lá dentro são os pontos. O anel usa o `score_round` das regras."

## Perguntas que o docente pode fazer

1. **Porque é que as bolas do lugar 1 têm um ponto?** Para quem não distingue as cores: a informação não pode estar só na cor.
2. **Porque não interpolam as bolas logo a seguir a um lançamento?** O estado anterior não tem a bola nova; não há "a meio". Desenha-se onde está.
3. **O desenho pode mudar o jogo?** Não: o estado é imutável, e o desenho só lê funções puras da simulação (`landing_point`, `score_round`).

Testes: [`tests/test_petanque_renderer.py`](../../../tests/test_petanque_renderer.md).
