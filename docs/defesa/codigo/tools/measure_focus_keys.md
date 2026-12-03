# `tools/measure_focus_keys.py`

**Em resumo:** um script que mostra o que o sistema manda à janela do jogo quando ela perde o foco com teclas premidas, como num alt-tab. Para cada tecla, diz se o aviso de «tecla largada» chega, em que frame chega e se vem antes ou depois do aviso de «perdeste o foco». Responde à pergunta que o ADR 0010 deixou em aberto (#48). Corre-se com `python -m tools.measure_focus_keys`, na raiz do repositório, num PC com ecrã e com alguém ao teclado.

## A ideia, sem código

Quando se carrega numa tecla, o sistema operativo avisa a janela que tem o foco: «desceu o Espaço». Quando se larga, avisa outra vez: «subiu o Espaço». O pygame chama a estes avisos `KEYDOWN` e `KEYUP`. Com um alt-tab, a janela do jogo deixa de ter o foco a meio, e o jogador pode largar o Espaço já noutra janela. A pergunta é o que o jogo recebe nesse momento.

Isto importa para o lançamento. No jogo, largar o Espaço lança. Uma perda de foco tira o jogo do ecrã da partida: contra a IA vai para a pausa, em rede vai para o menu da sala. Ao sair, o `exit` desse ecrã (o `PlayingScreen` ou o `RoomMatchScreen`) chama o `let_go` do teclado, que deita fora o que estava na fila, incluindo um lançamento à espera ([`keyboard.md`](../party/core/keyboard.md), [`screens.md`](../party/screens.md)).

Os ticks correm no `update` de cada frame, depois de tratados os eventos desse frame. Se o `KEYUP` e a perda de foco chegarem no mesmo frame, o `let_go` corre antes do tick, e o lançamento nunca chega a ele. Se o `KEYUP` chegar um frame antes, o `update` desse frame pode correr um tick (a 240 FPS, um frame em cada quatro corre um), e a bola sai sozinha durante o alt-tab.

O script não adivinha: abre a janela do jogo, regista cada aviso com o número do frame em que o jogo o leu e, no fim, diz o que aconteceu a cada tecla em cada perda de foco. Não carrega em teclas: alguém as segura e troca de janela, e o script regista.

O foco das janelas e o que o SDL faz às teclas não vêm nos slides. O que vem é o loop que lê os eventos uma vez, no início do frame (P7 pp.6 e 13), e a fila do teclado (Event Queue, P4 pp.34–35).

## O código, bloco a bloco

### O método, na docstring

**Problema:** quem ler o resultado tem de saber como foi obtido e quando é que o script não serve.

```python
"""What the system sends to the game's window when it loses the focus with keys held, as in an
alt-tab: whether each key's KEYUP comes, in which frame and on which side of the focus loss. It
answers the question ADR 0010 left open (#48): the game's let_go drops a release queued in the
frame of the focus loss, but a KEYUP in an earlier frame would reach a tick first, and a charge
held through the alt-tab would throw.
```

- A docstring do módulo diz a pergunta, o método e o limite, como nos outros scripts de `tools/` (por exemplo, o [`measure_vsync`](measure_vsync.md)).
- O limite: com `SDL_VIDEODRIVER=dummy`, o driver sem ecrã dos testes, a janela nunca perde o foco, e o script não tem nada para mostrar.

### As importações e as constantes

**Problema:** o script tem de usar a janela e as teclas do jogo, e não cópias que se desatualizam.

```python
from party.app import open_window
from party.core.keyboard import DEFAULT_BINDINGS

LOOKBACK_MS: float = 100.0  # a KEYUP this close before a focus loss is reported with it; a hand lets go earlier
END_KEY: int = pygame.K_ESCAPE
NO_KEY: int = pygame.K_UNKNOWN  # the key of a focus event, which has none
GAME_KEYS: tuple[int, ...] = astuple(DEFAULT_BINDINGS)  # the player's eight; hold_pressed asks about six of them
```

- O `open_window` vem da [`app.py`](../party/app.md): a janela abre com vsync se o PC o der, com o mesmo limite de frames do jogo. O ritmo é o mesmo, mas o trabalho não: o script não simula nem desenha nada, e por isso cada frame seu é o mais curto que um frame do jogo pode ser. Um frame do jogo dura o mesmo ou mais e junta pelo menos os mesmos eventos de uma vez. Por isso, o script é o caso mais exigente: um frame mais longo tem menos hipóteses de separar o `KEYUP` da perda de foco, e não mais.
- `LOOKBACK_MS = 100`: além das teclas premidas na perda de foco, o resumo mostra as que subiram até 100 ms antes dela. Um `KEYUP` mandado pelo sistema um ou dois frames antes cai dentro desta janela: são ~4 ms por frame a 240 Hz e ~17 ms a 60 Hz. Uma tecla que a mão largou antes de começar o alt-tab costuma ter subido há mais tempo, e fica de fora. Não é uma fronteira exata, e por isso o script também mostra o registo inteiro, com os tempos.
- `NO_KEY`: os avisos de foco não têm tecla. Em vez de `None`, levam o código `K_UNKNOWN` (0) do pygame. Assim, o campo `key` é sempre um inteiro e serve de chave de dicionário sem verificações à parte.
- `GAME_KEYS`: as oito teclas do jogador (WASD, Q, E, Espaço, U), tiradas do `KeyBindings` com o `astuple` ([`keyboard.md`](../party/core/keyboard.md)). O `hold_pressed` só pergunta ao SDL por seis delas, as de mover e rodar, quando o jogo volta da pausa. O script mostra as oito, porque saber se o SDL dá o Espaço como premido ao voltar também interessa.
- `END_KEY` é o Esc, que acaba o registo. `CAPTION` e `INSTRUCTIONS` são os textos do título da janela e da consola, com as cinco tentativas a fazer. `NO_LOSS`, `EARLY` e `ON_TIME` são as três conclusões possíveis do resumo.

### Os registos: `Kind`, `Seen`, `KeyUp` e `FocusLoss`

**Problema:** o resumo tem de se poder testar sem janela, por isso trabalha com registos do script, e não com os eventos do pygame.

```python
class Kind(Enum):
    """The window events the probe logs, by the names pygame gives them."""

    DOWN = "KEYDOWN"
    UP = "KEYUP"
    FOCUS_LOST = "WINDOWFOCUSLOST"
    FOCUS_GAINED = "WINDOWFOCUSGAINED"
```

- Um `Enum` ([`bases.md`](../../bases.md#enum-intenum-e-intflag)) com os quatro avisos que interessam. O valor de cada um é o nome que o pygame lhe dá, e é o que aparece na consola.

**Problema:** cada aviso tem de ficar guardado com o frame e o instante em que o jogo o leu.

```python
@dataclass(frozen=True, slots=True)
class Seen:
    """One event as the window took it: the frame, the milliseconds from the start to that frame,
    the key (NO_KEY for a focus event) and, for a focus gain, the game's keys that were down."""

    frame: int
    ms: float
    kind: Kind
    key: int = NO_KEY
    down: tuple[int, ...] = ()
```

- Um `Seen` é uma linha do registo. A `dataclass` ([`bases.md`](../../bases.md#dataclasses)) escreve o construtor e a comparação, e o `frozen=True` impede que uma linha mude depois de escrita.
- O `ms` é o instante em que o frame começou, não o do aviso. O pygame lê todos os avisos de uma vez, no início do frame, por isso dentro de um frame só a ordem conta.
- O `down` só se preenche quando a janela recupera o foco: diz que teclas do jogador o SDL dá como premidas nesse instante.

**Problema:** para cada tecla, a conclusão precisa de saber a que distância da perda de foco chegou o seu `KEYUP`, e de que lado dela.

```python
@dataclass(frozen=True, slots=True)
class KeyUp:
    """Where the KEYUP of a key held at a focus loss came: `frames` after the loss's frame (0 in
    the same frame, negative before it, None if it never came), and whether it came before the
    loss in the queue."""

    key: int
    frames: int | None
    before_loss: bool
```

- Uma tecla e onde chegou o seu `KEYUP`, contado a partir do frame da perda de foco: 0 é o mesmo frame, -1 é o frame antes, 3 são três frames depois, e `None` quer dizer que nunca chegou.
- O `before_loss` separa os dois casos do frame 0. Antes da perda de foco, o `KEYUP` ainda chega ao ecrã da partida e põe um lançamento na fila, que o `let_go` deita fora logo a seguir. Depois dela, chega à pausa ou ao menu da sala, que não o passam ao teclado.

**Problema:** uma corrida tem várias perdas de foco, e o resumo mostra as teclas de cada uma.

```python
@dataclass(frozen=True, slots=True)
class FocusLoss:
    """A focus loss: its frame and the KEYUPs of the keys held at it."""

    frame: int
    key_ups: tuple[KeyUp, ...]
```

- Uma perda de foco e as teclas que estavam em jogo nesse momento.

### `focus_losses`: o que aconteceu a cada tecla

**Problema:** o registo é uma lista de avisos pela ordem em que chegaram. É preciso saber, em cada perda de foco, que teclas estavam premidas e onde chegou o `KEYUP` de cada uma.

```python
    losses: list[FocusLoss] = []
    held: dict[int, None] = {}  # the keys down, in the order they went down
    let_go: dict[int, Seen] = {}  # the last KEYUP of each key
    for at, seen in enumerate(log):
        if seen.kind is Kind.DOWN:
            held[seen.key] = None
        elif seen.kind is Kind.UP:
            held.pop(seen.key, None)
            let_go[seen.key] = seen
```

- O registo lê-se uma vez, do princípio ao fim. O `held` guarda as teclas em baixo e o `let_go` guarda o último `KEYUP` de cada tecla.
- O `held` é um dicionário com valores `None`, e não um conjunto, porque o dicionário guarda a ordem em que as chaves entraram, e o conjunto não. O resumo mostra as teclas pela ordem em que foram premidas.
- `held.pop(seen.key, None)` tira a tecla e, se ela não estava lá, não dá erro. Acontece com uma tecla premida antes de a janela abrir, ou com uma que o sistema larga sem a ter mostrado a descer.
- O `enumerate` dá a posição de cada linha (`at`), que a função seguinte usa para procurar a partir dali.

**Problema:** na perda de foco, é preciso separar as teclas que já subiram das que ainda estão em baixo, e cada `KEYUP` só pode contar para uma perda de foco.

```python
        elif seen.kind is Kind.FOCUS_LOST:
            before = tuple(
                KeyUp(key, up.frame - seen.frame, True)
                for key, up in let_go.items()
                if key not in held and seen.ms - up.ms <= lookback_ms
            )
            after = tuple(_key_up_after(log, at, key) for key in held)
            losses.append(FocusLoss(seen.frame, before + after))
        elif seen.kind is Kind.FOCUS_GAINED:
            let_go.clear()  # every KEYUP so far belongs to the loss before, even with the next one close
    return losses
```

- **Antes:** as teclas que subiram até `lookback_ms` antes da perda de foco e que não voltaram a descer. A diferença de frames dá 0 se subiram no mesmo frame e um número negativo se subiram antes. É aqui que aparece o caso perigoso.
- O `key not in held` deixa de fora uma tecla largada e premida outra vez: o `KEYUP` antigo já não diz nada, porque a tecla está em baixo na perda de foco. Se a tecla subiu duas vezes, conta o último `KEYUP`, porque o dicionário guarda só o mais recente.
- O limite é `<=`: um `KEYUP` a exatamente `lookback_ms` ainda entra.
- **Depois:** as teclas ainda em baixo quando o foco se perdeu. O `_key_up_after` procura o `KEYUP` de cada uma no resto do registo.
- O `tuple(... for ...)` é um gerador ([`bases.md`](../../bases.md#geradores-yield-e-yield-from)) passado a um tuplo: cria os `KeyUp` um a um e junta-os. O `before + after` junta os dois tuplos.
- **Ao recuperar o foco, o `let_go` esvazia-se.** Todos os `KEYUP` até aí pertencem à perda de foco anterior: os que vieram antes dela, que ela já mostrou, e os que chegaram com a janela fora, que o `_key_up_after` já contou. Sem isto, numa segunda perda de foco a menos de 100 ms da primeira, esses `KEYUP` voltavam a aparecer, agora como adiantados, e o resumo dava um falso `EARLY`. Basta limpar aqui, porque a janela só pode perder o foco depois de o ter recuperado. Dois testes cobrem os dois casos.

### `_key_up_after`: o `KEYUP` de uma tecla premida na perda de foco

**Problema:** uma tecla em baixo na perda de foco pode subir depois, ou nunca.

```python
    loss = log[at]
    for seen in log[at + 1:]:
        if seen.kind is Kind.UP and seen.key == key:
            return KeyUp(key, seen.frame - loss.frame, False)
    return KeyUp(key, None, False)
```

- Procura o primeiro `KEYUP` dessa tecla depois da perda de foco. Se o encontrar, devolve a distância em frames (0 no mesmo frame, positiva mais tarde). Se não, devolve `None`: o `KEYUP` nunca chegou até ao Esc.
- O `log[at + 1:]` é a lista a partir da linha a seguir à perda de foco.

### `early_key_ups` e `summary`: a conclusão

**Problema:** a pergunta do ADR 0010 tem uma resposta de sim ou não, e o resumo tem de a dar sem ser preciso ler o registo todo.

```python
    return [up for loss in losses for up in loss.key_ups if up.frames is not None and up.frames < 0]
```

- O `early_key_ups` devolve os `KEYUP` que chegaram num frame antes da sua perda de foco. São os únicos que podem chegar a um tick antes do `let_go`, e por isso os únicos que podem lançar durante um alt-tab.
- Os outros casos não lançam nada. No mesmo frame e antes da perda de foco, o lançamento entra na fila e o `let_go` deita-o fora antes de qualquer tick. Depois da perda de foco, o `KEYUP` chega à pausa ou ao menu da sala, que não o passam ao teclado. Sem `KEYUP`, o `let_go` já esqueceu a tecla.

**Problema:** o resumo tem de caber num ecrã: uma linha por tecla e a conclusão no fim.

```python
    if not losses:
        return NO_LOSS
    lines: list[str] = []
    for loss in losses:
        lines.append(f"Focus lost in frame {loss.frame}:")
        lines.extend(f"  {line}" for line in [_describe(up) for up in loss.key_ups] or ["no key held"])
    lines.append(EARLY if early_key_ups(losses) else ON_TIME)
    return "\n".join(lines)
```

- Uma linha por perda de foco e uma por tecla. No fim vem a conclusão: `EARLY` se houver um `KEYUP` adiantado, `ON_TIME` se não houver.
- `[...] or ["no key held"]`: uma lista vazia conta como falsa, e o `or` devolve então a segunda lista. Assim, uma perda de foco sem teclas diz isso mesmo.
- A frase `EARLY` diz «se a mão não largou ali» porque o script não distingue um `KEYUP` do sistema de um da mão. Por isso as instruções pedem que se segure a tecla até estar na outra janela.
- Sem perdas de foco, o resumo é só o `NO_LOSS`, que lembra o que fazer antes do Esc.

**Problema:** um `KeyUp` são três campos, e quem lê a consola quer uma frase.

```python
def _describe(up: KeyUp) -> str:
    """A key's KEYUP in words: which key, which side of the loss, and how many frames away."""
    name = pygame.key.name(up.key)
    if up.frames is None:
        return f"{name}: no KEYUP until the end"
    side = "before" if up.before_loss else "after"
    if up.frames == 0:
        return f"{name}: KEYUP {side} the loss, in the same frame"
    distance = "earlier" if up.frames < 0 else "later"
    return f"{name}: KEYUP {side} the loss, {abs(up.frames)} frame(s) {distance}"
```

- O `_describe` escreve um `KeyUp` numa frase, com o nome da tecla que o pygame dá (`space`, `d`, `left alt`). Há quatro frases: sem `KEYUP`, no mesmo frame, frames antes e frames depois. O `abs` tira o sinal, porque a palavra `earlier` ou `later` já diz o lado.

### `_seen` e `_line`: do aviso do pygame ao registo

**Problema:** o pygame dá dezenas de tipos de eventos, e o registo só quer quatro.

```python
    if event.type == pygame.WINDOWFOCUSGAINED:
        pressed = pygame.key.get_pressed()
        return Seen(frame, ms, Kind.FOCUS_GAINED, down=tuple(key for key in GAME_KEYS if pressed[key]))
    return None
```

- O `_seen` converte as teclas e o foco num `Seen` e devolve `None` para tudo o resto (o rato, o redimensionar…).
- Quando o foco volta, pergunta ao SDL que teclas do jogador estão em baixo. É a pergunta que o `hold_pressed` faz ao voltar da pausa ([`screens.md`](../party/screens.md)), aqui para as oito teclas. Mostra se o SDL sabe que o D continua premido quando se volta com ele em baixo.

**Problema:** quem fez alt-tab para o terminal tem de ler cada aviso numa linha, com as colunas alinhadas.

```python
def _line(seen: Seen) -> str:
    """One logged event as a console line, in columns: frame, seconds, kind, then the key or, at
    a focus gain, the player's keys that are down."""
    when = f"frame {seen.frame:>6}  {seen.ms / MS_PER_SECOND:8.3f} s  {seen.kind.value:<17}"
    if seen.kind is Kind.FOCUS_GAINED:
        return f"{when} game keys down: {', '.join(pygame.key.name(key) for key in seen.down) or 'none'}"
    if seen.kind is Kind.FOCUS_LOST:
        return when.rstrip()
    return f"{when} {pygame.key.name(seen.key)}"
```

- O `_line` escreve um `Seen` numa linha da consola, com o frame, o tempo em segundos e o aviso, alinhados em colunas (`:>6` encosta à direita em 6 caracteres, `:<17` à esquerda em 17, e `8.3f` dá 8 caracteres com 3 casas decimais).
- No ganho de foco, a linha acaba nas teclas em baixo; o `or 'none'` escreve `none` quando a lista sai vazia. Na perda de foco não há tecla, e o `rstrip` tira os espaços que sobram. Nos outros avisos, a linha acaba no nome da tecla.

### `watch`: os frames do jogo, sem jogo

**Problema:** os avisos têm de ser lidos como o jogo os lê: todos de uma vez, no início de cada frame.

```python
    while True:
        frame += 1
        ms = (time.perf_counter_ns() - started) / NS_PER_MS
        for event in pygame.event.get():
            if event.type == pygame.QUIT or (event.type == pygame.KEYDOWN and event.key == END_KEY):
                return log
            seen = _seen(event, frame, ms)
            if seen is not None:
                log.append(seen)
                print(_line(seen), flush=True)
        pygame.display.flip()
        clock.tick(frame_cap)
```

- É o loop do `run` da `app.py` sem jogo: no início de cada frame, o `pygame.event.get()` tira todos os avisos da fila de uma vez, pela ordem do SDL (P7 p.13). Depois vêm o `flip` e o limite de frames (P7 p.6). Não há nada para desenhar, e a janela fica preta.
- No jogo, entre os eventos e o `flip` está o `update_screen`, e é aí que correm os ticks. Por isso um tick só lê os eventos dos frames anteriores e do seu, nunca os de um frame que ainda não começou.
- Sem `update` nem desenho, cada frame aqui é o mais curto possível (ver as constantes, acima).
- Cada aviso escreve-se logo na consola, com `flush=True` para não ficar retido no buffer. Assim, quem fez alt-tab para o terminal vê os avisos a chegar enquanto a janela do jogo está para trás.
- O tempo vem do `perf_counter_ns` ([`bases.md`](../../bases.md#tempo-em-nanossegundos)), em milissegundos desde o arranque.
- O Esc acaba o registo, e fechar a janela também.

### `main`

**Problema:** um resultado só vale com o PC e as versões onde foi obtido.

```python
        _, frame_cap = open_window()
        pygame.display.set_caption(CAPTION)
        sdl = ".".join(str(part) for part in pygame.get_sdl_version())
        print(f"pygame-ce {pygame.version.ver}, SDL {sdl}, {platform.platform()}, "
              f"video driver {pygame.display.get_driver()}, frame cap {frame_cap}")
        print(INSTRUCTIONS, flush=True)
        print(summary(focus_losses(watch(frame_cap))))
```

- A primeira linha diz as versões do pygame-ce e do SDL, o sistema operativo, o driver de vídeo e o limite de frames (500 com vsync, 120 sem). Quem trata as teclas e o foco é o SDL, e outra versão ou outro sistema pode fazer de outra maneira.
- O `_` recebe a janela, que o script não usa: o pygame guarda-a sozinho.
- No fim, o registo passa pelo `focus_losses` e o resumo escreve-se na consola.

## Resultado

Medido a 2026-12-03 no PC 1: portátil com Windows 11 (10.0.26300), pygame-ce 2.5.8, SDL 2.32.10, driver de vídeo `windows`, janela com vsync. As teclas foram simuladas com o `keybd_event` do Windows por um script local, fora do repositório. As trocas de janela foram alt-tabs e a tecla Windows verdadeiros, feitos pelo sistema. Houve seis perdas de foco:

| Tentativa | Teclas premidas | O que chegou no frame da perda de foco, por esta ordem |
|---|---|---|
| Alt-tab, largar o Espaço na outra janela (3 vezes) | Espaço, Alt | `KEYUP` do Espaço, `KEYUP` do Alt, perda de foco |
| Alt-tab com o D, voltar com ele premido | D, Alt | `KEYUP` do D, `KEYUP` do Alt, perda de foco |
| Alt-tab com o Espaço e o D | Espaço, D, Alt | `KEYUP` do D, do Espaço e do Alt, perda de foco |
| Tecla Windows com o Espaço premido | Espaço, Windows | `KEYUP` do Espaço, `KEYUP` do Windows, perda de foco |

- Em todas, o SDL largou cada tecla premida e só depois avisou da perda de foco, tudo no mesmo frame. Nenhum `KEYUP` chegou num frame anterior. No jogo, o `KEYUP` do Espaço põe o lançamento na fila, a perda de foco tira o jogo do ecrã da partida, e o `exit` desse ecrã chama o `let_go`, que deita o lançamento fora antes do tick desse frame. Segurar o Espaço durante um alt-tab não lança.
- Os `KEYUP` vêm do SDL, não da mão. As teclas só se largaram depois de a janela perder o foco, e os avisos chegaram na mesma, no momento da perda. A tecla largada depois, noutra janela, já não chega ao jogo.
- A ordem dos `KEYUP` aponta no mesmo sentido. No terceiro caso, o script carregou primeiro no Espaço e depois no D, mas o D subiu primeiro. Os `KEYUP` vêm pela ordem dos scancodes, os números que o SDL dá a cada tecla física: D 7, Espaço 44, Alt 226, Windows 227. É o que se espera de um ciclo do SDL que percorre a sua tabela de teclas e larga as que estão em baixo, e não de uma mão.
- O Alt e a tecla Windows também aparecem largados, porque o SDL larga todas as teclas que tem em baixo, e não só as do jogo.
- Ao voltar com o D premido, o SDL deu-o como largado (`game keys down: none`): depois de uma perda de foco, esquece todas as teclas. Com a mão, não sabemos se o D volta. O Windows só repete a última tecla premida, e num alt-tab essa é o Tab ou o Alt, não o D. O mais provável é o D ficar largado até ser premido outra vez. Num clique para fora, sem outra tecla pelo meio, um W segurado pode continuar a repetir-se, e a repetição pode chegar ao jogo como uma tecla nova. As teclas simuladas não se repetem, e por isso este ponto fica para o teste à mão.
- Limites: as teclas foram simuladas, e mediu-se num só PC. A troca de janela foi verdadeira, e é ela que faz o SDL largar as teclas. Mas uma mão pode largar a tecla a meio do alt-tab, e outro PC pode ter outra versão do SDL ou do Windows.
- Não lemos o código do SDL. O resultado é o que se mediu, para esta versão e este sistema.

No PC 2, o teste faz-se à mão, com as cinco tentativas das instruções. Nas tentativas 2 e 3, interessa a linha a seguir ao `WINDOWFOCUSGAINED`. Um `KEYDOWN` do D ou do W sem a mão ter largado a tecla quer dizer que a repetição a trouxe de volta. Cada resposta tem uma consequência, para uma issue à parte, com [UX] e [ACESSIBILIDADE]. Sem repetição, o `hold_pressed` não vê a tecla quando o jogador escolhe «Continuar», e o ADR 0024 falha. Com repetição, a primeira chega ao menu da pausa, onde o Espaço confirma a opção escolhida.

## Matéria usada

| Tópico | Slides | No código |
|---|---|---|
| Game loop: tratar os eventos, avançar, desenhar e limitar o ritmo | P7 p.6 | o `while` do `watch` |
| Esvaziar a fila do pygame uma vez, no início do frame | P7 p.13 | `for event in pygame.event.get()` |
| Event Queue: a fila do teclado, que guarda o lançamento até ao tick | P4 pp.34–35 | a razão do script: um `KEYUP` num frame anterior chega a um tick |
| Ciclo de vida dos estados: o `exit` corre em qualquer saída | P5 p.19 | o `exit` do ecrã da partida chama o `let_go`, na pausa e no menu da sala |
| Foco das janelas, o estado das teclas no SDL, scancodes, repetição automática, `Enum`, `dataclass`, dicionário como conjunto ordenado | fora dos slides | `Kind`, `Seen`, `held`, `get_pressed` |

## O que dizer na defesa

Num alt-tab com teclas premidas, o SDL larga cada tecla e avisa da perda de foco no mesmo frame, por esta ordem. Medimo-lo com uma ferramenta que regista o frame de cada aviso, em seis perdas de foco. Os ticks correm no `update`, depois dos eventos do frame; a perda de foco tira o jogo do ecrã da partida, e o `exit` desse ecrã chama o `let_go`, que esvazia a fila antes do tick. Segurar o Espaço durante um alt-tab não lança.

## Perguntas que o docente pode fazer

1. **Porque é que um `KEYUP` num frame anterior seria um problema e no mesmo frame não?** Porque os ticks correm no `update` de cada frame, depois de tratados os eventos desse frame. No mesmo frame, o `KEYUP` põe o lançamento na fila e a perda de foco tira o jogo do ecrã da partida; o `exit` desse ecrã chama o `let_go`, que esvazia a fila antes do tick. Num frame anterior, o `update` desse frame pode correr um tick, que lê a fila e lança.
2. **As teclas simuladas não enganam o teste?** Para esta pergunta, não. As teclas foram simuladas, mas a troca de janela foi um alt-tab verdadeiro, feito pelo Windows, e é a perda de foco que faz o SDL largar as teclas. A simulação não diz o que acontece a uma tecla segurada pela mão ao voltar. O Windows só repete a última tecla premida, que num alt-tab é o Tab ou o Alt, por isso o D provavelmente fica largado; não o sabemos, e fica para o teste à mão.
3. **O script distingue uma tecla largada pelo sistema de uma largada pela mão?** Não, porque o aviso é igual. Por isso as instruções pedem que se segure a tecla até estar na outra janela, e o resumo só olha para os 100 ms antes da perda de foco.
4. **Porque é que o resultado diz a versão do SDL e o sistema operativo?** Porque quem gera estes avisos é o SDL, com código diferente para cada sistema. O resultado vale para essa versão e esse sistema, e por isso se corre nos dois PCs.
5. **Como sabem que os `KEYUP` vêm do SDL e não da mão?** Por duas pistas. Chegaram no momento da perda de foco, antes de as teclas se largarem. E chegaram pela ordem dos scancodes (D 7, Espaço 44, Alt 226), não pela ordem em que as teclas desceram: o Espaço desceu antes do D, e o D subiu primeiro. É o que faz um ciclo que percorre a tabela de teclas.
6. **Um `KEYUP` pode contar para duas perdas de foco?** Não. Ao recuperar o foco, o script esquece os `KEYUP` que já viu, porque pertencem à perda de foco anterior. Sem isso, duas perdas de foco seguidas a menos de 100 ms davam um falso «adiantado» na segunda. Encontrámo-lo na revisão, e há um teste que falhava antes da correção.
7. **O frame do script é igual ao do jogo?** Não. O ritmo é o mesmo (o mesmo vsync e o mesmo limite), mas o script não simula nem desenha, e por isso o seu frame é o mais curto possível. Um frame do jogo dura o mesmo ou mais, e junta pelo menos os mesmos eventos. O script é o caso mais exigente.
