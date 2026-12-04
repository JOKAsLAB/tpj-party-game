# `party/core/keyboard.py`

**Em resumo:** este ficheiro transforma as teclas de quem joga neste PC em pedidos ao jogo, como «anda para a direita» ou «lança». São os mesmos pedidos que a IA faz e que chegam do outro PC, por isso o jogo não sabe quem está a jogar.

O controlador do jogador que está ao teclado deste PC. Transforma as teclas premidas e largadas em comandos (`Move`, `Aim`, `Charge`, `Release`, `Neutral` e `Undo`), os mesmos que a IA dá e que chegam pela rede. O slide da P4 começa pela versão ingénua (p.4), em que a tecla chama logo a ação. Aqui a tecla vira um pedido, e o minijogo executa-o quando chega a vez dele. Testa-se sem janela em `tests/test_keyboard.py`. A escolha entre ler eventos e ler o estado do teclado está no ADR 0010.

## O código, bloco a bloco

### Importações

**Problema:** o controlador tem de saber que números são as teclas e que comandos pode criar, e isso está noutros ficheiros.

```python
from collections.abc import Callable
from dataclasses import astuple, dataclass
from typing import Any

import pygame

from party.core.commands import Aim, Charge, Command, Move, Neutral, Release, Undo
from party.core.state import State
```

- O `pygame` só entra pelos códigos das teclas (`pygame.K_w` e companhia), que são inteiros. O controlador não lê eventos nem o estado do teclado: quem lhe passa as teclas é o ecrã do jogo ([`screens.md`](../screens.md)), e quem lhe diz que teclas já estavam premidas também (o `hold_pressed`, mais abaixo). A regra do `CLAUDE.md` deixa o pygame no desenho, no input e no som, e isto é input.
- Depende dos comandos e do `State`, e nenhum deles depende dele.

### `KeyBindings`: que tecla faz o quê

**Problema:** cada ação precisa da sua tecla, e trocar as teclas não deve obrigar a mexer no código nem deixar duas ações na mesma tecla.

```python
BACK_KEY: int = pygame.K_ESCAPE  # kept by the screens: it goes back, and in a match it pauses; never an action's
DEBUG_KEY: int = pygame.K_F3  # kept by the game: app.py switches the debug drawing with it, on any screen
RESERVED_KEYS: tuple[int, ...] = (BACK_KEY, DEBUG_KEY)


@dataclass(frozen=True, slots=True)
class KeyBindings:
    """Which key does each action, as pygame key codes. It is data: remapping the keys makes a new
    KeyBindings and changes no code."""

    up: int = pygame.K_w
    down: int = pygame.K_s
    left: int = pygame.K_a
    right: int = pygame.K_d
    turn_left: int = pygame.K_q  # anticlockwise on screen
    turn_right: int = pygame.K_e  # clockwise on screen
    charge: int = pygame.K_SPACE
    undo: int = pygame.K_u

    def __post_init__(self) -> None:
        keys = astuple(self)
        if len(set(keys)) != len(keys):
            raise ValueError(f"each action needs its own key, got {keys}")
        if any(key in RESERVED_KEYS for key in keys):
            raise ValueError(f"keys {RESERVED_KEYS} are kept by the game, so no action may take them")


DEFAULT_BINDINGS: KeyBindings = KeyBindings()
```

