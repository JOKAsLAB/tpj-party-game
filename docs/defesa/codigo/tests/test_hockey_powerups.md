# `tests/test_hockey_powerups.py`

**Em resumo:** estes testes dão ao leitor dos power-ups um ficheiro de exemplo, escrito no próprio teste, e confirmam que os tipos ficam pela ordem do ficheiro com os programas já montados, que cada erro possível é recusado ao carregar, e que o ficheiro verdadeiro do jogo tem os quatro power-ups.

Os testes de `party/minigames/hockey/powerups.py`. Comando: `python -m unittest tests.test_hockey_powerups`, na raiz e com o `.venv` ativo ([bases: Testes com unittest](../../bases.md#testes-com-unittest)). São 3 testes, sem pygame.

## O código, bloco a bloco

### O ficheiro de exemplo

**Problema:** testar o leitor sem depender do ficheiro do jogo, e poder estragá-lo de propósito.

```python
BRAKE: list[Any] = ["PUCK_VX", ["PUSH", 0.5], "MUL", "PUCK_VY", ["PUSH", 0.5], "MUL", "SET_PUCK_VELOCITY"]
FREEZE: list[Any] = ["RIVAL", ["PUSH", 0.25], ["PUSH", 3], "SET_PADDLE_SPEED"]


def _data() -> dict[str, Any]:
    return {
        "every_seconds": 6,
        "spots": [[400, 300], [200, 150]],
        "types": {
            "brake": {"colour": [120, 200, 255], "program": BRAKE},
            "freeze": {"colour": [200, 120, 255], "program": FREEZE},
        },
    }


def _load(data: dict[str, Any]) -> Any:
    return load_powerups(json.dumps(data))
```

- Dois tipos, dois sítios, 6 s. Cada chamada ao `_data` devolve um dicionário novo, que um teste pode estragar sem afetar os outros (a mesma técnica de `test_hockey_obstacles.md`).

### Os testes

**Problema:** confirmar a ordem dos tipos, o programa montado, o calendário, cada recusa e o ficheiro do jogo.

```python
    def test_types_keep_the_file_order_and_their_programs_are_assembled(self) -> None:
        powerups = _load(_data())
        self.assertEqual([kind.name for kind in powerups.kinds], ["brake", "freeze"])
        self.assertEqual(powerups.kinds[0].code[:3], (Op.PUCK_VX, Op.PUSH, 0.5))
        self.assertEqual(powerups.spots, ((400.0, 300.0), (200.0, 150.0)))
        self.assertEqual(powerups.every_seconds, 6.0)

    def test_mistakes_in_the_file_are_refused_when_it_loads(self) -> None:
        def bad_program(data: dict[str, Any]) -> None:
            data["types"]["brake"]["program"] = ["MUL"]

        def bad_colour(data: dict[str, Any]) -> None:
            data["types"]["brake"]["colour"] = [0, 0]

        def no_spots(data: dict[str, Any]) -> None:
            data["spots"] = []

        def no_types(data: dict[str, Any]) -> None:
            data["types"] = {}

        def never(data: dict[str, Any]) -> None:
            data["every_seconds"] = 0

        for mistake in (bad_program, bad_colour, no_spots, no_types, never):
            with self.subTest(mistake.__name__):
                data = _data()
                mistake(data)
                with self.assertRaises(ValueError):
                    _load(data)

    def test_the_game_file_has_the_four_power_ups(self) -> None:
        self.assertEqual([kind.name for kind in POWERUPS.kinds], ["boost", "brake", "quick", "freeze"])
```

- **Ordem e montagem:** os tipos ficam pela ordem do ficheiro, que é o que dá o número de cada um no estado. O programa do `brake` já está em bytecode: começa por `PUCK_VX`, `PUSH`, 0,5.
- **Erros:** um programa que parte a pilha (`MUL` sem valores), uma cor com dois números, nenhum sítio, nenhum tipo, e um período de 0. Todos dão `ValueError` ao carregar.
- **O ficheiro do jogo:** tem os quatro power-ups, por esta ordem. Os efeitos de cada um correm numa partida verdadeira em `test_hockey_simulation.md`.

## O que dizer na defesa

- "O leitor dos power-ups testa-se como o dos obstáculos: um JSON de exemplo no teste, estragado de propósito para cada erro. E confirma-se que o programa de cada tipo já vem montado em bytecode."

## Perguntas que o docente pode fazer

1. **Porque é que a ordem dos tipos importa?** Porque o power-up no estado aponta para o tipo pelo número, que é a posição no ficheiro. Os dois PCs têm de dar o mesmo número ao mesmo tipo.
2. **Um programa errado no JSON chega a correr?** Não: o montador recusa-o ao carregar, e o teste `bad_program` confirma-o.
