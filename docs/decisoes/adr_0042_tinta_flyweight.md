# ADR 0042: a tinta do chão da Pinta como Flyweight

Data: 2026-11-30. Quem decidiu: @AntoniovonHafe, por confirmar pelo grupo no PR.

Contexto: issue #28. O `design.md` põe o Flyweight (P4 pp.8–11) na grelha do chão da Pinta: um objeto de tinta por cor, partilhado pelas casas.

Opções: (A) a grelha continua em bytes, e cada byte é o índice de um de três objetos `Ink`; no desenho, um ladrilho por tinta; (B) a grelha passa a uma lista de 1200 referências a objetos `Ink`, como o mapa do slide p.11.

Decisão: (A). `Ink` (o byte e o dono) e a tabela `INKS` em `state.py`; o `_splat` tira a casa ao dono que a tinta de antes diz. No desenho, `ink_tile` faz um ladrilho de 20 × 20 por tinta (a cor e quatro salpicos), uma vez, e o chão cola-o com `blit`. A (B) ocupava 9,7 KiB contra 1,3 KiB e obrigava a passar a bytes em cada estado, porque o chão vai pela rede em bytes (ADR 0038). A cor não vai no `Ink`: é do desenho, e a simulação não sabe de pygame.

Consequências: medido com `python -m tools.measure_floor`: um objeto e um ladrilho por casa, a alternativa medida ao lado, gastariam 314 KiB de objetos e 1875 KiB de píxeis; com a partilha, gastam 1,3 KiB e 4,7 KiB. Desenhar o chão inteiro com salpicos leva 2,2 ms com o ladrilho e 5,3 ms a desenhar os salpicos em cada casa. O frame da Pinta ficou igual (106–108 contra 106–110 µs). O chão passa a ter salpicos.

Fontes: P4 pp.8–11; ADR 0008 e 0038; issue #28.
