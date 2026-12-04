# `tests/test_hud.py`

**Em resumo:** estes testes desenham o HUD (o marcador e, no fim, quem ganhou) numa imagem preta fora do ecrã e comparam pixels. Cada número tem de aparecer do lado do seu jogador e deixar ver o que está por baixo. O resultado só aparece quando alguém ganhou, com a frase do lado certo, e o texto só se volta a desenhar quando o marcador muda. Numa partida em rede, a palavra «TU» aparece só por baixo do número deste PC, e o fim diz «GANHASTE» ou «PERDESTE». Outros testes confirmam com contas onde fica cada peça: os números, o «TU» e o resultado. Quando o HUD ouve um golo, o número de quem marcou cresce e volta ao tamanho normal; os testes veem-no com um relógio que eles próprios avançam. Por fim, a imagem de cada jogador fica ao lado do seu número, tão transparente como ele.

Os testes de `party/core/hud.py` ([explicação](../party/core/hud.md)). Comando: `python -m unittest tests.test_hud`, na raiz e com o `.venv` ativo ([bases: Testes com unittest](../../bases.md#testes-com-unittest)). São 33: 13 do marcador e do resultado (`HudTest`), 6 do sítio de cada peça (`HudPlacesTest`), 10 do pulso do golo (`HudPulseTest`) e 4 dos avatares (`HudAvatarTest`). Usam o pygame, mas sem janela: desenham numa `pygame.Surface` na memória.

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
- `START` é o estado inicial do hóquei. O HUD só lê o cabeçalho que todos os estados têm, com o marcador e o resultado (ADR 0021). Qualquer minijogo servia; o hóquei dá os golos, e o `SHARE_START` dos duplos dá o marcador em percentagem da Pinta ([`doubles.md`](doubles.md)). Por isso o `_frame` aceita qualquer `State`.

### Auxiliares: desenhar, recortar e contar

**Problema:** desenhar só o HUD, comparar a mesma zona de duas imagens e contar os pixels do texto numa zona.

```python
def _frame(state: State[Any], local_seat: int | None = None) -> pygame.Surface:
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

### O empate e a percentagem

**Problema:** a Pinta pode acabar empatada, e o seu marcador é uma percentagem. O HUD tem de ter palavras para o empate, as mesmas nos dois PCs, e tem de escrever «37%» e não «37».

```python
    def test_a_draw_reads_the_same_on_both_pcs_and_against_the_ai(self) -> None:
        self.assertEqual({result_text(Outcome.DRAW, seat) for seat in (0, 1, None)}, {DRAW_TEXT})

    def test_a_drawn_match_shows_its_result(self) -> None:
        drawn = replace(SHARE_START, tick=1, score=(40, 40), outcome=Outcome.DRAW)
        self.assertGreater(_text_pixels(_frame(drawn), MIDDLE), 0)

    def test_a_share_shows_with_its_percent_sign(self) -> None:
        self.assertEqual(score_text(37, ScoreKind.PERCENT), "37%")
        self.assertEqual(score_text(3, ScoreKind.POINTS), "3")
```

- **O empate lê-se igual** no anfitrião (lugar 0), no convidado (lugar 1) e contra a IA (`None`): o conjunto das três frases tem uma só, `DRAW_TEXT`. Sem o caso do empate no `result_text`, os dois PCs liam «PERDESTE».
- **O empate aparece**: o meio do ecrã tem texto quando a partida acaba empatada.
- **A percentagem tem «%»**, e os pontos não.
- O teste `test_every_end_of_a_match_has_words_that_name_the_winning_side` ganhou uma linha: o `WINNER_TEXT` do empate é o `DRAW_TEXT`. Foi este teste que falhou quando o `DRAW` entrou no `Outcome` sem frase.
- O `_frame` passou a aceitar o estado de qualquer minijogo (`State[Any]`), para receber o `ShareState` dos duplos.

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
        images = [number.image for number in hud.numbers]
        hud.draw(surface, replace(START, tick=1))  # a later tick with the same score
        self.assertTrue(all(number.image is image for number, image in zip(hud.numbers, images, strict=True)))
        won = replace(START, tick=2, score=(GOALS_TO_WIN, 0), outcome=Outcome.SEAT_0_WON)
        hud.draw(surface, won)
        self.assertIsNot(hud.numbers[0].image, images[0])
        result = hud.result
        hud.draw(surface, replace(won, tick=3))  # the match is over, and the frames go on
        self.assertIs(hud.result, result)
```

- O `hud.numbers` dá os dois nós dos números, e o `.image` de cada um é a imagem que ele desenha ([`hud.md`](../party/core/hud.md)). O teste guarda as duas imagens numa lista.
- Depois de um tick com o mesmo marcador, cada número continua com a mesma imagem. É isso que o `is` verifica: o mesmo objeto, e não só um objeto igual. O `zip` junta cada nó à imagem que tinha, e o `strict=True` dá erro se as duas listas tiverem tamanhos diferentes.
- Com um marcador novo, aqui o da vitória, o HUD desenha os números outra vez, e o da esquerda passa a ter outra imagem.
- **O painel do fim também não se refaz.** Com a partida acabada, os frames continuam (o mundo parado desenha-se até alguém sair). Num frame seguinte, o `hud.result` continua a ser o mesmo nó.
- O teste lê propriedades públicas, só de leitura, que o HUD dá para isto e para os testes dos sítios. O que se testa não se vê nos píxeis: o ecrã fica igual com ou sem reaproveitamento. A alternativa era contar as chamadas ao `font.render` com um objeto falso (um mock), o que prendia o teste ao código. Antes da árvore, este teste lia os campos privados `_numbers` e `_result`.

**Problema:** contra a IA, um só HUD serve os três minijogos ([`app.md`](../party/app.md)). A Pinta e o hóquei começam os dois a 0-0 e a decorrer, por isso só o tipo de marcador diz ao HUD que tem de voltar a escrever os números: o «0» com que nasce passa a «0%» na Pinta, e volta a «0» no hóquei (#127).

```python
    def test_a_new_kind_of_score_alone_renders_the_numbers_again(self) -> None:
        """One HUD serves every minigame against the AI. The Pinta and the hockey both start at 0-0
        and playing, so only the kind of score tells the numbers to change: from the "0" the HUD
        is made with to "0%", and back to "0"."""
        hud = Hud()
        pinta, hockey = pygame.Surface((WIDTH, HEIGHT)), pygame.Surface((WIDTH, HEIGHT))
        hud.draw(pinta, SHARE_START)
        hud.draw(hockey, START)
        whole = hockey.get_rect()
        fresh = _pixels(_frame(START), whole)
        self.assertNotEqual(_pixels(pinta, whole), fresh)
        self.assertEqual(_pixels(hockey, whole), fresh)
```

- **O mesmo HUD desenha duas partidas:** primeiro o `SHARE_START`, o estado de teste em percentagem ([`doubles.md`](doubles.md)), e depois o início do hóquei, cada um na sua imagem preta. Os dois estão a 0-0 e a decorrer: o marcador e o resultado não mudam, só o tipo.
- **`fresh`** é o ecrã inteiro de um HUD novo no início do hóquei, com «0» e «0». É a referência para as duas asserções.
- **Primeira asserção:** a Pinta não pode ficar igual ao HUD novo, porque tem de mostrar «0%». É a que apanha o problema: tirando do `draw` a condição do tipo (`kind is not self._score_kind`, [`hud.md`](../party/core/hud.md#draw-por-cima-do-frame)), o teste falha aqui, e só ele falha nos 33 do ficheiro.
- **Segunda asserção:** no hóquei, o ecrã volta a ser igual ao de um HUD novo, píxel a píxel. É o caso que a revisão da #109 descreveu: uma partida da Pinta, pausa, menu e hóquei, com os números a ler «0%» até ao primeiro golo.
- Compara-se o ecrã inteiro, e não só a faixa de cima, para um resto da Pinta noutro sítio também contar.

### Onde fica cada peça: `HudPlacesTest`

**Problema:** cada peça do HUD é um nó da árvore da interface, posto em relação ao seu pai (P9 p.16). Os testes de píxeis dizem de que lado está cada coisa, mas não o sítio exato. Estes confirmam o sítio no ecrã com contas escritas no teste.

```python
    def test_the_numbers_sit_a_gap_away_from_each_side_of_the_centre_line_at_the_top(self) -> None:
        hud = Hud()
        hud.draw(self.surface, replace(START, score=(10, 3)))
        left, right = hud.numbers
        self.assertEqual(left.global_position, (WIDTH // 2 - SCORE_GAP - left.size[0], SCORE_TOP))
        self.assertEqual(right.global_position, (WIDTH // 2 + SCORE_GAP, SCORE_TOP))

    def test_tu_is_centred_under_this_pcs_number_on_either_side(self) -> None:
        for seat in (0, 1):  # seat 0 plays on the left, seat 1 on the right
            hud = Hud(local_seat=seat)
            hud.draw(self.surface, START)
            you, number = hud.you, hud.numbers[seat]
            if you is None:
                self.fail("a room's HUD shows TU")
            x, y = number.global_position
            self.assertEqual(you.global_position, (x + (number.size[0] - you.size[0]) // 2, y + number.size[1]))

    def test_a_wider_number_takes_tu_along_because_tu_hangs_from_its_side(self) -> None:
        hud = Hud(local_seat=0)
        hud.draw(self.surface, START)
        you = hud.you
        if you is None:
            self.fail("a room's HUD shows TU")
        before = you.global_position[0]
        hud.draw(self.surface, replace(START, score=(10, 0)))
        number = hud.numbers[0]
        self.assertLess(you.global_position[0], before)  # the left number grew to the left, and TU with it
        self.assertEqual(you.global_position[0], number.global_position[0] + (number.size[0] - you.size[0]) // 2)
```

- **Os números:** o da esquerda acaba uma folga (`SCORE_GAP`) antes da linha do meio, por isso começa na largura dele mais a folga à esquerda do meio; o da direita começa uma folga depois. Os dois ficam a `SCORE_TOP` do topo. O marcador 10 contra 3 dá números de larguras diferentes, para o teste apanhar uma conta que usasse a largura do número errado.
- O `global_position` é a soma dos deslocamentos desde a raiz ([`node.md`](../party/ui/node.md)). O teste não o usa para calcular o esperado: escreve a conta com o tamanho do ecrã e as constantes.
- **O «TU» centrado por baixo do número deste PC**, nos dois lugares: começa onde começa o número, mais metade do que sobra, e fica logo abaixo dele. O `self.fail` só corre se o HUD de uma sala não tivesse «TU». Serve também para o Pyright saber que, depois do `if`, o `you` não é `None`.
- **Um número mais largo leva o «TU» com ele.** De 0 para 10, o número da esquerda cresce para a esquerda, porque acaba sempre a uma folga do meio. O «TU» é filho do lado, que o HUD volta a pôr no sítio quando o número muda de largura, e por isso vai junto e fica centrado. É a vantagem da árvore: mexe-se no pai, e os filhos seguem.
- Os outros dois testes: o resultado fica centrado no ecrã; e, com a partida a decorrer e contra a IA, não há resultado nem «TU» (as duas propriedades dão `None`).

**Problema:** a revanche usa o mesmo HUD, e o painel da partida anterior tem de sair, senão aparecia na partida nova.

```python
    def test_a_rematch_takes_the_result_of_the_match_before_away(self) -> None:
        """The same HUD lives on into the rematch, so the result must leave its tree."""
        hud = Hud()
        hud.draw(self.surface, replace(START, score=(GOALS_TO_WIN, 0), outcome=Outcome.SEAT_0_WON))
        rematch = pygame.Surface((WIDTH, HEIGHT))
        hud.draw(rematch, START)
        self.assertIsNone(hud.result)
        whole = rematch.get_rect()
        self.assertEqual(_pixels(rematch, whole), _pixels(_frame(START), whole))  # as a new HUD draws it
```

- **A revanche tira o resultado.** O jogo usa o mesmo HUD na revanche, por isso o painel do fim tem de sair da árvore quando a partida nova começa. O teste desenha a vitória e depois o estado inicial, com o mesmo HUD. O `result` volta a `None`, e o frame é igual, píxel a píxel, ao de um HUD novo (o `_frame`). Sem o `remove` no `_show_result`, o `result` voltava a `None` na mesma, mas o painel ficava pendurado na raiz e continuava a desenhar-se: é a comparação dos píxeis que o apanha.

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

**Problema:** ao marcar um golo, só o número de quem marcou dá um pulso, que mostra o número novo e acaba sem deixar rasto.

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

**Problema:** num marcador em percentagem, o da Pinta, o pulso tem de escrever «37%», como o número parado, e não «37» (#109).

```python
    def test_a_shares_pulse_keeps_its_percent_sign(self) -> None:
        """37 pulses once as goals and once as a share, the Pinta's score: the share's pulse keeps
        its percent sign, so it is the wider of the two, and at its peak it is wider than the "37%"
        it stands in for, as every pulse is wider than its number."""
        surface = pygame.Surface((WIDTH, HEIGHT))
        widths: list[tuple[int, int]] = []  # each HUD's pulse at its peak and the number it stands in for
        for scored in (replace(START, tick=1, score=(37, 0)), replace(SHARE_START, tick=1, score=(37, 0))):
            hud = Hud(now=lambda: self.clock_ns)
            hud.draw(surface, scored)  # the frame of the goal comes before its event, as in the game
            hud.goal(pygame.event.Event(GOAL_SCORED, seat=0, score=scored.score, tick=scored.tick))
            hud.draw(surface, scored)
            widths.append((hud.glows[0].size[0], hud.numbers[0].size[0]))
        (goals_pulse, _), (share_pulse, share_number) = widths
        self.assertGreater(share_pulse, goals_pulse)
        self.assertGreater(share_pulse, share_number)
```

- **Os mesmos 37 pontos, duas vezes:** primeiro num estado do hóquei, que conta golos, depois no `SHARE_START`, o estado de teste cujo marcador é uma percentagem ([`doubles.md`](doubles.md)). Cada um tem o seu HUD novo. O relógio fica no zero, por isso o segundo `draw` mostra o pulso no pico.
- **Primeiro um frame, depois o golo.** O HUD só sabe que o marcador é uma percentagem quando o `draw` lê o estado. No jogo é sempre assim: o golo vai para a fila e chega no frame seguinte, depois de o frame do golo já estar desenhado ([`events.md`](../party/core/events.md)).
- **O que se compara são larguras**, lidas dos nós pelas propriedades `glows` e `numbers`. Não é preciso ler o texto: o «%» acrescenta largura.
- **Primeira asserção:** o pulso da percentagem é mais largo do que o dos golos. Antes da correção, os dois escreviam «37», e o teste falhou com 82 contra 82 px.
- **Segunda asserção:** no pico, o pulso é mais largo do que o «37%» parado que ele substitui, como todos os pulsos. Com o bug não era: o «37» do pico (82 px) ficava mais estreito do que o «37%» (98 px), e o jogador via o «%» desaparecer durante o pulso.
- **`(goals_pulse, _), (share_pulse, share_number) = widths`** desfaz a lista de pares numa linha; o `_` diz que a largura do número do hóquei não interessa ([bases: Variáveis e type hints](../../bases.md#variáveis-e-type-hints)).
- Este teste não usa o `_draw` nem o `_goal` da classe: o `_draw` desenha o `self.scored` e o `_goal` entrega o golo dele, e o `self.scored` está tipado como `HockeyState`, onde um estado em percentagem não cabe. Escreve os dois passos à mão, com o estado de cada volta.

**Problema:** o pulso tem de ocupar o lugar do número, que fica escondido, centrado nele, e o «TU» tem de ficar por cima do pulso.

```python
    def test_mid_pulse_the_pulse_is_centred_on_the_hidden_number_and_tu_stays_on_top(self) -> None:
        self.hud = Hud(local_seat=0, now=lambda: self.clock_ns)
        self._goal()
        self.clock_ns = PULSE_NS // 2
        self._draw()
        number, glow, you = self.hud.numbers[0], self.hud.glows[0], self.hud.you
        side = number.parent
        if you is None or side is None:
            self.fail("a room's HUD shows TU, and a number hangs from its side")
        self.assertFalse(number.visible)  # the pulse shows in its place, not over it
        self.assertTrue(glow.visible)
        self.assertFalse(self.hud.glows[1].visible)
        x, y = number.global_position
        width, height = number.size
        self.assertEqual(glow.global_position, (x + (width - glow.size[0]) // 2, y + (height - glow.size[1]) // 2))
        self.assertIs(you.parent, side)
        self.assertIs(side.children[-1], you)  # drawn last, so over the pulse
```

- **O pulso na árvore** ([`hud.md`](../party/core/hud.md)): a meio do pulso, num HUD de sala com o «TU» à esquerda. Os testes de píxeis de cima veem que o número cresce, mas não onde fica a imagem maior, nem o que fica por cima de quê.
- **Em vez do número, e não por cima dele:** o número da esquerda está escondido e o pulso dele visível; o pulso da direita continua escondido. Se o número ficasse visível, as letras pequenas viam-se através das grandes, porque as duas são transparentes.
- **Centrado no número:** o pulso começa onde começa o número, menos metade do que tem a mais, em cada eixo. A conta está escrita no teste.
- **O «TU» por cima do pulso:** o «TU» é filho do mesmo lado e o último filho, por isso desenha-se depois do pulso e fica por cima dele (o algoritmo do pintor, [`node.md`](../party/ui/node.md)).

**Problema:** fazer os tamanhos do pulso em cada frame custava tempo sem necessidade, e o pulso tem de começar no pico e descer depressa no início e devagar no fim.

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

- **Os tamanhos fazem-se no golo, e não em cada frame:** logo depois do golo há 12 imagens, e um frame a meio do pulso não as troca (`assertIs`: o mesmo tuplo). Lê o campo privado `_pulse` (o `_` à frente do nome diz que é só da classe), porque o reaproveitamento não se vê nos píxeis e o HUD não dá uma propriedade para estas imagens.
- **A curva:** começa no pico (1,5), acaba no tamanho normal (1), nunca sobe pelo caminho (a lista de tamanhos é igual a si própria ordenada do maior para o menor), e a primeira descida é maior do que a última. Isto é o *ease-out*: rápido no início, devagar no fim, para o número não dar um salto quando o pulso acaba.

### Os avatares: `HudAvatarTest`

**Problema:** o HUD pede a imagem de cada jogador ao serviço de imagens (ADR 0060). É preciso provar que cada uma fica ao lado do número certo, que acompanha o número quando ele alarga, que é tão transparente como ele, e que sem imagens o HUD continua a funcionar.

```python
class HudAvatarTest(unittest.TestCase):
    """Each player's avatar beside its number (ADR 0060), with the stub's pictures: seat 0's green,
    seat 1's blue."""

    def setUp(self) -> None:
        self.images = StubImages((WIDTH, HEIGHT))
        services.provide_images(self.images)
        self.addCleanup(services.provide_images, None)  # the null service back, for the tests after
        self.surface = pygame.Surface((WIDTH, HEIGHT))
```

- **As imagens de mentira** ([`doubles.md`](doubles.md#as-imagens-de-mentira-stubimages)): quadrados de 48 px, verde no lugar 0 e azul no lugar 1. O teste dá-as ao locator antes de criar o HUD, porque o HUD pede os avatares ao ser criado.
- **O `addCleanup` devolve o serviço nulo** no fim de cada teste, passe ou falhe. Sem isso, os testes seguintes, deste ficheiro ou de outro, desenhavam com as imagens de mentira (Service Locator, P4 p.36; [`services.md`](../party/core/services.md)).

**Problema:** cada avatar tem de ficar ao lado do seu número, do lado e à altura certos, e ser o do seu jogador.

```python
    def test_each_seats_avatar_sits_a_gap_outside_its_number_centred_on_its_height(self) -> None:
        hud = Hud()
        hud.draw(self.surface, replace(START, score=(10, 3)))
        (left_avatar, right_avatar), (left, right) = hud.avatars, hud.numbers
        x, y = left.global_position
        left_place = (x - AVATAR_GAP - left_avatar.size[0], y + (left.size[1] - left_avatar.size[1]) // 2)
        self.assertEqual(left_avatar.global_position, left_place)
        x, y = right.global_position
        right_place = (x + right.size[0] + AVATAR_GAP, y + (right.size[1] - right_avatar.size[1]) // 2)
        self.assertEqual(right_avatar.global_position, right_place)
        for avatar, channel in ((left_avatar, 1), (right_avatar, 2)):  # green on the left, blue on the right
            x, y = avatar.global_position
            middle = self.surface.get_at((x + avatar.size[0] // 2, y + avatar.size[1] // 2))
            self.assertGreater(middle[channel], 0)
```

- **O sítio, por conta escrita à mão:** o avatar da esquerda fica à esquerda do número, a `AVATAR_GAP` píxeis dele; o da direita, à direita. Os dois ficam centrados na altura do número: o topo do número mais metade do que o número tem a mais.
- **O placar 10–3** dá números de larguras diferentes, para a conta não acertar por acaso com dois números iguais.
- **A cor, no ecrã:** o píxel do meio de cada avatar tem verde à esquerda (canal 1) e azul à direita (canal 2). O sítio sozinho não chegava: um HUD que trocasse os avatares de lado passava a conta. Com a cor, o teste vê que cada imagem é a do seu jogador.

**Problema:** o número da direita alarga para fora, e o avatar, que está para lá dele, tem de o acompanhar.

```python
    def test_a_wider_number_on_the_right_takes_its_avatar_along(self) -> None:
        hud = Hud()
        hud.draw(self.surface, START)
        before = hud.avatars[1].global_position[0]
        narrow = hud.numbers[1].size[0]
        hud.draw(self.surface, replace(START, score=(0, 10)))
        self.assertEqual(hud.avatars[1].global_position[0] - before, hud.numbers[1].size[0] - narrow)
```

- **À direita, o número cresce para fora:** de 0 para 10, o número da direita alarga, e o avatar, que está para lá dele, tem de se afastar exatamente o que o número alargou.
- **Porque só a direita:** do lado esquerdo, o avatar é filho do lado, e o lado inteiro já recua quando o número alarga (a linha do `_sides[LEFT_SIDE]` no `_place`). O avatar vai com ele sem conta própria, como num scene graph (P9 p.16). À direita, o lado fica no sítio, e é a conta do avatar que tem de usar a largura nova. O teste cobre o lado onde o erro podia estar: quando o texto muda, o HUD esquece o `_placed_for` e volta a correr o `_place` ([`hud.md`](../party/core/hud.md)).

**Problema:** os avatares não podem tapar o jogo, e torná-los transparentes não pode mudar a imagem que o serviço partilha com os outros.

```python
    def test_the_avatars_are_see_through_as_the_numbers_and_the_services_pictures_stay_as_they_were(self) -> None:
        hud = Hud()
        for avatar in hud.avatars:
            self.assertEqual(avatar.image.get_alpha(), SCORE_ALPHA)
        for picture in self.images.avatars:
            self.assertIn(picture.get_alpha(), (None, 255))
```

- **Tão transparente como os números:** o alfa da superfície de cada avatar é o `SCORE_ALPHA`, o mesmo dos números, para o HUD não tapar o jogo (transparência, ficha da UC).
- **A imagem do serviço não muda:** o HUD faz uma cópia antes de lhe mudar o alfa. Sem a cópia, mudava a imagem partilhada, e o próximo a pedi-la ao serviço recebia-a já meio transparente. O `get_alpha` de uma superfície a que nunca se deu alfa devolve `None` ou 255, conforme o formato, e o teste aceita os dois.

**Problema:** sem imagens carregadas, o HUD tem de funcionar sem avatares, como antes.

```python
    def test_with_no_pictures_the_hud_has_no_avatars(self) -> None:
        services.provide_images(None)
        self.assertEqual(Hud().avatars, ())
```

- **Sem imagens, sem avatares:** com o serviço nulo, o HUD não tem nós de avatar, e o resto funciona como antes. É o caminho de todos os outros testes deste ficheiro, que correm com o serviço nulo.

## Matéria usada

| Tópico | Slides | Nos testes |
|---|---|---|
| Scene graph | P9 p.16 | `HudPlacesTest` lê a posição no ecrã de cada nó e compara-a com contas à mão; o «TU» acompanha o número que cresce |
| Observer e handler | P4 pp.12–14; P7 p.3 | `HudPulseTest` entrega um `GOAL_SCORED` ao handler `goal` e vê o número de quem marcou crescer |
| Evento, comando e estado | P7 p.4 | o marcador e o resultado leem-se do estado; o golo chega como evento |
| Service Locator | P4 pp.36–37 | `HudAvatarTest` dá ao `services` imagens de mentira, ou o serviço nulo |
| Transparência | ficha da UC | os números e os avatares nunca têm a cor exata do texto, e a imagem do serviço fica opaca |

Fora dos slides: o `unittest`, as máscaras do pygame para contar píxeis, o relógio que o teste avança à mão, a informação dada pela posição e não pela cor (acessibilidade).

## O que dizer na defesa

- "O HUD testa-se desenhando numa imagem preta e comparando zonas: quando um jogador marca, só muda a metade do ecrã dele, e o resultado só aparece quando alguém ganha."
- "O texto só se volta a desenhar quando o marcador muda. O pygame cria uma imagem nova a cada texto, e as regras do projeto não deixam criar objetos a cada frame no caminho quente."
- "Em rede, o «TU» marca o número de quem joga neste PC, e o fim diz «GANHASTE» ou «PERDESTE». A frase é uma função pura, por isso testa-se sem desenhar; o «TU» testa-se como os números, pela zona que muda."
- "O pulso testa-se com um relógio que o teste avança à mão: no golo o número cresce, a meio está a voltar, e aos 400 ms o ecrã é igual ao de sem golo."
- "Cada peça do HUD é um nó do scene graph (P9 p.16). Os testes leem a posição no ecrã de cada nó e comparam-na com contas escritas à mão. Quando o número cresce, o «TU» vai com ele, porque é filho do mesmo lado."
- "Os avatares testam-se com imagens de mentira, uma cor por jogador: o teste confere o sítio com uma conta e o dono pela cor do píxel. A imagem do serviço não muda, porque o HUD faz a sua cópia antes de a tornar transparente."

## Perguntas que o docente pode fazer

1. **Como provam que o número está do lado certo sem ler o texto?** Comparam a zona de cada lado com a do frame de 0–0. Só muda a zona de quem marcou.
2. **Porque é que a imagem do teste é preta?** Para só lá estar o HUD. Tudo o que não é preto foi o HUD que desenhou.
3. **Porque não usam a cor para dizer de quem é o número?** Porque nem todos os jogadores distinguem as cores, e a posição funciona para todos. É uma regra de acessibilidade.
4. **Porque é que um teste lê um campo privado?** Só o dos tamanhos do pulso lê o `_pulse`, porque o reaproveitamento não se vê nos píxeis. Contar as chamadas ao `font.render` com um mock prendia o teste ainda mais ao código. O teste do texto já não precisa: lê os nós pelas propriedades `numbers` e `result`, que o HUD passou a dar com a árvore.
5. **Um HUD para os três minijogos?** Lê só o marcador e o resultado, que todos os estados têm no cabeçalho (ADR 0021), por isso o desenho serve qualquer minijogo. As frases do fim dizem os lados, e o empate tem a sua, o `DRAW_TEXT`. Os testes usam o estado do hóquei, e o `SHARE_START` para a percentagem da Pinta.
6. **Como se testa que uma coisa é transparente?** Desenha-se sobre o preto e vê-se se o píxel mais claro fica abaixo da cor do texto. Opaco, o meio das letras teria a cor exata do texto.
7. **Porque é que o resultado em rede diz «GANHASTE» e não «GANHA A DIREITA»?** Porque cada PC tem um só jogador, e o convidado teria de se lembrar de que joga à direita. Contra a IA, os dois estão no mesmo teclado, e aí «ganhaste» não diria a qual; por isso a frase do lado fica. O teste cobre as quatro combinações e o caso contra a IA.
8. **Porque é que o `result_text` está fora da classe `Hud`?** Porque não precisa de nada do HUD: recebe o resultado e o lugar e devolve a frase. Fora da classe, testa-se sem pygame e sem desenhar.
9. **E um empate em rede?** A Pinta pode empatar, e o `result_text` dá o `DRAW_TEXT` nos dois PCs e contra a IA, antes de olhar para o lugar. Sem esse caso, tudo o que não fosse a vitória deste lugar dava «PERDESTE». O teste `test_a_draw_reads_the_same_on_both_pcs_and_against_the_ai` prova-o.
10. **Como testam uma animação que dura 400 ms sem esperar?** O HUD recebe o relógio por parâmetro. O teste passa um que devolve um número que ele próprio muda, e desenha nos momentos que quer: 0, 200 e 400 ms. O teste corre em milissegundos e dá sempre o mesmo resultado, seja qual for a velocidade do PC.
11. **Como sabem que o número cresceu, se não leem o texto?** Contam os píxeis acesos na zona do número. Um número maior acende mais. Os números são transparentes, por isso conta-se tudo o que não é preto, e não a cor do texto.
12. **Como sabem que o número que pulsa é o certo, se não leem o texto?** Comparam picos entre si. O mesmo número de quem marcou dá o mesmo pico, seja qual for o número do outro lado; um número diferente dá outro pico. Não é preciso saber que imagem tem o «2»: basta que o pico só mude quando muda o número de quem marcou.
13. **Como provam que a Pinta pulsa com o «%», se a Pinta não publica golos?** O teste entrega o golo ao HUD à mão, com um estado de teste em percentagem. Prende o HUD sozinho: no dia em que um minijogo de percentagem publicar golos, o pulso já está certo. Antes da correção, o teste falhava com dois pulsos de 82 px; foi escrito primeiro, como manda a regra dos bugs.
14. **Porque é que um teste começa com o relógio a meio?** Porque no jogo o relógio nunca está no zero quando há um golo. Se o HUD contasse o pulso desde o zero do relógio, e não desde o golo, os testes que começam no zero passavam e o jogo não mostrava pulso nenhum.
15. **Se já há testes de píxeis, para que servem os dos sítios?** Os de píxeis dizem de que lado ficou cada coisa, mas não o sítio exato: um «TU» 3 píxeis ao lado passava. Os dos sítios leem a posição de cada nó e comparam-na com a conta.
16. **Porque é que o teste dos avatares lê a cor de um píxel, se já confere o sítio?** Porque o sítio não diz que imagem lá está. Um HUD que trocasse os avatares de lado acertava nas contas. As imagens de mentira têm uma cor por jogador, e o píxel do meio diz qual é.
17. **Porque é que o HUD copia a imagem antes de lhe mudar a transparência?** Porque a imagem é do serviço, e outros podem pedi-la. Mudar-lhe o alfa mudava-a para todos. O teste confere as duas coisas: o avatar do HUD tem o `SCORE_ALPHA`, e a imagem do serviço continua opaca.
18. **Os outros testes do HUD não ficam com as imagens de mentira?** Não. O `addCleanup` devolve o serviço nulo no fim de cada teste dos avatares, mesmo quando falha. Os outros correm sem avatares, como antes da #49.
19. **Como sabem que o teste do tipo de marcador prova alguma coisa, se passou à primeira?** Tirámos do `draw` a condição que ele protege e corremos os testes: falhou esse, e só esse. Depois repusemos a condição. Um teste que passa com e sem o código que diz proteger não prova nada.
