# `party/core/window.py`

**Em resumo:** o tamanho da janela do jogo, 800 por 600 píxeis, escrito num só sítio. A janela abre com este tamanho, e os três minijogos tiram daqui o tamanho do campo, por isso cada um enche sempre a janela.

## A ideia, sem código

Pensa numa moldura e em três quadros. Se cada pintor medir a moldura à sua maneira, basta um enganar-se para o quadro ficar cortado ou com uma faixa vazia. Aqui, a moldura é a janela e os quadros são os campos dos minijogos. A medida está escrita uma vez, e todos a leem.

Até à #173 não era assim. A `app.py` tirava o tamanho da janela da pista do hóquei, e a Pinta e a petanca tinham o seu 800 × 600 escrito à mão. Se alguém mudasse a pista do hóquei, a janela mudava com ela. Numa janela maior, a Pinta e a petanca ficavam com uma faixa vazia; numa mais pequena, ficavam cortadas. Na Pinta, um teste avisava; na petanca, nenhum.

## O código, bloco a bloco

### As duas constantes

**Problema:** a janela e os três campos têm de ter o mesmo tamanho, e esse tamanho tem de estar num só sítio.

```python
WINDOW_WIDTH: int = 800  # pixels, and world units across every minigame's field
WINDOW_HEIGHT: int = 600
```

- São píxeis, por isso números inteiros (`int`): o pygame abre a janela com inteiros (`WINDOW_SIZE`, em [`app.md`](../app.md)).
- **Uma unidade do mundo é um píxel.** As regras medem tudo em unidades do mundo, e o desenho mostra uma unidade por píxel, sem escala. A pista do hóquei tem 800 unidades de largura e ocupa os 800 píxeis da janela.
- **Quem lê estas constantes:**

| Quem | O nome que usa | Como |
|---|---|---|
| `app.py` | `WINDOW_SIZE` | `(WINDOW_WIDTH, WINDOW_HEIGHT)`: abre a janela |
| hóquei, [`simulation.py`](../minigames/hockey/simulation.md) | `ARENA_WIDTH`, `ARENA_HEIGHT` | `float(WINDOW_WIDTH)`: a pista enche a janela |
| petanca, [`simulation.py`](../minigames/petanque/simulation.md) | `FIELD_WIDTH`, `FIELD_HEIGHT` | `float(WINDOW_WIDTH)`: o campo enche a janela |
| Pinta, [`arena.py`](../minigames/paint/arena.md) | `CELL_SIZE`, `ARENA_WIDTH`, `ARENA_HEIGHT` | `cell_size(WINDOW_WIDTH, WINDOW_HEIGHT)`: as 40 × 30 casas enchem a janela |

- Cada minijogo guarda os nomes que já tinha. A IA, o desenho, os testes e as ferramentas leem o `ARENA_WIDTH` do hóquei como antes, e nada disso mudou.
- O `float(...)` passa o inteiro a número com vírgula, que é o tipo das posições e das velocidades da física.
- **Está no `core`, num ficheiro só seu**, e não no `minigame.py`: esse é um contrato (ADR 0021), e o roadmap pede um PR à parte para mudar um contrato. É Python puro, sem pygame, porque as simulações o importam, e as regras do jogo não usam o pygame.

### Mudar o tamanho da janela

**Problema:** o docente pode pedir uma janela maior. Mudam-se as duas constantes, e cada minijogo reage assim:

| Janela | Hóquei e petanca | Pinta |
|---|---|---|
| 800 × 600 (hoje) | o campo enche a janela | casas de 20: 800 ÷ 40 e 600 ÷ 30 |
| 1000 × 750 | o campo enche a janela | casas de 25: 1000 ÷ 40 e 750 ÷ 30 |
| 1000 × 600 | o campo enche a janela | o jogo não arranca: as casas teriam 25 de largura e 20 de altura, e o `cell_size` para tudo com um `ValueError` |

