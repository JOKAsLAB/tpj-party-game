# `tests/test_petanque_simulation.py`

**Em resumo:** joga a petanca tick a tick, com intenções escritas à mão, e confirma as regras: quem tem o ponto e quantos vale, de quem é a vez, onde a bola cai e para, o que sai do campo, o fim da ronda e o fim da partida.

Os testes das regras da petanca (`party/minigames/petanque/simulation.py`, [explicação](../party/minigames/petanque/simulation.md)). Comando: `python -m unittest tests.test_petanque_simulation`, na raiz e com o `.venv` ativo. São 31 testes.

## O código, bloco a bloco

### Constantes

**Problema:** os testes precisam de cargas, tempos e tolerâncias com nome, tirados das regras e não escritos à mão.

```python
CHARGE_TICKS: int = round(CHARGE_SECONDS * TICK_RATE)  # holding the charge this long is a full charge
HALF_TICKS: int = CHARGE_TICKS // 2  # a charge of 0.5
SETTLE_TICKS: int = 10 * TICK_RATE  # far longer than any throw takes to stop; past it a test fails
ROLL_STEP: float = LANDING_KEEP * MAX_RANGE / FLIGHT_SECONDS * DT / 2 + 1e-9
```

- 72 ticks são uma carga cheia; 36, meia.
- **`SETTLE_TICKS`:** 10 s. Se as bolas não pararem até lá, o teste falha em vez de ficar preso.
- **`ROLL_STEP`:** a física anda em ticks, por isso a bola para até meio tick antes do `stop_distance`. Esta é a tolerância, para a bola mais rápida.

### `Match`: um jogo que se lê como o que os jogadores fazem

**Problema:** escrever "o lugar 0 carrega meio e larga" em vez de 37 chamadas ao `update`.

```python
    def throw(self, charge_ticks: int, turn: float = 0.0, turn_ticks: int = 0) -> PetanqueState:
        seat = self.state.thrower
        self.events = PetanqueEvent(0)
        for _ in range(turn_ticks):
            self.play(seat, PlayerIntent(turn=turn))
        for _ in range(charge_ticks):
            self.play(seat, PlayerIntent(charging=True))
        before = self.state
        self.play(seat, PlayerIntent(released=True))
```

- Quem tem a vez roda, carrega e larga; o outro não faz nada. Os eventos juntam-se com `|`, para um teste ver um LAND que aconteceu ticks depois.
- O `Match` usa a simulação diretamente, sem game loop: cada `step` é um tick.

### `score_round` e `next_thrower`: as funções puras

**Problema:** a regra dos pontos e a da vez testam-se sem física, com bolas postas à mão.

```python
def _ahead(distance: float, seat: int = 0) -> BallState:
    return BallState(seat, 0.0, distance)
```

- Uma bola a `distance` do bolim posto em (0, 0).
- **Pontos:** sem bolas, ninguém pontua; com um só lugar em jogo, contam todas as suas; o dono do ponto conta só as mais perto do que a melhor do outro; a distância conta em todas as direções (não só em y); uma bola do dono do ponto à mesma distância que a melhor do outro não conta; bolas à mesma distância e bolim fora não dão nada.
- **A vez:** lança quem não tem o ponto, mesmo que já tenha lançado; sem ponto, lança outra vez o último; um lugar sem bolas passa ao outro; sem bolas, `None`.

### O arranque, o lançamento e a vez, jogados

**Problema:** provar as regras no jogo a correr, com física.

- **Arranque:** a 1.ª ronda espera pelo lugar 0, com o bolim no 1.º sítio. Sítios vazios ou fora do campo dão erro.
- **Mira:** roda e para no limite. **Carga:** cresce enquanto se prime, até cheia. Um tick sem carregar nem largar, como o da pausa ou da perda de foco, perde-a, e o toque seguinte cai no alcance mínimo; antes da correção, este teste falhava. **Quem espera** não mexe em nada.
- **Lançamento:** a bola sai do círculo e ninguém joga até ela parar. Cai onde a mira e a carga diziam (`landing_point`) e para onde o `stop_distance` diz, menos meio tick.
- **Bola fora:** uma bola que cai fora do campo sai, e quem a lançou lança outra vez.
- **Choque:** uma bola que rola contra outra empurra-a e abranda.
- **O tiro:** uma bola que cai meio por cima do bolim bate-lhe à velocidade do voo, antes do corte para 35%. O bolim anda o que a conta dá: o impulso de frente dá-lhe (1 + e)·m_bola/(m_bola + m_bolim) da velocidade da bola (P6 p.2), e o chão trava-o em v²/2f. A tolerância é um tick de caminho, como no `ROLL_STEP`. Com o corte antes do choque, andava cerca de 8 vezes menos.
- **Bolim a rolar:** a vez só passa com o bolim parado. Uma bola empurra-o, e no último tick da MOVING ele já estava onde ficou.
- **Vez:** quem não tem o ponto lança, mesmo duas vezes seguidas. A ronda acaba depois da última bola, com os pontos de quem tem o ponto; depois da pausa, esse começa a ronda seguinte, com o bolim no sítio seguinte e a mira em frente, mesmo que quem começa a tenha deixado rodada. Um bolim empurrado para fora anula a ronda.
- **Fim:** o primeiro a 5 pontos ganha a partida.

## Números

Os mutantes da regra B, da bola fora e da travagem morrem: com cada uma dessas linhas trocada, há testes que falham (passo 2, 30 nov). Na revisão do mesmo dia, morrem também os da carga guardada, do bolim ignorado no `_at_rest`, da mira que não volta a direito e do `<=` no `score_round`.

## Matéria usada

| Tópico | Slides | No teste |
|---|---|---|
| Leis de Newton: atrito e impulsos | P6 p.2 | onde a bola para; o choque que empurra e abranda |
| Balística | ficha da UC | onde a bola cai |
| Máquina de estados (DFA) | P5 p.8 | ninguém joga na MOVING; a ROUND_OVER e a pausa |
| Subclass Sandbox | P4 pp.28–29 | o fim da partida vem da base, com os pontos do `_play` |

## O que dizer na defesa

- "As regras testam-se de duas maneiras: as funções puras dos pontos e da vez com bolas postas à mão, e o jogo a correr tick a tick, com intenções escritas como o que os jogadores fazem."

## Perguntas que o docente pode fazer

1. **Porque é que os testes não usam o game loop?** Para controlar cada tick: o `Match` chama o `update` da simulação diretamente. O game loop testa-se à parte, e a IA joga dentro dele.
2. **Como sabem que o teste falharia se a regra estivesse errada?** Trocaram-se as linhas da regra B, da bola fora e da travagem (testes de mutação) e os testes falharam.
