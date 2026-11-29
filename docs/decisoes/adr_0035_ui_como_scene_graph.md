# ADR 0035: a interface como scene graph, com a árvore a desenhar em cada frame

Data: 2026-11-28. Quem decidiu: o grupo (proposta de Joaquim Martins, confirmada a 2026-11-29).

Contexto: issue #17 (UI como scene graph). Cada ecrã calculava as posições à mão no seu `draw`: o `render_panels` juntava o título, as linhas e o marcador numa imagem por opção, e o HUD repetia essa disposição no painel do resultado. A P9 p.16 descreve o scene graph como uma hierarquia de nós que agrupa os objetos para os desenhar. As posições relativas ao pai não vêm do slide: vêm dos engines (o `Node2D` do Godot, por exemplo).

Opções: (A) a árvore desenha: cada ecrã monta a sua uma vez, e cada frame percorre-a; (B) a mesma árvore, mas cada ramo guarda os filhos numa imagem e só a refaz quando um muda (a ideia do Dirty Flag, que não está na P4); (C) o frame inteiro numa árvore, com a arena por baixo da raiz, como na figura da p.16.

Decisão: (A). A árvore é o que vai para o ecrã, e as posições testam-se em números. O `Node` (`party/ui/node.py`) tem o deslocamento ao pai em píxeis inteiros, os filhos pela ordem de desenho e a visibilidade; o `ImageNode` e o `BoxNode` desenham. A `column` (`party/ui/panel.py`) serve o painel dos menus e o resultado do HUD. Mudar de opção troca duas imagens e passa o marcador para a linha escolhida, sem escrever texto. O (B) era otimizar sem medir. O (C) saía da issue, e a arena não tem hierarquia: as posições do disco e dos tacos vêm da física.

Consequências: o `render_panels` sai. Ao píxel, contra a `main` (64 estados em 3 tamanhos de janela): na janela do jogo, fixa em 800×600, tudo fica igual menos os primeiros 100 ms do pulso do golo, 1 px acima, porque a árvore arredonda para baixo (-4,5 dá -5) e o pygame corta para o zero (-4); noutros tamanhos, o pulso e o «TU» podem ficar 1 px ao lado. O texto passa a misturar-se com o fundo em cada frame: o menu principal passou de 70 para 90 µs e o HUD com o resultado de 25 para 86 µs (`tools/measure_draw.py`), 0,5% do frame no pior caso. Não se otimiza. Mudaram testes existentes do `test_screens` e do `test_hud`: os que comparavam com o `render_panels` ou liam campos privados da cache.

Fontes: P9 p.16; issue #17; ADR 0021 e 0033.
