# Paragem 5: hóquei

**Em resumo:** o hóquei foi o primeiro minijogo e é o que tem mais coisas para mudar. Esta paragem responde à pergunta que o docente deu como exemplo, «onde está o mapa e, se eu quiser mudar, como faço», e mostra a pista, os obstáculos, os power-ups e a IA. Quase tudo o que se afina está em constantes no topo do `simulation.py` e em dois ficheiros JSON.

## 1. A pista e as regras

**Abrir:** `party/minigames/hockey/simulation.py` (Ctrl+P, `hockey/simulation`), linhas 25 a 36.

```python
ARENA_WIDTH: float = float(WINDOW_WIDTH)  # the rink fills the window; the left half is the first player's
ARENA_HEIGHT: float = float(WINDOW_HEIGHT)
PUCK_RADIUS: float = 12.0
PADDLE_RADIUS: float = 30.0  # world units: two and a half pucks, a tenth of the arena's height across
PADDLE_WALL_GAP: float = 1.0  # world units the paddle keeps off the walls, so the physics never pushes it
PADDLE_REACH: float = PADDLE_RADIUS + PADDLE_WALL_GAP  # how close the paddle's centre comes to an edge
PADDLE_SPEED: float = 400.0  # world units per second at full stick
PADDLE_START_INSET: float = 100.0  # distance from each paddle's back wall at the start
GOALS_TO_WIN: int = 5  # design.md: the first to score five goals wins the match
GOAL_WIDTH: float = 200.0  # a third of the short wall; a paddle standing still shuts 84 of it
GOAL_TOP: float = (ARENA_HEIGHT - GOAL_WIDTH) / 2  # each goal's mouth is centred on its short wall
GOAL_PAUSE: float = 1.0  # seconds the world stands still after a goal, for both players to see it
```

**Dizer:** «As medidas da pista e as regras estão no topo do `simulation.py`, em constantes. A pista tem 800 por 600 unidades, e uma unidade é um píxel: é o tamanho da janela, escrito em `party/core/window.py`, e a pista enche-a. O taco anda a 400 unidades por segundo, ganha quem marcar primeiro 5 golos, e a baliza tem 200 de largura, um terço da parede curta. Para uma partida mais curta, `GOALS_TO_WIN = 3`. Para uma baliza maior, sobe-se o `GOAL_WIDTH`: as paredes, o desenho e a IA acompanham, porque todos leem esta constante. Estão aqui, no topo, porque é a regra do projeto: nada de números soltos no meio do código.»

**Perceber:**

- As paredes são seis retângulos parados, por fora da pista: um ao longo de cada lado comprido e dois em cada lado curto, com a boca da baliza aberta entre eles (`_walls`, linhas 64 a 79).
- Há golo quando o disco está todo para lá da linha (`goal_holding_puck`, linha 85). Depois, tudo para durante `GOAL_PAUSE`, 1 s, e serve quem sofreu.
- O disco escorrega com atrito (`PUCK_FRICTION`, linha 44) e sai de um choque com as paredes, os tacos ou o L com 90% da velocidade com que se aproximava (`PUCK_RESTITUTION`, linha 43); de uma barra, com 60%, porque um choque usa o ressalto menor dos dois corpos. Um disco parado 3 s é servido outra vez (`DEAD_PUCK_SECONDS`, linha 40), porque pode ter parado onde nenhum taco chega.
- Cada taco fica na sua metade: a física pode empurrá-lo, e o `confine` (linha 187) põe-no outra vez do seu lado.

<a id="p5-mapa"></a>
## 2. O mapa

**Abrir:** `party/minigames/hockey/obstacles.json` (Ctrl+P, `obstacles.json`); depois `obstacles.py`, linhas 15 a 36.

```json
{
  "types": {
    "l_piece": {
      "outline": [[0, 0], [20, 0], [20, 100], [80, 100], [80, 120], [0, 120]],
      "restitution": 1.0,
      "colour": [120, 130, 150]
    },
    "bar": {
      "outline": [[-50, -8], [50, -8], [50, 8], [-50, 8]],
      "restitution": 0.6,
      "colour": [150, 120, 100]
    }
  },
  "arena": [
    {"type": "l_piece", "x": 360, "y": 60, "angle": 0},
    {"type": "bar", "x": 330, "y": 470, "angle": 0.5},
    {"type": "bar", "x": 470, "y": 470, "angle": -0.5}
  ]
}
```

