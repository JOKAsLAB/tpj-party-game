# `party/core/interpolation.py`

Duas funções para calcular valores entre dois estados: o desenho usa-as para mostrar o jogo entre dois ticks (ver `loop.md`, propriedade `alpha`). Estão em Python puro, fora do desenho, porque se testam sem pygame e porque o M2 vai precisar delas para interpolar os estados que chegam pela rede.

## O código, bloco a bloco

### `lerp`

```python
def lerp(start: float, end: float, alpha: float) -> float:
    """Linear interpolation: `start` at alpha 0, `end` at alpha 1."""
    return start + (end - start) * alpha
```

- Interpolação linear ("lerp"): com `alpha` 0 dá `start`, com 1 dá `end`, com 0,25 dá um quarto do caminho. É a mesma conta que se faz para desenhar o disco entre dois ticks.
- Esta forma (`start + diferença × alpha`) dá exatamente `start` com alpha 0. Está fora dos slides.

### `lerp_angle`

```python
def lerp_angle(start: float, end: float, alpha: float) -> float:
    """Like `lerp`, but the short way round: from 170° to -170° turns 20°, not 340°."""
    return start + math.remainder(end - start, math.tau) * alpha
```

- Hoje nenhum estado leva um ângulo: os tacos do hóquei são redondos e não rodam (ADR 0020), e o ângulo saiu do estado na #14. O `lerp_angle` fica para a mira da Pinta e da petanca, que roda com Q e E (M3), e até lá só os testes o chamam. Uma mira que roda de 170° para -170° deu 20° de volta, mas passou a fronteira de ±180°. Um `lerp` normal ia de 170 a -170 pelo caminho comprido, 340° para o outro lado, e a mira dava uma volta quase inteira no ecrã num só tick.
- `math.remainder(diferença, tau)` traz a diferença para [-π, π], ou seja, o caminho mais curto: -340° passa a +20°. `math.tau` é 2π, uma volta inteira.
- O resultado pode sair de [-π, π] (190° no exemplo). Para desenhar não importa, porque o seno e o cosseno dão o mesmo.

## Matéria usada

| Tópico | Slides | No código |
|---|---|---|
| Double Buffer: desenhar entre os dois estados guardados | P4 p.23 | quem chama estas funções é o desenho, com `previous`, `current` e `alpha` |

Fora dos slides: a interpolação linear e a de ângulos, `math.remainder`.

## Perguntas que o docente pode fazer

1. **Para que serve a interpolação?** Para desenhar o jogo entre dois ticks quando o ecrã vai mais depressa do que a simulação (144 Hz contra 60 ticks por segundo). Sem ela, o disco ficava parado em alguns frames e saltava nos outros.
2. **Porque é que o ângulo precisa de uma função à parte?** Por causa da fronteira de ±180°: de 170° para -170°, o caminho curto é 20°, e o `lerp` normal ia pelo de 340°.
3. **Porque é que isto não está no ficheiro do desenho?** Porque é matemática sem pygame: testa-se sozinha. Em rede, o desenho usa-a da mesma maneira, com os dois estados que o convidado escolhe entre os que chegam ([explicação](../net/remote_state.md)).
