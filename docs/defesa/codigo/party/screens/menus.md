# `party/screens/menus.py`

**Em resumo:** os menus do jogo: uma lista de opções que as setas mexem e o Enter confirma, o menu dos modos, cujas opções dependem do minijogo escolhido antes, e o menu principal, onde também se escrevem os códigos que desbloqueiam tintas. Cada menu é um estado do fluxo, com a base em [`screen.md`](screen.md), e desenha-se no painel de [`menu_panel.md`](menu_panel.md).

## O código, bloco a bloco

### Importações

**Problema:** os menus usam a base, as teclas e o painel dos outros ficheiros do pacote, e o menu principal precisa do autómato que reconhece os códigos.

```python
from party.core.codes import ALPHABET, OTHER_KEY, CodeRecogniser
from party.screens.menu_panel import LINE_GAP, MenuPanel, draw_panel
from party.screens.screen import CONFIRM_KEYS, DOWN_KEYS, UP_KEYS, Screen, draw_menu_background, interface_sound
from party.screens.texts import CODE_NOTICE, GAME_TITLE
```

- Do NDFA dos códigos, o ficheiro importa o alfabeto, o símbolo das outras teclas e o `CodeRecogniser` ([`codes.md`](../core/codes.md)).
- Do resto do pacote, a base e as teclas dos menus ([`screen.md`](screen.md)), o painel ([`menu_panel.md`](menu_panel.md)) e o título do jogo e o aviso dos códigos ([`texts.md`](texts.md)).

### Uma opção de menu: `MenuItem`

**Problema:** uma opção tem palavras, um símbolo para o fluxo e, às vezes, uma ação, e os menus que só diferem nas opções não deviam precisar de classes próprias.

```python
@dataclass(frozen=True, slots=True)
class MenuItem:
    """One option of a menu: its words, the input symbol it gives the flow, and what it does just
    before that, if anything (a new match, for instance)."""

    label: str
    event: FlowEvent
    action: Callable[[], None] | None = None
```

