# `party/minigames/hockey/ai.py`

A IA do hóquei, como controlador. Recebe o `HockeyState` e devolve comandos, como o teclado. Por agora só guarda a baliza: fica na linha onde o taco começa e acompanha a altura do disco. A FSM com Defender, Atacar e Recuperar (P5 e P10) cresce a partir daqui quando entrar a física. Enquanto o disco não se mexer, nada dela se podia ver a funcionar (ADR 0010). Testa-se em `tests/test_hockey_ai.py`, incluindo com o taco e a física verdadeiros.

## O código, bloco a bloco

### Importações

```python
from party.core.commands import AXIS_MAX, AXIS_MIN, Command, Move
from party.minigames.hockey.simulation import (
    ARENA_HEIGHT,
    ARENA_WIDTH,
    PADDLE_REACH,
    PADDLE_START_INSET,
    PLAYERS,
)
from party.minigames.hockey.state import HockeyState
```

- Da simulação, a IA só importa constantes: o tamanho da arena, até onde o taco chega, onde começa e quantos jogadores há. Não toca no `HockeySimulation` nem nos corpos da física. Decide a partir do `HockeyState`, o mesmo que o ecrã mostra, e por isso não sabe mais do que um jogador (ADR 0008).
- Não importa o pygame: a regra do `CLAUDE.md` é IA em Python puro, testada sem janela.
- `AXIS_MIN` e `AXIS_MAX` são os limites que o `Move` aceita, [-1, 1]. A IA usa os mesmos, para nunca criar um comando que o `Move` recuse.

### Constantes

```python
EASE_DISTANCE: float = 40.0  # world units; above PADDLE_SPEED * dt (6.7), or the paddle overshoots
ARRIVED_DISTANCE: float = 1.0  # world units; closer than this on an axis, the AI lets go of it
```

- `EASE_DISTANCE`: mais longe do que isto do alvo, a IA leva o stick até ao fim; mais perto, leva-o proporcionalmente. A 20 unidades, meio stick. Em cada tick o taco anda `stick × 400 / 60` unidades, e com o stick a `d / 40` anda `6,7 / 40` do que falta, perto de 1/6. Como é menos do que tudo, nunca passa do alvo. Se a constante descesse abaixo de 6,7, a fração passava de 1, e o taco saltava por cima do alvo e ficava a oscilar. O teste de malha fechada apanhava-o.
- `ARRIVED_DISTANCE`: a menos de uma unidade (um píxel), a IA larga o stick. Sem isto, a aproximação de 1/6 de cada vez nunca chegava a zero, e a IA mandava para sempre um `Move` diferente e cada vez mais pequeno.

### `HockeyAI`: o que guarda

```python
class HockeyAI:
    """Controller (Command, P4 pp.3-7) for a hockey seat the computer plays. It reads only the
    HockeyState, the same the screen shows (ADR 0008), and gives the same commands as the keyboard,
    so the minigame cannot tell them apart. For now it only guards: it holds the spot where its
    paddle starts and follows the puck's height. The FSM with Defend, Attack and Recover (P5, P10)
    grows from this guard."""

    __slots__ = ("_seat", "_guard_x", "_commands", "_move_x", "_move_y")

    def __init__(self, seat: int) -> None:
        if not 0 <= seat < PLAYERS:
            raise ValueError(f"seat must be in [0, {PLAYERS - 1}], got {seat}")
        self._seat: int = seat
        self._guard_x: float = PADDLE_START_INSET if seat == 0 else ARENA_WIDTH - PADDLE_START_INSET
        self._commands: list[Command] = []  # reused by every poll
        self._move_x: float = 0.0  # the stick last sent, which the intent still holds
        self._move_y: float = 0.0
```

- `seat` é o lugar do jogador: 0 é o taco da esquerda, 1 o da direita, pela mesma ordem dos controladores no loop e dos tacos no estado. Um lugar que não existe é recusado logo, em vez de rebentar no primeiro `poll`.
- `_guard_x`: a linha que a IA guarda é a do sítio onde o taco começa, a `PADDLE_START_INSET` da sua parede de fundo. A regra é a mesma do `HockeySimulation`, escrita com as mesmas constantes.
- `_commands`, `_move_x` e `_move_y` têm o mesmo papel que no teclado (ver `codigo/party/core/keyboard.md`): a lista reutilizada e o último stick enviado.
- Cumpre o contrato `Controller[HockeyState]` sem herdar dele. Por o contrato ser genérico no estado (ADR 0009), a IA lê `state.puck.y` com o tipo verificado pelo pyright.

### `poll`: decidir num tick

```python
    def poll(self, tick: int, state: HockeyState) -> list[Command]:
        """A Move towards the guard spot when the stick has to change, else nothing. The list is
        reused on the next poll: copy it to keep it."""
        commands = self._commands
        commands.clear()
        paddle = state.paddles[self._seat]
        guard_y = min(max(state.puck.y, PADDLE_REACH), ARENA_HEIGHT - PADDLE_REACH)
        move_x = _stick(self._guard_x - paddle.x)
        move_y = _stick(guard_y - paddle.y)
        if move_x != self._move_x or move_y != self._move_y:
            self._move_x, self._move_y = move_x, move_y
            commands.append(Move(tick, move_x, move_y))
        return commands
```

