# `party/core/services.py`

**Em resumo:** quando uma parte do jogo quer tocar um som ou desenhar uma imagem, pede o serviço a um balcão único e não precisa de saber quem está do outro lado. No jogo, do outro lado está quem toca os sons e quem leu as imagens dos ficheiros; nos testes, serviços que não fazem nada. Assim, o código que toca sons e desenha imagens é o mesmo nos dois casos, e os testes correm sem placa de som e sem janela.

Um **serviço** é uma coisa de que muitas partes do jogo precisam e que dura o jogo todo, como o som. Este ficheiro tem as três peças do Service Locator da P4 p.36, para dois serviços: as **interfaces** (`Audio` e `Images`), que dizem o que se pode pedir; os **providers**, as classes que o fazem (aqui os nulos, `NullAudio` e `NullImages`; os verdadeiros, `MixerAudio` e `LoadedImages`, têm ficheiro seu); e o **locator** (`ServiceLocator`), o balcão a que se pede cada serviço. A matéria está explicada em [`p04_padroes.md`](../../../p04_padroes.md), nas secções Service Locator e Singleton; as decisões, nos ADR 0034 (o áudio) e 0060 (as imagens).

## O código, bloco a bloco

### Importações e os sons

**Problema:** quem toca um som tem de dizer qual, e um nome escrito à mão (`"golo"`) pode ter uma gralha que ninguém vê.

```python
"""The game's services, which code anywhere asks for without knowing who provides them: the audio
and the images. The AI asks for the audio too, and the rules and the AI never import pygame, so this
module names pygame's Surface only for the type checker: Python 3.14 reads an annotation only when
something asks for it (PEP 649)."""

from abc import ABC, abstractmethod
from enum import Enum, auto
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from pygame import Surface


class Sound(Enum):
    """The sounds the game asks for, one per fact that has one. The menus and each minigame add
    theirs as they get them (M4)."""

    GOAL = auto()
    MATCH_OVER = auto()
    MENU_MOVE = auto()  # the choice moved, in any menu or list
    MENU_CONFIRM = auto()  # an option chosen, or a yes said
    MENU_BACK = auto()  # Esc: back, out of a room, or the pause opened
    CODE_ACCEPTED = auto()  # a code typed on the main menu unlocked something (#40)
    PUCK_HIT_PADDLE = auto()  # hockey: the puck hit a paddle
    PUCK_HIT_WALL = auto()  # hockey: the puck hit a wall or an obstacle; petanque: a ball or the jack hit a stone
    POWERUP_TAKEN = auto()  # hockey: the puck took a power-up; Pinta: a player took a pick-up
    PUCK_SERVED = auto()  # hockey: the puck waits for a serve; petanque: a new round waits for its first throw
    AI_ATTACK = auto()  # hockey AI: it went for the puck (a Mealy output of its FSM, P5 pp.14-15)
    AI_ALARM = auto()  # hockey AI: a shot sent it back to defend (the same)
    PAINT_SHOT = auto()  # Pinta: a ball left a player
    PAINT_SPLAT = auto()  # Pinta: a ball landed and painted the floor
    PAINT_DRIP = auto()  # Pinta: the drops of a splash landed and painted
    POWERUP_SHOWN = auto()  # Pinta: a pick-up showed on the floor
    POWERUP_ENDED = auto()  # Pinta: a picked-up kind of shot ran out
    CHARGE_FULL = auto()  # Pinta and petanque: a charge reached its furthest
    BALL_THROWN = auto()  # petanque: a ball left the circle
    BALL_LANDED = auto()  # petanque: a ball touched the ground
    BALLS_CLACK = auto()  # petanque: two balls hit each other
    JACK_HIT = auto()  # petanque: a ball and the jack hit each other
    BALL_OUT = auto()  # petanque: a ball or the jack left the field
    THROW_UNDONE = auto()  # petanque: the field went back to before a throw
    ROUND_VOID = auto()  # petanque: a round ended with no points
```

