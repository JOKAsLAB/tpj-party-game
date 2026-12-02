# ADR 0056: os sons do hóquei saem dos estados, e o da IA de uma tabela de saídas

Data: 2026-12-02. Quem decidiu: Joaquim Martins, por confirmar pelo grupo no PR.

Contexto: issue #42. Cada ação do hóquei precisa de um som; o serviço, de um sinal que se vê e se ouve; a IA, de um som na transição que mostre Mealy (P5 pp.14–15, ADR 0019). O convidado em rede não corre a simulação e recebe os estados por UDP, que perde alguns: o estado com o bit SERVE pode não chegar (ADR 0027).

Opções para os toques e o serviço: (A) a simulação pede os sons; (B) um objeto por minijogo lê os estados de cada frame, como o desenho, e toca na subida de cada bit; (C) o mesmo, mas o serviço pelo bit SERVE. Para a IA: (D) o som pelo estado de chegada (Moore); (E) uma tabela λ por (estado, evento), ao lado da tabela δ.

Decisão: (B) e (E). A (A) não se ouvia no convidado e tirava à simulação o ser pura (ADR 0008). A (C) calava o serviço no convidado sempre que esse estado se perdia; o `waiting_server` lê a espera do próprio disco (parado no ponto de serviço), em qualquer estado dela. Cada toque soa uma vez por contacto, no máximo uma vez por frame. O anel do serviço vem do mesmo predicado, no desenho: o sinal não depende só do som. A (D) não distinguia entrar em Defender por chegar a casa (silêncio) ou por um remate (alarme), que é o que faz disto Mealy.

Consequências: os ecrãs da partida recebem um `MatchSounds` (por defeito, o `Silent`, um objeto nulo); a Pinta e a petanca juntam o seu no #43 e #44. O desenho também reconhece o salto do serviço pelo disco. Um disco servido outra vez no mesmo sítio (3 s sem toque) não volta a soar: continua à espera, e o anel continua. O arranque faz 11 sons em vez de 5 (+17 ms em mono, +23 a 33 ms em estéreo). O volume não segue a força do toque, porque o `play(sound)` não tem volume (ADR 0055). Continua sem volume nem mudo nas opções.

Fontes: P5 pp.14–15; P4 pp.36–37 (Service Locator); PyGame 101 p.14; ADR 0008, 0019, 0027, 0033, 0055.