**Dizer:** «O mapa do hóquei é este ficheiro. Em cima estão os tipos de obstáculo, a peça em L e a barra, cada um com o contorno, o ressalto e a cor. Em baixo está a arena: cada obstáculo, com o tipo, a posição e o ângulo. Para mudar o mapa, muda-se só este ficheiro: mexer num `x` move um obstáculo, e juntar uma linha à `arena` junta outro. O código não muda, porque a física, o desenho, o modo de debug e a previsão da IA leem todos a mesma lista. Na matéria, é o **Type Object** da P4: o tipo de um obstáculo é um objeto feito de dados, e não uma classe nova.»

**Perceber:**

- O contorno são os cantos do obstáculo, em unidades, à volta do seu ponto de referência; o `x` e o `y` da arena dizem onde fica esse ponto. A barra tem o ponto no meio: vai de −50 a 50 em x e de −8 a 8 em y. O L tem o ponto no canto de cima à esquerda, por isso fica entre x 360 e 440 e y 60 e 180, em cima da linha do meio, que está em x 400.
- O ângulo está em radianos: 0,5 são cerca de 29°. Como no ecrã o y cresce para baixo, um ângulo positivo roda no sentido dos ponteiros do relógio (`physics/outline.py`, linha 14). As duas barras, a 0,5 e a −0,5, fazem um V em baixo, ao meio.
- O `restitution` é o ressalto, de 0 a 1. Num choque vale o menor dos dois (`physics/world.py`, linha 209): o disco tem 0,9, por isso ressalta da barra com 0,6 e do L com 0,9.
- `ObstacleType` (linhas 15 a 25) é o tipo, partilhado por todos os obstáculos desse tipo. `Obstacle` (linhas 28 a 36) é cada obstáculo posto na arena: aponta para o seu tipo e só guarda onde está.
- Ao carregar, o `load_obstacles` (linha 39) verifica o ficheiro: um tipo que não existe, um campo em falta, uma cor fora de 0 a 255, um ressalto fora de 0 a 1, um contorno que se cruza. Um erro no ficheiro para o jogo logo ao arrancar, com a explicação, e não a meio de uma partida.
- O L é a única peça côncava: tem um canto para dentro. Os testes de choque só funcionam com formas convexas, por isso o `_kind` (linha 55) parte-o em duas peças convexas (paragem 9).

## 3. Os power-ups

**Abrir:** `party/minigames/hockey/powerups.json`; depois `party/minigames/hockey/bytecode.py`, linhas 74 a 102.

```json
{
  "every_seconds": 6,
  "spots": [[400, 300], [200, 150], [600, 450], [200, 450], [600, 150]],
  "types": {
    "boost": {
      "colour": [255, 140, 40],
      "program": ["PUCK_VX", ["PUSH", 1.5], "MUL", "PUCK_VY", ["PUSH", 1.5], "MUL", "SET_PUCK_VELOCITY"]
    },
    "brake": {
      "colour": [120, 200, 255],
      "program": ["PUCK_VX", ["PUSH", 0.5], "MUL", "PUCK_VY", ["PUSH", 0.5], "MUL", "SET_PUCK_VELOCITY"]
    },
    "quick": {
      "colour": [120, 255, 120],
      "program": ["HITTER", ["PUSH", 1.5], ["PUSH", 5], "SET_PADDLE_SPEED"]
    },
    "freeze": {
      "colour": [200, 120, 255],
      "program": ["RIVAL", ["PUSH", 0.25], ["PUSH", 3], "SET_PADDLE_SPEED"]
    }
  }
}
```