- As teclas são dados, não código. Trocá-las é criar outro `KeyBindings`, por exemplo `KeyBindings(charge=pygame.K_RETURN)`, sem mexer no controlador. É a ideia dos comandos mapeados dinamicamente (P4 p.5), com uma diferença: no slide, um dicionário vai da tecla para o comando (`w` dá `Up`); aqui vai da ação para a tecla. A razão é que um eixo depende de duas teclas ao mesmo tempo (A e D premidas anulam-se), e numa tabela tecla → comando cada tecla não sabe o que as outras estão a fazer.
- Por omissão: WASD para mover, Q e E para rodar a mira e espaço para carregar. O hóquei ignora o Q e o E, porque o taco é redondo e não roda (ADR 0020); a mira é da Pinta e da petanca. No ecrã, o y cresce para baixo, e por isso um ângulo positivo roda no sentido dos ponteiros do relógio. O E dá `+1` e o Q dá `-1`.
- O carregar serve a Pinta e a petanca (`docs/design.md`). No hóquei, o taco bate no disco e a simulação ignora o `Charge`.
- `frozen=True`: um mapa de teclas não muda a meio do jogo. Muda-se trocando o objeto inteiro. Por ser imutável, pode ser o valor por omissão do construtor do controlador (`DEFAULT_BINDINGS`). Com um valor por omissão mutável, todos os controladores partilhavam o mesmo objeto, e mudá-lo num mudava-o em todos. É uma armadilha conhecida do Python, fora dos slides.
- O `__post_init__` recusa a mesma tecla em duas ações: com o espaço a mover e a carregar, o jogador não saberia o que ia acontecer. O `astuple` dá os sete valores pela ordem dos campos, e um `set` só fica do mesmo tamanho se não houver repetidos.
- Recusa também as teclas que o jogo guarda para si (`RESERVED_KEYS`): o Esc (`BACK_KEY`) e o F3 (`DEBUG_KEY`). Uma ação numa delas nunca chegava a acontecer, e o jogador ficava com uma ação morta sem saber porquê:
  - O Esc é dos ecrãs: num menu recua, e no jogo abre a pausa. O ecrã do jogo trata-o antes de passar a tecla ao teclado. Até ao fluxo do jogo chamava-se `QUIT_KEY`, porque o Esc saía do jogo (ADR 0024).
  - O F3 é do jogo inteiro: o `switch_debug` da `app.py` liga com ele o modo de debug, em qualquer ecrã, antes de o evento chegar ao fluxo (ADR 0016, [`app.md`](../app.md)).
- As constantes estão aqui, e os ecrãs e a `app.py` importam-nas: se uma tecla mudar, muda em todos os sítios ao mesmo tempo.
- É também a base da acessibilidade nos controlos: quem não consiga usar o WASD (só com uma mão, por exemplo) poderá jogar com outras teclas. Hoje isso só se faz no código, porque o menu para as trocar ainda não existe.
- Os códigos `pygame.K_…` são o símbolo da tecla e dependem da disposição do teclado. Num AZERTY, o W e o A estão noutros sítios, e o WASD fica espalhado. A alternativa é o scancode, a posição física da tecla (`event.scancode`, com as constantes `pygame.KSCAN_W` e afins do pygame-ce): o WASD ficava no mesmo sítio em qualquer teclado, sem menu. Fica para o remapeamento, nas Opções (ADR 0024).

### `TickCommand`

**Problema:** quando a tecla desce, ainda não se sabe em que tick o comando vai ser aplicado, e um comando sem tick não se pode criar.

```python
TickCommand = Callable[[int], Command]  # a command made from the tick alone: Charge, Release, Neutral, Undo
```

- Um nome para um tipo: qualquer coisa que, dado um tick, faz um comando. As classes `Charge`, `Release`, `Neutral` e `Undo` cumprem-no, porque o construtor delas só pede o tick. A fila guarda as próprias classes, e o `poll` chama-as com o tick: `Charge(812)`.
- A fila não guarda o comando já feito porque, quando a tecla é premida, ainda não se sabe em que tick vai ser aplicada. Só o `poll` sabe.

### `KeyboardController`: o que guarda

**Problema:** as teclas chegam a qualquer momento entre dois ticks, e o controlador tem de se lembrar do que está premido e do que ficou por entregar até o tick seguinte o pedir.

