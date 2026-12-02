# ADR 0054: a petanca em rede, com os lançamentos por TCP

Data: 2026-12-01. Quem decidiu: António von Hafe, por confirmar pelo grupo no PR.

Contexto: issue #39 (P8 pp.11, 14–17 e 20). O `design.md` põe os turnos da petanca por TCP (ADR 0026). O anfitrião corre a simulação, como no hóquei e na Pinta. A petanca não é de tempo real, e um lançamento é um acontecimento só: perdido, a vez fica parada; atrasado, sai com outra carga, porque a carga sobe a cada tick em que o `Charge` vale.

Opções: (A) tudo por UDP, como o hóquei: o `Release` do convidado lança no anfitrião; (B) o lançamento do convidado por TCP, uma mensagem do lobby com a mira e a carga que o ecrã dele mostrava, e o resto por UDP; (C) a petanca inteira por TCP, estados incluídos.

Decisão: (B). Mensagem `Throw` (10 bytes: tipo, número da partida, mira e carga em `float32`), lobby `VERSION` 4. O `HostLobby` põe os da partida em curso numa `ThrowInbox`; um de uma partida anterior ignora-se. A `PetanqueSimulation(remote_seat, throws)` tira dela um lançamento por tick: na vez do lugar remoto, lança-o; fora de vez, deita-o fora. O `Release` desse lugar só larga a carga. No convidado, um `ThrowSender` embrulha o teclado e, ao largar, manda a mira e a carga do estado que desenhava, uma vez por vez. O estado (110 bytes) e o rodar e carregar do convidado continuam por UDP, para os dois PCs verem a mira a mexer. A (A) lançava com a carga que o anfitrião tinha quando o `Release` chegasse; a (C) atrasava as bolas a rolar sempre que um segmento se perdesse.

Consequências: o que o convidado vê é o que lança. Nos dois PCs de mentira dos testes, a bola sai no anfitrião no frame a seguir; na rede verdadeira, mais meia ida e volta. Sem desfazer em rede (ADR 0053). Revanche e quedas são as do lobby (ADR 0029, 0031).

Fontes: P8 pp.11, 14–17 e 20; ADR 0026, 0029, 0031, 0045 e 0053; issue #39.
