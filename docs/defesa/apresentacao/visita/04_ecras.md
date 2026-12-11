# Paragem 4: ecrãs e som

**Em resumo:** os menus, a pausa e o fim da partida são ecrãs, e a passagem de um para o outro está numa tabela: é uma máquina de estados, da aula das máquinas de estados. Esta paragem mostra essa tabela, os códigos escondidos do menu, o marcador por cima do jogo e o caminho dos sons e das imagens. Em cada um: onde está, como se muda e porquê.

## 1. O fluxo dos ecrãs

**Abrir:** `party/core/flow.py` (Ctrl+P, `flow`), linhas 56 a 63; depois as linhas 104 a 108.

```python
TRANSITIONS: dict[tuple[ScreenId, FlowEvent], ScreenId] = {  # δ as a table (P5 pp.9 and 17)
    (ScreenId.MAIN_MENU, FlowEvent.PLAY): ScreenId.CHOOSE_MINIGAME,
    (ScreenId.CHOOSE_MINIGAME, FlowEvent.PICKED): ScreenId.CHOOSE_MODE,
    (ScreenId.CHOOSE_MINIGAME, FlowEvent.BACK): ScreenId.MAIN_MENU,
    (ScreenId.CHOOSE_MODE, FlowEvent.VS_AI): ScreenId.PLAYING,
    (ScreenId.CHOOSE_MODE, FlowEvent.BACK): ScreenId.CHOOSE_MINIGAME,
    (ScreenId.CHOOSE_MODE, FlowEvent.HOST): ScreenId.HOST_ROOM,
    (ScreenId.CHOOSE_MODE, FlowEvent.FIND): ScreenId.FIND_ROOM,
```

```python
def next_screen(screen: ScreenId, event: FlowEvent) -> ScreenId:
    """δ(screen, event) (P5 p.8). A pair the table leaves out keeps the screen, as a self-loop
    would, so every pair has exactly one result and the DFA is complete (P5 p.8; the `dict.get`
    of p.17)."""
    return TRANSITIONS.get((screen, event), screen)
```

**Dizer:** «Os ecrãs do jogo são uma máquina de estados finita determinista, da P5. Os estados são os ecrãs: os 14 do `ScreenId`, na linha 10. As entradas são o que o jogador escolhe e o que acontece: Jogar, Esc, a janela perdeu o foco, a partida acabou. São o `FlowEvent`, na linha 30. Esta tabela é a função de transição: para cada par (ecrã, entrada), diz qual é o ecrã seguinte. O `next_screen` procura o par; se o par não está na tabela, fica-se no mesmo ecrã. Para mudar o fluxo, muda-se uma linha da tabela. Está numa tabela, e não em `if`s espalhados pelos ecrãs, para o fluxo inteiro se ler num sítio só e se testar sem abrir a janela.»

**Perceber:**

- A máquina é o 5-tuplo da P5 (p.7): **Q**, os estados, são os ecrãs (`ScreenId`); **Σ**, o alfabeto de entrada, são os acontecimentos (`FlowEvent`); **δ**, a função de transição, é a tabela `TRANSITIONS` com o `next_screen`; **q0**, o estado inicial, é o `START`, o menu principal (linha 54). **F**, os estados de aceitação, fica vazio, porque o fluxo não serve para reconhecer palavras. O `EXIT` é só terminal: nenhuma linha sai dele, e o jogo fecha.
- **Determinista** quer dizer que cada par (ecrã, entrada) leva a um só ecrã. **Completa** quer dizer que todos os pares têm resposta: os que faltam na tabela ficam no mesmo ecrã, como se tivessem uma seta para si próprios (P5 p.8).
- `TRANSITIONS.get(par, screen)` procura no dicionário com um valor por defeito: devolve o ecrã do par ou, se o par não estiver lá, o `screen` de onde se partiu.
- «Sair» leva ao `EXIT` a partir de qualquer ecrã. Em vez de 13 linhas iguais, as linhas 99 a 101 juntam-nas à tabela com um ciclo.

## 2. Um objeto por ecrã

**Abrir:** `party/core/flow.py`, linhas 155 a 166; depois `party/screens/screen.py` (Ctrl+P, `screens/screen`), linhas 36 a 62.

