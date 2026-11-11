# `tests/test_hockey_renderer.py`

**Em resumo:** estes testes desenham um frame do hóquei numa imagem fora do ecrã e olham para pixels escolhidos. As bocas das balizas têm de estar pintadas na borda, com a cor de quem as defende, a palavra «GOLO» só pode aparecer enquanto o disco está numa baliza e a partida continua, e no serviço o disco aparece logo no sítio novo, sem deslizar até lá.

Os testes das balizas e do serviço em `party/minigames/hockey/renderer.py` ([explicação](../party/minigames/hockey/renderer.md)). Comando: `python -m unittest tests.test_hockey_renderer`, na raiz e com o `.venv` ativo ([bases: Testes com unittest](../../bases.md#testes-com-unittest)). São 3 testes. Usam o pygame, mas sem janela: desenham numa `pygame.Surface` na memória. Os testes do desenho de debug estão à parte, em `test_hockey_debug.py`.

## O código, bloco a bloco

### Constantes: onde olhar

**Problema:** os pontos a verificar e o disco dentro da baliza saem das medidas do hóquei, para o teste continuar certo se as medidas mudarem.

```python
IN_THE_LEFT_GOAL: PuckState = PuckState(-2 * PUCK_RADIUS, ARENA_HEIGHT / 2, 0.0, 0.0)
MOUTH_Y: int = round(ARENA_HEIGHT / 2)  # the middle of a goal's mouth
BESIDE_MOUTH_Y: int = round(GOAL_TOP / 2)  # on the wall above a mouth
EXACT: tuple[int, int, int, int] = (1, 1, 1, 255)  # a mask threshold that keeps only the exact colour
LOW_IN_THE_LEFT_GOAL: PuckState = PuckState(-2 * PUCK_RADIUS, GOAL_TOP + 2 * PUCK_RADIUS, 0.0, 0.0)
SERVED_PUCK: PuckState = PuckState(SERVE_INSET, ARENA_HEIGHT / 2, 0.0, 0.0)  # where the left seat serves from
PAUSED_PADDLES: tuple[PaddleState, PaddleState] = (  # where the paddles stood when the goal went in
    PaddleState(300.0, 100.0, 0.0), PaddleState(500.0, 500.0, 0.0),
)
ON_THE_WAY: tuple[int, int] = (  # halfway from the goal to the serve: where sliding would show the puck
    round((LOW_IN_THE_LEFT_GOAL.x + SERVED_PUCK.x) / 2), round((LOW_IN_THE_LEFT_GOAL.y + SERVED_PUCK.y) / 2),
)
HALFWAY: float = 0.5  # alpha: a frame drawn halfway between two ticks
```

- `IN_THE_LEFT_GOAL` é um disco parado dentro da baliza da esquerda. O centro está dois raios para lá da linha, por isso o disco está todo lá dentro. Depois de um golo, a simulação deixa o disco parado dentro da baliza, como este.
- `MOUTH_Y` é a altura do meio da boca de uma baliza: as bocas estão centradas nas paredes curtas.
- `BESIDE_MOUTH_Y` fica a meio da parede acima da boca, onde não há baliza.
- `EXACT` é o limiar da máscara, explicado no bloco seguinte.
- As constantes seguintes servem o teste do serviço. `LOW_IN_THE_LEFT_GOAL` é o disco na baliza da esquerda, mas mais acima, a 24 do poste de cima. `SERVED_PUCK` é o disco no ponto de serviço do lugar 0. `PAUSED_PADDLES` são os tacos onde estavam quando o golo entrou, longe do início.
- `ON_THE_WAY` é o ponto a meio caminho entre o disco na baliza e o disco servido, (88, 262). É aí que uma interpolação a meio desenharia o disco. O disco na baliza está mais acima do que o centro para esse ponto não cair debaixo do taco da esquerda, que no serviço está em (100, 300) e o tapava.
- `HALFWAY` é um `alpha` de 0,5: um frame desenhado a meio de dois ticks.

### Auxiliares: desenhar, procurar o texto e ler um pixel

**Problema:** desenhar um frame sem janela, saber se o texto «GOLO» está lá e ler a cor de um pixel.

```python
def _frame(state: HockeyState) -> pygame.Surface:
    surface = pygame.Surface((int(ARENA_WIDTH), int(ARENA_HEIGHT)))
    HockeyRenderer().draw(surface, state, state, 1.0)
    return surface


def _shows_goal_text(surface: pygame.Surface) -> bool:
    """Whether any pixel has the goal text's colour, which nothing else on the ice uses."""
    return pygame.mask.from_threshold(surface, GOAL_TEXT_COLOUR, EXACT).count() > 0


def _colour_at(surface: pygame.Surface, x: int, y: int) -> tuple[int, ...]:
    return tuple(surface.get_at((x, y)))[:3]
```

- `_frame` desenha um estado numa superfície do tamanho da pista. O mesmo estado como anterior e atual, com `alpha` 1, dá um frame sem interpolação.
- `_shows_goal_text` procura a cor do texto em toda a imagem. Uma **máscara** é uma grelha de sim ou não, um por pixel. O `from_threshold` marca os pixels cuja cor está perto da cor pedida, e o `count` conta-os.
- O limiar diz quão perto. O pygame aceita um pixel quando cada canal (vermelho, verde, azul) difere da cor pedida menos do que o limiar. Com 1, só passa a cor exata; com 0, não passava nenhum pixel. Confirmámos isto no pygame-ce 2.5.8.
- Procurar pela cor funciona porque nada mais no gelo usa aquele branco: o disco é um branco um pouco mais escuro, (235, 235, 235).
- `_colour_at` lê um pixel. O `get_at` devolve a cor com transparência; o `[:3]` fica com o vermelho, o verde e o azul.

### Os testes

**Problema:** confirmar que as bocas se veem na borda da janela e que o «GOLO» aparece só quando deve.

```python
class HockeyRendererTest(unittest.TestCase):
    def test_each_goal_mouth_is_painted_on_its_edge_in_its_defenders_colour(self) -> None:
        surface = _frame(HockeySimulation().initial_state())
        self.assertEqual(_colour_at(surface, 0, MOUTH_Y), PLAYER_COLOURS[0])
        self.assertEqual(_colour_at(surface, int(ARENA_WIDTH) - 1, MOUTH_Y), PLAYER_COLOURS[1])
        self.assertEqual(_colour_at(surface, 0, BESIDE_MOUTH_Y), BACKGROUND)

    def test_the_goal_text_shows_while_the_puck_is_in_a_goal_and_the_match_goes_on(self) -> None:
        playing = HockeySimulation().initial_state()
        after_a_goal = replace(playing, puck=IN_THE_LEFT_GOAL, score=(0, 1))
        won = replace(after_a_goal, score=(0, GOALS_TO_WIN), outcome=Outcome.SEAT_1_WON)
        self.assertFalse(_shows_goal_text(_frame(playing)))
        self.assertTrue(_shows_goal_text(_frame(after_a_goal)))
        self.assertFalse(_shows_goal_text(_frame(won)))  # after the winning goal, the HUD says who won

    def test_on_a_serve_tick_the_bodies_are_drawn_where_they_are_not_on_the_way(self) -> None:
        start = HockeySimulation().initial_state()  # its paddles are where a serve puts them
        paused = replace(start, puck=LOW_IN_THE_LEFT_GOAL, paddles=PAUSED_PADDLES, score=(0, 1))
        served = replace(start, tick=1, events=HockeyEvent.SERVE, puck=SERVED_PUCK, score=(0, 1))
        surface = pygame.Surface((int(ARENA_WIDTH), int(ARENA_HEIGHT)))
        HockeyRenderer().draw(surface, paused, served, HALFWAY)
        self.assertEqual(_colour_at(surface, round(SERVED_PUCK.x), round(SERVED_PUCK.y)), PUCK_COLOUR)
        self.assertEqual(_colour_at(surface, *ON_THE_WAY), BACKGROUND)
```

- **As bocas:** a janela é a pista, por isso uma baliza ficava fora do ecrã. O desenho pinta a boca na borda. O primeiro pixel da esquerda, a meio da altura, tem a cor do jogador da esquerda, que defende essa baliza; o último da direita tem a do jogador da direita. Acima da boca, a borda tem a cor do fundo: a marca cobre só a boca.
- **O «GOLO»:** os estados de teste fazem-se com `replace`, que copia o estado inicial e troca só os campos indicados ([bases: Dataclasses](../../bases.md#dataclasses)). São três:
  - a partida a começar, com o disco no centro: não há texto;
  - o disco dentro da baliza da esquerda, com 0–1: há texto;
  - o mesmo disco, com a partida ganha pela direita: não há texto, porque é o HUD que diz quem ganhou, no meio do ecrã.
- O estado não tem um campo «houve golo». O desenho vê-o pelo disco e usa a mesma função da simulação, `goal_holding_puck`, por isso os dois nunca discordam sobre o que é golo.
- **O serviço:** desenha-se um frame a meio de dois ticks. O anterior é o último da pausa, com o disco na baliza e os tacos onde estavam. O atual é o do serviço, com o evento `SERVE`, o disco no ponto de serviço e os tacos no início. O disco tem de estar no ponto de serviço, e o ponto a meio caminho tem de ter a cor do fundo. Sem o evento, a interpolação desenhava o disco a meio caminho, por onde ele nunca passou, e o teste falhava nas duas linhas.

## O que dizer na defesa

- "O desenho testa-se desenhando numa imagem na memória e lendo pixels. As bocas das balizas estão na borda da janela, com a cor de quem as defende."
- "O «GOLO» sai do estado: aparece enquanto o disco está numa baliza e a partida continua. Não há um campo no estado para isso, por isso o outro PC vê o mesmo sem mais bytes na rede."
- "No tick do serviço, o desenho não interpola: o serviço é um salto, e o teste confirma que, a meio de dois ticks, o disco já está no ponto de serviço."

## Perguntas que o docente pode fazer

1. **Como é que o jogador vê as balizas, se a janela é a pista?** O desenho pinta cada boca na borda da janela, com 6 pixels de largura e a cor de quem a defende. O teste lê o pixel do meio de cada boca e um pixel da parede acima dela.
2. **Como sabe o desenho que houve golo, se o estado não o diz?** Pelo disco parado dentro de uma baliza, com a mesma função que a simulação usa para marcar o golo. A regra do golo vive num só sítio.
3. **Porque é que o «GOLO» não aparece depois do golo da vitória?** Porque o HUD mostra quem ganhou no meio do ecrã, e dois textos um sobre o outro não se leem.
4. **Porque é que o limiar da máscara é 1 e não 0?** Porque o pygame aceita um pixel quando a diferença de cada canal é menor do que o limiar. Com 0 não passa nenhum; com 1 passa só a cor exata.
5. **E se alguém pintar o disco com o mesmo branco do texto?** O primeiro caso do teste falha, porque encontra a cor sem haver golo. O teste avisa do conflito em vez de passar por engano.
6. **Porque é que o teste do serviço desenha a meio de dois ticks?** Porque é aí que a interpolação mostraria o erro. Com `alpha` 0 ou 1, o desenho cai num dos estados, e um disco a deslizar não se distinguia de um disco no sítio.
