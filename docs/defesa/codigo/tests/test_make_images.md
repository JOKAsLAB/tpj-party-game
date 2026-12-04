# `tests/test_make_images.py`

**Em resumo:** estes testes verificam o script que desenha as imagens do jogo. O mais importante confirma que as imagens guardadas no repositório são exatamente o que o script desenha hoje, píxel a píxel. Os outros confirmam o que cada imagem tem de ter: os avatares, formas diferentes e transparentes à volta, nas cores dos jogadores; a faísca, um clarão branco que depois se apaga, sem tocar nas bordas dos frames.

Os testes de `tools/make_images.py` ([explicação](../tools/make_images.md)). Comando: `python -m unittest tests.test_make_images`, na raiz e com o `.venv` ativo ([bases: Testes com unittest](../../bases.md#testes-com-unittest)). São 12: 3 dos ficheiros, 5 dos avatares e 4 da folha da faísca. Não abrem janela: desenhar em memória não precisa dela. Cada classe desenha as imagens uma vez, porque o fundo, desenhado a 3200×2400 antes de reduzir, demora.

## O código, bloco a bloco

### Importações e constantes

**Problema:** os testes precisam das imagens do jogo, das cores dos jogadores e de medidas do script, e sem estas constantes cada teste tinha de as calcular ou copiar à mão.

```python
from party.app import WINDOW_SIZE
from party.core.images import (
    AVATAR_FILES,
    IMAGES_DIR,
    MENU_BACKGROUND_FILE,
    SPARK_FRAME_COUNT,
    SPARK_FRAME_SIZE,
    SPARK_SHEET_FILE,
    slice_sheet,
)
from party.minigames.hockey.renderer import PLAYER_COLOURS
from party.minigames.paint.renderer import PLAYER_COLOURS as PAINT_COLOURS
from party.minigames.petanque.renderer import PLAYER_COLOURS as PETANQUE_COLOURS
from tools.make_images import (
    AVATAR_MARK,
    AVATAR_MARK_SCALE,
    AVATAR_OUTLINE_WIDTH,
    AVATAR_RADIUS,
    AVATAR_SIZE,
    draw_pictures,
    make_images,
)

# Pixels right of an avatar's middle, halfway between the inner mark's edge and the outline: in
# the player's colour, in the circle and in the diamond.
IN_THE_COLOUR: int = round((AVATAR_RADIUS * AVATAR_MARK_SCALE + AVATAR_RADIUS - AVATAR_OUTLINE_WIDTH) / 2)

OPAQUE: int = 127  # a mask's alpha threshold: the pixels at least half covered
SHAPE_DIFFERENCE: float = 0.1  # of the bigger shape's pixels, at least, covered by one avatar only
```

- As cores dos jogadores vêm dos três renderers: o teste confirma que são as mesmas.
- **`IN_THE_COLOUR`**: onde, à direita do centro do avatar, se lê a cor do jogador. A marca branca vai do centro até 20 × 0,35 = 7 px; a cor do jogador vai daí até ao contorno, a 20 − 3 = 17 px. O ponto fica a meio dos dois: (7 + 17) / 2 = 12 px. Sai das constantes do script, por isso acompanha uma forma nova ou um contorno mais grosso. Serve ao círculo e ao losango: o losango tem os lados mais perto do centro, mas é desenhado √2 vezes maior para pesar o mesmo ([`make_images.md`](../tools/make_images.md)), e na horizontal, para a direita, chega até à ponta.
- **`OPAQUE`**: uma máscara do pygame é uma grelha de sim e não, um por píxel. Com este limiar, um píxel conta como coberto se o seu alfa passar de 127, mais de meio tapado. Assim as bordas suaves não baralham as contas.
- **`SHAPE_DIFFERENCE`**: pelo menos 10% dos píxeis da forma maior têm de ser só de um dos avatares, para as formas se distinguirem.

### `MakeImagesTest`: os ficheiros

**Problema:** os PNG estão no git. Se alguém mudar o desenho e se esquecer de correr o script, o jogo mostra as imagens velhas, e ninguém dá por isso.

```python
class MakeImagesTest(unittest.TestCase):
    pictures: ClassVar[dict[str, pygame.Surface]]

    @classmethod
    def setUpClass(cls) -> None:
        cls.pictures = draw_pictures()  # drawn once: the background takes a while

    def test_the_saved_files_are_what_the_script_draws(self) -> None:
        for name, drawn in self.pictures.items():
            with self.subTest(name):
                saved = pygame.image.load(IMAGES_DIR / name)
                self.assertEqual(saved.get_size(), drawn.get_size())
                same = pygame.image.tobytes(saved, "RGBA") == pygame.image.tobytes(drawn, "RGBA")
                self.assertTrue(same, f"{name} is not what the script draws: python -m tools.make_images")

    def test_saves_every_picture_where_it_is_told(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            paths = make_images(Path(folder) / "images")
            self.assertEqual(sorted(path.name for path in paths), sorted(self.pictures))
            self.assertTrue(all(path.is_file() for path in paths))

    def test_the_background_fills_the_window(self) -> None:
        self.assertEqual(self.pictures[MENU_BACKGROUND_FILE].get_size(), WINDOW_SIZE)
```

- O `setUpClass` corre uma vez para a classe toda, e não antes de cada teste. O `ClassVar` diz que `pictures` é da classe ([bases: Da classe e não do objeto](../../bases.md#da-classe-e-não-do-objeto-classvar-classmethod-property-self)).
- **Os ficheiros são o que o script desenha.** Para cada imagem, lê o PNG do repositório e compara-o com a imagem que o script desenha agora: o tamanho e todos os bytes, em RGBA (as quatro componentes de cada píxel). Se um falhar, a mensagem diz o comando que refaz os ficheiros.
- Este teste conta com o script ser determinista: a semente fixa e a versão `GENERIC` do `smoothscale` ([`make_images.md`](../tools/make_images.md)). Passa no PC 1; no PC 2 ainda não correu. A `GENERIC` é uma precaução: no PC 1, as duas versões deram os mesmos bytes.
- **Grava onde lhe dizem:** numa pasta temporária, que o `with` apaga no fim, grava um ficheiro por imagem, com os nomes certos. O `make_images` cria a pasta `images` que ainda não existe.
- **O fundo tem o tamanho da janela**, porque os menus o colam sem escalar.

### `AvatarsTest`: os avatares

**Problema:** os avatares têm de se ler sobre qualquer chão, na cor do jogador, e distinguir-se sem a cor.

```python
    def test_are_transparent_around_the_shape_and_opaque_in_it(self) -> None:
        middle = AVATAR_SIZE // 2 - 1  # the shape sits a pixel up and left, to make room for the shadow
        for seat, avatar in enumerate(self.avatars):
            with self.subTest(seat=seat):
                self.assertEqual(avatar.get_size(), (AVATAR_SIZE, AVATAR_SIZE))
                self.assertEqual(avatar.get_at((0, 0)).a, 0)
                self.assertEqual(avatar.get_at((middle, middle)), (*AVATAR_MARK, 255))

    def test_wear_the_players_colours(self) -> None:
        middle = AVATAR_SIZE // 2 - 1
        for seat, avatar in enumerate(self.avatars):
            with self.subTest(seat=seat):
                self.assertEqual(avatar.get_at((middle + IN_THE_COLOUR, middle)), (*PLAYER_COLOURS[seat], 255))

    def test_the_colours_are_the_same_in_the_three_minigames(self) -> None:
        self.assertEqual(PAINT_COLOURS, PLAYER_COLOURS)
        self.assertEqual(PETANQUE_COLOURS, PLAYER_COLOURS)
```

- **Transparentes à volta, opacos no meio:** o canto tem alfa 0; o centro da forma tem a marca branca, opaca. O centro fica 1 px acima e à esquerda do meio da imagem, para a sombra caber.
- **Na cor do jogador:** `IN_THE_COLOUR` (12 px) à direita do centro, já fora da marca branca e ainda dentro do contorno, está a cor do jogador, opaca.
- **A mesma cor nos três minijogos:** o avatar usa as cores do hóquei e aparece no HUD dos três. Se a Pinta ou a petanca mudassem a cor de um jogador, o avatar mentia.

**Problema:** duas cores diferentes não chegam para distinguir dois avatares a quem não vê cores, e um avatar só com pixéis opacos ou só transparentes teria bordas duras e sem sombra.

```python
    def test_differ_in_shape_and_not_only_in_colour(self) -> None:
        first, second = (pygame.mask.from_surface(avatar, OPAQUE) for avatar in self.avatars)
        only_one = first.count() + second.count() - 2 * first.overlap_area(second, (0, 0))
        self.assertGreater(only_one, SHAPE_DIFFERENCE * max(first.count(), second.count()))

    def test_have_pixels_half_see_through(self) -> None:
        for seat, avatar in enumerate(self.avatars):
            with self.subTest(seat=seat):
                alphas = {avatar.get_at((x, y)).a for x in range(AVATAR_SIZE) for y in range(AVATAR_SIZE)}
                self.assertTrue(any(0 < alpha < 255 for alpha in alphas))
```

- **Formas diferentes, e não só cores:** faz uma máscara de cada avatar e conta os píxeis cobertos por um só dos dois. É a soma dos dois menos duas vezes os que se sobrepõem (`overlap_area`): o que sobra é a diferença entre as formas. Dois círculos de cores diferentes davam quase zero, e o teste falhava. O losango contém o círculo inteiro, e por isso a diferença são os cantos do losango.
- **Píxeis meio transparentes:** junta os alfas de todos os píxeis e confirma que há algum entre 0 e 255. São as bordas suaves e a sombra. Sem alfa por píxel, só havia 0 e 255.

### `SparkSheetTest`: a folha da faísca

**Problema:** a folha tem de ter 6 frames certos, começar com um clarão, apagar-se, e nenhum frame pode sangrar para o do lado.

```python
    def test_has_one_square_frame_per_step(self) -> None:
        self.assertEqual([frame.get_size() for frame in self.frames], [(SPARK_FRAME_SIZE,) * 2] * SPARK_FRAME_COUNT)

    def test_starts_with_a_white_flash(self) -> None:
        middle = SPARK_FRAME_SIZE // 2
        self.assertEqual(self.frames[0].get_at((middle, middle)), (255, 255, 255, 255))

    def test_fades_after_the_flash(self) -> None:
        covered = [pygame.mask.from_surface(frame, OPAQUE).count() for frame in self.frames[1:]]
        self.assertGreater(covered[0], covered[-1])

    def test_no_frame_reaches_its_edge(self) -> None:
        last = SPARK_FRAME_SIZE - 1
        edge = [(i, 0) for i in range(SPARK_FRAME_SIZE)] + [(i, last) for i in range(SPARK_FRAME_SIZE)]
        edge += [(0, i) for i in range(SPARK_FRAME_SIZE)] + [(last, i) for i in range(SPARK_FRAME_SIZE)]
        for index, frame in enumerate(self.frames):
            with self.subTest(frame=index):
                self.assertEqual(max(frame.get_at(point).a for point in edge), 0)
```

- A folha desenhada corta-se com o `slice_sheet` do jogo, como o `load_images` faz.
- **6 frames quadrados** de 64 px.
- **O clarão:** o centro do primeiro frame é branco e opaco.
- **Apaga-se:** depois do clarão, o primeiro frame cobre mais píxeis do que o último. A faísca encolhe e fica transparente.
- **Nenhum frame toca na borda:** junta os píxeis das quatro bordas de cada frame e confirma que todos têm alfa 0. Uma forma que tocasse a borda misturava-se, na redução do script, com o frame do lado, e no jogo via-se um risco de outro frame.

## Matéria usada

| Tópico | Slides | No código |
|---|---|---|
| Transparência, alfa por píxel | ficha da UC | `test_are_transparent_around_the_shape_and_opaque_in_it`, `test_have_pixels_half_see_through` |
| Sprite sheet e animação por frames | ficha da UC | `SparkSheetTest` |

Fora dos slides: as máscaras do pygame (`mask.from_surface`, `overlap_area`), o `tobytes`, o `setUpClass` e o `TemporaryDirectory`. A regra de a cor nunca ser o único sinal vem das WCAG (critério 1.4.1), e não dos slides.

## Perguntas que o docente pode fazer

1. **Para que serve comparar os PNG com o que o script desenha?** Para os ficheiros do repositório nunca ficarem atrasados em relação ao script. Quem muda o desenho e não corre o script vê o teste falhar, com o comando na mensagem.
2. **Esse teste não falha noutro PC, se o pygame arredondar diferente?** Podia falhar, se o script usasse a versão do `smoothscale` que depende do processador e ela arredondasse de outra maneira. Usa a `GENERIC`, em C simples, e a semente fixa, para dar os mesmos bytes em qualquer PC. Só está verificado no PC 1, onde as duas versões até deram os mesmos bytes; a `GENERIC` é uma precaução, e o PC 2 confirma-a quando correr a suite.
3. **Como provam que os avatares se distinguem sem a cor?** Contam, com máscaras, os píxeis que só um dos dois cobre. Dois círculos de cores diferentes davam quase nenhum, e o teste falhava.
4. **Porque é que nenhum frame pode tocar na borda?** Porque a folha se desenha 4 vezes maior e se reduz de uma vez. A média dos píxeis da borda de um frame apanhava os do frame do lado.