- `ABC` e `abstractmethod` servem para escrever as interfaces (blocos seguintes). `Enum` e `auto` servem para os nomes dos sons e das faíscas.
- **O `Surface` só para o verificador de tipos.** A interface das imagens devolve `Surface`, a classe de imagem do pygame (PyGame 101 p.5). Mas a IA pede o áudio a este módulo, e a regra do projeto é que as regras e a IA não importam o pygame. O `TYPE_CHECKING` é `False` quando o jogo corre e `True` só para o Pyright: o `import` dentro do `if` nunca corre. Funciona porque o Python 3.14 só lê uma anotação (`-> Surface | None`) quando alguém lha pede (PEP 649); antes, o `def` rebentava com `NameError`. Quem a pedir com o jogo a correr ainda leva esse erro: o `inspect.signature(NullImages.avatar)` dá `NameError: name 'Surface' is not defined`, porque o `Surface` nunca foi importado (verificado no Python 3.14). Pedida com `annotation_format=annotationlib.Format.FORWARDREF`, a anotação vem como nome, sem se avaliar. Nada no jogo nem nos testes pede anotações. Fora dos slides.
- **`Sound` é uma enumeração:** uma lista fechada de nomes ([bases: Enum, IntEnum e IntFlag](../../../bases.md#enum-intenum-e-intflag)). `Sound.GOAL` com uma gralha (`Sound.GOAL_`) dá erro logo, ao correr, e o editor sublinha-a antes disso. Uma string com uma gralha tocava silêncio sem aviso.
- O `auto()` dá a cada nome um valor qualquer, diferente dos outros. O valor não interessa a ninguém, só o nome, por isso não se escreve à mão.
- **Vinte e cinco sons:** o golo e o fim da partida, os dois eventos de jogo (ADR 0033), e os quatro da interface (#41 e #40). O `MENU_MOVE` é a escolha a mexer, num menu ou na lista das salas. O `MENU_CONFIRM` é uma opção escolhida ou um «sim» no lobby. O `MENU_BACK` é o Esc: recuar, sair de uma sala ou abrir a pausa. O `CODE_ACCEPTED` é um código secreto escrito no menu principal (ADR 0061; [`screens.md`](../screens.md)).
- **Os seis do hóquei (#42, ADR 0056):** o disco bate num taco (`PUCK_HIT_PADDLE`), numa parede ou num obstáculo (`PUCK_HIT_WALL`), apanha um power-up (`POWERUP_TAKEN`), e espera pelo serviço (`PUCK_SERVED`). Os dois da IA são as saídas da sua máquina de estados, na transição: vai buscar o disco (`AI_ATTACK`) ou um remate manda-a defender (`AI_ALARM`). É o Mealy da P5 pp.14–15 ([`ai.md`](../minigames/hockey/ai.md)). Os toques e o serviço toca-os o `HockeySounds` ([`sounds.md`](../minigames/hockey/sounds.md)).
- **Os seis da Pinta (#43, ADR 0057):** uma bola sai de um jogador (`PAINT_SHOT`), cai e pinta (`PAINT_SPLAT`), as gotas do salpico caem e pintam (`PAINT_DRIP`), aparece um pick-up no chão (`POWERUP_SHOWN`), o tipo de tiro apanhado acaba (`POWERUP_ENDED`) e a carga chega ao máximo (`CHARGE_FULL`). Apanhar um pick-up toca o `POWERUP_TAKEN` do hóquei: é o mesmo facto, e o mesmo som diz o mesmo nos dois minijogos. Toca-os o `PaintSounds` ([`sounds.md`](../minigames/paint/sounds.md)).
- **Os sete da petanca (#44, ADR 0058):** a bola sai do círculo (`BALL_THROWN`), cai (`BALL_LANDED`), bate noutra (`BALLS_CLACK`) ou no bolim (`JACK_HIT`), sai do campo (`BALL_OUT`), um lançamento desfaz-se (`THROW_UNDONE`) e uma ronda acaba sem pontos (`ROUND_VOID`). Três vêm dos outros minijogos, porque dizem o mesmo facto: bater numa pedra é a parede do hóquei (`PUCK_HIT_WALL`), a ronda nova é o serviço (`PUCK_SERVED`) e a carga cheia é a da Pinta (`CHARGE_FULL`). Toca-os o `PetanqueSounds` ([`sounds.md`](../minigames/petanque/sounds.md)).
- Três sons chegam para os menus todos, porque o jogador só faz três coisas num menu: mexe, escolhe e recua. Um som por ecrã cansava e não dizia mais nada. O quarto, o do código, não é uma dessas três: é um facto novo, que só acontece no menu principal.
- O `Sound` diz *que* som se quer, não *como* soa. Como soa cada nome está no `sounds.json`, e quem o faz é o provider ([`synth.md`](synth.md), [`mixer_audio.md`](mixer_audio.md)).

### `Audio`: a interface do serviço

**Problema:** quem toca um som não pode depender da classe que o faz. Se dependesse, trocar o som verdadeiro pelo silêncio dos testes obrigava a mudar todos os sítios que tocam sons.

```python
class Audio(ABC):
    """The audio service's interface (P4 p.36): the operations the game can ask for. Whoever plays
    a sound knows only this, never the class that makes it."""

    __slots__ = ()

    @abstractmethod
    def play(self, sound: Sound) -> None:
        """Start `sound` and return at once: the frame never waits for a sound."""
```

- **Uma interface é uma lista de operações sem o código delas.** Como a tomada da parede: o aparelho só conhece a forma da ficha, não sabe que central faz a eletricidade. Na P4 p.36: "a service class defines an abstract interface to a set of operations".
- Em Python, faz-se com uma classe abstrata: `Audio(ABC)` não se pode criar, e o `@abstractmethod` obriga cada filha a ter um `play` ([bases: Herança e classes abstratas](../../../bases.md#herança-e-classes-abstratas)). Uma filha que se esqueça do `play` dá erro quando se cria, e não quando tenta tocar a meio de uma partida.
- **Uma só operação, `play`.** Chega para tudo o que o jogo pede. O volume, o grupo da mistura e o tom de cada som são do provider e do `sounds.json`, não de quem toca: quem pede o som do golo não tem de saber a que volume ele soa (ADR 0055).
- **O `play` não espera.** O som começa e o frame continua, porque um frame tem 8 a 17 ms e um som dura mais. O mixer do pygame, que o `MixerAudio` usa, toca em paralelo.
- O `__slots__ = ()` diz que a classe não guarda nada por objeto ([bases: Classes e objetos](../../../bases.md#classes-e-objetos)). Tem de estar na base para as filhas com `__slots__` pouparem mesmo a memória.

### `NullAudio`: o serviço que não faz nada

**Problema:** quando não há som (nos testes, e num PC sem placa de som), alguém tem de responder ao pedido. Se o locator devolvesse `None`, todos os que tocam sons tinham de perguntar «há áudio?» antes de tocar, e um que se esquecesse rebentava o jogo.

```python
class NullAudio(Audio):
    """The null service: a provider that does nothing, for when there is no real one (the tests, and
    a PC with no mixer to give). Asking for the audio thus never gives None, and no caller checks
    for it. From the Service Locator chapter of the book P4 follows (Nystrom), not from the slides."""

    __slots__ = ()

    def play(self, sound: Sound) -> None:
        """Nothing to play."""
```

- **Um provider é uma classe que cumpre a interface** (P4 p.36: "a concrete service provider implements this interface"). O `NullAudio` cumpre-a sem fazer nada: recebe o som e não toca.
- **É o serviço nulo**, ou *Null Object*: em vez de «não há objeto» (`None`), dá-se um objeto que não faz nada. Como um botão de volume no zero: carrega-se nele como em qualquer outro, e simplesmente não se ouve. Quem toca sons escreve `services.get_audio().play(Sound.GOAL)` sem nenhum `if`.
- **Não vem dos slides.** A P4 p.37 só tem o locator com um serviço. O serviço nulo vem do livro que a P4 diz seguir (p.2): Nystrom, *Game Programming Patterns*, capítulo «Service Locator», secções «A null service» e «What happens if the service can't be located?» (https://gameprogrammingpatterns.com/service-locator.html).
- **O custo do nulo** (o mesmo capítulo): se ninguém der o provider verdadeiro, o jogo fica mudo sem aviso nenhum. Por isso, o `RunAudioTest` corre o `run` até à janela e prova que o locator já tem o `MixerAudio`, e que o nulo volta no fim; o `StartAudioTest` prova que o `start_audio` só dá o nulo quando não há mixer ([`test_app.md`](../../tests/test_app.md)).
- O corpo do `play` é só a docstring. Em Python, uma função precisa de pelo menos uma instrução, e a docstring conta como uma.

### `Spark`, `Images` e `NullImages`: o serviço das imagens

**Problema:** os menus, o HUD e o hóquei desenham imagens lidas de ficheiros, que só se podem carregar depois de a janela abrir. Os testes e as ferramentas de medição não abrem janela, e o desenho tem de correr na mesma (ADR 0060).

```python
class Spark(Enum):
    """The hits that show a spark, each with its own size (ADR 0060)."""

    PADDLE = auto()  # hockey: the puck hit a paddle, the player's own action
    WALL = auto()  # hockey: the puck hit a wall or an obstacle, smaller


class Images(ABC):
    """The images service's interface: the pictures the game draws from files (ADR 0060). Whoever
    draws one knows only this, never where it came from. A picture the provider lacks is None, or
    no frames, and whoever asked draws what it drew before the images existed."""

    __slots__ = ()

    @abstractmethod
    def menu_background(self) -> Surface | None:
        """What the menus outside a match go over, as big as the window."""

    @abstractmethod
    def avatar(self, seat: int) -> Surface | None:
        """The mark of the player in `seat`, with alpha per pixel: transparent around its shape."""

    @abstractmethod
    def spark_frames(self, spark: Spark) -> tuple[Surface, ...]:
        """The frames of `spark`'s animation, in the order they show."""


class NullImages(Images):
    """The null images service, as NullAudio is the audio's: no pictures, so the tests and the
    tools that open no window draw as before."""

    __slots__ = ()

    def menu_background(self) -> Surface | None:
        return None

    def avatar(self, seat: int) -> Surface | None:
        return None

    def spark_frames(self, spark: Spark) -> tuple[Surface, ...]:
        return ()
```

- **`Spark`** dá nome aos dois toques que mostram uma faísca, como o `Sound` dá nome aos sons. O do taco é a ação do jogador e tem a faísca maior, a 1,25 da folha (80 px); o da parede, a folha tal como está (64 px). Os tamanhos e o porquê estão no [`images.md`](images.md).
- **`Images` é a interface**, com três operações: o fundo dos menus, o avatar de um lugar e os frames de uma faísca. É a mesma forma do `Audio`: quem desenha só conhece estas três perguntas, nunca a classe que leu os ficheiros.
- **«Não há» também é uma resposta.** O fundo e o avatar podem ser `None`, e a faísca pode não ter frames (`()`). Quem pergunta desenha então o que desenhava antes das imagens: a cor lisa nos menus, nenhum avatar, nenhuma faísca. Diferente do áudio, onde o nulo engole o pedido: uma imagem que não existe não se pode «desenhar em silêncio», por isso quem desenha decide o que fica no lugar dela.
- **`NullImages` é o serviço nulo das imagens**, o Null Object do capítulo de Nystrom, como o `NullAudio`. É o que o locator dá por defeito, e por isso os mais de mil testes, que não abrem janela, desenham como antes da #49.
- Uma faísca é um tuplo de frames, por ordem: é a animação de uma sprite sheet já cortada ([`images.md`](images.md), `slice_sheet`).

### `ServiceLocator`: o balcão dos serviços

**Problema:** quem toca um som está longe de quem escolhe o provider: a IA, um menu, um handler de eventos. É preciso um sítio a que todos cheguem, que dê o provider certo sem dizer qual é.

```python
class ServiceLocator:
    """Service Locator (P4 pp.36-37): a global point of access to the services, which hides the
    class of each provider and how it was chosen. It is no Singleton (P4 pp.18-19): the class does
    not forbid a second locator, and what it hands out is an interface, whose provider can be
    swapped while the game runs. The game's locator is still global state, with the cost P9 p.5
    puts on Singletons (a hidden dependency, tests that must put it back), so it holds only the
    audio and the images, which the menus, the HUD and the renderers all draw from (ADR 0060). It
    starts with the null services, so code that provides nothing, as the tests, runs silent and
    draws with no pictures."""

    __slots__ = ("_audio", "_images")

    def __init__(self) -> None:
        self._audio: Audio = NullAudio()
        self._images: Images = NullImages()

    def provide_audio(self, audio: Audio | None) -> None:
        """Make `audio` the provider; None puts the null service back."""
        self._audio = NullAudio() if audio is None else audio

    def get_audio(self) -> Audio:
        """The provider of the audio, never None."""
        return self._audio

    def provide_images(self, images: Images | None) -> None:
        """Make `images` the provider; None puts the null service back."""
        self._images = NullImages() if images is None else images

    def get_images(self) -> Images:
        """The provider of the images, never None."""
        return self._images
```

- **Service Locator (P4 p.36):** "provide a global point of access to a service without coupling users to the concrete class that implements it". O locator encontra o provider e esconde duas coisas: a classe dele e a maneira como foi escolhido.
- **A forma é a do slide (P4 p.37):** lá, `ServiceLocator` tem `set_monsters` e `get_monsters`; aqui, `provide_audio` e `get_audio`. O `provide` é o nome do livro de Nystrom.
- **Começa com o nulo.** O `__init__` guarda logo um `NullAudio`. Por isso, o `get_audio` nunca devolve `None`, mesmo antes de alguém dar um provider. É por isto que os testes correm em silêncio: nenhum dá provider ao locator do jogo, a não ser os que o repõem à saída.
- **O `provide_audio` aceita `None`**, e `None` repõe o nulo. É o que os testes usam para arrumar (`addCleanup(services.provide_audio, None)`, [`test_app.md`](../../tests/test_app.md)). Vai servir também para desligar o som.
- O tipo do `_audio` é `Audio`, a interface, e não uma classe concreta. O locator não sabe que providers existem.
- **As imagens têm o mesmo par**, `provide_images` e `get_images`, e começam também com o nulo. Um par por serviço, e não um `provide(nome, serviço)` genérico: com dois serviços, o genérico perdia os tipos (o `get` devolvia «um serviço qualquer») e não poupava nada.
- **Não é um Singleton (P4 pp.18–19).** O Singleton junta duas coisas: só pode haver um objeto, e há um acesso global a ele. Aqui só há a segunda. A classe deixa criar quantos locators se quiser: os testes do locator criam o seu e nunca tocam no do jogo ([`test_services.md`](../../tests/test_services.md)). E o que o locator entrega é uma interface, cujo provider se troca com o jogo a correr. O Singleton do slide entrega sempre o mesmo objeto da mesma classe.
- **Mas o locator do jogo continua a ser estado global, com o custo que a P9 p.5 aponta ao Singleton.** A dependência fica escondida: um handler que toca sons não diz na assinatura que precisa do áudio. E os testes que dão um provider ao `services` têm de o repor à saída. O que o locator tira é a ligação à classe concreta, e dá um sítio para trocar o provider (`provide_audio`). O próprio Nystrom chama-lhe um primo mais flexível do Singleton e manda usá-lo pouco. Por isso, só lá estão o áudio e as imagens, que muitos pedem de muito longe: as imagens, os menus, o HUD e o renderer do hóquei, sem nenhum construtor mudar (ADR 0060). A sala de rede não está: abre e fecha com o seu ecrã, e a `app.py` entrega-a a quem precisa (ADR 0028).

### `services`: o locator do jogo

**Problema:** todos os que tocam sons têm de pedir ao mesmo locator, senão o provider dado no arranque não chegava a eles.

```python
services: ServiceLocator = ServiceLocator()  # the game's: whoever plays a sound asks this one
```

- É o «ponto de acesso global» da P4 p.36: um objeto criado uma vez, quando o módulo é importado. Quem precisa escreve `from party.core.services import services`. O Python só corre um módulo na primeira importação, por isso todos recebem o mesmo objeto ([bases: Módulos e imports](../../../bases.md#módulos-e-imports)).
- É a mesma forma da P4 p.37, onde o slide cria `services = ServiceLocator()` ao nível do módulo.
- **O `run` dá-lhe o provider verdadeiro**, o `MixerAudio`, antes do primeiro frame, e repõe o nulo ao fechar ([`app.md`](../app.md), `start_audio`). Pedem-lhe o áudio os handlers do golo e do fim, na `app.py` (`subscribe_sounds`), os ecrãs, nas teclas dos menus ([`screens.md`](../screens.md), `interface_sound`), os sons do hóquei ([`sounds.md`](../minigames/hockey/sounds.md)) e a IA do hóquei, nas transições ([`ai.md`](../minigames/hockey/ai.md)). Os sons não vêm de ficheiros: o `MixerAudio` fá-los no arranque, com o sintetizador do `synth.py` (ADR 0055).
- **As imagens chegam logo depois de a janela abrir**: o `run` dá ao locator o `LoadedImages` que o `load_images` devolve, porque o `convert` precisa do formato da janela, e repõe o nulo ao fechar ([`images.md`](images.md), [`app.md`](../app.md)). Pedem-lhas os menus, em cada frame ([`screens.md`](../screens.md), `draw_menu_background`), o HUD, uma vez, ao ser criado ([`hud.md`](hud.md)), e o renderer do hóquei, em cada toque ([`renderer.md`](../minigames/hockey/renderer.md)).

## Números

Pedir o áudio é ler um atributo, e o `NullAudio.play` não faz nada. Os pedidos são um por tecla de menu e dois por golo, no máximo, e não por frame. No hóquei, os sons pedem o áudio uma vez por frame e tocam cerca de 76 sons por minuto numa partida IA contra IA ([`multimedia.md`](../../../multimedia.md#números)). Não se mediu à parte, porque não há nada que medir. O custo de fazer os sons no arranque está em [`measure_sounds.md`](../../tools/measure_sounds.md).

## Matéria usada

| Tópico | Slides | No código |
|---|---|---|
| Service Locator: acesso global sem prender à classe concreta | P4 p.36 | `ServiceLocator`, `services` |
| Interface do serviço e provider concreto | P4 p.36 | `Audio` e `NullAudio`; `Images` e `NullImages` |
| O locator do slide, com `set_` e `get_` | P4 p.37 | `provide_audio` e `get_audio`, `provide_images` e `get_images`; `services = ServiceLocator()` ao nível do módulo |
| Imagens (`Surface`) | PyGame 101 p.5 | o que a interface `Images` devolve |
| Singleton: uma só instância e acesso global | P4 pp.18–19 | não se usa: a classe deixa criar outros locators, e entrega uma interface |
| Os Singletons escondem dependências e estragam os testes | P9 p.5 | os testes correm com o nulo, e os do locator fazem o seu |

Fora dos slides: o serviço nulo (*Null Object*) e o nome `provide`, do capítulo «Service Locator» de Nystrom; o `Enum` com `auto()` para os nomes dos sons e das faíscas; o `ABC` com `@abstractmethod` para as interfaces; o `TYPE_CHECKING` e as anotações lidas tarde (PEP 649). A P9 ainda não foi dada (está em `proximas_aulas/`): a página citada é a do deck que já existe.

## O que dizer na defesa

- "O áudio é um Service Locator, como na P4 p.36: quem toca um som pede-o ao `services` e só conhece a interface `Audio`, nunca a classe que faz o som. Quem escolhe o provider é o arranque do jogo."
- "Quando ninguém deu provider, o locator devolve o `NullAudio`, um serviço que não faz nada. Por isso nunca devolve `None`, ninguém tem de verificar, e os testes correm em silêncio sem fazer nada para isso."
- "Não é um Singleton: o Singleton obriga a haver um só objeto e prende quem o usa à classe concreta. O nosso locator entrega uma interface, o provider troca-se com o jogo a correr, e os testes criam os seus locators. Continua a ser global, por isso só lá estão o áudio e as imagens; a rede é entregue pela `app.py`."
- "As imagens são um segundo serviço com a mesma forma: a interface `Images`, o nulo `NullImages` e o `LoadedImages`, que o `run` dá depois de abrir a janela. Com o nulo, os testes desenham como antes das imagens, porque quem pede uma imagem que não há desenha o que desenhava."

## Perguntas que o docente pode fazer

1. **Qual é a diferença entre isto e um Singleton?** O Singleton (P4 pp.18–19) garante uma só instância da classe e dá-lhe acesso global; quem o usa fica preso àquela classe. O locator também dá acesso global, mas ao que está por trás de uma interface: trocar o `NullAudio` pelo som verdadeiro, ou por um que regista os sons, não mexe em quem toca. E a classe não proíbe um segundo locator.
2. **Mas o `services` também é uma variável global. Qual é o ganho?** É global, e a P9 p.5 avisa do custo: as dependências ficam escondidas. O ganho está no que entrega. Os testes não dependem da placa de som, porque o nulo vem por defeito. Um teste que precise de ouvir os sons dá um provider que os regista e repõe o nulo à saída. Por ser global, fica só com o áudio.
3. **Porque não entregar o áudio pelo construtor, como a sala?** Porque o som é pedido de muito longe: da transição da FSM da IA, dos menus e dos eventos. Entregá-lo pelo construtor obrigava a passá-lo por objetos que não o usam, só para chegar lá abaixo. A sala é diferente: só quatro ecrãs a usam, e a `app.py` monta-os todos no mesmo sítio (ADR 0028).
4. **Porque é que o `get_audio` nunca devolve `None`?** Por causa do serviço nulo. Se devolvesse `None`, cada sítio que toca sons tinha de perguntar antes, e um que se esquecesse rebentava o jogo num PC sem som. Com o nulo, o pedido é sempre igual e nunca rebenta.
5. **Onde está o som verdadeiro?** No `MixerAudio` ([`mixer_audio.md`](mixer_audio.md)), que o `run` dá ao locator no arranque. Os ecrãs e os handlers continuam a pedir só `play(sound)`: trocar o nulo pelo verdadeiro não mudou nenhum deles, que é o que o padrão promete.
6. **Porque é que o `Audio` é uma classe abstrata e não um `Protocol`, como o `Controller`?** No projeto, o `Protocol` fica para contratos que classes de fora também cumprem sem herdar (os sockets, as portas). Os providers de áudio são todos nossos, como os comandos (`Command`) e os minijogos (`Minigame`), que também são classes abstratas. Com a classe abstrata, um provider sem `play` dá erro quando se cria.
7. **E se dois sítios tocarem sons ao mesmo tempo?** O `play` só começa o som e volta. O mixer do pygame toca vários sons em paralelo, em canais: o `MixerAudio` pede 16 e guarda um para a interface ([`mixer_audio.md`](mixer_audio.md)).
8. **Isto não é usado em threads?** Não. Só o loop do jogo toca sons. As threads do lobby só metem mensagens numa fila ([`link.md`](../net/link.md)).
9. **Qual é o custo do serviço nulo?** Se o arranque se esquecer de dar o provider verdadeiro, o jogo fica mudo e nada avisa. Por isso, o `RunAudioTest` corre o `run` até à janela e confirma que o locator já tem o `MixerAudio`, e que no fim volta ao nulo ([`test_app.md`](../../tests/test_app.md)).
10. **Cada som novo obriga a mexer neste ficheiro?** Sim: o `Sound` vive aqui, e o M4 junta-lhe os nomes. É o O do SOLID (aberto a extensão, fechado a modificação) a ceder, de propósito: uma lista fechada de nomes apanha as gralhas, que um nome em texto livre deixava passar. Se a lista crescer muito, passa para um ficheiro seu.
11. **Porque é que as imagens também vão para o locator, se ele é estado global?** Porque as pedem o menu, o HUD e o renderer do hóquei, criados em sítios diferentes da `app.py`. Pelo construtor, cada um mudava de assinatura e os testes de todos também (ADR 0060). O custo é o mesmo do áudio, já aceite no ADR 0028: uma dependência escondida, e os testes que dão imagens repõem o nulo à saída.
12. **Porque é que este módulo não importa o pygame, se fala de `Surface`?** Porque a IA importa este módulo para tocar sons, e a IA não pode depender do pygame (regras do projeto). O `Surface` só existe para o verificador de tipos (`TYPE_CHECKING`), e o Python 3.14 só avalia as anotações quando alguém as pede (PEP 649).