```python
    def fire(self, event: FlowEvent) -> None:
        """Read one input symbol (P5 p.23): look the pair up in the table and move there."""
        self._change(next_screen(self._current, event))

    def _change(self, target: ScreenId) -> None:
        """Exit the old screen, switch, enter the new one (P5 p.22). A self-loop runs neither, so an
        event that a screen ignores never restarts it."""
        if target is self._current:
            return
        self._screens[self._current].exit()
        self._current = target
        self._screens[target].enter()
```

**Dizer:** «A tabela diz para onde se vai; o que cada ecrã faz está num objeto. É o padrão **State**, da P4. A classe `Screen`, em `screens/screen.py`, linha 36, tem os métodos que todos os ecrãs têm: `enter`, `exit`, `key_down`, `update` e `draw`. Cada ecrã reescreve só os que precisa. O ciclo da janela chama sempre os mesmos métodos no ecrã que está ligado, sem perguntar qual é. Uma tecla vai para o ecrã ligado, que diz o que ela quer dizer ali: no menu principal, o Enter em «Jogar» dá `PLAY`. O `fire` procura o ecrã seguinte na tabela, e o `_change` faz a troca: chama o `exit` do ecrã que sai e o `enter` do que entra. Os objetos de todos os ecrãs criam-se em `app.py`, linhas 126 a 144.»

**Perceber:**

- `enter` e `exit` são o ciclo de vida de um estado (P5 p.19). O `enter` prepara o ecrã cada vez que se chega a ele: o menu volta à primeira opção, o ecrã do jogo começa a ouvir os golos. O `exit` arruma ao sair.
- Uma entrada que o ecrã ignora não o reinicia: se o ecrã seguinte é o mesmo, o `_change` sai logo (linha 162), sem chamar o `exit` nem o `enter`.
- Os menus leem as teclas por um caminho próprio: setas ou W e S para mudar de opção, Enter ou Espaço para escolher, Esc para voltar (`screens/screen.py`, linhas 13 a 15, e `screens/menus.py`, linhas 58 a 71). É por isso que mudar as teclas do jogador (paragem 1) não mexe nos menus.
- Os menus que só diferem nas opções são objetos da mesma classe, `MenuScreen`. Cada opção é um `MenuItem` (`screens/menus.py`, linhas 19 a 26): o texto, a entrada que dá ao fluxo e, às vezes, uma ação, como começar uma partida nova.
- O fim da partida chega ao fluxo por um evento. Quando a partida acaba, o ecrã do jogo publica `MATCH_OVER`, e o `end_match` (`app.py`, linha 146) passa-o ao fluxo como a entrada `MATCH_ENDED`. Se o golo da vitória e o Esc caírem no mesmo frame, o fim chega já com a pausa aberta, e a tabela leva-o na mesma ao ecrã do fim (`flow.py`, linha 78; ADR 0033).

## 3. Os códigos do menu

**Abrir:** `party/core/codes.py` (Ctrl+P, `codes`), linhas 80 a 87; depois `party/screens/menus.py`, linhas 155 a 160.

```python
    def read(self, symbol: str) -> tuple[str, ...]:
        """Read one symbol of Σ and return the codes it completed, usually none and at most one
        unless a code ends another. A complete code's state has no way on, so it leaves the set on
        the next symbol, and the code is recognised once per time it is typed."""
        if symbol not in ALPHABET:
            raise ValueError(f"{symbol!r} is not in the alphabet: a small letter, or {OTHER_KEY!r} for any other key")
        self._active = frozenset().union(*(self._table.get((state, symbol), frozenset()) for state in self._active))
        return tuple(code for code in self._codes if CodeState(code, len(code)) in self._active)
```

```python
    def key_down(self, key: int) -> FlowEvent | None:
        for code in self._codes.read(key_symbol(key)):
            self._unlock[code]()
            interface_sound(Sound.CODE_ACCEPTED)
            self._notice = MenuPanel(None, (CODE_NOTICE.format(code.upper()),), choices=0)
        return super().key_down(key)
```

