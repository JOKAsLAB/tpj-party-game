# P9 Game engines, no nosso código

**Em resumo:** um engine arruma o que aparece no ecrã numa árvore: um grupo tem peças, e mexer no grupo leva as peças com ele. No nosso jogo, os menus e o marcador já funcionam assim. Cada painel é um fundo com as linhas penduradas, e a seta da escolha está pendurada na linha escolhida. Este ficheiro explica a matéria da P9 tal como está no código. Cada tópico entra quando o código entra; por agora há o scene graph (ADR 0035).

Os slides são os da P9, «Game Engines», de Diogo Gomes (16 páginas).

## Scene graph: a interface como uma árvore de nós (p.16)

### O conceito

- Uma **árvore**, em programação, arruma coisas umas dentro das outras, como as pastas de um computador: uma pasta tem ficheiros e outras pastas, e mover a pasta leva tudo o que está dentro. Cada elemento é um **nó**. O nó de cima é o **pai**, os de baixo são os **filhos**, o primeiro de todos é a **raiz**, e um nó sem filhos é uma **folha**.
- A P9 p.16 diz que o **scene graph** é uma estrutura de dados muito usada nos jogos. Diz como os objetos do jogo se relacionam: o grafo mostra a hierarquia dos objetos, em nós. Serve porque organiza e agrupa os objetos de forma que o programa chega facilmente aos dados para os desenhar. E é fácil de perceber, de implementar e de gerir em memória.
- A figura da p.16 tem o `World` na raiz, com uma luz, uma câmara e grupos de malhas (os modelos 3D) por baixo.
- **O que não vem do slide:**
  - Cada nó guarda a sua posição em relação ao pai, e não ao ecrã. É assim que os engines usam a árvore: no Godot, por exemplo, a posição de um `Node2D` conta a partir do pai.
  - O desenho desce da raiz: cada nó desenha-se antes dos filhos, e os filhos pela ordem em que entraram. O que se desenha depois fica por cima. É o *algoritmo do pintor*: pinta-se primeiro o fundo e depois o que está à frente, como num quadro.
  - Um nó escondido esconde também tudo o que tem por baixo.

Um exemplo pequeno, em Python, com as posições em relação ao pai:

```python
class Node:
    def __init__(self, x: int, y: int, parent: "Node | None" = None) -> None:
        self.x, self.y, self.parent = x, y, parent

    def position(self) -> tuple[int, int]:
        """Where the node is on the screen: its offset plus its parent's position."""
        if self.parent is None:
            return self.x, self.y
        px, py = self.parent.position()
        return px + self.x, py + self.y


panel = Node(100, 50)
line = Node(10, 20, panel)
print(line.position())  # (110, 70)
panel.x = 300  # move the panel only
print(line.position())  # (310, 70): the line went with it
```

