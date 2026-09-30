# Party game (TPJ)

Party game 2D em rede, em Python com pygame-ce, para a cadeira de Tópicos de Programação para Jogos do Mestrado em Desenvolvimento de Jogos Digitais da Universidade de Aveiro (2026/27). Tem três minijogos de arena vista de cima, hóquei no gelo, Pinta a arena e petanca, que se jogam contra outro PC na rede ou contra a IA.

Estado: em planeamento. O plano está no [ROADMAP.md](ROADMAP.md).

## Grupo

- Joaquim Martins ([@JOKAsLAB](https://github.com/JOKAsLAB))
- [@AntoniovonHafe](https://github.com/AntoniovonHafe)

## Documentação

- [design.md](design.md): o jogo, os minijogos, o motor, a rede e onde entra cada tópico da matéria.
- [ROADMAP.md](ROADMAP.md): marcos, datas e tarefas.
- [decisoes/](decisoes/): decisões de desenho e de arquitetura, uma por ficheiro.
- [defesa/](defesa/): a matéria da cadeira explicada tal como está no código.

## Como correr

Precisa de Python 3.14.

```
python -m venv .venv
.venv\Scripts\activate          # Windows
source .venv/bin/activate       # Linux e macOS
pip install -r requirements.txt
```

Ainda não há jogo para arrancar. O comando entra aqui com o motor (M1).

## Uso de IA

O código é escrito por IA (Claude Code), como o docente pediu em aula. As regras que o Claude segue neste repositório estão no [CLAUDE.md](CLAUDE.md). A explicação de cada tópico e de cada decisão está em [defesa/](defesa/) e em [decisoes/](decisoes/).
