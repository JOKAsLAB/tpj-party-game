# `tests/test_interpolation.py`

**Em resumo:** este teste verifica a função que calcula um ponto a meio entre dois valores, para o jogo desenhar movimento suave entre dois ticks. Se a conta saísse errada, o disco aparecia fora do caminho entre a posição antiga e a nova.

O teste de `party/core/interpolation.py`. É um só e corre sem pygame.

## O código, bloco a bloco

**Problema:** o jogo desenha entre dois ticks, e o ponto calculado tem de sair certo nas duas pontas e pelo caminho.

```python
class InterpolationTest(unittest.TestCase):
    def test_lerp_goes_from_start_to_end(self) -> None:
        self.assertEqual([lerp(10.0, 20.0, alpha) for alpha in (0.0, 0.25, 1.0)], [10.0, 12.5, 20.0])
```

- Verifica as pontas (alpha 0 e 1) e um ponto a um quarto do caminho. Os valores são exatos em `float`, por isso a comparação pode ser exata.

## Matéria usada

| Tópico | Slides | Nos testes |
|---|---|---|
| Double Buffer: desenhar entre os dois estados guardados | P4 p.23 | o `lerp` que dá o ponto entre `previous` e `current` |

Fora dos slides: a interpolação linear, o `unittest` e a comparação exata de `float`.

## Perguntas que o docente pode fazer

1. **Porque é que aqui se compara com igualdade, e não com `assertAlmostEqual`?** Porque 10, 12,5 e 20 escrevem-se exatamente em binário, e as contas com eles não arredondam.
2. **Que erro é que este teste apanharia?** Trocar o `start` com o `end`, ou esquecer o `start +`: as pontas saíam erradas.
