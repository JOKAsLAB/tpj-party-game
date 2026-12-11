# `party/ui/node.py`

**Em resumo:** este ficheiro diz onde fica cada coisa da interface (os menus, o marcador, o resultado) com uma árvore. Cada peça diz onde está em relação à peça de que depende, e não em relação ao ecrã. Mexer numa peça leva com ela todas as que dependem dela, como mexer num tabuleiro leva os copos que estão em cima.

É o **scene graph** da P9 p.16 ([`p09_engines.md`](../../../p09_engines.md)). A decisão está no [ADR 0035](../../../../decisoes/adr_0035_ui_como_scene_graph.md). Quem usa a árvore são o painel dos menus ([`panel.md`](panel.md), [`menu_panel.md`](../screens/menu_panel.md)), o HUD ([`hud.md`](../core/hud.md)) e o painel dos contadores da rede, no modo de debug do convidado ([`room_match.md`](../screens/room_match.md)).

## A ideia, sem código

Pensa num tabuleiro com dois copos. Para dizer onde está cada copo, não se mede a distância à parede: diz-se «a 5 cm do canto do tabuleiro». Se alguém levar o tabuleiro para a outra ponta da mesa, os copos vão com ele, e a frase continua certa. Ninguém teve de voltar a medir os copos.

Na árvore, o tabuleiro e os copos são **nós**. O tabuleiro é o **pai** dos copos, e os copos são os seus **filhos**. O nó de cima de todos, que não tem pai, é a **raiz**. Cada nó guarda só a distância ao pai, o seu **deslocamento** (`offset`). A posição no ecrã é a soma dos deslocamentos desde a raiz até ao nó.

No menu, o fundo escuro é o tabuleiro e as linhas de texto são os copos. A linha escolhida tem mais um filho, o marcador «>». Escolher outra linha muda o marcador de pai, e a árvore põe-no no sítio certo sem conta nenhuma.

## O código, bloco a bloco

### Importações e tipos

**Problema:** os nós precisam de falar de cores, posições e tamanhos, e cada um destes é um par ou um trio de inteiros que convém ter nome.

```python
import pygame

Colour = tuple[int, int, int]
Position = tuple[int, int]
Size = tuple[int, int]

ORIGIN: Position = (0, 0)
```