```python
def run(code: Sequence[float], target: PowerUpTarget) -> None:
    """Bytecode (P4 p.27): a virtual machine reads the instructions one by one and works on a
    stack of numbers. Queries push what they read from the match; changes pop what they need."""
    stack: list[float] = []
    position = 0
    while position < len(code):
        op = Op(int(code[position]))
        position += 1
        match op:
            case Op.PUSH:
                stack.append(code[position])
                position += 1
            case Op.MUL:
                right, left = stack.pop(), stack.pop()
                stack.append(left * right)
            case Op.PUCK_VX:
                stack.append(target.puck_vx())
            case Op.PUCK_VY:
                stack.append(target.puck_vy())
            case Op.SET_PUCK_VELOCITY:
                vy, vx = stack.pop(), stack.pop()
                target.set_puck_velocity(vx, vy)
            case Op.HITTER:
                stack.append(target.hitter())
            case Op.RIVAL:
                stack.append(target.rival())
            case Op.SET_PADDLE_SPEED:
                seconds, scale, player = stack.pop(), stack.pop(), stack.pop()
                target.set_paddle_speed(int(player), scale, seconds)
```

**Dizer:** «Os power-ups também são dados, em `powerups.json`: de quantos em quantos segundos aparece um, em que sítios, e quatro tipos, cada um com a cor e o efeito. O efeito é um pequeno programa, numa linguagem nossa, que corre numa máquina virtual de pilha: é o padrão **Bytecode**, da P4. O `boost` lê a velocidade do disco, multiplica-a por 1,5 e volta a pô-la: o disco acelera. O `freeze` deixa o taco do adversário a um quarto da velocidade durante 3 s. Para um power-up mais forte, muda-se o 1,5; para um novo, junta-se um tipo com o seu programa. O programa só pode mexer no que a máquina deixa: a velocidade do disco e a dos tacos.»

**Perceber:**

- Uma **pilha** é como uma pilha de pratos: põe-se em cima e tira-se de cima. `PUSH 1.5` põe 1,5; `MUL` tira dois números e põe o produto; `SET_PUCK_VELOCITY` tira dois, o vx e o vy, e dá-os ao disco.
- O `boost`, passo a passo: `PUCK_VX` põe a velocidade em x; `PUSH 1.5` põe 1,5; `MUL` deixa vx × 1,5. O mesmo para y. No fim, `SET_PUCK_VELOCITY` tira os dois valores e o disco fica 50% mais rápido.
- `HITTER` põe o número do jogador que tocou no disco por último, e `RIVAL` o do outro. O `quick` dá ao taco de quem tocou 1,5 vezes a velocidade durante 5 s.
- Ao carregar, o `assemble` (linha 49) troca os nomes por números e conta a pilha: um programa que tirasse de uma pilha vazia, ou deixasse números para trás, é recusado logo ao arrancar.
- Quem apanha o power-up é o disco, e o efeito é para quem lhe tocou por último. Aparece um de cada vez, 6 s depois de o último ser apanhado, nos sítios e pela ordem do ficheiro (`simulation.py`, linhas 333 a 355). Não há sorteio: os dois PCs e os testes veem o mesmo.
- O programa só chega ao jogo pela porta `PowerUpTarget` (`bytecode.py`, linha 33), e quem a abre é o `_Effects`, no fim do `simulation.py`. É o que separa a linguagem do resto do código.

<a id="p5-ia"></a>
## 4. A IA

**Abrir:** `party/minigames/hockey/ai.py` (Ctrl+P, `hockey/ai`), linhas 78 a 96.

```python
TRANSITIONS: dict[tuple[Mode, Cue], Mode] = {  # the transition function, as a table (P5 p.17)
    (Mode.DEFEND, Cue.PUCK_COMING): Mode.DEFEND,  # a self-loop (P5 p.8): a shot outranks the rest
    (Mode.DEFEND, Cue.PUCK_IN_REACH): Mode.ATTACK,
    (Mode.ATTACK, Cue.PUCK_AWAY): Mode.RECOVER,
    (Mode.ATTACK, Cue.PUCK_COMING): Mode.DEFEND,
    (Mode.RECOVER, Cue.PUCK_COMING): Mode.DEFEND,
    (Mode.RECOVER, Cue.PUCK_IN_REACH): Mode.ATTACK,
    (Mode.RECOVER, Cue.AT_HOME): Mode.DEFEND,
}


OUTPUTS: dict[tuple[Mode, Cue], Sound] = {  # the output function λ of a Mealy machine, as a table (P5 pp.14-15)
    (Mode.DEFEND, Cue.PUCK_IN_REACH): Sound.AI_ATTACK,
    (Mode.RECOVER, Cue.PUCK_IN_REACH): Sound.AI_ATTACK,
    (Mode.ATTACK, Cue.PUCK_COMING): Sound.AI_ALARM,
    (Mode.RECOVER, Cue.PUCK_COMING): Sound.AI_ALARM,
    # the other rules say nothing: (RECOVER, AT_HOME) enters DEFEND as (RECOVER, PUCK_COMING) does,
    # in silence, so the sound depends on the cue too, not on the mode alone
}
```

