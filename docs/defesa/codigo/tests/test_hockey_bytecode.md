# `tests/test_hockey_bytecode.py`

**Em resumo:** estes testes verificam a pequena máquina que corre os efeitos dos power-ups: que um programa escrito com nomes vira os números certos, que cada maneira de escrever um programa errado é recusada logo, e que um programa a correr lê e muda o jogo como deve. O "jogo" aqui é um objeto falso que só regista o que lhe pedem.

Os testes de `party/minigames/hockey/bytecode.py`. Comando: `python -m unittest tests.test_hockey_bytecode`, na raiz e com o `.venv` ativo ([bases: Testes com unittest](../../bases.md#testes-com-unittest)). São 4 testes, sem pygame e sem a simulação do hóquei.

## O código, bloco a bloco

### Programas e o jogo a fingir

**Problema:** testar a VM sem um jogo inteiro, e ver exatamente o que um programa pediu.

```python
BOOST: list[Any] = ["PUCK_VX", ["PUSH", 1.5], "MUL", "PUCK_VY", ["PUSH", 1.5], "MUL", "SET_PUCK_VELOCITY"]
SLOW_RIVAL: list[Any] = ["RIVAL", ["PUSH", 0.25], ["PUSH", 3], "SET_PADDLE_SPEED"]


class RecordingTarget:
    """Stands in for the hockey match: answers the queries and writes down the changes."""

    def __init__(self) -> None:
        self.velocity: tuple[float, float] = (100.0, -40.0)
        self.paddle_speeds: list[tuple[int, float, float]] = []

    def puck_vx(self) -> float:
        return self.velocity[0]

    def puck_vy(self) -> float:
        return self.velocity[1]

    def set_puck_velocity(self, vx: float, vy: float) -> None:
        self.velocity = (vx, vy)

    def hitter(self) -> int:
        return 0

    def rival(self) -> int:
        return 1

    def set_paddle_speed(self, player: int, scale: float, seconds: float) -> None:
        self.paddle_speeds.append((player, scale, seconds))
```

- Dois programas iguais aos do jogo: o `boost` e um que abranda o adversário.
- `RecordingTarget` cumpre o `PowerUpTarget` sem herdar dele (é um `Protocol`): tem os seis métodos. O disco vai a (100, −40); quem bateu é o jogador 0 e o adversário o 1. As mudanças ficam guardadas para o teste as ver. É um **duplo de teste**: um objeto que faz o papel de outro, mais simples.

### O montador

**Problema:** confirmar a tradução para números e cada recusa.

```python
    def test_names_become_codes_and_literals_follow_push(self) -> None:
        code = assemble(["HITTER", ["PUSH", 1.5], ["PUSH", 5], "SET_PADDLE_SPEED"])
        self.assertEqual(code, (Op.HITTER, Op.PUSH, 1.5, Op.PUSH, 5.0, Op.SET_PADDLE_SPEED))

    def test_programs_that_would_go_wrong_are_refused_when_they_load(self) -> None:
        bad = {
            "unknown instruction": ["JUMP"],
            "push without a number": ["PUSH"],
            "number on an instruction that takes none": [["MUL", 2]],
            "stack runs dry": [["PUSH", 2], "MUL"],
            "values left over": [["PUSH", 2]],
        }
        for name, source in bad.items():
            with self.subTest(name), self.assertRaises(ValueError):
                assemble(source)
```

- Cada instrução vira o seu número e cada `PUSH` é seguido do seu valor. Como `Op` é um `IntEnum`, `Op.HITTER` é igual ao número 6, e a comparação com o tuplo funciona.
- Os cinco programas errados: uma instrução que não existe, um `PUSH` sem número, um número numa instrução que não o leva, um `MUL` com só um valor na pilha (a pilha fica vazia) e um `PUSH` que nunca é usado (sobra um valor). Todos dão `ValueError` ao montar.

### A VM a correr

**Problema:** confirmar que as perguntas leem o jogo, a aritmética está certa e as ordens chegam ao jogo com os valores pela ordem certa.

```python
    def test_a_program_reads_the_puck_and_writes_it_back(self) -> None:
        target = RecordingTarget()
        run(assemble(BOOST), target)
        self.assertEqual(target.velocity, (150.0, -60.0))

    def test_a_program_can_aim_at_the_rival_paddle(self) -> None:
        target = RecordingTarget()
        run(assemble(SLOW_RIVAL), target)
        self.assertEqual(target.paddle_speeds, [(1, 0.25, 3.0)])
```

- O `boost` lê (100, −40), multiplica cada eixo por 1,5 e escreve (150, −60). É a tabela passo a passo do `bytecode.md`.
- O segundo programa pede ao jogo para pôr o jogador 1 (o adversário) a 0,25 da velocidade durante 3 s. O teste confirma que os três valores saem da pilha pela ordem certa: o jogador, a escala e os segundos.

## O que dizer na defesa

- "A VM testa-se sozinha, com um jogo a fingir que regista o que o programa pede. E cada maneira de escrever um programa errado tem um teste que espera a recusa ao montar."

## Perguntas que o docente pode fazer

1. **Como testam a VM sem o jogo?** Com um objeto que cumpre o mesmo contrato (`PowerUpTarget`) e só regista os pedidos. A VM não sabe a diferença.
2. **Que erros de programa apanham ao carregar?** Instrução desconhecida, `PUSH` sem número, número numa instrução sem números, pilha que fica vazia e valores que sobram.
