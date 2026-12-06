# ADR 0058: os sons da petanca juntam os factos de um tick e os choques na subida, e o resto lê-se do estado

Data: 2026-12-03. Quem decidiu: Joaquim Martins, por confirmar pelo grupo no PR.

Contexto: issue #44. A petanca tinha bits para lançar, aterrar, sair e desfazer (`THROW`, `LAND`, `OUT`, `UNDO`), factos de um tick como os da Pinta (ADR 0057), e nada para os choques: bola contra bola, contra o bolim ou contra uma pedra. A física já devolve, em cada passo, os contactos que resolveu. A carga cheia e a ronda sem pontos não tinham sinal nenhum, nem no ecrã. O convidado perde estados por UDP (ADR 0027). Um pilar é os minijogos serem coerentes entre si.

Opções para os choques: (A) a simulação liga um bit por contacto; (B) só os contactos que se afastam a pelo menos `HIT_SPEED` (20 u/s) depois de resolvidos. Para os tocar: (C) em cada estado, como os factos; (D) na subida, como o hóquei (ADR 0056). Para a carga cheia, a ronda sem pontos e a ronda nova: (E) bits novos; (F) ler a carga e a fase de cada estado. Para a ronda sem pontos no ecrã: (G) só o som; (H) uma cruz onde o bolim saiu; (I) «SEM PONTOS» debaixo do placar.

Decisão: (B), (D), (F) e (I). Com a (A), duas bolas encostadas soavam em cada tick. Com a (C), as bolas amontoadas passam o choque umas às outras até 7 ticks seguidos, que soava a zumbido. A (E) mudava o formato do estado e perdia-se com ele. A (H) não serve a ronda empatada, em que o bolim não saiu. Reusam-se o choque na parede do hóquei para as pedras, o serviço para a ronda nova e a carga cheia da Pinta, com o mesmo ponto no anel do alvo: claro e com aro escuro, porque nenhuma cor sozinha dá 3:1 contra o chão, as pedras, as bolas e o bolim (WCAG 1.4.11). As palavras levam o fundo escuro do resultado do HUD, porque podem cair numa bola ou no bolim. A ronda com pontos já soa pelo golo.

Consequências: 7 sons novos, 24 ao todo. O arranque em estéreo passa os 100 ms (105 ms). Os bits de choque ocupam 3 dos 8 bits do byte de eventos; como um jogo antigo recusa um estado com eles, a versão do protocolo passa de 4 a 5. O `_hits` só corre nos ticks com contactos, senão a procura da IA ficava 3,6% mais lenta. Um bit de um tick perdido por UDP continua a não soar no convidado. O volume não segue a força do choque. Passar a vez não tem som. Continua sem volume nem mudo.

Fontes: P4 pp.36–37 (Service Locator); P6 (contactos da física); PyGame 101 p.14; ADR 0008, 0027, 0055, 0056, 0057.

Atualização (2026-12-05, #150, ADR 0062): os sons da petanca saíram, com os bits de evento e o `_hits`; a versão da sala passou a 6. O ponto da carga cheia e o «SEM PONTOS» ficaram.
