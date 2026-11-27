# `tests/test_datagrams.py`

**Em resumo:** estes testes abrem portas UDP verdadeiras neste PC e provam quatro coisas: o sistema dá uma porta que o lobby pode dizer ao outro PC, duas portas abertas ao mesmo tempo têm números diferentes, fechar devolve a porta ao sistema, e fechar duas vezes não dá erro.

São 4 testes. Correm com `python -m unittest tests.test_datagrams`, na raiz e com o `.venv` ativo ([bases: Testes com unittest](../../bases.md#testes-com-unittest)). O código testado está explicado em [`datagrams.md`](../party/net/datagrams.md).

## O código, bloco a bloco

### A classe e o auxiliar

**Problema:** cada teste abre uma porta verdadeira, e nenhuma pode ficar aberta se o teste falhar a meio.

```python
class UdpPortTest(unittest.TestCase):
    """With real sockets: what the system does with a port is what this file is about."""

    def _open(self) -> UdpPort:
        port = open_port()
        self.addCleanup(port.close)
        return port
```

- **Sockets verdadeiros, e não de mentira.** O que se testa é o que o sistema faz com uma porta: dá-a, não a repete, recebe-a de volta. Um socket de mentira só provava o que nós escrevemos nele.
- Os testes não mandam nada para a rede. Abrem e fecham portas neste PC, por isso correm sem Wi-Fi.
- `addCleanup` regista uma função que o `unittest` chama no fim do teste, mesmo que ele falhe. Aqui fecha a porta. Como fechar duas vezes é seguro, não faz mal se o teste já a tiver fechado.

### Os quatro testes

**Problema:** o lobby recusa uma porta fora de 1 a 65535, e duas salas no mesmo PC não podem receber na mesma porta.

```python
    def test_the_system_gives_a_port_the_lobby_can_tell_the_other_pc(self) -> None:
        port = self._open()
        self.assertTrue(MIN_PORT <= port.port <= MAX_PORT)
        self.assertFalse(port.closed)

    def test_two_ports_open_at_once_have_different_numbers(self) -> None:
        self.assertNotEqual(self._open().port, self._open().port)
```

- `MIN_PORT` e `MAX_PORT` vêm do `lobby.py`: 1 e 65535. São os limites que o `Join` e o `Welcome` aceitam ([`lobby.md`](../party/net/lobby.md)). O teste confere que a porta que o sistema dá cabe neles. Em especial, não é 0: pediu-se a porta 0, e o que se lê depois do `bind` é a porta escolhida.
- O segundo teste abre duas portas sem fechar a primeira. O sistema nunca dá a mesma porta a dois sockets abertos. É isto que deixa dois jogos correr no mesmo PC, um anfitrião e um convidado, cada um com a sua porta UDP.

**Problema:** uma sala que acaba tem de devolver a porta, ou cada sala nova gastava mais uma.

```python
    def test_closing_gives_the_port_back_to_the_system(self) -> None:
        port = self._open()
        port.close()
        self.assertTrue(port.closed)
        again = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        self.addCleanup(again.close)
        again.bind((ANY_ADDRESS, port.port))  # OSError here if the port were still taken

    def test_closing_twice_is_safe(self) -> None:
        port = self._open()
        port.close()
        port.close()
```

- O terceiro teste fecha a porta e depois abre outro socket na mesma porta, agora pelo número. Se a porta ainda estivesse ocupada, o `bind` dava `OSError` e o teste falhava. Não há `assert` nessa linha: basta ela não rebentar.
- O quarto fecha duas vezes. A sala pode fechar a porta por mais de um caminho (o Esc e, depois, o fecho da janela), e o segundo fecho não pode dar erro.

## Matéria usada

| Tópico | Slides | No teste |
|---|---|---|
| Socket UDP (`SOCK_DGRAM`) | P8 p.14 | os testes abrem sockets verdadeiros |
| Recetor UDP: `socket`, `bind` | P8 Expanded p.26 | o `bind` na porta que o primeiro socket largou |

Fora dos slides: a porta 0, que pede uma porta livre, e o `addCleanup`.

## O que dizer na defesa

- "A porta UDP testa-se com sockets verdadeiros, porque o que queremos saber é o que o sistema faz: dá uma porta válida, não a repete, e aceita-a de volta quando a fechamos."

## Perguntas que o docente pode fazer

1. **Porque sockets verdadeiros aqui, e de mentira nos testes da sala?** Aqui testa-se o sistema: a porta que ele dá e o que acontece quando se fecha. Nos testes da sala testa-se a nossa lógica, e a rede só atrapalhava.
2. **Estes testes precisam de rede?** Não. Só abrem e fecham portas neste PC; nenhum datagrama sai.
3. **O teste das duas portas não pode falhar por azar?** Não. As duas estão abertas ao mesmo tempo, e o sistema não dá a mesma porta a dois sockets abertos.
4. **O que falta testar?** Mandar e receber por esta porta. Chega com a partida em rede (passo 3 da #19), e entre dois PCs com o ensaio da #23.
