# `tests/test_paint_renderer.py`

**Em resumo:** desenha estados da Pinta numa imagem fora do ecrã e confirma a cor de alguns píxeis: a tinta onde há tinta, o chão onde não há, os jogadores onde estão, a sombra por baixo da bola e da gota, o relógio em baixo e a grelha em debug.

Os testes do desenho da Pinta (`party/minigames/paint/renderer.py`, [explicação](../party/minigames/paint/renderer.md)). Comando: `python -m unittest tests.test_paint_renderer`, na raiz e com o `.venv` ativo. São 14 testes.

## O código, bloco a bloco

### Auxiliares

- `_centre(cell)` dá o píxel do centro de uma casa; `_floor(cell, paint)` faz um chão com uma só casa pintada; `_frame` desenha um estado numa imagem nova, a meio caminho entre dois ticks (`alpha` 0,5).
- `PAINTED_CELL` é a casa da linha 3, coluna 5: longe dos jogadores, do relógio e do marcador.

### Os testes

- **Tinta e chão:** a casa pintada pelo lugar 1 tem a cor da tinta dele; a do lado, a do chão.
- **Um ladrilho por tinta:** duas casas da mesma tinta têm exatamente os mesmos píxeis, e uma casa tem mais de uma cor (a tinta e os salpicos). Prova que se desenham com o mesmo ladrilho. Escrito antes do código, falhava: as casas eram de uma cor só.
- **O chão segue o estado:** a mesma casa passa do lugar 0 para o lugar 1, e depois, numa partida nova, volta ao chão. Prova que a imagem guardada do chão se atualiza nos dois sentidos.
- **Os jogadores** estão na sua cor, onde estão.
- **Entre dois ticks:** o jogador que andou 40 desenha-se a meio, 20 à frente.
- **A sombra:** uma bola a 60 de altura tem a sombra no seu x e y, e a bola 30 píxeis acima (60 × `BALL_LIFT`).
- **A sombra da gota:** uma gota do lugar 1 a 12 de altura tem a sombra no seu x e y, e a gota 6 píxeis acima, na cor do lugar 1. Escrito antes do desenho das gotas, falhava: no x e y estava a cor do chão.
- **A bola do tamanho do seu tipo** (#29): um píxel entre o raio da bola normal e o da larga tem a cor do chão com a normal, e a do jogador com a larga.
- **A marca no chão** tem a cor do seu tipo, no anel (o meio é um buraco da cor do chão).
- **O anel do jogador:** por baixo do jogador (a pontaria aponta para a direita), dentro do anel, está a cor do chão sem disparo apanhado e a cor do largo com ele.
- **Os blocos da semente** (#30): com a semente 5, o centro de uma casa bloqueada tem a cor dos blocos; no chão sem blocos, não. Prova que o desenho gera a arena a partir da semente do estado.
- **O relógio:** a faixa de baixo, ao centro, tem mais cores do que o chão.
- **O debug** muda o desenho (a grelha e os anéis dos alvos).
- **O caminho da IA em debug** (#31): com um `AIPaths` com um caminho na linha 3, um ponto entre dois centros tem a cor do lugar 1 com o F3 ligado, e não a tem sem ele. Escrito antes do código, falhava: o desenho ainda não recebia o `AIPaths`.

## Matéria usada

| Tópico | Slides | No teste |
|---|---|---|
| Double Buffer: o desenho só lê os dois últimos estados | P4 p.23 | o jogador entre dois ticks, desenhado a meio |
| Balística: a sombra no chão, a bola acima dela | ficha da UC | a bola a 60 de altura e a gota a 12, com a sombra no seu x e y |

## O que dizer na defesa

- "O desenho testa-se sem janela: desenha-se numa imagem e leem-se píxeis. A tinta, a sombra por baixo da bola e o jogador entre dois ticks estão onde deviam."

## Perguntas que o docente pode fazer

1. **Porque é que testam a revanche no desenho?** Porque o chão é uma imagem guardada, que só muda nas casas diferentes. Uma partida nova tem de limpar as casas da anterior.