**Dizer:** «No menu principal, cada tecla vai também para este reconhecedor de códigos. É uma máquina de estados **não determinista**, da P5. Depois de «c» e «o», tanto pode estar a escrever-se `coral` como `cobre`, por isso a máquina está nos dois estados ao mesmo tempo. Em vez de escolher um, guarda o conjunto de todos os estados possíveis, no `_active`. Cada letra leva cada estado do conjunto aos seus seguintes, e junta tudo num conjunto novo. Um código fica reconhecido quando o seu último estado está no conjunto. Os códigos são os nomes das paletas da Pinta: para juntar um código, junta-se uma paleta em `paint/renderer.py`, linha 53, e a tabela da máquina constrói-se sozinha a partir das palavras.»

**Perceber:**

- Um estado é um par: que código e quantas letras dele já se escreveram (`CodeState`, linha 13). `coral` e `cobre` têm cada um o seu ramo, por isso «co» são dois estados, um em cada ramo.
- O que a torna não determinista: para o mesmo estado e a mesma letra, a tabela pode dar zero, um ou vários estados seguintes (P5 p.11). Do início, um «c» dá três: o próprio início, `coral` com uma letra e `cobre` com uma letra.
- O início fica sempre no conjunto, porque um código pode começar em qualquer tecla. Por isso uma letra errada não obriga a recomeçar: o ramo que falhou morre e os outros continuam.
- O `build_transitions` (linhas 24 a 39) escreve a tabela a partir das palavras. No `read`, o `frozenset().union(...)` junta os conjuntos de chegada de todos os estados ativos. Um `frozenset` é um conjunto que não muda depois de criado.
- Uma tecla que não é letra (Esc, setas, Enter) vale o símbolo `?` (linha 9), que não aparece em código nenhum.
- `matches.py`, linhas 287 a 291, liga cada código à paleta com o mesmo nome. Um código não deve ter W nem S: nada o impede, mas, ao escrevê-lo no menu principal, essas letras também mudavam a opção escolhida.

## 4. O marcador

**Abrir:** `party/core/hud.py` (Ctrl+P, `hud`), linhas 163 a 177.

```python
    def draw(self, surface: pygame.Surface, state: State[Any]) -> None:
        """Draw over `surface`, which already holds the minigame's frame."""
        kind = state.SCORE_KIND
        if state.score != self._score or state.outcome is not self._outcome or kind is not self._score_kind:
            self._score, self._outcome, self._score_kind = state.score, state.outcome, kind
            for number, image in zip(self._numbers, self._render_numbers(state.score), strict=True):
                number.image = image
            self._show_result(state)
            self._placed_for = None  # the sizes changed, so the places hanging on them too
        size = surface.get_size()
        if size != self._placed_for:
            self._place(size)
            self._placed_for = size
        self._show_pulse()
        self._root.draw(surface)
```

**Dizer:** «Por cima de cada minijogo, o HUD desenha o marcador e, no fim, quem ganhou. Lê os dois da fotografia: todos os estados têm o marcador e o resultado, por isso o mesmo HUD serve os três minijogos. O pygame cria uma imagem nova de cada vez que escreve um texto, por isso o HUD só volta a escrever os números quando o marcador muda; nos outros frames, desenha as mesmas imagens. O que se vê é uma árvore de nós, o **scene graph** da P9: cada número está preso ao seu lado, e cada lado ao centro do ecrã. Quando há golo, o número de quem marcou cresce e volta ao tamanho; quanto cresce é o `PULSE_PEAK`, na linha 36.»

**Perceber:**

- O golo chega ao HUD como evento, e não como estado. O ecrã do jogo inscreve o `goal` do HUD no evento `GOAL_SCORED` quando entra (`screens/match.py`, linha 114) e tira-o quando sai. É o Observer com a Event Queue, que a paragem 3 mostrou.
- O **scene graph** (P9 p.16) está em `party/ui/node.py`. Cada nó guarda a sua posição em relação ao pai, por isso mexer num nó mexe em tudo o que está pendurado nele. Os menus usam a mesma árvore (`MenuPanel`, `screens/menu_panel.py`, linha 21): mudar de opção passa o `>` para outra linha, sem escrever texto novo.
- Os números são meio transparentes (`SCORE_ALPHA`, linha 18), para se ver o disco por baixo. Cada um fica do lado do seu jogador: o lugar diz de quem é, sem depender da cor.
- Os textos que o jogador lê são constantes em MAIÚSCULAS: os do fim em `hud.py`, linhas 29 a 35; os dos menus e das salas no `screens/texts.py`, linhas 6 a 31.

