# ADR 0045: as regras da petanca

Data: 2026-11-30. Quem decidiu: Joaquim Martins, por confirmar pelo grupo no PR.

Contexto: issue #33. O `design.md` dizia que as bolas se lançam «à vez» e não dizia de onde se lança, o que acontece ao bolim nem o que fazem as bordas do campo. As regras têm de estar fechadas antes da IA com procura e da rede, que dependem delas.

Opções: a vez (A) alterna sempre, (B) lança quem não tem o ponto; o lançamento (1) de um círculo fixo, (2) de onde o jogador andar; o bolim (i) preso, (ii) empurrável pelas bolas; as bordas (x) paredes que devolvem a bola, (y) sem paredes.

Decisão: (B1, ii, y). Lança quem não tem o ponto; sem ponto (empate ou nenhuma bola), lança outra vez quem lançou por último; um lugar sem bolas passa ao outro. Quem pontua começa a ronda seguinte; sem pontos, começa o mesmo. Todos lançam do círculo em baixo, só com a mira e a carga. O bolim espera num sítio por ronda, à vez numa lista, e as bolas empurram-no; fora do campo, anula a ronda. Sem paredes: uma bola com o centro fora, já no chão, está morta e conta como lançada. Ao cair, a bola fica com 35% da velocidade, para ser o voo a decidir onde ela fica. Uma bola que cai mesmo em cima de outra ou do bolim bate-lhe antes desse corte, à velocidade do voo: é o tiro, a segunda jogada além de apontar, e fica assim (decidido no mesmo dia, depois da revisão; corrigir a ordem mexia no contrato do `world.py`). A (A) tirava a decisão de jogo da petanca; a (2) obrigava a mover o jogador num jogo por turnos; com (i) não havia jogadas contra o bolim; com (x) o jogo virava bilhar.

Consequências: o mesmo lugar pode lançar várias vezes seguidas, e o `design.md` deixou de dizer «à vez». A ronda tem três fases (AIMING, MOVING, ROUND_OVER) e a vez só passa com tudo parado, o que o atrito constante garante (ADR 0012). O estado leva a fase, quem lança e as bolas que faltam (110 bytes). A procura da IA pode avaliar uma jogada pela pontuação que a ronda daria (`score_round`).

Fontes: P5 p.8; P6 p.2; ficha da UC (balística); ADR 0012 e 0036; issue #33.
