# `tests/test_paint_state.py`

**Em resumo:** confirma que a fotografia da Pinta vai para bytes e volta igual, que cabe num datagrama, e que um estado impossível (bolas ou gotas a mais, tinta que não existe, chão do tamanho errado, NaN) dá erro.

Os testes do estado da Pinta (`party/minigames/paint/state.py`, [explicação](../party/minigames/paint/state.md)). Comando: `python -m unittest tests.test_paint_state`, na raiz e com o `.venv` ativo. São 19 testes.

## O código, bloco a bloco

### O estado de exemplo

**Problema:** para provar que o estado vai e volta igual, cada campo tem de ter um valor diferente, senão dois campos trocados no `pack` passavam sem ninguém dar por isso.

```python
def _state(
    balls: tuple[BallState, ...] = (BallState(1, 300.5, 200.25, 40.0, 2),),
    floor: bytes | None = None,
    drops: tuple[DropState, ...] = (DropState(0, 412, 98, 7),),
) -> PaintState:
    """Every number different, so that two swapped fields give a different state."""
```

- Todos os números são diferentes, para que dois campos trocados no `pack` deem um estado diferente e o teste de ida e volta falhe. O chão tem uma casa de cada tinta, nas duas pontas. Há uma bola e uma gota, e os eventos ligados são os três (`SHOT`, `SPLAT` e `DRIP`).

### Ida e volta e tamanho

**Problema:** o estado tem de sobreviver à viagem em bytes, vazio ou cheio, e o pacote tem de caber num só datagrama, senão a rede perde-o.

```python
    def test_survives_pack_and_unpack(self) -> None:
        state = _state()
        self.assertEqual(PaintState.unpack(state.pack()), state)

    def test_survives_with_no_ball_and_with_every_ball(self) -> None:
        full = tuple(BallState(slot % 2, float(slot), 2.0 * slot, 3.0 * slot) for slot in range(MAX_BALLS))
        for balls in ((), full):
            with self.subTest(balls=len(balls)):
                state = _state(balls)
                self.assertEqual(PaintState.unpack(state.pack()), state)

    def test_survives_with_no_drop_and_with_every_drop(self) -> None:
        full = tuple(DropState(slot % 2, 800 - slot, 600 - slot, slot) for slot in range(MAX_DROPS))
        for drops in ((), full):
            with self.subTest(drops=len(drops)):
                state = _state(drops=drops)
                self.assertEqual(PaintState.unpack(state.pack()), state)

    def test_size_is_known_and_fits_one_datagram(self) -> None:
        packed = _state().pack()
        self.assertEqual(len(packed), PAINT_STATE_BYTES)
        self.assertEqual(PaintState.packed_size(), PAINT_STATE_BYTES)
        self.assertLess(len(packed), MAX_UDP_PAYLOAD)
```

- **Ida e volta:** `pack` e depois `unpack` dá o mesmo estado, com uma bola, sem nenhuma e com as 8; e com uma gota, sem nenhuma e com as 18. As 18 gotas usam valores perto dos limites da arena (800 e 600), para provar que os inteiros de 2 bytes chegam.
- **Tamanho:** 1467 bytes (1351 antes das gotas, 1460 antes dos tipos de disparo, 1463 antes da semente), abaixo dos 1472 de um datagrama sem fragmentar (MTU de 1500, P8 p.7). Mudar o formato obriga a mudar este número, de propósito. O `packed_size` tem de dar o mesmo número sem fazer nenhum estado, porque o `unpack` e o codec o usam para saber o tamanho.

### O marcador e a tinta

- `test_the_score_is_a_share_of_the_floor`: o `SCORE_KIND` é `PERCENT`, e 101% dá erro.
- `test_there_is_one_shared_ink_per_byte_of_the_floor`: a tabela `INKS` tem um `Ink` por byte, com o dono certo (nenhum, lugar 0, lugar 1), e a mesma tinta é sempre o mesmo objeto (Flyweight, P4 pp.8–11). Escrito antes do código, falhava no import.
- `test_each_seat_has_its_own_paint`: limpo, lugar 0 e lugar 1 são três bytes diferentes.

### Erros

- **A semente:** o estado de exemplo leva a semente 4 000 000 000, perto do máximo, para provar que os 4 bytes sem sinal chegam; a 0 e a 2³²−1 também vão e voltam iguais; −1 e 2³² são recusadas.
- **Sem marca no chão:** o estado vai e volta igual com `pickup=None` (o tipo 255 no datagrama).
- **Um tipo de disparo que não existe** (o 3) é recusado num jogador, numa bola e numa marca.
- **Bolas a mais** (9) e **bolas de um lugar que não existe** (−1 e 2). O mesmo para as gotas: 19, e lugares −1 e 2.
- **Chão** com 1199 casas, ou com uma tinta 3.
- **Pela rede:** o último byte do datagrama, que é a última casa, mudado para 3; e um NaN no x do primeiro jogador. Os dois dão `ValueError` no `unpack`.
- **Eventos:** cada evento da Pinta tem o seu bit no `EVENT_BITS`.

## Matéria usada

| Tópico | Slides | No código |
|---|---|---|
| Protocolo binário | P8 p.20 | ida e volta pelo `pack` e `unpack` |
| MTU | P8 p.7 | 1467 < 1472 |

## O que dizer na defesa

- "Os testes do estado da Pinta provam que vai e volta pela rede igual, que cabe num datagrama, e que um pacote estragado, com uma tinta que não existe ou um NaN, é recusado."

## Perguntas que o docente pode fazer

1. **Porque testam com todos os números diferentes?** Se o `pack` trocasse dois campos, um estado com números iguais voltava igual na mesma. Com números diferentes, a troca nota-se.
2. **Porque é que o tamanho está escrito no teste?** Para uma mudança no formato não passar sem ninguém dar por isso: o estado tem de continuar a caber num datagrama.
3. **O tamanho passou de 1351 para 1460. Isso não é enfraquecer o teste?** Não: o teste continua a exigir o número exato e a confirmar que cabe num datagrama. Mudou o formato (as 18 gotas, 109 bytes), e o comentário do número diz que é isso que o obriga a mudar.
