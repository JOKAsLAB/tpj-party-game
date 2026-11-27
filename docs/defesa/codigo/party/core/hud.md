# `party/core/hud.py`

**Em resumo:** o HUD é o que aparece por cima do jogo: o marcador no topo e, quando alguém ganha, uma frase a dizer quem foi. Lê só o marcador e o resultado, que todos os minijogos têm. Cada número fica do lado do seu jogador, por isso percebe-se de quem é sem olhar para a cor, e os números são meio transparentes, para o disco se ver quando passa por baixo. Em rede, a palavra «TU» fica por baixo do número de quem joga neste PC, e o fim diz «GANHASTE» ou «PERDESTE».

HUD quer dizer *heads-up display*: a informação desenhada por cima da cena. Este lê só o cabeçalho do estado (o marcador e o resultado, ADR 0021, [`state.md`](state.md)) e nunca o muda. Por isso mora em `core/`, junto da base dos minijogos, e não dentro do hóquei. O desenho do minijogo vem primeiro (`renderer.md`), o HUD por cima, e a `app.py` mostra os dois de uma vez com o `flip` ([`app.md`](../app.md)).

## O código, bloco a bloco

### Importações e constantes

**Problema:** o HUD precisa de tamanhos, cores e frases, e a regra do `CLAUDE.md` não deixa números soltos no código.

```python
from typing import Any

import pygame

from party.core.state import WON_BY, Outcome, State

Colour = tuple[int, int, int]

SCORE_SIZE: int = 72  # pixels: the default font's height for the score
SCORE_GAP: int = 24  # pixels between the centre line and each player's number
SCORE_TOP: int = 8  # pixels from the top of the screen
SCORE_ALPHA: int = 160  # of 255: the puck shows through the numbers, which stand out 7:1 on the ice
YOU_SIZE: int = 40  # pixels: the default font's height for the word under this PC's number
LEFT_SEAT: int = 0  # the seat whose number sits left of the centre line
RESULT_SIZE: int = 80  # pixels: the default font's height for the result
RESULT_PADDING: int = 24  # pixels of backdrop around the result's lines
TEXT_COLOUR: Colour = (245, 245, 245)
BACKDROP_COLOUR: Colour = (10, 12, 16)  # behind the result, so it reads over anything on the ice
WINNER_TEXT: dict[Outcome, str] = {Outcome.SEAT_0_WON: "GANHA A ESQUERDA", Outcome.SEAT_1_WON: "GANHA A DIREITA"}
YOU_TEXT: str = "TU"  # in a room, under this PC's player's number
YOU_WON: str = "GANHASTE"
YOU_LOST: str = "PERDESTE"
```