- Uma `dataclass` imutável com três campos ([bases: Dataclasses](../../../bases.md#dataclasses)).
- O `action` é uma função sem argumentos que corre antes de o fluxo mudar. É o que a opção «Contra a IA» e a «Revanche» usam para criar a partida nova (ver o ecrã do jogo, mais abaixo). As outras opções não têm ação.
- `Callable[[], None]` é o tipo de uma função sem argumentos que não devolve nada ([bases: Funções](../../../bases.md#funções)).

### O menu: `MenuScreen`

**Problema:** todos os menus fazem o mesmo (mexer a escolha, confirmar, voltar e desenhar a lista), e só mudam o título e as opções.

```python
class MenuScreen(Screen):
    """A list of options: up and down move the choice, Enter or Space confirms it, and Esc goes
    back. The menus that differ only in their options are objects of this class; the screens that
    behave differently are subclasses. A menu makes its panel once, the first time it is drawn,
    and every frame after that draws the same tree; moving the choice renders nothing."""

    __slots__ = ("_title", "_items", "_chosen", "_panel")

    def __init__(self, title: str | None, items: Sequence[MenuItem]) -> None:
        if not items:
            raise ValueError("a menu needs at least one option")
        self._title: str | None = title
        self._items: tuple[MenuItem, ...] = tuple(items)
        self._chosen: int = 0
        self._panel: MenuPanel | None = None  # made on the first draw

    @property
    def chosen(self) -> MenuItem:
        return self._items[self._chosen]

    @property
    def items(self) -> tuple[MenuItem, ...]:
        """The options, top to bottom."""
        return self._items

    def enter(self) -> None:
        """Each visit starts on the first option, the one most often wanted."""
        self._chosen = 0
```

- O menu de escolha do minijogo é um **objeto desta classe com os seus dados**, criado na `app.py`; o dos modos é um `ChangingMenuScreen`, mais abaixo. Só os ecrãs que se comportam de outra maneira (o menu principal, o menu dos modos, o jogo, a pausa, o fim) são subclasses. Um estado que só difere nos dados não precisa de uma classe própria.
- Um menu sem opções é recusado logo, com `ValueError`.
- O `_chosen` é o número da opção escolhida. O `chosen` (sem `_`) devolve a opção, para os testes e para quem precisar de ler.
- O `items` dá as opções por ordem. É um tuplo, que não se pode mudar. Um teste da `app.py` usa-o para confirmar que cada opção de cada menu tem regra na tabela.
- **O `enter` põe a escolha na primeira opção.** É a ação de entrada da P5 p.19: corre uma vez ao entrar, venha o jogador de onde vier. A primeira opção é a mais pedida (Jogar, Continuar, Revanche).

**Problema:** cada tecla tem de mexer a escolha, confirmá-la ou voltar atrás.

```python
    def key_down(self, key: int) -> FlowEvent | None:
        if key in UP_KEYS:
            self._move(-1)
        elif key in DOWN_KEYS:
            self._move(1)
        elif key in CONFIRM_KEYS:
            interface_sound(Sound.MENU_CONFIRM)
            item = self._items[self._chosen]
            if item.action is not None:
                item.action()
            return item.event
        elif key == BACK_KEY:
            return self.back()
        return None

    def _move(self, step: int) -> None:
        """Move the choice `step` options, wrapping around. With one option nothing moves, so
        nothing sounds: a sound says something changed."""
        if len(self._items) > 1:
            self._chosen = (self._chosen + step) % len(self._items)
            interface_sound(Sound.MENU_MOVE)

    def back(self) -> FlowEvent | None:
        """What Esc means on this menu, and how it sounds: going back, unless a subclass says otherwise."""
        interface_sound(Sound.MENU_BACK)
        return FlowEvent.BACK
```

- Para cima e para baixo, o `_move` mexe a escolha, e ela dá a volta: o `%` é o resto da divisão, e `(0 - 1) % 3` dá 2. Da primeira opção, para cima, vai-se à última. Num menu de uma só opção, as setas não mexem nada, e por isso não soam. Hoje nenhum menu do jogo tem uma só opção; a regra fica no sítio onde se mexe a escolha, para valer em todos.
- Confirmar corre a ação da opção, se tiver, e devolve o símbolo dela ao fluxo. A ação corre antes de o fluxo mudar de ecrã, e é por isso que a partida já existe quando o ecrã do jogo entra.
- O Esc (`BACK_KEY`, de [`keyboard.md`](../core/keyboard.md)) chama o `back`, que por omissão devolve `BACK`. Está num método à parte para o menu principal o poder redefinir.
- Outras teclas não fazem nada, devolvem `None` e não soam.
- **Os sons** ([`interface_sound`](screen.md#o-som-da-interface-interface_sound)): mexer soa a `MENU_MOVE`, confirmar a `MENU_CONFIRM`. O som do Esc está no `back`, e não no `key_down`, porque é o `back` que sabe o que o Esc fez: aqui volta atrás e soa a `MENU_BACK`; no menu principal só mexe a escolha, e soa a `MENU_MOVE`. A pausa e o fim contra a IA são menus, e herdam estes sons sem uma linha a mais.

**Problema:** desenhar o menu em cada frame não pode criar imagens novas em cada frame.

```python
    def draw(self, surface: pygame.Surface) -> None:
        self._draw_under(surface)
        if self._panel is None:
            self._panel = MenuPanel(self._title, [item.label for item in self._items])
        self._panel.choose(self._chosen)
        draw_panel(surface, self._panel, self._panel_top(surface, self._panel.node.size[1]))

    def _draw_under(self, surface: pygame.Surface) -> None:
        """What the menu goes over: the menus' background, unless a subclass says otherwise."""
        draw_menu_background(surface)

    def _panel_top(self, surface: pygame.Surface, height: int) -> int:
        """Where the menu's panel, `height` pixels tall, starts: centred, unless a subclass says otherwise."""
        return centred(surface.get_height(), height)
```

- O pygame cria uma imagem nova (uma `Surface`) de cada vez que escreve um texto. Escrever as opções em cada frame criava dezenas de imagens por segundo, e o `CLAUDE.md` partilhado proíbe criar objetos a cada frame nos caminhos quentes. Por isso, no primeiro desenho, o menu monta o seu painel, um ramo da árvore da interface com todo o texto já escrito (o `MenuPanel`, no bloco seguinte). Os frames seguintes desenham a mesma árvore.
- **Mudar a escolha não escreve texto.** O `choose` passa a escolha do menu ao painel em cada frame, e o painel só mexe em alguma coisa quando ela mudou: troca duas imagens e muda o marcador de linha.
- **O `draw_panel` põe o painel no sítio e desenha-o:** centrado na horizontal, à altura que o `_panel_top` disser. O ecrã só põe a raiz do painel; a árvore põe o resto.
- O `draw` segue sempre os mesmos passos e deixa duas perguntas às subclasses: o que fica por baixo do menu (`_draw_under`) e a que altura fica o painel (`_panel_top`). A pausa e o fim respondem de outra maneira. Esta forma de organizar, um método da base com passos fixos e pontos que as filhas redefinem, é o padrão *Template Method*, que não está nos slides.
- O `_panel_top` recebe a altura do painel, um inteiro, e devolve um inteiro: as posições da árvore são píxeis inteiros, e o `centred` arredonda como o pygame ([`panel.md`](../ui/panel.md)).

### O menu que muda com uma escolha anterior: `ChangingMenuScreen`

**Problema:** as opções do menu dos modos dependem do minijogo escolhido no ecrã antes. A petanca tem três níveis contra a IA, o hóquei e a Pinta um, e os três oferecem a seguir «Criar sala» e «Procurar sala».

```python
class ChangingMenuScreen(MenuScreen):
    """A menu whose options hang on a choice made on an earlier screen, as the modes hang on the
    minigame: the petanque has three levels against the AI, the others one. `options` gives them, and
    each visit reads them again; the panel is made again only when they changed."""

    __slots__ = ("_options",)

    def __init__(self, title: str | None, options: Callable[[], Sequence[MenuItem]]) -> None:
        super().__init__(title, options())
        self._options: Callable[[], Sequence[MenuItem]] = options

    def enter(self) -> None:
        items = tuple(self._options())
        if not items:
            raise ValueError("a menu needs at least one option")
        if items != self._items:
            self._items = items
            self._panel = None  # made again on the next draw, with these options
        super().enter()
```

- **Recebe uma função, e não as opções:** `options` é uma função sem argumentos que devolve as opções de agora. Na `app.py` é a `modes`, que junta as opções contra a IA do minijogo escolhido, que o `MinigameChoice` guarda ([`matches.md`](../matches.md)), às duas da sala ([`app.md`](../app.md)).
- **Lê as opções em cada visita, no `enter`**, a ação de entrada da P5 p.19. Entre visitas, o menu não muda: nunca muda debaixo dos olhos do jogador.
- **Refaz o painel só se as opções mudaram.** Pôr o `_panel` a `None` faz o `draw` seguinte fazê-lo outra vez, com as opções novas; se forem as mesmas, fica o painel que já existe e não se escreve texto novo. Dois `MenuItem` com os mesmos campos são iguais (`==`), porque são uma dataclass.
- **O `super().enter()` vem no fim**, e põe a escolha na primeira opção. Assim, a escolha nunca aponta para uma opção que deixou de existir: vinda da petanca com «Procurar sala» (a 5.ª opção) escolhida, o hóquei tem só três.
- **É uma subclasse, e não um `MenuScreen` com mais um parâmetro**, porque se comporta de outra maneira (relê as opções), como a regra deste ficheiro diz: os menus que só mudam nos dados são objetos do `MenuScreen`; os que mudam no comportamento são subclasses.
- **Alternativa que ficou de lado:** um estado do DFA por minijogo («modos do hóquei», «modos da Pinta»). Duplicava as regras do fluxo a cada minijogo novo, e o minijogo é uma escolha do jogador, não um estado do fluxo (P5 p.7; ADR 0024 e 0039).

### A letra de uma tecla: `key_symbol`

**Problema:** o NDFA dos códigos lê letras, e o pygame dá números de teclas.

```python
def key_symbol(key: int) -> str:
    """The symbol of the codes' alphabet a key stands for: its letter, or one symbol for any other
    key. pygame names a letter key by the letter the keyboard's layout puts on it."""
    name = pygame.key.name(key)
    return name if len(name) == 1 and name in ALPHABET else OTHER_KEY
```

- `pygame.key.name` dá o nome de uma tecla: `"c"` para o C, `"return"` para o Enter, `"up"` para a seta.
- **Uma letra fica a letra; tudo o resto é `?`** (`OTHER_KEY`), o símbolo de «outra tecla» do alfabeto Σ dos códigos ([`codes.md`](../core/codes.md)). O `len(name) == 1` deixa de fora nomes como `"return"`; o `in ALPHABET` deixa de fora números e sinais, como `"1"`.
- **O nome vem da disposição do teclado.** Num teclado francês (AZERTY), a tecla onde está o A dá `"a"`. Por isso os códigos escrevem-se como se leem nas teclas, seja qual for o teclado.
- Esta tradução está aqui, e não no `codes.py`, porque usa o pygame. O autómato fica em Python puro, e testa-se sem janela.

### O menu principal: `MainMenuScreen`

**Problema:** se o Esc saísse do jogo no menu principal, dois Esc seguidos num submenu fechavam o jogo sem querer. E é aqui que se escrevem os códigos secretos (#40), sem estragar o menu.

```python
class MainMenuScreen(MenuScreen):
    """The first screen, q0. Esc does not close the game from here: it moves the choice to "Sair",
    which Enter then confirms, so two quick presses of Esc never close the game by mistake.
    Every key also goes to the NDFA of the codes (P5 pp.11-13; #40), and the menu still does what
    the key does: no code has W or S, the letters that move the choice. A code recognised does what
    `codes` says for it, sounds, and a line under the menu says which one it was, until the menu is
    left. Each visit starts with no code typed (P5 p.19)."""

    __slots__ = ("_codes", "_unlock", "_notice")

    def __init__(self, codes: Mapping[str, Callable[[], None]] | None = None) -> None:
        super().__init__(GAME_TITLE, (MenuItem("Jogar", FlowEvent.PLAY), MenuItem("Sair", FlowEvent.QUIT)))
        self._unlock: dict[str, Callable[[], None]] = dict(codes or {})
        self._codes: CodeRecogniser = CodeRecogniser(self._unlock)
        self._notice: MenuPanel | None = None  # the line of the last code recognised on this visit

    @property
    def notice(self) -> MenuPanel | None:
        """The line under the menu that says the last code recognised on this visit, if any."""
        return self._notice

    def enter(self) -> None:
        super().enter()
        self._codes.reset()
        self._notice = None

    def key_down(self, key: int) -> FlowEvent | None:
        for code in self._codes.read(key_symbol(key)):
            self._unlock[code]()
            interface_sound(Sound.CODE_ACCEPTED)
            self._notice = MenuPanel(None, (CODE_NOTICE.format(code.upper()),), choices=0)
        return super().key_down(key)

    def draw(self, surface: pygame.Surface) -> None:
        super().draw(surface)
        if self._notice is not None and self._panel is not None:
            menu = self._panel.node
            draw_panel(surface, self._notice, menu.offset[1] + menu.size[1] + LINE_GAP)

    def back(self) -> FlowEvent | None:
        quit_line = len(self._items) - 1  # "Sair", the last option
        if self._chosen != quit_line:
            self._chosen = quit_line
            interface_sound(Sound.MENU_MOVE)  # the choice moved; nothing went back
        return None
```

- É o q₀ do DFA, o ecrã onde o jogo abre.
- Redefine só o `back`: o Esc leva a escolha para «Sair» e devolve `None`, ou seja, o fluxo não muda. Sair pede um Enter a seguir. É o padrão State num caso pequeno: o Esc faz uma coisa num submenu e outra aqui.
- **O som segue o que aconteceu:** aqui o Esc só mexeu a escolha, por isso soa a `MENU_MOVE`, e não a `MENU_BACK`. Um som de «voltar» num ecrã que não voltou a lado nenhum enganava. Com «Sair» já escolhido, o Esc não mexe nada, e fica calado.
- Por isso a tabela do fluxo não tem regra para (menu principal, voltar).
- O `super().__init__` chama o construtor do `MenuScreen` com o título e as duas opções.

Os códigos (#40, ADR 0061; a matéria em [`p05_fsm.md`](../../../p05_fsm.md#os-códigos-do-menu-um-ndfa-simulado-com-um-conjunto-de-estados-pp1113)):

- **O que recebe:** `codes` é um dicionário de cada código para uma função sem argumentos, a que desbloqueia. O ecrã não sabe o que ela faz; quem decide é o `paint_codes`, do `matches.py`, que troca a paleta da Pinta ([`matches.md`](../matches.md)); o `run` da `app.py` passa-o ao menu. Sem `codes`, o menu é o de sempre, e os testes que já existiam não mudaram.
- **O autómato:** `CodeRecogniser(self._unlock)` faz o NDFA com as chaves do dicionário, os nomes dos códigos ([`codes.md`](../core/codes.md)).
- **Cada tecla vai ao autómato e ao menu.** O `key_down` traduz a tecla com o `key_symbol` e dá-a ao `read`. Se um código acabou, chama a função dele, toca o `CODE_ACCEPTED` e faz o painel da linha de aviso. Depois, a tecla segue para o `key_down` do `MenuScreen`, como sempre: o Enter confirma, as setas mexem. Nenhum código tem W nem S, as letras que mexem a escolha, por isso escrever um código não mexe no menu (há um teste na `test_app.py`).
- **O aviso faz-se uma vez**, quando o código entra: é um `MenuPanel` de uma linha sem escolha (`choices=0`), com o fundo escuro dos painéis, para se ler sobre a imagem do fundo. Desenhá-lo em cada frame não escreve texto nenhum.
- **Onde aparece:** o `draw` desenha o menu como sempre e, por baixo, o aviso, a `LINE_GAP` píxeis do fundo do painel. O painel do menu já foi posto no sítio pelo `super().draw`, por isso o `offset` e o `size` dele dizem onde acaba.
- **O `enter` põe tudo a zero** (P5 p.19): o autómato volta a {q₀} e o aviso desaparece. Letras escritas noutra visita não contam, e o aviso não fica para sempre.
- **O som:** um tom que sobe de 660 para 1760 Hz, mais longo do que o do Enter, para se distinguir dele. É um dos WAV que o `MixerAudio` lê ([`mixer_audio.md`](../core/mixer_audio.md)).

## Matéria usada

| Tópico | Slides | No código |
|---|---|---|
| O DFA só se lembra do estado | P5 p.7 | o minijogo escolhido vive fora de Q; o `ChangingMenuScreen` lê as opções dele no `enter` |
| NDFA, simulado com o conjunto dos estados ativos | P5 pp.11–13 | o `MainMenuScreen` dá cada tecla ao `CodeRecogniser` ([`codes.md`](../core/codes.md)) |
| Ciclo de vida: o enter põe a zero | P5 p.19 | o `enter` do menu principal volta o autómato a {q₀} e apaga o aviso |

Fora dos slides: o *Template Method* (o `_draw_under` e o `_panel_top`, que a pausa e o fim redefinem, em [`match.md`](match.md)) e o painel feito uma vez (uma cache, como no HUD).

## O que dizer na defesa

- **Menus:** "Um menu que só muda nas opções é um objeto do `MenuScreen` com os seus dados; só os que se comportam de outra maneira têm subclasse. O menu dos modos relê as opções no `enter` (P5 p.19), porque o minijogo escolhido vive fora do DFA (P5 p.7), e o menu principal dá cada tecla a um NDFA que reconhece os códigos (P5 pp.11–13)."

## Perguntas que o docente pode fazer

1. **O Esc no menu principal sai do jogo?** Não. Leva a escolha para «Sair», e é preciso um Enter. Assim, dois Esc seguidos num submenu nunca fecham o jogo por engano.
2. **Porque é que o menu dos modos é um `ChangingMenuScreen`?** Porque as opções mudam com o minijogo escolhido: a petanca tem três níveis contra a IA, o hóquei e a Pinta um. Em cada visita, o menu pergunta que opções há: as do minijogo contra a IA e, a seguir, as duas da sala, que os três têm.
3. **Porque é que o Esc do menu principal soa a «mexer» e não a «voltar»?** Porque ali o Esc só leva a escolha para «Sair», não volta a lado nenhum. O som está no `back` de cada menu, que é quem sabe o que o Esc fez, e diz o que aconteceu.
4. **Onde se escrevem os códigos, e porque só aí?** No menu principal. Lá, as letras não fazem nada, menos o W e o S, que nenhum código tem. Nos outros ecrãs, as letras já querem dizer outra coisa: no jogo, o A e o D movem o jogador.
5. **Escrever um código mexe no menu?** Não. Cada tecla vai ao autómato e depois ao menu, como sempre. As letras dos códigos não são teclas do menu; uma seta ou o Enter a meio fazem o que fazem e partem o código, porque são o símbolo `?`.
6. **Porque é que o ecrã não sabe o que o código faz?** Recebe uma função por código, e o `paint_codes`, do `matches.py`, decide o que ela faz ([`matches.md`](../matches.md)). Assim, o ecrã não depende da Pinta, e os testes dão-lhe funções que só apontam o código numa lista.