- O alvo é um ponto: x na linha de guarda, y à altura do disco. O taco fica entre o disco e a baliza.
- `guard_y` é a altura do disco, limitada até onde o centro do taco pode ir. São os mesmos limites com que o taco se prende à arena (`PADDLE_REACH` das paredes, ver `simulation.md`). Sem eles, com o disco num canto, a IA ficava a empurrar contra a parede.
- Cada eixo tem o seu stick. O x serve para voltar à linha se o taco sair dela, o que vai acontecer quando houver choques.
- Como no teclado, o `Move` só sai quando o stick muda. Quando o taco chega ao alvo, sai um `Move(0, 0)`, e depois nada até o disco se mexer.
- A IA lê o estado do tick anterior, o último acabado, e o seu comando aplica-se neste. Reage num tick (16,7 ms), mais depressa do que uma pessoa. O tempo de reação, que vai dar a dificuldade, entra com a FSM.

### `_stick`: quanto empurrar

```python
def _stick(distance: float) -> float:
    """How far to push the stick to cover `distance` on one axis, a proportional controller (not
    in the slides): all the way when far, less and less on the way in, so the paddle slows down
    and stops on its spot instead of shaking around it."""
    if abs(distance) < ARRIVED_DISTANCE:
        return 0.0
    return min(max(distance / EASE_DISTANCE, AXIS_MIN), AXIS_MAX)
```

- Um controlador proporcional (fora dos slides): a força da correção é proporcional ao erro, que aqui é a distância ao alvo. Longe, o resultado passa de 1 e fica cortado em 1, o stick todo. Perto, é uma fração, e o taco trava.
- A alternativa ingénua era o stick todo até chegar e depois zero. Com o taco a andar 6,7 unidades por tick, isso passava do alvo, voltava atrás e ficava a tremer à volta dele.
- O sinal da distância dá o sentido: o disco acima do taco dá uma distância negativa e um stick negativo, para cima.

## Números

Num teste com o taco e a física verdadeiros, a 200 unidades do alvo: 25 ticks com o stick todo, 20 a travar e o largar no tick 46 (0,77 s), a 0,87 unidades do alvo e sem nunca passar dele. Saem 22 comandos: um com o stick todo, 20 a travar e um a largar. No tick do jogo, o `poll` da IA custa 1,6 µs dentro do `cProfile`; fora dele, o tick inteiro passou de 4,0 para 4,4 µs com os dois controladores (ver `codigo/tools/measure_tick.md`).

## Matéria usada

| Tópico | Slides | No código |
|---|---|---|
| Command: a IA dá os mesmos comandos que o teclado | P4 pp.3–4 | `poll` devolve `Move` |
| IA num adversário não jogável: reagir à situação que o jogador cria | P10 p.5 | `poll` segue o disco a partir do `HockeyState`; a FSM entra mais tarde |

Fora dos slides: o controlador proporcional e o limite de um valor a um intervalo (`min(max(…))`).

## Perguntas que o docente pode fazer

1. **Como é que a IA entra no jogo?** Como o teclado: é um controlador que o loop chama em cada tick e que devolve `Move`s. O minijogo não sabe que é a IA. Um jogo IA contra IA é só `(HockeyAI(0), HockeyAI(1))`.
2. **A IA faz batota?** Só lê o `HockeyState`, o mesmo que o ecrã mostra. Mas lê números exatos e reage no tick seguinte, o que uma pessoa não consegue. A dificuldade (tempo de reação, erro) afina-se aqui, com a FSM.
3. **Porque não fizeram já a FSM?** Porque o disco só se mexe quando entrar a física. Atacar e Recuperar não se podiam testar nem ver. A guarda de agora vai ser o estado Defender.
4. **Porque é que o taco da IA não treme quando chega?** Porque trava à medida que se aproxima (controlador proporcional) e larga o stick a menos de uma unidade. Um teste com o taco verdadeiro prova que chega em menos de um segundo sem passar do alvo.
5. **Porque é que a IA não roda o taco?** De pé, o taco tapa 80 unidades da baliza. Rodá-lo só serve para desviar o disco, e isso é trabalho do estado Atacar.
6. **Se mudarem a velocidade do taco, a IA continua a funcionar?** Sim, desde que `EASE_DISTANCE` fique acima do que o taco anda num tick (`PADDLE_SPEED / 60`). Se não ficar, passa do alvo, e o teste de malha fechada falha.
7. **A P10 p.4 diz que a IA de um NPC não é pré-programada e é menos previsível. Esta é as duas coisas. Porquê?** É a primeira peça, feita quando o disco ainda não se mexe, e guarda a baliza de forma previsível. Da P10 já cumpre a p.5: reage à situação que o jogador cria, porque segue o disco. O que a p.4 pede entra com a FSM (Defender, Atacar, Recuperar), com a previsão do disco simulando a física e com um tempo de reação e um erro na mira que dependem do nível. Aprender com os jogadores ("Get Smarter", "Imitate Top Players") não está no plano do hóquei.
