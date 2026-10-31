# P4 Padrões, no nosso código

Os padrões da P4 (Game Programming Patterns, de Robert Nystrom) tal como estão no party game. Cada secção entra quando o código entra; por agora há o Command e a ideia do Double Buffer, das interfaces do M1.

## Command (pp.3–7)

### O conceito

Um pedido feito objeto. Na versão ingénua (p.4), o código que lê as teclas chama logo as ações (`if tecla == X: saltar()`). Isso prende as ações às teclas: a IA não carrega em teclas, e um comando que chega pela rede também não. Com o Command, cada pedido é um objeto com um método `execute`; quem cria o pedido (teclado, IA, rede) fica separado de quem o executa. O slide mostra depois os comandos numa tabela de teclas (p.5), os comandos que recebem o ator em que atuam (p.6) e os comandos que se desfazem (p.7).

Um exemplo pequeno, fora do nosso código:

```python
class Jump:
    def execute(self, actor: list[str]) -> None:
        actor.append("jump")

actor: list[str] = []
for command in [Jump(), Jump()]:  # podiam vir do teclado, da IA ou da rede
    command.execute(actor)
assert actor == ["jump", "jump"]
```

### Onde está no nosso código

- `party/core/commands.py`: os comandos `Move`, `Aim`, `Charge` e `Release`. Explicação linha a linha em [`codigo/party/core/commands.md`](codigo/party/core/commands.md).
- `party/core/controller.py`: o `Controller`, o contrato de quem produz comandos. Explicação em [`codigo/party/core/controller.md`](codigo/party/core/controller.md).

```python
@dataclass(frozen=True, slots=True)
class Move(Command):
    """Move direction; each axis in [-1, 1]. The minigame decides the speed."""

    x: float
    y: float
    ...
    def execute(self, intent: PlayerIntent) -> None:
        intent.move_x = self.x
        intent.move_y = self.y
```

Em cada tick, o minijogo pede comandos aos dois controladores (`poll`) e executa-os. O teclado, a IA e a rede dão os mesmos objetos.

### Porquê assim, e o que ficou de fora

- **O recetor é a intenção do jogador, não o taco.** No slide (p.6), o comando mexe no ator. Aqui escreve numa `PlayerIntent` ("quero ir para a esquerda"), e o minijogo decide no passo fixo o que isso dá em física. O comando não conhece velocidades nem colisões, e as velocidades afinam-se num sítio só.
- **Os comandos são imutáveis e levam o tick.** São factos ("no tick 812, o jogador quis X"), que passam por uma fila e pela rede sem ninguém os poder mudar. O tick deixa o anfitrião descartar repetidos e atrasados no M2. Um replay também seria possível, com um cuidado: pela rede, os eixos passam a `float32` (0.1 chega como 0.100000001), por isso um replay tem de gravar os comandos já descodificados, e não os originais.
- **A intenção partilhada tem um custo.** Os comandos escrevem e o minijogo lê a mesma `PlayerIntent`: é common coupling (P3 p.9). Fica contido: uma estrutura de cinco campos, definida no mesmo ficheiro dos comandos, com quem a escreve e quem a lê conhecidos. É o preço de o comando não saber nada de física.
- **Também são dados.** Cada comando sabe passar-se a bytes (`pack`), para ir pela rede (ver `p08_rede.md`).
- **Ficou de fora:** um comando por tecla, à maneira do slide (`JumpCommand`, `FireCommand`…). Os nossos três minijogos partilham os mesmos controlos (mover, apontar, carregar), por isso quatro comandos chegam para os três.
- **Ainda não está:** o desfazer (p.7). Entra na petanca, para desfazer o último lançamento contra a IA.

### Números

Um comando tem 5 bytes de cabeçalho (tipo e tick), mais 8 no `Move`, 4 no `Aim` e 0 no `Charge` e no `Release`.

### Perguntas que o júri pode fazer

1. **Que problema resolve o Command aqui?** Há três fontes de comandos (teclado, IA, rede) e um só minijogo. Sem o padrão, o minijogo teria de saber de onde vem cada pedido.
2. **Qual é a diferença para o slide?** O recetor: no slide é o ator, aqui é a intenção do jogador. Assim, o comando não depende da física.
3. **Onde está o desfazer?** Ainda não: entra na petanca (M3).

## Double Buffer (p.23): a ideia no estado

### O conceito

Quando um sistema lê um estado enquanto outro o escreve, quem lê pode apanhá-lo a meio. O Double Buffer usa dois: escreve-se no de trás, lê-se o da frente, e no fim trocam-se. O caso clássico é o ecrã: desenha-se numa imagem escondida e mostra-se de uma vez (no PyGame, o `display.flip`).

### Onde está no nosso código

O ecrã vem com o desenho, no game loop. A mesma ideia já está no `State` (`party/core/state.py`, explicado em [`codigo/party/core/state.md`](codigo/party/core/state.md)): o minijogo atualiza o seu mundo (o buffer de trás) e, no fim do tick, faz um `State` imutável (o da frente), que o desenho, a IA e a rede leem.

```python
@dataclass(frozen=True, slots=True)
class State(ABC):
    """One finished tick, never changed after it is made (the idea of Double Buffer, P4):
    the renderer, the AI and the network never see a world halfway through an update."""
```

### Porquê assim, e a diferença para o slide

No slide há dois buffers que se trocam. Aqui faz-se uma cópia nova por tick, porque o `State` também vai pela rede e para a IA, e um objeto imutável pode ser lido por todos sem cuidados. Custa um objeto pequeno por tick no hóquei; na Pinta, com centenas de gotas, mede-se antes de decidir.

### Perguntas que o júri pode fazer

1. **Isto é mesmo Double Buffer?** É a intenção do padrão (ninguém lê um estado a meio), com outra mecânica: cópia em vez de troca. O Double Buffer do ecrã, com `display.flip`, entra com o desenho.
