# `tests/test_paint_player.py`

**Em resumo:** testa cada peça do jogador da Pinta sozinha (mexer, apontar, carregar e disparar) e depois o jogador inteiro, que passa a mesma intenção às três.

Os testes do jogador feito de componentes (`party/minigames/paint/player.py`, [explicação](../party/minigames/paint/player.md)). Comando: `python -m unittest tests.test_paint_player`, na raiz e com o `.venv` ativo. São 16 testes. Foram escritos antes do código, e falhavam no import.

## O código, bloco a bloco

### Auxiliares

**Problema:** todos os testes dos componentes precisam da mesma arena e de um corpo do tamanho do jogador, e montá-los em cada teste era repetir a mesma coisa.

```python
DT: float = 1 / TICK_RATE
WIDTH: float = 800.0
HEIGHT: float = 600.0
COOLDOWN_TICKS: int = math.ceil(SHOT_COOLDOWN * TICK_RATE)


def _body(x: float = 400.0, y: float = 300.0) -> Body:
    return Body(Circle(PLAYER_RADIUS), x, y)
```

- A arena é dada pelo teste, como a simulação a dá ao `Movement`. O `_body` faz um corpo do tamanho do jogador, no meio da arena por omissão.

### `MovementTest`

- **O stick dá a velocidade:** stick para a direita, velocidade 220 em x e 0 em y.
- **A diagonal não é mais rápida:** stick a (1, 1), e o comprimento da velocidade continua 220.
- **Para na borda:** a 1 unidade da borda, a andar para lá, o passo acaba exatamente na borda.
- **Para nas bordas da direita e de baixo:** o mesmo, no canto do fundo, a andar na diagonal. Sem ele, o passo podia usar a largura em y (ou a altura em x) sem nenhum teste falhar, porque o `confine` corrigia a posição logo a seguir.
- **Volta para dentro:** um corpo empurrado 5 para lá da borda volta para `largura − raio`, parado nesse eixo.

### `AimTest`

- Rodar um tick aumenta o ângulo em 3 × 1/60.
- Rodar um segundo a partir de quase π deixa o ângulo entre −π e π: o `_wrap` deu a volta.

### `LauncherTest`

- **Um toque** dispara com carga 0.
- **Carregar dois segundos** fica na carga 1 (para no máximo), e o disparo gasta-a toda.
- **Carga largada sem disparo:** meio segundo a carregar e um tick neutro (o da pausa ou da perda de foco) põem a carga a 0, e o toque seguinte dispara com 0. Antes da correção, este teste falhava com 0,5.
- **O intervalo:** o segundo toque logo a seguir perde-se; depois de 15 ticks (0,25 s), sai outro.

### `LauncherShotTest` (#29)

- **Dispara clones do de sempre:** o disparo é outro objeto, do tipo do de sempre e com o lugar de quem atira.
- **O apanhado dura o seu tempo:** carregado por 1 s, o largo continua durante 59 ticks e, dois ticks depois, volta o de sempre. Os dois ticks dão folga às somas de 1/60, que não dão exatamente 1.
- **A fotografia diz o tipo:** com o rápido carregado, o `snapshot` diz o tipo 1.
- Escritos antes de o `Launcher` guardar protótipos, falhavam: o `Launcher` ainda não recebia nada.

### `PainterTest`

- **Uma intenção chega a todos:** andar para baixo, rodar e largar no mesmo tick dá a velocidade, o ângulo e o disparo.
- **A fotografia lê os componentes:** a posição do corpo, o ângulo do `Aim` e a carga do `Launcher`.
- **Cada jogador tem os seus:** carregar o primeiro não mexe na carga do segundo, e os componentes são objetos diferentes.
- **Fica dentro da largura e da altura:** um `Painter` posto 5 para lá do canto do fundo volta a `(800 − 18, 600 − 18)` com o `confine`. Apanha a largura e a altura trocadas quando o `Painter` cria o `Movement`, ou no `confine`.

## Matéria usada

| Tópico | Slides | No teste |
|---|---|---|
| Component | P4 pp.32–33 | cada componente sozinho, e a entidade a juntá-los |
| Update Method | P4 pp.25–26 | uma intenção, um `update` por componente |
| Prototype: o spawner | P4 pp.15–17 | o `shoot` devolve clones; o `load` troca o protótipo |

## O que dizer na defesa

- "Cada componente do jogador testa-se sozinho, sem a Pinta à volta: é uma das vantagens do padrão. Os testes da simulação passaram sem mudar as regras, o que prova que o jogador se porta como antes."

## Perguntas que o docente pode fazer

1. **Como sabem que dividir o jogador não mudou o jogo?** Os 26 testes da simulação, que jogam a Pinta tick a tick, passam sem mudanças: só mudou de onde importam as constantes do jogador.
2. **Porque testam que os componentes de dois jogadores são diferentes?** Porque um componente partilhado por engano fazia a carga de um aparecer no outro.