- A linha está 10 píxeis à direita e 20 abaixo do painel. Ninguém lhe diz onde fica no ecrã: soma-se o deslocamento dela à posição do pai.
- Muda-se só o painel, e a linha vai junto. É esta a vantagem: quem mexe num grupo não precisa de saber o que está dentro.
- O `position` chama-se a si próprio, no pai, até chegar à raiz. Uma função que se chama a si própria é **recursiva** ([bases: Funções](bases.md#funções)).

### Onde está no nosso código

- **`party/ui/node.py`:** o `Node` guarda o deslocamento ao pai, em píxeis inteiros, os filhos pela ordem do desenho e se está visível. O `ImageNode` mostra uma imagem, como um texto já escrito, e o `BoxNode` pinta um retângulo de uma cor. Explicação em [`codigo/party/ui/node.md`](codigo/party/ui/node.md).

```python
    def draw(self, surface: pygame.Surface, parent_x: int = 0, parent_y: int = 0) -> None:
        if not self.visible:
            return
        x = parent_x + self.offset[0]
        y = parent_y + self.offset[1]
        self._draw_self(surface, x, y)
        for child in self._children:
            child.draw(surface, x, y)
```

- Um nó escondido sai logo, e os filhos dele não se desenham.
- A posição no ecrã é a do pai mais o deslocamento do nó. Vai-se somando enquanto o desenho desce, por isso nenhum nó guarda a posição no ecrã.
- O nó desenha-se a si próprio (`_draw_self`) e só depois os filhos, pela ordem da lista: o algoritmo do pintor. Um `Node` simples não desenha nada, só agrupa; o `ImageNode` e o `BoxNode` redefinem o `_draw_self` (herança, P3).

- **`party/ui/panel.py`:** a `column` faz um painel, um `BoxNode` de fundo com as linhas por cima, umas por baixo das outras e cada uma centrada. As linhas são filhas do fundo, por isso mexer o fundo leva-as. Serve o painel dos menus e o resultado do HUD. Explicação em [`codigo/party/ui/panel.md`](codigo/party/ui/panel.md).
- **`party/screens.py`:** o `MenuPanel` é o painel dos menus. O marcador «>» é filho da linha escolhida, com um deslocamento fixo à esquerda dela. Escolher outra linha muda-o de pai e troca a imagem das duas linhas (a cor da escolha), sem escrever texto. O `draw_panel` só põe a raiz do painel no sítio; a árvore põe o resto. Explicação em [`codigo/party/screens.md`](codigo/party/screens.md).
- **`party/core/hud.py`:** o HUD monta a sua árvore uma vez, ao nascer. Explicação em [`codigo/party/core/hud.md`](codigo/party/core/hud.md).

```text
raiz
├── centro (meio do ecrã, a SCORE_TOP do topo)
│   ├── lado esquerdo: número, pulso (escondido) e, se este PC joga à esquerda, «TU»
│   └── lado direito: número, pulso (escondido) e, se este PC joga à direita, «TU»
└── resultado (centrado no ecrã), só depois de alguém ganhar
```

- Quando o número da esquerda fica mais largo, o HUD volta a pôr o lado esquerdo no sítio, e o número e o «TU» vão com ele.
- O pulso do golo é um nó escondido ao lado do número. Durante o pulso, troca-se qual dos dois está visível.
- **Os testes:** o [`test_node.md`](codigo/tests/test_node.md) prova as posições e a ordem do desenho com árvores de dois ou três nós; o [`test_panel.md`](codigo/tests/test_panel.md), o tamanho e as linhas do painel; o `MenuPanelTest`, no [`test_screens.md`](codigo/tests/test_screens.md), que o marcador segue a escolha; e o `HudPlacesTest`, no [`test_hud.md`](codigo/tests/test_hud.md), onde fica cada peça do HUD.

### Porquê assim, e o que ficou de fora

- **Antes, cada ecrã fazia as contas das posições à mão** no seu `draw`. O `render_panels` fazia uma imagem do painel inteiro para cada opção, já com a escolha marcada, e o HUD repetia a mesma arrumação no painel do resultado. Agora as contas vivem num sítio só: cada nó diz onde fica em relação ao pai, e a árvore soma.
- **Píxeis inteiros.** Com inteiros, um filho fica sempre à mesma distância, em píxeis, do pai. O pygame deita fora a parte decimal de cada posição que desenha; com décimas, um filho a meio píxel do pai caía no píxel do pai ou no seguinte, conforme o sítio do pai. O `centred` arredonda para baixo, como o pygame faz com as posições positivas, e foi isso que deixou os menus iguais aos de antes, píxel a píxel.
- **Ficou de lado guardar cada ramo numa imagem** e só a refazer quando um filho muda (a ideia do *Dirty Flag*, que não está na P4). Era otimizar sem medir: a parte mais cara medida é 0,54% do frame (Números, a seguir). O HUD guarda o texto e as posições até mudarem, que é a mesma ideia por outra razão (pergunta 8).
- **Ficou de lado pôr o frame inteiro na árvore**, com a arena por baixo da raiz, como na figura da p.16. Saía da issue #17, e a arena não tem hierarquia: as posições do disco e dos tacos vêm da física em cada tick, e o desenho do hóquei só as lê ([`p04_padroes.md`](p04_padroes.md), Double Buffer). A luz e a câmara da figura também não têm par no nosso jogo: é 2D, sem luz, e a janela é a pista.

### Números

- **Na janela do jogo, o ecrã quase não mudou.** Comparámos com a `main`, ao píxel, 64 estados em 3 tamanhos de janela. A janela do jogo é fixa em 800×600 (não se redimensiona). Nela, os menus, os painéis, os fins, o «TU» e o resultado ficam iguais. Só os 3 primeiros dos 12 tamanhos do pulso do golo (os primeiros 100 ms) ficam 1 píxel mais acima. Saem pelo topo do ecrã, e a árvore arredonda o deslocamento negativo para baixo (−4,5 dá −5), enquanto o pygame cortava para o zero (−4).
- **Noutros tamanhos de janela, que o jogo não usa**, o pulso e o «TU» também podem ficar 1 píxel ao lado. Antes, duas metades (o meio do ecrã e a centragem) somavam-se com decimais e davam um píxel inteiro antes do corte do pygame. A árvore arredonda cada metade para baixo. A explicação está no [`panel.md`](codigo/party/ui/panel.md).
- **O desenho ficou mais caro, e continua barato.** Medido com `python -m tools.measure_draw` ([`measure_draw.md`](codigo/tools/measure_draw.md)), antes e depois da árvore:

| Desenho | Antes | Depois | Parte de um frame a 60 FPS (16,6 ms), depois |
|---|---|---|---|
| Menu principal (com o fundo da janela) | 70 µs | 90 µs | 0,54% |
| Opções do fim | 12,6 µs | 31,5 µs | 0,19% |
| HUD, marcador | 2,0 µs | 2,7 µs | 0,02% |
| HUD, com «TU» | 2,7 µs | 3,5 µs | 0,02% |
| HUD, com o resultado | 25 µs | 86 µs | 0,52% |

- O aumento vem do texto. Antes, o texto ficava misturado com o fundo uma vez, na imagem pronta de cada painel. Agora o fundo pinta-se e cada linha mistura-se com ele em cada frame, porque as letras têm as bordas suavizadas. Não se otimiza: cada parte custa no máximo meio por cento do frame. No fim da partida, o resultado e as opções desenham-se juntos, e somados dão cerca de 118 µs, 0,7% do frame, mais a arena (soma das partes, não medida de uma vez).

### O que dizer na defesa

- "A interface é um scene graph, da P9 p.16: uma árvore de nós. Cada nó guarda a posição em relação ao pai, e o desenho soma os deslocamentos enquanto desce da raiz. As posições relativas ao pai não estão no slide: é como os engines usam a árvore, por exemplo o `Node2D` do Godot."
- "Mexer num pai leva os filhos. O marcador do menu é filho da linha escolhida, por isso mudar a escolha é mudá-lo de pai; o «TU» é filho do lado do número, por isso segue o número quando ele cresce."
- "Na janela do jogo, o ecrã ficou igual ao de antes, píxel a píxel, menos os primeiros 100 ms do pulso do golo, que ficam um píxel acima. O desenho ficou mais caro, mas fica abaixo de 1% do frame, por isso não otimizámos."

### Perguntas que o júri pode fazer

1. **Porquê uma árvore, e não as posições calculadas em cada ecrã?** Porque as contas viviam espalhadas: cada ecrã centrava as suas linhas, e o HUD repetia-as no resultado. Na árvore, cada nó diz só onde fica em relação ao pai, e mexer num grupo leva tudo o que tem dentro.
2. **O que é que vem do slide e o que é vosso?** Do slide vem a hierarquia de nós que agrupa os objetos para os desenhar (p.16). As posições relativas ao pai vêm dos engines; o algoritmo do pintor, os píxeis inteiros e a forma de testar são nossos.
3. **Porque é que a arena não está na árvore, como na figura?** Porque não tem hierarquia: o disco e os tacos não estão pendurados em nada, e as posições deles vêm da física em cada tick. Pô-los na árvore era copiar posições do estado para os nós em cada frame, sem ganhar nada.
4. **Ficou mais lento. Porque não otimizaram?** Porque a parte mais cara medida é o menu principal, com 90 µs, 0,54% de um frame a 60 FPS; no fim da partida, o resultado e as opções somam cerca de 118 µs, 0,7%. As regras do projeto pedem medição antes de otimizar, e a medição diz que não compensa. Se compensasse, o passo seguinte era guardar cada ramo numa imagem e só a refazer quando um filho muda.
5. **Como sabem que o ecrã não mudou?** Desenhámos 64 estados em 3 tamanhos de janela com a `main` e com a árvore, e comparámos píxel a píxel. Na janela do jogo, a única diferença é a de um píxel nos primeiros 100 ms do pulso do golo. Noutros tamanhos de janela, que o jogo não usa, o pulso e o «TU» podem ficar um píxel ao lado. Sabemos de onde vem: o arredondamento de posições negativas e de metades.
6. **Que diferença tem para o `Node2D` do Godot?** O `Node2D` guarda posição, rotação e escala em relação ao pai. O nosso nó guarda só a posição, em píxeis inteiros, porque a interface não roda nem muda de escala.
7. **Um nó pode ter dois pais?** Não. Pô-lo debaixo de outro tira-o do primeiro, e pô-lo debaixo de si próprio, ou de um nó que está debaixo dele, dá erro, porque a árvore dava a volta a si própria e o desenho nunca acabava ([`node.md`](codigo/party/ui/node.md)).
8. **Rejeitaram o Dirty Flag por ser otimizar sem medir, mas o HUD guarda o texto e as posições até mudarem. Não é o mesmo?** É a mesma ideia, com outro custo e outra razão. Guardar o texto é obrigatório: o `render` do pygame cria uma imagem nova em cada chamada, e as regras do projeto não deixam criar objetos a cada frame nos caminhos quentes. Guardar as posições custa uma comparação por frame. A opção B guardava os píxeis já compostos de cada ramo, e cada mudança num nó tinha de avisar os pais acima dele para refazerem a imagem: mais código e mais memória, para poupar um custo que a medição diz ser menos de 1% do frame.

## Tópicos da P9 que ainda não estão no código

- **Actor e componentes** (pp.4, 7–8): as entidades feitas de componentes entram com o jogador da Pinta.
- **ECS e data oriented design** (p.8): as gotas da Pinta, em arrays, comparadas com sprites.
- **Singletons** (p.5): o projeto não os usa, por regra do `CLAUDE.md`. Os serviços (áudio, rede) chegam pelo Service Locator, que entra com a issue #16.
- **Subsistemas** (pp.9–15): que módulo faz de rendering, física, som, IA e rede, no README.
