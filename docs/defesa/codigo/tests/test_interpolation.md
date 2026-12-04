# `tests/test_interpolation.py`

**Em resumo:** estes testes verificam as duas funções que calculam um ponto a meio entre dois valores, para o jogo desenhar movimento suave entre dois ticks. Uma trata números e a outra ângulos, e a dos ângulos tem de escolher o caminho mais curto.

Os testes de `party/core/interpolation.py`. São três e correm sem pygame.

## O código, bloco a bloco

**Problema:** o jogo desenha entre dois ticks, e um ângulo que passa de 170° para -170° tem de rodar 20° e não quase uma volta inteira.

```python
class InterpolationTest(unittest.TestCase):
    def test_lerp_goes_from_start_to_end(self) -> None:
        self.assertEqual([lerp(10.0, 20.0, alpha) for alpha in (0.0, 0.25, 1.0)], [10.0, 12.5, 20.0])

    def test_lerp_angle_takes_the_short_way_across_pi(self) -> None:
        start, end = math.radians(170), math.radians(-170)
        self.assertAlmostEqual(lerp_angle(start, end, 0.5), math.radians(180))
        self.assertAlmostEqual(lerp_angle(start, end, 1.0), math.radians(190))

    def test_lerp_angle_is_lerp_for_small_turns(self) -> None:
        self.assertAlmostEqual(lerp_angle(0.5, 1.0, 0.5), lerp(0.5, 1.0, 0.5))
```

- O primeiro verifica as pontas (alpha 0 e 1) e um ponto a meio. Os valores são exatos em `float`, por isso a comparação pode ser exata.
- O segundo é o caso que justifica a função: de 170° para -170°, a meio do caminho o taco está a 180° (o caminho curto passa por lá), e no fim está a 190°, que é o mesmo ângulo que -170°. Um `lerp` normal daria 0° a meio, o lado oposto. O `assertAlmostEqual` aceita o erro de arredondamento dos radianos.
- O terceiro garante que, longe da fronteira, a função de ângulos se comporta como o `lerp`.

## Perguntas que o docente pode fazer

1. **Porque é que o segundo teste espera 190° e não -170°?** Porque a função soma a diferença curta (20°) ao ângulo de partida. 190° e -170° são a mesma direção, e o desenho só usa o seno e o cosseno.
2. **Que erro é que estes testes apanhariam?** Trocar o `math.remainder` por uma subtração simples: o segundo teste falhava, e no jogo o taco daria uma volta inteira ao passar os 180°.
