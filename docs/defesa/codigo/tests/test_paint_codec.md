# `tests/test_paint_codec.py`

**Em resumo:** confirma que o codec da Pinta entrega o mesmo estado do outro lado, que o primeiro pacote e um em cada 60 levam o chão inteiro e os outros só as casas, que nenhum pacote passa o tamanho de um datagrama, que perder pacotes não estraga o chão e que um pacote atrasado não desfaz tinta mais nova.

Os testes do codec (`party/minigames/paint/codec.py`, [explicação](../party/minigames/paint/codec.md)). Comando: `python -m unittest tests.test_paint_codec`, na raiz e com o `.venv` ativo. São 8 testes. Foram escritos antes do módulo, e falhavam no import.

## O código, bloco a bloco

### `_states`: estados como o anfitrião os mandaria

**Problema:** o codec só se testa com estados que mudam de tick para tick, e em vez de jogar uma partida, que era lento, o teste pinta umas poucas casas por tick, sempre as mesmas.

```python
def _states(ticks: int, painted_per_tick: int = 3) -> list[PaintState]:
    state = PaintSimulation(5).initial_state()
    floor = bytearray(state.floor)
    states = [state]
    for tick in range(1, ticks + 1):
        for k in range(painted_per_tick):
            cell = (tick * 37 + k * 11) % CELLS
            floor[cell] = paint_of((tick + k) % 2)
        states.append(replace(state, tick=tick, floor=bytes(floor)))
    return states
```

- Uma fila de estados a partir do tick 0, com algumas casas pintadas em cada tick, espalhadas pelo chão e às vezes por cima umas das outras. É o que o codec do anfitrião recebe, sem precisar de jogar uma partida.

### Os testes

- **Vai e volta igual:** três segundos de estados, um a um; o convidado devolve cada estado como o `pack` o deixa (os números vão em `float32`, como em todos os estados pela rede).
- **O chão inteiro no primeiro e a cada 60:** o tamanho do primeiro, do 60.º e do 120.º é o mesmo, o do chão inteiro; os outros têm menos de metade.
- **Nunca passa o datagrama:** com 40 casas por tick, muito mais do que uma partida pinta, nenhum conteúdo passa o `MAX_PAYLOAD`.
- **Perder pacotes não estraga:** perdem-se 30% ao calhas (com semente fixa), nunca mais de 7 seguidos (o tick múltiplo de 8 chega sempre); em todos os que chegam, o chão do convidado é o do anfitrião.
- **Depois de uma perda longa, o keyframe repõe:** perdem-se quase todos os ticks de 1 a 59; a partir do tick 60, o do chão inteiro, o chão do convidado volta a estar certo.
- **Um atrasado não desfaz:** o do tick 8 chega antes do do tick 7; o 7 lê-se na mesma (o estado é o do tick 7), e o chão do tick 9 continua certo.
- **Um conteúdo estragado é recusado:** vazio, cortado, ou com um tipo que não existe, dá `ValueError`.
- **O `PackCodec`** é o estado como o `pack` o escreve, nos dois sentidos.

## Matéria usada

| Tópico | Slides | No teste |
|---|---|---|
| Diferenças | P8 p.20 | os pacotes sem o chão inteiro são menos de metade |
| MTU | P8 p.7 | nenhum passa o `MAX_PAYLOAD` |
| UDP perde e troca a ordem | P8 p.11 | as perdas ao calhas, a perda longa, o atrasado |

## O que dizer na defesa

- "Os testes do codec fazem ao UDP o que ele faz na rede: perdem pacotes ao calhas, perdem muitos seguidos e trocam a ordem. Em todos, o chão do convidado fica igual ao do anfitrião, ou volta a ficar no chão inteiro seguinte."

## Perguntas que o docente pode fazer

1. **Porque é que o teste das perdas nunca perde 8 seguidos?** Porque cada casa vai em 8 pacotes: com 7 perdidos seguidos, o 8.º ainda a traz. Perder 8 é o caso da perda longa, que tem o seu teste.
2. **Porque é que o teste compara com o estado depois do `pack`?** Porque os números vão em `float32`, com menos casas decimais do que um `float` do Python. Comparar com o estado de antes falhava por causa de arredondamentos, e não do codec.
