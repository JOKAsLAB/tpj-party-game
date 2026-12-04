# `tests/test_panel.py`

**Em resumo:** estes testes confirmam que o painel dos menus e do resultado fica com o tamanho certo e que cada linha fica centrada, umas por baixo das outras. Usam linhas de tamanhos inventados e comparam as posições com contas feitas à mão. Também confirmam que centrar arredonda como o pygame.

Os testes de `party/ui/panel.py` ([explicação](../party/ui/panel.md)). Comando: `python -m unittest tests.test_panel`, na raiz e com o `.venv` ativo ([bases: Testes com unittest](../../bases.md#testes-com-unittest)). São 9: 3 do `centred` (`CentredTest`) e 6 da `column` (`ColumnTest`). Não desenham nada: só leem tamanhos e posições.

## O código, bloco a bloco

### Constantes e auxiliar

**Problema:** os testes da coluna precisam de linhas de tamanho conhecido e de uma folga e uma margem diferentes uma da outra, senão trocar uma pela outra dava o mesmo número e ninguém dava por isso.

```python
BACKDROP: tuple[int, int, int] = (10, 12, 16)
GAP: int = 3
PADDING: int = 5


def _line(width: int, height: int) -> ImageNode:
    return ImageNode(pygame.Surface((width, height)))
```

- Uma folga (`GAP`) e uma margem (`PADDING`) pequenas e diferentes uma da outra, para uma troca entre as duas dar um número errado.
- O `_line` faz uma «linha» de qualquer tamanho com uma superfície vazia. A `column` só lê o tamanho das linhas, por isso não é preciso escrever texto, e os tamanhos ficam exatos e conhecidos.

### Centrar: `CentredTest`

**Problema:** centrar tem de dar píxeis inteiros, arredondar como o pygame e funcionar quando a coisa é maior do que o espaço.

```python
    def test_the_space_left_is_split_in_two(self) -> None:
        self.assertEqual(centred(100, 40), 30)

    def test_an_odd_space_rounds_down_as_pygame_does(self) -> None:
        self.assertEqual(centred(100, 41), 29)  # 29.5: pygame would draw it at 29 too

    def test_a_thing_wider_than_its_space_starts_before_it(self) -> None:
        self.assertEqual(centred(10, 15), -3)  # -2.5 rounds down: 3 pixels stick out on the left and 2 on the right
```

- **O caso par:** sobram 60 píxeis, 30 de cada lado.
- **O caso ímpar:** sobram 59. A conta exata dá 29,5, e o pygame desenharia a 29. O teste prende esse arredondamento, que é o que deixou os menus iguais, píxel a píxel, aos de antes da árvore.
- **Maior do que o espaço:** 15 em 10 começa 3 píxeis antes. É o caso do pulso do golo, maior do que o número que substitui ([`hud.md`](../party/core/hud.md)).

### A coluna: `ColumnTest`

**Problema:** o fundo tem de ter a largura da linha mais larga e a altura de todas as linhas, com as folgas; cada linha tem de ficar centrada, por baixo da anterior; e as linhas têm de ser filhas do fundo, para se mexerem com ele.

```python
    def setUp(self) -> None:
        self.lines = [_line(20, 10), _line(50, 12), _line(30, 8)]
        self.box = column(self.lines, GAP, PADDING, BACKDROP)

    def test_the_backdrop_fits_the_widest_line_and_every_line_with_their_gaps(self) -> None:
        self.assertEqual(self.box.size, (50 + 2 * PADDING, 10 + 12 + 8 + 2 * GAP + 2 * PADDING))
        self.assertEqual(self.box.colour, BACKDROP)

    def test_the_lines_go_down_one_under_the_other_a_gap_apart(self) -> None:
        tops = [line.offset[1] for line in self.lines]
        self.assertEqual(tops, [PADDING, PADDING + 10 + GAP, PADDING + 10 + GAP + 12 + GAP])

    def test_the_lines_are_the_backdrops_children_so_they_move_with_it(self) -> None:
        self.assertEqual(self.box.children, tuple(self.lines))
        self.box.offset = (100, 200)
        self.assertEqual(self.lines[1].global_position, (100 + PADDING, 200 + PADDING + 10 + GAP))
```

- **Três linhas de tamanhos diferentes**, com a mais larga no meio, para o teste apanhar uma largura tirada da primeira ou da última linha.
- **O tamanho do fundo:** a largura é a da linha mais larga (50) mais a margem dos dois lados. A altura soma as três linhas, as duas folgas entre elas e a margem de cima e de baixo.
- **As alturas:** a primeira linha começa na margem; cada uma das seguintes começa depois da anterior e de uma folga.
- **Filhas do fundo:** mexendo o fundo para (100, 200), a linha do meio fica na posição do fundo mais o seu deslocamento (P9 p.16, [`node.md`](../party/ui/node.md)).
- Os outros três testes: cada linha fica centrada na largura do fundo (a mais larga começa na margem); um `min_width` maior do que todas as linhas manda na largura, como no menu, que guarda espaço para o marcador; e uma coluna sem linhas dá `ValueError`.

## Matéria usada

| Tópico | Slides | No teste |
|---|---|---|
| Scene graph: os objetos agrupados numa hierarquia | P9 p.16 | as linhas são filhas do fundo e mexem-se com ele |

Fora dos slides: o arredondamento da divisão inteira, os resultados esperados escritos à mão e as linhas de mentira feitas de superfícies vazias.

## O que dizer na defesa

- "O painel testa-se sem desenhar: com linhas de tamanhos inventados, confirma-se o tamanho do fundo e a posição de cada linha com contas escritas no teste."
- "Um teste prende o arredondamento: centrar 41 píxeis em 100 dá 29, como o pygame. Foi isso que deixou os menus iguais, píxel a píxel, aos de antes."

## Perguntas que o docente pode fazer

1. **Porque é que estes testes não desenham nada?** Porque a `column` só calcula tamanhos e posições e monta o ramo. Que os nós desenham na posição certa prova-se no [`test_node.md`](test_node.md), e que o painel dos menus fica como deve no [`test_screens.md`](test_screens.md).
2. **Porque é que a linha mais larga está no meio?** Para apanhar um erro que lesse a largura só da primeira ou da última linha. Com a mais larga numa ponta, esse erro passava.
3. **Porque testam um número ímpar?** Porque é aí que a maneira de arredondar se vê. Com 29,5, um `round` dava 30, e o painel ficava um píxel ao lado do que o pygame desenhava antes.
