# `tests/test_commands.py`

**Em resumo:** estes testes verificam os comandos do jogo, as mensagens curtas que dizem «anda», «carrega» ou «lança». Cada comando tem de chegar igual depois de passar a bytes e voltar, os dados estragados têm de ser recusados, e cada comando só pode mudar o que lhe toca na intenção do jogador.

Os testes dos comandos (`party/core/commands.py`). Correm com `unittest`, sem pygame: na raiz do repositório, com o `.venv` ativo, `python -m unittest tests.test_commands`. São 12 testes, em duas classes: `PackTest` (os bytes) e `ExecuteTest` (o que os comandos fazem à intenção).

## O código, bloco a bloco

### Importações

**Problema:** os testes precisam de ir buscar os comandos, a intenção e o maior tick, e só podem usar o que o módulo mostra a quem está de fora.

```python
import math
import unittest

from party.core.commands import (
    COMMAND_TYPES,
    Aim,
    Charge,
    Command,
    Move,
    Neutral,
    PlayerIntent,
    Release,
    Undo,
    unpack_command,
)
from party.core.state import MAX_TICK
```

- `unittest` é o módulo de testes da biblioteca padrão, a regra do `CLAUDE.md`. Cada método que começa por `test_` é um teste.
- `math` dá o `isclose`, para comparar floats com tolerância; `MAX_TICK` é o maior tick que cabe em 4 bytes.
- Os testes importam só o que o módulo deixa usar de fora: nada com `_` à frente.

### Ida e volta de cada comando

**Problema:** os comandos viajam em bytes pela rede, e se algum mudasse ao ser empacotado e desempacotado, o outro PC jogava outra coisa.

```python
    def test_every_command_survives_pack_and_unpack(self) -> None:
        commands: list[Command] = [
            Move(7, -1.0, 0.5), Aim(8, 0.25), Charge(9), Release(10), Neutral(11), Undo(12),
        ]
        for command in commands:
            with self.subTest(command=command):
                packed = command.pack()
                decoded, end = unpack_command(packed)
                self.assertEqual(decoded, command)
                self.assertEqual(end, len(packed))
```

- Empacota e desempacota cada tipo, e o resultado tem de ser igual ao original. Os valores (-1.0, 0.5, 0.25) são exatos em `float32`, por isso a comparação pode ser exata.
- `end == len(packed)` confirma que se leu o comando todo, nem mais nem menos.
- `subTest` faz cada comando contar como um caso à parte: se o `Aim` falhar, o relatório diz que foi o `Aim`, e os outros correm na mesma.

### Valores que o `float32` não guarda exatos

**Problema:** os eixos viajam como `float32`, que não guarda todos os números exatos, e o comando que chega fica um pouco diferente do que partiu; o teste mede essa diferença em vez de a esconder.

```python
    def test_axes_cross_the_network_as_float32(self) -> None:
        decoded, _ = unpack_command(Move(5, 0.1, -0.3).pack())
        assert isinstance(decoded, Move)
        self.assertNotEqual(decoded.x, 0.1)
        self.assertTrue(math.isclose(decoded.x, 0.1, rel_tol=1e-6))
        self.assertTrue(math.isclose(decoded.y, -0.3, rel_tol=1e-6))
```

- 0.1 e -0.3 não têm escrita exata em binário. O teste diz as duas coisas de uma vez: o valor muda ao passar pela rede (`assertNotEqual`) e fica a menos de um milionésimo do original (`isclose`). Assim fica escrito que o comando que chega não é igual ao que partiu.
- O `assert isinstance` diz ao verificador de tipos que o comando lido é um `Move`, para o `decoded.x` ser válido.

### Vários comandos seguidos

**Problema:** vários comandos chegam colados num só datagrama, e o leitor tem de saber onde acaba um e começa o seguinte.

```python
    def test_commands_read_back_to_back(self) -> None:
        commands: list[Command] = [Move(1, 1.0, 0.0), Charge(1), Aim(2, -0.5)]
        data = b"".join(command.pack() for command in commands)
        offset = 0
        decoded: list[Command] = []
        while offset < len(data):
            command, offset = unpack_command(data, offset)
            decoded.append(command)
        self.assertEqual(decoded, commands)
```

- É o caso do M2: vários comandos num só datagrama, colados uns aos outros. O ciclo lê um de cada vez, e o `offset` devolvido diz onde começa o seguinte. Mistura tamanhos diferentes (13, 5 e 9 bytes) para provar que o tipo chega para saber o tamanho.

### Os erros

**Problema:** dados estragados vindos da rede, como um tipo desconhecido, bytes cortados ou um eixo fora do intervalo, não podem passar sem aviso para o jogo.

