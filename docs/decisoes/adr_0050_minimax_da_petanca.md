# ADR 0050: MINIMAX na petanca, com a avaliação pela última bola

Data: 2026-12-01. Quem decidiu: António von Hafe, por confirmar pelo grupo no PR.
Estado: substituído em parte pelo ADR 0066 (níveis do menu).

Contexto: issue #35. A IA da petanca passa a procurar (P10 pp.9–11): fácil e médio diferem na profundidade. Cada nó corre um lançamento na física verdadeira, 2,6 a 13 ms em Python, e o médio corre até 110 por jogada; o jogo não pode parar enquanto a IA pensa. Na petanca, a vez não alterna: lança quem não tem o ponto (ADR 0045).

Opções para a avaliação: (A) os pontos que a ronda daria se acabasse agora, como diz a issue; (B) isso, mais um valor por cada bola que falta lançar; (C) a «última palavra»: o resultado da ronda se todas as bolas que faltam forem bem lançadas, com as regras de quem lança. Para o bolim fora (ronda anulada): (1) vale 0; (2) vale a ronda recomeçada pelo mesmo jogador; (3) a procura não joga lançamentos que o atiram para fora, a não ser que todos o façam.

Decisão: (C3). A (A) a profundidade 2 perdeu 0-10 ao fácil, porque o horizonte acaba na resposta do adversário: anulava a ronda ou desperdiçava bolas para voltar a lançar. A (B), com pesos de 0,5 a 6 por bola, ou perdia as 4 partidas de ensaio ou dava 5-4 ao lugar que lança em segundo, fosse qual fosse o nível: com as duas IAs a acertar, ganha a ronda quem tem a última bola. A (C) com (2) anulou 18 rondas em 19, e a partida não acabava. A procura é um gerador: a IA dá-lhe um passo por tick, 60 ticks de lançamento simulado (3,5 a 7 ms). Os lançamentos são números inteiros de ticks de rodar e de carregar, por isso a IA joga exatamente o que simulou. O alpha-beta fica de fora (não está nos slides).

Consequências: o médio ganha 10-0 ao fácil e os dois ganham 10-0 ao NPC simples, em 10 partidas cada, com os lugares trocados. O fácil simula 10 lançamentos por jogada (0,21 s); o médio 79, até 110 (1,73 s, até 2,57 s). O tick fica nos 5,4 ms no percentil 99. A `Table` leva quem começou a ronda, que a IA descobre no seu primeiro lançamento dela. O menu dos modos da petanca tem «Contra a IA: fácil» e «médio».

Fontes: P10 pp.9–11; ADR 0008, 0036, 0045 e 0049; issue #35; `tools/measure_petanque_ai`.
