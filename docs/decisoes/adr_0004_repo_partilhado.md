# ADR 0004: repositório partilhado, com as regras do Claude no repo

Data: 2026-09-30. Quem decidiu: Joaquim Martins. As opções e a recomendação vieram da IA.

Contexto: o projeto é de grupo e os dois usam Claude Code. O Claude de cada um precisa das mesmas regras, do desenho e das decisões, e na defesa os dois explicam o projeto todo.

Opções: (a) duas camadas: no repo, as regras comuns (`CLAUDE.md`), o desenho, as decisões, o roadmap e as explicações para a defesa; fora do git, o que é de cada um (`CLAUDE.local.md`, `ESTADO.md`, `uso_de_ia.md`); (b) só o jogo e o README no repo, com as regras enviadas à parte; (c) tudo no repo, incluindo o estado de cada sessão e o registo de uso de IA.

Decisão: (a). Repositório privado `tpj-party-game` na conta JOKAsLAB, com @AntoniovonHafe como colaborador. A pasta `defesa/` explica cada tópico da matéria tal como está no código e é o material de estudo para a defesa oral.

Consequências: as regras chegam aos dois com `git pull` e mudam por PR. Cada tarefa atualiza o seu ficheiro em `defesa/` no mesmo PR que muda o código. A opção (b) ficou de fora porque duas cópias das regras divergem e o desenho ficaria só num dos PCs; a (c) porque o estado de sessão é pessoal e daria conflitos em cada merge.
