# `tests/test_remote_state.py`

**Em resumo:** estes testes verificam, sem rede nenhuma, como o PC convidado desenha o jogo que recebe do anfitrião. Simulam uma rede que perde, repete, troca e atrasa pacotes, e confirmam que o desenho nunca anda para trás e mostra os estados que chegaram a tempo.

Testa os dois lados do estado em rede (`party/net/remote_state.py`) sem rede nenhuma. O `StateSender` monta os datagramas, e o teste entrega-os à mão ao `RemoteStates`: a tempo, perdidos, repetidos, fora de ordem ou atrasados de propósito. São 35 testes: 2 do lado do anfitrião, 24 do desenho atrasado, 7 do filtro e 2 longos, com cinco minutos de jogo cada.

## O código, bloco a bloco

### As constantes

**Problema:** uma rede má tem de perder, repetir e atrasar pacotes sempre da mesma maneira em cada corrida, e por isso os números do azar ficam escritos uma vez, com uma semente fixa.

```python
MATCH: int = 7

# The bad network, seeded so every run sees the same losses, repeats and delays.
SEED: int = 20
NETWORK_TICKS: int = 18_000  # five minutes of play
LOSS: float = 0.05  # one datagram in twenty never arrives; the hotspot lost 0 to 2% (ADR 0007)
REPEAT: float = 0.01  # one in a hundred of those sent comes twice
SHORT_DELAYS: tuple[int, ...] = (0, 0, 0, 1, 2, 3)  # half arrive late, so they swap places; 3 ticks is too late
VERY_LATE: float = 0.002  # one copy in five hundred is held back by the network...
VERY_LATE_TICKS: tuple[int, int] = (10, 30)  # ...for 10 to 30 ticks, up to half a second
FIRST_ON_TIME: int = 1  # the first state comes on time: it starts the drawing, 3 ticks behind, and the next frame moves it

# This PC's own trouble, on a perfect network.
SLOW_FRAME: float = 0.01  # one frame in a hundred is slow, and its ticks run with the next frame's
DRIFT_EVERY: int = 1000  # this PC's clock gains or loses a tick every 1000 ticks
```

- `MATCH` é o número da partida dos testes. Qualquer um serve; no jogo, os dois PCs combinam-no no lobby.
- O primeiro grupo descreve a rede má do primeiro teste longo. Nas perdas é pior do que o hotspot, que perdeu 0 a 2% (ADR 0007). Nos atrasos, metade dos datagramas chega até 3 ticks tarde, por isso trocam de lugar, e de vez em quando um fica preso meio segundo, como num pico do hotspot. Um atraso de 3 ticks já chega tarde, porque o desenho vai 3 ticks atrás.
- `FIRST_ON_TIME` faz chegar a tempo o primeiro estado da rede má. Ele põe o desenho 3 ticks atrás dele, e o frame seguinte fá-lo andar, chegue ou não o segundo. Assim a reserva começa nos 3 ticks exatos, que é o que a conta do fim do teste usa (explica-se nesse teste). Antes do `begin_frame` eram precisos os dois primeiros a tempo, porque o desenho só andava quando chegasse o segundo.
- O segundo grupo descreve os problemas do próprio PC, no segundo teste longo: um frame em cada cem é lento, e o relógio ganha ou perde um tick em cada mil. É muito mais do que um relógio a sério, de propósito, para o acerto da reserva trabalhar muitas vezes em cinco minutos.
- A **semente** (`SEED`) fixa a sequência de números ao acaso. Cada corrida vê as mesmas perdas, por isso o teste dá sempre o mesmo resultado, e uma falha repete-se para se poder estudar.

### Os auxiliares

**Problema:** construir um estado do hóquei à mão em cada teste obrigava a mudar todos os testes sempre que o estado ganhasse um campo, e por isso só há um sítio que o faz.

```python
def _state(tick: int, events: HockeyEvent = HockeyEvent(0)) -> HockeyState:
    """The only place that builds a state, so a change to HockeyState's fields (#14) is made once.
    The puck's x is the tick, so the drawn x says which moment of the match is on screen."""
    paddle = PaddleState(0.0, 0.0)
    return HockeyState(
        tick, events, (0, 0), Outcome.PLAYING, PuckState(float(tick), 0.0, 0.0, 0.0), (paddle, paddle)
    )
```

