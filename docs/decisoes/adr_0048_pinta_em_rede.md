# ADR 0048: a Pinta em rede, só com as casas que mudaram

Data: 2026-12-01. Quem decidiu: @AntoniovonHafe, por confirmar pelo grupo no PR.

Contexto: issue #32. A Pinta tem de se jogar em rede, com pacotes abaixo dos 1500 bytes (P8 p.7) e só com as casas que mudaram (P8 p.20). O estado inteiro tem 1467 bytes, no limite, e o UDP perde e troca a ordem dos datagramas. As salas só eram do hóquei, e os dois PCs precisam da mesma arena (ADR 0046).

Opções: as diferenças: (A) as casas que mudaram nos últimos 8 ticks, com o valor, e o chão inteiro de 60 em 60; (B) a diferença para o último estado que o convidado confirmou; a semente: (i) no `Start` do lobby, (ii) tirada do número da partida.

Decisão: (A, i), decidido com o António. A rede passa a falar de codecs (`StateCodec` em `remote_state.py`): o hóquei e a petanca usam o `PackCodec` (o estado inteiro); a Pinta, o `PaintCodec`, um por lado. O convidado guarda o tick do valor de cada casa e ignora valores mais velhos. Com mais de 400 casas, vai o chão inteiro. O `Start` leva a semente (`!BBI`, 6 bytes), sorteada pelo anfitrião, e a versão do lobby passa a 3. A sala é do minijogo escolhido no menu: «Criar sala» guarda-o na sessão, o anúncio leva-o, e `room_match` monta a partida pelo minijogo do lobby. A (B) mudava o formato dos comandos da rede; a (ii) dava só 256 arenas.

Consequências: medido numa partida IA contra IA, 300 bytes por datagrama em média (1468 com o estado inteiro), 18 kB/s em vez de 88, e o maior com 1469; com 10% a 50% de perdas, o chão do convidado ficou sempre certo. Escrever custa 14 µs e ler 62 µs. Um jogo da versão 2 deixa de entrar numa sala da 3. A petanca em rede (#39) só acrescenta o seu `ROOM_MATCHES`.

Fontes: P8 pp.7, 11 e 20; ADR 0026, 0027, 0029, 0031 e 0046; issue #32.
