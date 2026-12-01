# ADR 0052: rede neuronal que dá a mira e a força na petanca

Data: 2026-12-01. Quem decidiu: António von Hafe, por confirmar pelo grupo no PR.

Contexto: issue #37 (P10 p.14). A procura (ADR 0050 e 0051) escolhe pontos onde pôr a bola e passava-os a lançamento com uma fórmula exata (`charge_for` e `atan2`). A issue pede que uma rede pequena, escrita à mão, aprenda essa passagem com lançamentos simulados, e que a IA a use, com o erro medido.

Opções: (A) a rede com NumPy; (B) à mão, em Python puro; para o que aprende: (1) do ponto para a mira e a força, com os lançamentos da física do jogo; (2) a partir da fórmula.

Decisão: (B1). Um perceptrão 2 → 12 → 12 → 2, tanh nas camadas escondidas, entradas e saídas em −1..1; retropropagação com SGD, passo 0,03, 600 épocas, em 3000 lançamentos ao calhas num campo vazio (`tools/train_petanque_net`, semente fixa); os pesos no `net.json`. A procura recebe um `Inverse` (a fórmula ou a rede); os três níveis do menu usam a rede (`NET_INVERSE`). A (A) não fazia falta: 218 números, 28 µs por passagem, 2,5 min de treino uma vez. A (2) aprendia a fórmula, e não o jogo.

Consequências: em 500 lançamentos novos, a bola para a 1,61 unidades do ponto em média com a rede (3,26 no percentil 90), contra 1,17 com a fórmula (2,49). Com a rede, o médio ganha 8–2 ao fácil (10–0 com a fórmula), o difícil perde 0–10 ao médio (1–9), e os três ganham 10–0 ao NPC simples. Mudar a física obriga a treinar outra vez; um teste confere a rede contra a fórmula.

Fontes: P10 p.14; ADR 0050 e 0051; issue #37; `tools/train_petanque_net`, `tools/measure_petanque_ai`.
