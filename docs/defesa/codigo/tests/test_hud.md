# `tests/test_hud.py`

**Em resumo:** estes testes desenham o HUD (o marcador e, no fim, quem ganhou) numa imagem preta fora do ecrã e comparam pixels. Cada número tem de aparecer do lado do seu jogador e deixar ver o que está por baixo. O resultado só aparece quando alguém ganhou, com a frase do lado certo, e o texto só se volta a desenhar quando o marcador muda.

Os testes de `party/core/hud.py` ([explicação](../party/core/hud.md)). Comando: `python -m unittest tests.test_hud`, na raiz e com o `.venv` ativo ([bases: Testes com unittest](../../bases.md#testes-com-unittest)). São 5 testes. Usam o pygame, mas sem janela: desenham numa `pygame.Surface` na memória.

## O código, bloco a bloco

### Constantes: as zonas do ecrã

**Problema:** dizer onde olhar: a faixa de cima, partida ao meio, para o marcador, e uma faixa a meio do ecrã para o resultado.

```python
WIDTH: int = int(ARENA_WIDTH)
HEIGHT: int = int(ARENA_HEIGHT)
TOP_BAND: int = 80  # pixels from the top: the score fits in it
MIDDLE_BAND: int = 80  # pixels across the middle of the screen, where the result goes
LEFT_TOP: pygame.Rect = pygame.Rect(0, 0, WIDTH // 2, TOP_BAND)
RIGHT_TOP: pygame.Rect = pygame.Rect(WIDTH // 2, 0, WIDTH // 2, TOP_BAND)
MIDDLE: pygame.Rect = pygame.Rect(0, (HEIGHT - MIDDLE_BAND) // 2, WIDTH, MIDDLE_BAND)
EXACT: tuple[int, int, int, int] = (1, 1, 1, 255)  # a mask threshold that keeps only the exact colour
START: HockeyState = HockeySimulation().initial_state()
```

- O ecrã tem o tamanho da pista do hóquei, porque a janela é a pista.
- Um `pygame.Rect` é um retângulo: o canto de cima à esquerda, a largura e a altura. `LEFT_TOP` e `RIGHT_TOP` são as duas metades da faixa de cima, cortadas na linha do meio.
- `MIDDLE` é uma faixa com a largura toda, a meio da altura, onde o HUD põe o resultado.
- `EXACT` é o limiar da máscara, explicado no bloco seguinte.
- `START` é o estado inicial do hóquei. O HUD só lê o cabeçalho que todos os estados têm, com o marcador e o resultado (ADR 0021). Qualquer minijogo servia, e o hóquei é o único que já existe.

### Auxiliares: desenhar, recortar e contar

**Problema:** desenhar só o HUD, comparar a mesma zona de duas imagens e contar os pixels do texto numa zona.

```python
def _frame(state: HockeyState) -> pygame.Surface:
    surface = pygame.Surface((WIDTH, HEIGHT))  # black, so only the HUD is on it
    Hud().draw(surface, state)
    return surface


def _pixels(surface: pygame.Surface, area: pygame.Rect) -> bytes:
    return pygame.image.tobytes(surface.subsurface(area), "RGB")


def _text_pixels(surface: pygame.Surface, area: pygame.Rect) -> int:
    return pygame.mask.from_threshold(surface.subsurface(area), TEXT_COLOUR, EXACT).count()
```

- `_frame` desenha o HUD de um estado numa imagem preta, sem o hóquei por baixo. Tudo o que não é preto é do HUD. Cada chamada cria um HUD novo, por isso cada frame começa do zero.
- `_pixels` recorta uma zona e devolve os seus pixels em bytes, três por pixel (vermelho, verde, azul). Um `subsurface` é uma janela sobre a mesma imagem, sem a copiar. Duas zonas com os mesmos bytes são iguais pixel a pixel ([bases: Bytes e struct](../../bases.md#bytes-e-struct)).
- `_text_pixels` conta, numa zona, os pixels com a cor exata do texto. Serve o painel do fim, que é opaco; os números do marcador são transparentes e nunca têm a cor exata. Uma **máscara** é uma grelha de sim ou não, um por pixel. O `from_threshold` marca os pixels cuja cor difere da pedida, em cada canal, menos do que o limiar. Com o limiar 1, só a cor exata passa; com 0, não passava nenhum pixel. Confirmámos isto no pygame-ce 2.5.8.
- O texto é desenhado com as bordas suavizadas (antialiasing): na borda das letras, o branco mistura-se com o fundo, mas o meio de cada traço tem a cor exata. É esse meio que se conta.

### Cada número do seu lado, e o resultado só no fim

**Problema:** provar que a posição diz de quem é cada número, e que o resultado aparece quando alguém ganha e não antes.

```python
class HudTest(unittest.TestCase):
    def test_each_seats_number_sits_on_its_side_of_the_centre_line(self) -> None:
        even = _frame(START)
        left_scored = _frame(replace(START, score=(1, 0)))
        right_scored = _frame(replace(START, score=(0, 1)))
        self.assertNotEqual(_pixels(left_scored, LEFT_TOP), _pixels(even, LEFT_TOP))
        self.assertEqual(_pixels(left_scored, RIGHT_TOP), _pixels(even, RIGHT_TOP))
        self.assertNotEqual(_pixels(right_scored, RIGHT_TOP), _pixels(even, RIGHT_TOP))
        self.assertEqual(_pixels(right_scored, LEFT_TOP), _pixels(even, LEFT_TOP))

    def test_the_result_shows_only_once_a_seat_has_won(self) -> None:
        nearly = replace(START, score=(GOALS_TO_WIN - 1, 3))
        won = replace(START, score=(GOALS_TO_WIN, 3), outcome=Outcome.SEAT_0_WON)
        self.assertEqual(_text_pixels(_frame(nearly), MIDDLE), 0)
        self.assertGreater(_text_pixels(_frame(won), MIDDLE), 0)
```

- Os estados de teste fazem-se com `replace`, que copia o estado inicial e troca só os campos indicados ([bases: Dataclasses](../../bases.md#dataclasses)).
- **Os lados:** desenham-se três frames, com 0–0, 1–0 e 0–1. Quando marca a esquerda, só muda a metade esquerda da faixa de cima; quando marca a direita, só muda a direita. O teste não precisa de ler o texto: basta saber que zona mudou.
- Porque importa: os dois números são brancos. É a posição que diz de quem é cada um, e assim um jogador que não distinga as cores dos tacos lê o marcador na mesma.
- **O resultado:** a 4–3, com a partida a decorrer, não há texto a meio do ecrã. A 5–3, com a vitória da esquerda, há.

### As frases do fim e os números transparentes

**Problema:** cada fim de partida tem de ter a sua frase, a dizer o lado certo, e os números do marcador não podem tapar o disco quando ele passa por baixo.

```python
    def test_every_end_of_a_match_has_words_that_name_the_winning_side(self) -> None:
        self.assertEqual(set(WINNER_TEXT), {outcome for outcome in Outcome if outcome is not Outcome.PLAYING})
        self.assertIn("ESQUERDA", WINNER_TEXT[Outcome.SEAT_0_WON])  # seat 0 plays on the left
        self.assertIn("DIREITA", WINNER_TEXT[Outcome.SEAT_1_WON])

    def test_the_score_is_see_through_so_the_puck_shows_under_it(self) -> None:
        brightest = max(_pixels(_frame(START), LEFT_TOP))
        self.assertGreater(brightest, 0)  # the number is there
        self.assertLess(brightest, max(TEXT_COLOUR))  # but nowhere solid
```

- **Uma frase por fim:** o conjunto dos resultados com frase tem de ser igual ao dos resultados que não são "a jogar". Hoje são as duas vitórias. Quando a Pinta trouxer o empate (ADR 0021), este teste falha até alguém lhe dar uma frase, em vez de o jogo dar erro no fim de uma partida.
- **O lado certo:** a vitória do lugar 0 diz «ESQUERDA», e a do lugar 1 diz «DIREITA». Se as frases se trocassem, o teste apanhava-o.
- **Os números transparentes:** desenha-se o HUD sobre o preto e procura-se o píxel mais claro da metade esquerda da faixa de cima. Há número (o píxel mais claro não é preto), mas nenhum píxel chega ao branco do texto: com a opacidade `SCORE_ALPHA`, o branco mistura-se com o que está por baixo. Sobre o gelo, é isso que deixa ver o disco através dos números.

### O texto só se desenha quando muda

**Problema:** o pygame cria uma imagem nova sempre que desenha texto, e o marcador muda poucas vezes por partida. O teste confirma que o HUD reaproveita as imagens enquanto o marcador e o resultado não mudam.

```python
    def test_text_is_rendered_again_only_when_the_score_or_the_outcome_changes(self) -> None:
        hud = Hud()
        surface = pygame.Surface((WIDTH, HEIGHT))
        hud.draw(surface, START)
        numbers = hud._numbers
        hud.draw(surface, replace(START, tick=1))  # a later tick with the same score
        self.assertIs(hud._numbers, numbers)
        won = replace(START, tick=2, score=(GOALS_TO_WIN, 0), outcome=Outcome.SEAT_0_WON)
        hud.draw(surface, won)
        self.assertIsNot(hud._numbers, numbers)
        result = hud._result
        hud.draw(surface, replace(won, tick=3))  # the match is over, and the frames go on
        self.assertIs(hud._result, result)
```

- `_numbers` guarda as imagens dos dois números. Depois de um tick com o mesmo marcador, continua a ser o mesmo objeto. É isso que o `assertIs` verifica: o mesmo objeto, e não só um objeto igual.
- Com um marcador novo, aqui o da vitória, o HUD desenha os números outra vez, e `_numbers` passa a ser outro objeto.
- **O painel do fim também não se refaz.** Com a partida acabada, os frames continuam (o mundo parado desenha-se até alguém sair). Num frame seguinte, `_result` continua a ser o mesmo painel.
- O teste lê um campo privado (o `_` à frente do nome) porque o que se testa não se vê de fora: o ecrã fica igual com ou sem reaproveitamento. A alternativa era contar as chamadas ao `font.render` com um objeto falso (um mock), o que prendia o teste ainda mais ao código.

## O que dizer na defesa

- "O HUD testa-se desenhando numa imagem preta e comparando zonas: quando um jogador marca, só muda a metade do ecrã dele, e o resultado só aparece quando alguém ganha."
- "O texto só se volta a desenhar quando o marcador muda. O pygame cria uma imagem nova a cada texto, e as regras do projeto não deixam criar objetos a cada frame no caminho quente."

## Perguntas que o docente pode fazer

1. **Como provam que o número está do lado certo sem ler o texto?** Comparam a zona de cada lado com a do frame de 0–0. Só muda a zona de quem marcou.
2. **Porque é que a imagem do teste é preta?** Para só lá estar o HUD. Tudo o que não é preto foi o HUD que desenhou.
3. **Porque não usam a cor para dizer de quem é o número?** Porque nem todos os jogadores distinguem as cores, e a posição funciona para todos. É uma regra de acessibilidade.
4. **Porque é que o teste lê um campo privado?** Porque o reaproveitamento não se vê nos pixels. Contar as chamadas ao `font.render` com um mock prendia o teste ainda mais ao código.
5. **Um HUD para os três minijogos?** Lê só o marcador e o resultado, que todos os estados têm no cabeçalho (ADR 0021), por isso o desenho serve qualquer minijogo. As frases do fim dizem os lados do hóquei; um empate, ou um minijogo sem lados, vai precisar das suas, e o teste das frases avisa. Os testes usam o estado do hóquei porque é o único minijogo que já existe.
6. **Como se testa que uma coisa é transparente?** Desenha-se sobre o preto e vê-se se o píxel mais claro fica abaixo da cor do texto. Opaco, o meio das letras teria a cor exata do texto.
