# `party/core/controller.py`

**Em resumo:** este ficheiro tem uma única regra: "quem quiser jogar tem de saber responder à pergunta *que comandos tens para este tick?*". O teclado, a IA e (no M2) a rede cumprem essa regra, e o minijogo pergunta a todos da mesma maneira. É por isso que o jogo não sabe, nem precisa de saber, se do outro lado está uma pessoa, um programa ou outro PC.

## A ideia, sem código

Pensa numa tomada elétrica. A tomada não sabe se lá vais ligar um secador ou um carregador: só exige uma ficha com a forma certa. Aqui, a tomada é o `Controller` e a ficha é o método `poll`. Qualquer coisa que tenha `poll` encaixa.

Na matéria, é a outra metade do padrão **Command** (P4 pp.3–7). Os comandos estão em `commands.py`; quem os produz está aqui.

## O código, bloco a bloco

### Importações

**Problema:** o contrato fala de comandos e de estados, por isso precisa dos dois tipos, e de uma forma de dizer "contrato" em Python.

```python
from typing import Any, Protocol

from party.core.commands import Command
from party.core.state import State
```

- `Protocol` é a forma de escrever um contrato sem obrigar ninguém a herdar de nada ([bases: Protocol](../../../bases.md#protocol-contrato-sem-herança)). Não vem dos slides (PEP 544).
- `Any` quer dizer "qualquer tipo". Aqui serve para dizer "um `State` de um minijogo qualquer", sejam quais forem os eventos dele ([bases: Variáveis e type hints](../../../bases.md#variáveis-e-type-hints)).
- O controlador recebe um `State` e devolve `Command`s. Depende dos dois, e nenhum dos dois depende dele: as setas vão todas no mesmo sentido.

### `Controller`: o contrato

**Problema:** o minijogo tem de pedir comandos a dois jogadores sem saber de que tipo é cada um.

```python
class Controller[S: State[Any]](Protocol):
    """Keyboard, AI or network (Command, P4): the minigame asks each one the same way.
    `S` is the minigame's state, so the hockey AI reads a `HockeyState` without a cast."""

    def poll(self, tick: int, state: S) -> list[Command]:
        """Commands for `tick`, given the last state this player has seen. The minigame makes
        the tick-0 state before the first poll, so there is always one."""
        ...
```

- **Como se usa:** em cada tick, o ciclo de jogo chama `poll` em cada um dos dois controladores e executa os comandos que vierem.
- **`tick`:** o número do tick para que são os comandos, e que vai para dentro deles. Quem o dá é o ciclo de jogo, porque o controlador não tem relógio próprio.
- **`state`:** o último estado (a fotografia do jogo) que este jogador viu.
  - Nunca falta: o minijogo faz o estado do tick 0 antes do primeiro `poll`.
  - O teclado ignora-o: só lhe interessam as teclas.
  - A IA decide a partir dele. Por isso não sabe nada que não esteja no ecrã: não vê, por exemplo, a intenção do outro jogador.
  - Na rede (M2), o controlador do outro jogador devolve os comandos que chegaram pelo UDP, cada um uma só vez, mesmo que chegue repetido (ADR 0026).
- **O `...`** é o corpo vazio: um `Protocol` só descreve o método, não o faz.
- **`[S: State[Any]]` torna o contrato genérico** ([bases: Genéricos](../../../bases.md#genéricos)). Em palavras simples: cada controlador diz de que minijogo é o estado que lê. A IA do hóquei é um `Controller[HockeyState]` e lê `state.puck` com o tipo certo, sem conversões. O teclado não lê o estado, por isso serve qualquer minijogo. É a sintaxe do Python 3.12 (PEP 695), fora dos slides; a decisão está no ADR 0009.
- **Porque `Protocol` e não uma classe abstrata, como o `Command`?** A classe abstrata serve para partilhar código com as filhas: o `Command` dá a todas o mesmo `pack`. O controlador não tem nada para partilhar, só a forma. Com o `Protocol`, a IA não precisa de herdar de uma classe do motor, e um teste pode usar um controlador falso de três linhas.

### Quem cumpre o contrato

- **`KeyboardController`**, em `party/core/keyboard.py`: o jogador ao teclado deste PC. Serve qualquer minijogo, porque não lê o estado. Explicação em `keyboard.md`.
- **`HockeyAI`**, em `party/minigames/hockey/ai.py`: a IA do hóquei, um `Controller[HockeyState]`. Explicação em `../minigames/hockey/ai.md`.
- **`NetworkController`**, em `party/net/remote_commands.py`: no anfitrião, o jogador do outro PC. Devolve os comandos que chegaram pela rede, cada um uma vez e pela ordem. Explicação em `../net/remote_commands.md`.
- Os três devolvem sempre a mesma lista, esvaziada no início de cada `poll` (para não criar uma lista nova a cada tick). O contrato não o exige: um controlador que devolva uma lista nova em cada tick também o cumpre, e os falsos dos testes fazem isso. O teclado e a IA só mandam um comando quando alguma coisa muda.

## Matéria usada

| Tópico | Slides | No código |
|---|---|---|
| Command: separar quem pede de quem executa | P4 pp.3–7 | `Controller.poll` devolve comandos |
| Acoplamento por mensagens (message coupling) | P3 p.9 | o minijogo só troca comandos e estados com quem joga |

Fora dos slides: `Protocol` (tipagem estrutural, PEP 544) e os genéricos (PEP 695). Os dois estão em `bases.md`.

## O que dizer na defesa

- **O contrato:** "Todos os jogadores, sejam o teclado, a IA ou a rede, cumprem o mesmo contrato: um método `poll` que recebe o tick e o último estado e devolve comandos. O minijogo pergunta a todos da mesma maneira e nunca sabe quem é quem. É a metade do Command que produz os pedidos."
- **Acoplamento:** "O minijogo e os jogadores só trocam mensagens, comandos para um lado e estados para o outro. Pela P3 p.9, é message coupling; o slide não ordena os tipos, mas na ordem clássica é o mais fraco. Posso trocar a IA pela rede sem mexer no minijogo."
- **Protocol:** "Usei um `Protocol` e não uma classe abstrata porque não há código para partilhar, só a forma. Qualquer classe com `poll` serve, incluindo os controladores falsos dos testes."

## Perguntas que o docente pode fazer

1. **Como é que a IA entra no jogo?** Como mais um controlador: recebe o estado, devolve comandos. O minijogo não sabe que é a IA.
2. **A IA pode fazer batota?** Não vê nada escondido: só lê o `State`, o mesmo que o ecrã mostra. Mas lê-o com números exatos e responde logo no tick seguinte, o que um humano não faz. Um tempo de reação e erro na mira tornavam-na mais humana; o hóquei não tem níveis de dificuldade, que como matéria ficam na petanca (ADR 0025).
3. **Porque `Protocol` e não herança?** O contrato é um método só, sem código para partilhar. Assim, quem implementa não fica preso a uma classe base.
4. **Quem dá o tick ao controlador?** O ciclo de jogo, que conta os ticks. O controlador só o põe nos comandos.
5. **Como entra a rede no M2 sem mudar o minijogo?** Com um terceiro controlador, cujo `poll` devolve os comandos que chegaram do outro PC. Para o minijogo, é igual ao teclado.
