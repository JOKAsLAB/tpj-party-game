# ADR 0001: três minijogos em vez de seis

Data: 2026-09-28. Quem decidiu: Joaquim Martins deu o critério e delegou a escolha; os três jogos foram escolhidos pela IA.
Estado: substituído em parte pelo ADR 0002 (quatro em linha → petanca; GJK e redes neuronais voltam ao código).

Contexto: o desenho anterior tinha seis minijogos (sumo, hóquei, pinta a arena, apanhada nas plataformas, artilharia, quatro em linha) e vários repetiam matéria. O critério é cobrir a matéria toda sem repetir, com tempo limitado.

Opções: (a) manter os seis; (b) quatro, mantendo as plataformas porque as aulas vão pedir um jogo de plataformas; (c) três.

Decisão: (c) hóquei, pinta a arena e quatro em linha.
- Sumo: a física de Newton já está no hóquei, para onde passaram o bytecode e o Moore/Mealy.
- Apanhada nas plataformas: o State está no fluxo da partida, a AABB e o A* na Pinta, o Type Object no hóquei.
- Artilharia: a balística está na Pinta, o Monte Carlo no MCTS, o TCP no quatro em linha. O PCG, que faltava no desenho anterior, entrou na Pinta.

Consequências: metade dos minijogos. O GJK e as redes neuronais ficam fora do código (`design.md`, "Fora do código"). Saem as repetições gravadas e a previsão no cliente. Se o docente exigir um jogo de plataformas no projeto, a apanhada volta.
