# `tools/measure_paint_network.py`

**Em resumo:** mede quanto pesa a Pinta na rede. Joga uma partida inteira, IA contra IA, e conta o tamanho de cada pacote que o anfitrião mandaria, com o chão inteiro sempre e com só as casas que mudaram. Mede também quanto tempo cada lado gasta, e se o chão do convidado se aguenta quando se perdem pacotes.

Corre-se na raiz do repositório, com o `.venv` ativo: `python -m tools.measure_paint_network` (alguns segundos). Serviu para a #32: a issue pede pacotes abaixo dos 1500 bytes, medidos.

## O código, bloco a bloco

### A partida

**Problema:** medir os pacotes sem rede, com os estados de uma partida inteira, iguais em todas as corridas.

```python
def _match() -> list[PaintState]:
    loop: GameLoop[PaintState] = GameLoop(PaintSimulation(SEED), (PaintAI(0), PaintAI(1)), FixedStep())
    states = [loop.current]
    for _ in range(MATCH_TICKS - 1):
        loop.advance(TICK_NS)
        states.extend(loop.frame_states)
    return states
```

- Uma partida inteira na semente 5, com as duas IAs, pelo game loop verdadeiro. Guarda os 3600 estados, um por tick, que são os que o anfitrião mandaria, um por datagrama.

### Os tamanhos e os tempos

- **`_sizes`** passa os estados por um codec e devolve o tamanho de cada datagrama (com o byte do número da partida) e os microssegundos para escrever um. Mede os dois codecs: o `PackCodec` (o estado inteiro) e o `PaintCodec` (só as casas).
- **`_read_us`** mede o convidado a ler um datagrama do `PaintCodec`.
- **`_lossy`** perde 10% dos datagramas ao calhas, com semente fixa, e conta em quantos dos que chegam o chão do convidado é diferente do do anfitrião, e quantos seguidos.

## Números

Medido a 2026-12-01:

```text
A Pinta match, the AI against the AI, seed 5: 3600 states, one datagram each
  the whole state every tick   min  1468 B  mean  1468.0 B  max  1468 B    88.1 kB/s  write    7.1 us
  only the cells that changed  min   271 B  mean   299.6 B  max  1469 B    18.0 kB/s  write   13.9 us
  keyframes every 60 ticks; largest datagram 1469 of 1472 bytes
  the guest reads one in 61.6 us
With 10% lost: 3246 arrived; the guest's floor differed on 0 of them, at most 0 in a row
```

- **5 vezes menos:** 300 bytes por pacote em média, contra 1468, e 18 kB/s contra 88.
- **Abaixo do MTU:** o maior tem 1469 bytes (um keyframe), abaixo dos 1472 que cabem num pacote de Ethernet sem se partir (P8 p.7).
- **As perdas:** com 10% perdidos, o chão do convidado esteve sempre certo. Numa corrida à parte, com 30% e com 50%, também.
- **O custo:** o anfitrião gasta o dobro a escrever (14 µs, porque compara os chãos e junta as casas), e o convidado 62 µs a ler, sobretudo no `unpack` do estado. Os dois cabem com folga num tick de 16,7 ms.

## Matéria usada

| Tópico | Slides | No código |
|---|---|---|
| Diferenças | P8 p.20 | os dois codecs medidos lado a lado |
| MTU | P8 p.7 | o maior datagrama, contra os 1472 |
| UDP perde pacotes | P8 p.11 | `_lossy` |

Fora dos slides: as perdas simuladas com semente fixa.

## O que dizer na defesa

- "Medimos a Pinta na rede: só com as casas que mudaram, cada pacote tem 300 bytes em média, em vez de 1468, e nenhum passa os 1472 bytes que cabem num pacote de Ethernet. Mesmo com metade dos pacotes perdidos, o chão do convidado fica certo."

## Perguntas que o docente pode fazer

1. **Porque medem com uma partida IA contra IA?** Porque é uma partida inteira, com tinta a cair o tempo todo, sempre igual de uma corrida para a outra. Uma partida a sério pinta parecido.
2. **E com perdas reais, numa rede verdadeira?** Isto simula perdas ao calhas, que é o que o UDP faz. O ensaio nos dois PCs (#23) é que mede uma rede verdadeira.
