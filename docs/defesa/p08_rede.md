# P8 Rede, no nosso código

A matéria da P8 tal como está no party game. A descoberta, o TCP e o UDP medidos no M0 estão no protótipo (`prototypes/network/README.md`) e no ADR 0007; a rede do jogo entra no M2. Por agora há o formato binário das mensagens, das interfaces do M1.

## Protocolo binário com `struct` (p.20)

### O conceito

A P8 p.20 dá regras para protocolos de jogo, e uma delas é usar protocolos binários, por eficiência: mensagens menores fragmentam-se menos. Numa mensagem de texto, o número 300.25 são 6 caracteres e tem de ser interpretado ao chegar; em binário é um `float32`, sempre 4 bytes, que se lê diretamente. O `struct` do Python passa números para bytes com um formato fixo:

```python
import struct

packet = struct.pack("!BI", 1, 812) + struct.pack("!ff", -1.0, 0.5)
assert len(packet) == 13
assert struct.unpack("!BIff", packet) == (1, 812, -1.0, 0.5)
```

`!` é a ordem de bytes da rede (big-endian), `B` um inteiro de 1 byte, `I` um de 4 e `f` um `float32`. É exatamente um `Move` (tipo 1, tick 812, eixos -1 e 0.5).

### Onde está no nosso código

- **Comandos**, de quem joga para o anfitrião: `Command.pack` e `unpack_command`, em `party/core/commands.py` ([explicação](codigo/party/core/commands.md)). Cabeçalho `!BI` (tipo, tick) e os campos de cada comando.
- **Estado**, do anfitrião para o outro PC: `State.pack` e `State.unpack`, em `party/core/state.py` ([explicação](codigo/party/core/state.md)), com o corpo do hóquei em `party/minigames/hockey/state.py` ([explicação](codigo/party/minigames/hockey/state.md)). Cabeçalho `!BIHBBB` (minijogo, tick, eventos, os dois pontos do marcador e o resultado) e o corpo `!4f6fB2f`.

```python
    BODY = struct.Struct("!4f6fB2f")  # puck x y vx vy, two paddles x y angle, power-up kind x y
```

### Porquê assim, e a alternativa

- **Tamanho fixo por tipo.** Cada comando e cada estado têm um tamanho que o tipo determina, por isso não há campo de comprimento, e uma mensagem com o tamanho errado rejeita-se logo.
- **Tudo é validado ao chegar.** Tipo desconhecido, dados cortados, eixos fora de [-1, 1], NaN ou infinito no estado, bits de evento que não existem, um resultado que não existe e o id de outro minijogo dão `ValueError`. Nada se ignora em silêncio. Os mesmos testes correm quando o anfitrião cria um comando ou um estado (tick fora dos 4 bytes, marcador fora de um byte).
- **Ordem de rede (`!`)**, como no protótipo. Os dois PCs são x86 e lê-se igual nos dois; o `!` é a convenção dos protocolos e não deixa o `struct` meter bytes de enchimento.
- **Alternativa: JSON.** Mais fácil de ler e de depurar, mas maior e mais lento a interpretar (ver os números). Ficou de fora.
- **Ainda não está:** mandar só as diferenças, a outra regra da p.20. No hóquei, o estado inteiro tem 59 bytes e não vale a pena; entra na Pinta, onde a grelha do chão é grande.

### Números

| Mensagem | Bytes de dados | Datagrama IP (+ UDP 8, p.12, + IP 20, p.6) |
|---|---|---|
| `Charge`, `Release`, `Neutral` | 5 | 33 |
| `Aim` | 9 | 37 |
| `Move` | 13 | 41 |
| `HockeyState` | 59 | 87 |
| O mesmo `HockeyState` em JSON compacto | 224 | 252 |

Os 59 e os 224 foram medidos a 2026-11-11 com o estado de exemplo dos testes (`tests/test_state.py`), o JSON feito com `json.dumps` e sem espaços. Antes dos power-ups (ADR 0018) eram 49 e 169; antes de o marcador e o resultado passarem para o cabeçalho (ADR 0021), 58 e 212. O JSON sai 3,8 vezes maior, e com números de mais casas decimais seria pior. Tudo fica muito abaixo do MTU de 1500 da Ethernet (p.7): nenhuma mensagem se fragmenta. A 30 estados por segundo, o hóquei gasta cerca de 2,6 kB/s em datagramas IP, contas feitas a partir do tamanho e não medidas na rede. No hotspot (Wi-Fi, ADR 0007) cada pacote leva ainda o enquadramento 802.11, que estas contas não incluem.

### Perguntas que o júri pode fazer

1. **Porque binário e não texto?** A P8 p.20 recomenda-o: o mesmo estado do hóquei tem 59 bytes em binário e 224 em JSON, e o binário lê-se sem interpretar texto.
2. **Como é que quem recebe sabe o que chegou?** O primeiro byte: o tipo do comando, ou o minijogo do estado. O tipo dá o tamanho e o formato do resto.
3. **Alguma mensagem se fragmenta?** Não. A maior é o estado do hóquei, com um datagrama IP de 87 bytes, e o MTU da Ethernet é 1500 (p.7).
4. **Porque `!` no formato?** É a ordem de bytes da rede (big-endian), a convenção dos protocolos, e não tem bytes de enchimento. O protótipo do M0 usa a mesma.
5. **E mandar só as diferenças (p.20)?** No hóquei o estado é pequeno e manda-se inteiro. As diferenças entram na Pinta, onde a grelha do chão não caberia inteira num pacote.
