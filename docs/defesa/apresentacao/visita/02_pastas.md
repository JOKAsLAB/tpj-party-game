# Paragem 2: as pastas

**Em resumo:** o projeto tem três partes: o jogo (`party/`), as provas de que funciona (`tests/` e `tools/`) e a documentação (`docs/`). Dentro do jogo, o motor partilhado fica de um lado e cada minijogo na sua pasta, e todas as pastas de minijogo têm a mesma forma. Quem percebe a arrumação sabe onde procurar qualquer coisa, mesmo o que não decorou.

## A árvore

**Abrir:** o explorador de ficheiros do VS Code (Ctrl+Shift+E), com as pastas `party`, `party/core` e `party/minigames/hockey` abertas.

```text
party_game/
├── party/                    o jogo
│   ├── __main__.py           o arranque: python -m party começa aqui
│   ├── app.py                monta todas as peças e tem o ciclo principal
│   ├── screens.py            um objeto por ecrã: menus, jogo, pausa, fim, salas
│   ├── core/                 o motor partilhado pelos três minijogos
│   ├── physics/              a física: corpos, mundo, colisões
│   ├── minigames/
│   │   ├── hockey/           hóquei
│   │   ├── paint/            Pinta a arena
│   │   └── petanque/         petanca
│   ├── net/                  a rede: salas, lobby, envio por UDP
│   ├── ui/                   a árvore da interface: painéis e o que vai dentro
│   └── assets/               2 imagens (PNG) e 12 sons (WAV)
├── tests/                    os testes, um ficheiro por módulo
├── tools/                    medições, e os scripts que geram as imagens, os sons e os pesos da rede neuronal
├── prototypes/network/       o primeiro protótipo da rede, do arranque do projeto
├── docs/
│   ├── design.md             o jogo: os três minijogos e onde entra cada tópico da matéria
│   ├── ROADMAP.md            marcos, datas e regras de trabalho
│   ├── decisoes/             62 ADR, uma decisão por ficheiro
│   └── defesa/               a matéria explicada no nosso código
├── README.md                 a montra: o que é, como correr, arquitetura, medições, créditos
└── requirements.txt          a biblioteca de que o jogo precisa: pygame-ce 2.5.8
```

<a id="p2-arrumacao"></a>
**Dizer:** «O projeto tem três partes. O jogo está todo em `party`. Os testes e as ferramentas de medição estão em `tests` e `tools`, e a documentação em `docs`. Dentro de `party`, o `core` é o motor que os três minijogos partilham: o ciclo de jogo, os comandos, o formato do estado, o teclado, os eventos, o som. A física está à parte, em `physics`, e a rede em `net`. Cada minijogo tem a sua pasta, e as três pastas têm a mesma forma: um `state.py` com a fotografia de cada tick, um `simulation.py` com as regras, um `renderer.py` que desenha e um `ai.py` com a IA. Os tipos de coisas, como os obstáculos ou as pedras, estão em ficheiros `.json` ao lado. Por isso, se quiserem mudar uma regra do hóquei, está em `hockey/simulation.py`; se for o desenho, em `hockey/renderer.py`. O `app.py` é o único sítio que conhece todas as peças e as liga; as outras pastas não se conhecem umas às outras.»

**Perceber:**

