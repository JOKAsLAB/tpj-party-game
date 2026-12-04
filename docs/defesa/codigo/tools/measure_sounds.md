# `tools/measure_sounds.py`

**Em resumo:** um script que mede quanto tempo o jogo leva a fazer os sons quando arranca, e quanta memória eles ocupam. As linhas dos sons nas Medições do README saem daqui: `python -m tools.measure_sounds`, na raiz do repositório.

## A ideia, sem código

Os sons fazem-se por contas no arranque ([`synth.md`](../party/core/synth.md)). Isso tem um custo: o jogo demora um pouco mais a abrir. A pergunta é se esse custo se nota. Mede-se primeiro só o sintetizador, e depois o `MixerAudio` inteiro, que junta a cópia para os canais da placa e a criação dos sons do pygame. O `MixerAudio` mede-se duas vezes: numa placa mono, a que o jogo pede, e numa estéreo, a que a maioria das placas dá. Cada medida repete-se cinco vezes, e conta a mais rápida, a menos perturbada pelo resto do PC.

## O código, bloco a bloco

### O método, na docstring

**Problema:** quem lê o número no README tem de saber como foi medido.

```python
"""Cost of making the game's sounds when it starts: the sounds line of the README's Measurements.

Method. The game's mixer format (MIXER_RATE, 16-bit) on SDL's dummy driver, with no sound card:
the samples are the same, and the time is the PC's, not the card's. It opens twice: mono, which
the game asks for, and stereo, which most cards give instead. Each time is taken REPEATS times,
the fastest repeat counting, with the median beside it: first the synthesizer alone (every sound
in every pitch, as samples in Python), which does not depend on the channels; then, for each
format, the whole MixerAudio, which adds the copy to the card's channels and the pygame sounds,
and the memory the sounds hold, counted from their samples.

Run from the repository root: python -m tools.measure_sounds
"""
```

- **O driver falso (`dummy`)** do SDL abre o mixer sem placa de som. As amostras são as mesmas; o tempo medido é o do processador, não o da placa. Assim, a medição corre igual em qualquer PC, também sem colunas.
- **Mono e estéreo:** o jogo pede mono, mas a placa pode abrir em estéreo, como a do PC onde medimos. Numa placa estéreo, o `MixerAudio` repete cada amostra nos dois lados: demora mais e a memória dobra. Por isso mede-se nos dois formatos.
- **O sintetizador só uma vez:** as amostras que ele faz são sempre mono, seja qual for a placa.

### As medidas

**Problema:** medir só o que interessa, e da mesma maneira que o jogo o faz.

```python
def _synth_ms(rate: int) -> list[float]:
    """Milliseconds to make every sound in every pitch, in each repeat."""
    results: list[float] = []
    for _ in range(REPEATS):
        started = time.perf_counter_ns()
        for shape in SOUND_SHAPES.values():
            for pitch in PITCHES:
                synthesize(shape, rate, pitch)
        results.append((time.perf_counter_ns() - started) / NS_PER_MS)
    return results


def _build_ms() -> list[float]:
    """Milliseconds to make the whole audio service, in each repeat."""
    results: list[float] = []
    for _ in range(REPEATS):
        started = time.perf_counter_ns()
        MixerAudio(SOUND_SHAPES)
        results.append((time.perf_counter_ns() - started) / NS_PER_MS)
    return results
```

