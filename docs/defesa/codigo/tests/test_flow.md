# `tests/test_flow.py`

**Em resumo:** testa a tabela do fluxo do jogo e quem a percorre, sem janela e sem pygame. Verifica os caminhos que o jogador faz, contra a IA e em rede, que a tabela tem as regras do desenho e nenhuma outra, que um acontecimento sem regra deixa o jogo onde está, que nenhum ecrã da partida em rede leva à pausa, e que nenhum ecrã fica inalcançável. São 32 testes.

## O código, bloco a bloco

### Os auxiliares

**Problema:** para testar o executor é preciso ver por que ordem ele chama o `enter` e o `exit`, sem ecrãs a sério; e para testar a tabela inteira é preciso saber onde se chega a partir de um ecrã.

```python
def _reachable(start: ScreenId) -> set[ScreenId]:
    """Every screen that some sequence of events leads to from `start` (a breadth-first search)."""
    seen = {start}
    queue = deque([start])
    while queue:
        screen = queue.popleft()
        for event in FlowEvent:
            target = next_screen(screen, event)
            if target not in seen:
                seen.add(target)
                queue.append(target)
    return seen


class _Recorder:
    """A screen's object that writes down the life cycle calls it gets."""

    def __init__(self, name: str, log: list[str]) -> None:
        self.name: str = name
        self._log: list[str] = log

    def enter(self) -> None:
        self._log.append(f"enter {self.name}")

    def exit(self) -> None:
        self._log.append(f"exit {self.name}")


def _flow() -> tuple[Flow[_Recorder], list[str]]:
    log: list[str] = []
    return Flow({screen: _Recorder(screen.name, log) for screen in ScreenId}), log
```

