# `party/__main__.py`

O ponto de entrada. Por causa do nome `__main__.py`, o pacote corre com `python -m party`. Com `--smoke SECONDS`, é o smoke test do projeto: corre o jogo sem janela real e verifica que o loop manteve o ritmo.

## O código, bloco a bloco

### Constante

```python
SMOKE_MIN_TICK_RATIO: float = 0.9  # the smoke test fails below 90% of the ticks the time is worth
```

- Em 3 s, o loop devia correr 180 ticks. O smoke test aceita a partir de 90% (162), para não falhar num PC ocupado com outra coisa. Abaixo disso, o loop não está a manter o tempo, e isso é um erro.

### Os argumentos

```python
def main() -> int:
    parser = argparse.ArgumentParser(prog="python -m party", description="Party game (TPJ).")
    parser.add_argument(
        "--smoke", type=float, metavar="SECONDS",
        help="run without a real window for SECONDS, check the loop kept time, and exit",
    )
    smoke: float | None = parser.parse_args().smoke
    if smoke is None:
        run()
        return 0
    if not (math.isfinite(smoke) and smoke * TICK_RATE >= 1):
        parser.error(f"--smoke takes a finite number of seconds, one tick or more, got {smoke}")
```

- `argparse` é o módulo da biblioteca padrão para argumentos da linha de comandos. Dá o `--help` de graça e recusa um valor que não seja número.
- Sem `--smoke`, joga-se: abre a janela e corre até a fechar.
- O tempo tem de ser finito e valer pelo menos um tick. Com `--smoke 0.01`, o número de ticks esperado era 0 e o teste passava sempre; com `inf`, rebentava ao converter para inteiro; com NaN, nenhuma comparação dá verdadeiro. O `argparse` recusa os três com uma mensagem e o código de saída 2.

### O smoke test

```python
    os.environ.setdefault("SDL_VIDEODRIVER", "dummy")  # read by SDL when pygame starts, in run()
    os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
    started = time.perf_counter_ns()
    ticks = run(max_seconds=smoke)
    most = (time.perf_counter_ns() - started) // TICK_NS  # never more game time than real time
    expected = int(smoke * TICK_RATE)
    passed = expected * SMOKE_MIN_TICK_RATIO <= ticks <= most
    print(f"smoke test {'passed' if passed else 'FAILED'}: {ticks} ticks in {smoke:g} s "
          f"(expected ~{expected}, at most {most})")
    return 0 if passed else 1
```

- `SDL_VIDEODRIVER=dummy` diz ao SDL (a biblioteca por baixo do pygame) para fingir que há ecrã. A janela, os eventos e o desenho correm todos, mas nada aparece. O mesmo para o som. Assim o smoke test corre em qualquer PC, sem abrir janelas.
- O SDL lê estas variáveis quando o pygame arranca (`pygame.init()`, dentro do `run`), por isso basta defini-las antes. O `setdefault` não estraga um valor que alguém já tenha posto.
- O teste passa se o jogo correr sem rebentar e fizer os ticks que o tempo vale, nem de menos nem de mais. De menos (abaixo de 90%), o loop não está a manter o tempo. De mais, simulou tempo que não passou: um limite ignorado ou um frame contado duas vezes. O limite de cima é exato: mede-se o tempo real à volta do `run`, que inclui ainda o arranque do pygame, e o loop nunca pode correr mais ticks do que esse tempo vale. Apanha os erros que os testes unitários não veem: um import partido, o desenho a rebentar, o loop a não avançar.
- O código de saída (0 passou, 1 falhou) deixa usar o smoke test num script. O `print` é o resultado do comando, não debug.

### Arranque

```python
if __name__ == "__main__":
    sys.exit(main())
```

- `sys.exit` passa o código de saída ao sistema operativo.

## Como usar

```text
python -m party              # jogar
python -m party --smoke 3    # smoke test: "smoke test passed: 180 ticks in 3 s (expected ~180, at most 190)"
```

## Matéria usada

Nenhum tópico dos slides; é a porta de entrada. O smoke test é a verificação que o `CLAUDE.md` pede para a parte com pygame.

Fora dos slides: `argparse`, `python -m`, o driver `dummy` do SDL, os códigos de saída.

## Perguntas que o docente pode fazer

1. **O que é o smoke test e o que apanha?** Corre o jogo inteiro 3 s sem janela real e verifica que o loop fez os ticks que o tempo vale. Apanha o que os testes unitários não cobrem: o desenho, a janela, a montagem das peças.
2. **Como é que corre sem ecrã?** Com o driver `dummy` do SDL, que finge um ecrã.
3. **Porque 90% e não 100%?** Para não falhar quando o PC está ocupado com outra coisa. Abaixo de 90%, o loop não está a manter o tempo.
4. **E se o loop correr ticks a mais?** Também falha: o tempo real à volta do `run` dá o máximo de ticks possível, e um loop que simulasse tempo que não passou ficava acima dele.
