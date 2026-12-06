# ADR 0003: aspeto misto, com formas desenhadas por código e imagens só no que não colide

Data: 2026-09-30. Quem decidiu: Joaquim Martins. A proposta inicial do grupo era fazer a arte toda com IA de imagem.
Estado: substituído pelo ADR 0060 (2026-12-03). A 2026-11-02, as imagens deixaram de vir de pacotes CC0 ou de IA de imagem e passaram a ser PNG gerados por script, como extra do M4.

Contexto: a arte não é avaliada (dito em aula) e o esforço vai para o código. Mas quase tudo o que aparece no ecrã tem forma exata na física (círculos, retângulos rodados, os polígonos do GJK), os obstáculos da Pinta só existem depois de gerada a semente, e sprites, transparência, animação e som são matéria (PyGame 101 e ficha).

Opções: (a) tudo com IA de imagem; (b) tudo desenhado por código; (c) misto.

Decisão: (c), com o pormenor em `design.md`, secção "Aspeto".
- O que colide desenha-se por código a partir das formas da física; o modo de debug sai da mesma geometria.
- Imagens (IA ou pacotes CC0) só no que não colide: texturas do chão, salpicos, fundos do menu e do pódio, avatares.
- Sprite sheets desenhadas por um script que grava o PNG; som feito num gerador do tipo sfxr.

Consequências: o que se vê é a hitbox e acompanha o JSON do Type Object e a semente. Evita-se o que a (a) trazia (hitboxes desencontradas, estilos que não combinam, imagens a refazer a cada mudança) e o buraco da (b) na matéria (sprites, transparência, animação). A física não conhece imagens. As formas, a paleta e o modo de debug entram com o motor; imagens, som e game feel entram depois de os três minijogos jogarem. Tudo o que for gerado por IA fica no `uso_de_ia.md` de quem o gerou e nos créditos do README.

Atualização: as imagens seguem o ADR 0060; sem avatares, tremor nem bolas que achatam desde a Simplificação (#148, #149, ADR 0062).
