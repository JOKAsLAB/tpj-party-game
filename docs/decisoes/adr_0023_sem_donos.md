# ADR 0023: sem donos, com as tarefas nas issues do GitHub

Data: 2026-11-12, escrito a 2026-11-16. Quem decidiu: o grupo (substitui o ADR 0011).

Contexto: com as frentes do ADR 0011, a frente B acabou o M1 a 9 nov e ficou sem tarefas, enquanto a frente A ainda tinha o DFA do fluxo do jogo a três dias do prazo. Frentes fixas não equilibram o trabalho. Antes delas, as tarefas sem dono tinham falhado porque ninguém sabia quem fazia o quê.

Opções: (a) manter as frentes e passar tarefas de uma para a outra quando uma acaba; (b) voltar às tarefas sem dono, listadas no `docs/ROADMAP.md`; (c) uma issue do GitHub por tarefa, em milestones, sem responsável à partida, e quem pega numa põe-se como responsável.

Decisão: (c). As tarefas são as issues (de início, #10 a #55), nos milestones M1 a M4 e Defesa. Dentro de um milestone, a ordem é a prioridade: cada um pega na primeira issue livre cujas dependências («Depende de») já estão na `main`, põe-se como responsável antes de criar o ramo, e o PR diz `Closes #N`. Os contratos continuam a mudar só num PR pequeno, lido pelos dois, como no ADR 0011.

Consequências: a carga equilibra-se, porque quem acaba pega na seguinte. O responsável na issue mostra logo quem está a fazer o quê, que era o que faltava às tarefas sem dono. O `docs/ROADMAP.md` fica só com os marcos, as regras e a ordem de corte, e a lista de tarefas vive só nas issues, para não haver duas versões. A autoria continua nos commits e nos PRs, e na defesa os dois explicam tudo. O risco é ficarem para o fim as tarefas que ninguém escolhe, como a rede e `docs/defesa/`; é a ordem do milestone que o evita. A (a) ficou de fora porque obrigava a combinar cada passagem, e a (b) porque já tinha falhado.
