# `tests/test_node.py`

**Em resumo:** estes testes provam que a árvore da interface põe cada peça no sítio certo. Montam árvores pequenas, de dois ou três nós, e confirmam as posições com contas feitas à mão. Depois desenham numa imagem preta e veem que píxeis se acenderam.

Os testes de `party/ui/node.py` ([explicação](../party/ui/node.md)). Comando: `python -m unittest tests.test_node`, na raiz e com o `.venv` ativo ([bases: Testes com unittest](../../bases.md#testes-com-unittest)). São 13: 3 das posições (`GlobalPositionTest`), 5 da árvore (`TreeTest`) e 5 do desenho (`DrawTest`). Usam o pygame, mas sem janela: desenham numa `pygame.Surface` na memória.

## O código, bloco a bloco

### Constantes e auxiliares

**Problema:** os testes do desenho precisam de imagens de um píxel, de cores fáceis de distinguir e de uma maneira de listar os píxeis que o desenho acendeu.

```python
RED: tuple[int, int, int] = (255, 0, 0)
BLUE: tuple[int, int, int] = (0, 0, 255)
BLACK: tuple[int, int, int] = (0, 0, 0)
CANVAS: tuple[int, int] = (40, 30)


def _dot(colour: tuple[int, int, int]) -> pygame.Surface:
    dot = pygame.Surface((1, 1))
    dot.fill(colour)
    return dot


def _lit(surface: pygame.Surface) -> list[tuple[int, int]]:
    """The pixels that are not black, left to right and top to bottom."""
    width, height = surface.get_size()
    return [(x, y) for y in range(height) for x in range(width) if surface.get_at((x, y))[:3] != BLACK]
```

- O `CANVAS` é uma imagem pequena, 40 × 30 píxeis. Uma superfície nova do pygame nasce preta.
- O `_dot` faz uma imagem de um só píxel, de uma cor. Desenhada, acende exatamente um píxel, na posição do nó. Assim a posição lê-se sem ambiguidade.
- O `_lit` devolve a lista dos píxeis que não são pretos, linha a linha. Tudo o que não é preto foi a árvore que desenhou. O `[:3]` deixa de fora o canal alfa que o `get_at` devolve.

### As posições: `GlobalPositionTest`

**Problema:** a posição no ecrã tem de ser a soma dos deslocamentos até à raiz, e mexer num pai tem de levar os filhos sem mudar os deslocamentos deles.

```python
    def test_a_node_is_its_offset_away_from_its_parent_all_the_way_up(self) -> None:
        root = Node((10, 20))
        middle = root.add(Node((5, -2)))
        leaf = middle.add(Node((1, 1)))
        self.assertEqual(leaf.global_position, (16, 19))

    def test_moving_a_parent_moves_everything_under_it_and_leaves_the_offsets_alone(self) -> None:
        root = Node()
        leaf = root.add(Node()).add(Node((7, 8)))
        root.offset = (100, 50)
        self.assertEqual(leaf.global_position, (107, 58))
        self.assertEqual(leaf.offset, (7, 8))
```

- **Três níveis:** 10 + 5 + 1 = 16 e 20 − 2 + 1 = 19. O −2 prova que um deslocamento negativo também soma. O resultado esperado está escrito à mão, e não calculado com o mesmo código, para o teste não concordar com um erro.
- **Mexer na raiz leva a folha:** a raiz passa para (100, 50), e a folha, dois níveis abaixo, fica em (107, 58). O deslocamento dela continua (7, 8): ninguém lhe mexeu. É a ideia toda do scene graph com posições relativas (P9 p.16).
- O terceiro teste confirma que uma raiz sozinha está onde o seu deslocamento diz.

### A árvore: `TreeTest`

**Problema:** o `add` e o `remove` têm de manter as duas pontas da ligação certas, um nó só pode ter um pai, e a árvore não pode dar a volta a si própria.

```python
    def test_a_child_added_to_another_parent_leaves_the_first(self) -> None:
        old, new, child = Node(), Node((50, 0)), Node((1, 0))
        old.add(child)
        new.add(child)
        self.assertEqual(old.children, ())
        self.assertIs(child.parent, new)
        self.assertEqual(child.global_position, (51, 0))

    def test_a_node_cannot_go_under_itself_or_under_a_node_below_it(self) -> None:
        root = Node()
        below = root.add(Node()).add(Node())
        with self.assertRaises(ValueError):
            root.add(root)
        with self.assertRaises(ValueError):
            below.add(root)
        self.assertIsNone(root.parent)  # the refused move changed nothing
```

- **Mudar de pai:** o filho sai do primeiro e passa a contar a posição a partir do segundo. É o que o marcador do menu faz quando a escolha muda ([`screens.md`](../party/screens.md)).
- **Um laço é recusado**, nos dois casos: um nó debaixo de si próprio, e a raiz debaixo de um neto. O `assertRaises` confirma o `ValueError` ([bases: Testes com unittest](../../bases.md#testes-com-unittest)). A última linha confirma que a recusa não deixou nada a meio: a raiz continua sem pai.
- Os outros três testes da classe: o `add` devolve o filho e guarda a ordem de entrada; um filho tirado com o `remove` sai da árvore e deixa de se desenhar; e tirar um nó que não é filho dá `ValueError`.

### O desenho: `DrawTest`

**Problema:** cada nó tem de se desenhar na sua posição no ecrã, os filhos por cima do pai e os últimos por cima dos primeiros, e um nó escondido tem de esconder tudo o que tem por baixo.

```python
    def test_an_image_draws_at_its_place_on_the_screen(self) -> None:
        root = Node((10, 5))
        root.add(Node((3, 2))).add(ImageNode(_dot(RED), (1, 1)))
        root.draw(self.surface)
        self.assertEqual(_lit(self.surface), [(14, 8)])

    def test_a_child_draws_over_its_parent_and_a_later_child_over_an_earlier_one(self) -> None:
        box = BoxNode((3, 1), BLUE)
        box.add(ImageNode(_dot(RED), (1, 0)))
        box.add(ImageNode(_dot(BLUE), (1, 0)))
        box.draw(self.surface)
        self.assertEqual(self.surface.get_at((1, 0))[:3], BLUE)  # the second dot, over the first
        box.children[1].visible = False
        box.draw(self.surface)
        self.assertEqual(self.surface.get_at((1, 0))[:3], RED)
```

- **A posição desenhada:** 10 + 3 + 1 = 14 e 5 + 2 + 1 = 8. Só esse píxel se acende, e mais nenhum.
- **A ordem do desenho (o algoritmo do pintor):** o fundo azul primeiro, depois o ponto vermelho, depois o azul, no mesmo sítio. O píxel fica azul, porque o segundo ponto foi desenhado depois. Escondido o segundo, o mesmo píxel fica vermelho: o primeiro ponto estava lá, por baixo, e o fundo azul também ficou por baixo dele. Se a árvore desenhasse os filhos antes do pai, o fundo tapava os dois pontos, e o teste falhava.
- Os outros três testes: um `BoxNode` pinta exatamente o seu retângulo na sua posição (os 8 píxeis de um retângulo 4 × 2, e mais nenhum); um grupo escondido esconde os netos; e trocar a imagem de um `ImageNode` mostra a nova no desenho seguinte, no mesmo sítio, com o tamanho dela.

## Matéria usada

| Tópico | Slides | No teste |
|---|---|---|
| Scene graph: a hierarquia de nós | P9 p.16 | as posições somadas desde a raiz; mexer num pai leva os filhos |
| Herança | P3 | o `ImageNode` e o `BoxNode` desenham pela mesma árvore do `Node` |

Fora dos slides: as posições relativas ao pai, o algoritmo do pintor, os resultados esperados escritos à mão e os píxeis lidos com `get_at`.

## O que dizer na defesa

- "A árvore testa-se com números: monta-se uma árvore de três nós e confirma-se que a posição no ecrã é a soma dos deslocamentos, com a conta feita à mão no teste."
- "O desenho testa-se numa imagem preta, com imagens de um píxel: o píxel aceso tem de estar na posição calculada, e a ordem prova-se pondo dois pontos no mesmo sítio e vendo qual fica por cima."

## Perguntas que o docente pode fazer

1. **Porque é que as imagens dos testes têm um píxel?** Porque um píxel aceso diz a posição sem ambiguidade. Com um texto, a posição dependia da fonte, e o teste também.
2. **Como provam que o pai se desenha antes dos filhos?** Com um fundo azul e dois pontos no mesmo sítio, um vermelho e um azul. Se o fundo fosse desenhado depois, tapava os dois. O píxel fica com a cor do último ponto e, escondido esse, com a do primeiro.
3. **Porque é que o resultado esperado está escrito à mão?** Para o teste não usar o mesmo código que testa. Se usasse o `global_position` para calcular o esperado, um erro no `global_position` dava razão a si próprio.
4. **Porque testam que um laço é recusado?** Porque um laço fazia o desenho descer pela árvore para sempre, até o Python parar com um erro de recursão. O teste confirma que o `add` o recusa antes de mudar alguma coisa.
