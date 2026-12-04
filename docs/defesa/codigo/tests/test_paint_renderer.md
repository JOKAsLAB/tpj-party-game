# `tests/test_paint_renderer.py`

**Em resumo:** desenha estados da Pinta numa imagem fora do ecrã e confirma a cor de alguns píxeis: a tinta onde há tinta, o chão onde não há, os jogadores onde estão, a sombra por baixo da bola e da gota, o ponto da carga cheia e o seu contraste, as paletas que os códigos do menu desbloqueiam, o relógio em baixo e a grelha em debug.

Os testes do desenho da Pinta (`party/minigames/paint/renderer.py`, [explicação](../party/minigames/paint/renderer.md)). Comando: `python -m unittest tests.test_paint_renderer`, na raiz e com o `.venv` ativo. São 20 testes.

## O código, bloco a bloco

### Auxiliares

- `_centre(cell)` dá o píxel do centro de uma casa; `_floor(cell, paint)` faz um chão com uma só casa pintada; `_frame` desenha um estado numa imagem nova, a meio caminho entre dois ticks (`alpha` 0,5).
- `PAINTED_CELL` é a casa da linha 3, coluna 5: longe dos jogadores, do relógio e do marcador.
- `_contrast(first, second)` (#43) dá o contraste entre duas cores, de 1:1 (iguais) a 21:1 (preto e branco), pela fórmula das WCAG 2.x (fora dos slides). O `_linear` volta a pôr cada canal em luz linear: os 0 a 255 de um píxel estão comprimidos para o olho, e a conta da luz precisa da luz a sério. Depois pesa os canais como o olho, o verde muito mais do que o azul (0,7152 contra 0,0722). `GRAPHICS_CONTRAST`, 3:1, é o mínimo da regra 1.4.11 para um gráfico de que o jogador precisa.

**Problema:** para provar que o ponto da carga cheia se vê sobre qualquer chão é preciso medir o contraste entre duas cores, e o pygame não traz essa conta.

```python
def _contrast(first: tuple[int, ...], second: tuple[int, ...]) -> float:
    """The WCAG 2.x contrast ratio of two colours, from 1:1 to 21:1."""
    lighter, darker = sorted(
        (0.2126 * _linear(r) + 0.7152 * _linear(g) + 0.0722 * _linear(b) for r, g, b, *_ in (first, second)),
        reverse=True,
    )
    return (lighter + 0.05) / (darker + 0.05)
```

- O `r, g, b, *_` aceita uma cor de três números ou um píxel do pygame, que traz um quarto, a transparência; o `*_` guarda o resto, que não se usa.

### Os testes

- **Tinta e chão:** a casa pintada pelo lugar 1 tem a cor da tinta dele; a do lado, a do chão.
- **Um ladrilho por tinta:** duas casas da mesma tinta têm exatamente os mesmos píxeis, e uma casa tem mais de uma cor (a tinta e os salpicos). Prova que se desenham com o mesmo ladrilho. Escrito antes do código, falhava: as casas eram de uma cor só.
- **O chão segue o estado:** a mesma casa passa do lugar 0 para o lugar 1, e depois, numa partida nova, volta ao chão. Prova que a imagem guardada do chão se atualiza nos dois sentidos.
- **Os jogadores** estão na sua cor, onde estão.
- **Entre dois ticks:** o jogador que andou 40 desenha-se a meio, 20 à frente.
- **A sombra:** uma bola a 60 de altura tem a sombra no seu x e y, e a bola 30 píxeis acima (60 × `BALL_LIFT`).
- **A sombra da gota:** uma gota do lugar 1 a 12 de altura tem a sombra no seu x e y, e a gota 6 píxeis acima, na cor do lugar 1. Escrito antes do desenho das gotas, falhava: no x e y estava a cor do chão.
- **A bola do tamanho do seu tipo** (#29): um píxel entre o raio da bola normal e o da larga tem a cor do chão com a normal, e a do jogador com a larga.
- **A marca no chão** tem a cor do seu tipo, no anel (o meio é um buraco da cor do chão).
- **O anel do jogador:** por baixo do jogador (a pontaria aponta para a direita), dentro do anel, está a cor do chão sem disparo apanhado e a cor do largo com ele.
- **O ponto da carga cheia** (#43): o jogador vai para (100, 100), a apontar para a direita, numa linha sem nada. No centro do anel do alvo (o `landing_point` dessa carga), a meia carga está a cor do chão, e com a carga cheia a do ponto, `FULL_DOT_COLOUR`. Cada carga é um `subTest`, para uma falha dizer qual. O jogador muda de sítio porque, no estado inicial, o alvo da carga cheia do lugar 0 cai em cima do lugar 1.
- **O ponto vê-se sobre qualquer chão, em qualquer paleta** (#43, #40): o chão todo de uma cor (nu, tinta do lugar 0, tinta do lugar 1), a carga cheia, e o píxel do meio do anel tem pelo menos 3:1 de contraste com essa cor. Repete-se para a paleta de sempre e para as três dos códigos, com um `subTest` por paleta e por tinta: 12 casos. Escrito antes da correção do #43, falhava nas duas tintas (1,94:1 e 1,62:1): o ponto era da cor do jogador. Com o #40, uma paleta nova só entra se passar aqui.

**Problema (#40):** um código do menu troca as cores da Pinta. As cores novas têm de chegar a tudo o que já estava desenhado, e não podem estragar o que as cores dizem ao jogador.

```python
    def test_a_new_palette_paints_the_players_and_the_cells_already_painted(self) -> None:
        palette = PALETTES["coral"]
        renderer = PaintRenderer()
        state = replace(START_STATE, floor=_floor(PAINTED_CELL, paint_of(1)))
        _frame(renderer, state)  # the floor is drawn once with the usual paint
        renderer.use_palette(palette)
        frame = _frame(renderer, state)  # the same state: only the palette changed
        self.assertEqual(frame.get_at(_centre(PAINTED_CELL))[:3], palette.paints[paint_of(1)])
```

- **A paleta de sempre** é a de antes do #40: um `PaintRenderer` novo começa com a `DEFAULT_PALETTE`, feita das `PLAYER_COLOURS` e `PAINT_COLOURS` de sempre.
- **Cada paleta guarda o chão e separa os lugares:** a tinta 0 (sem tinta) é o `FLOOR_COLOUR`; as três tintas são diferentes entre si, e as duas cores de jogador também. Nenhuma cor de jogador é a de um tipo de disparo apanhável (`SHOTS.prototypes[1]` e `[2]`), porque o anel do jogador com um disparo apanhado tem a cor do tipo e não se podia confundir com o jogador.
- **Uma paleta nova repinta o que já estava pintado** (o excerto): o chão é uma imagem guardada, que só se redesenha nas casas que mudam no estado. O teste desenha uma vez com as cores de sempre, troca a paleta e desenha **o mesmo estado**. Se o `use_palette` não limpasse a memória do que já se mostrou (`_shown`), a casa pintada ficava com a tinta antiga, porque o estado não mudou. A casa do lado continua no chão, e cada jogador está na cor nova do seu lugar.
- **Uma paleta nova pinta também as bolas:** uma bola do lugar 1 no ar tem a cor de jogador do lugar 1 da paleta ciano.
- **Os blocos da semente** (#30): com a semente 5, o centro de uma casa bloqueada tem a cor dos blocos; no chão sem blocos, não. Prova que o desenho gera a arena a partir da semente do estado.
- **O relógio:** a faixa de baixo, ao centro, tem mais cores do que o chão.
- **O debug** muda o desenho (a grelha e os anéis dos alvos).
- **O caminho da IA em debug** (#31): com um `AIPaths` com um caminho na linha 3, um ponto entre dois centros tem a cor do lugar 1 com o F3 ligado, e não a tem sem ele. Escrito antes do código, falhava: o desenho ainda não recebia o `AIPaths`.

## Matéria usada

| Tópico | Slides | No teste |
|---|---|---|
| Double Buffer: o desenho só lê os dois últimos estados | P4 p.23 | o jogador entre dois ticks, desenhado a meio |
| Balística: a sombra no chão, a bola acima dela | ficha da UC | a bola a 60 de altura e a gota a 12, com a sombra no seu x e y |
| Representação multimédia: o que soa também se vê | ficha da UC | o ponto da carga cheia, par do som `CHARGE_FULL` |
| Contraste de um gráfico (WCAG 2.x, 1.4.11) | fora dos slides | o ponto com 3:1 ou mais sobre o chão e as tintas, em todas as paletas |
| A cache do desenho invalida-se quando o que ela guarda muda | fora dos slides | uma paleta nova repinta as casas já pintadas, com o mesmo estado |

## O que dizer na defesa

- "O desenho testa-se sem janela: desenha-se numa imagem e leem-se píxeis. A tinta, a sombra por baixo da bola e o jogador entre dois ticks estão onde deviam."

## Perguntas que o docente pode fazer

1. **Porque é que testam a revanche no desenho?** Porque o chão é uma imagem guardada, que só muda nas casas diferentes. Uma partida nova tem de limpar as casas da anterior.
2. **Porque é que o teste da paleta desenha duas vezes o mesmo estado?** Porque o erro que apanha só aparece assim. Com um estado novo, as casas que mudaram redesenhavam-se de qualquer maneira; com o mesmo estado, só a troca da paleta pode repintar. É a mesma razão do teste da revanche, ao contrário: lá muda o estado, aqui mudam as cores.
3. **Como sabem que uma paleta nova não esconde o ponto da carga cheia?** O teste do contraste corre em todas as paletas. Uma paleta com uma tinta clara demais falhava ali antes de chegar ao jogo.