```python
class KeyboardController:
    """Controller (Command, P4 pp.3-7) for the player at this PC's keyboard. The window hands it
    each press and release as it comes, between ticks; they wait in a queue (Event Queue, P4
    pp.34-35) until the next poll turns them into commands for that tick, in the order they came,
    so a tap shorter than a frame still gives a Charge and a Release. Move and Aim go out only
    when the held keys change them, because the intent keeps the last ones; they come from what
    is held when the tick runs, so a tap on a movement key between two ticks moves nothing.

    With `tap_to_charge`, for whoever cannot hold a key down (#80), one tap on the charge key
    starts the charge and the next shoots; letting the key up does nothing. The commands are the
    same Charge and Release, so the minigames, the AI and the network do not change."""

    __slots__ = (
        "_bindings", "_tap_to_charge", "_charging", "_keys", "_held", "_queue", "_commands", "_move_x", "_move_y",
        "_turn",
    )

    def __init__(self, bindings: KeyBindings = DEFAULT_BINDINGS, tap_to_charge: bool = False) -> None:
        self._bindings: KeyBindings = bindings
        self._tap_to_charge: bool = tap_to_charge
        self._charging: bool = False  # with tap_to_charge: a tap started a charge the next tap shoots
        self._keys: frozenset[int] = frozenset(astuple(bindings))
        self._held: set[int] = set()
        self._queue: list[TickCommand] = []
        self._commands: list[Command] = []  # reused by every poll
        self._move_x: int = 0  # the axes last sent, which the intent still holds: -1, 0 or 1
        self._move_y: int = 0
        self._turn: int = 0
```

