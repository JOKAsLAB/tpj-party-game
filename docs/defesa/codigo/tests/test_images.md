# `tests/test_images.py`

**Em resumo:** estes testes verificam a parte do jogo que lê as imagens. Confirmam que a folha da faísca se corta em frames sem copiar os píxeis, que a animação mostra cada frame o tempo certo e dura o mesmo num ecrã lento e num rápido, e que as imagens carregadas têm o tamanho e a transparência certos.

Os testes de `party/core/images.py` ([explicação](../party/core/images.md)). Comando: `python -m unittest tests.test_images`, na raiz e com o `.venv` ativo ([bases: Testes com unittest](../../bases.md#testes-com-unittest)). São 12: 2 do corte da folha, 5 do frame de cada momento e 5 do carregamento. Os do carregamento abrem uma janela de mentira, com o driver `dummy` do SDL, porque o `convert` precisa dela.

## O código, bloco a bloco

### Importações

**Problema:** os testes precisam das constantes e das funções do jogo, e usá-las em vez de números escritos à mão faz os testes acompanhar o jogo.

```python
from party.app import WINDOW_SIZE
from party.core.images import (
    SPARK_FRAME_COUNT,
    SPARK_FRAME_SECONDS,
    SPARK_FRAME_SIZE,
    SPARK_SCALES,
    frame_at,
    load_images,
    slice_sheet,
)
from party.core.services import Spark

FRAME: float = SPARK_FRAME_SECONDS
```

- Os testes leem as constantes do jogo, e não números escritos à mão: se a faísca passar a ter 8 frames, os testes acompanham.
- `FRAME` é só um nome curto para os 25 ms de um frame.

### `SliceSheetTest`: cortar a folha

**Problema:** provar que o corte dá os frames pela ordem certa, do tamanho certo, e que não copia os píxeis.

```python
class SliceSheetTest(unittest.TestCase):
    def test_cuts_the_frames_left_to_right(self) -> None:
        sheet = pygame.Surface((30, 8))
        for index, shade in enumerate((10, 20, 30)):
            sheet.fill((shade, 0, 0), (index * 10, 0, 10, 8))
        frames = slice_sheet(sheet, 10)
        self.assertEqual([frame.get_size() for frame in frames], [(10, 8)] * 3)
        self.assertEqual([frame.get_at((5, 4))[0] for frame in frames], [10, 20, 30])

    def test_copies_no_pixels(self) -> None:
        sheet = pygame.Surface((20, 4))
        first, _ = slice_sheet(sheet, 10)
        self.assertIs(first.get_parent(), sheet)
        sheet.fill((200, 0, 0))  # painting the sheet paints the frame: they share the pixels
        self.assertEqual(first.get_at((0, 0))[0], 200)
```

- **Pela ordem:** uma folha pequena, 30×8, com três faixas de vermelho diferente (10, 20, 30). Cortada em frames de 10 px, dá três frames de 10×8, e o píxel do meio de cada um tem o vermelho da sua faixa. Um corte trocado ou ao contrário dava outra lista.
- **Sem copiar:** o `get_parent` de um frame é a folha, e pintar a folha depois do corte muda o frame. Uma cópia guardava a cor de antes. É a prova de que o `subsurface` é uma janela sobre os píxeis da folha.
- Estas surfaces fazem-se sem janela: só desenhar não precisa dela.

### `FrameAtTest`: que frame em cada momento

**Problema:** provar que cada frame aparece no seu tempo, que a animação acaba, e que dura o mesmo a 60 e a 240 Hz.

```python
class FrameAtTest(unittest.TestCase):
    def test_starts_on_the_first_frame(self) -> None:
        self.assertEqual(frame_at(0.0, FRAME, SPARK_FRAME_COUNT), 0)

    def test_each_frame_shows_its_time(self) -> None:
        for index in range(SPARK_FRAME_COUNT):
            with self.subTest(index=index):
                self.assertEqual(frame_at((index + 0.5) * FRAME, FRAME, SPARK_FRAME_COUNT), index)

    def test_is_over_after_the_last_frame(self) -> None:
        self.assertIsNone(frame_at((SPARK_FRAME_COUNT + 0.5) * FRAME, FRAME, SPARK_FRAME_COUNT))

    def test_has_not_started_before_its_start(self) -> None:
        self.assertIsNone(frame_at(-0.5 * FRAME, FRAME, SPARK_FRAME_COUNT))
```

- No instante 0, o primeiro frame. A meio do tempo de cada frame (`index + 0.5`), esse frame. Mede-se a meio, e não na fronteira, para o teste não depender de como um número decimal arredonda.
- Meio frame depois do último, e meio frame antes do início, não há frame: `None`.

**Problema:** a faísca tem de durar o mesmo tempo num ecrã de 60 Hz e num de 240 Hz; se a animação contasse desenhos em vez de tempo, acabava depressa de mais no ecrã rápido.

```python
    def test_lasts_the_same_on_any_screen(self) -> None:
        for hertz in (60, 240):
            with self.subTest(hertz=hertz):
                times = [draw / hertz for draw in range(hertz)]
                shown = [frame_at(t, FRAME, SPARK_FRAME_COUNT) for t in times]
                last = max(t for t, frame in zip(times, shown) if frame is not None)
                self.assertEqual({frame for frame in shown if frame is not None}, set(range(SPARK_FRAME_COUNT)))
                self.assertLess(last, SPARK_FRAME_COUNT * FRAME)
```

- **O teste do problema que a função resolve.** Simula um segundo de desenhos num ecrã de 60 Hz e noutro de 240 Hz: os instantes de cada desenho são 0, 1/60, 2/60… ou 0, 1/240, 2/240…
- Para cada desenho, pergunta que frame mostrar.
- Confirma duas coisas nos dois ecrãs: aparecem os 6 frames, e o último desenho com faísca vem antes dos 150 ms. O ecrã de 240 Hz mostra cada frame mais vezes, mas a faísca dura o mesmo.
- A 60 Hz, um desenho a cada 16,7 ms, e os frames de 25 ms aparecem todos: nenhum fica entre dois desenhos. Com frames mais curtos do que um refresh, este teste falhava a 60 Hz.

### `LoadImagesTest`: carregar

**Problema:** provar que o `load_images` precisa da janela e que cada imagem sai com o tamanho e a transparência certos.

```python
class LoadImagesTest(unittest.TestCase):
    def setUp(self) -> None:
        self.enterContext(mock.patch.dict(os.environ, {"SDL_VIDEODRIVER": "dummy"}))
        pygame.display.init()
        self.addCleanup(pygame.display.quit)

    def test_needs_the_window_first(self) -> None:
        with self.assertRaises(pygame.error):
            load_images()

    def test_the_background_is_opaque_and_fills_the_window(self) -> None:
        pygame.display.set_mode(WINDOW_SIZE)
        background = load_images().menu_background()
        assert background is not None
        self.assertEqual(background.get_size(), WINDOW_SIZE)
        self.assertFalse(background.get_flags() & pygame.SRCALPHA)  # convert: no alpha to blend
```

- O `setUp` liga o vídeo do pygame com o driver `dummy`: há «janela», mas nada aparece no ecrã. O `mock.patch.dict` muda a variável de ambiente só durante o teste, e o `enterContext` desfá-la no fim ([bases: Linha de comandos e variáveis de ambiente](../../bases.md#linha-de-comandos-e-variáveis-de-ambiente)). O `addCleanup` desliga o vídeo no fim, mesmo que o teste falhe.
- **Sem janela, erro:** o vídeo está ligado, mas ninguém chamou o `set_mode`. O `convert` não tem formato para onde converter, e o pygame dá `pygame.error`. É o teste que diz porque é que o `run` carrega as imagens depois de abrir a janela.
- **O fundo:** tem o tamanho da janela e não tem alfa por píxel (a flag `SRCALPHA` está desligada). É o que o `convert` dá.
- O `assert background is not None` diz ao verificador de tipos que daqui para baixo o fundo existe: o método promete `Surface | None`.

**Problema:** as imagens carregadas têm de ter o tamanho certo e guardar a transparência, ou o jogo desenhava quadrados opacos à volta dos avatares e das faíscas.

```python
    def test_the_avatars_keep_their_alpha(self) -> None:
        pygame.display.set_mode(WINDOW_SIZE)
        images = load_images()
        for seat in (0, 1):
            with self.subTest(seat=seat):
                avatar = images.avatar(seat)
                assert avatar is not None
                self.assertTrue(avatar.get_flags() & pygame.SRCALPHA)  # convert_alpha: alpha per pixel
                self.assertEqual(avatar.get_at((0, 0)).a, 0)

    def test_each_spark_has_every_frame_at_its_size(self) -> None:
        pygame.display.set_mode(WINDOW_SIZE)
        images = load_images()
        for spark, scale in SPARK_SCALES.items():
            with self.subTest(spark.name):
                frames = images.spark_frames(spark)
                side = round(SPARK_FRAME_SIZE * scale)
                self.assertEqual([frame.get_size() for frame in frames], [(side, side)] * SPARK_FRAME_COUNT)

    def test_the_spark_frames_keep_their_alpha(self) -> None:
        pygame.display.set_mode(WINDOW_SIZE)
        images = load_images()
        for spark in SPARK_SCALES:
            with self.subTest(spark.name):
                for frame in images.spark_frames(spark):
                    self.assertTrue(frame.get_flags() & pygame.SRCALPHA)  # convert_alpha: the ice shows around it
                    self.assertEqual(frame.get_at((0, 0)).a, 0)

    def test_the_wall_frames_at_the_sheets_size_share_one_sheet(self) -> None:
        pygame.display.set_mode(WINDOW_SIZE)
        frames = load_images().spark_frames(Spark.WALL)
        self.assertEqual(len({id(frame.get_parent()) for frame in frames}), 1)
```

- **Os avatares guardam o alfa:** a flag `SRCALPHA` está ligada, e o canto de cada um é transparente (alfa 0). Com `convert` em vez de `convert_alpha`, o canto ficava opaco, e o teste falhava.
- **Cada faísca tem os 6 frames, ao seu tamanho:** 80×80 a do taco, 64×64 a da parede. O tamanho esperado calcula-se do `SPARK_SCALES`, por isso o teste segue uma escala nova sem se mexer.
- **Os frames da faísca também guardam o alfa**, os das duas faíscas, também os ampliados. É o que deixa ver o gelo à volta dos riscos. Com a folha carregada com `convert`, o canto de cada frame ficava opaco, um quadrado à volta da faísca, e o teste falhava. O `smoothscale` de uma surface com alfa dá outra com alfa, e o teste confirma-o na do taco.
- **Os frames da faísca da parede são da mesma folha:** junta num conjunto a identidade do pai de cada frame (`get_parent`), e o conjunto tem um só elemento. A da parede é a folha à escala 1, sem cópia. A do taco é ampliada, e por isso são surfaces novas: esse teste não se lhe aplica.

## Matéria usada

| Tópico | Slides | No código |
|---|---|---|
| Surface | PyGame 101 p.5 | as folhas e os frames do `SliceSheetTest` |
| `convert` depois da janela | PyGame 101 p.7 | `test_needs_the_window_first`, `test_the_background_is_opaque_and_fills_the_window` |
| Transparência, alfa por píxel | ficha da UC | `test_the_avatars_keep_their_alpha`, `test_the_spark_frames_keep_their_alpha` |
| Animação por tempo | ficha da UC | `FrameAtTest` |

Fora dos slides: o `subsurface` e o `get_parent`, o driver `dummy`, o `mock.patch.dict`.

## Perguntas que o docente pode fazer

1. **Como provam que a animação dura o mesmo em qualquer ecrã?** O `test_lasts_the_same_on_any_screen` simula um segundo de desenhos a 60 e a 240 Hz. Nos dois, aparecem os 6 frames e a faísca acaba antes dos 150 ms. Isso prova a função `frame_at`. Que o desenho do hóquei lhe dá o tempo do jogo, e não os frames desenhados, prova-o o `SparkTest` do [`test_hockey_renderer.md`](test_hockey_renderer.md): as imagens seguem os ticks e o `alpha`, e 100 frames no mesmo tick, como na pausa, não a fazem andar.
2. **Como provam que cortar a folha não copia os píxeis?** Pintam a folha depois do corte, e o frame muda de cor. Uma cópia ficava com a cor de antes.
3. **Porque abrem uma janela nos testes do carregamento?** Porque o `convert` precisa do formato da janela. Com o driver `dummy`, a janela existe para o pygame mas não aparece, e os testes correm em qualquer PC.
4. **O que falhava se trocassem `convert_alpha` por `convert` nos avatares?** O `test_the_avatars_keep_their_alpha`: o canto, que é transparente, ficava opaco, e a flag `SRCALPHA` desligada.
