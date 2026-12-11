# `party/screens/texts.py`

**Em resumo:** as palavras que o jogo mostra ao jogador, em português: títulos, mensagens e dicas, todas num sítio. Os ecrãs usam-nas pelo nome, e os testes comparam com os mesmos nomes, por isso mudar uma frase, ou traduzir o jogo, mexe só neste ficheiro. As opções de cada menu escrevem-se onde o menu se faz.

## O código, bloco a bloco

### Os textos

**Problema:** cada frase que o jogador lê precisa de um nome, para os ecrãs e os testes falarem da mesma frase.

```python
GAME_TITLE: str = "PARTY GAME"
CODE_NOTICE: str = "Tinta {} desbloqueada"  # under the main menu, with the code that was typed
MINIGAME_NAMES: dict[MinigameId, str] = {
    MinigameId.HOCKEY: "Hóquei", MinigameId.PAINT: "Pinta a arena", MinigameId.PETANQUE: "Petanca",
}
HOST_TITLE: str = "CRIAR SALA"
FIND_TITLE: str = "PROCURAR SALA"
WAITING: str = "À espera de outro jogador…"
SEARCHING: str = "À procura de salas…"
NO_NETWORK: tuple[str, ...] = ("Sem rede.", "Liga o Wi-Fi e volta a entrar.")
ROOM_TAKEN: tuple[str, ...] = ("Este PC já tem uma sala.", "Fecha o outro jogo e volta.")
JOIN_TITLE: str = "A ENTRAR"
JOINING: str = "A ligar à sala…"
JOIN_FAILED: tuple[str, ...] = ("Não deu para entrar.", "A sala fechou ou está cheia.")
LOBBY_TITLE: str = "SALA"
YOU_WAITING: str = "Tu: Enter para começar"
YOU_READY: str = "Tu: a postos"
OTHER_WAITING: str = "Outro jogador: a decidir"
OTHER_READY: str = "Outro jogador: a postos"
OTHER_LEFT: str = "O outro jogador saiu."
CONNECTION_LOST: str = "A ligação caiu."
BACK_HINT: str = "Esc: voltar"  # on the screens with no options, where nothing else says how to leave
LOBBY_HINT: str = "Esc: sair da sala"
ROOM_MENU_TITLE: str = "A PARTIDA CONTINUA"  # not "PAUSA": a room's match never stops (ADR 0031)
LEAVE_ROOM: str = "Sair da sala"
ROOM_END_OPTIONS: tuple[str, ...] = ("Revanche", LEAVE_ROOM)  # at the end of a room's match, before this yes
```

- **O nome de cada minijogo** vive num só sítio, o `MINIGAME_NAMES`: o menu da escolha e as salas mostram o mesmo. Tem os três: a Pinta e a petanca ganharam o seu nome com o seu id (`MinigameId.PAINT`, ADR 0037; `MinigameId.PETANQUE`, #33). Ter o nome não põe o minijogo no menu: o menu mostra só os que têm partida contra a IA (`AGAINST_AI`, no [`matches.md`](../matches.md)). Cada minijogo novo acrescenta uma linha, e o teste `test_every_minigame_has_a_name_to_show` falha se faltar.
- **Os textos das salas:** os dois títulos, a espera, a procura e o «Sem rede», que diz também o que fazer. O `BACK_HINT` só aparece nos ecrãs das salas: não têm opções, e sem ele nada dizia como sair. Nos menus, o Esc volta atrás por convenção.
- **Os textos do lobby (#19).** Cada falha diz o que aconteceu e, quando há alguma coisa a fazer, o quê: «Este PC já tem uma sala. Fecha o outro jogo e volta.» O «sim» de cada jogador lê-se nas palavras («a postos», «a decidir»), e não numa cor. No lobby, a dica do Esc é outra, «Esc: sair da sala», porque aí o Esc acaba a sala para os dois.
- **Os textos da partida em rede (passo 3b da #19, ADR 0032).** O título do menu por cima da partida é «A PARTIDA CONTINUA», e não «PAUSA», porque a partida não para: o título diz o que acontece. «Sair da sala» substitui «Menu principal» no fim, porque sair do fim em rede acaba a sala para os dois. A revanche vem primeiro, como contra a IA; o `REMATCH_OPTION`, que diz em que linha está, fica com o ecrã do fim ([`room_match.md`](room_match.md)).
- Os textos são constantes, e não estão espalhados pelo código, para os testes compararem com os mesmos nomes e para uma tradução mexer num só sítio.
- **O `CODE_NOTICE`** é a linha que aparece debaixo do menu principal quando se escreve um código (#40). O `{}` é onde o `format` põe o nome do código em maiúsculas: «Tinta CORAL desbloqueada».

## Matéria usada

Nenhum tópico dos slides: são dados, sem comportamento. Fora dos slides: constantes com nome em vez de texto espalhado pelo código (a regra do `CLAUDE.md` partilhado contra os números mágicos), e um só sítio para traduzir o jogo.

## O que dizer na defesa

- **Um sítio para as palavras:** "Os textos são constantes com nome, num só ficheiro. Os ecrãs e os testes usam os mesmos nomes, e mudar uma frase, ou traduzir o jogo, mexe só aqui."

## Perguntas que o docente pode fazer

1. **Se eu quiser mudar o texto do lobby, onde mexo?** No `texts.py`. Cada frase tem um nome (`YOU_WAITING`, `OTHER_READY`…), e os ecrãs e os testes usam esse nome. Muda-se a frase num sítio só, e os testes continuam a passar.
2. **Juntar todos os textos num ficheiro não é coesão *logical*, como a do antigo `screens.py`?** Não. A *logical* junta tarefas parecidas, e quem chama escolhe uma (P3 p.7). Aqui não há tarefas, só dados, e ninguém escolhe entre eles: estão juntos porque mudam juntos, quando muda a língua do jogo.
3. **Porque é que as opções dos menus não estão aqui?** Porque uma opção é mais do que palavras: leva o símbolo para o fluxo e, às vezes, uma ação (`MenuItem`, em [`menus.md`](menus.md)). Escreve-se onde o menu se monta, ao lado do que faz.
4. **Como se acrescenta o nome de um minijogo novo?** Uma linha no `MINIGAME_NAMES`. O teste `test_every_minigame_has_a_name_to_show` falha se faltar.
