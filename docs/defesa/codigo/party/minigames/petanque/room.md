# `party/minigames/petanque/room.py`

**Em resumo:** na petanca entre dois PCs, o lançamento do convidado tem de chegar ao anfitrião uma vez, inteiro, e com a força que o convidado viu no ecrã. Este ficheiro tem o controlador que trata disso no PC do convidado. Deixa passar as teclas como sempre, e quando o jogador larga a tecla manda também o lançamento pelo TCP do lobby.

## A ideia, sem código

Numa partida de ténis por carta, ninguém manda «estou a levantar a raquete» por correio registado: isso pode perder-se, que o próximo gesto corrige. Mas a jogada final, «bati a bola com esta força para ali», tem de chegar, e só uma vez. Aqui é igual. O rodar e o carregar vão por UDP, que é rápido e pode perder pacotes. O lançamento vai por TCP, que garante a entrega.

## O código, bloco a bloco

### `ThrowSender`

**Problema:** o PC do convidado tem de guardar o teclado, a função que manda o lançamento e o lugar do convidado, e saber se já mandou o lançamento desta vez; este construtor guarda isso.

```python
    def __init__(
        self, keyboard: Controller[PetanqueState], send: Callable[[float, float], None], seat: int
    ) -> None:
        self._keyboard: Controller[PetanqueState] = keyboard
        self._send: Callable[[float, float], None] = send
        self._seat: int = seat
        self._sent: bool = False  # this turn's throw went
```

- **Embrulha o teclado** do convidado: é um controlador (Command, P4 pp.3–7) que contém outro, e o `GuestMatch` não dá pela diferença. É composição: o teclado não muda.
- **`send`** é o `GuestLobby.throw` ([`lobby.md`](../../net/lobby.md)), que manda a mensagem `Throw` por TCP. Vem pelo construtor, por isso os testes dão uma função que só anota.
- **`seat`** é o lugar do convidado (`GUEST_SEAT`, 1).

**Problema:** o lançamento tem de seguir pelo TCP uma só vez e com a mira e a carga que o jogador viu; este bloco deixa passar os comandos do teclado e, no primeiro `Release` da vez do convidado, manda o lançamento.

```python
        commands = self._keyboard.poll(tick, state)
        if state.phase is not Phase.AIMING or state.thrower != self._seat:
            self._sent = False
        elif not self._sent and any(isinstance(command, Release) for command in commands):
            self._send(state.aim, state.charge)
            self._sent = True
        return commands
```

- **Todos os comandos seguem**, por UDP, como antes. O anfitrião vê o convidado rodar e carregar, e os dois PCs mostram a mira a mexer.
- **Ao largar, na sua vez:** manda a mira e a carga do `state`, que é o estado que o convidado está a desenhar. É o que o jogador vê no ecrã, e é com isso que a bola sai no anfitrião.
- **Uma vez por vez:** o estado desenhado vem alguns ticks atrasado. Um segundo `Release` antes de a bola aparecer no ecrã não manda outro lançamento. O `_sent` só volta a `False` quando o estado mostra que a vez acabou.
- O `Release` também segue por UDP. No anfitrião, o lugar do convidado é remoto, e esse `Release` só larga a carga, sem lançar ([`simulation.md`](simulation.md)).

## Matéria usada

| Tópico | Slides | No código |
|---|---|---|
| TCP: entrega fiável e pela ordem | P8 pp.14–17 | o lançamento vai pelo lobby |
| UDP para o que se repete e envelhece | P8 p.11 | o rodar e o carregar seguem como comandos |
| Command: um controlador que embrulha outro | P4 pp.3–7 | o `ThrowSender` à volta do teclado |

## O que dizer na defesa

- "O convidado da petanca manda o lançamento por TCP, com a mira e a força que o ecrã dele mostra. O resto vai por UDP, como no hóquei. Assim um lançamento nunca se perde e nunca sai com outra força."

## Perguntas que o docente pode fazer

1. **Porque não basta o `Release` por UDP, como no hóquei?** Os comandos repetem-se e um perdido não é grave, mas a carga sobe a cada tick até o `Release` chegar. Com atraso, a bola saía com mais força do que a que o convidado viu.
2. **E se o jogador largar duas vezes?** Só a primeira vai, até o ecrã mostrar a bola a sair.
