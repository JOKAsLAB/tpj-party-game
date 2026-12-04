# `tests/test_petanque_room.py`

**Em resumo:** confirma as duas pontas do lançamento por TCP da petanca em rede. No anfitrião, o lugar do convidado não lança com o `Release`, e lança com o que chega do lobby, com essa mira e essa força. Um lançamento fora de vez é deitado fora. No convidado, o `ThrowSender` manda o lançamento uma vez, com o que o ecrã mostra, e só na sua vez.

Os testes do `ThrowSender` (`party/minigames/petanque/room.py`, [explicação](../party/minigames/petanque/room.md)) e do lugar remoto da simulação ([explicação](../party/minigames/petanque/simulation.md)). Comando: `python -m unittest tests.test_petanque_room`, na raiz e com o `.venv` ativo. São 9 testes.

## O código, bloco a bloco

### `_guests_turn`: chegar à vez do convidado

- Uma petanca de anfitrião, com o lugar 1 remoto e uma `ThrowInbox` ([`lobby.md`](../party/net/lobby.md)). O lugar 0 carrega 30 ticks e lança; quando tudo para, a vez é do convidado.

### `RemoteSeatTest`: o anfitrião

**Problema:** no anfitrião, o lugar do convidado não pode lançar com as teclas locais, só com o lançamento que chega pela rede, senão a bola saía sem a mira e a força que o convidado escolheu.

```python
        inbox.put(AIM, CHARGE)
        state = simulation.update(tick, IDLE, TICK_SECONDS)
        self.assertIs(state.phase, Phase.MOVING)
        ball = state.balls[-1]
        self.assertEqual(ball.seat, GUEST)
        self.assertEqual(state.aim, AIM)
```

- **Um lançamento da caixa sai** no tick seguinte, com a mira dada, e cai à distância da carga dada (`throw_range`), com a folga de um tick de voo.
- **O `Release` do lugar remoto** larga a carga e não lança: a bola tem de vir pela caixa.
- **Uma mira para lá do limite** fica no limite, como ao rodar.
- **Fora de vez, é deitado fora:** um lançamento que chega quando lança o lugar 0 não fica à espera. Se ficasse, saía sozinho no início da vez seguinte do convidado.
- **O lugar local** continua a lançar com o `Release`.
- Um lugar remoto sem caixa, uma caixa sem lugar, ou um lugar que não existe, são recusados.

### `ThrowSenderTest`: o convidado

- Um teclado de mentira (`Scripted`) dá os comandos de cada tick.
- **Todos os comandos passam**, e o `Release` na sua vez manda `(mira, carga)` do estado.
- **Um lançamento por vez:** um segundo `Release` com o estado ainda na vez não manda outro; depois de o estado mostrar a bola a rolar, a vez seguinte volta a mandar.
- **Fora da sua vez** não manda nada.

## O que dizer na defesa

- "Testamos as duas pontas do TCP da petanca: o anfitrião lança exatamente o que chegou, e só na vez certa; o convidado manda uma vez, com o que vê."

## Perguntas que o docente pode fazer

1. **Porque é que um lançamento fora de vez se deita fora?** Porque ficaria na caixa e sairia sozinho na vez seguinte do convidado, sem ele carregar em nada.
