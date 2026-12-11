<!-- Regras comuns para o Claude Code dos dois membros do grupo. Vai no git: o que mudar aqui chega aos dois com git pull, por isso muda-se por PR, como o código. Preferências pessoais ficam no CLAUDE.local.md de cada um, que o git ignora. Os comentários HTML não chegam ao modelo. -->

# Party game (TPJ)

@docs/ROADMAP.md

## Enquadramento

- Cadeira: Tópicos de Programação para Jogos (TPJ), Mestrado em Desenvolvimento de Jogos Digitais, Universidade de Aveiro, 2026/27. O projeto vale 50% da nota; os outros 50% são um teste escrito.
- Grupo: dois alunos, com os nomes no `README.md`. Ninguém é dono de nada: as tarefas são issues do GitHub, por milestone, e quem pega numa põe-se como responsável. As regras de trabalho e as dos contratos estão no `docs/ROADMAP.md` (ADR 0023). Os commits ficam com o nome de quem os fez.
- Entrega: 21 dez 2026.
- Defesa: oral. Os dois explicam o projeto todo: os tópicos da matéria e as decisões, não a sintaxe.
- Regime de IA: vibe coding. O docente pediu em aula que o código seja escrito por IA (não há registo escrito disto). O Claude escreve o código; os alunos têm de o perceber e defender.
- A arte não é avaliada (dito em aula). O esforço vai para o código e para a matéria: desenha-se por código a partir das formas da física, e as imagens em PNG geradas por script são extra, só no M4.

## Identidade

- Conceito: três minijogos 2D de arena vista de cima (hóquei, Pinta a arena, petanca) para dois jogadores, como os jogos de dois de telemóvel: escolhe-se o minijogo e o modo (em rede ou contra a IA), joga-se, e no fim há revanche ou sair (ADR 0005).
- Pilares: a matéria lecionada toda, sem repetir tópicos; rede e IA em todos os minijogos, com o mesmo código de jogo; minijogos coerentes entre si (vista, física e controlos partilhados).

## Stack

- Python 3.14 e pygame-ce 2.5.8 (`requirements.txt`). O pacote é `pygame-ce`: `pip install pygame` instala outra biblioteca. No código importa-se na mesma com `import pygame`.
- Ambiente: `python -m venv .venv`, ativar, `pip install -r requirements.txt`.
- Testes: `unittest` da biblioteca padrão, em `tests/`. Na raiz do repositório, com o `.venv` ativo: `python -m unittest discover -s tests -t .`
- Jogar: `python -m party`, na raiz do repositório, com o `.venv` ativo.
- Smoke test: `python -m party --smoke 5`. Para cada minijogo, entra numa partida pelo menu (as teclas de cada um estão no `SMOKE_RUNS` de `party/__main__.py`) e joga 5 s sem janela real (`SDL_VIDEODRIVER=dummy`), porque 3 s não chegam a um serviço do hóquei. Passa, com código de saída 0, se em todos o loop fizer pelo menos 90% dos ticks que esse tempo vale e nunca mais do que o tempo real que passou.
- Repositório: GitHub, privado, os dois com acesso. Fora do git: `.venv/`, o `CLAUDE.local.md` de cada um, na raiz (é o único sítio onde o Claude Code o lê), e o `.claude/ESTADO.md` e o `.claude/uso_de_ia.md`.
- Não ler: `.venv/`, `__pycache__/`.

## Mapa

- `party/`: o código do jogo. `core/` tem os comandos, os controladores e o formato do estado; `physics/`, a física; `minigames/`, um pacote por minijogo.
- `tests/`: os testes, um ficheiro por módulo (`test_<módulo>.py`); os dos minijogos, da física e dos ecrãs levam o pacote à frente (`test_hockey_`, `test_paint_`, `test_petanque_`, `test_physics_`, `test_screens_`). Os auxiliares que vários ficheiros usam: `doubles.py`, `screen_doubles.py` e `wcag.py`.
- `tools/`: ferramentas de medição, fora do jogo (`python -m tools.measure_tick`).
- `docs/design.md`: o jogo, os três minijogos, o motor, a rede e onde entra cada tópico da matéria, com as páginas dos slides.
- `docs/ROADMAP.md`: marcos, datas, regras de trabalho e ordem de corte. As tarefas são as issues do GitHub.
- `docs/decisoes/`: ADRs, uma decisão por ficheiro.
- `docs/defesa/`: a matéria da cadeira explicada tal como está no nosso código. É o material de estudo para a defesa.
- `README.md`: a montra do projeto (o que é, como correr, arquitetura, medições, créditos).

## Arquitetura

- Ver `docs/design.md`, secções "Motor" e "Rede". O PC que cria a sala é o anfitrião e corre a simulação; os comandos de tempo real vão por UDP (ADR 0026).
- O minijogo é uma simulação pura: recebe comandos, avança um tick e publica um `State` imutável, que o desenho, a IA e a rede leem (ADR 0008).

## Regras de código

