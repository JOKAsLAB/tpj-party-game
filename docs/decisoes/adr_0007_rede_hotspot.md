# ADR 0007: a rede do jogo é o hotspot de um telemóvel

Data: 2026-10-12. Quem decidiu: o grupo.

Contexto: o M0 pede que os dois PCs se descubram por multicast e troquem mensagens por TCP e UDP. Mediu-se na UA com o protótipo `prototypes/network/net_probe.py`, com os dois PCs ligados ao hotspot de um telemóvel: três medições com cada PC como anfitrião, cada uma com 100 pings UDP a 30 por segundo.

Opções: (a) Wi-Fi da UA; (b) hotspot de um telemóvel; (c) cabo entre os dois PCs.

Decisão: (b). Passou nas seis medições, nos dois sentidos. O join encontrou o anfitrião por multicast em 49 ms a 3 s; o TCP, a abrir a ligação e a trocar uma mensagem, levou 60 a 277 ms; o UDP teve RTT mediano de 8,7 a 41,8 ms, p95 de 20 a 400 ms e 2 pings sem resposta em 600 (espera de 500 ms). Os valores de cada medição estão no `docs/design.md`, secção Rede.

Consequências: o M0 fica cumprido. No Wi-Fi perdem-se anúncios de multicast (uma descoberta levou 3 s), por isso o anfitrião anuncia sempre e quem se junta fica à escuta sem prazo; o IP escrito à mão continua como plano B. A ligação TCP abre-se uma vez, no lobby, e fica aberta. Com picos de 400 ms no UDP, o jogo nunca pára à espera de um pacote: usa o último estado recebido e descarta os atrasados pelo número de sequência (M2). O tráfego do jogo não sai para a internet, por isso não gasta os dados do telemóvel. Ficaram por medir a latência numa ligação TCP já aberta e a banda do hotspot (2,4 ou 5 GHz); um dos PCs estava ligado à corrente e o outro não ficou registado. A (a) ficou de fora sem ser medida, porque o grupo diz que não funciona; a (c), porque um dos PCs não tem placa de rede por cabo.