- Faz um estado do hóquei para um tick. É o único sítio dos testes que chama o construtor do `HockeyState`, porque esse construtor muda com o formato: mudou na #14, quando o ângulo dos tacos saiu, e assim só esta linha teve de mudar.
- Os quatro primeiros campos são o cabeçalho de qualquer estado: o tick, os eventos, o marcador e o resultado ([ADR 0021](../../../decisoes/adr_0021_base_dos_minijogos.md)). Aqui o marcador fica a 0–0 e a partida a decorrer (`Outcome.PLAYING`). O power-up fica com o valor por defeito, sem power-up no gelo.
- O truque está no `x` do disco: é o próprio tick. No tick 20, o disco está em x = 20. Assim, o `x` que o convidado desenha diz que momento do jogo está no ecrã: 17,5 quer dizer "a meio caminho entre o tick 17 e o 18".
- Com o disco a andar sempre ao mesmo ritmo, a interpolação por cima de um buraco dá o mesmo `x` que daria sem buraco. Os testes podem por isso exigir o valor exato, também quando se perdem estados.

**Problema:** os testes precisam de simular o anfitrião e o convidado tick a tick, sem rede, com alguns estados perdidos de propósito.

```python
def _run(guest: RemoteStates[HockeyState], ticks: range, lost: Iterable[int] = ()) -> list[int]:
    """One host tick per guest tick, each in a frame of its own: each state is sent and taken in its
    own tick, except the lost ones. Returns the ticks the playout passed."""
    missing = set(lost)
    passed: list[int] = []
    for tick in ticks:
        if tick not in missing:
            _send(guest, [tick])
        guest.begin_frame()
        passed.extend(state.tick for state in guest.advance())
    return passed
```

- Simula a rede a funcionar: em cada tick, o anfitrião manda o estado desse tick, e o convidado recebe-o e avança. Os ticks em `lost` não se mandam.
- Cada tick é um frame: chama o `begin_frame` antes do `advance`, como o `GuestMatch`. Um teste que chama o `advance` várias vezes seguidas, sem `begin_frame` pelo meio, faz uma rajada: os ticks de um frame lento.
- Devolve os ticks por onde o desenho passou, para os testes verem que cada um passa uma vez e por ordem.
- `_send` manda uma lista de estados de uma vez, e `_guest` cria um convidado novo. `_drawn_x` devolve o `x` do disco que o convidado desenharia, com o `lerp` do desenho ([explicação](../party/core/interpolation.md)), e `_frame_ticks` devolve os ticks dos dois estados que o `frame` entrega e onde desenhar entre eles.

### O lado do anfitrião: `StateSenderTest`

- `test_a_datagram_is_the_match_number_then_the_packed_state`: o datagrama tem o tamanho do número da partida mais o do estado, começa pelo número e o resto lê-se de volta para o mesmo estado, eventos incluídos.
- `test_a_match_number_that_does_not_fit_a_byte_is_refused_on_both_sides`: o -1 e o 256 dão erro ao criar o `StateSender` e o `RemoteStates`. Os números estão escritos à mão, e não tirados do módulo: se o módulo tivesse a constante errada, um teste que a usasse concordava com ela.

### O desenho atrasado: `PlayoutTest`

