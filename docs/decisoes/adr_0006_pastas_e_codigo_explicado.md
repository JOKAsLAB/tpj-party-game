# ADR 0006: documentos em docs/, notas pessoais em .claude/ e o código explicado ficheiro a ficheiro

Data: 2026-10-11. Quem decidiu: Joaquim Martins; o colega revê no PR.

Contexto: a raiz do repositório tinha sete ficheiros .md, uns partilhados e outros pessoais, e no M1 entram ali o pacote do jogo e os testes. A defesa oral pede que os dois saibam explicar o código todo, e a pasta defesa/ só previa excertos por tópico.

Opções: (a) documentos partilhados em docs/ e notas pessoais em .claude/; (b) só as notas pessoais saem da raiz; (c) tudo em .claude/.

Decisão: (a). Em docs/ ficam design.md, ROADMAP.md, decisoes/ e defesa/. Em .claude/, fora do git, ficam o ESTADO.md e o uso_de_ia.md de cada um. O CLAUDE.local.md fica na raiz, o único sítio onde o Claude Code o lê. A defesa passa a explicar também cada ficheiro de código, quase linha a linha, em docs/defesa/codigo/.

Consequências: na raiz ficam o CLAUDE.md, o README.md e, a partir do M1, o código e os testes. Nos documentos, os caminhos escrevem-se a partir da raiz (docs/...). Os ADR anteriores mantêm os caminhos antigos, porque registam cada decisão no dia em que foi tomada. Cada PR com código passa a levar a explicação dos ficheiros que muda. A (b) deixava a raiz cheia; a (c) punha os documentos que o júri lê numa pasta escondida, junto da configuração do Claude Code.
