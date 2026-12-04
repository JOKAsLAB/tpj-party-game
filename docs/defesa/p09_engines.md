# P9 Game engines, no nosso código

**Em resumo:** um engine arruma o que aparece no ecrã numa árvore: um grupo tem peças, e mexer no grupo leva as peças com ele. No nosso jogo, os menus e o marcador já funcionam assim. Cada painel é um fundo com as linhas penduradas, e a seta da escolha está pendurada na linha escolhida. As gotas de tinta da Pinta guardam-se de outra maneira: em vez de uma ficha por gota, uma lista por característica (todas as posições juntas, todas as velocidades juntas). Este ficheiro explica a matéria da P9 tal como está no código. Cada tópico entra quando o código entra; por agora há o scene graph (ADR 0035) e o ECS (ADR 0040).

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

**Problema:** mexer num grupo tem de levar tudo o que está dentro, sem mudar cada peça à mão; cada nó guarda só a posição em relação ao pai, e a do ecrã soma-se a subir até à raiz.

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

**Problema:** desenhar a árvore toda, cada nó no sítio certo e pela ordem certa, sem nenhum guardar a posição no ecrã; o `draw` desce da raiz, soma os deslocamentos e desenha cada nó antes dos filhos.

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

## ECS e data oriented design: as gotas da Pinta (pp.7–8)

### O conceito

- Num jogo, cada coisa que existe (um jogador, uma bola, uma gota de tinta) chama-se uma **entidade**. A P9 p.7 chama-lhe *actor* e diz que há duas maneiras de a construir.
- **Hierarquia de classes** (p.7 e p.8): cada entidade é um objeto de uma classe, e as classes herdam umas das outras. É fácil partilhar comportamento, mas a herança traz problemas: o *diamond problem* (uma classe que herda de duas que herdam da mesma) e cadeias de herança sem fim.
- **Entity Component System, ECS** (p.7 e p.8): a entidade não tem código. Tem **componentes**, que são só dados (a posição, a velocidade, a cor). O trabalho é feito por **sistemas**, que correm sobre os componentes de todas as entidades: um sistema de física, um de desenho, um de colisões.
- Uma imagem do dia a dia: numa escola, a hierarquia é uma ficha por aluno, com tudo lá dentro. O ECS é uma pauta por disciplina: uma folha com as notas de Matemática de todos, outra com as de Física. Para fazer a média de Matemática, basta uma folha.
- **Data oriented design, DOD** (p.8): o slide diz que o ECS encaixa bem nesta ideia. Convém juntar os dados parecidos uns ao lado dos outros na memória, para o processador falhar menos vezes a **cache** (a memória pequena e rápida que tem ao lado). Se as posições de todas as gotas estão seguidas, o processador lê-as de enfiada.
- **O que não vem do slide:** em C ou C++, o DOD é o que dá velocidade ao ECS. Em Python (CPython), cada número que se lê de um array passa a ser um objeto `float` novo, e esse trabalho do interpretador pesa mais do que a cache. Por isso, em Python, os arrays poupam memória mas não ganham tempo a um objeto simples por gota. Medimo-lo (Números, a seguir).

Um exemplo pequeno: as mesmas duas gotas como objetos e como componentes.

**Problema:** mexer muitas gotas iguais de uma vez; em vez de um objeto por gota, guarda-se um array por campo, e um ciclo, o sistema, corre-os todos.

```python
from array import array

# One object per drop: each drop keeps its own fields.
class Drop:
    def __init__(self, x: float, vx: float) -> None:
        self.x, self.vx = x, vx

objects = [Drop(0.0, 10.0), Drop(5.0, -2.0)]
for drop in objects:
    drop.x += drop.vx * 0.5

# The same drops as components: one array per field; drop i is index i.
x = array("d", [0.0, 5.0])
vx = array("d", [10.0, -2.0])
for i in range(len(x)):  # the "move" system
    x[i] += vx[i] * 0.5

print([drop.x for drop in objects], list(x))  # [5.0, 4.0] [5.0, 4.0]
print(x.itemsize, len(x.tobytes()))           # 8 16
```

