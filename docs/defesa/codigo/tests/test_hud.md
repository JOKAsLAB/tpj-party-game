# `tests/test_hud.py`

**Em resumo:** estes testes desenham o HUD (o marcador e, no fim, quem ganhou) numa imagem preta fora do ecrã e comparam pixels. Cada número tem de aparecer do lado do seu jogador e deixar ver o que está por baixo. O resultado só aparece quando alguém ganhou, com a frase do lado certo, e o texto só se volta a desenhar quando o marcador muda. Numa partida em rede, a palavra «TU» aparece só por baixo do número deste PC, e o fim diz «GANHASTE» ou «PERDESTE». Quando o HUD ouve um golo, o número de quem marcou cresce e volta ao tamanho normal; os testes veem-no com um relógio que eles próprios avançam.

Os testes de `party/core/hud.py` ([explicação](../party/core/hud.md)). Comando: `python -m unittest tests.test_hud`, na raiz e com o `.venv` ativo ([bases: Testes com unittest](../../bases.md#testes-com-unittest)). São 17: 9 do marcador e do resultado (`HudTest`) e 8 do pulso do golo (`HudPulseTest`). Usam o pygame, mas sem janela: desenham numa `pygame.Surface` na memória.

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
def _frame(state: HockeyState, local_seat: int | None = None) -> pygame.Surface:
    surface = pygame.Surface((WIDTH, HEIGHT))  # black, so only the HUD is on it
    Hud(local_seat).draw(surface, state)
    return surface


def _pixels(surface: pygame.Surface, area: pygame.Rect) -> bytes:
    return pygame.image.tobytes(surface.subsurface(area), "RGB")


def _text_pixels(surface: pygame.Surface, area: pygame.Rect) -> int:
    return pygame.mask.from_threshold(surface.subsurface(area), TEXT_COLOUR, EXACT).count()
```

- `_frame` desenha o HUD de um estado numa imagem preta, sem o hóquei por baixo. Tudo o que não é preto é do HUD. Cada chamada cria um HUD novo, por isso cada frame começa do zero.
- O `local_seat` é o lugar do jogador deste PC numa partida em rede: 0 no anfitrião, que joga à esquerda, e 1 no convidado, que joga à direita. Por defeito é `None`, que quer dizer «contra a IA», e os testes antigos chamam `_frame(estado)` como antes.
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

### Numa sala: o «TU» e o resultado de quem joga neste PC

**Problema:** em rede, nada diz ao convidado que ele joga à direita, e «GANHA A DIREITA» obriga-o a pensar se a direita é ele. O HUD tem de marcar o número deste PC e dizer o resultado na pessoa de quem joga, e só em rede.

```python
    def test_in_a_room_the_word_you_sits_under_this_pcs_number_only(self) -> None:
        alone = _frame(START)  # against the AI: no word
        host, guest = _frame(START, local_seat=0), _frame(START, local_seat=1)
        self.assertNotEqual(_pixels(host, LEFT_TOP), _pixels(alone, LEFT_TOP))
        self.assertEqual(_pixels(host, RIGHT_TOP), _pixels(alone, RIGHT_TOP))
        self.assertNotEqual(_pixels(guest, RIGHT_TOP), _pixels(alone, RIGHT_TOP))
        self.assertEqual(_pixels(guest, LEFT_TOP), _pixels(alone, LEFT_TOP))

    def test_in_a_room_the_result_says_whether_this_pcs_player_won(self) -> None:
        self.assertEqual(result_text(Outcome.SEAT_0_WON, 0), YOU_WON)
        self.assertEqual(result_text(Outcome.SEAT_1_WON, 0), YOU_LOST)
        self.assertEqual(result_text(Outcome.SEAT_1_WON, 1), YOU_WON)
        self.assertEqual(result_text(Outcome.SEAT_0_WON, 1), YOU_LOST)
        self.assertEqual(result_text(Outcome.SEAT_1_WON, None), WINNER_TEXT[Outcome.SEAT_1_WON])  # against the AI

    def test_in_a_room_the_drawn_result_is_whether_this_pcs_player_won(self) -> None:
        score = (GOALS_TO_WIN, GOALS_TO_WIN)  # one score line for all, so only the first line differs
        left_won = replace(START, score=score, outcome=Outcome.SEAT_0_WON)
        right_won = replace(START, score=score, outcome=Outcome.SEAT_1_WON)
        host_won = _pixels(_frame(left_won, local_seat=0), MIDDLE)
        self.assertEqual(host_won, _pixels(_frame(right_won, local_seat=1), MIDDLE))  # both winners read the same
        self.assertNotEqual(host_won, _pixels(_frame(left_won, local_seat=1), MIDDLE))
        self.assertNotEqual(host_won, _pixels(_frame(left_won), MIDDLE))  # against the AI, the side's words

    def test_a_seat_that_does_not_exist_is_refused(self) -> None:
        with self.assertRaises(ValueError):
            Hud(local_seat=2)
```

- **O «TU» do lado certo:** o teste usa a mesma técnica do teste dos lados. Desenham-se três frames com o mesmo estado: contra a IA, no anfitrião e no convidado. A única diferença entre eles é o «TU». No anfitrião, só muda a metade esquerda da faixa de cima; no convidado, só a direita. Contra a IA, não há palavra, e o frame `alone` serve de referência para os outros dois.
- Porque importa: tal como os números, o «TU» diz de quem é pela posição e pela palavra, sem depender da cor dos tacos. É a resposta do HUD ao [UX] e ao [ACESSIBILIDADE] (ADR 0032).
- **O resultado na pessoa de quem joga:** o `result_text` é uma função à parte, fora da classe, e não precisa do pygame. Por isso testa-se só com valores, sem desenhar. As quatro combinações de quem ganhou e de que lugar é este PC dão «GANHASTE» ou «PERDESTE». Com `None`, contra a IA, a frase continua a ser a do lado («GANHA A DIREITA»), porque aí os dois jogadores estão no mesmo teclado e «ganhaste» não diria a qual.
- **O resultado desenhado:** o teste anterior prova a frase, mas não que o painel a usa. Este desenha o fim e compara a faixa do meio. O marcador é o mesmo em todos (um estado de teste não precisa de um marcador possível), por isso só a primeira linha pode mudar. O anfitrião que ganhou e o convidado que ganhou leem o mesmo, «GANHASTE»; o convidado que perdeu lê outra coisa; e contra a IA lê-se a frase do lado. Se o painel usasse o `WINNER_TEXT` em rede, os dois vencedores liam «GANHA A ESQUERDA» e «GANHA A DIREITA», e a primeira comparação falhava. Confirmámo-lo estragando o código de propósito, só na memória.
- **Um lugar que não existe:** o hóquei tem dois lugares, 0 e 1. Um `Hud(local_seat=2)` é um erro do programa e rebenta logo com `ValueError`, em vez de desenhar o «TU» do lado errado sem ninguém dar por isso. O `assertRaises` explica-se no [bases](../../bases.md#testes-com-unittest).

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

### O pulso do golo

**Problema:** quando o HUD ouve um golo (o evento `GOAL_SCORED`, [`events.md`](../party/core/events.md)), o número de quem marcou tem de crescer e voltar ao tamanho normal em 400 ms, e o do outro lado não pode mexer. O pulso conta tempo real, e um teste não pode esperar 400 ms nem depender da velocidade do PC.

```python
def _lit(surface: pygame.Surface, area: pygame.Rect) -> int:
    """How many pixels of `area` are not black: the see-through numbers blend, so none is TEXT_COLOUR."""
    return area.width * area.height - pygame.mask.from_threshold(surface.subsurface(area), (0, 0, 0), EXACT).count()


class HudPulseTest(unittest.TestCase):
    """The scorer's number grows and shrinks back when the HUD hears a goal (GOAL_SCORED)."""

    def setUp(self) -> None:
        self.clock_ns: int = 0
        self.hud: Hud = Hud(now=lambda: self.clock_ns)
        self.scored: HockeyState = replace(START, tick=1, score=(1, 0))  # the left seat scored
        self.still: pygame.Surface = self._draw()  # the frame with no pulse on

    def _draw(self) -> pygame.Surface:
        surface = pygame.Surface((WIDTH, HEIGHT))  # black, so only the HUD is on it
        self.hud.draw(surface, self.scored)
        return surface

    def _goal(self, seat: int = 0) -> None:
        self.hud.goal(pygame.event.Event(GOAL_SCORED, seat=seat, score=self.scored.score, tick=self.scored.tick))
```

- **`_lit` mede o tamanho do número** contando os píxeis que não são pretos numa zona. Os números são transparentes, por isso nenhum píxel tem a cor exata do texto; contar os que não são pretos é a forma de saber quanto espaço o número ocupa. Um número maior acende mais píxeis.
- **O relógio é do teste.** O HUD recebe `now=lambda: self.clock_ns`: uma função que devolve o valor de `self.clock_ns` no momento em que é chamada. O teste muda esse valor à mão e vê o pulso no momento exato que quer, sem esperar. Uma `lambda` é uma função sem nome, escrita numa linha ([bases: Funções](../../bases.md#funções)).
- `still` é o frame com o golo no marcador mas sem pulso: a referência para comparar. `_goal` entrega ao HUD o evento do golo de um lugar, por defeito o 0, como faria o `dispatch` ([`screens.md`](../party/screens.md)).

```python
    def test_at_the_goal_the_scorers_number_is_bigger_and_the_other_one_is_not(self) -> None:
        self._goal()
        peak = self._draw()
        self.assertGreater(_lit(peak, LEFT_TOP), _lit(self.still, LEFT_TOP))
        self.assertEqual(_pixels(peak, RIGHT_TOP), _pixels(self.still, RIGHT_TOP))

    def test_a_goal_of_the_right_seat_pulses_the_right_number_and_not_the_left_one(self) -> None:
        self.scored = replace(START, tick=2, score=(1, 1))
        self.still = self._draw()
        self._goal(seat=1)
        peak = self._draw()
        self.assertGreater(_lit(peak, RIGHT_TOP), _lit(self.still, RIGHT_TOP))
        self.assertEqual(_pixels(peak, LEFT_TOP), _pixels(self.still, LEFT_TOP))

    def test_the_pulse_shows_the_scorers_new_number_and_not_the_others(self) -> None:
        """The left seat scores with the right one on 0 or on 1, then from 0 to 1: only the left
        seat's points change what pulses."""
        peaks: list[bytes] = []
        for score in ((2, 0), (2, 1), (1, 0)):
            self.hud = Hud(now=lambda: self.clock_ns)
            self.scored = replace(START, tick=3, score=score)
            self._goal()
            peaks.append(_pixels(self._draw(), LEFT_TOP))
        self.assertEqual(peaks[0], peaks[1])
        self.assertNotEqual(peaks[0], peaks[2])

    def test_the_pulse_starts_when_the_goal_is_heard_and_not_at_the_clocks_zero(self) -> None:
        self.clock_ns = 10 * PULSE_NS  # the game has been running for a while
        self._goal()
        self.assertGreater(_lit(self._draw(), LEFT_TOP), _lit(self.still, LEFT_TOP))
        self.clock_ns += PULSE_NS
        self.assertEqual(_pixels(self._draw(), LEFT_TOP), _pixels(self.still, LEFT_TOP))

    def test_the_number_shrinks_back_as_the_pulse_goes_on(self) -> None:
        self._goal()
        peak = _lit(self._draw(), LEFT_TOP)
        self.clock_ns = PULSE_NS // 2
        halfway = _lit(self._draw(), LEFT_TOP)
        self.assertLess(halfway, peak)
        self.assertGreater(halfway, _lit(self.still, LEFT_TOP))

    def test_once_the_pulse_is_over_the_frame_is_as_with_no_goal(self) -> None:
        self._goal()
        self.clock_ns = PULSE_NS
        self.assertEqual(_pixels(self._draw(), LEFT_TOP), _pixels(self.still, LEFT_TOP))
```

- **No momento do golo**, o número da esquerda acende mais píxeis do que sem pulso, e a zona da direita fica igual, píxel a píxel. O pulso é só de quem marcou.
- **O golo da direita** faz o mesmo do outro lado: cresce o número da direita e a zona da esquerda não muda. Sem este teste, um HUD que pulsasse sempre o número da esquerda passava, porque o teste anterior só marca à esquerda.
- **O pulso mostra o número novo de quem marcou.** A esquerda marca três vezes, num HUD novo de cada vez: com 2 contra 0, com 2 contra 1 e com 1 contra 0. Os dois primeiros picos são iguais, píxel a píxel, porque o número da esquerda é o mesmo (2); o terceiro é diferente, porque é outro número (1). Assim, o pulso não depende dos pontos do outro lado, e um HUD que pulsasse o número errado (o do outro, ou o de antes do golo) falhava.
- **O pulso começa quando o golo se ouve.** O relógio já vai em 10 pulsos (o jogo corre há uns segundos) quando chega o golo. O número cresce na mesma, e um pulso depois volta ao normal. Um HUD que contasse o pulso desde o zero do relógio achava-o acabado e não mostrava nada; os testes de cima, que começam no zero, não davam por isso.
- **A meio do pulso** (200 ms), o número já é menor do que no pico e ainda maior do que o normal: está a voltar.
- **No fim** (400 ms), a zona é igual, píxel a píxel, à do frame sem pulso. Não fica nenhum resto do pulso no ecrã.

```python
    def test_the_sizes_are_rendered_at_the_goal_and_not_on_each_frame(self) -> None:
        self._goal()
        sizes = self.hud._pulse
        self.assertEqual(len(sizes), PULSE_STEPS)
        self.clock_ns = PULSE_NS // 3
        self._draw()
        self.assertIs(self.hud._pulse, sizes)

    def test_the_pulse_starts_at_its_peak_and_eases_back_to_the_numbers_size(self) -> None:
        self.assertEqual(pulse_scale(0.0), PULSE_PEAK)
        self.assertEqual(pulse_scale(1.0), 1.0)
        steps = [pulse_scale(step / PULSE_STEPS) for step in range(PULSE_STEPS + 1)]
        self.assertEqual(steps, sorted(steps, reverse=True))
        first_drop, last_drop = steps[0] - steps[1], steps[-2] - steps[-1]
        self.assertGreater(first_drop, last_drop)  # slower as it gets there: no jump at the end
```

- **Os tamanhos fazem-se no golo, e não em cada frame:** logo depois do golo há 12 imagens, e um frame a meio do pulso não as troca (`assertIs`: o mesmo tuplo). Lê o campo privado `_pulse` pela mesma razão do teste anterior: o reaproveitamento não se vê nos píxeis.
- **A curva:** começa no pico (1,5), acaba no tamanho normal (1), nunca sobe pelo caminho (a lista de tamanhos é igual a si própria ordenada do maior para o menor), e a primeira descida é maior do que a última. Isto é o *ease-out*: rápido no início, devagar no fim, para o número não dar um salto quando o pulso acaba.

## O que dizer na defesa

- "O HUD testa-se desenhando numa imagem preta e comparando zonas: quando um jogador marca, só muda a metade do ecrã dele, e o resultado só aparece quando alguém ganha."
- "O texto só se volta a desenhar quando o marcador muda. O pygame cria uma imagem nova a cada texto, e as regras do projeto não deixam criar objetos a cada frame no caminho quente."
- "Em rede, o «TU» marca o número de quem joga neste PC, e o fim diz «GANHASTE» ou «PERDESTE». A frase é uma função pura, por isso testa-se sem desenhar; o «TU» testa-se como os números, pela zona que muda."
- "O pulso testa-se com um relógio que o teste avança à mão: no golo o número cresce, a meio está a voltar, e aos 400 ms o ecrã é igual ao de sem golo."

## Perguntas que o docente pode fazer

1. **Como provam que o número está do lado certo sem ler o texto?** Comparam a zona de cada lado com a do frame de 0–0. Só muda a zona de quem marcou.
2. **Porque é que a imagem do teste é preta?** Para só lá estar o HUD. Tudo o que não é preto foi o HUD que desenhou.
3. **Porque não usam a cor para dizer de quem é o número?** Porque nem todos os jogadores distinguem as cores, e a posição funciona para todos. É uma regra de acessibilidade.
4. **Porque é que o teste lê um campo privado?** Porque o reaproveitamento não se vê nos pixels. Contar as chamadas ao `font.render` com um mock prendia o teste ainda mais ao código.
5. **Um HUD para os três minijogos?** Lê só o marcador e o resultado, que todos os estados têm no cabeçalho (ADR 0021), por isso o desenho serve qualquer minijogo. As frases do fim dizem os lados do hóquei; um empate, ou um minijogo sem lados, vai precisar das suas, e o teste das frases avisa. Os testes usam o estado do hóquei porque é o único minijogo que já existe.
6. **Como se testa que uma coisa é transparente?** Desenha-se sobre o preto e vê-se se o píxel mais claro fica abaixo da cor do texto. Opaco, o meio das letras teria a cor exata do texto.
7. **Porque é que o resultado em rede diz «GANHASTE» e não «GANHA A DIREITA»?** Porque cada PC tem um só jogador, e o convidado teria de se lembrar de que joga à direita. Contra a IA, os dois estão no mesmo teclado, e aí «ganhaste» não diria a qual; por isso a frase do lado fica. O teste cobre as quatro combinações e o caso contra a IA.
8. **Porque é que o `result_text` está fora da classe `Hud`?** Porque não precisa de nada do HUD: recebe o resultado e o lugar e devolve a frase. Fora da classe, testa-se sem pygame e sem desenhar.
9. **E um empate em rede?** Hoje nenhum minijogo empata. Quando a Pinta trouxer o empate (ADR 0021), o `result_text` precisa de um caso para ele, porque hoje tudo o que não é a vitória deste lugar dá «PERDESTE». O teste das frases do fim avisa para o `WINNER_TEXT`, mas não para esta função, por isso o caso entra com o empate, e o teste dele também.
10. **Como testam uma animação que dura 400 ms sem esperar?** O HUD recebe o relógio por parâmetro. O teste passa um que devolve um número que ele próprio muda, e desenha nos momentos que quer: 0, 200 e 400 ms. O teste corre em milissegundos e dá sempre o mesmo resultado, seja qual for a velocidade do PC.
11. **Como sabem que o número cresceu, se não leem o texto?** Contam os píxeis acesos na zona do número. Um número maior acende mais. Os números são transparentes, por isso conta-se tudo o que não é preto, e não a cor do texto.
12. **Como sabem que o número que pulsa é o certo, se não leem o texto?** Comparam picos entre si. O mesmo número de quem marcou dá o mesmo pico, seja qual for o número do outro lado; um número diferente dá outro pico. Não é preciso saber que imagem tem o «2»: basta que o pico só mude quando muda o número de quem marcou.
13. **Porque é que um teste começa com o relógio a meio?** Porque no jogo o relógio nunca está no zero quando há um golo. Se o HUD contasse o pulso desde o zero do relógio, e não desde o golo, os testes que começam no zero passavam e o jogo não mostrava pulso nenhum.
