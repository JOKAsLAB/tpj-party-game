# `tests/test_match.py`

**Em resumo:** estes testes fixam o formato do número da partida, o byte que começa cada pacote da rede. Se o formato mudasse num só PC, os dois deixavam de se entender.

Testa o número da partida (`party/net/match.py`). São 2 testes.

## O código, bloco a bloco

**Problema:** se o número da partida, que vai à frente de cada pacote, mudasse de formato num só PC, os dois deixavam de se entender sem nenhum erro à vista.

```python
    def test_the_header_is_one_byte_with_the_match_number(self) -> None:
        self.assertEqual(MATCH_HEADER.size, 1)
        self.assertEqual(match_header(0), b"\x00")
        self.assertEqual(match_header(255), b"\xff")

    def test_a_number_that_does_not_fit_the_header_is_refused(self) -> None:
        for number in (-1, 256):  # by hand, not from the module: a wrong constant would agree with itself
            with self.subTest(number=number), self.assertRaises(ValueError):
                match_header(number)
```

- O primeiro teste fixa o formato: um byte, com o 0 e o 255 nas pontas. `b"\x00"` e `b"\xff"` são bytes escritos em hexadecimal ([bases: Bytes e struct](../../bases.md#bytes-e-struct)). Um cabeçalho de dois bytes falhava aqui, e os dois PCs deixavam de se entender.
- O segundo teste verifica que o -1 e o 256, logo fora das pontas, dão `ValueError`. Os números estão escritos à mão: se viessem da constante do módulo e ela estivesse errada, o teste concordava com ela.
- O `subTest` corre o mesmo teste com cada valor e, se falhar, diz com qual ([bases: Testes com unittest](../../bases.md#testes-com-unittest)).

## Matéria usada

| Tópico | Slides | No código |
|---|---|---|
| Regras dos protocolos de jogo: protocolo binário | P8 p.20 | o teste fixa o formato do cabeçalho: um byte, de 0 a 255 |

Fora dos slides: o `unittest` e o `subTest` ([bases: Testes com unittest](../../bases.md#testes-com-unittest)).

## O que dizer na defesa

- "O número da partida é um byte à frente de cada pacote. Os testes fixam esse formato, porque os dois PCs têm de o ler da mesma maneira, e verificam que um número que não cabe num byte é recusado."

## Perguntas que o docente pode fazer

1. **Porque testar uma coisa tão pequena?** Porque é o formato que os dois PCs leem. Se mudasse num só lado, todos os pacotes iam fora como sendo de outra partida.
