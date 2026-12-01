# `tests/test_petanque_ai.py`

**Em resumo:** confirma que a conta da força é a inversa certa, que o plano aponta ao bolim e respeita o limite da mira, e põe a IA a jogar no game loop: a 1.ª bola para mesmo antes do bolim sem lhe tocar, espera a sua vez, só usa os comandos do teclado, e dois jogos IA contra IA acabam e correm iguais.

Os testes da IA da petanca (`party/minigames/petanque/ai.py`, [explicação](../party/minigames/petanque/ai.md)). Comando: `python -m unittest tests.test_petanque_ai`, na raiz e com o `.venv` ativo. São 14 testes.

## O código, bloco a bloco

### Constantes e ajudas

**Problema:** os testes precisam de bolins em sítios que obriguem a IA a rodar, e de um limite de tempo para não ficarem presos.

```python
SIDE: tuple[float, float] = (CIRCLE_X + 150.0, CIRCLE_Y - 250.0)  # a jack ahead and to the right: the AI must turn
BEYOND_AIM: tuple[float, float] = (10.0, CIRCLE_Y - 10.0)  # a jack to the left of the circle, past the aim's limit
```

- **`SIDE`:** o bolim à direita, a 0,54 rad de "em frente": a IA tem de rodar cerca de 32 ticks.
- **`BEYOND_AIM`:** um bolim quase de lado, para lá dos 1,2 rad que a mira deixa.

**Problema:** correr o jogo até uma condição, sem deixar o teste preso se ela nunca chegar.

```python
    for _ in range(seconds * TICK_RATE):
        loop.advance(TICK_NS)
        if done(loop.current):
            return loop.current
    raise AssertionError(f"not done after {seconds} s")
```

- `_run_until` corre o game loop verdadeiro um tick de cada vez até a condição se cumprir, ou falha. A condição é uma função (`lambda`), por exemplo "já é a vez do lugar 1".

### `charge_for` e `plan_throw`

**Problema:** as contas da IA testam-se sem jogo.

```python
        for charge in (0.0, 0.25, 0.5, 0.75, 1.0):
            with self.subTest(charge=charge):
                self.assertAlmostEqual(charge_for(stop_distance(charge)), charge, places=9)
```

- **A inversa:** de uma carga à distância e de volta dá a mesma carga, até 9 casas decimais. Se alguém mudar a física do `stop_distance` sem mudar a IA, este teste falha.
- **Fora de alcance:** metade do toque mais curto e uma distância negativa dão 0; para lá da carga cheia, 1.
- **O plano:** com o bolim em frente, a mira é "em frente" e a carga a de 300 − 28; um erro de (0,03, −15) move as duas; o bolim para lá do limite dá a mira no limite.
- **Os erros:** o 1.º lançamento é sem erro e os outros têm um.

### A IA a jogar

**Problema:** provar que a IA joga bem, a seu tempo e com as regras do teclado.

- **A 1.ª bola:** com a IA no lugar 0 e um jogador parado (`Idle`) no 1, corre até ser a vez do lugar 1. A bola ficou entre 18 (a tocar) e 29 do bolim, e o bolim não se mexeu.
- **A espera:** com o estado inicial, a IA não dá comandos nos 30 primeiros ticks e dá no seguinte.
- **O erro seguinte:** com estados feitos à mão e o bolim em frente, o 1.º lançamento sai sem erro: a IA carrega logo, já apontada. No 2.º, roda primeiro, para o lado do erro seguinte da lista. Sem este teste, uma IA que nunca errasse passava.
- **A vez do outro:** a IA no lugar 1 não faz nada enquanto o lugar 0 aponta.
- **Bolim fora da mira:** a IA lança na mesma; sem o limite no plano, rodava para sempre.
- **Os comandos do teclado:** em 10 s, só `Aim`, `Charge` e `Release`, e os três aparecem.

**Problema:** provar que a IA leva a partida até ao fim, e que nada nela é ao acaso.

```python
    def test_two_ais_play_a_match_to_its_end_and_the_same_way_every_time(self) -> None:
        first, second = _ai_match(), _ai_match()
        self.assertIn(first.outcome, (Outcome.SEAT_0_WON, Outcome.SEAT_1_WON))
        self.assertEqual(first, second)
```

- **IA contra IA:** dois jogos inteiros acabam com um vencedor, e o último estado é igual nos dois. Prova que a IA nunca encrava o jogo e que os erros vêm de um ciclo, não do acaso.
- **Lugares que não existem:** −1 e 2 dão erro.

## Números

Os dois jogos IA contra IA acabam aos 105 s de jogo, 5–2 para o lugar 0. A suite da IA corre em cerca de 0,3 s.

## Matéria usada

| Tópico | Slides | No teste |
|---|---|---|
| Command: os mesmos comandos do teclado | P4 pp.3–7 | só `Aim`, `Charge` e `Release` |
| NPC que joga com o que vê | P10 pp.4–5 | a IA só recebe o estado, e joga até ao fim |
| Game Loop | P4 p.24 | a IA joga dentro do `GameLoop`, como no jogo |
| Leis de Newton: atrito | P6 p.2 | a inversa do `stop_distance` |

## O que dizer na defesa

- "A IA testa-se nas contas e a jogar: a força é a inversa exata da travagem, a 1.ª bola para a 28 do bolim sem lhe tocar, e dois jogos IA contra IA acabam e saem iguais."

## Perguntas que o docente pode fazer

1. **Porque é que dois jogos IA contra IA saem iguais?** A física é determinista e os erros vêm de uma lista fixa. Se saíssem diferentes, havia acaso escondido.
2. **Porque não testam que a IA ganha a um jogador parado, como na Pinta?** Na petanca, um jogador parado nunca lança e a ronda fica à espera dele. Por isso testa-se a IA contra si própria.
3. **O que falta testar?** Que o erro de cada lançamento entra mesmo na jogada da IA: o teste dos erros só vê a lista.
