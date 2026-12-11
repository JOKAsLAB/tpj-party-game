# `party/screens/match.py`

**Em resumo:** a partida contra a IA: o ecrã onde se joga, a pausa por cima dele e o fim, com revanche. Também diz o que um ecrã de partida precisa de um minijogo para o desenhar e para o fazer soar, sem saber que minijogo é. A partida em rede usa estas peças, mas tem os seus ecrãs, em [`room_match.md`](room_match.md).

## O código, bloco a bloco

### Importações e constantes

**Problema:** a pausa e o fim precisam de uma transparência, de uma posição e de um tempo, e cada número precisa de um nome que diga o que é.

```python
DIM_ALPHA: int = 150  # of 255: how much the pause darkens the stopped match under it
END_MENU_OFFSET: int = 110  # pixels below the centre: the end's options go under the HUD's result
END_INPUT_DELAY_NS: int = NANOSECONDS_PER_SECOND // 2  # how long the end of a match ignores keys
```

- **O `END_INPUT_DELAY_NS`:** meio segundo, em nanossegundos, como o resto do tempo do jogo ([bases: Tempo em nanossegundos](../../../bases.md#tempo-em-nanossegundos)). Explica-se no ecrã do fim.
- O `DIM_ALPHA` explica-se na pausa. O `END_MENU_OFFSET` e o `END_INPUT_DELAY_NS` servem também o fim da partida em rede ([`room_match.md`](room_match.md)).

### O desenho e os sons de um minijogo, e o estado das teclas

**Problema:** o ecrã do jogo tem de desenhar qualquer minijogo, de tocar os sons dele e de saber que teclas estão premidas quando o jogo começa ou volta da pausa.

```python
class MatchRenderer[S](Protocol):
    """How a minigame draws a frame between its last two states (interpolation, ADR 0009)."""

    def draw(self, surface: pygame.Surface, previous: S, current: S, alpha: float) -> None: ...


class MatchSounds[S](Protocol):
    """How a minigame plays what happens in a match: it follows each match from its first state and
    hears every state of each frame, oldest first, so a frame that ran two ticks misses neither
    (ADR 0056)."""

    def start(self, first: S) -> None: ...

    def hear(self, states: Sequence[S]) -> None: ...


class Silent:
    """The sounds of a match screen built without any, as the tests that do not listen: nothing to
    follow, nothing to play. A Null Object, as the null audio service: from the Service Locator
    chapter of the book P4 follows (Nystrom), not from the slides. The goal and the end still
    sound, from the game events."""

    __slots__ = ()

    def start(self, first: object) -> None:
        """Nothing to follow."""

    def hear(self, states: Sequence[object]) -> None:
        """Nothing to play."""


SILENT: Silent = Silent()


def is_key_down(key: int) -> bool:
    """Whether `key` is down now. SDL keeps the state of every key, even of the presses a menu
    took, so the answer is right as play comes back from the pause."""
    return pygame.key.get_pressed()[key]
```

- O `MatchRenderer` é um contrato: qualquer objeto com este `draw` serve. O do hóquei é o `HockeyRenderer`. O ecrã do jogo não sabe que minijogo desenha.
- **O `MatchSounds` é o contrato dos sons (#42, ADR 0056).** O `start` recebe o primeiro estado de cada partida, para o minijogo saber de onde parte. O `hear` recebe todos os estados de um frame, do mais velho ao mais novo. Um frame lento pode correr dois ticks, e um toque no primeiro não se perde. O do hóquei é o `HockeySounds` ([`sounds.md`](../minigames/hockey/sounds.md)); a `app.py` escolhe o de cada minijogo ([`app.md`](../app.md)).
- **Porque os sons leem os estados, como o desenho.** O estado é imutável (ADR 0008), e quem precisa dele lê-o. A simulação não sabe que há som. No convidado em rede, que não corre a simulação, os estados chegam por UDP, e os sons ouvem-se com o mesmo código.
- **O `Silent` é um objeto que não faz nada**, com os mesmos dois métodos. Os ecrãs que ninguém montou com sons (a maior parte dos testes) recebem-no por defeito, e o ecrã chama `start` e `hear` sem perguntar se há sons. Chama-se Null Object. Não vem dos slides: vem do capítulo do Service Locator do livro que a P4 segue (Nystrom, *Game Programming Patterns*), onde o serviço de áudio nulo faz o mesmo. O nosso `NullAudio` é outro exemplo ([`services.md`](../core/services.md)).
- O `SILENT` é o único que se cria: não guarda nada, e por isso um chega para todos os ecrãs. O golo e o fim continuam a soar sem ele, porque esses vêm dos eventos de jogo (ADR 0033).
- O `is_key_down` pergunta ao SDL, a biblioteca por baixo do pygame, se uma tecla está em baixo agora. O SDL guarda o estado de todas as teclas, mesmo das que um menu usou. Por isso, quando o jogador carrega em «Continuar» com o D premido, a resposta para o D é «sim».
- Fica numa função à parte para os testes a trocarem por outra (o conjunto de teclas que querem), sem teclado de verdade.

### O jogo: `PlayingScreen`

**Problema:** a partida tem de continuar igual depois de uma pausa, mas um DFA só se lembra do estado em que está.

```python
class PlayingScreen[S: State[Any]](Screen):
    """The match. The keys go to the keyboard controller, except Esc, which goes back: to the
    pause. The match lives in this object, outside Q: a DFA remembers only its state (P5 p.7), and
    the match has to outlive a pause. `enter` and `exit` do the same whatever the way in or out (P5
    p.19), so a new match is made by the option that asks for one, before the flow moves here. The
    match's goals and end go out as game events (ADR 0033): the end moves the flow, through whoever
    hears it, and the HUD hears the goals while the match is on screen, from `enter` to `exit`. The
    rest of what happens in it, the minigame's `sounds` hear from the states of each frame."""

    __slots__ = (
        "_keyboard", "_make_match", "_renderer", "_hud", "_events", "_match_events", "_is_down", "_sounds", "_match",
    )

    def __init__(
        self,
        keyboard: KeyboardController,
        make_match: Callable[[KeyboardController], GameLoop[S]],
        renderer: MatchRenderer[S],
        hud: Hud,
        events: GameEvents,
        is_down: Callable[[int], bool] = is_key_down,
        sounds: MatchSounds[S] = SILENT,
    ) -> None:
        self._keyboard: KeyboardController = keyboard
        self._make_match: Callable[[KeyboardController], GameLoop[S]] = make_match
        self._renderer: MatchRenderer[S] = renderer
        self._hud: Hud = hud
        self._events: GameEvents = events
        self._match_events: MatchEvents = MatchEvents(events)  # the producer: what changed in each frame
        self._is_down: Callable[[int], bool] = is_down
        self._sounds: MatchSounds[S] = sounds
        self._match: GameLoop[S] | None = None
```

- **A partida vive neste objeto, fora de Q.** O DFA lembra-se só do ecrã em que está (o estado); o resto (o marcador, as posições, o relógio) é outro tipo de memória. Se a partida fosse um estado, sair para a pausa e voltar perdia-a. Assim, a pausa sai do Jogo e volta a ele, e a partida está onde ficou.
- O ecrã recebe tudo de fora: o teclado, uma função que cria a partida, o desenho do minijogo, o HUD, os eventos de jogo e a pergunta das teclas. É genérico no tipo do estado (`S`), como o `GameLoop` ([bases: Genéricos](../../../bases.md#genéricos)), e serve qualquer minijogo.
- **Os eventos de jogo (#15, ADR 0033).** O `events` é o `GameEvents` do jogo, o mesmo para todos: quem publica e quem ouve encontram-se nele ([`events.md`](../core/events.md)). O `_match_events` é o produtor da P7 p.3: em cada frame compara o estado da partida com o anterior e publica o golo e o fim. O ecrã cria o seu, porque o produtor guarda o último estado desta partida.
- **Os sons do minijogo (#42).** O `sounds` é o último parâmetro e tem valor por defeito, o `SILENT`. Os testes que já existiam continuam a criar o ecrã como antes, sem sons. A `app.py` passa o seu.
- O `_match` começa a `None`: antes da primeira escolha, não há partida.

**Problema:** começar uma partida nova e retomar uma pausada entram no mesmo ecrã, mas não podem fazer o mesmo.

```python
    @property
    def match(self) -> GameLoop[S] | None:
        """The match being played or paused, or None before the first one."""
        return self._match

    def new_match(self) -> None:
        """Make a new match, which starts when the flow enters this screen; the old one is dropped."""
        match = self._make_match(self._keyboard)
        self._match = match
        self._match_events.start(match.current)
        self._sounds.start(match.current)

    def enter(self) -> None:
        """Start or resume the match, with the movement keys that are already down (ADR 0024), and
        have the HUD hear the goals. Whoever subscribes unsubscribes (P7 p.25): `exit` does."""
        self._loop().resume()  # a new match was never paused, and resume leaves it as it is
        self._keyboard.hold_pressed(self._is_down)
        self._events.subscribe(GOAL_SCORED, self._hud.goal)

    def exit(self) -> None:
        """Stop the clock, let go of every key and stop the HUD hearing goals, whether to the
        pause, to the end or out."""
        self._loop().pause()
        self._keyboard.let_go()
        self._events.unsubscribe(GOAL_SCORED, self._hud.goal)
```

- **O `new_match` é a ação das opções «Contra a IA» e «Revanche».** Corre antes de o fluxo entrar aqui. Retomar a pausa («Continuar» ou Esc) não tem ação, e a partida fica a mesma.
- **O `new_match` também recomeça o produtor** com o primeiro estado da partida nova (`start`). Na revanche, isto é o que faz o produtor comparar com o 0-0, e não com o fim da partida anterior; sem isso, o fim da revanche nunca se publicava.
- **E recomeça os sons**, pela mesma razão: o `HockeySounds` compara cada estado com o anterior, e o anterior da revanche é o primeiro estado dela, não o último da partida velha.
- Porque não decidir no `enter` se a partida é nova? Porque o `enter` teria de saber de onde se veio, e a P5 p.19 diz que a ação de entrada faz o mesmo seja qual for o caminho. Assim, cada `enter` e cada `exit` fazem sempre o mesmo, e quem pede uma partida nova é a opção que o diz.
- **O `enter`** retoma o relógio da partida. Numa partida nova, que nunca pausou, o `resume` não faz nada ([`loop.md`](../core/loop.md)). Depois, passa ao teclado as teclas de movimento que já estão premidas, que contam logo ([`keyboard.md`](../core/keyboard.md), ADR 0024).
- **O `exit`** para o relógio e o teclado larga tudo. Corre ao ir para a pausa, ao acabar a partida e ao fechar a janela a meio. As teclas largadas durante a pausa nunca chegam ao teclado, porque é o menu que as recebe, e o `let_go` resolve isso: manda um `Neutral` no tick seguinte.
- **A vida do handler do HUD (P7 p.25).** O slide diz: inscrever quando o objeto fica ativo, tirar quando fica inativo. O `enter` inscreve o `hud.goal` no `GOAL_SCORED` e o `exit` tira-o. Com a pausa aberta, o HUD não ouve golos, e não há golos, porque a partida está parada. Ir à pausa e voltar inscreve e tira o mesmo handler muitas vezes, e o `GameEvents` dá erro se alguma vez ficar inscrito duas vezes. Um teste faz esse caminho (`tests/test_screens_match.py`).
- **`self._hud.goal` é um método usado como handler** (a forma funcional do Observer, P4 p.14). Cada vez que se escreve, o Python cria um objeto novo, mas dois são iguais (`==`) quando são o mesmo método do mesmo objeto. Por isso o `unsubscribe` do `exit` encontra o que o `enter` inscreveu.
- O `_loop` devolve a partida ou rebenta, se não houver (último bloco).

**Problema:** no jogo, as teclas vão para o controlador de teclado, menos a que abre a pausa.

```python
    def key_down(self, key: int) -> FlowEvent | None:
        if key == BACK_KEY:
            interface_sound(Sound.MENU_BACK)
            return FlowEvent.BACK
        self._keyboard.press(key)
        return None

    def key_up(self, key: int) -> None:
        self._keyboard.release(key)
```

- O Esc soa a `MENU_BACK`, devolve `BACK`, e a tabela leva à pausa. As teclas do jogo não fazem som: o que soa é o que acontece na partida, pelos sons do minijogo (no hóquei, desde a #42). O Esc nunca chega ao teclado, e por isso o `KeyBindings` recusa-o como tecla de uma ação ([`keyboard.md`](../core/keyboard.md)).
- As outras teclas vão para o controlador, que as põe na fila até ao próximo tick (Command e Event Queue, P4).
- Nos menus, as teclas não chegam ao teclado: cada ecrã trata as suas. É isto que a issue pedia: com a pausa aberta, as teclas não vão para a fila do teclado.

**Problema:** a partida tem de avançar a cada frame, quem precisa de saber de um golo ou do fim (o HUD, o fluxo, o som) tem de ser avisado sem que o ecrã os conheça, e os sons do minijogo têm de ouvir cada tick.

```python
    def update(self, frame_ns: int) -> FlowEvent | None:
        """The match's frame, then what changed in it goes out as game events (P7 p.3), and its
        states to the sounds. The screen says nothing to the flow: the end reaches it as an event,
        at the start of the next frame."""
        loop = self._loop()
        loop.advance(frame_ns)
        self._match_events.watch(loop.current)
        self._sounds.hear(loop.frame_states)
        return None

    def draw(self, surface: pygame.Surface) -> None:
        loop = self._loop()
        self._renderer.draw(surface, loop.previous, loop.current, loop.alpha)
        self._hud.draw(surface, loop.current)  # over the minigame: the score, and who won at the end

    def _loop(self) -> GameLoop[S]:
        if self._match is None:
            raise RuntimeError("no match: the option that leads here must call new_match first")
        return self._match
```

- O `update` avança o game loop com o tempo do frame ([`loop.md`](../core/loop.md)). Depois, o produtor olha para o estado novo (`watch`) e publica o que mudou: um `GOAL_SCORED` por golo e, quando alguém ganhou, um `MATCH_OVER` ([`events.md`](../core/events.md)).
- **Depois, os sons ouvem os estados do frame** (`frame_states`). O produtor só precisa do último, porque o placar não volta atrás. Um toque no taco dura às vezes um só tick, e num frame de dois ticks o último estado já não o tem. Por isso os sons recebem todos ([`sounds.md`](../minigames/hockey/sounds.md)).
- **O `update` devolve sempre `None`.** Até à #15, devolvia `MATCH_ENDED` quando via o resultado no estado. Agora, o fim chega ao fluxo como evento: a `app.py` inscreve no `MATCH_OVER` um handler que dispara o `MATCH_ENDED` ([`app.md`](../app.md)). O fim tem um só caminho, contra a IA e em rede (ADR 0033, opção B).
- **O ecrã de fim aparece um frame depois.** O evento vai para a fila e é entregue no início do frame seguinte (P7 pp.12–13). Esse frame ainda desenha a partida, com o resultado do HUD já por cima; a 60 FPS, são 17 ms.
- Só o ecrã do jogo avança a partida. Nos outros ecrãs, o relógio da partida está parado.
- O `draw` desenha o minijogo entre os dois últimos estados e põe o HUD por cima, como a `app.py` fazia antes.
- O `_loop` rebenta com uma mensagem clara se alguém entrar no jogo sem ter criado a partida: é um erro de quem montou os ecrãs, e é melhor vê-lo logo.

### A pausa: `PauseScreen`

**Problema:** a pausa tem de mostrar a partida parada por baixo, mais escura, para o jogador saber onde está.

```python
class PauseScreen(MenuScreen):
    """The pause, over the stopped match, darkened. It has only the options that do something in
    M1: "Opções" comes in when there is something in it. Esc goes back, that is, to the match."""

    __slots__ = ("_under", "_dim")

    def __init__(self, under: Screen) -> None:
        super().__init__("PAUSA", (
            MenuItem("Continuar", FlowEvent.RESUME),
            MenuItem("Menu principal", FlowEvent.TO_MENU),
            MenuItem("Sair", FlowEvent.QUIT),
        ))
        self._under: Screen = under
        self._dim: pygame.Surface | None = None  # made on the first draw, at the window's size

    def _draw_under(self, surface: pygame.Surface) -> None:
        self._under.draw(surface)
        if self._dim is None or self._dim.get_size() != surface.get_size():
            self._dim = pygame.Surface(surface.get_size())  # black, as every new surface
            self._dim.set_alpha(DIM_ALPHA)
        surface.blit(self._dim, (0, 0))
```

- Três opções: Continuar, Menu principal e Sair. As Opções da decisão de 1 nov não aparecem enquanto não tiverem nada (ADR 0024).
- O Esc usa o `back` da base e devolve `BACK`. Na tabela, (pausa, voltar) leva ao jogo: o Esc abre e fecha a pausa.
- **O que fica por baixo** é o ecrã do jogo, que a pausa recebe no construtor (`under`). A pausa pede-lhe que se desenhe e escurece-o com uma imagem preta meio transparente (o `set_alpha`, 150 em 255). A imagem preta faz-se uma vez e reaproveita-se.
- A pausa não conhece a partida, só um `Screen` que se sabe desenhar. Os testes dão-lhe um ecrã que pinta tudo de uma cor.

### O fim da partida: `MatchOverScreen`

**Problema:** o fim aparece sem o jogador o pedir, e uma tecla carregada para o jogo nesse instante não pode escolher a revanche por ele.

```python
class MatchOverScreen(MenuScreen):
    """The end of a match, over its last frame, where the HUD shows who won. It comes without the
    player asking for it, so for a moment it ignores the keys: a key meant for the match must not
    choose for the player. Until then it shows no options either, so every option on screen takes
    keys. Esc goes back, to the main menu."""

    __slots__ = ("_under", "_shown_ns")

    def __init__(self, under: Screen, rematch: Callable[[], None]) -> None:
        super().__init__(None, (
            MenuItem("Revanche", FlowEvent.REMATCH, rematch),
            MenuItem("Menu principal", FlowEvent.TO_MENU),
        ))
        self._under: Screen = under
        self._shown_ns: int = 0

    def enter(self) -> None:
        super().enter()
        self._shown_ns = 0

    def update(self, frame_ns: int) -> FlowEvent | None:
        self._shown_ns += frame_ns
        return None

    def key_down(self, key: int) -> FlowEvent | None:
        return super().key_down(key) if self._ready() else None

    def draw(self, surface: pygame.Surface) -> None:
        if self._ready():
            super().draw(surface)
        else:
            self._draw_under(surface)  # the result alone, until the options take keys

    def _ready(self) -> bool:
        """Whether the moment that ignores the keys is over."""
        return self._shown_ns >= END_INPUT_DELAY_NS

    def _draw_under(self, surface: pygame.Surface) -> None:
        self._under.draw(surface)

    def _panel_top(self, surface: pygame.Surface, height: int) -> int:
        return surface.get_height() // 2 + END_MENU_OFFSET
```

- Duas opções, Revanche e Menu principal, sem título: o HUD, desenhado pelo ecrã do jogo por baixo, já mostra quem ganhou e o resultado.
- **A revanche** recebe a função que cria a partida nova (`rematch`, que na `app.py` é o `new_match` do ecrã do jogo). O fim não conhece o ecrã do jogo para isso: recebe só a função.
- **Meio segundo sem teclas:** o `enter` põe o contador a zero, o `update` soma o tempo de cada frame, e o `key_down` ignora tudo até passar o meio segundo (o `_ready`). Sem isto, um Espaço ou um Enter carregado no último instante da partida escolhia logo a revanche. Os outros ecrãs não precisam disto, porque o jogador chega lá por escolha sua.
- **Nesse meio segundo, as opções não aparecem:** o `draw` mostra só o último frame do jogo, com o resultado. Se as opções aparecessem logo, um Enter carregado nesse instante perdia-se sem o jogador perceber porquê. Assim, tudo o que está no ecrã responde às teclas. O mesmo `_ready` decide as duas coisas, e por isso não se desencontram.
- A seleção começa na Revanche (o `enter` da base), que é o que mais se escolhe a seguir a uma partida.
- O Esc devolve `BACK`, e a tabela leva ao menu principal.
- O painel fica abaixo do centro do ecrã (`END_MENU_OFFSET`), por baixo do resultado do HUD, que está centrado.

## Matéria usada

| Tópico | Slides | No código |
|---|---|---|
| Ciclo de vida: enter e exit fazem o mesmo venha-se de onde vier | P5 p.19 | o `enter` dos menus e do jogo; a partida nova é ação da opção |
| O DFA só se lembra do estado | P5 p.7 | a partida vive no `PlayingScreen`, fora de Q |
| Command e Event Queue: as teclas viram comandos na fila | P4 pp.3–7 e 34–35 | o `PlayingScreen` passa as teclas ao `KeyboardController` |
| Game Loop | P4 p.24 | o `update` do jogo avança o `GameLoop` |
| Produtor de eventos | P7 p.3 | o `MatchEvents` de cada ecrã da partida, com `start` na partida nova e `watch` em cada frame |
| Vida de um listener: inscrever ao ativar, tirar ao desativar | P7 p.25 | o `enter` e o `exit` do `PlayingScreen` inscrevem e tiram o handler do HUD |
| Observer, na forma funcional | P4 p.14 | o `hud.goal` como handler do `GOAL_SCORED` |
| O fim chega ao fluxo como evento, no frame seguinte | P7 pp.12–13 | o `update` dos ecrãs da partida devolve `None`; o `MATCH_ENDED` vem do handler da `app.py` |
| Estado imutável lido por quem precisa | P4 p.24 (Game Loop), ADR 0008 | os sons do minijogo ouvem os `frame_states` dos dois ecrãs da partida, como o desenho lê o `previous` e o `current` |

Fora dos slides: o *Template Method* (o `_draw_under` e o `_panel_top` do `MenuScreen`, redefinidos pela pausa e pelo fim), o `Protocol` genérico (`MatchRenderer`, `MatchSounds`), o meio segundo sem teclas no fim e o `Silent` (Null Object, do capítulo do Service Locator do livro que a P4 segue, Nystrom, *Game Programming Patterns*).

## O que dizer na defesa

- **Ciclo de vida:** "O `enter` e o `exit` fazem sempre o mesmo, venha-se de onde vier (P5 p.19). O jogo para o relógio no `exit` e retoma-o no `enter` sem perder a partida, e o HUD ouve os golos só enquanto o ecrã da partida está ativo (P7 p.25)."

## Perguntas que o docente pode fazer

1. **Como é que a partida sobrevive à pausa?** A partida vive no objeto do ecrã do jogo. Ir para a pausa corre o `exit` do jogo, que para o relógio sem apagar a partida, e voltar corre o `enter`, que o retoma.
2. **Como sabe o ecrã do jogo se a partida é nova ou retomada?** Não sabe, nem precisa. A partida nova é criada pela opção que a pede, antes de entrar. O `enter` faz sempre o mesmo (P5 p.19).
3. **Porque é que o ecrã de fim ignora as teclas durante meio segundo?** Porque aparece sem o jogador o pedir. Uma tecla carregada para o jogo no último instante escolheria a revanche sem querer. Nesse meio segundo, as opções não aparecem, para nada no ecrã ignorar teclas.
4. **Como é que a pausa desenha o jogo por baixo sem conhecer a partida?** Recebe o ecrã do jogo como um `Screen` e pede-lhe que se desenhe. Depois, escurece-o.
5. **Porque é que o ecrã da partida deixou de devolver `MATCH_ENDED`?** Porque o fim passou a ser um evento de jogo (ADR 0033). O ecrã publica-o, e quem quiser ouve-o: o fluxo e o som. Se o ecrã continuasse a devolver `MATCH_ENDED`, o fim tinha dois caminhos, e um ouvinte novo obrigava a mexer no ecrã.
6. **Porque é que o HUD se inscreve no `enter` e não no construtor?** Porque a P7 p.25 diz que um listener se inscreve quando fica ativo e sai quando fica inativo. Inscrito no construtor, o HUD ouvia golos com o ecrã fechado, e ninguém o tirava. Inscrever e tirar em cada entrada e saída é seguro porque o `GameEvents` recusa a mesma inscrição duas vezes: um erro no par `enter`/`exit` aparece nos testes.
7. **Como é que o ecrã da partida toca os sons do hóquei sem saber que é hóquei?** Recebe um `MatchSounds`, um contrato com `start` e `hear`. Chama `start` com o primeiro estado de cada partida e `hear` com os estados de cada frame. A `app.py` dá-lhe o objeto que escolhe o minijogo, o `MinigameSounds` ([`matches.md`](../matches.md)); o do hóquei decide o que soa ([`sounds.md`](../minigames/hockey/sounds.md)).
8. **Porque é que os sons recebem todos os estados do frame, e o produtor do golo só o último?** Porque um toque pode durar um só tick, e um frame lento corre dois. O placar não volta atrás, e por isso o último estado basta para o golo. Um toque que só existiu no primeiro tick perdia-se.
9. **Para que serve o `Silent`?** É o valor por defeito dos sons: um objeto com os mesmos métodos, que não faz nada (Null Object). O ecrã chama-o sempre, sem `if` para ver se há sons, e os testes que não ouvem nada criam o ecrã como antes. Não vem dos slides; vem do livro que a P4 segue, onde o serviço de áudio nulo faz o mesmo.