```python
    def test_type_ids_are_unique(self) -> None:
        type_ids = [command.TYPE_ID for command in COMMAND_TYPES]
        self.assertEqual(len(type_ids), len(set(type_ids)))

    def test_unknown_type_id_is_rejected(self) -> None:
        with self.assertRaises(ValueError):
            unpack_command(bytes([99, 0, 0, 0, 0]))

    def test_truncated_data_is_rejected(self) -> None:
        packed = Move(3, 0.5, 0.5).pack()
        for size in (2, len(packed) - 1):
            with self.subTest(size=size), self.assertRaises(ValueError):
                unpack_command(packed[:size])

    def test_negative_offset_is_rejected(self) -> None:
        packed = Move(3, 0.5, 0.5).pack()
        with self.assertRaises(ValueError):
            unpack_command(packed, -len(packed))

    def test_tick_outside_four_bytes_is_rejected(self) -> None:
        for tick in (-1, MAX_TICK + 1):
            with self.subTest(tick=tick):
                with self.assertRaises(ValueError):
                    Charge(tick)
                with self.assertRaises(ValueError):
                    Move(tick, 0.0, 0.0)

    def test_axis_outside_range_is_rejected(self) -> None:
        for bad in (1.5, -1.01, float("nan")):
            with self.subTest(bad=bad):
                with self.assertRaises(ValueError):
                    Move(0, bad, 0.0)
                with self.assertRaises(ValueError):
                    Aim(0, bad)
```

- **Ids únicos**: um `set` não tem repetidos, por isso, se os tamanhos diferem, há dois comandos com o mesmo id. Sem este teste, o dicionário do módulo guardava só um deles, sem aviso.
- **Tipo desconhecido**: 5 bytes, o tamanho exato do cabeçalho, com o tipo 99. Tem de dar `ValueError`, e não ser ignorado.
- **Dados cortados**: 2 bytes cortam o cabeçalho e 12 cortam o corpo do `Move`; são os dois caminhos de erro de tamanho do `unpack_command`.
- **Offset negativo**: com -13, sem a verificação, o Python lia a partir do fim e devolvia o fim em 0, e um ciclo de leitura nunca avançava.
- **Tick fora dos 4 bytes**: -1 e 2³². O `Charge`, que não tem campos, e o `Move`, que tem, passam ambos pela verificação da base.
- **Eixos inválidos**: um pouco acima de 1, um pouco abaixo de -1 e NaN. O NaN é o caso que uma comparação mal escrita deixava passar (ver `commands.md`).
- `assertRaises` como `with` passa se o bloco lançar aquela exceção e falha se não lançar nenhuma.

### O que os comandos fazem

**Problema:** cada comando tem de mudar só os campos da intenção que lhe dizem respeito, e o `Neutral` tem de a deixar vazia.

```python
    def test_move_and_aim_write_only_their_fields(self) -> None:
        intent = PlayerIntent()
        Move(0, 0.5, -1.0).execute(intent)
        Aim(0, 1.0).execute(intent)
        self.assertEqual(intent, PlayerIntent(move_x=0.5, move_y=-1.0, turn=1.0))

    def test_release_ends_the_charge_until_edges_clear(self) -> None:
        intent = PlayerIntent()
        Charge(0).execute(intent)
        self.assertTrue(intent.charging)
        Release(1).execute(intent)
        self.assertFalse(intent.charging)
        self.assertTrue(intent.released)
        intent.clear_edges()
        self.assertFalse(intent.released)

    def test_neutral_drops_everything_without_a_shot(self) -> None:
        intent = PlayerIntent()
        Move(0, 1.0, -1.0).execute(intent)
        Aim(0, -1.0).execute(intent)
        Release(0).execute(intent)
        Charge(1).execute(intent)
        Undo(1).execute(intent)
        Neutral(2).execute(intent)
        self.assertEqual(intent, PlayerIntent())

    def test_undo_lasts_until_edges_clear_and_touches_nothing_else(self) -> None:
        intent = PlayerIntent()
        Charge(0).execute(intent)
        Undo(1).execute(intent)
        self.assertEqual(intent, PlayerIntent(charging=True, undo=True))
        intent.clear_edges()
        self.assertEqual(intent, PlayerIntent(charging=True))
```

- O primeiro compara a intenção inteira com a esperada: se o `Move` mexesse no `turn` por engano, a comparação falhava. Por isso diz "only their fields".
- O segundo percorre o disparo todo: carregar, soltar, e o `clear_edges` a apagar o evento de um tick.
- O terceiro liga primeiro os seis campos (o `Release` seguido do `Charge` deixa `released` e `charging` ligados ao mesmo tempo, e o `Undo` liga o `undo`) e depois manda o `Neutral`. A intenção tem de ficar igual a uma nova: nada a andar, nada a carregar e nenhum disparo pendente. Comparar com `PlayerIntent()` apanha um campo novo que o `reset` se esqueça de repor.
- O quarto (#38): o `Undo` liga só o `undo`, e o `clear_edges` apaga-o como apaga o `released`; a carga, que é estado, fica.

## Perguntas que o docente pode fazer

1. **Como é que sabem que o formato binário está certo?** Com a ida e volta: o que sai do `unpack` tem de ser igual ao que entrou no `pack`, para cada tipo e para vários seguidos.
2. **Testam os casos de erro?** Sim: tipo desconhecido, dados cortados nos dois sítios possíveis, offset negativo, tick fora dos 4 bytes, eixos fora do intervalo e NaN. Todos têm de dar `ValueError`.
3. **Porque é que os testes não precisam do pygame?** Os comandos são Python puro, como manda o `CLAUDE.md` para as regras e a lógica. Correm em milissegundos e em qualquer PC.
