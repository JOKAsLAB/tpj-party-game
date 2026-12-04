# ADR 0061: códigos do menu principal num NDFA, que trocam as cores da Pinta

Data: 2026-12-03. Quem decidiu: António von Hafe, por confirmar pelo grupo no PR. Fecha a issue #40.

Contexto: o NDFA da P5 (pp.11–13) ficava sem código. O `design.md` previa códigos de teclas no menu, com prefixos comuns e reconhecidos por um NDFA simulado com um conjunto de estados, que desbloqueiam cores de tinta. As teclas do menu são as setas, W, S, Enter, Espaço e Esc.

Opções para o autómato: (a) uma árvore de prefixos (trie), que dá um DFA, mais um recomeço quando uma letra falha; (b) um ramo por código e q₀ com um laço em todos os símbolos, simulado com o conjunto dos estados ativos. Para o que desbloqueia: (c) a cor só do jogador deste PC; (d) uma paleta da Pinta inteira, para os dois lugares.

Decisão: (b) e (d). Em `party/core/codes.py`, Python puro, a δ é uma tabela cujas células são conjuntos de estados (P5 p.12). O laço de q₀ deixa um código começar em qualquer tecla, mesmo na que estragou outro, sem recomeço à parte: no (a), «cocoral» falhava no segundo C. Os códigos são `coral`, `cobre` e `ciano`: os três começam por C e dois por CO, e nenhum tem W nem S, para não mexerem no menu. Qualquer tecla que não seja letra é um só símbolo, `?`, e parte o código. Só o menu principal lê os códigos; cada visita começa do zero. A paleta troca as cores dos jogadores, das bolas e da tinta da Pinta, e a (c) obrigava o desenho a saber qual é o lugar deste PC.

Consequências: só muda o desenho deste PC; o estado, a rede e o outro PC ficam iguais. A paleta dura até se fechar o jogo, não se grava. Um som novo, `CODE_ACCEPTED`, e uma linha debaixo do menu dizem que o código entrou. As tintas de cada paleta são escuras o bastante para o ponto da carga cheia ter 3:1 de contraste (WCAG 1.4.11), testado em todas.
