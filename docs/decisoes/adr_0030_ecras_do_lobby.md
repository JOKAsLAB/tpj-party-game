# ADR 0030: os ecrãs do lobby, com a entrada como estado e a sala num objeto partilhado

Data: 2026-11-27. Quem decidiu: Joaquim Martins, por confirmar pelo grupo no PR.

Contexto: issue #19, passo 2, os ecrãs por cima da camada TCP (ADR 0029). O convidado escolhe uma sala da lista (ADR 0028), espera pela ligação e pelo `Welcome`, e os dois chegam ao lobby, onde cada um diz que sim. A ligação começa num ecrã e continua noutros, e o lobby precisa de uma porta UDP para dizer ao outro PC no `Join` e no `Welcome`.

Opções: para a espera do convidado, (a) um estado novo do DFA, `JOINING`, ou (b) uma espera dentro do ecrã de procurar sala. Para a ligação passar de ecrã em ecrã, (c) um objeto, `RoomSession`, que a `app.py` cria e entrega aos quatro ecrãs das salas, ou (d) cada ecrã entregar a ligação ao seguinte. Para a porta UDP, (e) abri-la com a sala, ao ligar ou ao aceitar, ou (f) só no início da partida. Para o fim do passo, (g) o lobby parar no `STARTED`, ou (h) já entrar numa partida.

Decisão: (a), (c), (e) e (g). Com a (a), o Esc e o desenho da espera são de um objeto só (P5 pp.20–24), e o Esc ali desiste da ligação em vez de sair da lista; a (b) pedia um `if` em cada método do ecrã de procurar. A (c) segue a injeção que os ecrãs já usam para a rede das salas (ADR 0028): os testes dão uma rede de mentira, e não há global; a (d) obrigava o fluxo a saber o que passa entre ecrãs, e o fluxo só sabe de símbolos (ADR 0024). A (e) é a que o protocolo pede, porque a porta vai no `Join` e no `Welcome` (ADR 0029); a (f) mudava o protocolo para mandar a porta depois do `Start`. Com a (g), o passo fica num tamanho que se revê: o lobby mostra «A partida vai começar…» e para, como os ecrãs da #18 paravam, e a partida e a revanche em rede são o passo 3.

Consequências: o DFA passa a 11 estados, 14 símbolos e 33 regras. O `JOINED` vem da rede, e não de uma tecla, como o `MATCH_ENDED` vem da partida. Uma sala só conta como entrada se ainda estiver aberta no fim do frame: um convidado que diz quem é e sai no mesmo frame não abre um lobby vazio. Toda a saída de uma sala chama o `leave`: o Esc do lobby no ecrã, o `exit` do anfitrião e da entrada se os dois ainda não se conheciam, e o fecho da janela no lobby no `finally` do `run`, que não tem teste. O primeiro número de partida sai ao calhas no `run` (ADR 0029). Ficam para o passo 3 o «Revanche» em rede, a thread que lê a porta UDP e o ensaio em dois PCs (#23).

Fontes: P5 pp.7–8, 19 e 20–24; P8 pp.11 e 14–17; ADR 0024, 0028 e 0029.