- Importa o pygame porque é desenho. As regras do jogo não o conhecem (regra do `CLAUDE.md`).
- Do `state.py` vem o `Outcome`, que diz se a partida continua ou quem a ganhou, o `State`, o tipo de qualquer estado de qualquer minijogo, e o `WON_BY`, que diz que `Outcome` quer dizer «ganhou o lugar 0» e qual quer dizer «ganhou o lugar 1» ([`state.md`](state.md)).
- `Colour` é o tipo "três inteiros RGB". O hóquei tem um igual no `data.py`, mas o `core` não importa nada dos minijogos: são eles que dependem do `core`, e não o contrário.
- Os tamanhos estão em píxeis, porque o HUD é do ecrã e não do mundo. `SCORE_SIZE` e `RESULT_SIZE` são a altura das letras da fonte por omissão do pygame, que vem com a biblioteca. Assim não há ficheiro de fonte para juntar ao jogo nem créditos a dar.
- `WINNER_TEXT` dá a frase de cada vitória contra a IA. Diz o lado («esquerda», «direita»). O texto está em português porque é o que os jogadores leem; o código continua em inglês.
- **Os textos da rede (ADR 0032):** «TU» por baixo do número de quem joga neste PC, e no fim «GANHASTE» ou «PERDESTE». Em rede, «ganha a direita» obrigava o convidado a lembrar-se de que lado joga. O «TU» tem letra mais pequena (`YOU_SIZE`, 40 px) do que os números, porque é uma etiqueta e não pode competir com o marcador.
- `BACKDROP_COLOUR` é um painel escuro por trás do resultado. Com ele, a frase lê-se bem por cima de qualquer coisa que esteja no gelo nesse momento.
- **`SCORE_ALPHA` é a opacidade dos números**, de 0 (invisível) a 255 (opaco). Opacos, os números tapavam o disco quando ele passava por baixo, na faixa de cima, por cima da peça em L. A 160 (63%), o disco vê-se através deles, e um número sobre o gelo fica com a cor (161, 163, 166). O contraste com o gelo é de 7,0 para 1, calculado com a fórmula de luminância do WCAG 2.1 sobre os píxeis desenhados. O critério 1.4.3 pede 4,5 para 1 ao texto normal e 3 para 1 ao texto grande ([WCAG 2.1, 1.4.3](https://www.w3.org/TR/WCAG21/#contrast-minimum)). Com 128, o contraste baixava para 4,9 para 1.

### `result_text`: a frase do fim

**Problema:** a primeira linha do fim depende de quem a lê: contra a IA, diz o lado que ganhou; em rede, diz a este jogador se ganhou.

```python
def result_text(outcome: Outcome, local_seat: int | None) -> str:
    """The result's first line, once a seat has won: against the AI, the winning side; in a room,
    whether this PC's player won, since "left" and "right" make the guest work out which is theirs."""
    if local_seat is None:
        return WINNER_TEXT[outcome]
    return YOU_WON if outcome is WON_BY[local_seat] else YOU_LOST
```

- `local_seat` é o lugar de quem joga neste PC: 0 no anfitrião, 1 no convidado. Contra a IA é `None`, e a frase é a do lado.
- `WON_BY[local_seat]` é o `Outcome` da vitória desse lugar. Se for o resultado da partida, este jogador ganhou.
- Está numa função à parte, sem pygame, para se testar com os quatro casos sem desenhar nada ([`test_hud.md`](../../tests/test_hud.md)).

### `Hud`: preparar uma vez

**Problema:** carregar uma fonte e desenhar texto custa, e não se pode fazer em cada frame.

```python
class Hud:
    """The score, always, and the result once a seat has won, read from the header that every
    state has (ADR 0021). Each number sits on its player's side of the centre line, so the place
    says whose it is without relying on colour, and the numbers are see-through, so the puck shows
    under them. In a room, `local_seat` is this PC's player: "TU" under that number says which one
    is theirs, as nothing else tells the guest that it plays on the right (ADR 0032). pygame makes
    a new surface each time it renders text, so the HUD renders only when the score or the outcome
    changes, and the frames in between reuse the surfaces (a cache; not in the slides). The words
    name the hockey's sides: a minigame whose seats have none, or the draw that ADR 0021 plans for
    the Pinta, will need words of its own."""

    __slots__ = ("_score_font", "_result_font", "_local_seat", "_you", "_score", "_outcome", "_numbers", "_result")

    def __init__(self, local_seat: int | None = None) -> None:
        if local_seat is not None and not 0 <= local_seat < len(WON_BY):
            raise ValueError(f"local_seat must be a seat, 0 to {len(WON_BY) - 1}, or None; got {local_seat}")
        pygame.font.init()  # safe to call again; the HUD may be made before pygame.init()
        self._score_font: pygame.font.Font = pygame.font.Font(None, SCORE_SIZE)
        self._result_font: pygame.font.Font = pygame.font.Font(None, RESULT_SIZE)
        self._local_seat: int | None = local_seat  # None against the AI
        self._you: pygame.Surface | None = None  # the word never changes, so it is rendered once
        if local_seat is not None:
            self._you = pygame.font.Font(None, YOU_SIZE).render(YOU_TEXT, True, TEXT_COLOUR)
            self._you.set_alpha(SCORE_ALPHA)
        self._score: tuple[int, int] = (0, 0)  # what the surfaces below show
        self._outcome: Outcome = Outcome.PLAYING
        self._numbers: tuple[pygame.Surface, pygame.Surface] = self._render_numbers(self._score)
        self._result: pygame.Surface | None = None
```

- **O lugar deste PC** (`local_seat`) é opcional: contra a IA não se passa, e o HUD fica como era. Um lugar que não existe (2, por exemplo) dá `ValueError` logo ao criar o HUD, em vez de um erro estranho no fim da partida. O número de lugares vem do `WON_BY`, para não haver um 2 solto no código.
- **O «TU» desenha-se uma vez**, porque nunca muda. Tem a mesma transparência dos números (`SCORE_ALPHA`), para o disco se ver também através dele e o contraste com o gelo ser o mesmo, 7 para 1.
- `__slots__` fixa a lista de atributos do objeto, como nas outras classes do projeto: gasta menos memória, e um nome trocado dá erro em vez de criar um atributo novo ([bases: Classes e objetos](../../../bases.md#classes-e-objetos)).
- `pygame.font.init()` liga o módulo das fontes. Pode chamar-se várias vezes sem problema. Está aqui para o HUD funcionar mesmo quando é criado antes do `pygame.init()`, como acontece nos testes.
- As duas fontes carregam-se uma vez: `Font(None, tamanho)` lê a fonte por omissão do pygame.
- `_score` e `_outcome` guardam o que as superfícies mostram neste momento. Começam em 0-0, com a partida a decorrer, e os números «0» e «0» já ficam desenhados.
- `_numbers` são as duas imagens dos números, e `_result` é o painel do fim. Enquanto ninguém ganha, o painel é `None`.
- Guardar as imagens e só as refazer quando o marcador muda é uma cache, que não vem dos slides. As palavras do fim dizem os lados do hóquei. Um minijogo cujos lugares não tenham lado, ou o empate que o ADR 0021 prevê para a Pinta, vai precisar de palavras suas, e o teste `test_every_end_of_a_match_has_words_that_name_the_winning_side` falha quando entrar um resultado sem frase.

### `draw`: por cima do frame

**Problema:** em cada frame, o marcador e o resultado têm de aparecer por cima do jogo, sem criar objetos novos quando nada mudou.

```python
    def draw(self, surface: pygame.Surface, state: State[Any]) -> None:
        """Draw over `surface`, which already holds the minigame's frame."""
        if state.score != self._score or state.outcome is not self._outcome:
            self._score, self._outcome = state.score, state.outcome
            self._numbers = self._render_numbers(state.score)
            self._result = None if state.outcome is Outcome.PLAYING else self._render_result(state)
        centre_x = surface.get_width() / 2
        left, right = self._numbers
        left_x, right_x = centre_x - SCORE_GAP - left.get_width(), centre_x + SCORE_GAP
        surface.blit(left, (left_x, SCORE_TOP))
        surface.blit(right, (right_x, SCORE_TOP))
        you = self._you
        if you is not None:  # centred under this PC's number
            number, number_x = (left, left_x) if self._local_seat == LEFT_SEAT else (right, right_x)
            surface.blit(you, (number_x + (number.get_width() - you.get_width()) / 2, SCORE_TOP + number.get_height()))
        result = self._result
        if result is not None:
            top = (surface.get_height() - result.get_height()) / 2
            surface.blit(result, (centre_x - result.get_width() / 2, top))
```

- Recebe o estado de qualquer minijogo (`State[Any]`) e só lê o cabeçalho: o marcador e o resultado.
- **Só desenha texto quando algo muda.** O `font.render` do pygame cria uma superfície nova em cada chamada. Em cada frame, isso seriam objetos novos e lixo para o Python recolher, e a regra do `CLAUDE.md` não os deixa nos caminhos quentes. Por isso o HUD compara o marcador e o resultado com os que já tem desenhados, e só volta a desenhar quando são diferentes: no máximo uma vez por golo.
- `blit` copia uma imagem para a superfície, na posição dada (o canto de cima, à esquerda).
- **A posição diz de quem é cada número.** O número da esquerda acaba 24 píxeis antes da linha do meio: a posição é o centro menos a folga menos a largura do número. O da direita começa 24 píxeis depois. Assim, quem não distingue o vermelho do azul sabe na mesma qual é o seu.
- **O «TU», em rede, fica centrado por baixo do número deste PC:** o `x` é o do número mais metade da diferença das larguras, e o `y` é logo abaixo do número. Escolhe o número da esquerda no lugar 0 (`LEFT_SEAT`, uma constante com nome em vez do `0` solto) e o da direita no lugar 1. Também aqui é a posição que diz de quem é, e não uma cor.
- No fim, o painel aparece ao centro do ecrã, por cima do mundo parado (a base deixou de correr o `_play`, `minigame.md`).
- O HUD desenha na superfície da janela, que ainda é o buffer de trás. O ecrã só a mostra no `flip` da `app.py`, com o jogo e o HUD de uma vez: o Double Buffer da P4 p.23.

### `_render_numbers` e `_render_result`: o texto

```python
    def _render_numbers(self, score: tuple[int, int]) -> tuple[pygame.Surface, pygame.Surface]:
        left, right = (self._score_font.render(str(points), True, TEXT_COLOUR) for points in score)
        left.set_alpha(SCORE_ALPHA)
        right.set_alpha(SCORE_ALPHA)
        return left, right

    def _render_result(self, state: State[Any]) -> pygame.Surface:
        """Who won and the final score, one line each, centred on a dark backdrop."""
        first, second = state.score
        texts = (result_text(state.outcome, self._local_seat), f"{first}-{second}")
        lines = [self._result_font.render(text, True, TEXT_COLOUR) for text in texts]
        width = max(line.get_width() for line in lines) + 2 * RESULT_PADDING
        height = sum(line.get_height() for line in lines) + 2 * RESULT_PADDING
        panel = pygame.Surface((width, height))
        panel.fill(BACKDROP_COLOUR)
        top = RESULT_PADDING
        for line in lines:
            panel.blit(line, ((width - line.get_width()) / 2, top))
            top += line.get_height()
        return panel
```

- `font.render(texto, True, cor)` desenha o texto numa superfície nova. O `True` liga o antialiasing, que suaviza as bordas das letras.
- Os dois números desenham-se com a mesma expressão, uma vez por lugar, e desembrulham-se em `left` e `right`. O `set_alpha` dá a cada imagem a opacidade `SCORE_ALPHA`: no `blit`, o pygame mistura-a com o que já está no ecrã. O painel do fim não leva transparência, porque aparece com o mundo parado e tem o seu próprio fundo.
- O painel do fim tem duas linhas: quem ganhou («GANHA A ESQUERDA» contra a IA, «GANHASTE» ou «PERDESTE» em rede, pelo `result_text`) e o resultado («5-3»). A largura é a da linha mais comprida mais a margem dos dois lados, e a altura é a soma das duas linhas mais as margens.
- O painel é uma superfície nova, pintada da cor escura, com as duas linhas centradas lá dentro. Faz-se uma vez, quando a partida acaba.
- `f"{first}-{second}"` é uma f-string: põe os valores dentro do texto ([bases: Erros](../../../bases.md#erros-raise-try-e-with), onde a f-string aparece pela primeira vez).

## Números

Um frame inteiro (o desenho do hóquei com as bocas das balizas e o HUD por cima), numa superfície de 800×600 fora do ecrã e sem o `flip`, demora **68,9 µs** (média de 2000 frames, `python -m tools.measure_tick`, 2026-11-11, PC do Joaquim). Antes das balizas e do HUD eram 58,5 µs, no mesmo PC e no mesmo dia. Num frame de 16,6 ms, a 60 FPS, isto é 0,4%. Com os números transparentes, duas corridas deram 68,1 e 75,5 µs: entre corridas, o valor varia mais do que custa a transparência.

## Matéria usada

| Tópico | Slides | No código |
|---|---|---|
| Double Buffer | P4 p.23 | o HUD só lê o estado, desenha no buffer de trás, e o ecrã mostra tudo no `flip` |
| Game Loop: o render | P4 p.24 | `draw`, uma vez por frame, depois do desenho do minijogo |

Fora dos slides: desenhar o texto só quando o que ele mostra muda (é a ideia do padrão Dirty Flag, que não está na P4); a informação dada pela posição e não só pela cor (acessibilidade); o contraste do texto, medido com a fórmula do WCAG.

## O que dizer na defesa

- "O HUD lê o marcador e o resultado do cabeçalho do estado, que todos os minijogos têm, e desenha-os por cima do frame antes do `flip`. Nunca muda o estado: é o Double Buffer da P4."
- "O pygame cria uma superfície nova sempre que desenha texto, por isso o HUD só o faz quando o marcador ou o resultado mudam. Nos outros frames reaproveita as imagens que já tem."
- "Cada número está do lado do seu jogador: a posição diz de quem é, sem depender da cor. Em rede, o «TU» por baixo de um dos números diz qual é o deste PC, e o fim diz «GANHASTE» ou «PERDESTE»."

## Perguntas que o docente pode fazer

1. **Porque é que o HUD está em `core/` e não no hóquei?** Porque só usa o marcador e o resultado, que estão no cabeçalho de todos os estados (ADR 0021). Assim, nenhum minijogo tem de o repetir. Só as palavras do fim são do hóquei, porque dizem os lados.
2. **Porque não desenhar o texto em cada frame?** Porque o `font.render` cria uma superfície nova em cada chamada. Até 120 frames por segundo, isso era lixo constante. O HUD compara o que vai mostrar com o que já tem e só redesenha quando muda.
3. **Como sabe o jogador de quem é cada número?** Pela posição: o da esquerda é de quem joga à esquerda, e o da direita de quem joga à direita. A cor não é precisa, o que conta para quem não distingue cores.
4. **O que aparece no fim?** A frase de quem ganhou e o resultado, num painel escuro ao centro, por cima do mundo parado. A revanche e o sair são do ecrã de fim, no fluxo do jogo (o DFA do ADR 0024, `flow.md`).
5. **E quando houver empate, na Pinta?** Hoje o `Outcome` não tem empate. Quando a Pinta o trouxer (ADR 0021), junta-se esse valor e a frase dele ao `WINNER_TEXT`. Se alguém se esquecer da frase, um teste falha antes de o jogo dar erro. Em rede, o `result_text` também vai precisar de um caso para o empate: hoje, um resultado que não é a vitória deste lugar dá «PERDESTE».
6. **Quanto custa?** O frame inteiro, com o hóquei e o HUD, demora 68,9 µs fora do ecrã; antes das balizas e do HUD eram 58,5 µs. É 0,4% de um frame a 60 FPS.
7. **Porque é que os números são transparentes?** Porque, opacos, tapavam o disco quando ele passava por baixo deles. A 63% de opacidade, o disco vê-se através, e os números ficam com um contraste de 7 para 1 sobre o gelo, acima dos 4,5 para 1 que o WCAG 2.1 pede ao texto normal.
8. **Em rede, como sabe cada jogador qual é o seu lado?** O «TU» fica por baixo do número de quem joga neste PC: à esquerda no anfitrião, à direita no convidado. É a posição que o diz, e não uma cor. No fim, a frase fala com o jogador («GANHASTE»), em vez de o obrigar a lembrar-se de que lado jogava (ADR 0032).
9. **Porque é que o HUD não pergunta se está em rede?** Não precisa: recebe o lugar deste PC, ou nada. O ecrã da partida em rede cria dois HUD, um por lugar, e usa o do lado deste PC ([`screens.md`](../screens.md)). O jogo contra a IA cria um sem lugar.
