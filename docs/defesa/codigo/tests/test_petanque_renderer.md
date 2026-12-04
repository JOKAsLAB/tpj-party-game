# `tests/test_petanque_renderer.py`

**Em resumo:** desenha estados da petanca numa superfície sem janela e lê a cor de píxeis escolhidos: o campo, o círculo, as pedras, o bolim, a sombra das bolas no ar, o ponto nas bolas do lugar 1, as bolas que faltam, a mira, o anel de onde cai, a interpolação, o anel dos pontos, as palavras «SEM PONTOS» e o ponto da carga cheia, com o contraste medido.

Os testes do desenho da petanca (`party/minigames/petanque/renderer.py`, [explicação](../party/minigames/petanque/renderer.md)). Comando: `python -m unittest tests.test_petanque_renderer`, na raiz e com o `.venv` ativo. São 19 testes.

## O código, bloco a bloco

### Ajudas

**Problema:** um teste de desenho precisa de um estado de partida, de um frame e de ler a cor de um ponto.

```python
def _frame(renderer: PetanqueRenderer, state: PetanqueState, previous: PetanqueState | None = None) -> pygame.Surface:
    surface = pygame.Surface((WIDTH, HEIGHT))
    renderer.draw(surface, state if previous is None else previous, state, HALFWAY)
    return surface
```

- Desenha numa `Surface` em memória, a meio caminho entre dois estados (`alpha` 0,5). Sem janela, corre em qualquer PC.
- `_rolling` e `_round_over` fazem estados na fase MOVING e ROUND_OVER, com bolas e bolim à escolha. `_spare` diz onde fica cada bola por lançar.

### Os testes

**Problema:** cada coisa desenhada prova-se com a cor de um píxel que só ela pinta.

```python
        self.assertEqual(_colour(frame, x, y), SHADOW_COLOUR)
        self.assertEqual(_colour(frame, x, y - z * BALL_LIFT), PLAYER_COLOURS[0])
```

- **Campo, círculo e bolim:** a cor da terra num sítio vazio, a do círculo no contorno, a do bolim no seu centro. O bolim fora não se desenha.
- **Pedras:** o centro de cada pedra do `stones.json` tem a cor da pedra; um desenho sem pedras (`stones=()`) tem lá a terra. Prova que o desenho usa as pedras que recebe.
- **Sombra:** uma bola a 60 de altura tem a sombra no chão e a bola 30 px acima.
- **O ponto:** a bola do lugar 1 tem o centro escuro e a borda azul; a do lugar 0 é lisa.
- **Bolas que faltam:** com (3, 1), três vermelhas à esquerda, uma com ponto à direita e terra no 2.º lugar da direita.
- **Bola na mão:** com cada lugar a apontar, o centro do círculo tem a bola dele (com o ponto no lugar 1) e a sua fila perde a última bola; a do outro fica. Na MOVING, o círculo está vazio. O teste das bolas que faltam usa a MOVING, para a bola na mão não se misturar com a fila.
- **Mira:** a linha tem a cor de quem lança, para os dois lugares.
- **Anel de onde cai:** com meia carga, o anel está no `landing_point`; sem carga, não está.
- **Interpolação:** a meio de dois ticks de MOVING, a bola e o bolim aparecem a meio caminho, e não onde o tick atual os tem. Logo depois de um lançamento, a bola nova aparece onde o tick atual a tem. Numa ronda nova, o bolim aparece logo no sítio novo, e não a meio caminho do sítio onde a ronda anterior o deixou.
- **Anel dos pontos:** passa pela melhor bola de quem perdeu (a 80), e não pela pior (a 150). Não há anel com o bolim fora, num empate, nem com quem perdeu sem bolas.
- **Debug:** com o F3 ligado, o frame muda (o anel de onde cai aparece sempre).

### Os sinais da carga cheia e da ronda sem pontos (#44)

**Problema:** o ponto e as palavras têm de aparecer só quando devem, e o ponto tem de se ver contra o que estiver por baixo.

