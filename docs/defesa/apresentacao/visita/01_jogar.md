# Paragem 1: jogar

**Em resumo:** a defesa começa com o docente a jogar, sem pressa. É a altura de mostrar os três minijogos, os controlos, o modo de debug (F3) e os códigos do menu, e de deixar no ar duas ou três ideias que a visita vai explicar depois. Aqui está como se arranca o jogo, o que mostrar e onde estão as teclas no código.

## Como se corre

1. Abre o terminal (Ctrl+') na pasta do repositório, a que tem o `README.md` e a pasta `party`. Se o VS Code estiver aberto noutra pasta, entra primeiro nela com `cd`. A partir da raiz do mestrado: `cd 1_ano_1_semestre\TPJ_Topicos_de_Programacao_para_Jogos\04_Entregaveis\party_game`
2. Escreve:

   ```text
   .venv\Scripts\python -m party
   ```

   Abre-se a janela no menu principal.

3. Se der `No module named pygame` ou o `.venv` não existir, cria-se o ambiente uma vez:

   ```text
   python -m venv .venv
   .venv\Scripts\python -m pip install -r requirements.txt
   ```

Há uma opção: `.venv\Scripts\python -m party --tap-to-charge` faz o disparo com dois toques em vez de segurar a tecla, para quem não consegue manter uma tecla premida.

**Antes da defesa:** corre o jogo uma vez no PC da defesa, com o som ligado, e deixa a janela aberta no menu.

## Os menus, pela ordem

- **Menu principal:** Jogar ou Sair.
- **Escolher o minijogo:** Hóquei, Pinta a arena ou Petanca.
- **Escolher o modo:** Contra a IA, Criar sala ou Procurar sala. Na petanca, «Contra a IA» tem três níveis: fácil (MCTS), médio e difícil (MINIMAX, a 1 e a 2 lançamentos), pela ordem da força medida (ADR 0066).
- **No jogo contra a IA**, o Esc abre a pausa: Continuar, Menu principal ou Sair. **Em rede**, o Esc abre o menu da sala, mas o jogo continua por baixo, porque o outro jogador está a jogar.
- **No fim:** Revanche ou Menu principal.

## Os controlos

| Tecla | Hóquei | Pinta a arena | Petanca |
|---|---|---|---|
| W A S D | mover o taco | mover o jogador | (não se anda) |
| Q / E | | rodar a pontaria | rodar a pontaria |
| Espaço | | segurar para carregar, largar para disparar | segurar para carregar, largar para lançar |
| U | | | contra a IA: desfazer o último lançamento |
| Esc | pausa (ou o menu da sala, em rede) | idem | idem |
| F3 | modo de debug | modo de debug | modo de debug |

Como se ganha: no hóquei, quem marca primeiro 5 golos; na Pinta, quem tem mais área pintada ao fim de 60 s (pode haver empate); na petanca, quem chega primeiro a 5 pontos.

## O que mostrar enquanto se joga

**Abrir:** o jogo, contra a IA. Uma partida curta de cada minijogo chega.

**Dizer**, aos bocados, enquanto se joga:

- No hóquei: «O disco bate nas barras e na peça em L. O L é a única peça côncava; a física parte-a em duas peças convexas para calcular os choques. Vamos ver isso na paragem da física.»
- Carregar no **F3** no hóquei: «Este é o modo de debug. Mostra as formas que a física usa de facto: as caixas, as normais das arestas, a velocidade do disco e as células da grelha onde cada coisa está. Ajudou-nos a encontrar erros de colisão.»
- Na Pinta: «Cada bola de tinta voa em arco; a sombra no chão mostra onde vai cair. A arena é gerada a partir de um número, a semente: o mesmo número dá sempre a mesma arena.» Com o F3: «Isto é o caminho que a IA calculou com o A\* até à próxima casa por pintar.»
- Na petanca, no nível fácil com o F3: «Estes pontos são os lançamentos que a IA experimentou na sua procura. Quanto maior o ponto, mais vezes o experimentou.»
- No menu principal, escrever **`coral`**: «Há códigos escondidos no menu. Este muda as cores da Pinta. Os códigos são reconhecidos por uma máquina de estados não determinista, da aula das máquinas de estados.»

**Perceber:** isto é uma montra. Cada frase deixa uma pergunta no ar («como é que a física parte o L?», «o que é a semente?»), e a visita responde-lhe mais tarde. Não se explica tudo aqui: o docente pediu para jogar sem pressão.

## Onde estão as teclas no código

**Abrir:** `party/core/keyboard.py` (Ctrl+P, `keyboard`), linhas 12 a 29.

```python
BACK_KEY: int = pygame.K_ESCAPE  # kept by the screens: it goes back, and in a match it pauses; never an action's
DEBUG_KEY: int = pygame.K_F3  # kept by the game: app.py switches the debug drawing with it, on any screen
RESERVED_KEYS: tuple[int, ...] = (BACK_KEY, DEBUG_KEY)


@dataclass(frozen=True, slots=True)
class KeyBindings:
    """Which key does each action, as pygame key codes. It is data: remapping the keys makes a new
    KeyBindings and changes no code."""

    up: int = pygame.K_w
    down: int = pygame.K_s
    left: int = pygame.K_a
    right: int = pygame.K_d
    turn_left: int = pygame.K_q  # anticlockwise on screen
    turn_right: int = pygame.K_e  # clockwise on screen
    charge: int = pygame.K_SPACE
    undo: int = pygame.K_u
```

**Dizer:** «As teclas estão todas num sítio só, nesta classe `KeyBindings`, em `keyboard.py`. Cada ação tem um campo com a tecla do pygame: `up` é o W, `charge` é o Espaço. Para jogar com as setas, muda-se `pygame.K_w` para `pygame.K_UP`, e assim para as outras três. Nenhum minijogo sabe que teclas existem: recebem comandos como "andar para a esquerda", por isso mudar as teclas não mexe em mais nada. O Esc e o F3 estão à parte, porque são do jogo e não de um jogador: o Esc volta atrás e o F3 liga o debug. Se alguém tentar dar uma dessas a uma ação, ou a mesma tecla a duas ações, o jogo recusa arrancar e diz porquê.»

**Perceber:**

- `pygame.K_w` é o número que o pygame dá à tecla W. Cada tecla tem o seu: `K_UP` é a seta para cima, `K_SPACE` o Espaço, `K_RETURN` o Enter.
- `@dataclass(frozen=True)` é uma forma curta de escrever uma classe que só guarda dados, e o `frozen` impede que os valores mudem depois de criada ([bases.md, Dataclasses](../../bases.md#dataclasses)).
- O `__post_init__` (linhas 31 a 36) corre logo depois de a classe ser criada e verifica duas coisas: que nenhuma tecla se repete e que nenhuma é o Esc ou o F3. Se falhar, lança um erro (`ValueError`) com a explicação.
- O teclado é um **controlador**: transforma teclas em comandos. A IA e a rede são controladores também, e dão os mesmos comandos. É por isso que o minijogo não sabe quem está a jogar (padrão Command, P4 pp.3–7). A paragem 3 segue este caminho até ao ecrã.

## Experimenta

Cada mudança faz-se, corre-se o jogo (`.venv\Scripts\python -m party`), vê-se e desfaz-se: Ctrl+Z no editor e guardar, ou, no GitHub Desktop, botão direito no ficheiro e «Discard changes».

1. **Jogar com as setas.** Em `keyboard.py`, linhas 22 a 25, troca `K_w`, `K_s`, `K_a`, `K_d` por `K_UP`, `K_DOWN`, `K_LEFT`, `K_RIGHT`. No hóquei, o taco anda com as setas. Os menus continuam a usar as setas e o Enter, porque os menus leem as teclas por outro caminho (os ecrãs, paragem 4). Os testes que carregam no W deixam de passar, porque testam com as teclas de origem; o jogo corre na mesma.
2. **Carregar com o Enter.** Linha 28: `charge: int = pygame.K_RETURN`. Na Pinta, segura-se o Enter para carregar. Também aqui falham os testes que carregam no Espaço.
3. **Debug no F1.** Linha 13: `DEBUG_KEY: int = pygame.K_F1`. O F3 deixa de fazer alguma coisa e o F1 passa a ligar o debug.
4. **A mesma tecla duas vezes (o jogo não arranca, de propósito).** Linha 29: `undo: int = pygame.K_w`. Ao correr, o jogo para logo com `ValueError: each action needs its own key`. É a verificação do `__post_init__` a fazer o seu trabalho: é melhor o jogo recusar arrancar do que o W fazer duas coisas ao mesmo tempo.

## Perguntas

<a id="p1-correr"></a>
**★ 1. Como se corre o jogo?**

<details><summary>Resposta</summary>

Na pasta do repositório, no terminal: `.venv\Scripts\python -m party`. O `-m party` diz ao Python para correr o pacote `party` como programa; o Python procura então o ficheiro `party/__main__.py`, que é o ponto de entrada. O `.venv` é o ambiente do projeto, com o pygame-ce instalado: assim o projeto usa sempre a versão certa, sem mexer no Python do PC.

</details>

<a id="p1-teclas"></a>
**★ 2. Onde se mudam as teclas? E se eu quiser jogar com as setas?**

<details><summary>Resposta</summary>

Em `party/core/keyboard.py`, na classe `KeyBindings` (linhas 17 a 29). Cada ação tem um campo com a tecla. Para as setas, troca-se `K_w`, `K_s`, `K_a`, `K_d` por `K_UP`, `K_DOWN`, `K_LEFT`, `K_RIGHT`. Não é preciso mudar mais nada, porque os minijogos não veem teclas, só comandos.

</details>

<a id="p1-f3"></a>
**★ 3. O que faz o F3, e onde está?**

<details><summary>Resposta</summary>

Liga e desliga o modo de debug, em qualquer ecrã. A tecla está em `keyboard.py`, linha 13 (`DEBUG_KEY`). Quem a trata é a função `switch_debug` em `party/app.py` (linha 202): quando o F3 desce, troca o `debug` do renderer de verdadeiro para falso e vice-versa. O F3 nunca chega aos ecrãs nem vira comando: é do jogo, não do jogador. Cada minijogo desenha o seu debug: no hóquei, as formas da física, as normais, a velocidade do disco e a grelha; na Pinta, o caminho da IA; na petanca, no nível fácil, os lançamentos que o MCTS experimentou. Em rede, no convidado, o ecrã da partida também mostra os contadores do desenho, quantas vezes a imagem parou, esperou ou saltou ([`08_rede.md`](08_rede.md)). Não recebe a tecla, só pergunta se o debug está ligado (`debug_on`, em `party/app.py`, linha 284).

</details>

<a id="p1-codigos"></a>
**★ 4. O que são os códigos do menu, e como funcionam?**

<details><summary>Resposta</summary>

No menu principal, escrever `coral`, `cobre` ou `ciano` muda as cores da Pinta. Os nomes vêm das paletas em `party/minigames/paint/renderer.py` (linha 53, `PALETTES`). Quem reconhece o que se escreveu é `party/core/codes.py`, uma máquina de estados **não determinista** (NDFA, P5 pp.11–13): `coral` e `cobre` começam ambos por «co», por isso, depois de «c» e «o», a máquina está em dois estados ao mesmo tempo, um em cada código, até a terceira letra decidir. A paragem 4 mostra o código.

</details>

**5. Porque é que o Esc e o F3 não podem ser teclas de uma ação?**

<details><summary>Resposta</summary>

Porque são do jogo, não de um jogador. O Esc volta atrás (no jogo, abre a pausa) e o F3 liga o debug. Se uma ação usasse o Esc, carregar nele pausava o jogo e fazia a ação ao mesmo tempo. Por isso estão em `RESERVED_KEYS` (linha 14), e o `__post_init__` recusa qualquer `KeyBindings` que as use.

</details>

**6. O que acontece se eu puser a mesma tecla em duas ações?**

<details><summary>Resposta</summary>

O jogo não arranca: dá `ValueError: each action needs its own key`. O `__post_init__` da `KeyBindings` compara o número de teclas com o número de teclas diferentes; se houver repetidas, lança o erro. Falha ao arrancar, com a explicação, em vez de deixar uma tecla fazer duas coisas a meio de uma partida.

</details>

**7. O que acontece se eu mudar de janela (alt-tab) a meio de uma partida?**

<details><summary>Resposta</summary>

Contra a IA, o jogo pausa sozinho: a janela perder o foco é um acontecimento do fluxo (`FOCUS_LOST`, em `party/core/flow.py`) que leva à pausa. Além disso, o teclado esquece todas as teclas (`let_go`, em `keyboard.py`, linha 95), porque o «largar» de uma tecla noutra janela nunca chega ao jogo, e sem isto o taco ficava a andar sozinho. Em rede, a partida não pausa: abre-se o menu da sala e a partida continua por baixo, porque o outro jogador continua a jogar.

</details>

**8. Porque é que em rede o Esc não pausa?**

<details><summary>Resposta</summary>

Porque há duas pessoas a jogar a mesma partida. Se um pudesse parar o tempo, parava-o também ao outro, sem ele querer. Em rede, o Esc abre o menu da sala por cima e a partida continua por baixo (ADR 0031).

</details>

**9. Para que serve o `--tap-to-charge`?**

<details><summary>Resposta</summary>

Para quem não consegue segurar uma tecla. Com ele, um toque no Espaço começa a carregar e o toque seguinte dispara. Os comandos que saem são os mesmos (`Charge` e `Release`), por isso os minijogos, a IA e a rede não mudam nada. É acessibilidade, e mostra a vantagem dos comandos: muda-se o controlador, o resto fica igual.

</details>

**10. Como ganha cada minijogo, e onde se muda isso?**

<details><summary>Resposta</summary>

O hóquei ganha-se aos 5 golos, a Pinta ao fim de 60 s pela maior área (pode empatar) e a petanca aos 5 pontos. Os valores estão nas regras de cada minijogo: o tempo da Pinta é `MATCH_SECONDS` em `party/minigames/paint/simulation.py` (linha 34). Os outros dois mostram-se nas paragens 5 e 7. A regra comum, «ganha quem chega primeiro a N pontos», está na base dos minijogos, em `party/core/minigame.py` (`_award_point`, linha 94).

</details>

**11. Porque é que não há dois jogadores no mesmo PC?**

<details><summary>Resposta</summary>

Foi uma decisão do desenho (`docs/design.md`, «A ideia»): cada PC tem um jogador, e o outro é a IA ou outro PC na rede. O motor não o impede: o ciclo de jogo recebe uma lista de controladores e não sabe de onde vêm. Mas o ecrã do jogo só entrega as teclas a um teclado, por isso teria de mudar para as dividir por dois.

</details>

**12. Na petanca, o que faz o U?**

<details><summary>Resposta</summary>

Desfaz o último lançamento do jogador, só contra a IA (ADR 0053). Antes de cada lançamento, a simulação guarda a mesa como estava; o U pede para a repor. É o «desfazer» da aula do padrão Command (P4 p.7): o comando `Undo` vai pelo mesmo caminho que os outros.

</details>

**13. Porque é que na petanca não se anda?**

<details><summary>Resposta</summary>

Porque, como na petanca a sério, lança-se sempre de dentro de um círculo (`docs/design.md`). Só se roda a pontaria e se carrega a força.

</details>

**14. A arte é avaliada? Porque é que o jogo é desenhado assim?**

<details><summary>Resposta</summary>

Não; o docente disse em aula que a arte não conta. Quase tudo é desenhado por código a partir das formas da física: o que se vê é o que colide. As imagens que existem (o fundo do menu e a faísca dos toques) e os sons foram gerados por scripts em `tools/` (paragem 2).

</details>
