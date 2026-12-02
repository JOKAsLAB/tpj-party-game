# ADR 0049: GJK no círculo contra polígono, e as pedras da petanca

Data: 2026-12-01. Quem decidiu: António von Hafe, por confirmar pelo grupo no PR.

Contexto: issue #34. O `design.md` põe o GJK (P6 p.16) na petanca, comparado com o SAT. A bola só choca com polígonos parados (as pedras), por isso o teste que interessa é círculo contra polígono, e não polígono contra polígono.

Opções: (A) o GJK só para as pedras, com o teste antigo no hóquei; (B) o GJK como teste círculo-polígono de toda a física, e o SAT nos pares de polígonos; (C) o GJK também nos pares de polígonos, no lugar do SAT. Para as pedras: (1) geradas ao calhas; (2) fixas num JSON.

Decisão: (B2). O `gjk.py` dá a distância e o ponto mais próximo; o `_polygon_circle` e a distância da deteção contínua passam a usá-lo. Com o centro dentro, o GJK só diz «sobrepõem-se» (a profundidade pediria o EPA, fora dos slides), e a normal e a profundidade vêm da aresta mais próxima, o teste de antes. As pedras (4 polígonos convexos irregulares) leem-se do `stones.json`; a simulação recusa uma pedra fora do campo ou a menos de 48 do círculo e dos sítios do bolim. A (A) tinha dois testes para a mesma pergunta; a (C) dava só a distância, e o SAT dá a normal e a profundidade que o impulso precisa. A (1) obrigava a pôr a semente no estado e na rede, o que a Pinta já mostra (ADR 0046).

Consequências: em 20 000 pares ao calhas, o GJK e o teste antigo dão a mesma distância, e o GJK e o SAT o mesmo «tocam-se?». O GJK custa 4,9 µs contra 3,8 µs (círculo-polígono) e 9,5 µs contra 4,5 µs (polígono-polígono); o tick do hóquei ficou igual (275 → 271 µs). As pedras dobram o tick da petanca (43 → 88 µs, 0,5% do frame), porque a grelha volta a pôr os corpos parados em cada passo. A IA ainda não as vê; a procura da #35 simula-as.

Fontes: P6 pp.9–10, 13–16; ADR 0013, 0015, 0044 e 0045; issue #34.