**Dizer:** «A IA do hóquei é uma máquina de estados finita, da P5. Tem três modos: defender, atacar e recuperar. Em cada tick, lê a fotografia e vê o que está a acontecer: o disco vem aí, o disco foi-se, o disco está ao alcance, o taco está em casa. A primeira tabela diz para que modo passa. Cada modo faz uma coisa: a defender, espera onde o disco vai passar; a atacar, remata para o poste livre; a recuperar, volta ao seu sítio. Para mudar o comportamento, muda-se a tabela: sem a linha 80, nunca passa ao ataque. A segunda tabela toca um som em certas mudanças: quando parte para o ataque e quando um remate a obriga a voltar. A IA é um controlador como o teclado: lê só o que o ecrã mostra e dá os mesmos comandos.»

**Perceber:**

- **Moore e Mealy** (P5 pp.14-15): numa máquina de Moore, a saída depende só do estado; numa de Mealy, depende da transição. Aqui há as duas. O que o taco faz depende só do modo: é Moore (`_aim`, linha 247). O som depende do modo e do que aconteceu: é Mealy (`OUTPUTS`). De recuperar para defender, «estou em casa» não toca nada, e «o disco vem aí» toca o alarme.
- Os acontecimentos vêm por ordem de prioridade (`_cues`, linha 225), com o remate primeiro. O `step` (linha 99) usa o primeiro que tem regra no modo atual. Assim há uma só decisão por tick.
- Para defender, a IA prevê onde o disco vai passar: corre a física à frente, com o disco sozinho na pista, até 1,5 s (`LookAhead`, linha 115; `LOOK_AHEAD_SECONDS`, linha 51). Usa as paredes e os obstáculos do jogo (`add_arena`), por isso um mapa novo entra na previsão sem mudar nada. A IA faz de adversário, um dos papéis de NPC da P10 (pp.4–5); prever correndo a física é ideia nossa e não vem nos slides.
- Para atacar, verifica se o caminho até cada poste está livre de obstáculos, com a deteção de colisão contínua da física (`shot_is_clear`, linha 129; P6 pp.17-18).
- A IA joga com o taco da direita: `HockeyAI(seat=1)`, em `matches.py`, linha 43.

## Experimenta

Cada mudança faz-se, corre-se o jogo, joga-se o hóquei contra a IA e desfaz-se, como na paragem 1.

1. **Partidas até 3.** Em `simulation.py`, linha 33: `GOALS_TO_WIN: int = 3`. A partida acaba ao terceiro golo.
2. **Uma baliza maior.** Linha 34: `GOAL_WIDTH: float = 300.0`. As bocas das balizas ficam com metade da parede curta; as paredes, as marcas das balizas e a pontaria da IA mudam sozinhas, porque leem esta constante. Todos os testes passam.
3. **Um obstáculo novo.** Em `obstacles.json`, põe uma vírgula no fim da linha 17 e junta por baixo:

   ```json
       {"type": "bar", "x": 400, "y": 240, "angle": 0}
   ```

   Aparece uma barra deitada por cima do sítio onde o disco começa. O disco ressalta nela, a IA conta com ela, e o F3 mostra a sua forma. Sem a vírgula, o jogo não arranca: o JSON fica mal escrito, e o erro diz a linha.
