# ADR 0002: petanca em vez de quatro em linha; GJK e redes neuronais voltam ao código

Data: 2026-09-28. Quem decidiu: Joaquim Martins pediu minijogos coerentes entre si, rede e IA em todos e a matéria lecionada toda; a IA escolheu a petanca.

Contexto: o quatro em linha (ADR 0001) não partilhava nada com o hóquei e a Pinta, que são jogos de arena em tempo real. O ADR 0001 também deixava o GJK e as redes neuronais fora do código.

Opções: (a) manter o quatro em linha; (b) curling no rinque do hóquei, que partilha a física mas não a balística; (c) petanca, que partilha o voo em arco com a Pinta e o rolamento e os choques com o hóquei.

Decisão: (c). A procura (MINIMAX, MCTS) escolhe pontos-alvo, a rede neuronal converte o ponto em direção e força, e o GJK trata as pedras do campo.

Consequências: a IA da petanca é mais cara do que a do quatro em linha, porque cada nó da procura corre uma simulação física; a profundidade e as iterações saem de medições. O SAT e o GJK resolvem o mesmo problema: ficam em jogos diferentes e o README compara-os com números. Substitui em parte o ADR 0001.