- `test_nothing_to_draw_before_the_first_state`: antes do primeiro estado, o `frame` devolve `None` e o `advance` não passa nada.
- `test_the_first_state_is_drawn_still_until_the_playout_reaches_it`: o primeiro estado mostra-se parado durante 3 ticks, sem contar como paragem, e depois o desenho anda.
- `test_on_time_the_guest_draws_the_delay_behind_the_newest`: com tudo a tempo, o convidado desenha 3 ticks atrás do estado mais recente, com o `alpha` do loop, e nenhum contador sobe.
- `test_each_state_is_passed_once_in_tick_order`: o desenho passa por cada tick uma vez, por ordem, até 3 ticks antes do mais recente.
- `test_two_lost_in_a_row_cost_nothing`: com dois estados perdidos seguidos, o desenho continua, tick a tick, no momento certo, e a imagem nunca para. É o caso que o atraso de 3 ticks existe para cobrir (Fiedler, ADR 0027).
- `test_three_lost_in_a_row_hold_the_picture_for_one_tick`: com três perdidos, a imagem para um tick no último estado (o mesmo estado duas vezes, com 0) e conta um `hold`. No tick seguinte, volta aos 3 ticks de atraso, a interpolar por cima do buraco.
- `test_the_frame_gives_the_two_states_around_the_drawn_moment`: o `frame` entrega os dois estados à volta do momento desenhado, também por cima de um buraco: entre o 27 e o 29, o momento 27,5 fica a um quarto do caminho.
- `test_the_first_states_set_the_delay_from_the_newest_of_them`: quando os primeiros estados chegam juntos, o atraso conta-se a partir do mais recente, e o mais antigo fica parado no ecrã até o desenho lá chegar.
- `test_the_first_states_in_a_slow_frame_stand_still_until_the_next_frame`: o primeiro frame é lento e corre 5 ticks seguidos, e o primeiro apanha os estados todos. O desenho fica 3 ticks atrás do mais recente, parado, sem o `alpha` o mexer, até ao fim desse frame. Depois anda nos 3 ticks, sem atrasados nem esperas.
- `test_after_a_start_over_a_lost_state_does_not_add_to_the_delay`: o primeiro estado põe o desenho 3 ticks atrás do 0. Há três `subTest`, conforme o que acontece ao estado 1. Perde-se; chega 2 ticks atrasado, no tick 3, um tick antes de o desenho lá chegar; ou chega 3 ticks atrasado, no tick 4, quando o desenho já está nele. Nos três, o frame seguinte ao recomeço anda na mesma, e no tick 9 o desenho está no 6, sem paragens. Com 3 ticks, o estado 1 conta como atrasado (`late`), e o desenho passa por cima dele, como por um perdido: é a fronteira da reserva. Com o buffer antigo, que esperava por um estado mais novo, ficava no 5 nos três casos: a reserva subia para 4. O primeiro falhou assim antes da correção, e os outros dois falham assim com o buffer antigo posto em memória, sem mudar o código do repositório.
- `test_a_slower_network_right_after_the_start_holds_the_picture_until_a_check`: o preço de ficar parado só até ao frame seguinte. O estado 0 chega a tempo, e a partir do 1 a rede fica 3, 6 ou 21 ticks mais lenta; 21 é o máximo antes de o convidado recomeçar. Cada estado chega quando o seu tick já foi desenhado, por isso conta como atrasado, e a imagem fica no 0 até a verificação esperar. O teste conta os ticks em que a imagem não andou um tick, desde que devia andar, com o buraco sem estados incluído: 33 com +3 (0,55 s), 39 com +6 (0,65 s) e 69 com +21 (1,15 s), com as contas à mão no comentário do teste. Esses números são um teto e não o valor exato, e o `hold` é no máximo um: uma melhoria encurta a paragem sem partir o teste, e uma piora, como uma janela mais comprida, parte-o. No fim, o desenho volta aos 3 ticks atrás do mais recente. Nestes casos as contas dão números inteiros exatos. O `round` protege a contagem de um erro de arredondamento da vírgula flutuante, porque o desenho por cima de um buraco sai de uma divisão.
- `test_after_a_stall_the_late_states_are_dropped_and_the_picture_goes_on_at_once`: a rede segura 5 estados e depois entrega-os todos juntos. A imagem para enquanto não chega nada. Quando chegam, os que já passaram vão fora como atrasados, e o desenho segue logo no sítio certo, sem esperas nem saltos.
- `test_a_burst_of_ticks_in_one_frame_keeps_the_delay`: depois de um frame lento de 2, 4, 8 ou 15 ticks, que corre os ticks seguidos e apanha os estados todos no primeiro, a reserva fica nos 3 ticks e aguenta dois perdidos logo a seguir.
- `test_a_lower_frame_rate_keeps_the_delay`: um PC que desenha a 30 ou a 20 frames por segundo corre 2 ou 3 ticks por frame, com um `begin_frame` antes de cada frame. No início, o desenho fica parado nos outros ticks do primeiro frame, por isso a reserva fica nos 3 ticks desde o princípio, sem esperas, paragens nem saltos.
- `test_when_this_pc_stands_still_the_picture_jumps_and_passes_no_old_state`: este PC parou enquanto chegavam estados, um deles com um golo. O desenho recomeça 3 ticks atrás do mais recente, conta um `skip` e não devolve nenhum estado velho, nem o do golo, que soaria atrasado. Até ao frame seguinte, o `alpha` não mexe na imagem. No tick seguinte, devolve só o estado desse tick.
- `test_after_this_pc_stood_still_the_rest_of_its_burst_stands_still_until_the_next_frame`: depois de parar, o loop deste PC corre 15 ticks seguidos, e só o primeiro apanha estados. O desenho fica 3 ticks atrás do mais recente durante a rajada toda, em vez de ir parar 11 ticks à frente dele, e segue nos 3 ticks nos frames seguintes.
- `test_a_state_in_the_middle_of_a_burst_does_not_stop_the_picture`: o primeiro tick da rajada recomeça a partir do mais novo, e chega mais um estado antes dos outros 14. Esses ticks não trazem tempo, por isso o desenho fica parado até ao frame seguinte, e depois não há paragens nem atrasados. Com o buffer antigo, o estado novo soltava o desenho, e o resto da rajada levava o momento desenhado ao 54, para lá do mais novo: a imagem parava no 44. O teste falhou assim antes da correção. No jogo, o `GuestMatch` lê a porta antes dos ticks, e este caso não chega a acontecer; o teste guarda o contrato da classe.
- `test_after_a_long_pause_only_the_newest_datagrams_are_read`: durante uma pausa de 10 s juntam-se 600 datagramas na fila, estragados de propósito: ler um deles conta no `dropped`. Depois vêm mais um estragado e 35 estados. Só se leem os 36 mais novos, e o único estragado entre eles é esse, por isso o `dropped` fica em 1. Isto prova que se leem exatamente 36. O desenho recomeça a partir do estado mais novo.
- `test_a_jump_needs_more_states_than_the_longest_frame_brings`: 15 e 16 estados de uma vez são um frame lento e não fazem saltar; 17 já fazem. Os números estão escritos à mão.
- `test_a_jump_in_the_middle_of_a_wait_starts_over`: a rede fica 2 ticks mais lenta, e a verificação manda esperar 2 ticks. A meio da espera, este PC para. O recomeço cancela a espera, e o desenho fica logo nos 3 ticks. As contas à mão estão no comentário do teste.
- `test_a_start_over_starts_the_check_over`: há 29 amostras a tempo na janela, e o recomeço chega no tick da 30.ª. Depois, a rede fica 2 ticks mais rápida: cada estado chega 5 ticks à frente, e a 30.ª amostra depois do recomeço salta 2 ticks. Até ao `begin_frame`, o teste fazia a reserva de 5 com dois estados perdidos, porque o desenho esperava por um estado mais novo; agora anda na mesma, e é preciso a rede mais rápida. Um mutante que guarda as amostras velhas no recomeço faz o teste falhar. Com as amostras velhas na janela, a primeira depois do recomeço fechava-a, e o salto só vinha meio segundo depois.
- `test_after_the_host_stood_still_the_picture_goes_on_at_once`: o anfitrião parou 100 ticks, e os estados voltam com os ticks onde ficaram, dois deles trocados pela rede. O convidado recomeça a partir do mais novo, o último estado mostrado não sai duas vezes, e a imagem segue nos 3 ticks. Só o 20 conta como `late`; o 21 é de onde recomeçou. Logo a seguir ao recomeço, o momento desenhado volta ao 18, e o 19 fica parado no ecrã até o desenho o alcançar: a imagem não anda para trás.
- `test_after_the_host_stood_still_it_starts_over_from_the_newest_of_its_burst`: o anfitrião parou 30 ticks e voltou com os ticks 20 a 34 de seguida, todos atrasados. O convidado recomeça a partir do 34 e desenha o 31, conta do 20 ao 33 como `late`, e o primeiro estado que devolve é o 34.
- `test_the_host_starts_it_over_after_standing_still_22_ticks`: com o anfitrião parado 21 ticks, o convidado não recomeça; com 22, recomeça. É a fronteira da zona morta, com as contas à mão no comentário do teste.
- `test_an_old_straggler_with_a_late_state_does_not_start_it_over`: perdem-se 3 estados seguidos, e depois chega o 47, 3 ticks atrasado, junto com uma cópia do 25 que a rede segurou 25 ticks. A cópia velha não faz parecer que o anfitrião parou: o convidado não recomeça, e o desenho segue nos 3 ticks.
- `test_a_slower_network_makes_it_wait_and_a_faster_one_skip`: a rede passa a entregar cada estado 2 ticks mais tarde, 2 mais cedo ou 5 mais tarde. A verificação espera ou salta o que for preciso, no tick que as contas à mão, no comentário do teste, dizem. Durante a espera, o `alpha` não mexe na imagem. Com 5 ticks mais tarde, todos chegam atrasados, e a imagem para até à espera. Com 2 ticks mais tarde ou mais cedo, nenhum estado chega atrasado, e o teste confirma que passaram todos, sem buracos: o salto devolve os estados por onde passa, para os eventos deles não se perderem.

