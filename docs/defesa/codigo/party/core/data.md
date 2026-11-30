# `party/core/data.py`

**Em resumo:** o jogo lê ficheiros de dados: o hóquei, um com os obstáculos e outro com os power-ups; a Pinta, um com os tipos de disparo. Todos precisam das mesmas verificações: um campo que tem de lá estar, e uma cor que tem de ser três números de 0 a 255. Em vez de as escrever em cada leitor, ficam aqui, num ficheiro pequeno que todos usam. Estava na pasta do hóquei; passou para `core/` com a #29, para a Pinta não importar nada do hóquei.

## O código, bloco a bloco

### Constantes e o tipo `Colour`

**Problema:** uma cor tem uma forma fixa, e os limites dizem-se com nome.

```python
"""What the JSON data files share: fields that must be there, and colours. The hockey and the Pinta read them."""

from typing import Any

COLOUR_CHANNELS: int = 3  # red, green, blue
COLOUR_MAX: int = 255

Colour = tuple[int, int, int]
```

- Uma cor no ecrã são três números de 0 a 255: vermelho, verde e azul.
- `Colour` é só um nome para "três inteiros" ([bases: Variáveis e type hints](../../../bases.md#variáveis-e-type-hints)). O desenho, o debug, os obstáculos e os power-ups usam-no daqui.

### `field`: um campo que tem de existir

**Problema:** um campo em falta num ficheiro de dados deve dar uma mensagem clara, e não um erro genérico.

```python
def field(fields: dict[str, Any], key: str) -> Any:
    """The value of `key`, or a ValueError that names it, instead of a bare KeyError."""
    if key not in fields:
        raise ValueError(f"missing field {key!r}")
    return fields[key]
```

- Sem isto, `fields["restitution"]` num ficheiro sem esse campo dava `KeyError`, um tipo de erro diferente dos outros e com uma mensagem menos clara. Assim, todos os erros dos ficheiros são `ValueError` e dizem o que falta ([bases: Erros](../../../bases.md#erros-raise-try-e-with)).
- O `!r` põe o nome entre aspas na mensagem.

### `colour`: uma cor válida

**Problema:** uma cor mal escrita no ficheiro (dois números, ou um 300) deve ser recusada ao carregar, com o nome do tipo onde está.

```python
def colour(name: str, value: Any) -> Colour:
    """Three numbers from 0 to 255, or a ValueError that names the kind it belongs to."""
    channels = tuple(int(channel) for channel in value)
    if len(channels) != COLOUR_CHANNELS or not all(0 <= channel <= COLOUR_MAX for channel in channels):
        raise ValueError(
            f"{name}: colour must be {COLOUR_CHANNELS} numbers in [0, {COLOUR_MAX}], got {channels}"
        )
    return channels[0], channels[1], channels[2]
```

- Converte cada número em inteiro e verifica que são três e que estão entre 0 e 255.
- No fim devolve os três elementos escritos à mão, para o verificador de tipos saber que são exatamente três.
- Antes estava dentro do `obstacles.py`. Passou para aqui quando os power-ups precisaram da mesma verificação (ADR 0018).

## O que dizer na defesa

- "As verificações comuns aos dois ficheiros de dados estão num só sítio: um campo em falta e uma cor inválida dão sempre `ValueError`, com uma mensagem que diz o quê e onde."

## Perguntas que o docente pode fazer

1. **Porque é que este ficheiro existe?** Para os leitores dos obstáculos e dos power-ups não repetirem as mesmas verificações. Se uma regra mudar, muda num só sítio.
2. **Porque `ValueError` e não `KeyError` para um campo em falta?** Para todos os erros de um ficheiro de dados serem do mesmo tipo e com mensagens claras; quem carrega só tem de esperar `ValueError`.
3. **Porque é que está em `core/` e não no hóquei?** Porque a Pinta também o usa, para os tipos de disparo ([`shots.md`](../minigames/paint/shots.md)). Um minijogo a importar de outro prendia-os um ao outro; o `core/` é o que todos partilham.
