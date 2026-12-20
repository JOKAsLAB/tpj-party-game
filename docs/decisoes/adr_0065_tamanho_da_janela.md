# ADR 0065: o tamanho da janela vive no core

Data: 2026-12-20. Quem decidiu: Joaquim Martins, por confirmar pelo grupo no PR. Issue #173.

Contexto: a `app.py` abria a janela com o `ARENA_WIDTH` e o `ARENA_HEIGHT` do hóquei: dependia de um minijogo por uma coisa que não é dele (acoplamento, P3 p.8). A Pinta só enchia a janela porque 40 casas de 20 dão 800, e a petanca escrevia 800 × 600 à parte: o mesmo número em três sítios (DRY, P3 p.4). Mudar a pista do hóquei mudava a janela dos três; na petanca, sem nenhum teste a falhar.

Opções: (a) uma constante em `party/core/window.py`, lida pela `app.py` e pelos três minijogos; (b) pô-la no `core/minigame.py`, que é um contrato (ADR 0021) e pedia um PR só para isso; (c) deixar como está e só testar que os tamanhos batem certo; (d) manter o mundo em 800 × 600 e ampliar o desenho (`pygame.SCALED`).

Decisão: (a). Cada minijogo guarda os seus nomes (`ARENA_WIDTH`, `FIELD_WIDTH`), agora tirados da janela, e nada mais muda. Na Pinta, a grelha de 40 × 30 é o formato do estado na rede (um byte por casa), por isso fica fixa e o lado da casa sai da janela (`cell_size`). Uma janela onde a grelha não cabe em casas quadradas de píxeis inteiros para o jogo ao carregar, com `ValueError`.

Consequências: o tamanho muda-se num só sítio, e um teste confirma que os três campos enchem a janela. A grelha da Pinta não ganha casas com uma janela maior: as casas crescem (1000 × 750 dá casas de 25). Ficam por acompanhar à mão as posições escritas nos JSON (obstáculos, power-ups, pedras, pick-ups da Pinta), o círculo da petanca (`CIRCLE_Y`), os sítios do bolim e o fundo dos menus, um PNG que se redesenha com `python -m tools.make_images`; os tamanhos e as velocidades são fixos, por isso uma janela maior dá um campo maior com os mesmos objetos. A (b) ficou de lado porque mexia num contrato por uma constante; a (c) porque o hóquei continuava a mandar na janela dos outros, e o teste só avisava depois da mudança; a (d) porque responde a outra pergunta, mostrar o mesmo jogo maior, e nenhuma issue a pediu.
