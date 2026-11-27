# `party/net/datagrams.py`

**Em resumo:** este ficheiro abre a porta UDP de uma sala, o sítio deste PC onde vão chegar os datagramas da partida. Por agora só abre e fecha: o lobby precisa do número da porta para o dizer ao outro PC. Mandar e receber por ela chega com a partida em rede (passo 3 da #19).

## A ideia, sem código

Pensa em duas pessoas que combinam por telefone trocar postais. Antes de desligar, cada uma tem de dizer à outra a sua caixa de correio. Só pode dizer o número de uma caixa que já seja sua.

Aqui, o telefonema é o lobby, que vai por TCP ([`lobby.md`](lobby.md)). Os postais são os datagramas da partida, que vão por UDP (ADR 0026). A caixa de correio é a porta UDP: cada PC abre a sua quando entra numa sala, e o lobby leva o número ao outro lado, no `Join` ou no `Welcome`. Por isso a porta abre-se já no lobby, antes de haver partida.

## O código, bloco a bloco

### Importações e a constante

**Problema:** a porta precisa de um socket, e o pedido «uma porta livre qualquer» precisa de um nome.

```python
import socket

from party.net.link import ANY_ADDRESS

ANY_PORT: int = 0  # the system picks a free port, and the lobby tells the other PC which
```

- Um **socket** é a ponta de uma ligação: o programa entrega-lhe dados e o sistema manda-os pela rede, e ao contrário (P8 p.14).
- Uma **porta** é um número de 1 a 65535 que diz a que programa do PC se destina o que chega. O IP leva ao PC, a porta leva ao programa.
- `ANY_ADDRESS` vem do [`link.md`](link.md) e é o texto vazio: quer dizer «em todas as placas de rede», como nas salas e na ligação do lobby.
- `ANY_PORT` é 0. Pedir a porta 0 é pedir ao sistema uma porta livre, a que ele escolher. Não vem dos slides: o recetor UDP da P8 Expanded p.26 usa uma porta escrita à mão, a 5008.

### `UdpPort`: a porta aberta

**Problema:** o lobby tem de dizer ao outro PC uma porta que exista mesmo, e a sala tem de a devolver ao sistema quando acaba.

```python
class UdpPort:
    """A UDP socket bound to a free port of this PC. UDP has no connection (P8 p.11), so the other
    PC needs only this port's number to send here, and the lobby gives it (ADR 0029)."""

    __slots__ = ("_sock", "port", "closed")

    def __init__(self, sock: socket.socket) -> None:
        """Binds `sock` on every network card. OSError if the system refuses the bind."""
        self._sock: socket.socket = sock
        sock.bind((ANY_ADDRESS, ANY_PORT))
        self.port: int = sock.getsockname()[1]
        self.closed: bool = False

    def close(self) -> None:
        self.closed = True
        self._sock.close()
```

- **O UDP não tem ligação.** A P8 p.11 põe os dois lado a lado: o TCP é «Connection Oriented», o UDP é «Stateless». No TCP, os dois PCs ligam-se primeiro (`connect` e `accept`) e só depois falam. No UDP, cada datagrama vai sozinho, com o IP e a porta do destino. Por isso o outro PC só precisa de saber o número desta porta.
- `bind` reserva a porta para este socket. Com `ANY_ADDRESS`, vale em todas as placas de rede: os datagramas do outro PC chegam pela placa que estiver na rede dele, e o código não tem de saber qual é. Com `ANY_PORT`, o sistema escolhe a porta. É o `bind` do recetor UDP da P8 Expanded p.26.
- `getsockname()` devolve o endereço que o socket ficou a ter, um par (IP, porta). O `[1]` é a porta. Só depois do `bind` se sabe que porta o sistema deu.
- `port` é o número que o lobby manda ao outro PC: o convidado no `Join`, o anfitrião no `Welcome` ([`lobby.md`](lobby.md)). Cada PC fica com a porta do outro em `peer_udp_port`.
- `closed` diz se a porta já fechou. Os testes leem-no.
- `close` fecha o socket, e o sistema fica com a porta outra vez. Fechar duas vezes não dá erro: o `close` de um socket já fechado não faz nada.
- `__slots__` fixa os três atributos ([bases: Dataclasses](../../../bases.md#dataclasses)).
- **Ainda não manda nem recebe.** Os comandos do convidado e os estados do anfitrião passam por este socket no passo 3 da #19.

### `open_port`: um socket novo, já com porta

**Problema:** quem abre a sala precisa de uma porta pronta numa só chamada, e um pedido recusado não pode deixar um socket aberto.

```python
def open_port() -> UdpPort:
    """A room's UDP port on a new socket. OSError if the system refuses the socket or the bind."""
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        return UdpPort(sock)
    except OSError:
        sock.close()
        raise
```

- `AF_INET` é IPv4. `SOCK_DGRAM` é o tipo de socket do UDP; o `SOCK_STREAM` é o do TCP (P8 p.14).
- Se o `bind` falhar, o `except` fecha o socket e o `raise` sozinho passa o mesmo erro a quem chamou ([bases: Erros](../../../bases.md#erros-raise-try-e-with)). Sem isto, ficava um socket aberto que ninguém guardava.
- Um `OSError` aqui quer dizer que o sistema não deu socket ou porta. Quem chamou decide o que fazer: a sala fecha o que já tinha aberto, e o ecrã diz «Sem rede» ([`session.md`](session.md), [`screens.md`](../screens.md)).
- **A sala não chama esta função pelo nome.** A `app.py` entrega-a à `RoomSession` ([`app.md`](../app.md)), e os testes entregam outra, que dá portas de mentira ([`doubles.md`](../../tests/doubles.md)).

## Limites conhecidos

- **Só abre e fecha.** Nada se manda nem se lê por esta porta até ao passo 3 da #19.
- **Qualquer PC da rede pode mandar para a porta.** O UDP não tem ligação, por isso o socket recebe de quem quer que seja. No passo 3, quem lê tem de aceitar só os datagramas que vêm do endereço do outro jogador.
- **O firewall do Windows** pode bloquear a porta. Não se testou; o ensaio em dois PCs (#23) vai dizer.
- **Só se correu no Windows.** Os quatro testes usam sockets verdadeiros, nos nossos PCs.

## Matéria usada

| Tópico | Slides | No código |
|---|---|---|
| Socket: a interface entre o programa e a rede; `SOCK_DGRAM` é UDP | P8 p.14 | `open_port` cria um socket `SOCK_DGRAM` |
| TCP com ligação, UDP sem ela («Stateless») | P8 p.11 | o outro PC só precisa do número da porta |
| Recetor UDP: `socket`, `bind` | P8 Expanded p.26 | o `bind` do `UdpPort` |
| UDP sempre que possível, TCP quando é preciso chegar | P8 p.20 | o lobby (TCP) combina as portas da partida (UDP) |

Fora dos slides: a porta 0, que pede ao sistema uma porta livre, o `getsockname`, o `bind` sem endereço para valer em todas as placas, e fechar o socket quando o `bind` falha.

## O que dizer na defesa

- **Porque existe:** "A partida vai por UDP, e o UDP não tem ligação: cada PC tem de saber para que porta do outro mandar. Cada um abre um socket UDP numa porta livre quando entra na sala, e o lobby, que vai por TCP, leva o número ao outro lado."
- **A porta livre:** "Pedimos a porta 0, e o sistema escolhe uma. Assim, dois jogos no mesmo PC não disputam a mesma porta, e nenhuma porta UDP fica escrita no código."

## Perguntas que o docente pode fazer

1. **Porque abrem o socket UDP no lobby, se só a partida o usa?** Porque o lobby tem de dizer ao outro PC uma porta que já exista. O número só se conhece depois do `bind`, e vai no `Join` e no `Welcome`.
2. **Porque não usaram uma porta UDP fixa?** Era a opção (f) do ADR 0029. Com a porta dada pelo sistema, os dois jogos podem correr no mesmo PC, para testar, e a porta TCP fixa do lobby fica a ser a única que tem de estar livre.
3. **O que é a porta 0?** É o pedido de uma porta livre qualquer. O sistema escolhe, e o `getsockname` diz qual foi. Nenhum PC manda para a porta 0, e o lobby recusa uma mensagem que a traga.
4. **Porque é que o UDP não precisa de `listen` nem de `accept`?** Porque não tem ligação (P8 p.11). O `bind` chega para receber: quem souber o IP e a porta manda, sem pedir licença (P8 Expanded p.26).
5. **Então qualquer um pode mandar datagramas para o vosso jogo?** Pode chegar à porta. Quem lê decide o que aceita: no passo 3, só os datagramas do endereço do outro jogador, com o número da partida combinado no lobby.
6. **E se o sistema recusar a porta?** O `open_port` fecha o socket e passa o `OSError`. A sala fecha a ligação que já tinha, e o ecrã mostra «Sem rede».
