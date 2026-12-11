# ADR 0064: a Simplificação acaba sem a #152 e a #153

Data: 2026-12-11. Quem decidiu: o grupo. Escrito na issue #160; a #152 e a #153 fecharam assim.

Contexto: o ADR 0062 cortava, entre outros, o painel dos contadores da rede no F3 do convidado (#152), feito para o ensaio em dois PCs (#23), e a petanca em rede (#153). As duas esperavam pelo ensaio, que se fez a 7 dez. O código fechou a 11 dez (`ROADMAP.md`), e na defesa pode ser perguntado tudo o que está no código.

Opções: (a) fazer os dois cortes, como o ADR 0062 previa; (b) fechar as duas sem corte e explicar o código que fica; (c) cortar só a #152, o painel e os contadores, e deixar a petanca em rede.

Decisão: (b). Os dois cortes apagavam código de rede que funciona e tem testes, com o código já fechado e sem ocasião para o voltar a ensaiar nos dois PCs: um erro só se veria na defesa. O painel explica-se em `docs/defesa/codigo/party/net/remote_state.md` e `docs/defesa/codigo/party/screens/room_match.md`; a petanca em rede já estava explicada.

Consequências: substitui, no ADR 0062, a #152 e a #153 na lista dos cortes e a mudança do pilar. O pilar continua «rede e IA em todos os minijogos», e o TCP serve também o lançamento do convidado na petanca, além do lobby e da revanche; o resto da petanca em rede vai por UDP (ADR 0054). O preço é mais código para estudar: o painel repete o scene graph da P9 p.16, que os menus e o HUD já mostram, e é diagnóstico do modo de debug. A (a) ficou de lado porque o risco de partir a rede sem ensaio pesa mais do que o estudo que poupava. A (c) também: os contadores do primeiro segundo vivem dentro do `RemoteStates.advance`, e cortá-los mexia em código de rede, com o mesmo risco.
