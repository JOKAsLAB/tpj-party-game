# `party/core/interpolation.py`

**Em resumo:** o ecrã desenha mais vezes por segundo do que o jogo avança, por isso, entre dois momentos do jogo, é preciso calcular as posições do meio. Esta função faz essa conta.

Uma função para calcular valores entre dois estados: o desenho usa-a para mostrar o jogo entre dois ticks (ver `loop.md`, propriedade `alpha`). Está em Python puro, fora do desenho, porque se testa sem pygame e porque a rede a usa da mesma maneira, com os estados que chegam do anfitrião ([`remote_state.md`](../net/remote_state.md)).

## O código, bloco a bloco

### `lerp`

**Problema:** o ecrã desenha entre dois ticks, e o disco tem de aparecer no ponto certo do caminho entre a posição antiga e a nova, em vez de saltar de uma para a outra.

```python
def lerp(start: float, end: float, alpha: float) -> float:
    """Linear interpolation: `start` at alpha 0, `end` at alpha 1."""
    return start + (end - start) * alpha
```

- Interpolação linear ("lerp"): com `alpha` 0 dá `start`, com 1 dá `end`, com 0,25 dá um quarto do caminho. É a mesma conta que se faz para desenhar o disco entre dois ticks.
- Esta forma (`start + diferença × alpha`) dá exatamente `start` com alpha 0. Está fora dos slides.
- Nenhum ângulo se interpola. O hóquei não leva ângulo: os tacos são redondos e não rodam (ADR 0020), e o ângulo saiu do estado na #14. A Pinta e a petanca levam a mira (`aim`), que roda com Q e E, mas o desenho usa a mira do estado mais novo, sem interpolar (`paint/renderer.py` e `petanque/renderer.py`).

## Matéria usada

| Tópico | Slides | No código |
|---|---|---|
| Double Buffer: desenhar entre os dois estados guardados | P4 p.23 | quem chama o `lerp` é o desenho, com `previous`, `current` e `alpha` |

Fora dos slides: a interpolação linear.

## Perguntas que o docente pode fazer

1. **Para que serve a interpolação?** Para desenhar o jogo entre dois ticks quando o ecrã vai mais depressa do que a simulação (144 Hz contra 60 ticks por segundo). Sem ela, o disco ficava parado em alguns frames e saltava nos outros.
2. **E os ângulos, não se interpolam?** Hoje não: nenhum ângulo do jogo se desenha entre dois ticks. Havia um `lerp_angle`, que só os testes chamavam, e saiu na #130, porque o `CLAUDE.md` do projeto não deixa código morto. Se um dia a mira se interpolar, o ângulo precisa de uma conta à parte, por causa da fronteira de ±180°: de 170° para -170°, o caminho curto é 20°, e o `lerp` ia pelo de 340°, dando quase uma volta no ecrã num só tick. O `math.remainder(fim − início, math.tau)` dá a diferença curta.
3. **Porque é que isto não está no ficheiro do desenho?** Porque é matemática sem pygame: testa-se sozinha. Em rede, o desenho usa-a da mesma maneira, com os dois estados que o convidado escolhe entre os que chegam ([explicação](../net/remote_state.md)).
