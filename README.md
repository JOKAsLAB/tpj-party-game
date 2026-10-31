# Party game (TPJ)

Party game 2D em rede, em Python com pygame-ce, para a cadeira de Tópicos de Programação para Jogos do Mestrado em Desenvolvimento de Jogos Digitais da Universidade de Aveiro (2026/27). Tem três minijogos de arena vista de cima, hóquei no gelo, Pinta a arena e petanca, que se jogam contra outro PC na rede ou contra a IA.

Estado: em desenvolvimento (M1, motor). O plano está no [docs/ROADMAP.md](docs/ROADMAP.md).

## Grupo

- Joaquim Martins ([@JOKAsLAB](https://github.com/JOKAsLAB))
- [@AntoniovonHafe](https://github.com/AntoniovonHafe)

## Documentação

Está toda em [docs/](docs/):

- [design.md](docs/design.md): o jogo, os minijogos, o motor, a rede e onde entra cada tópico da matéria.
- [ROADMAP.md](docs/ROADMAP.md): marcos, datas e tarefas.
- [decisoes/](docs/decisoes/): decisões de desenho e de arquitetura, uma por ficheiro.
- [defesa/](docs/defesa/): a matéria da cadeira explicada tal como está no código.

## Como correr

Precisa de Python 3.14.

```
python -m venv .venv
.venv\Scripts\activate          # Windows
source .venv/bin/activate       # Linux e macOS
pip install -r requirements.txt
```

Com o `.venv` ativo, na raiz do repositório:

```
python -m party                              # jogar (por agora, a arena do hóquei com os tacos parados)
python -m party --smoke 3                    # smoke test: 3 s sem janela real
python -m unittest discover -s tests -t .    # testes
python -m tools.measure_tick                 # medições do tick e do desenho
```

## Medições

Medido com `python -m tools.measure_tick` num portátil, com Python 3.14.7 e pygame-ce 2.5.8, a 2026-10-31. O orçamento de um frame a 60 FPS é de 16,6 ms.

| Medida | Valor |
|---|---|
| Um tick do hóquei (game loop, simulação, física e estado) | 4,0 µs (0,02% do frame) |
| Memória temporária por tick | 648 bytes |
| Memória retida depois de 10 000 ticks | 0,5 KiB, sem fuga |
| Desenho de um frame, fora do ecrã | 54,7 µs |

Com estes valores, criar um estado imutável novo em cada tick (ADR 0008) não precisa de otimização. A explicação está em [docs/defesa/codigo/tools/measure_tick.md](docs/defesa/codigo/tools/measure_tick.md).

## Defesa e decisões

A explicação de cada tópico e de cada decisão está em [docs/defesa/](docs/defesa/) e em [docs/decisoes/](docs/decisoes/).