- O pygame entra porque os nós desenham: o `ImageNode` cola uma imagem e o `BoxNode` pinta um retângulo. Fica fora das regras do jogo, como pede o `CLAUDE.md`: a interface é desenho.
- `Colour`, `Position` e `Size` são nomes para tipos ([bases: Variáveis e type hints](../../../bases.md#variáveis-e-type-hints)). Uma posição e um tamanho são os dois `tuple[int, int]`, mas o nome diz qual é qual quando se lê uma assinatura.
- **Tudo em inteiros.** As posições são píxeis inteiros. A razão está no bloco seguinte.
- `ORIGIN` é o (0, 0), o deslocamento por omissão: um nó novo fica em cima do pai.

### `Node`: o nó

**Problema:** cada coisa da interface precisa de dizer onde está em relação a outra, de ter filhos e de se poder esconder com tudo o que tem por baixo.

```python
class Node:
    """Scene graph (P9 p.16): a node of a tree that says where each thing of the interface is.
    Its `offset` is in whole pixels from its parent, not from the screen, so moving a node moves
    everything under it and the children never need to know where they ended up. A plain Node
    draws nothing: it groups. Drawing walks the tree from the root, each node before its children
    and the children in the order they were added, so what is added later goes on top (the
    painter's algorithm). The positions relative to the parent are not in the slide: they are how
    engines use the tree (Godot's Node2D, for one). Whole pixels, so a child always sits the same
    number of pixels from its parent: pygame drops the fraction of each position it draws, and a
    child half a pixel from its parent would land on its pixel or the next, as the parent moved."""

    __slots__ = ("offset", "visible", "_parent", "_children")

    def __init__(self, offset: Position = ORIGIN) -> None:
        self.offset: Position = offset
        self.visible: bool = True  # a hidden node hides everything under it too
        self._parent: Node | None = None
        self._children: list[Node] = []
```

- **O que o slide diz (P9 p.16):** um scene graph é uma estrutura de dados que guarda as relações entre os objetos do jogo. Mostra a hierarquia dos objetos com nós, e agrupa-os de maneira que o programa chega aos dados com facilidade para os desenhar.
- **O que não vem do slide:** que cada nó guarda a posição em relação ao pai. É assim que os engines usam a árvore (o `Node2D` do Godot, por exemplo), e a docstring di-lo, como pede o `CLAUDE.md`.
- **Um `Node` simples não desenha nada: agrupa.** Serve para juntar nós que se mexem juntos. No HUD, um nó vazio na linha do meio é o pai dos dois lados do marcador ([`hud.md`](../core/hud.md)).
- **`offset`** é o deslocamento em relação ao pai, em píxeis. Pode ser negativo: o lado esquerdo do marcador fica à esquerda da linha do meio.
- **`visible`** esconde o nó. Um nó escondido não se desenha, e os filhos também não, porque o desenho nem desce por ele. O HUD usa-o para trocar o número pelo seu pulso.
- **`_parent` e `_children`** ligam o nó à árvore: o pai (ou `None`, na raiz) e a lista dos filhos. O `_` diz que só a própria classe lhes mexe ([bases: Classes e objetos](../../../bases.md#classes-e-objetos)). Mudar estes dois à mão podia deixar um filho a julgar que tem um pai que não o tem na lista; o `add` e o `remove` mudam os dois de uma vez.
- **Porquê píxeis inteiros:** com inteiros, um filho fica sempre à mesma distância, em píxeis, do pai, e as posições comparam-se nos testes com igualdade exata. O pygame deita fora a parte decimal de cada posição que desenha. Com décimas, um filho a meio píxel do pai caía no mesmo píxel ou no seguinte, conforme o sítio do pai: com o pai em 10, o filho em 10,5 desenha-se em 10; com o pai em 10,5, o filho em 11 desenha-se em 11. Quem centra uma coisa arredonda uma vez, ao calcular o deslocamento ([`panel.md`](panel.md)).
- `__slots__` fixa a lista de atributos, como nas outras classes do projeto: gasta menos memória, e um nome trocado dá erro em vez de criar um atributo novo ([bases: Classes e objetos](../../../bases.md#classes-e-objetos)).
- **A ordem do desenho** explica-se no bloco do `draw`.

### `parent` e `children`: ler a árvore de fora

**Problema:** os testes e quem monta a árvore precisam de ver o pai e os filhos de um nó, sem poderem mudar a lista por fora.

```python
    @property
    def parent(self) -> Node | None:
        return self._parent

    @property
    def children(self) -> tuple[Node, ...]:
        """The children, in the order they draw: the last one on top."""
        return tuple(self._children)
```

- `@property` faz um método ler-se como um atributo: escreve-se `node.parent`, sem parênteses ([bases: property](../../../bases.md#da-classe-e-não-do-objeto-classvar-classmethod-property-self)).
- `children` devolve um tuplo, uma cópia que não se pode mudar. Quem a recebe não consegue juntar um filho sem passar pelo `add`. Cria um objeto em cada chamada, mas o desenho não a usa: percorre a lista privada.

### `add`: pôr um nó debaixo de outro

**Problema:** juntar um filho tem de mudar as duas pontas da ligação de uma vez, tirar o filho do pai antigo e recusar uma árvore que dê a volta a si própria.

```python
    def add[N: Node](self, child: N) -> N:
        """Puts `child` under this node, after the children it already has, so it draws over them.
        A node has one parent: a child that had another leaves it. Returns the child."""
        node: Node | None = self
        while node is not None:
            if node is child:
                raise ValueError("a node cannot go under itself or under a node below it: the tree would loop")
            node = node._parent
        if child._parent is not None:
            child._parent._children.remove(child)
        child._parent = self
        self._children.append(child)
        return child
```

- **O ciclo `while` sobe a árvore** deste nó até à raiz, pai a pai. Se encontrar o próprio `child` pelo caminho, o filho estava por cima deste nó. Pô-lo por baixo fazia um laço: o desenho desceria por ele para sempre. Recusa-se com `ValueError`, antes de mudar alguma coisa ([bases: Erros](../../../bases.md#erros-raise-try-e-with)).
- **Um nó tem um só pai.** Se o filho já tinha outro, sai da lista dele. É isto que deixa o marcador do menu passar de uma linha para a outra com uma chamada: `line.add(marker)` ([`menu_panel.md`](../screens/menu_panel.md)).
- O filho vai para o fim da lista. Desenha-se depois dos irmãos, por isso fica por cima deles.
- **Devolve o filho.** Assim monta-se e guarda-se numa linha: `self._centre = self._root.add(Node())`.
- `add[N: Node]` é um método genérico ([bases: Genéricos](../../../bases.md#genéricos)). Em palavras simples: o que sai é do mesmo tipo do que entrou. Se entrar um `ImageNode`, o verificador de tipos sabe que sai um `ImageNode`, e quem o guarda pode usar o `image` dele sem conversões.

### `remove`: tirar um nó da árvore

**Problema:** o resultado do HUD sai da árvore quando começa uma partida nova, e tem de deixar de se desenhar.

```python
    def remove(self, child: Node) -> None:
        """Takes `child`, and everything under it, out of the tree; it is no longer drawn."""
        if child._parent is not self:
            raise ValueError("only a child of this node can be removed from it")
        self._children.remove(child)
        child._parent = None
```

- Só se tira um filho deste nó. Tirar um nó que não é filho é um erro do programa e dá `ValueError`, em vez de não fazer nada sem ninguém dar por isso.
- O nó tirado leva os seus filhos com ele, porque continuam ligados a ele. Fora da árvore, nenhum deles se desenha.

### `global_position`: onde o nó está no ecrã

**Problema:** os testes, e quem quiser saber onde uma peça acabou, precisam da posição no ecrã, que é a soma dos deslocamentos até à raiz.

```python
    @property
    def global_position(self) -> Position:
        """Where the node is on the screen: its offset plus the offsets of all its parents."""
        x, y = self.offset
        node = self._parent
        while node is not None:
            x += node.offset[0]
            y += node.offset[1]
            node = node._parent
        return x, y
```

- Começa no deslocamento do próprio nó e soma o de cada pai, a subir, até à raiz.
- Exemplo: a raiz está em (10, 20), o filho a (5, −2) dela e o neto a (1, 1) do filho. O neto está em (10 + 5 + 1, 20 − 2 + 1) = (16, 19). É um dos testes (`tests/test_node.py`).
- O desenho não usa este método: soma os deslocamentos enquanto desce, no `draw`, e assim cada nó é visitado uma vez. Usá-lo no desenho faria cada nó subir até à raiz, e a conta repetia-se.

### `draw` e `_draw_self`: percorrer a árvore

**Problema:** desenhar a interface é desenhar cada nó na sua posição no ecrã, os pais antes dos filhos, sem calcular cada posição desde a raiz.

```python
    def draw(self, surface: pygame.Surface, parent_x: int = 0, parent_y: int = 0) -> None:
        """Draws this node and every node under it on `surface`; `parent_x` and `parent_y` are where
        its parent is on it, so the walk down the tree adds the offsets as it goes."""
        if not self.visible:
            return
        x = parent_x + self.offset[0]
        y = parent_y + self.offset[1]
        self._draw_self(surface, x, y)
        for child in self._children:
            child.draw(surface, x, y)

    def _draw_self(self, surface: pygame.Surface, x: int, y: int) -> None:
        """What the node itself draws, with its top-left corner at (x, y): nothing, for a group."""
```

- **Um nó escondido para logo.** Os filhos nem chegam a ser visitados.
- **A posição no ecrã soma-se a descer.** O pai passa a sua posição (`parent_x`, `parent_y`) ao filho, e o filho soma o seu deslocamento. A raiz recebe (0, 0), por omissão. Cada nó é visitado uma vez por frame.
- **Primeiro o nó, depois os filhos, pela ordem em que entraram.** O que se desenha depois fica por cima. É o *algoritmo do pintor*: pinta-se primeiro o fundo e depois o que está à frente, como num quadro. O fundo do painel desenha-se antes das linhas, e o marcador, filho da linha, depois dela. O nome não está nos slides.
- **O `draw` chama o `draw` dos filhos**, que chamam o dos seus. Uma função que se chama a si própria chama-se *recursiva*. A árvore mais funda do jogo tem quatro níveis (raiz, linha do meio, lado, número), muito longe do limite de 1000 chamadas encaixadas do Python.
- **`_draw_self` é o que o nó desenha.** No `Node` não faz nada (só tem a docstring, que já conta como corpo do método). As filhas, o `ImageNode` e o `BoxNode`, redefinem-no. O `draw` é o mesmo para todos os nós: percorre a árvore igual, e cada tipo de nó só diz o que pinta. Um método da base com passos fixos e um ponto que as filhas preenchem é o *Template Method*, que não está nos slides; o `MenuScreen` faz o mesmo com o `_draw_under` ([`menus.md`](../screens/menus.md)).
- **Um grupo e uma folha tratam-se da mesma maneira:** quem desenha a raiz não sabe se lá em baixo há um fundo, um texto ou outro grupo. Esta forma de tratar uma árvore inteira como um objeto só é o padrão *Composite*, do livro dos padrões de software (GoF), que também não está na P4.
- **Objetos por frame:** o `draw` não cria nós nem imagens. Cria as posições que o `blit` e o `fill` recebem e o iterador do ciclo `for`, objetos pequenos que o Python liberta logo.

### `ImageNode`: um nó que mostra uma imagem

**Problema:** o texto dos menus e do marcador desenha-se uma vez numa imagem, e essa imagem tem de aparecer na posição do nó em cada frame.

```python
class ImageNode(Node):
    """A node that shows an image, such as a text rendered once, with its top-left corner on the
    node's position. Changing `image` changes what shows, and nothing is rendered."""

    __slots__ = ("image",)

    def __init__(self, image: pygame.Surface, offset: Position = ORIGIN) -> None:
        super().__init__(offset)
        self.image: pygame.Surface = image

    @property
    def size(self) -> Size:
        return self.image.get_size()

    def _draw_self(self, surface: pygame.Surface, x: int, y: int) -> None:
        surface.blit(self.image, (x, y))
```

- Herda do `Node` ([bases: Herança e classes abstratas](../../../bases.md#herança-e-classes-abstratas)): tem o deslocamento, os filhos e o desenho da árvore, e acrescenta a imagem.
- O `super().__init__(offset)` corre primeiro o construtor do `Node`. Os `__slots__` só juntam o atributo novo; os do `Node` vêm com a herança.
- **Trocar a imagem não escreve texto.** O menu guarda as duas imagens de cada linha, a normal e a da escolha, e só troca qual está no nó. O HUD faz o mesmo com o número e o pulso.
- `size` é o tamanho da imagem, lido dela, para não haver dois valores que se possam desencontrar.
- `blit` cola a imagem na superfície, com o canto de cima à esquerda na posição dada.

### `BoxNode`: um retângulo de uma cor

**Problema:** os painéis dos menus e do resultado têm um fundo escuro por baixo do texto, que é o pai das linhas.

```python
class BoxNode(Node):
    """A node that fills a rectangle with one colour: the backdrop of a panel, under its children."""

    __slots__ = ("size", "colour")

    def __init__(self, size: Size, colour: Colour, offset: Position = ORIGIN) -> None:
        super().__init__(offset)
        self.size: Size = size
        self.colour: Colour = colour

    def _draw_self(self, surface: pygame.Surface, x: int, y: int) -> None:
        surface.fill(self.colour, (x, y, *self.size))
```

- Guarda o tamanho e a cor. O `fill` pinta só o retângulo dado: o canto em (x, y), a largura e a altura. O `*self.size` espalha o par (largura, altura) dentro do tuplo ([bases: Funções](../../../bases.md#funções)).
- Como desenha antes dos filhos, o fundo fica por baixo das linhas.
- O painel é a raiz do seu ramo: o ecrã põe o fundo no sítio, e o fundo leva as linhas com ele.

## Matéria usada

| Tópico | Slides | No código |
|---|---|---|
| Scene graph: hierarquia de nós que agrupa os objetos para os desenhar | P9 p.16 | `Node`, os seus filhos e o `draw` que percorre a árvore |
| Herança | P3 | `ImageNode` e `BoxNode` herdam do `Node` e só redefinem o `_draw_self` |
| Double Buffer | P4 p.23 | a árvore desenha na superfície da janela, e o ecrã só mostra o frame no `flip` da `app.py` |

Fora dos slides: as posições relativas ao pai (são dos engines, como o `Node2D` do Godot), os píxeis inteiros, o algoritmo do pintor, a recursão, o *Template Method* (`_draw_self`), o padrão *Composite* e o método genérico `add[N: Node]` (PEP 695).

## O que dizer na defesa

- "A interface é um scene graph, da P9 p.16: uma árvore de nós. Cada nó guarda a posição em relação ao pai, e o desenho soma os deslocamentos enquanto desce da raiz. Mexer num pai leva os filhos com ele. As posições relativas ao pai não estão no slide: é como os engines usam a árvore, por exemplo o `Node2D` do Godot."
- "O desenho é o algoritmo do pintor: cada nó antes dos filhos, e os filhos pela ordem em que entraram, por isso o fundo fica por baixo do texto e o marcador por cima da linha."
- "Um nó tem um só pai, e o `add` recusa um laço. Por isso a estrutura é uma árvore, e o desenho de cada frame visita cada nó uma vez."

## Perguntas que o docente pode fazer

1. **Porque é que a posição é relativa ao pai e não ao ecrã?** Porque assim mexer num pai leva tudo o que está por baixo, e os filhos não precisam de saber onde acabaram. No menu, o ecrã põe o fundo no sítio e as linhas vão com ele. No HUD, o «TU» é filho do lado do marcador: quando o número da esquerda fica mais largo, o lado recua para a esquerda e o «TU» vai com ele. Só o centramento do «TU» por baixo do número se refaz, porque depende da largura do número.
2. **O slide fala de grafo. Isto é um grafo ou uma árvore?** Uma árvore, que é um tipo de grafo. Num scene graph geral, o mesmo nó pode estar debaixo de dois pais, para se desenhar duas vezes sem se repetir; isso não vem do slide. O nosso não precisa: um nó tem um pai, e o `add` tira-o do anterior.
3. **O que acontece se puserem um nó debaixo de si próprio?** O `add` sobe do pai novo até à raiz e, se encontrar o nó, dá `ValueError` antes de mudar alguma coisa. Sem isto, o desenho descia pelo laço para sempre.
4. **O `draw` chama-se a si próprio. Não há perigo?** É recursivo, e o Python para ao fim de 1000 chamadas encaixadas. A nossa árvore mais funda tem quatro níveis.
5. **Porque é que um `Node` simples não desenha nada?** Porque serve para agrupar. A linha do meio do HUD é um nó vazio: só existe para os dois lados do marcador terem um pai comum, posto no centro do ecrã.
6. **Porque usam píxeis inteiros?** Para um filho ficar sempre à mesma distância, em píxeis, do pai. O pygame deita fora a parte decimal ao desenhar, e com meio píxel guardado num nó, o filho caía no píxel do pai ou no seguinte, conforme o sítio do pai: o texto tremia em relação ao fundo. Arredonda-se uma vez, ao centrar ([`panel.md`](panel.md)).
7. **Porque é que só a interface usa a árvore, e o disco não?** Porque o disco e os tacos não têm pai: a posição deles vem da física, em cada tick. Pô-los numa árvore era copiar as posições para os nós em cada frame, sem hierarquia que o justificasse (ADR 0035).
8. **Desenhar nó a nó não é mais lento do que colar uma imagem já feita?** É, e mediu-se: o menu principal passou de 70 para 90 µs e o HUD com o resultado de 25 para 86 µs, 0,5% de um frame a 60 FPS no pior caso (`tools/measure_draw.py`). Guardar cada ramo numa imagem era otimizar sem medição que o pedisse, e foi a opção que ficou de lado.
