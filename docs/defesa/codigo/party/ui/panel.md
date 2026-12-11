# `party/ui/panel.py`

**Em resumo:** os menus, o resultado do fim da partida e os contadores da rede no modo de debug têm o mesmo aspeto: linhas de texto, umas por baixo das outras, centradas num fundo escuro. Este ficheiro monta esse aspeto uma vez, como um ramo da árvore da interface, e os três usam-no. Também diz como centrar uma coisa em píxeis inteiros.

O ramo é feito de nós de [`node.md`](node.md), o scene graph da P9 p.16 ([`p09_engines.md`](../../../p09_engines.md)). Quem o usa: o painel dos menus, `MenuPanel` ([`menu_panel.md`](../screens/menu_panel.md)), o resultado do HUD ([`hud.md`](../core/hud.md)) e o painel dos contadores da rede, no modo de debug do convidado, `PlayoutCountsPanel` ([`room_match.md`](../screens/room_match.md)). Antes da #17, o menu e o HUD tinham cada um a sua cópia desta conta. Ao segundo uso real, a conta passou a viver num sítio só (ADR 0035).

## O código, bloco a bloco

### Importações

**Problema:** a conta da disposição trabalha com nós da árvore e com uma sequência de linhas, e tem de os ir buscar sem tocar no pygame.

```python
from collections.abc import Sequence

from party.ui.node import BoxNode, Colour, ImageNode
```