## 5. O som e as imagens

**Abrir:** `party/screens/screen.py`, linhas 19 a 22; depois `party/core/services.py` (Ctrl+P, `services`), linhas 91 a 124, e `party/app.py`, linhas 176 a 187.

```python
def interface_sound(sound: Sound) -> None:
    """Play a sound of the interface through the Service Locator (P4 pp.36-37): the screens never
    know which provider makes it, and the null service keeps the tests silent."""
    services.get_audio().play(sound)
```

```python
def start_audio(directory: Path = SOUNDS_DIR) -> Audio | None:
    """The real audio service, after pygame.init; None, which leaves the null service, when this PC
    has no mixer to give or a sound file is missing or broken: the game then runs silent instead
    of stopping (ADR 0055). A file that failed gets a warning in the terminal, with how to make the
    sounds again; a PC with no mixer, none."""
    if pygame.mixer.get_init() is None:
        return None
    try:
        return MixerAudio(directory)
    except (FileNotFoundError, pygame.error) as error:
        print(f"{SOUNDS_NOT_LOADED} ({error})", file=sys.stderr)
        return None
```

**Dizer:** «O som chega por um **Service Locator**, da P4. Há um objeto global, `services` (`services.py`, linha 124), a que qualquer parte do jogo pede o som: `services.get_audio().play(...)`. Quem pede não sabe que classe toca. Ao arrancar, o `run` entrega-lhe o som verdadeiro, o `MixerAudio`, que carrega os doze ficheiros WAV uma vez e os toca com o mixer do pygame. Se o PC não tiver som, ou faltar um ficheiro, fica o `NullAudio`, que não faz nada: o jogo corre em silêncio, com um aviso, e ninguém tem de perguntar se há som. As imagens vêm pelo mesmo caminho. Para mudar um som, troca-se o WAV em `party/assets/sounds/` por outro com o mesmo nome. O volume dos menus é o `UI_VOLUME`, em `mixer_audio.py`, linha 17.»

**Perceber:**

- O **serviço nulo** (`NullAudio`, `services.py`, linha 44) é uma classe com os mesmos métodos, que não fazem nada. Vem do capítulo do Service Locator do livro em que a P4 se baseia (Nystrom), e não dos slides. Os testes correm com ele, por isso não fazem barulho.
- Não é um **Singleton** (P4 pp.18-19): a classe deixa criar outro locator, e o que ele entrega é uma interface, cujo fornecedor se troca com o jogo a correr. Continua a ser estado global, por isso guarda só o som e as imagens (ADR 0060).
- Quem toca o quê: os menus tocam pelo `interface_sound`; o golo e o fim, pelos eventos do jogo (`app.py`, linhas 156 a 173); os toques do disco, o serviço e o power-up do hóquei saem de `hockey/sounds.py`, que lê os estados como o desenho; a IA do hóquei toca quando muda de modo (paragem 5).
- O ficheiro de cada som tem o nome do som em minúsculas: `Sound.GOAL` toca `goal.wav` (`mixer_audio.py`, linha 24). Os sons e as imagens foram gerados por `tools/make_sounds.py` e `tools/make_images.py`.
- A faísca dos toques é uma folha de sprites: seis imagens lado a lado num só PNG, cortadas ao carregar (`images.py`, linha 22). Cada imagem dura 25 ms, contados em tempo e não em frames, por isso a faísca dura o mesmo num ecrã de 60 Hz ou de 240 Hz (`SPARK_FRAME_SECONDS`, linha 15; a conta é feita no `frame_at`, linha 30).

## Experimenta

Cada mudança faz-se, corre-se o jogo (`.venv\Scripts\python -m party`), vê-se e desfaz-se, como na paragem 1.