### O filtro: `FilterTest`

- `test_late_and_repeated_states_are_counted_and_not_drawn`: um estado que já ficou para trás e um que já está guardado contam como `late`, e o desenho continua igual.
- `test_a_state_that_comes_when_its_tick_is_drawn_is_late`: um estado que chega quando o desenho já está no tick dele também conta como `late`. Fixa o `<=` da regra: com `<`, entrava e era cortado sem ser contado.
- `test_at_the_start_a_state_older_than_the_one_on_screen_is_late`: no início, um estado mais antigo do que o que está no ecrã fica de fora. Sem esta regra, a imagem andava para trás.
- `test_states_out_of_order_are_drawn_in_tick_order`: o estado 20 chega depois do 21, mas o desenho passa pelo 20 e depois pelo 21, sem contar nenhum como atrasado.
- `test_long_late_states_that_come_with_fresh_ones_are_late`: a rede segura meio segundo de estados e entrega-os junto com os frescos. Os velhos contam como atrasados e não se devolvem, e o convidado não recomeça: o anfitrião não parou, e os frescos provam-no.
- `test_a_late_state_from_the_match_before_does_not_freeze_the_new_one`: um estado da partida anterior com o tick 5000 conta no `other_match`, e o desenho da partida nova continua como se nada fosse. Sem o número da partida, era este o ecrã congelado da revanche.
- `test_datagrams_that_do_not_unpack_are_dropped_and_counted`: seis datagramas estragados vão fora e contam no `dropped`: vazio, só o número da partida, um byte a menos, um byte a mais, um NaN no `x` do disco e o id de outro minijogo. O NaN escreve-se com o `struct` no sítio do primeiro número do corpo ([bases: Números especiais](../../bases.md#números-especiais-nan-infinito-e-float32)).

### Os testes longos: `LongRunTest`

O primeiro é a rede má. Começa com o primeiro estado a tempo, e cada tick é um frame, com o `begin_frame` antes do `advance`:

**Problema:** uma rede má de cinco minutos precisa de perder, repetir e atrasar pacotes ao acaso, mas sempre os mesmos, para uma falha se poder repetir.

```python
        for tick in range(NETWORK_TICKS):
            if tick < FIRST_ON_TIME:  # so the delay starts at exactly 3 ticks, which the count at the end takes
                in_flight.setdefault(tick, []).append(sender.datagram(_state(tick)))
                first_delay[tick] = 0
            elif rng.random() >= LOSS:
```

Depois verifica, tick a tick e no fim:

**Problema:** com tanto acaso não há um resultado fixo à espera, por isso o teste verifica o que tem de ser verdade em todos os ticks: o desenho nunca anda para trás, nunca extrapola e só mostra os estados que chegaram a tempo.

```python
            for alpha in (0.0, 0.5):
                frame = guest.frame(alpha)
                if frame is None:
                    continue
                previous, current, between = frame
                self.assertTrue(0.0 <= between < 1.0)
                now = lerp(previous.puck.x, current.puck.x, between)
                self.assertGreaterEqual(now, drawn)
                drawn = now
            self.assertLessEqual(tick - drawn, JUMP_LAG_TICKS + VERY_LATE_TICKS[1])
        self.assertEqual(passed, sorted(set(passed)))
        drawn_by_the_end = range(NETWORK_TICKS - PLAYOUT_DELAY_TICKS)
        in_time = [tick for tick in drawn_by_the_end if first_delay.get(tick, PLAYOUT_DELAY_TICKS) < PLAYOUT_DELAY_TICKS]
        self.assertEqual([tick for tick in passed if tick in drawn_by_the_end], in_time)
```

- Cinco minutos de jogo com a rede má das constantes. Cada datagrama pode perder-se, chegar duas vezes, chegar uns ticks tarde ou ficar preso meio segundo. `in_flight` guarda, para cada tick, os datagramas que chegam nesse tick, e chegam por uma ordem ao acaso (`shuffle`). `first_delay` guarda o atraso da primeira cópia de cada estado a chegar.
- Em cada tick, verifica o que tem de ser sempre verdade, chegue o que chegar:
  - a posição entre os dois estados (`between`) fica entre 0 e 1: o desenho nunca extrapola;
  - o momento desenhado nunca anda para trás;
  - o desenho nunca fica mais atrás do jogo do que o limite do salto (18 ticks) mais o maior atraso da rede (30).
- No fim, cada tick passou uma vez só e por ordem. E passaram exatamente os estados que chegaram a tempo: os que tiveram a primeira cópia com menos de 3 ticks de atraso. Nenhum atrasado passou, nenhum a tempo ficou de fora. A conta vale desde o tick 0, porque o primeiro estado chega a tempo e a reserva começa nos 3 ticks exatos. Ficam de fora só os últimos 3 ticks, que ainda não foram desenhados.
- Com uma reserva de 4, passavam também os estados com 3 ticks de atraso, e a conta do fim não batia. Mas, com a semente 20, o buffer antigo, posto em memória, também passa neste teste, por isso ele sozinho não guarda a correção do `begin_frame`. Quem apanha esse erro é o `test_after_a_start_over_a_lost_state_does_not_add_to_the_delay`, com o estado 1 perdido ou 2 ticks atrasado ([explicação](../party/net/remote_state.md), no `_start_over`).
- Além da semente fixa, os dois testes longos correram fora do repositório com as sementes 0 a 119, e passam em todas. Com o buffer antigo, que esperava por um estado mais novo depois do recomeço, e só o primeiro estado a tempo, este teste passava em 67: nas outras 53, o segundo atrasou-se, e a reserva ficou acima dos 3 ticks até ao fim (31 corridas com 4, 19 com 5 e 3 com 6). Era por isso que o teste começava com os dois primeiros a tempo.

O segundo é o próprio PC com problemas, numa rede perfeita:

**Problema:** mesmo com a rede perfeita, este PC pode ter frames lentos e um relógio que ganha ou perde um tick, e o desenho não pode perder o ritmo por isso.

```python
                for tick in range(NETWORK_TICKS):
                    guest.receive(sender.datagram(_state(tick)))
                    owed += 1
                    if tick % DRIFT_EVERY == DRIFT_EVERY - 1:
                        owed += drift
                    if rng.random() < SLOW_FRAME:
                        continue
                    guest.begin_frame()
                    for _ in range(owed):
                        guest.advance()
                    owed = 0
                    if tick >= CHECK_SAMPLES:
                        self.assertLessEqual(abs(_drawn_x(guest, 0.0) - (tick - PLAYOUT_DELAY_TICKS)), 1)
```

- `owed` são os ticks que o loop do convidado deve correr. Num frame lento, não corre nenhum, e o frame seguinte corre-os todos seguidos, como o loop a sério.
- `drift` faz o relógio do convidado ganhar (+1) ou perder (-1) um tick em cada mil, ou andar certo (0). Corre uma vez para cada caso, com `subTest`.
- Em cada frame, o desenho tem de estar a menos de um tick dos 3 ticks de atraso. No fim, a imagem nunca parou; com o relógio certo, não houve esperas nem saltos, e com o relógio desviado houve, para o acertar.
- Testes assim não dizem o resultado de cada caso, como os outros. Dizem o que tem de ser sempre verdade, em milhares de casos que ninguém escreveria à mão.

## Como se sabe que os testes apanham erros

Chama-se teste de mutação: muda-se o código de propósito e vê-se se algum teste dá pela mudança. A 2026-11-14, correram-se os testes contra 64 cópias do `remote_state.py`, cada uma com um erro posto de propósito, uma de cada vez: sem a regra do início, o `<=` trocado por `<`, sem o filtro da partida, a janela com uma amostra a mais, a amostra do estado mais recente em vez do mais antigo, sem recomeço quando o anfitrião para, o anfitrião parado medido pelo `nearest`, o recomeço aos 21 ticks em vez de 22, o desenho a andar logo a seguir a um recomeço, a janela que não recomeça, uma leitura a mais ou a menos depois de uma pausa, o desenho a ignorar o `alpha`, um estado devolvido duas vezes, um salto que não devolve os estados por onde passa, e outros. Os testes falham com todas. Na primeira corrida, com 63 cópias, falharam com 61: passavam o recomeço aos 21 ticks e uma repetição a pôr o desenho a andar depois de um recomeço. Depois, uma revisão juntou a 64.ª, o salto que não devolve os estados, que também passava. Cada caso ganhou o seu teste.

## Matéria usada

| Tópico | Slides | No código |
|---|---|---|
| TCP e UDP: o UDP não reenvia o que se perde | P8 p.11 | os testes perdem, repetem e trocam datagramas de propósito |
| Double Buffer: o desenho lê estados acabados | P4 p.23 | os testes leem o `frame` como o desenho o leria |

Fora dos slides: o `unittest` e o `subTest` ([bases: Testes com unittest](../../bases.md#testes-com-unittest)), a semente do `random` e os testes de propriedades, que verificam o que é sempre verdade em vez de um resultado.

## O que dizer na defesa

- "Os testes entregam os datagramas à mão ao convidado, pela ordem e com as perdas que quisermos. Assim, cada caso difícil da rede repete-se sempre igual, sem precisar de dois PCs."
- "Os testes longos não verificam um resultado. Verificam o que tem de ser sempre verdade em cinco minutos de rede má: o desenho nunca anda para trás, nunca extrapola e mostra exatamente os estados que chegaram a tempo."
- "Para saber se os testes apanham erros, puseram-se 64 erros de propósito no código, um de cada vez, e os testes falham com todos."

## Perguntas que o docente pode fazer

1. **Como testam a rede sem rede?** O `StateSender` faz os bytes que iriam pelo socket, e o teste entrega-os ao `RemoteStates` pela ordem que quiser, com as perdas e as repetições que quiser. O socket não decide nada; só transporta.
2. **Porque é que o `x` do disco é o tick?** Para o `x` desenhado dizer que momento do jogo está no ecrã. Assim, "o convidado desenha 3 ticks atrás" testa-se com um número.
3. **Porque é que o teste da rede má usa uma semente?** Para ver sempre a mesma sequência de perdas. Sem semente, uma falha podia não se repetir.
4. **Como sabem que os testes testam alguma coisa?** Puseram-se 64 erros de propósito no código, um de cada vez, e os testes falham com todos. Os três que passavam ao princípio ganharam um teste cada.
5. **De onde vêm os números que os testes esperam?** De contas à mão, a partir das regras, e não do que o código devolve. As contas dos casos mais difíceis estão no comentário do teste. Um teste que copiasse o resultado do código concordava com qualquer erro.
6. **Uma semente só chega?** Não chegava. O teste da rede má correu também com as sementes 0 a 119, fora do repositório, e foi assim que se viu que uma cópia velha fazia parecer o anfitrião parado em 9 delas. Agora passa nas 120, e a semente fixa fica para uma falha se poder repetir.