- **`_reachable`** é uma procura em largura (*breadth-first search*, fora dos slides). Começa num ecrã, experimenta todos os acontecimentos, guarda os ecrãs novos numa fila e repete até não haver novos. No fim, tem todos os ecrãs a que se consegue chegar. O `deque` é uma fila em que tirar do início é rápido.
- **`_Recorder`** é um ecrã de mentira, que só escreve numa lista as chamadas que recebe. Tem `enter` e `exit`, por isso cumpre o `Lifecycle` sem herdar de nada ([bases: Protocol](../../bases.md#protocol-contrato-sem-herança)).
- **`_flow`** cria um `Flow` com um `_Recorder` por ecrã, todos a escrever na mesma lista. Lendo a lista, vê-se a ordem das chamadas.

### A tabela: os caminhos do jogador

**Problema:** cada caminho que o jogador faz tem de levar ao ecrã certo.

```python
    def test_the_flow_starts_on_the_main_menu(self) -> None:
        self.assertIs(START, ScreenId.MAIN_MENU)

    def test_a_match_against_the_ai_is_three_choices_away(self) -> None:
        screen = START
        for event in (FlowEvent.PLAY, FlowEvent.PICKED, FlowEvent.VS_AI):
            screen = next_screen(screen, event)
        self.assertIs(screen, ScreenId.PLAYING)

    def test_back_goes_one_screen_back_in_the_menus(self) -> None:
        self.assertIs(next_screen(ScreenId.CHOOSE_MODE, FlowEvent.BACK), ScreenId.CHOOSE_MINIGAME)
        self.assertIs(next_screen(ScreenId.CHOOSE_MINIGAME, FlowEvent.BACK), ScreenId.MAIN_MENU)

    def test_a_room_is_made_or_found_from_the_mode_and_back_returns_there(self) -> None:
        self.assertIs(next_screen(ScreenId.CHOOSE_MODE, FlowEvent.HOST), ScreenId.HOST_ROOM)
        self.assertIs(next_screen(ScreenId.CHOOSE_MODE, FlowEvent.FIND), ScreenId.FIND_ROOM)
        for room in (ScreenId.HOST_ROOM, ScreenId.FIND_ROOM):
            self.assertIs(next_screen(room, FlowEvent.BACK), ScreenId.CHOOSE_MODE, room)

    def test_the_host_reaches_the_lobby_when_a_guest_joins(self) -> None:
        self.assertIs(next_screen(ScreenId.HOST_ROOM, FlowEvent.JOINED), ScreenId.LOBBY)

    def test_the_guest_reaches_the_lobby_through_the_wait_for_the_room_it_picked(self) -> None:
        self.assertIs(next_screen(ScreenId.FIND_ROOM, FlowEvent.JOIN), ScreenId.JOINING)
        self.assertIs(next_screen(ScreenId.JOINING, FlowEvent.JOINED), ScreenId.LOBBY)

    def test_giving_up_a_join_goes_back_to_the_list_of_rooms(self) -> None:
        self.assertIs(next_screen(ScreenId.JOINING, FlowEvent.BACK), ScreenId.FIND_ROOM)

    def test_leaving_the_lobby_goes_back_to_the_mode(self) -> None:
        self.assertIs(next_screen(ScreenId.LOBBY, FlowEvent.BACK), ScreenId.CHOOSE_MODE)

    def test_losing_focus_in_a_room_changes_nothing(self) -> None:
        for room in (ScreenId.HOST_ROOM, ScreenId.FIND_ROOM, ScreenId.JOINING, ScreenId.LOBBY):
            self.assertIs(next_screen(room, FlowEvent.FOCUS_LOST), room, room)

    def test_back_pauses_a_match_and_resumes_it(self) -> None:
        self.assertIs(next_screen(ScreenId.PLAYING, FlowEvent.BACK), ScreenId.PAUSED)
        self.assertIs(next_screen(ScreenId.PAUSED, FlowEvent.BACK), ScreenId.PLAYING)
        self.assertIs(next_screen(ScreenId.PAUSED, FlowEvent.RESUME), ScreenId.PLAYING)

    def test_the_pause_leads_to_the_main_menu(self) -> None:
        self.assertIs(next_screen(ScreenId.PAUSED, FlowEvent.TO_MENU), ScreenId.MAIN_MENU)

    def test_losing_focus_stops_a_match_against_the_ai_opens_the_menu_in_a_room_and_nothing_else(self) -> None:
        self.assertIs(next_screen(ScreenId.PLAYING, FlowEvent.FOCUS_LOST), ScreenId.PAUSED)
        self.assertIs(next_screen(ScreenId.ROOM_MATCH, FlowEvent.FOCUS_LOST), ScreenId.ROOM_MENU)
        for screen in ScreenId:
            if screen not in (ScreenId.PLAYING, ScreenId.ROOM_MATCH):
                self.assertIs(next_screen(screen, FlowEvent.FOCUS_LOST), screen, screen)

    def test_a_room_match_starts_from_the_lobby_and_again_from_its_end(self) -> None:
        self.assertIs(next_screen(ScreenId.LOBBY, FlowEvent.STARTED), ScreenId.ROOM_MATCH)
        self.assertIs(next_screen(ScreenId.ROOM_MATCH, FlowEvent.MATCH_ENDED), ScreenId.ROOM_MATCH_OVER)
        self.assertIs(next_screen(ScreenId.ROOM_MATCH_OVER, FlowEvent.STARTED), ScreenId.ROOM_MATCH)

    def test_a_yes_to_the_rematch_keeps_the_end_of_a_room_match(self) -> None:
        """The yes changes the lobby, not the screen: the host's start does (ADR 0032)."""
        self.assertIs(next_screen(ScreenId.ROOM_MATCH_OVER, FlowEvent.REMATCH), ScreenId.ROOM_MATCH_OVER)

    def test_esc_opens_the_menu_over_a_room_match_and_closes_it(self) -> None:
        self.assertIs(next_screen(ScreenId.ROOM_MATCH, FlowEvent.BACK), ScreenId.ROOM_MENU)
        self.assertIs(next_screen(ScreenId.ROOM_MENU, FlowEvent.BACK), ScreenId.ROOM_MATCH)
        self.assertIs(next_screen(ScreenId.ROOM_MENU, FlowEvent.RESUME), ScreenId.ROOM_MATCH)

    def test_no_screen_of_a_room_match_leads_to_the_pause(self) -> None:
        for screen in (ScreenId.ROOM_MATCH, ScreenId.ROOM_MENU, ScreenId.ROOM_MATCH_OVER):
            for event in FlowEvent:
                self.assertIsNot(next_screen(screen, event), ScreenId.PAUSED, (screen, event))

    def test_the_end_of_a_room_match_shows_with_the_menu_open_too(self) -> None:
        self.assertIs(next_screen(ScreenId.ROOM_MENU, FlowEvent.MATCH_ENDED), ScreenId.ROOM_MATCH_OVER)

    def test_leaving_a_room_from_its_match_goes_back_to_the_mode_as_from_the_lobby(self) -> None:
        self.assertIs(next_screen(ScreenId.ROOM_MENU, FlowEvent.LEAVE), ScreenId.CHOOSE_MODE)
        self.assertIs(next_screen(ScreenId.ROOM_MATCH_OVER, FlowEvent.LEAVE), ScreenId.CHOOSE_MODE)
        self.assertIs(next_screen(ScreenId.ROOM_MATCH_OVER, FlowEvent.BACK), ScreenId.CHOOSE_MODE)

    def test_a_room_that_ends_during_its_match_lands_on_the_lobby_which_says_why(self) -> None:
        for screen in (ScreenId.ROOM_MATCH, ScreenId.ROOM_MENU, ScreenId.ROOM_MATCH_OVER):
            self.assertIs(next_screen(screen, FlowEvent.ROOM_ENDED), ScreenId.LOBBY, screen)

    def test_a_finished_match_offers_a_rematch_or_the_menu(self) -> None:
        self.assertIs(next_screen(ScreenId.PLAYING, FlowEvent.MATCH_ENDED), ScreenId.MATCH_OVER)
        self.assertIs(next_screen(ScreenId.MATCH_OVER, FlowEvent.REMATCH), ScreenId.PLAYING)
        self.assertIs(next_screen(ScreenId.MATCH_OVER, FlowEvent.TO_MENU), ScreenId.MAIN_MENU)
        self.assertIs(next_screen(ScreenId.MATCH_OVER, FlowEvent.BACK), ScreenId.MAIN_MENU)

    def test_an_end_heard_with_the_pause_open_still_shows(self) -> None:
        """The pause stops the match, so an end heard on it was played before it (ADR 0033)."""
        self.assertIs(next_screen(ScreenId.PAUSED, FlowEvent.MATCH_ENDED), ScreenId.MATCH_OVER)

    def test_quitting_leads_to_exit_from_every_screen(self) -> None:
        for screen in ScreenId:
            self.assertIs(next_screen(screen, FlowEvent.QUIT), ScreenId.EXIT, screen)
```

- Cada teste lê como uma frase do que o jogador faz: do menu à partida são três escolhas, o Esc recua um ecrã nos menus, do modo cria-se ou procura-se uma sala e o Esc volta ao modo, o Esc abre e fecha a pausa no jogo, a pausa leva ao menu, e o fim oferece a revanche ou o menu.
- O `assertIs` compara a identidade. Os membros de um `Enum` são únicos, por isso é a comparação certa ([bases: Testes com unittest](../../bases.md#testes-com-unittest)).
- **Os caminhos da sala (#19):** o anfitrião chega ao lobby de «Criar sala», quando um convidado entra. O convidado passa primeiro pelo ecrã «A entrar» e só depois chega ao lobby. Desistir de entrar volta à lista de salas, e sair do lobby volta à escolha do modo.
- **Perder o foco** pausa o jogo contra a IA e, em rede, abre o menu por cima da partida. O ciclo percorre os outros doze ecrãs e confirma que ficam onde estão. O `not in` com um tuplo diz «nenhum destes dois».
- **A partida em rede (passo 3b da #19, ADR 0032):** começa no lobby e, na revanche, outra vez no fim, sempre com «a partida começou» (`STARTED`). O sim da revanche (`REMATCH`) não muda o ecrã: é um laço, e o teste diz porquê na docstring. O Esc abre e fecha o menu por cima. A partida pode acabar com o menu aberto, e o fim aparece na mesma. «Sair da sala», no menu ou no fim, e o Esc no fim, levam ao modo, como o Esc do lobby. Uma sala que acaba (`ROOM_ENDED`) em qualquer dos três ecrãs leva ao lobby, que diz porquê.
- **Nenhum ecrã da partida em rede leva à pausa:** percorre os três ecrãs com todos os 17 símbolos e confirma que nenhum par dá `PAUSED`. É a regra «sem pausa em rede» escrita como teste. Se alguém reutilizar a regra do Esc do jogo contra a IA, este teste falha. O teste das salas diz o mesmo para os quatro ecrãs de uma sala, pelo nome: um alt-tab deixa a sala aberta, e o outro jogador não é posto fora. O terceiro argumento do `assertIs` é a mensagem em caso de falha: diz que ecrã falhou.
- **O fim ouvido na pausa (#15, ADR 0033)** leva ao fim. O fim é um evento, entregue no início do frame seguinte; se o foco sair antes dessa entrega, a pausa abre primeiro, e o fim, que só se publica uma vez, tem de ter regra lá ([`flow.md`](../party/core/flow.md)). O teste que o joga de ponta a ponta está nos testes da `app.py` ([`test_app.md`](test_app.md)).
- **Sair** leva ao EXIT de todos os ecrãs, incluindo do próprio EXIT, que fica onde está.

### A tabela é um DFA completo e sem becos

**Problema:** a P5 p.8 exige um resultado para cada par (estado, evento), e uma tabela com um erro podia deixar um ecrã sem saída, impossível de alcançar ou com uma regra que ninguém pediu.

```python
    def test_a_pair_left_out_of_the_table_keeps_the_screen(self) -> None:
        """P5 p.8: every pair has one result; the ones the table leaves out are self-loops."""
        for screen in ScreenId:
            for event in FlowEvent:
                if (screen, event) not in TRANSITIONS:
                    self.assertIs(next_screen(screen, event), screen, (screen, event))

    def test_the_table_holds_these_fifty_one_rules_and_no_other(self) -> None:
        """With the self-loops above, every one of the 238 pairs (state, event) is checked: a rule
        too many fails here, one too few fails here and in the tests of the paths."""
        leaving = {(screen, FlowEvent.QUIT): ScreenId.EXIT for screen in ScreenId if screen is not ScreenId.EXIT}
        self.assertEqual(TRANSITIONS, leaving | {
            (ScreenId.MAIN_MENU, FlowEvent.PLAY): ScreenId.CHOOSE_MINIGAME,
            (ScreenId.CHOOSE_MINIGAME, FlowEvent.PICKED): ScreenId.CHOOSE_MODE,
            (ScreenId.CHOOSE_MINIGAME, FlowEvent.BACK): ScreenId.MAIN_MENU,
            (ScreenId.CHOOSE_MODE, FlowEvent.VS_AI): ScreenId.PLAYING,
            (ScreenId.CHOOSE_MODE, FlowEvent.BACK): ScreenId.CHOOSE_MINIGAME,
            (ScreenId.CHOOSE_MODE, FlowEvent.HOST): ScreenId.HOST_ROOM,
            (ScreenId.CHOOSE_MODE, FlowEvent.FIND): ScreenId.FIND_ROOM,
            (ScreenId.HOST_ROOM, FlowEvent.BACK): ScreenId.CHOOSE_MODE,
            (ScreenId.HOST_ROOM, FlowEvent.JOINED): ScreenId.LOBBY,
            (ScreenId.FIND_ROOM, FlowEvent.BACK): ScreenId.CHOOSE_MODE,
            (ScreenId.FIND_ROOM, FlowEvent.JOIN): ScreenId.JOINING,
            (ScreenId.JOINING, FlowEvent.BACK): ScreenId.FIND_ROOM,
            (ScreenId.JOINING, FlowEvent.JOINED): ScreenId.LOBBY,
            (ScreenId.LOBBY, FlowEvent.BACK): ScreenId.CHOOSE_MODE,
            (ScreenId.PLAYING, FlowEvent.BACK): ScreenId.PAUSED,
            (ScreenId.PLAYING, FlowEvent.FOCUS_LOST): ScreenId.PAUSED,
            (ScreenId.PLAYING, FlowEvent.MATCH_ENDED): ScreenId.MATCH_OVER,
            (ScreenId.PAUSED, FlowEvent.RESUME): ScreenId.PLAYING,
            (ScreenId.PAUSED, FlowEvent.BACK): ScreenId.PLAYING,
            (ScreenId.PAUSED, FlowEvent.TO_MENU): ScreenId.MAIN_MENU,
            (ScreenId.PAUSED, FlowEvent.MATCH_ENDED): ScreenId.MATCH_OVER,
            (ScreenId.MATCH_OVER, FlowEvent.REMATCH): ScreenId.PLAYING,
            (ScreenId.MATCH_OVER, FlowEvent.TO_MENU): ScreenId.MAIN_MENU,
            (ScreenId.MATCH_OVER, FlowEvent.BACK): ScreenId.MAIN_MENU,
            (ScreenId.LOBBY, FlowEvent.STARTED): ScreenId.ROOM_MATCH,
            (ScreenId.ROOM_MATCH, FlowEvent.BACK): ScreenId.ROOM_MENU,
            (ScreenId.ROOM_MATCH, FlowEvent.FOCUS_LOST): ScreenId.ROOM_MENU,
            (ScreenId.ROOM_MATCH, FlowEvent.MATCH_ENDED): ScreenId.ROOM_MATCH_OVER,
            (ScreenId.ROOM_MATCH, FlowEvent.ROOM_ENDED): ScreenId.LOBBY,
            (ScreenId.ROOM_MENU, FlowEvent.RESUME): ScreenId.ROOM_MATCH,
            (ScreenId.ROOM_MENU, FlowEvent.BACK): ScreenId.ROOM_MATCH,
            (ScreenId.ROOM_MENU, FlowEvent.LEAVE): ScreenId.CHOOSE_MODE,
            (ScreenId.ROOM_MENU, FlowEvent.MATCH_ENDED): ScreenId.ROOM_MATCH_OVER,
            (ScreenId.ROOM_MENU, FlowEvent.ROOM_ENDED): ScreenId.LOBBY,
            (ScreenId.ROOM_MATCH_OVER, FlowEvent.STARTED): ScreenId.ROOM_MATCH,
            (ScreenId.ROOM_MATCH_OVER, FlowEvent.LEAVE): ScreenId.CHOOSE_MODE,
            (ScreenId.ROOM_MATCH_OVER, FlowEvent.BACK): ScreenId.CHOOSE_MODE,
            (ScreenId.ROOM_MATCH_OVER, FlowEvent.ROOM_ENDED): ScreenId.LOBBY,
        })
        self.assertEqual(len(TRANSITIONS), 51)

    def test_no_rule_leaves_exit(self) -> None:
        self.assertEqual([pair for pair in TRANSITIONS if pair[0] is ScreenId.EXIT], [])

    def test_every_screen_can_be_reached_from_the_start(self) -> None:
        self.assertEqual(_reachable(START), set(ScreenId))
```

- **Os laços:** percorre os 238 pares e, para os 187 que não estão na tabela, confirma que o resultado é o próprio ecrã. É a regra «sem regra, fica» da P5 pp.8 e 17. Com ela, a função δ tem resultado em todos os pares, e o fluxo é um DFA.
- **As 51 regras, nem mais nem menos:** a tabela tem de ser igual, regra a regra, à que o teste escreve: as 13 de sair e as 38 dos caminhos. Junto com o teste dos laços, os 238 pares ficam todos verificados. A #18 acrescentou quatro regras (criar e procurar sala, e o voltar de cada uma), a #19 mais cinco (os caminhos da sala) e depois catorze (a partida em rede), a #15 uma (o fim ouvido na pausa), e o teste mudou com elas. O `len` no fim diz o número em voz alta: quem lê o teste não tem de contar as linhas. Sem este teste, uma regra a mais (por exemplo, do menu principal para o fim) não fazia falhar nada, porque os outros testes só olham para os pares que conhecem.
- O `|` junta os dois dicionários num só, como no `flow.py` ([`flow.md`](../party/core/flow.md)). As regras de sair escrevem-se com o mesmo dicionário por compreensão, e o teste do sair confirma-as uma a uma.
- **O EXIT é terminal:** nenhuma regra da tabela parte dele.
- **Nenhum ecrã inalcançável:** a partir do menu principal chega-se aos catorze ecrãs. Um ecrã que ninguém alcança seria código morto. O contrário, que de qualquer ecrã se chega à saída, já o garante o teste do sair.

### O executor

**Problema:** o executor tem de entrar no primeiro ecrã, mudar de ecrã pela ordem certa e não reiniciar um ecrã por um acontecimento que ele ignora.

```python
    def test_the_first_screen_is_entered_at_once(self) -> None:
        flow, log = _flow()
        self.assertIs(flow.current, ScreenId.MAIN_MENU)
        self.assertEqual(log, ["enter MAIN_MENU"])

    def test_a_move_exits_the_old_screen_before_entering_the_new_one(self) -> None:
        flow, log = _flow()
        flow.fire(FlowEvent.PLAY)
        self.assertIs(flow.current, ScreenId.CHOOSE_MINIGAME)
        self.assertEqual(log, ["enter MAIN_MENU", "exit MAIN_MENU", "enter CHOOSE_MINIGAME"])

    def test_an_ignored_event_neither_exits_nor_enters(self) -> None:
        flow, log = _flow()
        flow.fire(FlowEvent.FOCUS_LOST)
        self.assertIs(flow.current, ScreenId.MAIN_MENU)
        self.assertEqual(log, ["enter MAIN_MENU"])

    def test_the_screen_is_the_current_ones_object(self) -> None:
        flow, _ = _flow()
        flow.fire(FlowEvent.PLAY)
        self.assertEqual(flow.screen.name, "CHOOSE_MINIGAME")

    def test_the_flow_finishes_at_exit(self) -> None:
        flow, log = _flow()
        self.assertFalse(flow.finished)
        flow.fire(FlowEvent.QUIT)
        self.assertTrue(flow.finished)
        self.assertEqual(log[-2:], ["exit MAIN_MENU", "enter EXIT"])

    def test_every_screen_needs_an_object(self) -> None:
        with self.assertRaises(ValueError):
            Flow({ScreenId.MAIN_MENU: _Recorder("MAIN_MENU", [])})
```

- O construtor entra logo no menu principal: a lista começa com `enter MAIN_MENU`.
- Uma mudança faz `exit` do ecrã velho e só depois `enter` do novo, a ordem do `change` da P5 p.22.
- **Um laço não faz nada:** perder o foco no menu não chama nem o `exit` nem o `enter`. Se chamasse, o menu voltava à primeira opção a cada alt-tab.
- O `screen` devolve o objeto do ecrã atual, e o `finished` fica verdadeiro no EXIT.
- Um `Flow` sem objeto para algum ecrã rebenta logo, com `ValueError`, em vez de rebentar no dia em que alguém chegasse a esse ecrã.

## Matéria usada

| Tópico | Slides | No teste |
|---|---|---|
| Q, Σ, δ e q₀ | P5 p.7 | `START`, `ScreenId`, `FlowEvent`, `next_screen` |
| DFA: um resultado por par, com laços | P5 pp.8 e 17 | `test_a_pair_left_out_of_the_table_keeps_the_screen` |
| δ como tabela, regra a regra | P5 pp.9 e 17 | `test_the_table_holds_these_thirty_three_rules_and_no_other` |
| O estado terminal | P5 pp.7 e 18 | `test_no_rule_leaves_exit` |
| Mudar de estado: exit, troca, enter; o laço não reentra | P5 p.22 | os testes do executor |

Fora dos slides: a procura em largura, o `deque`, os objetos de mentira (*test doubles*) que registam as chamadas.

## Perguntas que o docente pode fazer

1. **Como sabem que o vosso fluxo é um DFA completo?** Um teste percorre os 238 pares (estado, evento) e confirma que os 187 que não estão na tabela dão o próprio estado. Outro confirma que a tabela tem as 51 regras do desenho e nenhuma outra. Cada par tem exatamente um resultado, e todos estão verificados.
2. **Como sabem que não há ecrãs a que nunca se chega?** Uma procura em largura a partir do menu principal encontra os catorze ecrãs.
3. **Como testam a ordem do `enter` e do `exit` sem ecrãs a sério?** Com objetos de mentira que escrevem as chamadas numa lista. O executor só precisa de `enter` e `exit` (o `Lifecycle`), por isso aceita-os.
4. **Porque é que um laço não pode correr o `enter`?** Porque o `enter` de um menu põe a escolha na primeira opção. Um alt-tab num menu, que é um laço, mudava a escolha sem o jogador perceber porquê.
5. **Como garantem que não há pausa em rede?** Um teste dá a cada um dos três ecrãs da partida em rede os 17 símbolos e confirma que nenhum leva à pausa. Outro confirma que o Esc e a perda de foco abrem o menu por cima, que é outro estado. O ecrã desse menu não para a partida; isso testa-se no `test_screens` e no `test_app`, onde o tick sobe com o menu aberto.