- Nos objetos, cada gota guarda os seus campos. Nos componentes, há um array por campo, e a gota 1 é o índice 1 de todos os arrays.
- O ciclo de baixo é um **sistema**: mexe o componente `x` de todas as gotas, com o componente `vx`.
- O `array("d", ...)` da biblioteca padrão guarda números `double` (8 bytes cada) seguidos, e não objetos. Duas gotas ocupam 16 bytes no array `x` ([bases: Números especiais](bases.md#números-especiais-nan-infinito-e-float32), sobre o `float`).

### Onde está no nosso código

- **`party/minigames/paint/drops.py`:** a `Drops` guarda os componentes de todas as gotas no ar: `seat`, `x`, `y`, `z`, `vx`, `vy` e `vz`, um `array` cada. Os sistemas são duas funções: `fly` (o voo em arco) e `land` (a gota que chegou ao chão pinta e sai). Explicação em [`codigo/party/minigames/paint/drops.md`](codigo/party/minigames/paint/drops.md).

**Problema:** fazer voar todas as gotas em cada tick sem criar objetos; o sistema `fly` corre os índices e mexe os arrays dos componentes.

```python
def fly(drops: Drops, gravity: float, dt: float) -> None:
    x, y, z, vx, vy, vz = drops.x, drops.y, drops.z, drops.vx, drops.vy, drops.vz
    fall = gravity * dt
    for index in range(drops.count):
        height = z[index] + (vz[index] - fall / 2.0) * dt
        if height > 0.0:
            x[index] += vx[index] * dt
            y[index] += vy[index] * dt
            z[index] = height
            vz[index] -= fall
        else:
            ...  # lands: moves only up to the moment it touches the floor
```

- O sistema não sabe o que é uma gota: corre os índices de 0 a `count` e mexe os arrays.
- As fórmulas são as do voo em arco da física (ADR 0036), exatas para a gravidade constante.
- **Sem objetos novos a cada tick:** os arrays fazem-se uma vez, com lugar para 16 gotas (18 até à #29, que precisou de 12 bytes do estado para os tipos de disparo). Uma gota que sai troca com a última (`remove`), e as gotas vivas são sempre as primeiras `count`.
- **`party/minigames/paint/simulation.py`:** quando uma bola cai, o `_splash` acrescenta 6 gotas; em cada tick, o `_play` chama os dois sistemas. As bolas continuam a ser `Body` da física, uma por objeto: são poucas e chocam com os jogadores ([`simulation.md`](codigo/party/minigames/paint/simulation.md)).
- **Os testes:** o [`test_paint_drops.md`](codigo/tests/test_paint_drops.md) prova o voo, a aterragem e a troca com a última; o [`test_paint_simulation.md`](codigo/tests/test_paint_simulation.md), os salpicos no jogo.
- **A comparação:** a ferramenta `tools/measure_drops.py` corre as mesmas gotas de três maneiras: o ECS do jogo, um `pygame.sprite.Sprite` por gota num `Group` (a maneira habitual no pygame), e um objeto Python simples por gota. Confirma que as três caem nos mesmos sítios ([`measure_drops.md`](codigo/tools/measure_drops.md)).

### Porquê assim, e o que ficou de fora

- **As gotas são salpicos.** Na #24 só havia bolas, no máximo 8: poucas para o ECS fazer sentido. Agora cada bola que cai atira 6 gotas (ADR 0040).
- **Ficou de lado o NumPy:** com ele, um sistema era uma conta sobre o array inteiro, feita em C, e o ECS ganhava de longe. Era uma dependência nova, e o grupo preferiu Python puro.
- **Ficou de lado o ECS em todas as entidades** (ADR 0008): o hóquei tem uns dez corpos, e os jogadores e as bolas da Pinta chocam uns com os outros na física. O ECS fica onde há muitas entidades iguais.
- **Ficou de lado tratar o array inteiro com `map`** (os operadores do módulo `operator`, que correm em C): mediu-se à parte, e a 10 000 gotas baixava de 7,0 para 4,6 ms, mais lento ainda do que os objetos (3,6 ms) e mais difícil de ler.

### Números

Medido com `python -m tools.measure_drops` a 2026-11-30, no PC do António: microssegundos por tick, o mais rápido de 3, com as gotas sempre no ar (uma nova por cada uma que cai).

| Gotas no ar | ECS, arrays | `Sprite` + `Group` | objetos, lista |
|---|---|---|---|
| 18 (o máximo do jogo na #25; 16 desde a #29) | 9,2–9,6 | 8,2–13,4 | 5,0–8,6 |
| 100 | 49–51 | 46–48 | 26–27 |
| 1 000 | 508–510 | 671–754 | 261–262 |
| 10 000 | 5 150–5 180 | 41 000–41 800 | 2 790–2 860 |

| Memória por gota, 10 000 gotas | ECS, arrays | `Sprite` + `Group` | objetos, lista |
|---|---|---|---|
| bytes | 49 | 414 | 97 |

- **Contra os sprites, o ECS ganha:** 8 vezes mais rápido a 10 000 gotas e 8 vezes menos memória. O `Group` guarda cada sprite num dicionário, e o `kill` tira-o de todos os grupos.
- **Contra objetos simples, perde em tempo:** cerca de 2 vezes mais lento. Cada `x[index]` cria um `float` novo, e cada linha do sistema faz várias leituras dessas. Num objeto com `__slots__`, o `float` já existe.
- **Em memória, ganha sempre:** 49 bytes por gota são 6 `double` e 1 byte, sem nada à volta. Um objeto tem o cabeçalho e um `float` de 24 bytes por campo.
- **No jogo** (medido na #25, com no máximo 18 gotas): o tick da Pinta passou de 69–73 para 94–96 µs e o desenho de 88–92 para 108–113 µs, 0,6% de um frame a 60 FPS. Do aumento do tick, 6–7 µs são o estado maior (mais 72 números conferidos em cada tick) e até 9 µs os dois sistemas.

### O que dizer na defesa

- "As gotas da Pinta são um ECS, da P9 pp.7–8: uma gota é só um índice, os componentes são arrays, um por campo, e os sistemas `fly` e `land` correm sobre os arrays de todas as gotas. Os arrays fazem-se uma vez, e uma gota que sai troca com a última, por isso nenhum tick cria objetos."
- "Medimos contra um `Sprite` do pygame por gota e contra um objeto simples por gota. O ECS é 8 vezes mais rápido do que os sprites e gasta metade da memória dos objetos, mas em Python é 2 vezes mais lento do que os objetos: cada leitura de um array cria um `float`. O data oriented design ganha em C; em Python, ganha em memória."

### Perguntas que o júri pode fazer

1. **Qual é a diferença entre ECS e uma hierarquia de classes?** Na hierarquia, cada entidade é um objeto com dados e código, e as classes herdam umas das outras. No ECS, a entidade é só um identificador, os componentes são só dados, e o código está nos sistemas, que correm sobre os componentes de todas as entidades (P9 p.7).
2. **O que é o data oriented design?** Arrumar os dados pela forma como o código os lê: os campos iguais de todas as entidades seguidos na memória, para o processador os ler de enfiada e falhar menos a cache (P9 p.8).
3. **Se é mais lento do que objetos, porque o usam?** Porque é a matéria, porque não cria objetos em cada tick e porque gasta metade da memória. Com 18 gotas, a diferença é de 4 µs por tick, 0,03% do frame. Medimos e dizemos o resultado: em Python, o ganho de velocidade do DOD perde-se no interpretador.
4. **Onde está a entidade?** Não há objeto: a gota 3 é o índice 3 de todos os arrays. Por isso, quando uma gota sai, a última passa para o lugar dela, para os índices vivos continuarem seguidos.
5. **Porque é que as bolas não estão no ECS?** Porque são poucas (até 8) e são corpos da física: o mundo da física dá-lhes o voo e a aterragem, e podem chocar com os jogadores. As gotas não chocam com nada.
6. **Como sabem que as três versões fazem o mesmo?** A ferramenta conta as gotas que caem e soma onde caíram, nas três. Se não forem iguais, escreve «NO» na tabela.
7. **E se houver mais de 16 gotas?** Não cabem no estado, que tem de caber num datagrama (P8). Um salpico que não encontra lugar fica com menos gotas. Há um teste que dispara o mais depressa possível e confirma que nunca passam de 16.

## Subsistemas e dependências (pp.4–6 e 9–16; P3 pp.7–9)

### O conceito

Uma engine é feita de partes com uma tarefa cada, os subsistemas: o desenho (rendering, p.10), a física (p.11), o som (p.12), o scripting (p.13), a IA (p.14), a rede (p.15) e o scene graph (p.16). A P9 p.4 dá três formas de as ligar, que se podem misturar: atores com componentes, Singletons que todos leem (com o custo da p.5: as dependências ficam escondidas e os testes custam mais) e middleware a que cada parte se inscreve (p.6).

Para julgar as ligações, a P3 dá duas medidas. A coesão (p.7) diz se o que está junto num módulo faz uma só coisa; o slide dá a funcional como a mais desejável e a coincidental como a menos. O acoplamento (p.9) diz como um módulo depende de outro: desde mexer nos detalhes internos dele (content) até só lhe passar dados (data) ou mensagens (message). A P3 p.8 desenha-as num diagrama de relações: caixas e setas.

### Onde está no nosso código

No README, secção [Pacotes, dependências e subsistemas](../../README.md#pacotes-dependências-e-subsistemas): o diagrama dos pacotes, com as setas de quem importa quem, e uma tabela com o sítio de cada subsistema, a coesão e o acoplamento.

- **Actor feito de componentes** (p.7): o jogador da Pinta, explicado em [`p04_padroes.md`](p04_padroes.md#component-pp3233) (ADR 0041).
- **Singletons** (p.5): nenhum, por regra do `CLAUDE.md`. O áudio e as imagens pedem-se ao Service Locator, o único ponto global; a sala de rede chega pelo construtor (ADR 0028 e 0034).
- **Middleware** (p.6): os eventos de jogo, onde o HUD, o fluxo e o som se inscrevem (ADR 0033).

### Porquê assim, e o que ficou de fora

As setas só descem e não há ciclos: a física e a árvore de nós não sabem nada do jogo, e por isso testam-se sozinhas e servem os três minijogos. Ficaram dois pontos fracos, de propósito: o locator é acoplamento common (todos partilham um objeto), aceite para o áudio não passar por objetos que não o usam; os renderers e a IA têm acoplamento stamp (recebem o estado inteiro e usam uma parte), o preço de um só contrato, o `State`, para todos os que leem a partida.

### O que dizer na defesa

- "O jogo divide-se em pacotes que só dependem para baixo: a física e a interface não conhecem o jogo, a rede só conhece o núcleo, e a `app.py` monta tudo. Cada subsistema da P9 tem o seu sítio, e a tabela do README diz qual."
- "O acoplamento mais apertado no jogo é o common do Service Locator, só para o áudio e as imagens. O resto é sobretudo acoplamento de dados: comandos para dentro, um estado imutável para fora."

### Perguntas que o júri pode fazer

1. **Que acoplamento há entre a IA e o minijogo?** De dados: a IA lê o `State` e devolve comandos, como o teclado. Na verdade é stamp, porque recebe o estado inteiro e usa uma parte. O minijogo nem sabe que é uma IA.
2. **Onde está o scripting?** Nos power-ups do hóquei: cada um é um pequeno programa em `powerups.json`, que uma máquina de pilha corre (Bytecode, P4 p.27). É uma linguagem de baixo nível, e não de alto nível como a do slide.
3. **Como sabem que não há ciclos de importação?** Lemos todos os `import` de `party/` com o módulo `ast` do Python e juntámo-los por pacote: as setas só descem. O Python também avisava, com um erro de importação parcial, num ciclo que se usasse ao importar.
