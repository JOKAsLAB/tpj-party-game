# `tests/test_paint_state.py`

**Em resumo:** confirma que a fotografia da Pinta vai para bytes e volta igual, que cabe num datagrama, e que um estado impossível (bolas a mais, tinta que não existe, chão do tamanho errado, NaN) dá erro.

Os testes do estado da Pinta (`party/minigames/paint/state.py`, [explicação](../party/minigames/paint/state.md)). Comando: `python -m unittest tests.test_paint_state`, na raiz e com o `.venv` ativo. São 11 testes.

## O código, bloco a bloco

### O estado de exemplo

```python
def _state(
    balls: tuple[BallState, ...] = (BallState(1, 300.5, 200.25, 40.0),), floor: bytes | None = None
) -> PaintState:
    """Every number different, so that two swapped fields give a different state."""
```

- Todos os números são diferentes, para que dois campos trocados no `pack` deem um estado diferente e o teste de ida e volta falhe. O chão tem uma casa de cada tinta, nas duas pontas.

### Ida e volta e tamanho

```python
    def test_survives_pack_and_unpack(self) -> None:
        state = _state()
        self.assertEqual(PaintState.unpack(state.pack()), state)

    def test_survives_with_no_ball_and_with_every_ball(self) -> None: ...

    def test_size_is_known_and_fits_one_datagram(self) -> None:
        packed = _state().pack()
        self.assertEqual(len(packed), PAINT_STATE_BYTES)
        self.assertLess(len(packed), MAX_UDP_PAYLOAD)
```

- **Ida e volta:** `pack` e depois `unpack` dá o mesmo estado, com uma bola, sem nenhuma e com as 8.
- **Tamanho:** 1351 bytes, abaixo dos 1472 de um datagrama sem fragmentar (MTU de 1500, P8 p.7). Mudar o formato obriga a mudar este número, de propósito.

### O marcador e a tinta

- `test_the_score_is_a_share_of_the_floor`: o `SCORE_KIND` é `PERCENT`, e 101% dá erro.
- `test_each_seat_has_its_own_paint`: limpo, lugar 0 e lugar 1 são três bytes diferentes.

### Erros

- **Bolas a mais** (9) e **bolas de um lugar que não existe** (−1 e 2).
- **Chão** com 1199 casas, ou com uma tinta 3.
- **Pela rede:** o último byte do datagrama, que é a última casa, mudado para 3; e um NaN no x do primeiro jogador. Os dois dão `ValueError` no `unpack`.
- **Eventos:** cada evento da Pinta tem o seu bit no `EVENT_BITS`.

## Matéria usada

| Tópico | Slides | No código |
|---|---|---|
| Protocolo binário | P8 p.20 | ida e volta pelo `pack` e `unpack` |
| MTU | P8 p.7 | 1351 < 1472 |

## O que dizer na defesa

- "Os testes do estado da Pinta provam que vai e volta pela rede igual, que cabe num datagrama, e que um pacote estragado, com uma tinta que não existe ou um NaN, é recusado."

## Perguntas que o docente pode fazer

1. **Porque testam com todos os números diferentes?** Se o `pack` trocasse dois campos, um estado com números iguais voltava igual na mesma. Com números diferentes, a troca nota-se.
2. **Porque é que o tamanho está escrito no teste?** Para uma mudança no formato não passar sem ninguém dar por isso: o estado tem de continuar a caber num datagrama.
