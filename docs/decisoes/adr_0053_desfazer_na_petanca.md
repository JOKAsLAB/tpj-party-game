# ADR 0053: desfazer o último lançamento na petanca

Data: 2026-12-01. Quem decidiu: António von Hafe, por confirmar pelo grupo no PR.

Contexto: issue #38 (P4 p.7, undo). Contra a IA, o jogador desfaz o seu último lançamento. No slide, cada comando tem um `undo()` que desfaz o seu `execute`. Aqui o que se desfaz não é uma tecla: é um lançamento inteiro e tudo o que a física fez depois (choques, bolas fora). O pedido tem de vir pelos comandos, que são contrato (ADR 0023).

Opções: (A) um `undo()` em cada comando, a desfazer a intenção; (B) a simulação guarda a mesa de antes de cada lançamento (Memento, fora dos slides) e o comando `Undo` pede-lhe para a repor; (C) desfazer só no teclado, sem comando.

Decisão: (B). PR de contrato à parte: `PlayerIntent.undo`, um evento de um tick; o comando `Undo` (tipo 6, sem campos); a tecla U no `KeyBindings`. Na petanca, `PetanqueSimulation(undo_seat=…)` guarda a `Table` de antes de cada lançamento da ronda (a mesma da procura, ADR 0050) e, com o `undo` desse lugar enquanto se aponta, repõe a do seu último lançamento, levando os que vieram depois. O evento UNDO que levantava saiu com os sons da petanca (#150, ADR 0062). Só na ronda em curso: uma ronda acabada já deu pontos. A (A) não desfaz a física; a (C) não passava pela rede nem pela IA. Contra a IA, a `matches.py` passa `undo_seat=0` (`petanque_against_ai`); em rede não se passa, e o `Undo` é ignorado.

Consequências: o outro lugar volta a apontar em frente depois de desfazer. A IA, se perde a vez a meio de uma carga, manda um `Neutral` para a largar. Os minijogos sem desfazer ignoram o `undo`.

Fontes: P4 pp.3–7; ADR 0009, 0023, 0045 e 0050; issue #38.
