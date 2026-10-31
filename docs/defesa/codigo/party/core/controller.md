# `party/core/controller.py`

O contrato dos controladores: a única coisa que o minijogo sabe sobre quem joga. O teclado, a IA e a rede implementam este contrato; o minijogo pede comandos a cada um da mesma maneira. É a outra metade do Command (P4 pp.3–7): os comandos estão em `party/core/commands.py`, e quem os produz está aqui.

## O código, bloco a bloco

### Importações

```python
from typing import Protocol

from party.core.commands import Command
from party.core.state import State
```

- `Protocol` define uma interface por forma: qualquer classe com o método certo cumpre-a, sem herdar de nada. Está fora dos slides (PEP 544).
- O controlador recebe um `State` e devolve `Command`s: depende dos dois, e nenhum dos dois depende dele.

### `Controller`

```python
class Controller(Protocol):
    """Keyboard, AI or network (Command, P4): the minigame asks each one the same way."""

    def poll(self, tick: int, state: State) -> list[Command]:
        """Commands for `tick`, given the last state this player has seen. The minigame makes
        the tick-0 state before the first poll, so there is always one."""
        ...
```

- Em cada tick, o minijogo chama `poll` em cada um dos dois controladores e executa os comandos que vierem.
- `tick` é o tick para que são os comandos, e vai para dentro deles. É o ciclo de jogo que o dá, porque o controlador não tem relógio próprio.
- `state` é o último estado que este jogador viu. Nunca falta: o minijogo faz o estado do tick 0 antes do primeiro `poll`. O teclado ignora-o. A IA decide a partir dele, por isso não sabe nada que não esteja no ecrã (não vê, por exemplo, a intenção do outro jogador). Na rede, o controlador do outro jogador devolve os comandos que chegaram pelo UDP.
- O `...` é o corpo vazio: um `Protocol` só descreve o método, não o implementa.
- Porque `Protocol` e não uma classe abstrata, como o `Command`? O `Command` partilha código com as subclasses (o `pack`); o controlador não tem nada para partilhar. Com o `Protocol`, a IA não precisa de herdar de uma classe do motor, e um teste pode usar um controlador falso de três linhas.

## Matéria usada

| Tópico | Slides | No código |
|---|---|---|
| Command: separar quem pede de quem executa | P4 pp.3–4 | `Controller.poll` devolve comandos |
| Acoplamento por mensagens | P3 p.9 | o minijogo só troca comandos e estados com quem joga |

Fora dos slides: `Protocol` (tipagem estrutural, PEP 544).

## Perguntas que o docente pode fazer

1. **Como é que a IA entra no jogo?** Como mais um controlador: recebe o estado, devolve comandos. O minijogo não sabe que é a IA.
2. **A IA pode fazer batota?** Não vê nada escondido: só lê o `State`, o mesmo que o ecrã mostra. Mas lê-o com números exatos e responde no mesmo tick, o que um humano não faz. A dificuldade (tempo de reação, erro na mira) afina-se no controlador da IA, quando for feito.
3. **Porque `Protocol` e não herança?** O contrato é um método só, sem código para partilhar. Assim, quem implementa não fica preso a uma classe base.
4. **Quem dá o tick ao controlador?** O ciclo de jogo, que conta os ticks. O controlador só o põe nos comandos.