4. **Barras mais inclinadas.** Nas linhas 16 e 17, troca `0.5` por `1.0` e `-0.5` por `-1.0`. O V fica mais fechado.
5. **Um boost mais forte.** Em `powerups.json`, linha 7, troca os dois `1.5` por `2.5`. O disco apanha o power-up laranja e sai disparado.
6. **Power-ups mais frequentes.** Linha 2: `"every_seconds": 2`. Aparece um novo 2 s depois de o anterior ser apanhado.
7. **Uma IA que nunca ataca.** Em `ai.py`, apaga a linha 80. A IA começa a defender e nunca sai daí, porque só se chega ao ataque por essa linha ou a partir de recuperar, e só se recupera depois de atacar. Fica à espera na baliza, e um disco parado no lado dela é servido outra vez ao fim de 3 s. Falham cerca de 30 testes da IA; o jogo corre na mesma.
8. **Uma janela maior (com custos).** Em `party/core/window.py`, linha 5: `WINDOW_WIDTH: int = 1000`; linha 6: `WINDOW_HEIGHT: int = 750`. A janela cresce, e os três campos enchem-na: a pista do hóquei, o campo da petanca e o chão da Pinta, com casas de 25 em vez de 20. Mas os obstáculos e os sítios dos power-ups estão em unidades fixas nos JSON, por isso deixam de estar ao meio, que passa a ser (500, 375). O fundo dos menus é uma imagem de 800 × 600 e só cobre o canto de cima à esquerda, até se correr `python -m tools.make_images`. O jogo corre, mas falham 16 testes; depois de redesenhar o fundo, 14, da IA do hóquei, da Pinta e da petanca, que contam com posições de 800 × 600. Se mudares só a largura para 1000, o jogo nem arranca: as casas da Pinta deixavam de ser quadradas (25 de largura, 20 de altura), e o `ValueError` diz porquê.

## Perguntas

<a id="p5-mapa-pergunta"></a>
**★ 1. Onde está o mapa, e se eu quiser mudar, como faço?**

<details><summary>Resposta</summary>

Em `party/minigames/hockey/obstacles.json`. A lista `arena` diz onde está cada obstáculo: o tipo, o `x` e o `y` em unidades (um píxel cada) e o ângulo em radianos. Para mover um obstáculo, muda-se o `x` ou o `y`; para juntar um, junta-se uma linha à lista. Não se toca em código: a física, o desenho, o debug e a IA leem todos a mesma lista (`ARENA_OBSTACLES`, `obstacles.py`, linha 68). O tamanho da pista também não está aqui: é o da janela, em `party/core/window.py`, linhas 5 e 6.

</details>

<a id="p5-pista"></a>
**★ 2. E se eu quiser uma pista maior?**

<details><summary>Resposta</summary>

A pista enche a janela, por isso sobe-se o tamanho da janela: `WINDOW_WIDTH` e `WINDOW_HEIGHT`, em `party/core/window.py` (linhas 5 e 6). A `app.py` abre a janela com eles (linha 59), e o hóquei tira dali a pista (`simulation.py`, linhas 25 e 26); as paredes, as balizas e a IA acompanham. O que não acompanha são as posições escritas nos JSON: os obstáculos e os sítios dos power-ups estão em unidades fixas e têm de se mudar à mão. A Pinta e a petanca crescem também, porque leem o mesmo tamanho. Na Pinta, a janela tem de dar casas quadradas (1000 × 750 dá casas de 25); senão, o jogo não arranca. O fundo dos menus volta a desenhar-se com `python -m tools.make_images`. O jogo corre, mas falham 14 testes, que contam com posições de 800 × 600.

</details>

<a id="p5-powerups"></a>
**★ 3. Como funcionam os power-ups? O que é o bytecode?**

<details><summary>Resposta</summary>

Cada tipo de power-up está em `powerups.json`, com a cor e o efeito escrito como um programa: uma lista de instruções. Ao carregar, o `assemble` traduz os nomes para números, que é o bytecode. Quando o disco apanha o power-up, o `run` (`bytecode.py`, linha 74) lê as instruções uma a uma e trabalha numa pilha de números: é uma máquina virtual (Bytecode, P4 p.27). O `boost` lê a velocidade do disco, multiplica por 1,5 e volta a pô-la. Vantagens: um efeito novo é só dados, não precisa de código; e o programa só pode mexer no que o `PowerUpTarget` lhe dá, por isso não estraga o resto do jogo.

</details>

<a id="p5-ia-pergunta"></a>
**★ 4. Como funciona a IA do hóquei?**