- `Sequence` é o tipo de qualquer coisa com ordem que se percorre, uma lista ou um tuplo ([bases: Variáveis e type hints](../../../bases.md#variáveis-e-type-hints)).
- Do `node.py` vêm o fundo (`BoxNode`), as linhas (`ImageNode`) e o tipo das cores. Este ficheiro não importa o pygame: só arruma nós, e são os nós que desenham.

### `centred`: onde começa uma coisa para ficar ao meio

**Problema:** centrar uma linha num fundo, ou um painel no ecrã, é a mesma conta. Escrita em cada sítio, um arredondava de uma maneira e outro de outra, e as peças ficavam a um píxel umas das outras.

```python
def centred(outer: int, inner: int) -> int:
    """How far from the start of `outer` pixels a thing of `inner` pixels starts, to sit in the
    middle. Integer division rounds down, as pygame does with a positive fraction of a pixel (a
    negative one it cuts toward zero)."""
    return (outer - inner) // 2
```

- O espaço que sobra (`outer - inner`) divide-se pelos dois lados. Uma linha de 40 px num fundo de 100 px começa a 30 px da borda.
- **O `//` é a divisão inteira**, que arredonda para baixo. Com 41 px em 100, sobram 59, e a linha começa a 29, e não a 29,5. O pygame também desenhava a 29: deita fora a parte decimal de uma posição positiva. Assim, os menus ficaram iguais, píxel a píxel, ao que eram antes da árvore.
- **Uma coisa maior do que o espaço começa antes dele:** 15 px em 10 dá −3 (−2,5 arredondado para baixo). O pulso do golo, mais alto do que o número, usa este caso.
- **As diferenças para antes da árvore vêm deste arredondamento.** Com um valor negativo, o `//` arredonda para baixo (−2,5 dá −3), e o pygame cortava para o zero (−2). Na janela do jogo, fixa em 800×600, os 3 primeiros dos 12 tamanhos do pulso do golo (os primeiros 100 ms) saem pelo topo do ecrã e ficam 1 px mais acima do que antes ([`hud.md`](../core/hud.md)). Noutros tamanhos de janela, que o jogo não usa, há outra diferença: antes, o meio do ecrã e a centragem eram duas metades com decimais (400,5 e 7,5, por exemplo), que somadas davam um píxel inteiro antes do corte; o `centred` arredonda cada uma para baixo, e o pulso e o «TU» ficam 1 px à esquerda. Igualar o antigo obrigava a guardar meios píxeis nos nós ([`node.md`](node.md)).

### `column`: as linhas empilhadas num fundo

**Problema:** o painel dos menus e o do resultado empilham linhas de cima para baixo, cada uma centrada, com uma folga à volta. O fundo tem de ter o tamanho certo, e as linhas têm de se mexer com ele.

```python
def column(lines: Sequence[ImageNode], gap: int, padding: int, colour: Colour, min_width: int = 0) -> BoxNode:
    """Scene graph (P9 p.16): `lines` stacked top to bottom, `gap` pixels apart, each centred
    across a backdrop with `padding` pixels around them. The backdrop is as wide as the widest
    line, or `min_width` if wider (room for a menu's marker). The lines become the backdrop's
    children, placed relative to it, so moving the backdrop moves them all."""
    if not lines:
        raise ValueError("a column needs at least one line")
    width = max(min_width, *(line.size[0] for line in lines)) + 2 * padding
    height = sum(line.size[1] for line in lines) + gap * (len(lines) - 1) + 2 * padding
    box = BoxNode((width, height), colour)
    top = padding
    for line in lines:
        line.offset = (centred(width, line.size[0]), top)
        box.add(line)
        top += line.size[1] + gap
    return box
```

- **Sem linhas não há painel:** `ValueError`. Um painel vazio seria um erro de quem o chama.
- **A largura** é a da linha mais larga, mais a folga (`padding`) dos dois lados. O `min_width` serve o menu: o fundo tem de ter espaço para o marcador «>» dos dois lados da linha mais larga, mesmo quando ela não está escolhida. O `max(min_width, *(...))` compara o mínimo com a largura de cada linha; o `*` espalha as larguras como argumentos ([bases: Funções](../../../bases.md#funções)).
- **A altura** soma as linhas, as folgas entre elas (`gap`, uma a menos do que as linhas) e a folga de cima e de baixo.
- **O ciclo** põe cada linha centrada na largura do fundo, à altura `top`, e junta-a ao fundo como filha. Depois desce a altura da linha mais a folga. As posições são relativas ao fundo: mudar o `offset` do fundo leva as linhas todas (P9 p.16, [`node.md`](node.md)).
- **Devolve o fundo**, que é a raiz do ramo. Quem o chama só tem de o pôr no sítio.
- **Corre uma vez por painel**, quando o menu ou o resultado se montam, e nunca em cada frame.
- No menu, a `gap` é a `LINE_GAP` (12 px) e a folga a `PANEL_PADDING` (32 px). No resultado, a `gap` é 0, porque o espaço da própria letra chega (`RESULT_LINE_GAP`), e a folga é 24 px.

## Matéria usada

| Tópico | Slides | No código |
|---|---|---|
| Scene graph: os objetos agrupados numa hierarquia | P9 p.16 | `column`: as linhas são filhas do fundo e mexem-se com ele |
| Coesão | P3 | a conta da disposição vive num sítio só, partilhada pelo menu, pelo HUD e pelo painel dos contadores da rede |

Fora dos slides: as posições relativas ao pai, o arredondamento para baixo da divisão inteira e a regra de só partilhar código no segundo uso real.

## O que dizer na defesa

- "O painel é um ramo da árvore: o fundo é o pai, e as linhas são filhas, cada uma centrada em relação ao fundo. O ecrã só põe o fundo no sítio."
- "O menu, o resultado do HUD e o painel dos contadores da rede usam a mesma `column`. Antes, o menu e o HUD tinham cada um a sua cópia da conta."
- "Centramos em píxeis inteiros, com divisão inteira, porque o pygame deita fora a parte decimal. Assim os menus ficaram iguais, píxel a píxel, ao que eram antes."

## Perguntas que o docente pode fazer

1. **Porque é que o fundo do menu é mais largo do que a linha mais larga?** Porque tem de caber o marcador «>» à esquerda de qualquer linha. Com espaço para ele dos dois lados, a linha continua centrada, e mudar a escolha não mexe no tamanho do painel nem nas outras linhas.
2. **Porque é que a `column` não desenha nada?** Porque só monta o ramo. Quem desenha são os nós, em cada frame ([`node.md`](node.md)). A `column` corre uma vez, quando o painel nasce.
3. **O que mudou com a árvore, no que se vê?** Os menus, os painéis e o resultado ficaram iguais, píxel a píxel, comparados com a versão anterior em 64 estados e 3 tamanhos de janela. Na janela do jogo (800×600), só os primeiros 100 ms do pulso do golo diferem, 1 px acima, por causa do arredondamento de um número negativo. Noutros tamanhos de janela, que o jogo não usa, o pulso e o «TU» podem ficar 1 px à esquerda, por causa das metades.
4. **Porque não um `round`?** O `round` do Python arredonda os meios para o número par mais próximo (29,5 dá 30, 28,5 dá 28), e o pygame corta. Com o `//`, as posições positivas dão o mesmo do pygame.
