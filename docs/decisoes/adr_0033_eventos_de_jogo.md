# ADR 0033: os eventos de jogo, com o golo e o fim publicados uma vez e o fim a mover o fluxo

Data: 2026-11-27. Quem decidiu: Joaquim Martins, por confirmar pelo grupo no PR.

Contexto: issue #15 (Eventos, M2). O HUD precisa de saber do golo, para fazer pulsar o número de quem marcou, e o som (M4) vai precisar do golo e do fim. A P7 pede um produtor, eventos próprios com `custom_type` e handlers, com a fila esvaziada uma vez no início do frame (P7 Expanded pp.3, 13 e 16–17). Até aqui, os ecrãs da partida devolviam `MATCH_ENDED` sempre que viam o resultado no estado.

Opções: (A) eventos só para quem reage ao golo (HUD e som), e o fim continua a sair do `update` dos ecrãs; (B) o golo e o fim são eventos, e o fluxo também ouve o fim, que passa a ser o símbolo `MATCH_ENDED`.

Decisão: (B). O fim tem um só caminho, e o mesmo produtor serve contra a IA e em rede. O `MatchEvents` compara cada estado com o anterior e publica `GOAL_SCORED` e `MATCH_OVER` uma vez; tira-os do marcador e do resultado, que todos os estados têm, e não do bit `GOAL`, que o convidado pode perder por UDP (ADR 0027). O `GameEvents` é o Observer funcional (P4 p.14) com entrega na fila do pygame, e o `run` entrega os eventos no início do frame, antes do F3 e do fluxo (P7 p.13). Os ecrãs da partida inscrevem o HUD no `enter` e tiram-no no `exit`; inscrever duas vezes, ou tirar sem ter inscrito, dá erro (P7 p.25).

Consequências: o ecrã de fim aparece um frame depois do último frame da partida (8 a 17 ms). O pygame lê as teclas e o foco do sistema quando o loop pede a lista, por isso o fim publicado num frame é entregue antes das teclas do seguinte (a pergunta da P7 p.15). Como o SDL mete outros eventos na fila noutras alturas, a tabela ganha o par (pausa, fim) → ecrã de fim: o fim só se publica uma vez, e a pausa não produz fins. Os testes do fluxo entregam os eventos pelo mesmo `deliver_events` do `run`, e um deles usa a fila verdadeira do pygame. Um golo com o menu da sala aberto não pulsa, porque o HUD só ouve com a partida no ecrã; o marcador muda na mesma. Na Pinta, onde o marcador é a área pintada, o `MatchEvents` vai precisar de uma regra própria (M3).

Fontes: P7 Expanded pp.3–5, 11–13, 15–17, 25 e 26; P4 pp.12–14 e 34–35; ADR 0027, 0031 e 0032.
