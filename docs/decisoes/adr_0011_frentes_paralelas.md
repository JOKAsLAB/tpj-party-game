# ADR 0011: duas frentes paralelas, com um minijogo para cada um

Data: 2026-11-02. Quem decidiu: o grupo (substitui a regra de 2026-09-30 de não atribuir tarefas).
Estado: substituído pelo ADR 0023 (2026-11-12): sem frentes nem donos, com as tarefas nas issues do GitHub.

Contexto: até aqui o trabalho dividia-se por tarefas sem dono, e o código avançou só de um lado. O grupo quer que cada um trabalhe sem esperar pelo outro.

Opções: (a) cada um com um minijogo já, um deles a fazer também o motor; (b) motor e hóquei por tarefas sem dono e um minijogo para cada um só no M3; (c) duas frentes desde já, pelas costuras do código.

Decisão: (c). Frente A (Joaquim Martins): motor (`app.py`, `core/`), rede e Pinta a arena. Frente B (@AntoniovonHafe): física (`physics/`), hóquei e petanca. Os contratos (comandos, `State`, API da física, `Minigame`) só mudam num PR próprio, lido pelos dois. Pormenor no `docs/ROADMAP.md`.

Consequências: as frentes só se tocam nos contratos e em duas dependências que fecham no M2 (voo em arco para a Pinta, TCP para a petanca). Se uma frente atrasar, o seu minijogo pode sair sem partir os outros. A (a) ficou de fora porque a Pinta e a petanca precisam do motor e da física, e quem começasse sem eles duplicava código ou ficava parado; a (b) porque a meio do M1 continuava sem dizer quem faz o quê. Cada um é autor de metade da matéria, por isso os PRs continuam lidos pelos dois e a simulação da defesa troca as frentes.