- O `perf_counter_ns` é o relógio mais fino do Python, em nanossegundos ([bases: Tempo em nanossegundos](../../bases.md#tempo-em-nanossegundos)).
- O `_synth_ms` repete o ciclo do `MixerAudio.__init__` sem o pygame: todos os sons, nos três tons.
- O `_build_ms` faz o `MixerAudio` inteiro, como o `start_audio` da `app.py` o faz.

**Problema:** dizer quanta memória os sons ocupam, contando as amostras que o sintetizador faz.

```python
def _held_bytes(rate: int, channels: int) -> int:
    """Bytes of samples the sounds hold: as many as synthesize makes, once per channel of the card."""
    samples = sum(len(synthesize(shape, rate, pitch)) for shape in SOUND_SHAPES.values() for pitch in PITCHES)
    return samples * SAMPLE_BYTES * channels
```

- A memória conta-se, não se mede: cada amostra são 2 bytes por canal. É o que os sons do pygame guardam (os testes do `MixerAudio` confirmam o tamanho, [`test_mixer_audio.md`](../tests/test_mixer_audio.md)).

### Um mixer de cada vez, e o `main`

**Problema:** medir o `MixerAudio` em mono e em estéreo, com o mixer no formato do jogo e só os canais a mudar.

```python
def _measure_mixer(channels: int) -> None:
    """The whole MixerAudio and its memory, on a mixer opened with `channels`, as a card may give it."""
    pygame.mixer.init(MIXER_RATE, MIXER_SIZE, channels, MIXER_BUFFER)
    try:
        mixer = pygame.mixer.get_init()
        assert mixer is not None  # the init above opened it, or raised
        rate, _, given = mixer
        print(f"mixer: {rate} Hz, {given} channel(s)")
        print(_line("  whole MixerAudio", _build_ms()))
        print(f"  memory held by the sounds: {_held_bytes(rate, given) / BYTES_PER_KIB:.0f} KiB")
    finally:
        pygame.mixer.quit()


def main() -> None:
    os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
    ...
    print(_line(f"synthesizer alone, at {MIXER_RATE} Hz", _synth_ms(MIXER_RATE)))
    for channels in (MONO, STEREO):
        _measure_mixer(channels)
```

- O `_measure_mixer` abre o mixer com as constantes do jogo (`MIXER_RATE`, `MIXER_SIZE`, `MIXER_BUFFER`), e só os canais mudam. Imprime o que o mixer abriu de facto (`given`), e a memória conta-se com esses canais.
- O `finally` fecha o mixer mesmo que uma medida rebente, e o mixer seguinte abre do zero, com o seu formato.
- O `setdefault` só põe o driver falso se ninguém tiver escolhido outro: quem quiser medir com a placa verdadeira corre com `SDL_AUDIODRIVER` definido ([bases: Linha de comandos e variáveis de ambiente](../../bases.md#linha-de-comandos-e-variáveis-de-ambiente)).
- O `main` imprime antes quantos sons há e quantos segundos somam, e mede o sintetizador uma vez; depois, um mixer mono e um estéreo.

## Números

No portátil do Joaquim, com Python 3.14.7 e pygame-ce 2.5.8, a 2026-12-02, três corridas seguidas:

| Medida | Mono | Estéreo |
|---|---|---|
| Sons feitos | 5 sons × 3 tons = 15, 4,08 s de som, a 22 050 Hz | o mesmo |
| Só o sintetizador, a mais rápida de 5 | 19,9 a 20,1 ms | o mesmo (não depende da placa) |
| `MixerAudio` inteiro, a mais rápida de 5 | 20,6 a 21,0 ms | 29,4 a 30,3 ms |
| Memória das amostras | 176 KiB | 352 KiB |

- Em mono, quase todo o tempo é o sintetizador: o `MixerAudio` inteiro fica a menos de 1 ms dele.
- Em estéreo, a cópia de cada amostra para os dois lados, feita em Python, junta uns 9 ms. A placa do PC onde medimos abre em estéreo, por isso o número que conta neste PC é o de 30 ms.
- 20 a 30 ms no arranque são um ou dois frames, uma vez, antes de a janela mostrar o menu. Não se otimiza.
- Cresce com os sons: cerca de 5 ms por segundo de som em mono e 7 em estéreo (os três tons incluídos). Os sons dos minijogos (#42 a #44) voltam a medir-se aqui.

Com os 6 sons do hóquei (#42), no mesmo portátil, a 2026-12-02, quatro corridas, algumas com o PC carregado por outros processos:

| Medida | Mono | Estéreo |
|---|---|---|
| Sons feitos | 11 sons × 3 tons = 33, 6,85 s de som, a 22 050 Hz | o mesmo |
| Só o sintetizador, a mais rápida de 5 | 37,1 a 40,7 ms | o mesmo (não depende da placa) |
| `MixerAudio` inteiro, a mais rápida de 5 | 36,9 a 41,3 ms | 53,0 a 62,9 ms |
| Memória das amostras | 295 KiB | 590 KiB |

- Os 2,77 s de som a mais custaram cerca de 17 ms em mono e 23 a 33 ms em estéreo: perto dos 5 e 7 ms por segundo de som previstos acima.
- 37 a 63 ms são dois a quatro frames, uma vez, antes do menu. Continua a não se otimizar; se a Pinta e a petanca (#43, #44) passarem os 100 ms, a primeira coisa a ver é a cópia para estéreo.

Com os 6 sons da Pinta (#43), no mesmo portátil, a 2026-12-02: uma corrida desta ferramenta e, à parte, o `MixerAudio` feito lado a lado com os 11 sons da `main` e com os 17 do ramo, no mesmo processo, a mais rápida de 5 de cada:

| Medida | Mono | Estéreo |
|---|---|---|
| Sons feitos | 17 sons × 3 tons = 51, 9,39 s de som, a 22 050 Hz | o mesmo |
| Só o sintetizador, a mais rápida de 5 | 53,5 ms | o mesmo (não depende da placa) |
| `MixerAudio` inteiro, esta ferramenta | 54,1 ms | 74,9 ms |
| `MixerAudio`, lado a lado: 11 sons → 17 | 37,8 → 53,5 ms | 52,7 → 74,0 ms |
| Memória das amostras | 404 KiB | 809 KiB |

- Os 2,54 s de som a mais custaram 16 ms em mono e 21 ms em estéreo: 6 e 8 ms por segundo de som, perto do previsto.
- 54 a 75 ms são três a cinco frames, uma vez, antes do menu. Continua abaixo dos 100 ms: não se otimiza. A petanca (#44) mede-se outra vez aqui.

Com os 7 sons da petanca (#44), no mesmo portátil, a 2026-12-03, uma corrida desta ferramenta:

| Medida | Mono | Estéreo |
|---|---|---|
| Sons feitos | 24 sons × 3 tons = 72, 12,62 s de som, a 22 050 Hz | o mesmo |
| Só o sintetizador, a mais rápida de 5 | 71,2 ms | o mesmo (não depende da placa) |
| `MixerAudio` inteiro, a mais rápida de 5 (mediana) | 74,3 ms (74,5) | 105,3 ms (105,8) |
| Memória das amostras | 544 KiB | 1087 KiB |

- Os 3,23 s de som a mais custaram 20 ms em mono e 30 ms em estéreo: 6 e 9 ms por segundo de som, perto do previsto.
- **Em estéreo, passou os 100 ms.** São seis frames, uma vez, antes do menu, e ninguém os vê: a janela ainda não mostrou nada. Por isso não se otimizou nesta issue. Se for preciso, a cópia para estéreo é o sítio: são ~31 ms dos 105 (105,3 − 74,3), feitos em Python amostra a amostra. Fica na dívida da #44.

Com o som do código aceite (#40), 25 sons, a 2026-12-03, noutro PC, mais lento: a `main` antes (24 sons) e o ramo depois, cada um numa corrida desta ferramenta, no mesmo PC. Os tempos deste PC não se comparam com os de cima; a memória e o som, sim, porque não dependem do PC.

| Medida | 24 sons | 25 sons |
|---|---|---|
| Sons feitos | 72, 12,62 s de som | 75, 13,69 s de som |
| Só o sintetizador, a mais rápida de 5 | 155,2 ms | 171,1 ms |
| `MixerAudio` inteiro, mono (mediana) | 164,6 ms (185,3) | 171,9 ms (182,3) |
| `MixerAudio` inteiro, estéreo (mediana) | 221,8 ms (259,0) | 256,0 ms (281,5) |
| Memória das amostras, mono e estéreo | 544 e 1087 KiB | 589 e 1179 KiB |

- O som novo tem 1,07 s nos três tons e 45 KiB em mono. No portátil de cima, a 6 a 9 ms por segundo de som, seriam uns 7 ms em mono e 10 ms em estéreo a mais: cerca de 81 e 115 ms.
- Neste PC, as corridas variam mais do que o som novo custa (as medianas em mono até descem). Continua a ser uma vez, antes do menu.

## Matéria usada

| Tópico | Slides | No código |
|---|---|---|
| Som no PyGame | PyGame 101 p.14 | o mixer aberto como o jogo o abre |
| Representação de som: amostras, taxa, canais | ficha da UC | `_held_bytes` |

Fora dos slides: o driver `dummy` do SDL, `time.perf_counter_ns`, a mediana.

## O que dizer na defesa

Fazer os sons no arranque custa 74 ms numa placa mono e 105 ms numa estéreo, com os 24 sons da petanca, medidos com a mais rápida de cinco repetições (com os 5 sons da #41, eram 21 e 30 ms). O 25.º, o do código do menu (#40), junta 1,07 s de som e 45 KiB, uns 7 a 10 ms nesse portátil. Quase tudo é o sintetizador em Python; o resto é a cópia para os dois lados, ~31 ms em estéreo. É uma vez, antes de a janela mostrar alguma coisa, por isso não se otimizou. As amostras ocupam 544 KiB em mono e o dobro em estéreo.

## Perguntas que o docente pode fazer

1. **74 a 105 ms não é muito para Python?** É um ciclo em Python puro por amostra, cerca de 278 000 amostras (12,62 s de som a 22 050 Hz), e em estéreo outro para as copiar. Com numpy seria mais rápido, mas era uma dependência para poupar umas dezenas de milissegundos uma vez. Só se otimiza o que a medição diz que pesa.
2. **Porque medir com o driver falso?** Para a medição correr igual em qualquer PC. O que se mede (as contas e a cópia) não depende da placa.
3. **Como sabem que a memória está certa?** Conta-se das amostras, 2 bytes por amostra e por canal, e os testes do `MixerAudio` confirmam que cada som do pygame tem esse tamanho, em mono e em estéreo.
