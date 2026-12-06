# ADR 0057: os sons da Pinta contam cada estado com o bit, e o resto lê-se do estado

Data: 2026-12-02. Quem decidiu: Joaquim Martins, por confirmar pelo grupo no PR.

Contexto: issue #43. Cada ação da Pinta precisa de um som: disparo, mancha, gotas, pick-up que aparece, apanhado e que acaba, carga cheia. Os bits da Pinta (`SHOT`, `SPLAT`, `DRIP`) são factos de um tick, ao contrário do toque do hóquei, que dura enquanto o contacto dura (ADR 0056). O pick-up, o tipo de tiro e a carga não têm bit. O convidado recebe os estados por UDP e perde alguns (ADR 0027). A Pinta faz cerca de 12 sons por segundo, o hóquei pouco mais de 1.

Opções para os bits: (A) tocar na subida, como o hóquei; (B) tocar em cada estado que traz o bit, no máximo uma vez por frame. Para o resto: (C) bits novos na simulação; (D) ler o que cada estado mostra (o chão com ou sem pick-up, o tipo de tiro, a carga). Para a carga: (E) um tom que sobe enquanto se carrega; (F) um som só quando enche.

Decisão: (B), (D) e (F). A (A) calava o segundo de dois disparos em ticks seguidos. A (C) mudava o formato do estado e da rede, e perdia-se com o estado; a (D) ouve-se no convidado mesmo que o estado da mudança se perca. A (E) precisava de `stop` e de tom no `play(sound)` (ADR 0055), que mudavam a interface do áudio e os dois providers. Apanhar o pick-up usa o `POWERUP_TAKEN` do hóquei: é o mesmo facto, e os minijogos são coerentes entre si. A carga cheia, o único som sem par no ecrã, ganha um ponto claro no meio do anel do alvo, que muda a forma, não pisca e tem pelo menos 3:1 de contraste com o chão e as tintas (WCAG 1.4.11). Os sons dizem o que acontece na arena, e não de quem é: em rede, cada PC ouve também a carga cheia do outro, como no hóquei.

Consequências: 17 sons em vez de 11 (+16 ms no arranque em mono, +21 ms em estéreo). Os frequentes ficam abaixo dos raros medidos pela energia das amostras, e não pelo `volume`, que é o pico; os picos acertaram-se assim depois da revisão independente. Um bit de um tick perdido por UDP não soa no convidado. A IA nunca chega à carga cheia. Continua sem volume nem mudo nas opções.

Fontes: P4 pp.36–37 (Service Locator); PyGame 101 p.14; ADR 0008, 0027, 0055, 0056.

Atualização (2026-12-05, #150, ADR 0062): os sons da Pinta saíram, com o `SHOT`; o ponto da carga cheia ficou.