- Cumpre o contrato `Controller` (tem o `poll`) sem herdar dele, como explica o `controller.md`.
- `_tap_to_charge`: o modo acessível (#80). Há quem não consiga manter uma tecla premida, por exemplo por cansaço ou dificuldade nas mãos. Com este modo, um toque no Espaço começa a carregar e o toque seguinte lança, como um interruptor de luz em vez de uma campainha. Liga-se com `python -m party --tap-to-charge` (ver [`__main__.md`](../__main__.md)).
- `_charging`: só neste modo. Diz se o último toque começou uma carga, para o próximo a lançar. No modo normal fica sempre `False`.
- `_keys`: as sete teclas deste jogador. Uma tecla que não esteja aqui é ignorada. Num `frozenset`, ver se uma tecla lá está custa o mesmo seja qual for o número de teclas.
- `_held`: as teclas premidas agora. Os eixos calculam-se daqui.
- `_queue`: os comandos à espera do próximo tick. É uma Event Queue (P4 pp.34–35), explicada no `poll`.
- `_commands`: a lista que o `poll` devolve, criada uma vez e reutilizada.
- `_move_x`, `_move_y` e `_turn`: os últimos eixos enviados. A `PlayerIntent` guarda o último `Move` e o último `Aim` (ver `commands.md`), por isso só é preciso mandar outro quando o valor muda. São inteiros (-1, 0 ou 1), porque uma tecla está premida ou não; a razão está no `_axis`.
- `__slots__` (fora dos slides): os objetos não têm `__dict__`, gastam menos memória, e um atributo com o nome errado dá erro em vez de nascer um atributo novo.

### `press`: uma tecla desceu

**Problema:** um toque no Espaço ou no U é um acontecimento que não se pode perder, mas a repetição automática de uma tecla premida não pode contar como um toque novo.

```python
    def press(self, key: int) -> None:
        """A key went down. Keys this player does not use, and repeats of a held key, do nothing."""
        if key not in self._keys or key in self._held:
            return
        self._held.add(key)
        if key == self._bindings.undo:
            self._queue.append(Undo)
            return
        if key != self._bindings.charge:
            return
        self._queue.append(Release if self._charging else Charge)
        self._charging = self._tap_to_charge and not self._charging  # always False when the key is held
```

- A `app.py` chama-o a cada `KEYDOWN`.
- Uma tecla que não é deste jogador não faz nada. Uma tecla que já está premida também não: se a repetição automática estiver ligada (`pygame.key.set_repeat`), manter uma tecla premida gera `KEYDOWN` repetidos. No nosso jogo não está ligada, mas o controlador não depende disso, e o espaço premido nunca dá dois `Charge`.
- Só o carregar e o desfazer entram na fila, porque são acontecimentos: começou a carregar, pediu para desfazer. Os eixos não entram, porque são estado, e o `poll` lê-os do `_held`.
- **O U** (#38) dá um `Undo` quando desce, uma vez: o `KEYDOWN` repetido de um U que continua premido é apanhado pela guarda do início, e largá-lo não faz nada.
- `Release if self._charging else Charge` é a expressão condicional do Python: vale `Release` se `_charging` for verdade, e `Charge` se não for. No modo normal, `_charging` é sempre `False`, e sai sempre `Charge`, como antes.
- A última linha é o interruptor. No modo dos toques, `_charging` troca a cada toque: o primeiro põe-no a `True` (sai `Charge`), o segundo a `False` (sai `Release`). No modo normal, o `and` dá sempre `False`, porque `_tap_to_charge` é `False`.
- A guarda da repetição, no início, conta aqui também: o `KEYDOWN` repetido de uma tecla que continua premida não é um segundo toque, e não lança.

### `release`: uma tecla subiu

**Problema:** largar o Espaço é o lançamento, mas uma tecla largada que o jogo não viu descer lançava uma carga que nunca começou.

```python
    def release(self, key: int) -> None:
        """A key went up. A key not seen going down (pressed before the window had focus) does
        nothing, so it cannot shoot a charge that never started."""
        if key not in self._held:
            return
        self._held.remove(key)
        if key == self._bindings.charge and not self._tap_to_charge:
            self._queue.append(Release)
```

- Uma tecla que sobe sem ter descido aqui é ignorada. Acontece quando foi premida noutra janela e largada já com o jogo em foco, ou depois de um `let_go`. Sem esta guarda, largar o espaço depois de um alt-tab lançava um carregamento que já não existia.
- Largar o espaço põe um `Release` na fila: é o lançamento.
- No modo dos toques, largar o espaço não faz nada: quem lança é o toque seguinte, no `press`. A tecla sai do `_held` na mesma, para o próximo toque contar.

### `let_go`: largar tudo

**Problema:** quem larga uma tecla com o jogo noutra janela, ou num menu, larga-a sem o teclado saber, e o taco ficava a andar sozinho na volta.

```python
    def let_go(self) -> None:
        """Forget every key and queue a Neutral, whenever the match screen is left: for the pause,
        which a focus loss also opens, for the room's menu, at the end of a match and on the way
        out. The releases that happen away from it never reach the keyboard, whether in another
        window (ADR 0009) or on a menu. Whatever was queued is dropped, since the Neutral would
        undo it in the same tick."""
        self._held.clear()
        self._queue.clear()
        self._queue.append(Neutral)
        self._charging = False
        self._move_x = self._move_y = self._turn = 0
```

- O ecrã da partida chama-o no seu `exit`, sempre que o jogo sai dele: o `PlayingScreen` na pausa (que perder o foco também abre), no fim da partida e ao fechar a janela a meio; o `RoomMatchScreen` no menu da sala, no fim e ao sair ([`screens.md`](../screens.md)). Fora do ecrã da partida, as teclas largadas não chegam ao teclado. Há dois casos:
  - **A mão larga a tecla noutra janela.** Esse `KEYUP` não chega ao jogo, porque o sistema o manda à janela que tem o foco.
  - **O jogo está num menu.** O `KEYUP` chega ao menu, que não o passa ao teclado.
- Por isso o controlador esquece as teclas premidas e manda um `Neutral`, que repõe a intenção neutra.
- Há um `KEYUP` que chega mesmo ao teclado: o que o SDL inventa na perda de foco. Quando a janela perde o foco, o SDL dá como largadas todas as teclas que tinha em baixo e manda um `KEYUP` de cada uma, antes do aviso da perda de foco e no mesmo frame. Esse `KEYUP` chega ainda ao ecrã da partida, e o do Espaço põe um `Release` na fila.
- O que estava na fila sai, porque o `Neutral` desfazia-o no mesmo tick: um `Charge` seguido de `Neutral` não carrega, e um `Release` seguido de `Neutral` não lança. Os testes da app provam-no com a Pinta, contra a IA e em rede: com o `KEYUP` do Espaço e a perda de foco no mesmo lote, não sai nenhuma bola; com o `KEYUP` um frame antes, sai ([`test_app.md`](../../tests/test_app.md)).
- Medido com o [`measure_focus_keys`](../../tools/measure_focus_keys.md) (#48), no Windows 11 com o SDL 2.32, em seis perdas de foco, com teclas simuladas: cada tecla premida recebeu o seu `KEYUP` no frame da perda de foco, antes dela, e nunca num frame anterior. Segurar o Espaço durante um alt-tab não lança.
- Os últimos eixos enviados voltam a 0, porque é o que a intenção vai ter depois do `Neutral`. Assim, uma tecla premida depois do `let_go` volta a mandar o seu `Move`.
- `_charging` volta a `False` pela mesma razão: o `Neutral` apaga a carga. Sem isto, no modo dos toques, o primeiro toque depois de uma pausa mandava um `Release` de uma carga que já não existia, e o jogador perdia esse toque.

### `hold_pressed`: as teclas que já estavam premidas

**Problema:** quem carrega em «Continuar» com o D premido espera que o taco ande logo, mas o D desceu durante a pausa, e esse `KEYDOWN` foi para o menu, não para o teclado.

```python
    def hold_pressed(self, is_down: Callable[[int], bool]) -> None:
        """Count as held the movement and turning keys that `is_down` says are down, as play
        starts or comes back from the pause (ADR 0024): whoever holds a direction then expects to
        move at once. The charge and undo keys stay out, so coming back never starts a charge nor
        takes a move back; their release then does nothing, as for any key not seen going down."""
        once = (self._bindings.charge, self._bindings.undo)
        self._held.update(key for key in self._keys if key not in once and is_down(key))
```

- O ecrã do jogo chama-o no seu `enter`: quando a partida começa, quando volta da pausa e na revanche ([`screens.md`](../screens.md)). Recebe uma função que diz, para uma tecla, se está em baixo. No jogo, essa função pergunta ao SDL, que guarda o estado de todas as teclas, mesmo das que um menu usou. Nos testes, é um conjunto de teclas.
- Há uma exceção: numa perda de foco, o SDL dá todas as teclas como largadas (#48). Com teclas simuladas, quem voltou de um alt-tab com o D premido encontrou-o largado. Com a mão, não sabemos. O Windows só repete a última tecla premida, que num alt-tab é o Tab ou o Alt, por isso o mais provável é o D ficar largado até ser premido outra vez, e o `hold_pressed` não o ver. Num clique para fora, sem outra tecla, a repetição pode trazê-lo de volta. Fica para o teste à mão no PC 2.
- Percorre as teclas deste jogador e junta ao `_held` as que estão em baixo. No tick seguinte, o `poll` vê-as e manda o `Move` ou o `Aim`, e o taco anda logo. Uma tecla destas que suba depois é largada como as outras, porque está no `_held`.
- **As teclas de carregar e de desfazer ficam de fora.** Se o Espaço contasse ao voltar, a pausa podia acabar com um carregamento que o jogador não começou. O U igual: um U premido ao voltar não desfaz nada, e só o próximo toque conta. Fica de fora do `_held`, e o `release` ignora-a quando sobe, como qualquer tecla que não se viu descer.
- As teclas que não são deste jogador (o Enter com que se confirmou, o Esc) não estão no `_keys`, e ficam de fora sem mais nada.
- Vem do ADR 0024, que fechou a pergunta da revanche (pergunta 13, no fim): ao entrar no jogo, o movimento já premido conta logo.
- O `update` de um conjunto aceita qualquer sequência, aqui um gerador: a expressão entre parênteses que produz as teclas uma a uma. Corre uma vez por entrada no jogo, não em cada tick.

### `poll`: os comandos de um tick

**Problema:** as teclas chegam ao ritmo dos frames e os comandos aplicam-se ao ritmo dos ticks, e nenhum toque se pode perder pelo caminho.

```python
    def poll(self, tick: int, state: State[Any]) -> list[Command]:
        """The queued commands for `tick`, oldest first, then Move and Aim if the held keys changed
        them. The keyboard does not read the state. The list is reused on the next poll: copy it
        to keep it."""
        commands = self._commands
        commands.clear()
        for make in self._queue:
            commands.append(make(tick))
        self._queue.clear()
        bindings = self._bindings
        move_x = self._axis(bindings.left, bindings.right)
        move_y = self._axis(bindings.up, bindings.down)
        if move_x != self._move_x or move_y != self._move_y:
            self._move_x, self._move_y = move_x, move_y
            commands.append(Move(tick, float(move_x), float(move_y)))
        turn = self._axis(bindings.turn_left, bindings.turn_right)
        if turn != self._turn:
            self._turn = turn
            commands.append(Aim(tick, float(turn)))
        return commands
```

- O game loop chama-o uma vez por tick (ver `loop.md`). Primeiro saem os comandos da fila, pela ordem em que as teclas chegaram e todos com o tick deste `poll`, e a fila esvazia. Depois vêm os eixos: se as teclas premidas dão outro `Move` ou outro `Aim`, sai um comando novo.
- É aqui que está a Event Queue (P4 pp.34–35): "separar quando uma mensagem é enviada de quando é processada". As teclas chegam ao ritmo dos frames e os comandos aplicam-se ao ritmo dos ticks. A 120 FPS, metade dos frames não corre nenhum tick, e os `Charge` e `Release` desses frames esperam na fila pelo próximo `poll`, sem se perderem. Um frame lento corre dois ticks: o primeiro leva tudo, o segundo nada.
- Os eixos não passam pela fila: o `poll` lê o que está premido quando o tick corre. Um toque no W, A, S ou D mais curto do que um tick não mexe o taco, e a 20 FPS, com frames de 50 ms, um toque de 50 ms já pode ficar de fora. É de propósito: num taco, um tick de movimento são 6,7 unidades e não se nota; num lançamento, perder o toque era perder a jogada. O teste `test_a_movement_tap_between_two_ticks_moves_nothing` fixa este comportamento.
- A ordem da fila importa. Com um `Neutral` na fila e o D premido a seguir, sai `[Neutral, Move(1, 0)]`: a intenção fica limpa e logo a seguir o taco anda para a direita. Pela ordem contrária, o `Neutral` apagava o `Move`.
- O teclado não lê o `state`. Recebe-o porque o contrato é o mesmo para todos os controladores, e a IA precisa dele.
- A lista devolvida é sempre a mesma, esvaziada no início. O loop executa os comandos logo a seguir, e num tick em que as teclas não mudam não nasce nenhum objeto (ver o `_axis`). É o combinado do `PhysicsWorld.step` e do `frame_states` do loop: quem quiser guardar a lista copia-a.

### `_axis`: um eixo a partir de duas teclas

**Problema:** duas teclas opostas fazem um só eixo, e alguém tem de decidir o que acontece quando as duas estão premidas.

```python
    def _axis(self, negative: int, positive: int) -> int:
        """-1, 0 or 1 from two opposite keys; holding both cancels out. CPython keeps these small
        ints ready-made, so a tick in which no key changes makes no objects."""
        return (positive in self._held) - (negative in self._held)
```

- Em Python, `True` vale 1 e `False` vale 0, por isso a subtração dá -1, 0 ou 1. A e D premidas ao mesmo tempo dão 0, e o taco para. A alternativa era a última tecla premida ganhar, o que obrigava a lembrar a ordem das teclas. Para um taco que anda nos dois eixos, parar é o mais previsível.
- Na diagonal (W e D) sai `Move(1, -1)`, de comprimento √2. Quem impede a diagonal de ser mais rápida é o taco, que normaliza o vetor (ver `simulation.md`): o comando diz a direção, e o minijogo decide a velocidade.
- O W dá `-1` no y, porque o y do ecrã cresce para baixo.
- Porquê inteiros: a primeira versão devolvia `float(...)`, e cada `float` é um objeto novo, três por tick, mesmo sem teclas. O CPython tem os inteiros pequenos (de -5 a 256) já criados, e a subtração devolve um deles, por isso um tick sem mudanças não cria nada. O `float` só nasce no `poll`, quando sai um `Move` ou um `Aim`, porque os campos do comando são `float` (o stick de um comando dá valores a meio). O tempo do tick não mudou (4,3 a 4,4 µs): a razão é a regra do projeto e a frase do `poll` ser verdade, não um ganho medido.
- Tirar o `float()` do `poll` não faz falhar nenhum teste, porque para o Python `1 == 1.0`. O `float()` não muda o comportamento, só o tipo: sem ele, o `Move` ficava com inteiros em campos que declara `float`.

## Uma tecla, do teclado ao taco

1. O jogador carrega no D, e o SDL põe um `KEYDOWN` na fila de eventos do pygame.
2. No frame seguinte, o `run` da `app.py` tira-o com `pygame.event.get()`, e o `handle_event` entrega-o ao ecrã aberto. No jogo, o `key_down` do ecrã chama `keyboard.press(K_d)`, e o D entra no `_held`. Num menu, o D não chega ao teclado.
3. Quando o acumulador junta tempo para um tick, o loop chama `keyboard.poll(812, estado)`, que devolve `[Move(812, 1.0, 0.0)]`.
4. O loop executa o comando na `PlayerIntent` do jogador 0, que fica com `move_x = 1`.
5. A simulação lê a intenção e dá ao taco 400 unidades por segundo para a direita.
6. Enquanto o D estiver premido, não sai mais nenhum comando: a intenção guarda o `move_x`.

## Números

O tick do hóquei com o teclado e a IA mede 4,4 µs, contra 4,0 µs antes deles, e a memória temporária ficou nos 648 bytes (ver `codigo/tools/measure_tick.md`). Com os eixos em inteiros, mediu-se de novo: 4,3 a 4,4 µs. Dentro do `cProfile`, o `poll` do teclado custa 1,2 µs por tick; fora do profiler é muito menos.

## Matéria usada

| Tópico | Slides | No código |
|---|---|---|
| Command: o pedido como objeto, e quem pede separado de quem executa | P4 pp.3–4 | as teclas viram `Move`, `Aim`, `Charge`, `Release`, `Neutral` e `Undo` |
| Command: desfazer | P4 p.7 | o U pede-o com um `Undo`; quem desfaz é o minijogo |
| Command: pôr pedidos numa fila | P4 p.3 | `_queue` |
| Command: comandos mapeados dinamicamente | P4 p.5 | `KeyBindings`, ao contrário: da ação para a tecla; e o modo dos toques, que liga dois toques aos mesmos `Charge` e `Release` |
| Event Queue: separar quando se envia de quando se processa, por ordem FIFO | P4 pp.34–35 | `_queue`, esvaziada no `poll` |
| Game Loop: o input é a primeira fase do ciclo | P4 p.24 | as teclas esperam na fila até ao tick; o loop nunca espera por elas |

Fora dos slides: a acessibilidade de carregar com dois toques (#80) e a expressão condicional (`a if c else b`). Também processar o input sem esperar por ele, que vem do livro que a P4 diz seguir (p.2): Robert Nystrom, *Game Programming Patterns*, capítulo "Game Loop", https://gameprogrammingpatterns.com/game-loop.html. Também `Callable` como tipo, `astuple`, `frozenset`, `__slots__`, o valor por omissão imutável, a subtração de booleanos, a cache de inteiros pequenos do CPython, os scancodes e o estado das teclas que o SDL guarda (`hold_pressed`).

## Perguntas que o docente pode fazer

1. **Onde está o Command no teclado?** A tecla não mexe no taco: vira um objeto (`Move`, `Charge`…) que o loop executa no tick seguinte. A IA dá os mesmos objetos, e o minijogo não sabe quem os deu.
2. **Porque não usaram `pygame.key.get_pressed()`, que é mais simples?** Porque perde toques curtos: premir e largar o espaço entre dois ticks não aparece em nenhum `get_pressed`. Com os eventos numa fila, o toque dá um `Charge` e um `Release`, por esta ordem. E os testes passam teclas ao controlador sem imitar o estado global do pygame (ADR 0010).
3. **Qual é a diferença para a tabela de teclas do slide (p.5)?** No slide, cada tecla tem um comando. Aqui, cada ação tem uma tecla, e os eixos saem de duas teclas ao mesmo tempo. Uma tabela tecla → comando não consegue dizer que A e D juntos dão zero.
4. **Onde está a Event Queue?** Na `_queue`. As teclas chegam ao ritmo dos frames e os comandos aplicam-se ao ritmo dos ticks, e a fila separa os dois momentos, como na p.34.
5. **Porque é que o `Move` só sai quando muda?** Porque a intenção guarda o último. Mandá-lo em cada tick dava o mesmo resultado, com 60 objetos por segundo. A rede não precisa dele repetido: o convidado manda um datagrama por tick com o `Move` atual, seja qual for o teclado (ADR 0026, [`remote_commands.md`](../net/remote_commands.md)).
6. **O que acontece num alt-tab com o D premido?** A perda de foco abre a pausa, e o `exit` do jogo chama o `let_go`, que esquece as teclas e manda um `Neutral`. Se o D foi largado noutra janela, depois de «Continuar» o taco está parado no primeiro tick. Prova-o o teste `test_a_key_held_through_an_alt_tab_stops_on_the_first_tick_back`, em `tests/test_app.py`.
7. **E se o `KEYUP` chegar depois do alt-tab?** É ignorado, porque a tecla já não está no `_held`. Um `KEYUP` sem `KEYDOWN` não lança nada.
8. **Como se trocam as teclas?** Com outro `KeyBindings`. O menu para isso ainda não existe, mas o controlador já está pronto para ele. Num teclado AZERTY, o WASD fica espalhado, porque os códigos são o símbolo da tecla; com scancodes ficava no mesmo sítio. Fica para o remapeamento, nas Opções (ADR 0024).
9. **Porque devolvem sempre a mesma lista?** Pela regra do projeto: nos caminhos quentes não se criam objetos a cada frame. O loop executa os comandos logo. A medição não mostra diferença na memória (648 bytes antes e depois), porque o pico de cada tick é a criação do `State` e não a lista. A razão é a regra e a coerência com o `PhysicsWorld.step`, não um ganho medido.
10. **Um toque muito rápido no W perde-se?** Pode perder-se, se for mais curto do que um tick, porque os eixos são o que está premido quando o tick corre e não passam pela fila. É de propósito: um tick de movimento são 6,7 unidades. O espaço é diferente, porque perder o toque era perder o lançamento, e por isso passa pela fila.
11. **Porque guardam os eixos como inteiros, se o `Move` leva `float`?** Porque cada `float` é um objeto novo, e os inteiros pequenos o CPython já os tem criados. Assim, um tick sem mudanças não cria nenhum objeto. O `float` só nasce quando sai um comando.
12. **Porque é que o mapa de teclas recusa o Esc e o F3?** Porque nenhum dos dois chega ao teclado. O Esc é dos ecrãs: no jogo abre a pausa. O F3 liga o modo de debug na `app.py`, antes do fluxo. Uma ação numa dessas teclas nunca acontecia. As constantes são as mesmas no teclado, nos ecrãs e na `app.py`.
13. **E se o mesmo teclado jogar uma revanche?** Quando a partida acaba, o `exit` do jogo chama o `let_go`: os eixos voltam a zero e sai um `Neutral`. Na revanche, o `enter` chama o `hold_pressed`, e as teclas de movimento que o jogador já tem premidas contam logo, no primeiro tick da partida nova. A de carregar não conta (ADR 0024).
14. **Porque é que a tecla de carregar não conta ao voltar ao jogo?** Porque carregar e lançar são acontecimentos, que passam pela fila. Se o Espaço premido contasse ao voltar, a pausa podia acabar com um carregamento que o jogador não começou ali. O movimento é diferente: é o que está premido, e quem segura uma direção espera andar.
15. **Como funciona o modo de dois toques, e porque está no teclado?** Com `--tap-to-charge`, o primeiro toque no Espaço manda `Charge` e o segundo manda `Release`, e largar a tecla não faz nada. Está no teclado porque é uma questão de como se carrega nas teclas, não de regras: saem os mesmos comandos, e a simulação, a IA e a rede não mudam. É o Command a separar quem pede de quem executa (P4 pp.3–4).
16. **E se o jogo pausar a meio de uma carga, nesse modo?** O `let_go` manda o `Neutral`, que apaga a carga, e põe o `_charging` a `False`. O toque seguinte começa uma carga nova, em vez de lançar uma que já não existe. Prova-o o teste `test_after_letting_go_the_next_tap_charges_again`.
17. **Num alt-tab com o Espaço premido, a bola sai sozinha?** Não. O SDL manda o `KEYUP` do Espaço e a perda de foco no mesmo frame, por esta ordem. O lançamento entra na fila, a perda de foco tira o jogo do ecrã da partida, e o `exit` desse ecrã chama o `let_go`, que esvazia a fila. Os ticks só correm no `update`, depois dos eventos do frame, por isso nenhum lê o lançamento. Medimo-lo com o `tools/measure_focus_keys` em seis perdas de foco (#48), e os testes da app provam a parte do jogo.
