# `tests/test_services.py`

**Em resumo:** estes testes verificam o balcão onde o jogo pede o som e as imagens. Sem ninguém lhe dar um serviço, o balcão dá um que não faz nada; quando lhe dão um, entrega esse; e cada balcão é independente dos outros. Os dois últimos testes confirmam que todos os testes do projeto correm sem som e sem imagens.

Os testes de `party/core/services.py` ([explicação](../party/core/services.md)). Comando: `python -m unittest tests.test_services`, na raiz e com o `.venv` ativo ([bases: Testes com unittest](../../bases.md#testes-com-unittest)). São 15: 5 do locator com o áudio (`ServiceLocatorTest`), 4 com as imagens (`ImagesLocatorTest`), 1 de cada serviço nulo, 1 de cada interface e 2 do locator do jogo. Não precisam da janela nem da placa de som.

## O código, bloco a bloco

### Importações e o provider que regista

**Problema:** para saber se o locator entrega o provider certo, é preciso um provider que diga o que lhe pediram.

```python
import pygame

from party.core.images import LoadedImages
from party.core.services import Audio, Images, NullAudio, NullImages, ServiceLocator, Sound, Spark, services
from tests.doubles import RecordingAudio


def _images() -> LoadedImages:
    """An images provider with plain surfaces: no window, so nothing converted."""
    avatars = pygame.Surface((1, 1)), pygame.Surface((1, 1))
    return LoadedImages(pygame.Surface((1, 1)), avatars, {spark: (pygame.Surface((1, 1)),) for spark in Spark})
```

- O `RecordingAudio` está em `tests/doubles.py` ([explicação](doubles.md#o-áudio-que-regista-recordingaudio)). É um provider de áudio que não toca nada e escreve numa lista cada som que lhe pedem. Está nos duplos porque também o usam os testes da `app.py`.
- O `_images` faz um provider de imagens verdadeiro, o `LoadedImages` do jogo ([`images.md`](../party/core/images.md)), com surfaces de 1×1 píxel feitas em memória. O `LoadedImages` recebe as imagens já lidas, por isso não precisa de ficheiros nem de janela. Aqui só importa que seja outro objeto que não o nulo.

### O locator: `ServiceLocatorTest`

**Problema:** provar as regras do locator (começa no nulo, entrega o que lhe deram, o último ganha, `None` repõe o nulo) sem tocar no locator do jogo, que os outros testes usam.

```python
class ServiceLocatorTest(unittest.TestCase):
    def setUp(self) -> None:
        self.locator: ServiceLocator = ServiceLocator()  # its own, so the game's is never touched

    def test_starts_with_the_null_service(self) -> None:
        self.assertIsInstance(self.locator.get_audio(), NullAudio)

    def test_hands_out_the_provider_it_was_given(self) -> None:
        audio = RecordingAudio()
        self.locator.provide_audio(audio)
        self.locator.get_audio().play(Sound.GOAL)
        self.assertIs(self.locator.get_audio(), audio)
        self.assertEqual(audio.played, [Sound.GOAL])

    def test_a_new_provider_replaces_the_last_one(self) -> None:
        first, second = RecordingAudio(), RecordingAudio()
        self.locator.provide_audio(first)
        self.locator.provide_audio(second)
        self.locator.get_audio().play(Sound.MATCH_OVER)
        self.assertEqual(first.played, [])
        self.assertEqual(second.played, [Sound.MATCH_OVER])

    def test_none_puts_the_null_service_back(self) -> None:
        self.locator.provide_audio(RecordingAudio())
        self.locator.provide_audio(None)
        self.assertIsInstance(self.locator.get_audio(), NullAudio)

    def test_two_locators_are_apart(self) -> None:
        audio = RecordingAudio()
        self.locator.provide_audio(audio)
        other = ServiceLocator()  # not a Singleton: a second one is a new object, with its own provider
        self.assertIsNot(other, self.locator)
        self.assertIs(self.locator.get_audio(), audio)  # making the second did not reset the first
        self.assertIsInstance(other.get_audio(), NullAudio)
```

- **Cada teste cria o seu locator** no `setUp`. Só se pode fazer isto porque a classe não é um Singleton: o Singleton do slide (P4 p.19) rebentava no segundo objeto. Assim, estes testes nunca mexem no `services` do jogo.
- **Começa no nulo:** o locator acabado de criar já tem um provider, o `NullAudio`. É o que faz os testes correrem sem som.
- **Entrega o que lhe deram:** o `assertIs` confirma que é o mesmo objeto, não uma cópia, e o som pedido chega-lhe.
- **O último ganha:** com dois providers dados, um a seguir ao outro, o som vai para o segundo. É o que deixa trocar o provider com o jogo a correr.
- **`None` repõe o nulo.** Sem esta regra, o `get_audio` devolvia `None`, e quem tocasse um som rebentava. Confirmou-se: com o `provide_audio` a guardar o `None` tal como vem, este teste falha.
- **Dois locators são independentes:** o segundo é outro objeto, começa no nulo, e criá-lo não mexeu no provider do primeiro. As três verificações são precisas. Um Singleton feito com `__new__`, que devolve sempre o mesmo objeto, passava numa versão que só olhasse para o provider do segundo: criar o segundo voltava a correr o `__init__`, que repunha o nulo no único objeto. Confirmou-se em memória: com esse Singleton, este teste falha, e os outros quatro passam.

### O locator com as imagens: `ImagesLocatorTest`

**Problema:** as imagens têm as mesmas regras do áudio (#49, ADR 0060), e cada serviço tem de ficar no seu lugar: tirar as imagens não pode tirar o som.

```python
class ImagesLocatorTest(unittest.TestCase):
    def setUp(self) -> None:
        self.locator: ServiceLocator = ServiceLocator()

    def test_starts_with_the_null_service(self) -> None:
        self.assertIsInstance(self.locator.get_images(), NullImages)

    def test_hands_out_the_provider_it_was_given(self) -> None:
        images = _images()
        self.locator.provide_images(images)
        self.assertIs(self.locator.get_images(), images)

    def test_none_puts_the_null_service_back(self) -> None:
        self.locator.provide_images(_images())
        self.locator.provide_images(None)
        self.assertIsInstance(self.locator.get_images(), NullImages)

    def test_the_images_and_the_audio_are_apart(self) -> None:
        audio = RecordingAudio()
        self.locator.provide_audio(audio)
        self.locator.provide_images(_images())
        self.locator.provide_images(None)
        self.assertIs(self.locator.get_audio(), audio)
```

- Os três primeiros são os do áudio, para as imagens: começa no `NullImages`, entrega o mesmo objeto que lhe deram (`assertIs`), e `None` repõe o nulo. É o `None` que o `run` dá ao fechar a janela.
- **As imagens e o áudio são independentes.** Com um áudio dado, dar e tirar as imagens deixa o áudio onde estava. Um locator que guardasse os dois no mesmo campo, ou que repusesse tudo com um `None`, falhava aqui.

### Os serviços nulos e as interfaces

**Problema:** provar que os nulos aceitam todos os pedidos sem erro, e que as interfaces não se podem usar sozinhas.

```python
class NullImagesTest(unittest.TestCase):
    def test_has_no_picture(self) -> None:
        null = NullImages()
        self.assertIsNone(null.menu_background())
        for seat in (0, 1):
            with self.subTest(seat=seat):
                self.assertIsNone(null.avatar(seat))
        for spark in Spark:
            with self.subTest(spark.name):
                self.assertEqual(null.spark_frames(spark), ())


class ImagesTest(unittest.TestCase):
    def test_is_an_interface_that_has_no_pictures_by_itself(self) -> None:
        with self.assertRaises(TypeError):
            Images()  # type: ignore[abstract]
```

- **O `NullImages` não tem imagens:** `None` para o fundo e para cada avatar, e nenhum frame (um tuplo vazio) para cada faísca. É o que diz a quem desenha «desenha como antes» ([`services.md`](../party/core/services.md)).
- O ciclo `for spark in Spark` apanha uma faísca nova sem mexer no teste.
- **Criar um `Images` dá `TypeError`**, como o `Audio`: tem os três métodos por fazer.

O áudio tem os mesmos dois testes:

**Problema:** o serviço nulo do som tem de aceitar todos os sons sem tocar nenhum, e a interface `Audio` sozinha não pode criar-se, porque lhe falta o `play`.

```python
class NullAudioTest(unittest.TestCase):
    def test_takes_every_sound_and_plays_none(self) -> None:
        null = NullAudio()
        for sound in Sound:
            with self.subTest(sound.name):
                self.assertIsNone(null.play(sound))


class AudioTest(unittest.TestCase):
    def test_is_an_interface_that_cannot_play_by_itself(self) -> None:
        with self.assertRaises(TypeError):
            Audio()  # type: ignore[abstract]
```

- `for sound in Sound` percorre todos os nomes da enumeração. Um som novo, no M4, entra no teste sem mexer nele. O `subTest` diz qual falhou, se algum falhar ([bases: Testes com unittest](../../bases.md#testes-com-unittest)).
- O `assertIsNone` só confirma que o `play` volta sem erro e sem devolver nada.
- **Criar um `Audio` dá `TypeError`**, porque é uma classe abstrata com o `play` por fazer ([bases: Herança e classes abstratas](../../bases.md#herança-e-classes-abstratas)). O comentário `# type: ignore[abstract]` cala o aviso do editor, que vê o mesmo erro antes de correr: aqui, o erro é o que se quer provar.

### O locator do jogo: `GameLocatorTest`

**Problema:** a issue #16 pede que os testes corram com o `NullAudio`. Basta um teste que dê um provider ao locator do jogo e se esqueça de o tirar para os testes seguintes correrem com outro.

```python
class GameLocatorTest(unittest.TestCase):
    def test_the_tests_run_with_the_null_service(self) -> None:
        # The tests that provide the game's locator put the null service back on their way out. This
        # catches one that forgot, if it runs before this file, as test_app does; one in a file that
        # runs later would go unseen: the locator is global state, the cost P9 p.5 warns of.
        self.assertIsInstance(services.get_audio(), NullAudio)

    def test_the_tests_run_with_the_null_images(self) -> None:
        self.assertIsInstance(services.get_images(), NullImages)  # the same check, for the images
```

- O `services` é o locator do jogo, o mesmo que os handlers dos sons e quem desenha usam.
- **Os testes que lhe dão um provider arrumam à saída:** os do `SubscribeSoundsTest` e o `RunImagesTest` chamam `addCleanup(services.provide_audio, None)` ou `addCleanup(services.provide_images, None)` ([`test_app.md`](test_app.md)), e os das imagens no HUD, no hóquei e nos menus fazem o mesmo. O `addCleanup` corre mesmo que o teste falhe.
- O `unittest discover` corre os ficheiros por ordem alfabética. O `test_app`, o `test_hockey_renderer`, o `test_hud` e o `test_screens` vêm antes do `test_services`. Um deles que deixasse um provider no locator era apanhado aqui. Confirmou-se para o áudio: com um provider deixado no `services`, o primeiro teste falha.
- **A rede de segurança só olha para trás.** Um teste num ficheiro que corra depois deste (o `test_state`, por exemplo) e deixe um provider no locator não é apanhado. É o custo do estado global de que a P9 p.5 fala, e o locator do jogo tem-no como um Singleton teria. Por isso, só os testes que precisam lhe tocam, e sempre com o `addCleanup`.

## Matéria usada

| Tópico | Slides | No código |
|---|---|---|
| Service Locator: o provider entregue, escondido atrás da interface | P4 pp.36–37 | `ServiceLocatorTest`, `ImagesLocatorTest` |
| Singleton: uma só instância | P4 pp.18–19 | `test_two_locators_are_apart`: o nosso deixa haver dois |
| Os Singletons tornam os testes difíceis | P9 p.5 | os testes do locator criam o seu; os que tocam no do jogo repõem o nulo, e o `GameLocatorTest` vê se o fizeram |

Fora dos slides: o serviço nulo (Nystrom, capítulo «Service Locator»); o `addCleanup` e a ordem alfabética do `discover`; o `# type: ignore` para um erro que o teste quer provocar.

## Perguntas que o docente pode fazer

1. **Como sabem que os testes correm sem som?** O locator começa no `NullAudio`, e nenhum teste lhe dá um provider sem o tirar à saída. O `test_the_tests_run_with_the_null_service` confirma-o depois dos testes da `app.py`, que são os únicos que mexem no locator do jogo.
2. **Porque é que os testes do locator criam um locator novo, em vez de usarem o `services`?** Para não mexerem no estado global, que é o problema dos Singletons de que a P9 p.5 fala. Com um locator seu, a ordem destes testes não importa. Os testes dos sons da `app.py` não podem fazer o mesmo, porque os handlers pedem ao `services`: esses repõem o nulo à saída.
3. **O que prova que isto não é um Singleton?** O `test_two_locators_are_apart`: o segundo locator é outro objeto, com o seu provider, e criá-lo não mexe no primeiro. Com o Singleton do slide, o segundo `ServiceLocator()` rebentava; com um feito com `__new__`, o teste falha.
4. **Porque testar o `NullAudio`, se não faz nada?** Porque tem de aceitar todos os sons. Um som novo no M4 entra no ciclo sem mexer no teste. O teste da interface prova que o `Audio` sozinho não se cria, porque tem o `play` por fazer; uma filha sem `play` falhava da mesma maneira, pela mesma regra do `ABC`.
5. **Porque é que as imagens estão no mesmo locator que o som, e não num locator delas?** Porque são o mesmo tipo de coisa: um serviço que muita gente pede (os menus, o HUD, o renderer do hóquei) e cujo provider muda com a janela. Um segundo locator era mais estado global, e não menos. O `test_the_images_and_the_audio_are_apart` prova que os dois campos não se misturam.
