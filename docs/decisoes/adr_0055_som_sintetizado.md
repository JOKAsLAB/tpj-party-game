# ADR 0055: os sons fazem-se por código, no arranque, a partir de um JSON

Data: 2026-12-02. Quem decidiu: Joaquim Martins, por confirmar pelo grupo no PR.

Contexto: issue #41, a primeira do som (#41 a #44). As issues pedem «um efeito por ação, feito num gerador do tipo sfxr», tocado pelo serviço de áudio (ADR 0034). A arte não é avaliada (dito em aula) e desenha-se por código (ADR 0003); o som é matéria (PyGame 101 p.14 e ficha), que o toca de ficheiros (`mixer.Sound("…wav")`).

Opções: (A) ficheiros `.wav` feitos à mão num gerador sfxr de fora, guardados no repositório; (B) um sintetizador nosso do tipo sfxr, em Python puro: uma onda (quadrada, serra, seno, ruído), um envelope de ataque, sustentação e decaimento, e um tom que desliza; os números de cada som num JSON (Type Object, P4 pp.30–31), e as amostras feitas no arranque e dadas ao mixer com `mixer.Sound(buffer=…)`; (C) o mesmo sintetizador, mas a escrever `.wav` por script, lidos no arranque.

Decisão: (B). A (A) trazia binários de uma ferramenta de fora para o git e para os créditos, e afinar um som pedia voltar a essa ferramenta. A (C) juntava ficheiros gerados que podiam ficar desfasados do JSON. Com a (B), um som novo é uma linha no JSON e um nome no `Sound`, e o som afina-se como as constantes do jogo. Cada som tem três tons (±4 %), tocados à vez, para a repetição cansar menos. A interface tem um canal guardado e toca a 0,6 do jogo. Cada som chega no máximo a −6 dBFS (metade da escala), para dois juntos não saturarem. O contrato `play(sound)` não muda: o volume e o grupo são do JSON.

Consequências: 20 a 30 ms a mais no arranque (mono ou estéreo), para os 5 sons de hoje (`tools/measure_sounds.py`), e mais com os do #42 a #44, que também usam as ondas seno e ruído. Sem ficheiros de terceiros: os créditos do README dizem que os sons são feitos pelo código do projeto. Um PC sem mixer, ou que dê um formato que não 16 bits, recua para o `NullAudio` e joga em silêncio. O que tem som também se vê: nenhum sinal do jogo depende só do áudio (#42, o serviço do hóquei).

Fontes: PyGame 101 p.14; P4 pp.30–31 e 36–37; ADR 0003 e 0034; issues #41 a #44.

Atualização (2026-12-05, #154, ADR 0062): o sintetizador saiu do jogo para o `tools/make_sounds.py`, que grava 12 WAV; o `MixerAudio` lê-os no arranque, sem variar o tom. Arranque do áudio 44,2 → 0,5 ms em mono; um WAV em falta ou estragado também deixa o `NullAudio`, com um aviso.
