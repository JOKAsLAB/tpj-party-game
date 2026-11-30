# ADR 0043: os tipos de disparo da Pinta como protótipos, apanhados no chão

Data: 2026-11-30. Quem decidiu: @AntoniovonHafe, por confirmar pelo grupo no PR.

Contexto: issue #29. O `design.md` põe o Prototype (P4 pp.15–17) nos tipos de disparo da Pinta: normal, rápido e largo. O jogador precisa de uma maneira de ter cada tipo, e o contrato dos comandos só tem mover, rodar, carregar e largar.

Opções: como se escolhe o tipo: (A) marcas no chão que se apanham, (B) uma tecla nova, (C) pela carga; como se faz cada tipo: (1) protótipos lidos de JSON e clonados, (2) uma classe por tipo.

Decisão: (A1). `shots.json` tem os tipos (o primeiro é o de sempre) e o calendário das marcas: uma de cada vez, 8 s depois da anterior, nos sítios e nos tipos à vez; quem passa por cima fica 6 s com o tipo. `shots.py` faz um `Shot` por tipo, com o tempo de voo e as direções das gotas já calculados, e `clone(seat)` copia-o (`copy.copy`) para cada bola. O `Launcher` do jogador (ADR 0041) guarda o protótipo e é o spawner da p.17. O alcance depende só da carga, por isso a IA e o alvo desenhado não mudam. Os auxiliares do JSON passaram do hóquei para `party/core/data.py`. A (B) mudava o contrato dos comandos; a (C) mudava o que a carga quer dizer; a (2) eram três classes que só diferem nos números.

Consequências: o estado leva o tipo de cada jogador e de cada bola e a marca (`PickupState`, por omissão `None`); para caber nos 1472 bytes, as gotas no ar baixam de 18 para 16, e o estado fica em 1463. O tick passou de 95–98 para 97–104 µs. A IA não vai buscar as marcas (é a #31, com A*).

Fontes: P4 pp.15–17 e 30–31; ficha da UC (balística); ADR 0018, 0040 e 0041; issue #29.
