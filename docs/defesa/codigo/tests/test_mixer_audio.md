# `tests/test_mixer_audio.py`

**Em resumo:** estes testes verificam quem toca os sons a sério. Que recusa um mixer fechado ou de outro formato, que cada som tem o tamanho certo para a placa, que a interface toca no seu canal sem tirar canais ao jogo, e que um som repetido muda de tom à vez. Correm sem placa de som, com o driver falso do SDL.

Os testes de `party/core/mixer_audio.py` ([explicação](../party/core/mixer_audio.md)). Comando: `python -m unittest tests.test_mixer_audio`, na raiz e com o `.venv` ativo ([bases: Testes com unittest](../../bases.md#testes-com-unittest)). São 12: 2 do que se recusa (`MixerAudioRefusesTest`) e 10 do que toca (`MixerAudioTest`).

## O código, bloco a bloco

### Abrir um mixer sem placa de som

**Problema:** o `MixerAudio` precisa de um mixer aberto, e os testes não podem depender da placa do PC onde correm.

```python
STEREO: int = 2  # what a sound card gives on most PCs
CD_RATE: int = 44_100  # a rate a sound card may give instead of the one asked for
LASTING: float = 0.5  # seconds added to every sound: still playing when the test reads it, however slow the PC
SHAPES: dict[Sound, SoundShape] = {
    sound: replace(shape, sustain=shape.sustain + LASTING) for sound, shape in SOUND_SHAPES.items()
}
UNSIGNED_8_BIT: int = 8  # a format the synthesizer's samples do not fit
VOLUME_STEP: float = 1 / 128  # SDL_mixer keeps a volume as a whole number from 0 to 128: 0.6 comes back as 76/128


def _open_mixer(
    test: unittest.TestCase, size: int = MIXER_SIZE, channels: int = STEREO, rate: int = MIXER_RATE,
) -> None:
    """Open a mixer with no sound card behind it, closed again when the test ends."""
    pygame.mixer.quit()  # one left open would keep its own format
    test.enterContext(mock.patch.dict(os.environ, {"SDL_AUDIODRIVER": "dummy"}))
    pygame.mixer.init(rate, size, channels, MIXER_BUFFER)
    test.addCleanup(pygame.mixer.quit)
```

- **O driver `dummy`** do SDL abre o mixer sem placa: os sons «tocam», os canais ficam ocupados o tempo que o som dura, mas nada sai. É o que deixa testar canais e volumes em qualquer PC.
- **Os sons mais compridos (`SHAPES`):** o driver `dummy` toca em tempo real. Os sons do menu duram uns 100 ms, e num PC lento, ou com a máquina ocupada, um som podia acabar antes de o teste perguntar ao canal o que está a tocar. O teste falhava umas vezes sim, outras não (um teste *flaky*, instável). Com meio segundo a mais de sustentação, o som ainda toca quando o teste o lê. O `replace` faz uma cópia da receita com só esse campo mudado ([bases: dataclasses](../../bases.md#dataclasses)).
- **O `pygame.mixer.quit()` primeiro:** um `init` com o mixer já aberto não faz nada, e o mixer fica com o formato que tinha. Fechá-lo antes garante que o teste tem o formato que pediu, mesmo a meio de um teste que já abriu outro.
- O `mock.patch.dict` põe a variável de ambiente só durante o teste, e o `enterContext` tira-a no fim. O `addCleanup` fecha o mixer, mesmo que o teste falhe: o teste seguinte começa sem mixer, como os outros esperam.
- **Estéreo por defeito**, porque é o que a maioria das placas dá: assim, os testes passam pela cópia de cada amostra para os dois canais.
- **`CD_RATE`:** a placa pode abrir a outra taxa, e o teste da taxa usa a de um CD.

### O que se recusa: `MixerAudioRefusesTest`

**Problema:** provar que um PC sem som, ou com um formato que não serve, dá `pygame.error`, que é o que o arranque apanha para ficar em silêncio.

```python
    def test_a_closed_mixer_is_refused(self) -> None:
        pygame.mixer.quit()
        with self.assertRaisesRegex(pygame.error, "not open"):
            MixerAudio(SOUND_SHAPES)

    def test_a_mixer_of_another_sample_size_is_refused(self) -> None:
        _open_mixer(self, size=UNSIGNED_8_BIT, channels=1)
        with self.assertRaisesRegex(pygame.error, "8-bit"):
            MixerAudio(SOUND_SHAPES)
```

- O `assertRaisesRegex` confirma o tipo do erro e que a mensagem diz o porquê.

### O que toca: `MixerAudioTest`

**Problema:** ver o que o mixer está a tocar, sem o ouvir.

```python
    def setUp(self) -> None:
        _open_mixer(self)
        self.audio: MixerAudio = MixerAudio(SHAPES)
        self.ui: pygame.mixer.Channel = pygame.mixer.Channel(UI_CHANNEL)
```

- O `Channel(0).get_sound()` diz que som está a tocar no canal da interface, e o `get_raw()` dá as amostras dele. Com isso, os testes veem o tamanho, o volume e o tom do que tocou.
- O `MixerAudio` recebe as receitas compridas (`SHAPES`), para cada som ainda tocar quando o teste o lê.

**Problema:** numa placa estéreo cada amostra tem de ir para os dois lados, e numa placa que abre a outra taxa o som tem de ser feito a essa taxa, senão toca ao dobro da velocidade, uma oitava acima.

```python
    def test_every_sound_lasts_its_shapes_seconds_on_every_channel_of_the_card(self) -> None:
        self.audio.play(Sound.MENU_CONFIRM)
        playing = self.ui.get_sound()
        assert playing is not None
        samples = round(SHAPES[Sound.MENU_CONFIRM].seconds * MIXER_RATE)
        self.assertEqual(len(playing.get_raw()), samples * SAMPLE_BYTES * STEREO)

    def test_a_card_at_another_rate_gets_sounds_made_at_its_rate(self) -> None:
        _open_mixer(self, rate=CD_RATE)
        audio = MixerAudio(SHAPES)
        audio.play(Sound.MENU_CONFIRM)
        playing = pygame.mixer.Channel(UI_CHANNEL).get_sound()
        assert playing is not None
        samples = round(SHAPES[Sound.MENU_CONFIRM].seconds * CD_RATE)
        self.assertEqual(len(playing.get_raw()), samples * SAMPLE_BYTES * STEREO)  # same length in seconds
```

- **O tamanho:** as amostras da receita, 2 bytes cada, uma vez por canal da placa. Se a cópia para estéreo falhasse, o som tocava ao dobro da velocidade, uma oitava acima, e este teste apanhava-o. O `test_a_mono_card_gets_each_sample_once`, no fim da classe, faz o mesmo numa placa mono: cada amostra uma vez.
- **A taxa da placa:** pedimos 22 050, mas a placa pode abrir a 44 100. O `MixerAudio` faz os sons à taxa que o mixer tem de facto, e não à que pedimos. Com a taxa errada, o som tinha metade das amostras e tocava ao dobro da velocidade, uma oitava acima. Este teste veio da revisão: fixar a taxa pedida no `MixerAudio` passava a suite de então, e agora não passa.
- O `assert playing is not None` diz ao verificador de tipos que há som; se não houvesse, o teste falhava aí.

**Problema:** os sons do jogo não podem ocupar o canal do menu, senão, com muitos ao mesmo tempo, um clique do menu deixava de se ouvir.

```python
    def test_a_game_sound_never_takes_the_interfaces_channel(self) -> None:
        for _ in range(CHANNELS):  # more than the channels left to it: the last ones find none free
            self.audio.play(Sound.GOAL)
        self.assertFalse(self.ui.get_busy())
```

- **O canal guardado:** 16 golos seguidos enchem os 15 canais do jogo, e o último não encontra nenhum livre. Mesmo assim, o canal 0 fica livre. Sem o `set_reserved`, o 16.º golo ia para o canal 0.
- Outros dois testes: um som da interface toca no canal 0, e o seguinte corta o anterior (o canal toca o `MENU_BACK`, que dura o tempo dele).

**Problema:** um som repetido muitas vezes cansa, e por isso muda de tom à vez; é preciso garantir que a ordem se repete e que cada som tem a sua vez.

```python
    def test_a_repeated_sound_takes_each_pitch_in_turn_then_starts_over(self) -> None:
        first_round = self._variants(Sound.MENU_MOVE)
        self.assertEqual(len(set(first_round)), len(PITCHES))  # three different pitches
        self.assertEqual(self._variants(Sound.MENU_MOVE), first_round)  # the same three, in the same order

    def test_each_sound_keeps_its_own_turn(self) -> None:
        self.audio.play(Sound.MENU_MOVE)
        moved = self._variants(Sound.MENU_BACK)
        self.audio.play(Sound.MENU_MOVE)
        self.assertEqual(self._variants(Sound.MENU_BACK), moved)  # MENU_MOVE did not move MENU_BACK's turn
```

- **A vez:** o `_variants` toca o som três vezes e guarda as amostras de cada. As três são diferentes (três tons), e as três seguintes repetem-nas pela mesma ordem.
- **Uma vez por som:** tocar o `MENU_MOVE` no meio não muda a ordem do `MENU_BACK`. Com uma vez partilhada, a segunda volta começava noutro tom, e o teste falhava.

**Problema:** os sons do menu têm de tocar mais baixo do que os do jogo, e por isso cada som tem de sair com o volume do seu grupo.

```python
    def test_the_interface_plays_under_the_game(self) -> None:
        self.audio.play(Sound.MENU_MOVE)
        ui = self.ui.get_sound()
        assert ui is not None
        self.assertAlmostEqual(ui.get_volume(), GROUP_VOLUME[Group.UI], delta=VOLUME_STEP)
        self.audio.play(Sound.GOAL)
        game = pygame.mixer.Channel(UI_CHANNEL + 1).get_sound()  # the first channel the game may take
        assert game is not None
        self.assertAlmostEqual(game.get_volume(), GROUP_VOLUME[Group.GAME], delta=VOLUME_STEP)
        self.assertLess(GROUP_VOLUME[Group.UI], GROUP_VOLUME[Group.GAME])
```

- **Os volumes:** o som da interface toca a 0,6, e o golo, no primeiro canal livre do jogo, a 1,0. O `delta` aceita o passo do SDL_mixer, que guarda o volume como um inteiro de 0 a 128: o 0,6 volta como 76/128, 0,59375.
- Olhar também para o golo apanha um erro que só a interface não mostrava: o volume da interface aplicado a todos os sons.
- Falta um teste: o mixer fica com os 16 canais pedidos.

## Matéria usada

| Tópico | Slides | No código |
|---|---|---|
| Som no PyGame: `mixer.init`, `Sound`, `play` | PyGame 101 p.14 | `_open_mixer`, `MixerAudioTest` |
| Service Locator: o provider concreto | P4 pp.36–37 | o `MixerAudio` cumpre o `play` da interface `Audio` |

Fora dos slides: o driver `dummy` do SDL; os canais do mixer (`Channel`, `get_sound`, `get_busy`, `set_reserved`); o `mock.patch.dict` com o `enterContext`.

## Perguntas que o docente pode fazer

1. **Como testam som num PC sem colunas, ou num servidor?** Com o driver `dummy` do SDL: o mixer abre, os canais tocam e ocupam-se, mas nada sai. Os testes leem o que está a tocar em cada canal.
2. **Como sabem que o som não sai uma oitava acima?** Pelo tamanho das amostras. Numa placa estéreo, cada amostra tem de ir para os dois lados; se fosse só uma vez, o som tinha metade do tamanho e tocava ao dobro da velocidade. O teste compara o tamanho com a duração da receita.
3. **O que prova que o menu nunca tira um canal ao jogo?** O teste dos 16 golos: enchem os canais do jogo, e o canal da interface continua livre. E o contrário: dois sons da interface seguidos ficam no mesmo canal, o segundo a cortar o primeiro.
4. **E se a placa não aceitar as 22 050 amostras por segundo?** Abre à taxa dela, e o `MixerAudio` faz os sons a essa taxa: lê-a do mixer aberto. O teste abre um mixer a 44 100 e confirma que o som dura o mesmo em segundos.
5. **Porque é que os testes tocam sons mais compridos do que os do jogo?** Porque o driver falso toca em tempo real, e um som de 100 ms podia acabar antes de o teste o ler. Meio segundo a mais tira essa sorte do teste.