<details><summary>Resposta</summary>

É uma máquina de estados finita (P5) em `party/minigames/hockey/ai.py`, com três modos: defender, atacar e recuperar. Em cada tick, o `poll` (linha 204) lê o estado, vê os acontecimentos por ordem de prioridade (o disco vem aí, foi-se, está ao alcance, estou em casa) e a tabela `TRANSITIONS` dá o modo seguinte. Cada modo aponta o taco para um sítio: a defender, onde o disco vai cruzar a linha de guarda, previsto correndo a física à frente; a atacar, atrás do disco, alinhado com o poste livre; a recuperar, o sítio de partida. Depois dá comandos `Move`, os mesmos do teclado.

</details>

**5. Como se junta um tipo de obstáculo novo?**

<details><summary>Resposta</summary>

Junta-se uma entrada ao `types` do `obstacles.json`, com um nome, o `outline` (os cantos, em unidades, à volta do ponto de referência), o `restitution` (de 0 a 1) e a `colour` (três números de 0 a 255). Depois usa-se o nome na `arena`. O contorno não se pode cruzar; se for côncavo, a física parte-o sozinha em peças convexas. É o Type Object (P4 pp.30-31): um tipo novo é dados, não uma classe nova.

</details>

**6. Porque é que a peça em L é especial?**

<details><summary>Resposta</summary>

É a única côncava: tem um canto virado para dentro. Os testes de choque da física (SAT e GJK) só funcionam com formas convexas. Por isso, ao carregar, o `_kind` (`obstacles.py`, linha 55) parte o contorno em duas peças convexas, dois retângulos, e guarda também o invólucro convexo à volta, para um teste rápido primeiro (decomposição convexa, P6 p.12). A paragem 9 mostra como.

</details>

**7. O que acontece se eu escrever mal o `obstacles.json`?**

<details><summary>Resposta</summary>

O jogo não arranca, e o erro diz o que está mal. Um JSON mal escrito (falta uma vírgula) dá o erro do leitor de JSON, com a linha e a coluna. Um JSON bem escrito mas errado (um tipo que não existe, um campo em falta, uma cor fora de 0 a 255, um contorno que se cruza) dá um `ValueError` do `load_obstacles`, que diz qual. É de propósito: falha ao arrancar, e não com um choque estranho a meio de uma partida.

</details>

**8. Em que unidades estão os números do JSON?**

<details><summary>Resposta</summary>

Posições e tamanhos em unidades do mundo, e uma unidade é um píxel: a pista tem 800 × 600. O ângulo está em radianos: π, cerca de 3,14, é meia volta; 0,5 são cerca de 29°. Como o y do ecrã cresce para baixo, um ângulo positivo roda no sentido dos ponteiros do relógio. As cores são RGB, de 0 a 255.

</details>

**9. Como se junta um power-up novo?**

<details><summary>Resposta</summary>

Junta-se um tipo ao `types` do `powerups.json`, com a `colour` e o `program`. O programa usa as instruções do `Op` (`bytecode.py`, linhas 8 a 18). Por exemplo, um que dê ao taco de quem tocou o dobro da velocidade durante 2 s: `["HITTER", ["PUSH", 2], ["PUSH", 2], "SET_PADDLE_SPEED"]`. Os tipos aparecem à vez, pela ordem do ficheiro. Podem ser até 255, porque o tipo viaja no estado num só byte.

</details>

**10. Porque é que os power-ups aparecem sempre pela mesma ordem, e não ao acaso?**

<details><summary>Resposta</summary>

Para o jogo ser determinista: com as mesmas entradas, dá sempre o mesmo resultado. Os testes podem confirmar exatamente o que acontece, e em rede não há o risco de dois sorteios diferentes. Os sítios e os tipos vão à vez, em círculo (`simulation.py`, linhas 343 a 346).

</details>

**11. Porque é que o efeito é um programa, e não uma função em Python?**

<details><summary>Resposta</summary>

Porque assim um efeito novo é dados, e não código: escreve-se no JSON, verifica-se ao carregar e não se mexe no jogo. E a linguagem só tem as instruções que a máquina deixa: um programa não pode apagar ficheiros nem mexer no marcador, só na velocidade do disco e dos tacos. É o que a P4 diz do Bytecode (p.27): dar comportamento como dados, numa caixa fechada. O custo é ter um intérprete, mas são 30 linhas.