- Código, nomes, commits e branches em inglês; documentação em português.
- Type hints em todas as funções, métodos e atributos.
- Sem números mágicos: constantes com nome, ou dados em JSON quando são tipos de objeto (Type Object).
- Regras de jogo, física e IA em Python puro, sem pygame, e com testes. O pygame fica no desenho, no input e no som.
- A física corre em passo fixo; o desenho lê o estado e nunca o altera.
- Sem Singletons: o áudio chega pelo Service Locator; a rede, pelo construtor (ADR 0028).
- Nos caminhos quentes não se criam objetos a cada frame (as gotas da Pinta vivem em arrays).
- Otimizar só com medição antes e depois; os números vão para `docs/defesa/` e para o README.
- A docstring da classe ou função que implementa um padrão ou algoritmo da matéria diz qual é e de que aula vem (ex.: `Command (P4).`), para se chegar do tópico ao código com uma pesquisa.
- Sem código morto, comentado ou `print` de debug.
- Bug: primeiro um teste que falha, depois a correção. Nunca desativar nem enfraquecer testes.

## Fluxo de trabalho

- Antes de começar: `git pull` e, nas issues do milestone em curso, a primeira livre cujas dependências já estão na `main`. Quem pega põe-se como responsável antes de criar o ramo. Nos contratos, seguem-se as regras do roadmap.
- Uma tarefa por branch (`feat/…`, `fix/…`, `docs/…`) e PR para `main`, lido pelos dois antes do merge. A `main` corre sempre.
- Commits em Conventional Commits (`feat:`, `fix:`, `refactor:`, `perf:`, `test:`, `docs:`).
- A descrição do PR diz o que muda, porquê e que tópicos da matéria cobre.
- Decisões que afetam o projeto ou a defesa ficam num ADR em `docs/decisoes/`, com até 15 linhas: contexto, opções, decisão, consequências, data e quem decidiu.
- Imagens e sons de terceiros ou gerados por IA: fonte e licença na secção Créditos do README.
- Cada um regista o seu uso de IA num `.claude/uso_de_ia.md` seu, fora do git; é a base da declaração de uso de IA.

## Explicar para a defesa

`docs/defesa/` explica o projeto de duas maneiras, e uma aponta para a outra. A entrada é o `docs/defesa/README.md`: o projeto em poucos minutos, o caminho de um tick, a ordem de leitura, o mapa do código e os tópicos por aula. O Python que o código usa explica-se uma vez, do zero, em `docs/defesa/bases.md`.

Para quem programa pouco, sem cortar matéria. Em todos os ficheiros de `docs/defesa/`:

- No topo, "Em resumo": 2 a 3 frases que alguém que não programa percebe.
- Antes de cada excerto, numa frase, o problema que aquele bloco resolve; depois, a explicação linha a linha.
- Cada termo técnico explica-se na primeira vez que aparece no ficheiro: primeiro em palavras simples, com um exemplo do dia a dia quando ajuda, e só depois o nome da matéria e a página do slide. O Python liga para a secção do `bases.md`, em vez de se repetir.
- Frases curtas, uma ideia por ponto. A profundidade fica toda, por camadas: o simples, o termo, o pormenor (alternativas, PEPs, números).
- Cada tópico acaba com "O que dizer na defesa": 2 a 3 frases para dizer em voz alta, com os termos da matéria.

Por aula: um ficheiro por aula da matéria e um índice (`docs/defesa/README.md`) que liga cada tópico ao código. Para cada tópico:

1. O conceito, explicado de raiz, com a página do slide e, quando ajuda, um exemplo pequeno em Python testado.
2. Onde está no nosso código (ficheiro, classe, função), com um excerto curto das linhas que importam e a ligação para a explicação desse ficheiro.
3. Porquê assim, e a alternativa que ficou de lado.
4. Números, quando há medições.
5. Perguntas que o júri pode fazer, com a resposta.

Só o código do jogo (`party/`) se explica e se entrega. Os testes e as ferramentas de medição (`tests/`, `tools/`) ficam no repositório e correm, mas não se explicam nem se entregam (ADR 0062).

Por ficheiro de código: `docs/defesa/codigo/` tem um `.md` para cada `.py` de `party/`, no mesmo caminho (`a/b.py` explica-se em `docs/defesa/codigo/a/b.md`; os `__init__.py` vazios não contam). Explica o ficheiro quase linha a linha, bloco a bloco, com o excerto à frente, e diz em cada bloco a aula e a página do slide. Acaba com uma tabela da matéria usada e com as perguntas que o docente pode fazer, com resposta. O modelo é a explicação do protótipo de rede, em `prototypes/network/README.md`; os protótipos explicam-se assim, no seu README, e não em `docs/defesa/codigo/`.

Explicação completa e com código; um resumo dos slides não chega. O que não vem dos slides diz-se.

## No fim de cada tarefa

- No mesmo PR que muda o código atualizam-se o ficheiro da aula em `docs/defesa/` e a explicação de cada ficheiro de código tocado em `docs/defesa/codigo/`, excertos incluídos.
- O Claude diz que ficheiros tocou, como testar, e os 2 ou 3 pontos que os dois têm de saber explicar.
- A issue fecha com o merge do PR, que diz `Closes #N`.
