# `tests/test_synth.py`

**Em resumo:** estes testes verificam o sintetizador dos sons. Que o ficheiro das receitas tem um som para cada nome e recusa os erros. E que as amostras feitas têm a duração, o tom, o volume e a forma que a receita pede. Correm sem placa de som, porque o sintetizador é só contas.

Os testes de `party/core/synth.py` ([explicação](../party/core/synth.md)). Comando: `python -m unittest tests.test_synth`, na raiz e com o `.venv` ativo ([bases: Testes com unittest](../../bases.md#testes-com-unittest)). São 18: 7 da leitura do JSON (`LoadShapesTest`) e 11 das amostras (`SynthesizeTest`).

## O código, bloco a bloco

### As constantes e as ajudas

**Problema:** para provar o tom de um som, é preciso contar os vaivéns; e para provar que um erro no JSON é apanhado, é preciso um JSON bom com um só campo estragado.

```python
RATE: int = 8_000  # samples per second: low, so a cycle is a whole number of samples and the tests run fast
GAME_RATE: int = 22_050  # the game's, where most cycles end between two samples
SQUARE_BEEP: SoundShape = SoundShape(Wave.SQUARE, 500, 500, 0.0, 0.1, 0.0, 1.0, Group.UI)  # 16 samples a cycle
GOOD_FIELDS: dict[str, Any] = {
    "wave": "square", "start_hz": 500, "end_hz": 500, "attack": 0.01, "sustain": 0.02, "decay": 0.03,
    "volume": 0.5, "group": "ui",
}


def _file(**changed: Any) -> str:
    """A sounds file with every sound shaped as GOOD_FIELDS, except for `changed` in the first one."""
    shapes = {sound.name: dict(GOOD_FIELDS) for sound in Sound}
    shapes[next(iter(Sound)).name].update(changed)
    return json.dumps(shapes)


def _crossings(samples: array[int]) -> int:
    """How many times the wave goes from below zero to zero or above: once per cycle."""
    return sum(1 for before, after in zip(samples, samples[1:]) if before < 0 <= after)
```

- **`RATE` de 8 000:** a 500 Hz, um vaivém são 16 amostras certas, e 1/16 escreve-se em binário sem erro. As contas da fase dão números exatos, e os testes podem pedir igualdade.
- **`GAME_RATE`, a taxa do jogo:** a 22 050, quase nenhum tom dá um vaivém de amostras certas (880 Hz dá 25,06). É onde um erro na fase se nota, por isso um teste usa-a de propósito.
- **`array[int]`:** diz que o `array` guarda inteiros, as amostras ([bases: Variáveis e type hints](../../bases.md#variáveis-e-type-hints)).
- **`SQUARE_BEEP`:** uma onda quadrada de 500 Hz, 0,1 s, sem ataque nem decaimento: o caso mais simples, para contar vaivéns e medir o pico.
- **`_file`:** um JSON com todos os sons do `Sound` e o primeiro estragado no que se pedir (`_file(volume=0)`). Cada teste de erro muda uma coisa só, e o resto do ficheiro está certo.
- **`_crossings`:** conta as vezes que a onda passa de negativa a zero ou positiva. Cada vaivém passa uma vez, por isso dá o número de vaivéns, e daí o tom.

### A leitura do JSON: `LoadShapesTest`

**Problema:** provar que o ficheiro do jogo está completo e que cada tipo de erro dá `ValueError` ao carregar.

```python
    def test_the_games_file_shapes_every_sound(self) -> None:
        self.assertEqual(set(SOUND_SHAPES), set(Sound))
```

- O `sounds.json` do jogo tem receita para todos os nomes do `Sound`, e só para eles. Um nome novo no `Sound` sem receita faz este teste falhar (e o import, antes dele).

**Problema:** um ficheiro de receitas com um valor impossível, como uma onda que não existe, um tom de zero, um volume de zero ou acima de 1, ou um número infinito, tem de dar erro ao carregar, e não um som estragado a meio do jogo.

```python
    def test_bad_values_are_refused(self) -> None:
        for changed in (
            {"wave": "triangle"}, {"group": "music"}, {"start_hz": 0}, {"end_hz": -1}, {"attack": -0.1},
            {"attack": 0, "sustain": 0, "decay": 0}, {"volume": 0}, {"volume": 1.5},
            {"start_hz": math.inf}, {"sustain": math.inf}, {"volume": math.nan},  # JSON's Infinity and NaN
        ):
            with self.subTest(changed=changed), self.assertRaises(ValueError):
                load_shapes(_file(**changed))
```

- Cada caso é um erro diferente: uma onda que não existe, um grupo que não existe, um tom de 0, um tempo negativo, um som sem duração, volumes fora de (0, 1].
- **Os números infinitos e o NaN** (*not a number*, «não é um número», o resultado de contas como 0/0): o `json` do Python lê `Infinity` e `NaN` num ficheiro, apesar de o JSON padrão não os ter. Um tom infinito passava o «maior do que zero», e o NaN passa todas as comparações como falso ([bases: Números especiais](../../bases.md#números-especiais-nan-infinito-e-float32)). Por isso o `load_shapes` pede números finitos (`math.isfinite`), e estes três casos provam-no.
- O `subTest` diz qual dos casos falhou, se algum falhar, e continua para os outros.

**Problema:** um JSON válido que não seja uma tabela de sons tem de dar um erro que diga o que está mal, e não um erro obscuro de dentro da leitura.

```python
    def test_a_file_that_is_not_a_table_of_sounds_is_refused(self) -> None:
        with self.assertRaises(ValueError):
            load_shapes("[]")
```

- Um JSON válido que é uma lista, e não uma tabela de sons por nome, dá `ValueError`, como os outros erros do ficheiro. Sem esta verificação, saía um `AttributeError` de dentro da leitura, que não diz o que está mal.
- Os outros testes da classe: um ficheiro bom dá os números que tem; um nome que o `Sound` não tem, um som sem receita e um campo em falta dão `ValueError` com o nome na mensagem.
- O teste dos infinitos e o do ficheiro que não é tabela vieram da revisão: falharam com o código de então e só depois se corrigiu o `load_shapes`.

### As amostras: `SynthesizeTest`

**Problema:** provar, só com contas, que o som tem a duração, o tom, o volume e o envelope da receita, sem ninguém o ouvir.

```python
    def test_it_lasts_the_shapes_seconds_at_any_pitch(self) -> None:
        shape = SOUND_SHAPES[Sound.MENU_CONFIRM]
        for pitch in (1.0, 0.5, 2.0):
            self.assertEqual(len(synthesize(shape, RATE, pitch)), round(shape.seconds * RATE))
```

- A duração não muda com o tom. Os três tons de um som têm o mesmo comprimento, e o ritmo do jogo não depende do tom que calhou.

**Problema:** o volume tem de bater certo: o pico da onda é o que a receita manda, e nenhum som do jogo pode passar da sua parte do pico nem ser silêncio.

```python
    def test_a_square_wave_at_full_volume_peaks_at_peak_and_no_higher(self) -> None:
        samples = synthesize(SQUARE_BEEP, RATE)
        self.assertEqual(max(samples), round(PEAK * SAMPLE_MAX))
        self.assertEqual(min(samples), -round(PEAK * SAMPLE_MAX))

    def test_no_sound_of_the_game_goes_over_its_share_of_the_peak(self) -> None:
        for sound, shape in SOUND_SHAPES.items():
            with self.subTest(sound=sound):
                loudest = max(abs(sample) for sample in synthesize(shape, RATE))
                self.assertLessEqual(loudest, round(PEAK * shape.volume * SAMPLE_MAX))
                self.assertGreater(loudest, 0)
```

- **O pico:** a quadrada a volume 1 chega exatamente a metade da escala (`PEAK`), para cima e para baixo. Dois sons juntos chegam ao topo da escala, no máximo um passo acima.
- **Cada som do jogo** fica abaixo do seu pico (o `PEAK` vezes o volume da receita) e não é silêncio.

**Problema:** o tom de um som mede-se contando vaivéns, e uma fase mal calculada desafinava o som, sobretudo quando um vaivém não acaba numa amostra certa.

```python
    def test_the_frequency_gives_the_cycles(self) -> None:
        self.assertEqual(_crossings(synthesize(SQUARE_BEEP, RATE)), 50)  # 500 Hz for 0.1 s
        self.assertEqual(_crossings(synthesize(SQUARE_BEEP, RATE, pitch=0.5)), 25)

    def test_a_rising_slide_has_more_cycles_at_the_end(self) -> None:
        rising = SoundShape(Wave.SAW, 200, 800, 0.0, 0.2, 0.0, 1.0, Group.GAME)
        samples = synthesize(rising, RATE)
        half = len(samples) // 2
        self.assertGreater(_crossings(samples[half:]), _crossings(samples[:half]))

    def test_a_slide_makes_as_many_cycles_as_its_mean_pitch_does(self) -> None:
        rising = SoundShape(Wave.SAW, 200, 800, 0.0, 0.2, 0.0, 1.0, Group.GAME)
        self.assertAlmostEqual(_crossings(synthesize(rising, RATE)), 100, delta=2)  # 500 Hz on average for 0.2 s

    def test_a_cycle_of_a_fraction_of_samples_keeps_its_pitch(self) -> None:
        beep = SoundShape(Wave.SQUARE, 880, 880, 0.0, 0.1, 0.0, 1.0, Group.UI)
        self.assertAlmostEqual(_crossings(synthesize(beep, GAME_RATE)), 88, delta=1)  # 25.06 samples a cycle
```

- **O tom:** 500 Hz durante 0,1 s são 50 vaivéns. Com o `pitch` a 0,5, metade: 25. Prova a fase e o `pitch` de uma vez.
- **O deslize:** um som que sobe de 200 para 800 Hz tem mais vaivéns na segunda metade do que na primeira.
- **O deslize no total:** o tom sobe em linha reta, por isso a média é 500 Hz, e 0,2 s a 500 Hz são 100 vaivéns. O teste anterior só via que sobe; este vê quanto. O `delta=2` aceita um vaivém a mais ou a menos nas pontas.
- **Um vaivém que não acaba numa amostra certa:** 880 Hz à taxa do jogo, 0,1 s, são 88 vaivéns. Se a fase voltasse a 0 em cada vaivém, em vez de guardar a sobra, cada vaivém ficava com 26 amostras, e o tom descia para uns 848 Hz. Os dois últimos testes vieram da revisão: tirar a sobra da fase (`phase = 0.0`) passava a suite de então, e agora não passa.

**Problema:** um som que começa e acaba no volume máximo dá um estalo, e por isso o envelope tem de começar em silêncio e acabar quase em silêncio.

```python
    def test_the_envelope_starts_and_ends_near_silence(self) -> None:
        shape = SoundShape(Wave.SQUARE, 500, 500, 0.01, 0.02, 0.05, 1.0, Group.UI)
        samples = synthesize(shape, RATE)
        loudest = round(PEAK * SAMPLE_MAX)
        self.assertEqual(samples[0], 0)
        self.assertLess(abs(samples[-1]), loudest / 100)  # the decay's last step, about 1/400 of the loudest
        self.assertEqual(max(abs(sample) for sample in samples), loudest)
```

- **O envelope:** a primeira amostra é silêncio (o ataque começa em 0), a última está quase em silêncio (o decaimento acaba perto de 0), e no meio chega ao máximo. Sem o envelope, o som começava e acabava no máximo, com um estalo.
- Os outros testes: o volume multiplica o pico; cada uma das quatro ondas faz amostras diferentes; o ruído sai igual em duas corridas (semente fixa) e tem muitos valores, não dois.

## Matéria usada

| Tópico | Slides | No código |
|---|---|---|
| Type Object: os tipos lidos de dados e validados ao carregar | P4 pp.30–31 | `LoadShapesTest` |
| Representação de som: amostras, taxa, pico | ficha da UC | `SynthesizeTest` |

Fora dos slides: o `subTest`, a contagem de passagens por zero para medir o tom, a semente fixa do ruído, o `Infinity` e o `NaN` que o `json` do Python aceita.

## Perguntas que o docente pode fazer

1. **Como testam um som sem o ouvir?** Medindo o que se ouviria: a duração (o número de amostras), o tom (os vaivéns contados), o volume (o pico) e o envelope (o início e o fim). Como soa, de gosto, é a ouvido, no jogo.
2. **Porque 8 000 amostras por segundo, e não as 22 050 do jogo?** Porque a 8 000 um vaivém de 500 Hz são 16 amostras certas, e as contas dão números exatos. Mas um teste usa as 22 050 de propósito: lá os vaivéns acabam entre duas amostras, e é aí que um erro na fase muda o tom.
3. **O que garante que um erro no `sounds.json` não chega ao jogo?** O `load_shapes` corre ao importar o módulo, e estes testes provam que cada tipo de erro dá `ValueError`. Um ficheiro estragado rebenta a suite inteira, antes de chegar a uma partida.
