# `tests/wcag.py`

**Em resumo:** uma conta que diz quanto duas cores se distinguem, de 1:1 (iguais) a 21:1 (preto e branco). Os testes do desenho usam-na para provar que um sinal importante se vê contra o que estiver por baixo, e não só para quem vê bem as cores.

Não é um teste: é uma ajuda para testes, como o [`doubles.py`](doubles.md). Usa-a o [`test_petanque_renderer.py`](test_petanque_renderer.md) (#44). O `test_paint_renderer.py` tem uma cópia igual, de antes (#43); passá-lo para este ficheiro é alterar um teste que já existe, e fica para quando o grupo o aprovar.

## O código, bloco a bloco

### O mínimo

**Problema:** dizer, com um número, o que é «contraste suficiente».

```python
"""WCAG 2.x contrast, for the tests that check a sign stands out against what it is drawn on."""

GRAPHICS_CONTRAST: float = 3.0  # WCAG 2.x, 1.4.11: the least contrast for a graphic the player needs
```

- As WCAG (Web Content Accessibility Guidelines) são as regras de acessibilidade do W3C para a web, fora dos slides: https://www.w3.org/TR/WCAG21/#non-text-contrast. Dão um número para o contraste, e por isso dão para testar.
- **3:1** é o mínimo do critério 1.4.11 para um gráfico de que o utilizador precisa para perceber o que se passa, como o ponto da carga cheia. Para texto normal o mínimo é 4,5:1, e para texto grande (24 px ou mais) volta a 3:1.

### `_linear`: o canal em luz a sério

**Problema:** os 0 a 255 de um píxel não são proporcionais à luz. Estão comprimidos para o olho (sRGB), e a conta do brilho precisa da luz a sério.

```python
def _linear(channel: int) -> float:
    """An sRGB channel, 0 to 255, back to linear light (WCAG 2.x, relative luminance)."""
    share = channel / 255
    return share / 12.92 if share <= 0.03928 else ((share + 0.055) / 1.055) ** 2.4
```

- `share` põe o canal entre 0 e 1.
- A fórmula desfaz a compressão do sRGB: perto do preto, uma reta (`/ 12.92`); no resto, uma potência de 2,4. São as constantes da definição de luminância relativa das WCAG 2.x.
- O `_` no nome diz que é só para uso deste ficheiro.

### `contrast`: a razão entre duas cores

**Problema:** dar um número só, que não dependa da ordem das cores.

```python
def contrast(first: tuple[int, ...], second: tuple[int, ...]) -> float:
    """The WCAG 2.x contrast ratio of two colours, from 1:1 to 21:1; an alpha after RGB is ignored."""
    lighter, darker = sorted(
        (0.2126 * _linear(r) + 0.7152 * _linear(g) + 0.0722 * _linear(b) for r, g, b, *_ in (first, second)),
        reverse=True,
    )
    return (lighter + 0.05) / (darker + 0.05)
```

- **A luminância** de cada cor pesa os três canais como o olho: o verde conta muito (0,7152), o vermelho menos (0,2126) e o azul quase nada (0,0722). Por isso um azul forte pode ser tão escuro como um cinzento.
- **`r, g, b, *_`** tira os três primeiros números de cada cor e deita fora o resto. Um píxel lido do ecrã com `get_at` traz um quarto número, a transparência (alpha), que aqui não conta ([bases: Funções](../../bases.md#funções)).
- O `sorted(..., reverse=True)` põe a mais clara primeiro, para a razão dar sempre 1 ou mais, seja qual for a ordem das cores.
- O `+ 0.05` de cada lado vem da norma: conta com a luz que o ecrã reflete, e evita dividir por zero no preto.

## Números

Medidos com esta função para o ponto da carga cheia da petanca (#44): o claro (245, 245, 245) dá ~6,0:1 contra a terra e ~3,8:1 contra a pedra, mas só ~2,8:1 contra a bola azul; o aro escuro dá 4,4:1 contra a bola vermelha, 5,3:1 contra a azul e 11,8:1 contra o bolim. Por isso o ponto leva os dois ([`renderer.md`](../party/minigames/petanque/renderer.md)).

## Matéria usada

| Tópico | Slides | No código |
|---|---|---|
| Representação de artefactos multimédia: cor | ficha da UC | as cores como três canais de 0 a 255 |
| Contraste de um gráfico (WCAG 2.x, 1.4.11) | fora dos slides | `GRAPHICS_CONTRAST` e `contrast` |

## O que dizer na defesa

- "O contraste não se mede a olho: usamos a fórmula das WCAG, que pesa os canais como o olho, e os testes exigem 3:1 para um sinal de que o jogador precisa."

## Perguntas que o docente pode fazer

1. **Porque não basta comparar os valores RGB?** Porque o olho não vê os canais por igual. Um azul (0, 0, 255) tem um canal no máximo e é mais escuro do que um verde a meio. A fórmula pesa cada canal como o olho e desfaz a compressão do sRGB.
2. **Porque 3:1 e não 4,5:1?** 4,5:1 é para texto normal. Para gráficos e texto grande, a regra pede 3:1.
3. **Porque está num ficheiro à parte?** Porque o segundo teste a precisar dela apareceu na #44. O primeiro, o da Pinta, ainda tem a sua cópia: trocá-la é mudar um teste que já existe.