1. **Mudar o texto de um menu.** Em `party/screens/menus.py`, linha 140, troca `"Jogar"` por `"Começar"`. O menu principal mostra «Começar». O fluxo não muda, porque a opção continua a dar `PLAY`.
2. **Mudar o fluxo.** Em `party/core/flow.py`, linha 81, troca `ScreenId.MAIN_MENU` por `ScreenId.CHOOSE_MINIGAME`. No fim de uma partida contra a IA, o Esc leva à escolha do minijogo em vez do menu principal. Falham dois testes do `tests/test_flow.py`: o que confirma o fim da partida e o que confere a tabela inteira, as 51 regras uma a uma. O jogo corre na mesma.
3. **Um código novo.** Em `party/minigames/paint/renderer.py`, depois da linha 56 (a do `"ciano"`), junta esta linha:

   ```python
       "lima": PaintPalette(((120, 220, 60), (230, 70, 180)), (FLOOR_COLOUR, (78, 143, 39), (150, 46, 117))),
   ```

   No menu principal, escreve `lima`: aparece «Tinta LIMA desbloqueada», e a Pinta passa a verde contra rosa. A máquina de estados ganhou um ramo sem mexer no `codes.py`.
4. **Menus mais baixos.** Em `party/core/mixer_audio.py`, linha 17: `UI_VOLUME: float = 0.1`. Os sons dos menus quase desaparecem; os do jogo ficam iguais.
5. **Um golo que se vê mais.** Em `party/core/hud.py`, linha 36: `PULSE_PEAK: float = 3.0`. No hóquei, depois de cada golo, o número de quem marcou cresce até ao triplo do tamanho.

## Perguntas

<a id="p4-fluxo"></a>
**★ 1. Onde está o fluxo dos menus, e como se muda?**

<details><summary>Resposta</summary>

Em `party/core/flow.py`, na tabela `TRANSITIONS` (linhas 56 a 101). Cada linha diz: estando neste ecrã, com esta entrada, vai-se para aquele. Para mudar o fluxo, muda-se ou junta-se uma linha. Por exemplo, para o Esc no fim da partida levar à escolha do minijogo, troca-se `MAIN_MENU` por `CHOOSE_MINIGAME` na linha 81. Os ecrãs não sabem para onde se vai a seguir: só dizem o que a tecla quer dizer, e a tabela decide.

</details>

<a id="p4-tuplo"></a>
**★ 2. Porque é que o fluxo é uma máquina de estados? Qual é o 5-tuplo?**

<details><summary>Resposta</summary>

Porque o jogo está sempre num ecrã de cada vez, e muda de ecrã conforme o que acontece: é exatamente um estado e uma transição. O 5-tuplo (Q, Σ, δ, q0, F) da P5 (p.7): Q são os ecrãs (`ScreenId`), Σ os acontecimentos (`FlowEvent`), δ a tabela `TRANSITIONS` lida pelo `next_screen`, q0 o menu principal (`START`, linha 54), e F fica vazio, porque o fluxo não reconhece palavras. É determinista (cada par dá um só ecrã) e completa (os pares que faltam ficam no mesmo ecrã). A vantagem: o fluxo todo lê-se numa tabela e testa-se sem janela.

</details>

<a id="p4-codigos"></a>
**★ 3. Como funciona o reconhecedor de códigos? Porque é não determinista?**

<details><summary>Resposta</summary>

Está em `party/core/codes.py`. Cada estado é «este código, com tantas letras escritas». Como `coral` e `cobre` começam ambos por «co», depois dessas duas letras há dois estados possíveis, e a tabela dá vários seguintes para o mesmo par (estado, letra): é isso que a faz não determinista (NDFA, P5 pp.11-13). Em vez de escolher, o `read` guarda o conjunto de todos os estados possíveis e, em cada letra, avança-os todos ao mesmo tempo. Um código fica reconhecido quando o seu estado final está no conjunto. O início está sempre no conjunto, por isso uma letra errada não obriga a recomeçar.

</details>

<a id="p4-locator"></a>
**★ 4. O que é o Service Locator, e porque não um Singleton?**

<details><summary>Resposta</summary>