```python
    def test_a_round_with_no_points_says_so_under_the_score(self) -> None:
        jack_x, jack_y = JACK
        cases = {
            "jack out": (_round_over((BallState(0, jack_x + 30.0, jack_y),), JackState(*JACK, in_play=False)), True),
            "tie": (_round_over((BallState(0, jack_x + 50.0, jack_y), BallState(1, jack_x - 50.0, jack_y))), True),
            "points": (_round_over((BallState(0, jack_x + 50.0, jack_y),)), False),
        }
        top = round(NO_POINTS_Y) - NO_POINTS_SIZE // 2
        for name, (state, says) in cases.items():
            with self.subTest(name):
                band = _frame(PetanqueRenderer(), state).subsurface(pygame.Rect(0, top, WIDTH, NO_POINTS_SIZE))
                colours = {band.get_at((x, y))[:3] for x in range(band.get_width()) for y in range(band.get_height())}
                self.assertEqual(NO_POINTS_COLOUR in colours, says)
```

- **As palavras:** não se sabe que píxel cada letra pinta, por isso o teste lê a faixa inteira onde o texto fica (`subsurface`, um pedaço do frame) e junta as cores num conjunto. Com o bolim fora ou num empate, a cor do texto está lá; com pontos, não está. No campo não há mais nada desta cor, por isso a cor prova o texto.

**Problema:** provar que as palavras ficam no meio e que se leem mesmo com uma bola ou o bolim por baixo.

```python
    def test_the_no_points_words_are_centred_on_a_dark_backdrop_that_hides_what_lies_under_them(self) -> None:
        middle = FIELD_WIDTH / 2
        side = 3 * BALL_RADIUS
        balls = (BallState(0, middle - side, NO_POINTS_Y), BallState(1, middle + side, NO_POINTS_Y))
        frame = _frame(PetanqueRenderer(), _round_over(balls, JackState(middle, NO_POINTS_Y)))
        top = round(NO_POINTS_Y) - NO_POINTS_SIZE // 2
        band = frame.subsurface(pygame.Rect(0, top, WIDTH, NO_POINTS_SIZE))
        lit = [x for x in range(WIDTH) for y in range(NO_POINTS_SIZE) if band.get_at((x, y))[:3] == NO_POINTS_COLOUR]
        self.assertAlmostEqual((min(lit) + max(lit)) / 2, middle, delta=CENTRING_SLACK)
        dark = [
            x for x in range(WIDTH) for y in range(NO_POINTS_SIZE)
            if band.get_at((x, y))[:3] == NO_POINTS_BACKDROP_COLOUR
        ]
        self.assertGreaterEqual(min(lit) - min(dark), NO_POINTS_PADDING)  # a margin of backdrop each side of the words
        self.assertGreaterEqual(max(dark) - max(lit), NO_POINTS_PADDING)
        reach = side + BALL_RADIUS
        under = band.subsurface(pygame.Rect(round(middle - reach), 0, round(2 * reach), NO_POINTS_SIZE))
        colours = {under.get_at((x, y))[:3] for x in range(under.get_width()) for y in range(under.get_height())}
        self.assertTrue(colours.isdisjoint({*PLAYER_COLOURS, DOT_COLOUR, JACK_COLOUR}))
        self.assertLessEqual({NO_POINTS_COLOUR, NO_POINTS_BACKDROP_COLOUR}, colours)
        self.assertGreaterEqual(contrast(NO_POINTS_COLOUR, NO_POINTS_BACKDROP_COLOUR), GRAPHICS_CONTRAST)
```

