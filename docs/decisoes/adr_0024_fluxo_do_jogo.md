# ADR 0024: fluxo do jogo como DFA, com um objeto por ecrã

Data: 2026-11-12. Quem decidiu: Joaquim Martins; lido pelos dois no PR que fecha o #11.

Contexto: o M1 pede que se escolha o hóquei no menu e se jogue contra a IA até ao fim, com pausa e revanche (#11). O `design.md` já dizia que o fluxo é um DFA com δ numa tabela (estado, evento) → estado, e a issue pede também o padrão State. A IA do hóquei usa uma tabela sem objetos de estado (ADR 0019).

Opções: (a) a tabela decide o próximo ecrã e cada ecrã é um objeto com `enter`, `exit` e o seu comportamento, como na P5 pp.20–24; (b) cada objeto de estado devolve o seguinte, como no livro que a P4 segue (Nystrom, P4 p.2); (c) a tabela, com um `match` por ecrã na `app.py`.

Decisão: (a), com o δ sem pygame em `party/core/flow.py` e os ecrãs em `party/screens.py`. A (b) espalhava o δ pelas classes, contra a regra da P5 p.16 de que só um sítio muda o estado. A (c) repetia o tópico da IA e não mostrava o padrão State. O Esc volta sempre atrás: no jogo abre a pausa, na pausa continua e, no menu principal, leva a escolha para Sair sem sair. Perder o foco abre a pausa, e voltar à janela já não retoma sozinho, como fazia até aqui. Ao entrar no jogo, as teclas de movimento já premidas contam logo; a de carregar não. As escolhas que ainda não existem (Pinta, Petanca, Em rede, Opções) não aparecem. Os scancodes para teclados AZERTY ficam para o remapeamento, nas Opções.

Consequências: a partida vive no objeto do jogo, fora de Q, e sobrevive à pausa. A partida nova faz-se na opção que a pede (Contra a IA, Revanche), porque o `enter` do jogo faz o mesmo venha de onde vier (P5 p.19). O `QUIT_KEY` passa a `BACK_KEY`. O F3 do modo de debug (ADR 0016) fica no `switch_debug` da `app.py`, que o apanha antes do `handle_event`: funciona em todos os ecrãs, também na pausa, com o jogo parado, e nunca é um símbolo do fluxo. O ecrã de fim ignora as teclas durante 0,5 s, porque aparece sem o jogador o pedir, e só mostra as opções quando as aceita. O smoke test entra pelo menu e corre 5 s. Os estados da rede entram no δ com o #18 e o #19.
