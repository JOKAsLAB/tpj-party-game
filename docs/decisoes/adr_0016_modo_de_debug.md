# ADR 0016: modo de debug desenhado da geometria da física, por cima do jogo, com F3

Data: 2026-11-02. Quem decidiu: @AntoniovonHafe, por confirmar pelo grupo no PR (a tecla toca na frente A).

Contexto: o M1 pede um modo de debug com hitboxes e normais (`design.md`: "sai da mesma geometria; serve o desenvolvimento e a defesa"). O desenho só lê o `State` (ADR 0008), e o `State` não traz os contactos de cada tick.

Opções do que se mostra: (a) as formas da física e as normais das arestas, que saem só da geometria e do `State`; (b) também as normais dos contactos, o que obrigava a pôr os contactos no `State` (e na rede) ou a deixar o desenho ler a simulação. Da tecla: (c) uma tecla reservada, como o Esc, tratada pela `app.py`; (d) uma ação do `KeyBindings`, que chega ao jogo como comando.

Decisão: (a) e (c). Mostram-se as hitboxes, o hull e as partes do L, as normais das arestas (os eixos que o SAT experimenta) e a velocidade do disco. A geometria (rodar cantos, calcular normais) fica em `physics/outline.py`, em Python puro e com testes; o pygame fica no `hockey/debug.py`. A (b) quebrava o ADR 0008 por uma ferramenta de desenvolvimento. A (d) mandava o debug pela rede, como se fosse uma jogada. A tecla é o F3 e liga o modo só no PC onde se carrega.

Consequências: a tecla entra na `app.py` e no `keyboard.py`, que são da frente A, por isso vai num PR à parte, lido pelo Joaquim. As peças fixas do hóquei passam a uma lista pública (`STATIC_PIECES`), lida pela física e pelo debug. Medido: com o debug desligado, o desenho de um frame fica nos ~100 µs; ligado, ~170 µs (1% do frame). As normais dos contactos ficam de fora.