- A Pinta é a única que pode recusar uma janela, porque o chão dela é uma grelha de casas quadradas, com um número fixo de casas (o formato do estado e da rede). A conta está em [`arena.md`](../minigames/paint/arena.md).
- **O que não acompanha a janela:** as posições escritas em unidades fixas. Os obstáculos e os sítios dos power-ups do hóquei (`obstacles.json` e `powerups.json`), as pedras da petanca (`stones.json`), o círculo de lançamento (`CIRCLE_Y`, 540) e os sítios do bolim, e os sítios dos pick-ups da Pinta (`shots.json`) ficam onde estavam. Numa janela maior, deixam de estar ao meio ou em baixo e têm de se mudar à mão.
- **Os tamanhos e as velocidades também não acompanham.** Os tacos, as balizas, os jogadores, as bolas e os alcances (`MAX_RANGE`: 400 na Pinta, 440 na petanca) estão em unidades fixas. Numa janela maior, o campo cresce e tudo o resto fica igual: é um jogo com mais espaço, e não o mesmo jogo maior (para isso, a pergunta 6). Alguns comentários do código comparam estes tamanhos com a arena de 800 × 600, como a baliza, «um terço da parede curta», e numa janela maior deixam de bater certo.
- **O fundo dos menus** é uma imagem, `menu_background.png`, desenhada ao tamanho da janela por uma ferramenta. Numa janela maior, cobre só o canto de cima à esquerda, e no resto fica à vista o frame anterior, porque a imagem se cola sem se pintar a janela antes (`screens/screen.py`, linha 33). Volta a desenhar-se ao tamanho novo com `python -m tools.make_images`.
- Com 1000 × 750, o jogo corre, mas falham 16 testes. Depois de redesenhar o fundo, falham 14: da IA do hóquei, da Pinta e da petanca, que contam com posições de uma janela de 800 × 600.

## Matéria usada

| Tópico | Slides | No código |
|---|---|---|
| Acoplamento: quanto um módulo depende de outro | P3 p.8 | a `app.py` e os três minijogos dependem deste ficheiro, e não uns dos outros; antes, a `app.py` dependia do hóquei |
| DRY (*Don't Repeat Yourself*): não escrever a mesma coisa em vários sítios | P3 p.4 | o 800 × 600 estava escrito em três sítios; agora está num |
| Coesão: cada peça faz uma só coisa | P3 p.6 | o tamanho da janela não entra no contrato dos minijogos, o `minigame.py` |

Fora dos slides: a bandeira `pygame.SCALED` (pergunta 6).

## Perguntas que o docente pode fazer

1. **Onde está o tamanho da janela, e como o mudo?** Em `party/core/window.py`, linhas 5 e 6. Mudam-se os dois números, e a janela e os três campos acompanham. Na Pinta, a largura tem de dar 40 casas e a altura 30 casas do mesmo lado; se não der, o jogo não arranca e diz porquê.
2. **Porque é que o tamanho não ficou no hóquei, como antes?** Porque a janela não é do hóquei: é dos três minijogos. Com o tamanho no hóquei, a `app.py` dependia de um minijogo por uma coisa que não é dele (acoplamento, P3 p.8), e a Pinta e a petanca repetiam o número sem nada que as ligasse (o contrário do DRY, P3 p.4). Mudar o hóquei estragava as outras duas: na Pinta, um teste avisava; na petanca, nenhum.
3. **Porque é que a Pinta não ganha mais casas numa janela maior?** Porque o número de casas é o formato do estado: um byte por casa, 1200 bytes, que vão pela rede. Com mais casas, a mensagem crescia; com 80 × 60 casas, o chão inteiro tinha 4800 bytes e já não cabia num datagrama de 1472. Por isso, o que muda com a janela é o lado de cada casa.
4. **Porque é que é um ficheiro com só duas linhas?** Porque o tamanho da janela é do jogo inteiro e não pertence a nenhum ficheiro que já existia. Num minijogo, voltava o problema de antes. No `loop.py`, que guarda o `TICK_RATE`, outro número que todos leem, misturava-se com o ritmo do jogo, que nada tem a ver com o ecrã. No `minigame.py`, a `app.py` passava a importar o contrato dos minijogos só por causa de um número, e o contrato perdia coesão (P3 p.6); e mudar um contrato pede um PR só para isso (roadmap).
5. **Agora os quatro leem a mesma constante. Não é acoplamento common?** O common (P3 p.9) é partilhar uma estrutura de dados, como o Service Locator, cujo serviço se troca com o jogo a correr: quem a muda mexe nos outros. Aqui é um número que ninguém muda com o jogo a correr. A dependência existe, mas vai num só sentido, para um ficheiro que não importa nada.
6. **E se eu quiser a janela maior com o mesmo jogo?** Isso é outra coisa: o mundo fica com 800 × 600 e só o desenho cresce. O pygame faz isso com uma bandeira, `pygame.SCALED`, no `set_mode` da `app.py` (linhas 81 e 83): o jogo desenha em 800 × 600, e o pygame amplia essa imagem para a janela. As regras, os JSON e os testes não mudam (fora dos slides). Não se fez porque a #173 trata de onde está escrito o tamanho, e nenhuma issue pediu uma janela maior.
