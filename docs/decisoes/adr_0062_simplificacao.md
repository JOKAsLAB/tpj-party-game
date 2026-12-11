# ADR 0062: simplificar para a defesa, sem perder matéria

Data: 2026-12-05. Quem decidiu: o grupo, depois de falar com o docente. Fecha a issue #147.

Contexto: o docente disse-nos que o projeto tem coisas a mais que não vão ser avaliadas. Na defesa avaliam-se os tópicos e as decisões, e tudo o que está no código pode ser perguntado. Medido no `3b755af`: 11 912 linhas no jogo e ~46 500 em `docs/defesa/`, das quais ~19 300 explicam os testes e as ferramentas de medição.

Opções: (a) deixar tudo e estudar tudo; (b) desligar o que sobra com uma flag; (c) apagar o que não cobre tópico nenhum ou repete um tópico que já está noutro sítio.

Decisão: (c). Os três minijogos ficam, e cada tópico da P1 à P11, da ficha e do PyGame 101 continua no código uma vez. Os testes e as ferramentas ficam no repositório e correm, mas não se explicam nem se entregam. Os cortes são as issues do milestone Simplificação: o tremor no golo e o achatar das bolas (#148), os avatares do HUD (#149), os sons da Pinta e da petanca (#150), o som da IA do hóquei (#151; fechou sem corte, a 5 dez: a `OUTPUTS` dela é a única saída de Mealy do jogo, P5 pp.14–15), o painel dos contadores da rede (#152), a petanca em rede (#153) e o sintetizador, que sai do jogo (#154). Ficam o pulsar do marcador, porque o `goal` do HUD é o único handler que um ecrã inscreve ao entrar e tira ao sair (Observer, P4 p.14; P7 p.25), a IA do hóquei, os códigos do menu, o modo de debug, a revanche em rede, os níveis da petanca e o vsync, porque cada um é o único sítio de um tópico ou cortá-lo arrisca mais do que poupa.

Consequências: com a #153, o pilar «rede e IA em todos os minijogos» passa a «IA em todos, rede no hóquei e na Pinta», e o TCP fica só no lobby e na revanche. O código apagado sai com a sua explicação; o recuo é o histórico do git. Substitui a ordem de corte do `ROADMAP.md`. A (b) ficou de lado porque o código desligado continua a poder ser perguntado e o `CLAUDE.md` proíbe código morto.

Atualização (2026-12-11, #160, ADR 0064): a #152 e a #153 fecharam sem corte. O painel dos contadores e a petanca em rede ficam, e o pilar continua «rede e IA em todos os minijogos».
