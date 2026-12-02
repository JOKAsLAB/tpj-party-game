# `tests/test_petanque_undo.py`

**Em resumo:** confirma que, na petanca contra a IA, desfazer o último lançamento põe o campo exatamente como estava antes dele, com a resposta da IA também desfeita. Confirma também que o desfazer não faz nada quando não deve: sem lançamento do jogador, com uma bola a rolar, pelo lugar errado, em rede, ou depois de a ronda acabar. E que a IA larga a carga se lhe tirarem a vez a meio.

Os testes do desfazer de `party/minigames/petanque/simulation.py` ([explicação](../party/minigames/petanque/simulation.md)) e da `PetanqueAI` depois de um desfazer ([explicação](../party/minigames/petanque/ai.md)). Comando: `python -m unittest tests.test_petanque_undo`, na raiz e com o `.venv` ativo. São 11 testes.

## O código, bloco a bloco

### `Undoing`: uma partida às mãos

**Problema:** para testar o desfazer é preciso lançar, esperar que tudo pare e pedir para desfazer, tick a tick, como o teclado e a IA o fariam.

```python
    def throw(self, charge_ticks: int = CHARGE_TICKS) -> PetanqueState:
        seat = self.state.thrower
        for _ in range(charge_ticks):
            self.step(self._for(seat, PlayerIntent(charging=True)))
        self.step(self._for(seat, PlayerIntent(released=True)))
        ...
    def undo(self, seat: int) -> PetanqueState:
        return self.step(self._for(seat, PlayerIntent(undo=True)))
```

- **`throw`** carrega 30 ticks pelo lugar que lança, larga, e corre os ticks até tudo parar.
- **`undo`** dá um tick com a intenção `undo` do lugar pedido, como o comando `Undo` a deixa.
- O bolim fica num sítio sem pedras perto.

### `UndoTest`: o campo volta atrás

```python
        before: Table = match.simulation.table()
        match.throw()
        self.assertEqual(match.state.thrower, 1)
        state = match.undo(0)
        self.assertEqual(match.simulation.table(), before)
        self.assertIn(PetanqueEvent.UNDO, state.events)
```

- **Exatamente como antes:** a mesa inteira (bolim, bolas, quem lança, a mira, as bolas que faltam, quem começou) é igual à de antes do lançamento, e o estado leva o evento `UNDO`.
- **A resposta da IA vai também:** depois do lançamento do lugar 0 e da resposta do lugar 1, desfazer volta a antes do lançamento do lugar 0.
- **Só o último:** com dois lançamentos seguidos do lugar 0 na ronda (o lugar 1 falhou e acabou as bolas), desfazer volta só ao segundo.
- **Quando não faz nada:**
  - sem lançamento do jogador nesta ronda (a mesa fica igual, e não há evento);
  - com uma bola a rolar (o pedido é ignorado, e a bola continua);
  - pelo lugar da IA, ou numa simulação sem `undo_seat` (como em rede);
  - depois de a ronda acabar: a ronda nova não desfaz a anterior.
- Um `undo_seat` que não existe é recusado.

### `KeyboardUndoTest`: do U ao campo

- O caminho completo: o teclado carrega o Espaço, larga, e a bola para. O U dá um `Undo`, e no tick seguinte o campo não tem bolas e lança outra vez o lugar 0. Passa pelo teclado, pela fila, pelo `execute` e pelo `_undo`.

### `AiAfterUndoTest`: a IA larga a carga

- **A vez tirada a meio:** a IA começou a carregar, e o estado seguinte já é a vez do jogador (ele desfez). A IA manda um `Neutral` uma vez, e depois nada.
- **A vez acaba com o seu lançamento:** depois do `Release`, a fase passa a MOVING e a IA não manda mais nada.
- O bolim fica a direito, para o NPC simples carregar sem ter de rodar.

## Matéria usada

| Tópico | Slides | No teste |
|---|---|---|
| Command: desfazer | P4 p.7 | `UndoTest`, `KeyboardUndoTest` |
| Command: o pedido como objeto | P4 pp.3–4 | o U vira um `Undo` que chega ao minijogo |

## O que dizer na defesa

- "Testamos o desfazer comparando a mesa inteira antes do lançamento e depois de desfazer: são iguais. E testamos todos os casos em que não deve fazer nada, incluindo depois de a ronda dar os pontos."

## Perguntas que o docente pode fazer

1. **Como sabem que desfazer repõe tudo?** Comparam a `Table` inteira, que tem o bolim, as bolas, quem lança, a mira, as bolas que faltam e quem começou, antes e depois.
2. **Porque é que o desfazer é ignorado com uma bola a rolar?** Porque a mesa só se guarda com tudo parado. A meio de um lançamento não há mesa para repor, e o jogador espera que pare.