- **O que está por baixo:** um empate à volta do bolim, posto mesmo debaixo das palavras: o bolim no meio, uma bola de cada lado, à mesma distância. É uma ronda sem pontos com tudo o que pode tapar as letras ali.
- **No meio:** `lit` são as colunas com a cor do texto. O meio entre a primeira e a última tem de ser o meio do campo, com 2 px de folga (`CENTRING_SLACK`), porque o «S» do princípio e o do fim não deixam exatamente o mesmo espaço de lado. Sem isto, mudar o `FIELD_WIDTH / 2` por `/ 4` passava a suite.
- **A margem:** `dark` são as colunas com a cor do fundo. O fundo tem de começar pelo menos 12 px (`NO_POINTS_PADDING`) antes da primeira letra e acabar 12 px depois da última. Sem isto, tirar a margem passava a suite (a revisão por mutantes apanhou-o).
- **Nada por baixo aparece:** no pedaço onde estão as bolas e o bolim, nenhuma cor deles. O `isdisjoint` diz se dois conjuntos não têm nada em comum. Sem o fundo, a cor das bolas aparecia entre as letras, e o teste falhou antes de o fundo existir.
- **Contraste:** o texto contra o fundo, pela fórmula da WCAG ([`wcag.md`](wcag.md)): 18:1, muito acima dos 3:1.

**Problema:** o ponto que avisa que a carga está cheia pode cair sobre a terra, uma pedra, uma bola ou o bolim, e na bola azul um ponto só claro não chegava ao contraste pedido.

```python
    def test_the_full_charge_dot_stands_out_on_whatever_it_lies_on(self) -> None:
        state = replace(START_STATE, charge=CHARGE_MAX)
        x, y = landing_point(state.aim, CHARGE_MAX)
        frame = _frame(PetanqueRenderer(), state)
        light, dark = _colour(frame, x, y), _colour(frame, x + FULL_DOT_RADIUS, y)
        grounds = {
            "earth": FIELD_COLOUR, "stone": STONE_COLOUR, "left ball": PLAYER_COLOURS[0],
            "right ball": PLAYER_COLOURS[1], "jack": JACK_COLOUR,
        }
        for name, ground in grounds.items():
            with self.subTest(name):  # one of its two tones, at least, stands out
                self.assertGreaterEqual(max(contrast(light, ground), contrast(dark, ground)), GRAPHICS_CONTRAST)
```

- **O ponto:** o teste antes deste (`test_a_full_charge_puts_a_light_dot_rimmed_in_dark_in_the_target_ring`) prova onde está: com meia carga, e com 99% da carga, o meio do anel é terra; com a carga cheia, é claro, e 4 px ao lado, no aro, é escuro. Os 99% provam que o ponto espera pela carga cheia: sem esse caso, mudar o `>= CHARGE_MAX` para `>= 0.9 * CHARGE_MAX` passava a suite.
- **O contraste:** este lê as duas cores do ecrã, e não das constantes, para provar o que se desenha. Para cada fundo possível, pelo menos uma das duas tem de dar 3:1 (`contrast` e `GRAPHICS_CONTRAST`, de [`wcag.md`](wcag.md)). Com o claro sozinho, a bola azul falhava (2,8:1).

## Matéria usada

| Tópico | Slides | No teste |
|---|---|---|
| Double Buffer e interpolação | P4 p.23 | a bola a meio entre dois ticks |
| Balística | ficha da UC | a sombra e a bola acima dela |
| Representação de artefactos multimédia | ficha da UC | o ponto e as palavras, o par visual dos sons |

Fora dos slides: o contraste da WCAG 2.x, 1.4.11.

## O que dizer na defesa

- "O desenho testa-se a ler píxeis: cada coisa tem um píxel que só ela pinta. Assim, o teste prova que a sombra, a mira e o anel dos pontos estão onde as regras dizem."
- "O contraste do ponto da carga cheia mede-se no teste, com a fórmula da WCAG, contra a terra, a pedra, as duas bolas e o bolim."

## Perguntas que o docente pode fazer

1. **Como se testa um desenho sem ver o ecrã?** Desenha-se numa superfície em memória e compara-se a cor de píxeis escolhidos com a cor esperada.
2. **O que é que estes testes não apanham?** Se o jogo se percebe bem a jogar: tamanhos e legibilidade sentem-se a jogar. O contraste já se mede; o resto não.
3. **Como testam um texto sem saber onde ficam as letras?** Lê-se a faixa onde ele fica e procura-se a sua cor. Não prova que se lê bem; prova que aparece quando deve, e só então. Outro teste prova que fica no meio, com o fundo à volta, e que nada do que está por baixo aparece entre as letras.
