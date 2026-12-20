# ADR 0067: a defesa com abertura, roteiro e slides de apoio

Data: 2026-12-20. Quem decidiu: o grupo com o docente (o formato); Joaquim Martins (o material), por confirmar pelo grupo no PR. Issue #55. Substitui a decisão do grupo de 7 dez, sem ADR, de largar o deck: a defesa era jogar e depois a visita guiada.

Contexto: a 20 dez combinou-se com o docente outro formato para os 30 min: 4 a 5 slides de abertura; depois joga-se; depois o código, com o docente a perguntar. Os slides de apoio, por tópico, só se mostram se a explicação do código não chegar. A visita guiada percorre as pastas pela ordem delas, e o docente pergunta pela ordem dele: faltava um sítio onde achar cada tópico depressa.

Opções: (A) um roteiro com todos os tópicos e todos os sítios do código, 5 slides de abertura e slides de apoio: as pastas e a forma de um minijogo (4), a P4 (dois por padrão) e a P5, P6, P8 e P10 (um por tópico); (B) só a abertura e a visita guiada; (C) a abertura e o apoio da P4, que já existia.

Decisão: (A). O `roteiro.md` guia a parte do código e não se projeta: para cada um dos 55 tópicos diz o que dizer, o que abrir e todos os sítios do código, com a linha; a maioria diz também como se muda, as perguntas com resposta e, em 44, o número do slide de apoio. O deck tem 65 slides: 5 de abertura e 60 de apoio, descritos no `slides.md`, com a fala no `guiao.md`. A (B) ficou de lado porque a física, as FSM e a IA se explicam mal só com código; a (C) porque o docente pode perguntar qualquer matéria, não só os padrões.

Consequências: a abertura tem 520 palavras, 3,5 min a 150 palavras por minuto. Os excertos dos slides copiam o código e conferem-se com ele antes de cada versão do deck; um número de linha que mude no código obriga a rever o roteiro. Os tópicos da P7 e da P9 não têm slide e explicam-se no código. O `.pptx`, as ferramentas que o geram a partir do `slides.md` e do `guiao.md` e a que confere os excertos ficam fora do repositório, com o Joaquim Martins, que manda o `.pptx` ao grupo: os GIFs levam-no a 19 MB. A visita guiada fica para estudar. Fontes: issue #55; `docs/defesa/apresentacao/`.
