# `party/net/match.py`

**Em resumo:** cada partida em rede tem um número, e cada pacote começa por ele, nos dois sentidos: os comandos do convidado e o estado do anfitrião. Assim, depois de uma revanche, um pacote atrasado da partida anterior reconhece-se e deita-se fora.

## O código, bloco a bloco

### As constantes

**Problema:** o número da partida tem de ter um formato fixo em bytes, igual nos dois PCs.

```python
MATCH_HEADER: struct.Struct = struct.Struct("!B")  # the match number, first in every datagram
MATCH_NUMBERS: int = 256**MATCH_HEADER.size  # all that the header holds: 0 to 255 in one byte
```

- `MATCH_HEADER` é o cabeçalho de cada datagrama: um só byte, com o número da partida. O `struct` passa números para bytes com um formato fixo ([bases: Bytes e struct](../../../bases.md#bytes-e-struct)), e `!B` é um inteiro sem sinal de 1 byte, de 0 a 255. É o protocolo binário da P8 p.20.
- `MATCH_NUMBERS` são os números que cabem nesse cabeçalho: 256 elevado ao número de bytes, ou seja 256. Sai do tamanho do `MATCH_HEADER`, para o "um byte" estar escrito num sítio só.
- Vivem num ficheiro próprio porque servem os dois sentidos: o estado (`remote_state.py`) e os comandos (`remote_commands.py`), onde o número da partida nasceu, importam-nos daqui. Assim, o formato está escrito num sítio só.

### `match_header`: o número da partida em bytes

**Problema:** na revanche, os ticks voltam ao 0. Um pacote atrasado da partida anterior traz ticks altos, e pelo tick não se distingue dos da partida nova.

```python
def match_header(match_number: int) -> bytes:
    """The match number in bytes, to start every datagram of that match, both ways. After a
    rematch, ticks start again from 0, so the tick alone cannot tell a late datagram from the match
    before. The lobby must give each match a number different from the one before, in a new room too."""
    if not 0 <= match_number < MATCH_NUMBERS:
        raise ValueError(f"match number must be in [0, {MATCH_NUMBERS - 1}], got {match_number}")
    return MATCH_HEADER.pack(match_number)
```

- O anfitrião e o convidado combinam o número no lobby, por TCP, antes de a partida começar ([explicação](lobby.md)). Cada lado dá-o ao criar a sua partida em rede (`HostMatch` ou `GuestMatch`, [explicação](remote_match.md)), e a função passa-o para bytes uma vez por partida. O `GuestMatch` também manda o número sozinho, nos ticks em que não tem comandos, para o anfitrião saber que ele continua lá.
- O número tem de mudar de uma partida para a seguinte, também numa sala nova. Nada neste ficheiro o garante: quem o faz é o lobby, e por isso a regra está escrita na docstring.
- Um número que não cabe num byte dá `ValueError` logo ao criar o objeto ([bases: Erros](../../../bases.md#erros-raise-try-e-with)). Sem esta verificação, o `struct` dava outro erro, o `struct.error`, e o projeto usa sempre `ValueError` para valores inválidos.
- Vai em cada datagrama porque o UDP não tem ligação (P8 p.11: o TCP é "connection oriented", o UDP "stateless"). Não há uma sessão onde dizer o número uma vez só.
- Chega um byte porque o número só tem de ser diferente nas partidas cujos pacotes ainda podem chegar. Somando 1 em cada partida, as 255 anteriores têm todas outro número, e no hotspot o p95 do RTT chegou aos 400 ms (ADR 0007). Custa 1 byte por datagrama, ao lado dos 28 dos cabeçalhos UDP e IP (P8 pp.6 e 12).
- O que acontecia sem ele está explicado em cada lado: nos comandos, um `Release` velho rematava na partida nova ([explicação](remote_commands.md)); no estado, o ecrã do convidado congelava num estado velho ([explicação](remote_state.md)).
- Fica fora do `State` e dos comandos, que são contratos: o número é da rede, não do jogo. O minijogo não precisa de o saber, e no modo contra a IA não existe (ADR 0027).

## Matéria usada

| Tópico | Slides | No código |
|---|---|---|
| Regras dos protocolos de jogo: protocolo binário | P8 p.20 | um byte com `struct`, à frente de cada datagrama |
| TCP e UDP: o UDP não tem ligação | P8 p.11 | o número vai em cada datagrama, e não uma vez por sessão |
| Cabeçalhos UDP (8 bytes) e IP (20 bytes) | P8 pp.6 e 12 | o byte da partida ao lado dos 28 que o UDP e o IP já gastam |

## O que dizer na defesa

"Na revanche, os ticks voltam ao 0. Por isso cada pacote, nos dois sentidos, leva à frente o número da partida, combinado no lobby, e quem recebe deita fora os de outra partida. É um byte, fora do `State` e dos comandos, porque é da rede e não do jogo."

## Perguntas que o docente pode fazer

1. **Porque é preciso um número da partida, se cada pacote já leva o tick?** Porque os ticks voltam ao 0 na revanche. Um pacote atrasado da partida anterior, com o tick 5000, parecia o mais recente de todos.
2. **Porque chega um byte?** O número só tem de ser diferente nas partidas cujos pacotes ainda podem chegar. Somando 1 em cada partida, as 255 anteriores têm todas outro número.
3. **Porque não está dentro do `State`?** Porque o `State` é do jogo e é um contrato. Lá dentro, o minijogo teria de receber o número só para o pôr em cada tick, e o contrato mudava para os dois lados do grupo.
4. **O número impede que outro PC mande pacotes?** Não. Diz de que partida é o pacote, não quem o mandou. Isso fica para a porta da sala, que só aceita datagramas do endereço do outro PC, mas sem os autenticar ([explicação](datagrams.md)).
