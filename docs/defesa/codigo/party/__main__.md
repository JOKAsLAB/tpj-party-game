# `party/__main__.py`

**Em resumo:** é a porta de entrada do jogo. Sem nada, abre o jogo no menu. Com `--smoke`, faz o smoke test: para cada minijogo, entra numa partida pelo menu, joga uns segundos sem janela real e verifica que o jogo manteve o ritmo.

Por causa do nome `__main__.py`, o pacote corre com `python -m party` ([bases: Linha de comandos](../../bases.md#linha-de-comandos-e-variáveis-de-ambiente)).

## O código, bloco a bloco

### Constantes

**Problema:** o smoke test precisa de saber quanto atraso tolera e, para cada minijogo, que teclas levam o jogo do menu até uma partida dele.

```python
SMOKE_MIN_TICK_RATIO: float = 0.9  # the smoke test fails below 90% of the ticks the time is worth
SMOKE_RUNS: dict[str, tuple[int, ...]] = {  # each minigame, and the keys that go into its match from the menu
    "hockey": (pygame.K_RETURN,) * 3,  # Jogar, Hóquei, Contra a IA
    "paint": (pygame.K_RETURN, pygame.K_DOWN, pygame.K_RETURN, pygame.K_RETURN),  # Jogar, Pinta a arena, Contra a IA
    # Jogar, Petanca, Contra a IA: fácil
    "petanque": (pygame.K_RETURN, pygame.K_DOWN, pygame.K_DOWN, pygame.K_RETURN, pygame.K_RETURN),
}
```

- Em 5 s, o loop devia correr 300 ticks. O smoke test aceita a partir de 90% (270), para não falhar num PC ocupado com outra coisa. Abaixo disso, o loop não está a manter o tempo, e isso é um erro.
- O `SMOKE_RUNS` diz, para cada minijogo, as teclas que o levam do menu à partida. Cada menu começa na primeira opção ([`menus.md`](screens/menus.md)). O hóquei são três Enter: «Jogar» no menu principal, «Hóquei» na escolha do minijogo e «Contra a IA» na escolha do modo. A Pinta é a segunda opção da escolha do minijogo, por isso leva uma seta para baixo antes do segundo Enter; a petanca é a terceira, e leva duas. Na petanca, o último Enter escolhe «Contra a IA: fácil», o primeiro dos três níveis, o MCTS (ADR 0066). O `(x,) * 3` é um tuplo com o mesmo valor três vezes.
- O `CLAUDE.md` pedia que o smoke test corresse cada minijogo quando houvesse mais do que um. Na petanca, o teclado lança primeiro e o smoke test não carrega em nada, por isso a partida fica à espera do primeiro lançamento: o loop corre na mesma, e é isso que o smoke test mede. A IA joga nos testes dela.
- São 5 s, e não os 3 s de antes, porque em 3 s não chega a haver um serviço: o disco parado só é servido de novo ao fim de 3 s (ADR 0022). O comando do smoke test no `CLAUDE.md` partilhado passou a `--smoke 5` no mesmo PR.

### Os argumentos

**Problema:** o mesmo comando tem de servir para jogar e para o smoke test, e recusar um tempo que não faz sentido.

```python
def main() -> int:
    parser = argparse.ArgumentParser(prog="python -m party", description="Party game (TPJ).")
    parser.add_argument(
        "--smoke", type=float, metavar="SECONDS",
        help="for each minigame, go through the menu into a match, play it for SECONDS without a real "
        "window and check the loop kept time; then exit",
    )
    parser.add_argument(
        "--tap-to-charge", action="store_true",
        help="charge a shot with two taps of the charge key, one to start and one to shoot, instead of holding it",
    )
    args = parser.parse_args()
    smoke: float | None = args.smoke
    if smoke is None:
        run(tap_to_charge=args.tap_to_charge)
        return 0
    if not (math.isfinite(smoke) and smoke * TICK_RATE >= 1):
        parser.error(f"--smoke takes a finite number of seconds, one tick or more, got {smoke}")
```

- `argparse` é o módulo da biblioteca padrão para argumentos da linha de comandos. Dá o `--help` de graça e recusa um valor que não seja número.
- Sem `--smoke`, joga-se: abre a janela no menu principal e corre até a fechar.
- `--tap-to-charge` liga o modo acessível de carregar (#80): um toque no Espaço começa a carregar e o seguinte lança, para quem não consegue segurar a tecla. `action="store_true"` faz dele um interruptor: sem valor, vale `True` se aparecer e `False` se não. O `argparse` troca o hífen por um sublinhado, e o valor lê-se em `args.tap_to_charge`. Chega ao teclado pelo `run` (ver [`app.md`](app.md) e [`core/keyboard.md`](core/keyboard.md)).
- O texto de ajuda está partido em duas linhas: duas strings seguidas, sem nada entre elas, o Python junta-as numa só.
- O tempo tem de ser finito e valer pelo menos um tick. Com `--smoke 0.01`, o número de ticks esperado era 0 e o teste passava sempre; com `inf`, rebentava ao converter para inteiro; com NaN, nenhuma comparação dá verdadeiro. O `argparse` recusa os três com uma mensagem e o código de saída 2.

### O smoke test

**Problema:** é preciso correr o jogo inteiro, da janela ao desenho, num PC sem ecrã, para cada minijogo, e saber se correu bem.

```python
    os.environ.setdefault("SDL_VIDEODRIVER", "dummy")  # read by SDL when pygame starts, in run()
    os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
    expected = int(smoke * TICK_RATE)
    failed = 0
    for minigame, keys in SMOKE_RUNS.items():
        started = time.perf_counter_ns()
        ticks = run(max_seconds=smoke, keys=keys)
        most = (time.perf_counter_ns() - started) // TICK_NS  # never more game time than real time
        passed = expected * SMOKE_MIN_TICK_RATIO <= ticks <= most
        failed += not passed
        print(f"smoke test {minigame} {'passed' if passed else 'FAILED'}: {ticks} ticks in {smoke:g} s "
              f"(expected ~{expected}, at most {most})")
    return 1 if failed else 0
```

- `SDL_VIDEODRIVER=dummy` diz ao SDL (a biblioteca por baixo do pygame) para fingir que há ecrã. A janela, os eventos e o desenho correm todos, mas nada aparece. O mesmo para o som. Assim o smoke test corre em qualquer PC, sem abrir janelas.
- O SDL lê estas variáveis quando o pygame arranca (`pygame.init()`, dentro do `run`), por isso basta defini-las antes. O `setdefault` não estraga um valor que alguém já tenha posto.
- **Um `run` por minijogo:** cada volta do `for` abre o jogo de raiz, com as teclas desse minijogo, e fecha-o no fim. O `run` põe as teclas na fila de eventos antes do primeiro frame ([`app.md`](app.md)). Assim, o smoke test passa pelo menu, pela escolha do minijogo e pela do modo, como um jogador. Se o menu não levar à partida, o `run` devolve 0 ticks e o teste falha.
- **Corre todos, mesmo que um falhe:** o `failed` conta os que falharam (`not passed` vale 1 quando falhou, porque `True` conta como 1 numa soma). Assim, a saída diz logo quais falharam, e não só o primeiro. Um só que falhe dá o código 1.
- O teste passa se o jogo correr sem rebentar e fizer os ticks que o tempo vale, nem de menos nem de mais. De menos (abaixo de 90%), o loop não está a manter o tempo. De mais, simulou tempo que não passou: um limite ignorado ou um frame contado duas vezes. O limite de cima é exato: mede-se o tempo real à volta do `run`, que inclui ainda o arranque do pygame, e o loop nunca pode correr mais ticks do que esse tempo vale. Apanha os erros que os testes unitários não veem: um import partido, o desenho a rebentar, o loop a não avançar.
- O código de saída (0 passou, 1 falhou) deixa usar o smoke test num script. O `print` é o resultado do comando, não debug.

### Arranque

**Problema:** o jogo só deve arrancar quando o ficheiro corre como programa (`python -m party`), e quem o chamou, um script por exemplo, tem de receber o código de saída.

```python
if __name__ == "__main__":
    sys.exit(main())
```

- `sys.exit` passa o código de saída ao sistema operativo.

## Como usar

```text
python -m party              # jogar
python -m party --tap-to-charge  # jogar, a carregar com dois toques em vez de segurar o Espaço
python -m party --smoke 5    # smoke test, uma linha por minijogo:
                             # "smoke test hockey passed: 300 ticks in 5 s (expected ~300, at most 316)"
                             # "smoke test paint passed: 300 ticks in 5 s (expected ~300, at most 312)"
                             # "smoke test petanque passed: 300 ticks in 5 s (expected ~300, at most 306)"
```

## Matéria usada

Nenhum tópico dos slides; é a porta de entrada. O smoke test é a verificação que o `CLAUDE.md` pede para a parte com pygame.

Fora dos slides: `argparse`, `python -m`, o driver `dummy` do SDL, os códigos de saída.

## Perguntas que o docente pode fazer

1. **O que é o smoke test e o que apanha?** Para cada minijogo, entra numa partida pelo menu, joga-a 5 s sem janela real e verifica que o loop fez os ticks que o tempo vale. Apanha o que os testes unitários não cobrem: o desenho, a janela, a montagem das peças e o caminho do menu até ao jogo.
2. **Como é que corre sem ecrã?** Com o driver `dummy` do SDL, que finge um ecrã.
3. **Porque 90% e não 100%?** Para não falhar quando o PC está ocupado com outra coisa. Abaixo de 90%, o loop não está a manter o tempo.
4. **E se o loop correr ticks a mais?** Também falha: o tempo real à volta do `run` dá o máximo de ticks possível, e um loop que simulasse tempo que não passou ficava acima dele.
5. **Porque é que o smoke test abre o jogo uma vez por minijogo, e não joga os dois na mesma janela?** Para cada um começar do zero, como quando o jogador abre o jogo. Se o primeiro deixasse alguma coisa estragada, o segundo não a herdava e o erro ficava no minijogo certo.
6. **Porque é que o modo de dois toques é uma opção da linha de comandos e não um menu?** Porque ainda não há ecrã de opções; o remapeamento das teclas também fica para lá (ADR 0024). A opção só escolhe como o teclado é criado, por isso passar para um menu é mudar quem chama o `KeyboardController`, não o teclado.