É um ponto de acesso global a um serviço que esconde quem o fornece (P4 pp.36-37). Em `party/core/services.py`: o jogo pede `services.get_audio().play(som)` e não sabe se do outro lado está o `MixerAudio`, que toca, ou o `NullAudio`, que não faz nada. Um Singleton (P4 pp.18-19) obrigava a existir uma só instância de uma classe concreta, e o código ficava preso a ela. Com o locator, troca-se o fornecedor sem mudar quem pede: os testes correm em silêncio, um PC sem som corre na mesma. O custo é ser estado global escondido, por isso só guarda o som e as imagens (ADR 0060).

</details>

**5. Como se junta um ecrã novo?**

<details><summary>Resposta</summary>

Três passos. Junta-se o nome ao `ScreenId` (`flow.py`, linha 10). Escreve-se a classe do ecrã no ficheiro de `screens/` da sua família (um menu em `menus.py`, um ecrã de sala em `rooms.py`), a partir de `Screen` ou de `MenuScreen`, só com os métodos que mudam. Dá-se-lhe um objeto em `build_flow` (`app.py`, linhas 126 a 144) e juntam-se à tabela as linhas que entram e saem dele. Se faltar o objeto, o jogo nem arranca: o `Flow` verifica que todos os ecrãs têm um (`flow.py`, linhas 127 a 129).

</details>

**6. O que é o padrão State, e onde está?**

<details><summary>Resposta</summary>

Cada estado é um objeto com os mesmos métodos, e quem o usa chama sempre esses métodos, sem perguntar em que estado está (P4 pp.20-22; P5 pp.20-24). No jogo, cada ecrã é um objeto de uma subclasse de `Screen` (`screens/screen.py`, linha 36), e o ciclo da janela chama `key_down`, `update` e `draw` no ecrã ligado. A alternativa era um `if` por ecrã em cada um desses sítios, que crescia com cada ecrã novo.

</details>

**7. Porque é que o Esc no menu principal não fecha o jogo?**

<details><summary>Resposta</summary>

Para dois Esc rápidos nunca fecharem o jogo sem querer. No menu principal, o Esc só leva a escolha para «Sair», e é preciso carregar no Enter para sair (`MainMenuScreen.back`, `screens/menus.py`, linhas 168 a 173).

</details>

**8. O que acontece quando a janela perde o foco?**

<details><summary>Resposta</summary>

O pygame avisa, e o `handle_event` (`app.py`, linha 213) passa ao fluxo a entrada `FOCUS_LOST`. A tabela diz o resto: contra a IA, o jogo vai para a pausa (`flow.py`, linha 72); em rede, abre o menu da sala e a partida continua (linha 87). Nos menus não há linha para essa entrada, por isso fica-se no mesmo ecrã. É uma entrada à parte do Esc para que perder o foco num menu não volte um ecrã atrás.

</details>

**9. Como se junta um código novo ao menu?**

<details><summary>Resposta</summary>

Junta-se uma paleta ao `PALETTES` em `party/minigames/paint/renderer.py` (linha 53): o nome da paleta é o código. O `paint_codes` (`matches.py`, linha 287) liga cada nome à sua paleta, e o `build_transitions` escreve a tabela da máquina a partir das palavras. O código só pode ter letras minúsculas, e não deve ter W nem S, que mudam a opção do menu.

</details>

**10. Onde se muda um som, ou o volume?**

<details><summary>Resposta</summary>

Os sons são os WAV em `party/assets/sounds/`, um por som, com o nome do som em minúsculas (`goal.wav`, `menu_move.wav`…). Para mudar um, troca-se o ficheiro e mantém-se o nome. O volume dos menus é o `UI_VOLUME` (`mixer_audio.py`, linha 17); os sons do jogo tocam no máximo. A lista dos sons é o `Sound`, em `services.py`, linha 14.

</details>

**11. O que acontece se faltar um ficheiro de som?**

<details><summary>Resposta</summary>

O `MixerAudio` falha ao carregar, o `start_audio` apanha o erro, escreve um aviso no terminal e devolve `None`. O locator fica com o `NullAudio`, e o jogo corre em silêncio. Nenhuma parte do jogo tem de perguntar se há som, porque pedir o som dá sempre um objeto que responde a `play`.