</details>

**12. Porque é que a IA é Moore e Mealy ao mesmo tempo?**

<details><summary>Resposta</summary>

Porque tem duas saídas diferentes. O movimento do taco depende só do modo em que está: a defender guarda, a atacar remata. Isso é uma saída de Moore, do estado (P5 pp.14-15). O som depende da transição, do modo e do acontecimento juntos: entrar em defesa porque chegou a casa não toca nada, entrar em defesa porque vem aí um remate toca o alarme. Isso é uma saída de Mealy, na tabela `OUTPUTS`.

</details>

**13. Como é que a IA sabe para onde o disco vai?**

<details><summary>Resposta</summary>

Faz uma simulação à parte: põe um disco igual, sozinho, numa cópia da pista com as mesmas paredes e obstáculos, e corre a física do jogo, tick a tick, até 1,5 s ou até o disco chegar à linha onde a IA defende (`LookAhead.crossing_y`, `ai.py`, linha 143). Os ressaltos e o atrito entram na previsão. Só o faz uma vez por remate, e não em cada tick. Isto só é possível porque a física é Python puro, sem desenho.

</details>

**14. Como se põe a IA mais fácil?**

<details><summary>Resposta</summary>

O hóquei tem uma só IA, sem níveis; os níveis estão na petanca. Para a pôr mais fraca, há várias formas. Ver menos à frente: com um `LOOK_AHEAD_SECONDS` mais pequeno (linha 51), a previsão falha mais vezes e a IA fica à altura do disco, em vez de onde ele vai passar. Mudar a tabela: sem a linha 80, nunca ataca. Não se mexe no `PADDLE_SPEED`, porque é o mesmo para os dois tacos.

</details>

**15. A IA faz batota?**

<details><summary>Resposta</summary>

Não. Lê só o `HockeyState`, a mesma fotografia que o ecrã desenha (ADR 0008), e dá os mesmos comandos que o teclado, que passam pelas mesmas regras: o taco dela tem a mesma velocidade e fica na sua metade. A previsão usa a física do jogo, que qualquer jogador também pode imaginar.

</details>

**16. Em rede, o mapa vai pela rede?**

<details><summary>Resposta</summary>

Não. O estado que o anfitrião manda só tem o que muda: o disco, os tacos, o power-up (o tipo num byte) e o marcador. Os obstáculos não mudam, por isso cada PC lê o seu `obstacles.json` e desenha-os a partir dele. Os dois PCs têm de ter a mesma versão do jogo; com JSONs diferentes, o convidado desenhava obstáculos onde a física do anfitrião não os tem.

</details>

**17. O que acontece a um disco que fica parado?**

<details><summary>Resposta</summary>

Se ficar mais lento do que 5 unidades por segundo durante 3 s, é servido outra vez, a quem tem o disco na sua metade (`_serve_stopped_puck`, `simulation.py`, linha 287). Pode ter parado onde nenhum taco chega, por exemplo atrás do L, e sem isto a partida ficava presa.

</details>

**18. Qual é o 5-tuplo da IA do hóquei?**

<details><summary>Resposta</summary>

É o mesmo 5-tuplo do fluxo dos ecrãs (P5 p.7; paragem 4), aplicado à IA. **Q**, os estados, são os três modos: defender, atacar e recuperar (`Mode`, `hockey/ai.py`, linha 61). **Σ**, as entradas, são os acontecimentos (`Cue`, linha 69): vem aí um remate, o disco foi-se, o disco está ao alcance, cheguei a casa. **δ** é a tabela `TRANSITIONS`, com 7 regras (linha 78). **q0** é defender (linha 184). O **F**, os estados de aceitação, não se aplica: a IA não reconhece palavras, corre enquanto durar a partida. O 5-tuplo não diz tudo: a IA também toca um som em certas transições, por isso é uma máquina de Mealy, que junta a saída **λ**. É a tabela `OUTPUTS` (linha 89), que dá um som a um par de estado e acontecimento (P5 pp.14–15).

</details>