- Uma **pasta com código Python** chama-se **pacote**, e cada ficheiro `.py` é um **módulo** ([bases.md, Módulos e imports](../../bases.md#módulos-e-imports)). `party.core.loop` quer dizer «o ficheiro `loop.py`, na pasta `core`, dentro de `party`».
- Os ficheiros `__init__.py` vazios marcam uma pasta como pacote. Não têm código.
- **Quem importa quem:** os minijogos usam o `core` e a `physics`; o `core`, a `physics` e a `ui` nunca importam um minijogo, a rede nem o `app.py`. A física só importa a própria física. É isto que deixa juntar um minijogo sem mexer no motor.
- O `app.py` é a **raiz de composição**: o sítio onde se criam os objetos e se ligam uns aos outros (o teclado ao ecrã do jogo, os renderers aos minijogos, o som aos eventos). Por isso é comprido (592 linhas) e importa quase tudo.

## As pastas dos minijogos

| Ficheiro | Hóquei | Pinta | Petanca | O que é |
|---|---|---|---|---|
| `state.py` | ✓ | ✓ | ✓ | a fotografia de um tick, imutável |
| `simulation.py` | ✓ | ✓ | ✓ | as regras: recebe as intenções, avança um tick |
| `renderer.py` | ✓ | ✓ | ✓ | o desenho, a partir dos estados |
| `ai.py` | ✓ | ✓ | ✓ | a IA, como mais um controlador |
| dados `.json` | `obstacles`, `powerups` | `shots` | `stones`, `net` | os tipos de coisas, lidos ao arrancar |
| próprios | `bytecode`, `debug`, `sounds` | `arena`, `pathfinding`, `codec`, `drops`, `player` | `search`, `mcts`, `room` | o que só esse minijogo tem |

Os ficheiros próprios são onde está a matéria que só esse minijogo usa: o bytecode dos power-ups no hóquei, o A\* e a geração da arena na Pinta, o MINIMAX, o MCTS e a rede neuronal na petanca.

<a id="p2-sem-pygame"></a>
## As regras não usam o pygame

**Abrir:** Ctrl+Shift+F e procurar `import pygame`.

**Dizer:** «O pygame só aparece no desenho, no teclado, no som e nas imagens: os `renderer.py`, o `keyboard.py`, o `app.py`, o `screens.py`. As regras, a física, a IA e a rede são Python puro, sem pygame. Isto deixa testar as regras sem abrir uma janela, e deixa a IA correr a física para prever onde o disco vai, sem desenhar nada. A procura da petanca simula centenas de lançamentos por jogada: com o desenho misturado nas regras, isso não era possível.»

**Perceber:** a procura mostra 14 ficheiros. Treze usam o pygame: o arranque, o `app.py`, o `screens.py`, os três renderers, o debug do hóquei, o teclado, os eventos, o HUD, as imagens, o som e a árvore da interface. O 14.º, o `services.py`, só o nomeia: na docstring e para o verificador de tipos, dentro de um `if TYPE_CHECKING`, que não corre a jogar. Nenhum `simulation.py`, `state.py`, `ai.py`, nenhum ficheiro da física nem da rede.

<a id="p2-json"></a>
## Os dados em JSON

**Abrir:** `party/minigames/hockey/obstacles.json`, e ao lado `obstacles.py`, linha 12.

**Dizer:** «Os tipos de coisas estão em ficheiros JSON: os obstáculos e os power-ups do hóquei, os tipos de disparo da Pinta, as pedras da petanca e os pesos da rede neuronal. Cada `.py` com o mesmo nome lê o seu JSON ao arrancar e verifica-o. Para juntar um obstáculo, escreve-se mais uma entrada no JSON; o código não muda. Na matéria, isto é o padrão **Type Object** (P4 pp.30–31): o tipo de uma coisa é um objeto feito de dados, e não uma classe nova no código.»

**Perceber:** a paragem 5 abre o `obstacles.json` e muda-o à frente do docente.

## Os assets: imagens e sons

**Abrir:** `party/assets/`.

**Dizer:** «Há duas imagens, o fundo do menu e a folha da faísca que aparece quando o disco bate, e doze sons. Foram gerados por scripts nossos, em `tools/make_images.py` e `tools/make_sounds.py`, por isso não há licenças de terceiros. Para mudar uma imagem ou um som, troca-se o ficheiro em `party/assets/`, com o mesmo nome, ou muda-se o script e corre-se outra vez (`python -m tools.make_images`, `python -m tools.make_sounds`). Se faltar um ficheiro, o jogo não para: sem as imagens desenha tudo por código, e sem os sons fica em silêncio, com um aviso no terminal.»

**Perceber:** o jogo pede o som e as imagens a um **Service Locator** (P4 pp.36–37, em `party/core/services.py`). Se carregar os ficheiros falhar, o locator fica com um serviço «nulo», que não faz nada, e o resto do jogo nem dá pela diferença. A paragem 4 mostra isto no código.

<a id="p2-testes"></a>
## Os testes

**Abrir:** a pasta `tests/`, por exemplo `tests/test_loop.py`.

**Dizer:** «Há um ficheiro de testes por módulo, 64 ao todo, com 1335 testes. Correm com `python -m unittest discover -s tests -t .` em menos de um minuto. Para testar um módulo novo, cria-se um `tests/test_<módulo>.py`, e o `discover` encontra-o sozinho, pelo nome. Testam as regras, a física, a IA e a rede sem janela, porque essas partes não usam o pygame. Há também um teste rápido de fumo, o smoke test, que entra em cada minijogo pelo menu e joga 5 segundos sem janela: `python -m party --smoke 5`.»

**Perceber:** um **teste** é uma função que chama o código com um caso conhecido e confirma o resultado: «um disco parado 3 s é servido de novo», por exemplo. O **smoke test** só confirma que o jogo arranca e corre sem rebentar, e que o ciclo mantém o tempo. Os testes e as ferramentas ficam no repositório e correm, mas não se explicam na defesa (ADR 0062).

## Experimenta

1. **Mudar o título da janela.** Em `party/app.py`, linha 74: `WINDOW_TITLE: str = "Party game TPJ"`. Corre o jogo: o título da janela muda.
2. **Tirar as imagens.** Em `party/core/images.py`, linha 10, muda `"images"` para `"imagens"` (uma pasta que não existe). Corre o jogo: aparece um aviso no terminal, o menu fica sem a imagem de fundo e o jogo corre na mesma.
3. **Tirar os sons.** Em `party/core/mixer_audio.py`, linha 11, muda `"sounds"` para `"sons"`. O jogo corre em silêncio, com um aviso. Nesta mudança e na anterior, os testes das imagens e dos sons falham, porque procuram os ficheiros na pasta de origem; o jogo corre na mesma.
4. **Correr os testes.** No terminal: `.venv\Scripts\python -m unittest discover -s tests -t .`. No fim deve aparecer `OK`.

## Perguntas

<a id="p2-arrumacao-pergunta"></a>
**★ 1. Como está arrumado o projeto?**

<details><summary>Resposta</summary>

Em três partes: o jogo em `party/`, os testes e as ferramentas em `tests/` e `tools/`, e a documentação em `docs/`. Dentro do jogo, o `core/` é o motor partilhado, a `physics/` é a física, a `net/` é a rede, a `ui/` é a árvore da interface, e cada minijogo tem a sua pasta em `minigames/`, todas com a mesma forma (`state`, `simulation`, `renderer`, `ai` e os JSON). O `app.py` liga tudo.

</details>

<a id="p2-sem-pygame-pergunta"></a>
**★ 2. Porque é que as regras não usam o pygame?**

<details><summary>Resposta</summary>

Para as regras se poderem correr sem janela. Isso dá três coisas: os testes correm em segundos; a IA pode simular a física para prever o futuro (o hóquei prevê o disco, a petanca simula lançamentos inteiros); e o anfitrião de uma partida em rede corre as mesmas regras que o jogo contra a IA. O pygame fica no desenho, no teclado, no som e nas imagens.

</details>

<a id="p2-json-pergunta"></a>
**★ 3. Para que servem os ficheiros JSON?**

<details><summary>Resposta</summary>

Guardam os tipos de coisas como dados: os obstáculos e os power-ups do hóquei, os disparos da Pinta, as pedras da petanca e os pesos da rede neuronal. É o padrão Type Object (P4 pp.30–31): um tipo novo é uma entrada nova no JSON, sem classe nova nem código novo. Cada JSON é lido e verificado ao arrancar pelo `.py` com o mesmo nome; um erro no ficheiro aparece logo ao abrir o jogo, com a explicação.

</details>

<a id="p2-testes-pergunta"></a>
**★ 4. Como se correm os testes, e o que testam?**

<details><summary>Resposta</summary>

`.venv\Scripts\python -m unittest discover -s tests -t .`, na pasta do repositório. São 1335 testes em 64 ficheiros, um por módulo, com o `unittest` que vem com o Python. Testam as regras, a física, a IA, a rede e o fluxo dos ecrãs. O smoke test (`python -m party --smoke 5`) é diferente: joga 5 segundos de cada minijogo sem janela e confirma que o ciclo manteve o tempo.

</details>

<a id="p2-quarto-minijogo"></a>
**★ 5. Se eu quiser um quarto minijogo, o que crio e onde o ligo?**

<details><summary>Resposta</summary>

Cria-se uma pasta em `party/minigames/` com a mesma forma das outras: um `state.py` (a fotografia), um `simulation.py` com uma classe que herda de `Minigame` e escreve as regras no `_play` (Subclass Sandbox, P4 pp.28–29), um `renderer.py` e um `ai.py`. Depois liga-se em três ficheiros: um valor novo em `MinigameId` (`party/core/state.py`, linha 27), o nome no menu (`party/screens.py`, linha 45) e, no `app.py`, a IA (`AGAINST_AI`, linha 153), o renderer (linha 549) e, para a rede, `NETWORKED` e `ROOM_MATCHES` (linhas 158 e 341). Para encontrar todos os sítios ao vivo: Ctrl+Shift+F com `MinigameId.PETANQUE`. O motor, a física e a rede não mudam.

</details>

**6. O que é o `app.py`, e porque é tão grande?**

<details><summary>Resposta</summary>

É o sítio onde se criam as peças e se ligam umas às outras: a janela, o teclado, os renderers, os ecrãs, o som, as salas da rede. Também tem o ciclo principal (a função `run`, linha 529). Como conhece tudo, é o ficheiro que importa quase todos os outros; em troca, os outros não precisam de se conhecer. As peças recebem o que precisam de fora, pelo construtor, em vez de o irem buscar sozinhas.

</details>

**7. Porque é que o `core` nunca importa os minijogos?**

<details><summary>Resposta</summary>

Porque o motor tem de servir para qualquer minijogo. Se o `core` importasse o hóquei, um minijogo novo obrigava a mudar o motor. Assim, o motor define os contratos (o que é um comando, um estado, um minijogo) e os minijogos cumprem-nos. É baixo acoplamento (P3): as dependências vão num só sentido.

</details>

**8. O que é um pacote, um módulo e o `__init__.py`?**

<details><summary>Resposta</summary>

Um módulo é um ficheiro `.py`. Um pacote é uma pasta de módulos, marcada por um ficheiro `__init__.py` (aqui, vazios). Escreve-se `from party.core.loop import TICK_RATE` para ir buscar a constante `TICK_RATE` ao módulo `loop`, no pacote `core`, dentro de `party`. Mais em [bases.md, Módulos e imports](../../bases.md#módulos-e-imports).

</details>

**9. O que acontece se faltar uma imagem ou um som?**

<details><summary>Resposta</summary>

O jogo continua. As imagens e o som chegam por um Service Locator (`party/core/services.py`). Se carregar os ficheiros falhar, o `app.py` deixa ficar o serviço nulo, que não faz nada (`start_images` e `start_audio`, linhas 455 a 478), e escreve um aviso no terminal. Sem imagens, desenha-se tudo por código (ADR 0060); sem som, joga-se em silêncio (ADR 0055).

</details>

**10. De onde vieram as imagens e os sons?**

<details><summary>Resposta</summary>

Foram gerados por scripts nossos: `tools/make_images.py` faz os PNG e `tools/make_sounds.py` faz os WAV, a partir de `tools/sounds.json`. Não há assets de terceiros, por isso não há licenças a cumprir. Os créditos estão no `README.md`.

</details>

**11. O que é o `requirements.txt`? Porquê pygame-ce e não pygame?**

<details><summary>Resposta</summary>

É a lista das bibliotecas de que o jogo precisa, com a versão fixa: `pygame-ce==2.5.8`. O pygame-ce é a versão mantida pela comunidade do pygame, e o pacote `pygame` não tem versão pronta para o Python 3.14 no Windows. No código importa-se na mesma com `import pygame`.

</details>

**12. O que é o `.venv`, e porque não vai para o git?**

<details><summary>Resposta</summary>

É um ambiente Python só deste projeto, com o pygame-ce instalado lá dentro. Assim, o projeto não depende do que está instalado no PC. Não vai para o git (está no `.gitignore`) porque se recria em segundos a partir do `requirements.txt`, e tem ficheiros que só servem naquele PC.

</details>

**13. O que é um ADR? Dá um exemplo.**

<details><summary>Resposta</summary>

Architecture Decision Record: um ficheiro curto por decisão, com o contexto, as opções, a escolha, as consequências, a data e quem decidiu. Estão em `docs/decisoes/`, 62 ao todo. Exemplo: o ADR 0008 decide que o minijogo é uma simulação pura, que recebe comandos e publica um estado imutável, lido pelo desenho, pela IA e pela rede.

</details>

**14. O que há em `tools/`? Faz parte do jogo?**

<details><summary>Resposta</summary>

Não faz parte do jogo: o jogo nunca importa nada de lá. Tem as medições (`measure_tick.py`, `measure_gjk.py` e outras), que dão os números do README, e os scripts que geram as imagens, os sons e os pesos da rede neuronal da petanca (`train_petanque_net.py`, que escreve o `net.json`).

</details>

**15. O que é o `prototypes/network`?**

<details><summary>Resposta</summary>

O primeiro protótipo da rede, feito no arranque do projeto: dois PCs encontram-se por multicast e trocam mensagens por TCP e UDP. Serviu para provar que a rede funcionava antes de a pôr no jogo. Está explicado no seu `README.md`.

</details>

**16. Porque é que há um `__main__.py`?**

<details><summary>Resposta</summary>

É o que o Python corre quando se escreve `python -m party`. Lê as opções da linha de comandos (`--smoke`, `--tap-to-charge`) e chama a função `run` do `app.py`. Tem também o smoke test: as teclas que levam o menu até cada minijogo estão em `SMOKE_RUNS` (linha 16).

</details>

**17. Porque é que o `screens.py` é tão comprido?**

<details><summary>Resposta</summary>

Porque tem um objeto por ecrã: menu principal, escolher minijogo, escolher modo, criar sala, procurar sala, entrar, lobby, jogo, pausa, fim, partida em rede, menu da sala e fim em rede. Cada ecrã sabe o que as teclas querem dizer nele e o que desenhar. A paragem 4 mostra como o fluxo passa de um para o outro.

</details>

**18. Onde estão as regras de trabalho e de código do projeto?**

<details><summary>Resposta</summary>

No `CLAUDE.md`, na raiz: a stack, as regras de código (type hints, nada de números soltos, regras sem pygame e com testes), como se trabalha com issues e PR, e como se explica o código para a defesa. O `docs/ROADMAP.md` tem os marcos e a ordem de trabalho.

</details>

**19. O que é um engine? O vosso motor é um, e porque não usaram o Godot?**

<details><summary>Resposta</summary>

A palavra serve para três coisas (P9 p.2): motores de aplicações, como o React Native; motores de desenho, que só desenham, como o Falcor; e frameworks completos, como o Unreal, o Unity e o Godot. A P9 p.3 junta-lhe a ideia de uma plataforma onde uma equipa inteira contribui para o mesmo produto. O nosso motor não é nenhum dos três: é o código que os três minijogos partilham (o ciclo, as teclas, a física, os eventos, a rede), sem editor, escrito sobre o pygame-ce. Não usámos um engine porque ele traz esse código já feito, e a matéria da cadeira (o Game Loop, a física, a rede, as máquinas de estados) tinha de estar em código nosso, para se poder mostrar e explicar.

</details>

**20. O que é o SDL, e que bibliotecas de base há?**

<details><summary>Resposta</summary>

Uma biblioteca de base faz uma só parte do trabalho de um engine. A P11 p.10 dá quatro tipos: gráficos (DirectX, OpenGL, Vulkan), input (SDL, GLFW), som (OpenAL, FMOD) e física (Box2D, Bullet). O SDL é uma biblioteca multimédia escrita em C: dá a janela, o teclado, o desenho 2D e o som (P11 p.14). O pygame-ce embrulha o SDL para Python. Dele usamos os gráficos, o input e o som. A física é nossa, porque é a matéria da P6. Porquê o pygame-ce e não o pygame: pergunta 11.

</details>

**21. Que subsistemas tem um engine, e onde estão no vosso código?**

<details><summary>Resposta</summary>

São as partes de um engine, cada uma com uma tarefa. A P9 dá o desenho (p.10), a física (p.11), o som (p.12), o scripting (p.13), a IA (p.14), a rede (p.15) e o scene graph (p.16). No nosso: o desenho nos `renderer.py` e no `hud.py`; a física em `party/physics/`; o som no `mixer_audio.py`, pedido pelo Service Locator; a IA nos `ai.py` de cada minijogo, com o A\* da Pinta em `pathfinding.py` e, na petanca, o MINIMAX em `search.py`, o MCTS em `mcts.py` e a rede neuronal em `net.py`; a rede em `party/net/`; o scene graph em `party/ui/`, uma árvore de nós que dá os menus e o marcador. O scripting são os power-ups do hóquei: pequenos programas no `powerups.json`, corridos pelo bytecode (paragem 5). O README tem a tabela completa, na secção «Pacotes, dependências e subsistemas».

</details>

**22. Que formas dá a P9 para ligar as partes, e quais usam?**

<details><summary>Resposta</summary>

Três (P9 p.4): atores feitos de componentes, Singletons que todos leem, e middleware a que as partes se inscrevem. O ator com componentes é o jogador da Pinta (`Movement`, `Aim` e `Launcher`, paragem 6). Singletons não há, por regra do projeto: o Service Locator é o único ponto global. O middleware são os eventos de jogo, o `GameEvents`, onde o fluxo, o HUD e o som se inscrevem (paragem 3, secção 9).

</details>

**23. O que é a coesão, que tipos há, e onde estão no vosso código?**

<details><summary>Resposta</summary>

É quanto cada peça faz uma só coisa (P3 pp.5–7). A P3 dá seis tipos, do mais desejável ao menos: funcional, informacional, procedimental, temporal, lógica e coincidental. O `landing_point` da Pinta, que só calcula onde a bola cai, é funcional. O `PhysicsWorld`, que junta os corpos e as operações sobre eles, é informacional. A `run`, no `app.py`, que arranca, corre e fecha o jogo, tem duas. É procedimental, porque os passos têm uma ordem obrigatória: o mixer pede-se antes do `pygame.init` (linhas 537 e 538), e as imagens só depois da janela, porque o `convert` precisa do formato dela (linha 542). E é temporal, porque junta o que tem de acontecer à mesma altura: o arranque e a limpeza no `finally` (linha 588). Coincidental, não há.

</details>

**24. O que é o acoplamento, e quais são os vossos pontos fracos?**

<details><summary>Resposta</summary>

É quanto uma peça depende de outra (P3 pp.8–9). O nosso é sobretudo de dados: entram comandos no minijogo e sai um estado imutável. Há dois pontos fracos, que ficaram de propósito. O Service Locator é acoplamento common, um objeto global, só para o som e as imagens (ADR 0034 e 0060). Os renderers são stamp: recebem o estado inteiro e usam só uma parte, o preço de um só contrato para o desenho, a IA, o som e a rede (ADR 0008).

</details>

**25. O que é a herança, e quando escolheram composição?**

<details><summary>Resposta</summary>

Uma classe filha fica com o que a mãe tem e acrescenta o seu (P3 p.12). Os três minijogos herdam da `Minigame`. A cadeia mais funda é a dos ecrãs das salas: `Screen` → `PanelScreen` → `RoomScreen` → `HostRoomScreen`. Usa-se herança quando a filha é um caso da mãe: o hóquei é um minijogo. Usa-se composição quando as partes variam umas sem as outras: o jogador da Pinta junta mover, apontar e disparar, em três componentes (ADR 0041).

</details>