</details>

**12. Como é que o HUD sabe que houve golo?**

<details><summary>Resposta</summary>

Por um evento. Em cada frame, o `MatchEvents` (`events.py`, linha 72) compara o estado novo com o anterior; se o marcador subiu, publica `GOAL_SCORED` na fila de eventos do pygame. No frame seguinte, o ciclo da janela entrega-o a quem se inscreveu: o HUD, que faz o número pulsar, e o som do golo. É o Observer (P4 pp.12-14) com a Event Queue (P4 pp.34-35). Compara o marcador, e não um sinal de «golo» no estado, porque em rede o convidado pode perder o estado desse tick (UDP), mas o seguinte já traz o marcador novo.

</details>

**13. Porque é que o HUD não escreve o marcador em todos os frames?**

<details><summary>Resposta</summary>

Porque escrever texto no pygame cria uma imagem nova de cada vez, e isso a 120 frames por segundo é trabalho e memória para nada. O HUD guarda as imagens dos números e só as refaz quando o marcador ou o resultado mudam (`hud.py`, linhas 166 a 170). É uma cache; não vem dos slides.

</details>

**14. O que é o scene graph, e onde está?**

<details><summary>Resposta</summary>

É uma árvore de nós em que cada nó guarda a sua posição em relação ao pai (P9 p.16). Está em `party/ui/node.py` e é usada pelo HUD e pelos menus. Mexer no nó do centro mexe nos dois números de uma vez; no menu, o `>` passa a ser filho da opção escolhida e fica sempre à esquerda dela. Desenha-se do pai para os filhos, por ordem, por isso o que entra depois fica por cima.

</details>

**15. Onde se mudam os textos do jogo?**

<details><summary>Resposta</summary>

São constantes no topo dos ficheiros que os mostram. Os dos menus e das salas em `party/screens/texts.py`, linhas 6 a 31 (`GAME_TITLE`, `WAITING`, `LOBBY_TITLE`…); as opções de cada menu, onde o menu é criado (`app.py`, linhas 126 a 144, e `MainMenuScreen`, `screens/menus.py`, linha 140). Os do fim da partida em `party/core/hud.py`, linhas 29 a 35 (`GANHA A ESQUERDA`, `EMPATE`, `GANHASTE`).

</details>

**16. Para que serve o `enter` de cada ecrã?**

<details><summary>Resposta</summary>

Corre uma vez de cada vez que o fluxo chega a esse ecrã (P5 p.19). Cada ecrã põe-se pronto: o menu volta à primeira opção, o menu principal esquece as letras escritas, o ecrã do jogo inscreve o HUD no golo e começa a ouvir os sons. O `exit` desfaz o que o `enter` fez, como tirar o HUD da lista do golo. Assim, nenhum ecrã fica a ouvir eventos depois de sair.

</details>

**17. O que é uma `Surface`, e o que faz o `blit`?**

<details><summary>Resposta</summary>

Uma imagem é uma grelha de píxeis, cada um com três números de 0 a 255: vermelho, verde e azul. No pygame, uma imagem é uma `Surface`, e a janela também (PyGame 101 p.5). Desenhar uma imagem é copiar os píxeis de uma surface para outra, numa posição: é o `blit`. Ao carregar, o `convert`, que o slide usa na p.7 sem o explicar, põe a imagem no formato da janela, para o `blit` não ter de converter em cada frame (`images.py`, linhas 71 e 72: `convert` no fundo, que é opaco, e `convert_alpha` na folha da faísca).

</details>

**18. O que é o alfa, e onde o usam?**

<details><summary>Resposta</summary>

Um quarto número por píxel diz quanto ele tapa: 0 é invisível, 255 tapa tudo, e no meio as cores misturam-se (ficha da UC; os slides não o explicam). Os números do marcador usam o alfa da surface inteira, a 160 (`SCORE_ALPHA`, `hud.py`, linha 18), para o disco se ver quando passa por baixo. A faísca usa o alfa por píxel, e as bordas ficam meio transparentes. A colorkey, uma cor que nunca se desenha, ficou de fora: com ela, cada píxel ou tapa ou não tapa, e as bordas ficavam em escada.

</details>
