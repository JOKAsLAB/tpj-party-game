# `tests/test_petanque_state.py`

**Em resumo:** confirma que o estado da petanca passa para bytes e volta igual, com nenhuma bola e com todas, que tem sempre 110 bytes e cabe num datagrama, e que um estado impossível é recusado.

Os testes do estado da petanca (`party/minigames/petanque/state.py`, [explicação](../party/minigames/petanque/state.md)). Comando: `python -m unittest tests.test_petanque_state`, na raiz e com o `.venv` ativo. São 8 testes.

## O código, bloco a bloco

### Constantes e o estado de teste

**Problema:** um teste de "vai e volta" só apanha dois campos trocados se todos os números forem diferentes.

```python
MAX_UDP_PAYLOAD: int = 1472  # Ethernet MTU 1500 (P8 p.7) minus the IPv4 and UDP headers
PETANQUE_STATE_BYTES: int = 110  # 10 of header and 100 of body; changing the format changes this
PHASE_OFFSET: int = 10  # the phase's byte, right after the header
```

- **1472:** o máximo de dados num datagrama UDP sem partir o pacote: 1500 do MTU da Ethernet, menos 20 do IPv4 e 8 do UDP (P8 p.7).
- **110:** o tamanho esperado. Se alguém mudar o formato, este teste obriga a mudar o número de propósito.
- **`PHASE_OFFSET`:** a fase é o primeiro byte depois do cabeçalho; um teste estraga-o lá.

**Problema:** um estado sem zeros, para que um campo trocado ou perdido no caminho se note.

```python
    return PetanqueState(
        1234, PetanqueEvent.THROW | PetanqueEvent.LAND | PetanqueEvent.OUT, (3, 2), Outcome.PLAYING,
        Phase.MOVING, 1, -1.25, 0.5, (2, 1), JackState(410.5, 250.75, in_play), balls,
    )
```

- Todos os números diferentes, e reais que o `float` de 4 bytes guarda sem arredondar (−1,25, 0,5, 410,5).

### Os testes

**Problema:** provar que o formato não perde nada e não deixa passar lixo.

```python
    def test_survives_with_no_ball_and_with_every_ball(self) -> None:
        full = tuple(BallState(slot % 2, float(slot), 2.0 * slot, 3.0 * slot) for slot in range(MAX_BALLS))
```

- **Vai e volta:** `unpack(pack(estado))` é igual ao estado, com uma bola, com nenhuma e com as 6. Com 0 e 6 testam-se os dois extremos dos lugares vazios.
- **Bolim fora:** o booleano `in_play` falso sobrevive.
- **Todas as fases:** AIMING, MOVING e ROUND_OVER voltam iguais.
- **Tamanho fixo:** 110 bytes sem bolas e com uma; e 110 ≤ 1472.
- **Fase desconhecida:** com o byte da fase a 3, o `unpack` dá `ValueError`.
- **Estados impossíveis:** quem lança 2, carga 1,5 ou −0,1, 4 bolas por lançar ou −1, 7 bolas, uma bola do lugar 2 e uma bola debaixo do chão dão `ValueError`. Cada caso corre num `subTest`, que diz qual falhou.

**Problema:** os três bits de choque (#44) têm de passar pela rede. O cabeçalho recusa um bit que não esteja no `EVENT_BITS`, e o convidado deixava de receber estados com choques.

```python
    def test_the_hit_bits_survive(self) -> None:
        hits = PetanqueEvent.BALL_HIT | PetanqueEvent.JACK_HIT | PetanqueEvent.STONE_HIT
        state = replace(_state(), events=hits)
        self.assertEqual(PetanqueState.unpack(state.pack()).events, hits)
```

- **Os choques vão e voltam:** um estado com os três bits ligados sai do `unpack` com os mesmos três. Sem eles no `EVENT_BITS`, o `unpack` dava `ValueError`.

## Matéria usada

| Tópico | Slides | No teste |
|---|---|---|
| MTU e datagramas | P8 p.7 | o estado cabe em 1472 bytes |
| Protocolo binário | P8 | o vai e volta com `struct` |
| Máquina de estados (DFA) | P5 p.8 | as três fases sobrevivem; uma fase que não existe é recusada |

## O que dizer na defesa

- "O estado testa-se a ir e voltar dos bytes, com zero e com seis bolas, e com todos os números diferentes, para apanhar campos trocados. Tem sempre 110 bytes."

## Perguntas que o docente pode fazer

1. **Porque é que os números do teste são todos diferentes?** Se dois campos se trocassem ao empacotar, com números iguais o teste passava na mesma.
2. **Porque testar uma fase que não existe?** Um datagrama estragado ou de outra versão tem de ser recusado à entrada, e não rebentar a meio do desenho.
