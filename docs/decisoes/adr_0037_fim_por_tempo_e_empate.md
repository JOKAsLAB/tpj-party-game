# ADR 0037: fim da partida por tempo, empate e marcador em percentagem

Data: 2026-11-30. Quem decidiu: @AntoniovonHafe, por confirmar pelo grupo no PR.

Contexto: issue #24. A Pinta acaba aos 60 s, e ganha quem pintou mais área (`design.md`). A base só acabava a partida por pontos, o `Outcome` não tinha empate, e o `MatchEvents` tomava cada subida do marcador por um golo. O ADR 0021 já previa esta mudança de contrato.

Opções: (A) a base conta o tempo, com um limite em segundos no construtor; (B) a base dá uma operação para acabar a partida, e cada minijogo decide quando a chama; para o vencedor, (1) o marcador que se vê, ou (2) o número exato de casas pintadas, que o minijogo passaria à base.

Decisão: (B1). O `Minigame` ganha `_set_score` (o marcador de uma vez, que pode descer) e `_end_match` (ganha o maior marcador; igual é empate), e o `points_to_win` passa a opcional (`None`: só o `_end_match` acaba a partida). O `Outcome` ganha `DRAW` = 3, no mesmo byte, e o `MinigameId` ganha `PAINT` = 2. Cada estado diz o que o seu marcador conta, num `SCORE_KIND` da classe que não viaja: `POINTS` (o hóquei, por omissão) ou `PERCENT` (de 0 a 100). O `MatchEvents` só publica golos em `POINTS`, e o HUD escreve «%» e tem «EMPATE». (A) punha na base um relógio que só a Pinta usa; (2) dava um vencedor que o ecrã não mostra, com 40% contra 40%.

Consequências: o hóquei não muda, e o cabeçalho fica com 10 bytes. Com 1% de resolução há mais empates do que contando casas; é o preço de o resultado bater com o que se vê. A Pinta conta os seus ticks e chama `_end_match` no último.

Fontes: P4 pp.28–29 (Subclass Sandbox); ADR 0021; issue #24.
