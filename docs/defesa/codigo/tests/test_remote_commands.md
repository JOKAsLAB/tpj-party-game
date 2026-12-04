# `tests/test_remote_commands.py`

**Em resumo:** estes testes verificam como o convidado manda os seus comandos ao anfitrião, sem rede nenhuma. Provam que um comando perdido, repetido ou chegado fora de ordem não estraga o jogo, e que o jogador remoto joga pelas mesmas regras que o teclado.

Testa os dois lados dos comandos em rede (`party/net/remote_commands.py`) sem rede nenhuma. O `CommandSender` monta os datagramas, e o teste entrega-os à mão ao `NetworkController`: perdidos, repetidos ou trocados de propósito. São 25 testes: 10 do lado do convidado, 13 do lado do anfitrião, um canal com perdas ao acaso e um com o game loop e o hóquei verdadeiros.

## O código, bloco a bloco

### Os auxiliares e as constantes

**Problema:** os testes precisam de um estado, de um número de partida e de uma percentagem de perdas escolhidos uma vez, e com semente fixa, para o canal com perdas dar sempre o mesmo resultado.

```python
STATE: HockeyState = HockeySimulation().initial_state()  # the controller never reads it; any will do
MATCH: int = 1  # the match number that both sides agree in the lobby; any will do
ONE_BYTE_ENDS: tuple[int, int] = (0, 255)  # the smallest and the largest match number
JUST_OUTSIDE: tuple[int, int] = (-1, 256)  # one past each end

# The lossy channel, seeded so every run sees the same losses, repeats and swaps.
SEED: int = 2026
CHANNEL_TICKS: int = 600  # ten seconds of play
LOSS: float = 0.2  # a fifth of the datagrams never arrive
REPEAT: float = 0.1  # a tenth of those that arrive come twice
MAX_DELAY_TICKS: int = 6  # most copies arrive up to 100 ms late, so datagrams swap places
VERY_LATE: float = 0.05  # a twentieth of the copies arrive after their whole window
```

- O `poll` pede um estado, mas o controlador da rede não o lê. Qualquer um serve, como no teste do teclado.
- `MATCH` é o número da partida dos testes. Qualquer um serve; no jogo, os dois PCs combinam-no no lobby.
- `ONE_BYTE_ENDS` e `JUST_OUTSIDE` são os números das pontas de um byte e os que ficam logo de fora. Estão escritos à mão, e não tirados do módulo: se o módulo tivesse a constante errada, um teste que a usasse concordava com ela.
- Nas perdas, o canal é pior do que o hotspot: no M0 perderam-se 2 pacotes em 600 (ADR 0007), e aqui perde-se um em cada cinco. Nos atrasos não é: a maior parte das cópias chega até 100 ms tarde, e no hotspot o p95 do RTT chegou aos 400 ms. Para cobrir também os atrasos longos, uma cópia em cada vinte chega depois da janela inteira de um segundo.
- A **semente** (`SEED`) fixa a sequência de números ao acaso. Cada corrida vê as mesmas perdas, por isso o teste dá sempre o mesmo resultado, e uma falha repete-se para se poder estudar.

**Problema:** os testes do convidado querem comparar listas de comandos e não bytes, e por isso precisam de ler um datagrama de volta.

```python
def _unpack_all(datagram: bytes) -> list[Command]:
    """What a datagram carries after its match number, in order."""
    commands: list[Command] = []
    offset = MATCH_HEADER.size
    while offset < len(datagram):
        command, offset = unpack_command(datagram, offset)
        commands.append(command)
    return commands
```

- Lê um datagrama de volta para uma lista de comandos, a partir do byte a seguir ao número da partida, para os testes do convidado compararem listas em vez de bytes.
- `_random_commands` faz um jogador ao acaso, com os comandos que o teclado dá. Só faz `Release` se estiver a carregar, como o teclado.
- `_held` devolve a parte da intenção que dura de tick para tick. O `released` fica de fora, porque o loop o apaga depois de cada tick.

### O lado do convidado: `CommandSenderTest`

Cada teste monta datagramas com um `CommandSender` novo e lê o que eles levam.

- `test_nothing_to_say_gives_an_empty_datagram`: sem comandos, o datagrama é `b""`, e quem envia pode não mandar nada.
- `test_a_datagram_is_the_match_number_then_the_commands`: o datagrama é, byte a byte, o número da partida seguido do comando. Compara com `bytes([MATCH])`, um só byte, por isso um cabeçalho de dois bytes falhava aqui. É o único teste do convidado que compara bytes, porque fixa o formato que o anfitrião lê.
- `test_the_current_move_and_aim_go_in_every_datagram`: 500 ticks depois, o datagrama ainda leva o último `Move` e o último `Aim`, e não o `Move` anterior.
- `test_a_one_off_command_goes_for_one_second_then_stops`: o `Charge` do tick 1 ainda vai no datagrama do tick 60 e já não vai no do tick 61.
- `test_one_off_commands_keep_their_order`: os comandos de um só toque saem pela ordem em que foram feitos.
- `test_neutral_also_zeroes_the_move_and_the_aim`: depois de um `Neutral`, o `Move` e o `Aim` que se repetem passam a zero, com o tick do `Neutral`.
- `test_neutral_before_any_move_adds_no_move`: um `Neutral` antes de qualquer `Move` não inventa um `Move`.
- `test_a_tick_that_does_not_go_up_is_refused` e `test_a_command_for_another_tick_is_refused`: um tick repetido, ou um comando de outro tick, dá erro logo no convidado. Sem isto, o anfitrião tomava o segundo datagrama por uma repetição, e um `Release` perdia-se sem ninguém saber.
- `test_the_match_number_must_fit_in_one_byte`: o 0 e o 255 servem e vão no primeiro byte do datagrama; o -1 e o 256 dão erro logo ao criar o `CommandSender`. O `subTest` corre o mesmo teste com cada valor e, se falhar, diz com qual. Não vem dos slides.

### O lado do anfitrião: `NetworkControllerTest`

**Problema:** o anfitrião recebe datagramas pela rede, e os testes precisam de os fazer, entregar à mão e ler os comandos que saem, sem rede nenhuma.

```python
    def datagram(self, tick: int, *commands: Command) -> bytes:
        return self.sender.datagram(tick, commands)

    def poll(self, *datagrams: bytes) -> list[Command]:
        for datagram in datagrams:
            self.controller.receive(datagram)
        return list(self.controller.poll(1, STATE))  # a copy: the controller reuses its list
```

- `datagram` faz o que o convidado faria nesse tick. Um datagrama que o teste faz e não entrega é um datagrama perdido.
- `poll` entrega datagramas ao anfitrião, pela ordem dada, e copia a lista que ele devolve, porque o controlador reutiliza a sua.

A issue #21 tinha duas notas: "um `Release` perdido ou duplicado pode deixar uma tecla presa". Cada uma tem o seu teste:

**Problema:** um `Release` perdido deixava uma tecla presa e um repetido disparava duas vezes, e as duas notas da issue #21 pedem um teste cada.

```python
    def test_a_lost_release_arrives_with_the_next_datagram(self) -> None:
        self.poll(self.datagram(4, Charge(4)))
        self.datagram(5, Release(5))  # this datagram is lost
        self.assertEqual(self.poll(self.datagram(6)), [Release(5)])

    def test_a_repeated_release_is_taken_once(self) -> None:
        datagram = self.datagram(5, Charge(5), Release(5))
        self.assertEqual(self.poll(datagram), [Charge(5), Release(5)])
        self.assertEqual(self.poll(datagram), [])
```

- No primeiro, o datagrama do tick 5 perde-se, e o do tick 6 traz o `Release` na mesma. O `Charge(4)`, que também vem repetido, não entra outra vez.
- No segundo, o mesmo datagrama chega duas vezes, e da segunda não entra nada.

Os outros onze:

- `test_an_older_datagram_after_a_newer_one_adds_nothing`: o datagrama do tick 1 chega depois do do tick 2 e não acrescenta nada, porque o do tick 2 já trazia tudo.
- `test_datagrams_that_arrive_together_are_taken_in_order`: dois datagramas no mesmo `poll` dão os comandos pela ordem da fila. O segundo é do tick 61, e já não repete o `Charge` do tick 1. Por isso, se o `poll` lesse a fila ao contrário, ou só o datagrama mais recente, o `Charge` perdia-se e o teste falhava.
- `test_the_watermark_keeps_the_newest_tick_when_the_move_is_older`: um datagrama traz um `Charge` do tick 6 e um `Move` do tick 5. A marca de água fica no 6, e não no último que leu, por isso o datagrama seguinte não volta a meter o `Charge`.
- `test_charge_and_release_in_the_same_tick_both_run_in_order`: um `Charge` e um `Release` com o mesmo tick entram os dois, e a intenção fica com o disparo feito. É o caso que obriga a marca de água a ficar fixa durante o datagrama.
- `test_a_datagram_with_anything_invalid_is_dropped_whole_and_counted`: um datagrama com o número certo, um `Charge` do tick 100 e um byte de lixo não entra, e o `dropped` passa a 1. Depois entra um `Charge` do tick 2: prova que um datagrama deitado fora não mexe na marca de água.
- `test_late_datagrams_from_the_match_before_are_skipped_and_counted`: o caso da revanche. O convidado ainda manda datagramas da partida anterior, com ticks de 100 s de jogo, misturados com os da partida nova. Só entram o `Charge` e o `Release` da partida nova, e o `other_match` conta os dois velhos. Sem o número da partida, o `Release` velho era um remate que ninguém fez, e a marca de água ficava no tick alto e deixava de fora os comandos novos.
- `test_an_empty_datagram_is_dropped_and_counted`: um datagrama vazio não traz número de partida. Vai fora sem rebentar e conta no `dropped`, e não no `other_match`, porque é lixo e não uma partida antiga.
- `test_a_datagram_with_only_the_match_number_brings_nothing`: um datagrama só com o número certo não traz comandos. Não entra nada e não conta em nenhum dos contadores, porque não é lixo.
- `test_two_shots_in_one_poll_reach_the_minigame_as_one`: um limite conhecido, fixado num teste. Dois disparos que chegam no mesmo tick do anfitrião entram os dois como comandos, mas a intenção só tem um sim ou não para o disparo, e o minijogo vê um.
- `test_after_a_gap_of_over_a_second_the_move_comes_back_but_one_off_commands_are_lost`: outro limite conhecido. Depois de um alt-tab e de um corte de mais de um segundo, o `Neutral` perdeu-se, mas o `Move` volta, já a zero.
- `test_the_match_number_must_fit_in_one_byte`: o mesmo do convidado, no `NetworkController`. Com o 0 e o 255, o comando entra; com o -1 e o 256, dá erro.

### O canal com perdas: `LossyChannelTest`

**Problema:** os testes anteriores mostram cada caso sozinho. Falta ver tudo junto, durante uma partida.

```python
            if final:
                copies = 1
            elif rng.random() < LOSS:
                copies = 0
            else:
                copies = 2 if rng.random() < REPEAT else 1
            lost += copies == 0
            repeated += copies == 2
            for _ in range(copies):
                if final:
                    delay = 0
                elif rng.random() < VERY_LATE:
                    delay = rng.randint(RESEND_TICKS, 2 * RESEND_TICKS)
                    very_late += 1
                else:
                    delay = rng.randint(0, MAX_DELAY_TICKS)
                arrivals.setdefault(tick + delay, []).append((tick, datagram))
```

- Em cada um dos 600 ticks, o jogador ao acaso faz os seus comandos, que se aplicam à intenção do convidado, e o `CommandSender` faz o datagrama.
- O canal decide quantas cópias chegam: nenhuma (perdido), duas (repetido) ou uma. A maior parte chega com um atraso de 0 a 6 ticks, e algumas chegam depois da janela inteira. Por isso, um datagrama pode chegar depois de outro mais novo.
- Em cada tick, o anfitrião recebe o que chegou, faz `poll`, aplica os comandos à sua intenção e apaga o `released`, como o loop faz.
- No fim, um último datagrama chega sem perdas, como chegaria numa rede que voltou ao normal. Leva um `Move` e um `Aim` que não são zero, para a comparação final provar alguma coisa sobre eles. Cópias antigas ainda a caminho podem chegar depois dele, e o filtro recusa-as.
- O teste confirma três coisas:
  1. O canal fez mesmo estragos: houve perdas, repetidos, trocas de ordem e cópias muito atrasadas, e havia `Release` para perder. Sem esta verificação, um canal que não estragasse nada passava no teste sem provar nada.
  2. A lista dos comandos de um só toque que o anfitrião aceitou é igual à que o convidado fez: os mesmos, pela mesma ordem, cada um uma vez. Conta comandos, e não disparos: dois `Release` no mesmo tick do anfitrião são um disparo só (ver o teste dos dois disparos).
  3. A intenção do anfitrião acabou igual à do convidado.
- Para um comando de um só toque se perder, teriam de se perder os 60 datagramas seguidos que o levam. Com uma perda em cada cinco, isso é 0,2 elevado a 60, que na prática nunca acontece.

### O jogo verdadeiro: `GameLoopTest`

**Problema:** a issue #21 só fica feita quando os comandos remotos entram pelo mesmo contrato do teclado e da IA. Isso vê-se no loop a sério.

```python
class _RecordingHockey:
    """The real hockey, recording what the first seat wanted in each tick."""

    def __init__(self) -> None:
        self._hockey: HockeySimulation = HockeySimulation()
        self.first_seat_moves: list[tuple[float, float]] = []

    def initial_state(self) -> HockeyState:
        return self._hockey.initial_state()

    def update(self, tick: int, intents: Sequence[PlayerIntent], dt: float) -> HockeyState:
        self.first_seat_moves.append((intents[0].move_x, intents[0].move_y))
        return self._hockey.update(tick, intents, dt)
```

**Problema:** o jogador remoto tem de jogar pelo mesmo contrato do teclado, e vê-se isso quando o hóquei verdadeiro recebe um `Move` que chegou num datagrama.

```python
    def test_the_remote_player_plays_through_the_same_contract_as_the_keyboard(self) -> None:
        hockey = _RecordingHockey()
        network = NetworkController(MATCH)
        loop = GameLoop(hockey, [network, _Idle()], FixedStep())
        network.receive(CommandSender(MATCH).datagram(1, [Move(1, 1.0, 0.0)]))
        loop.advance(TICK_NS)
        self.assertEqual(hockey.first_seat_moves, [(1.0, 0.0)])
```

- `_RecordingHockey` é o hóquei verdadeiro com um registo à volta: antes de cada tick, anota o que o jogador do primeiro lugar quer. É um padrão de testes, a que se chama *spy* (espião); não vem dos slides.
- `_Idle` é um jogador que nunca faz nada, para o segundo lugar.
- O loop recebe o controlador da rede como recebia o teclado ([explicação do loop](../party/core/loop.md)). Chega um datagrama com um `Move` para a direita, corre um tick, e o hóquei viu esse `Move` no primeiro lugar. Nem o loop nem o hóquei mudaram.

## Perguntas que o docente pode fazer

1. **Como testam a rede sem rede?** Os datagramas são só bytes. O teste entrega-os à mão ao controlador, e pode perdê-los, repeti-los ou trocá-los de propósito.
2. **Um teste com números ao acaso não falha umas vezes sim e outras não?** Não, porque a semente é fixa: cada corrida vê as mesmas perdas. Se falhar, falha sempre.
3. **Como sabem que o canal fez mesmo estragos?** O teste conta as perdas, os repetidos e as trocas de ordem, e falha se algum deles for zero.
4. **Onde está o caso do `Release` perdido e do repetido?** Nos dois testes das notas da #21: `test_a_lost_release_arrives_with_the_next_datagram` e `test_a_repeated_release_is_taken_once`.
5. **Como sabem que os testes apanham erros, e não só que passam?** Fizemos seis erros de propósito, em memória, sem mudar os ficheiros: ler a fila ao contrário, ler só o datagrama mais recente, a marca de água sem o `max`, a marca a subir a meio do datagrama, aceitar meio datagrama com lixo e um `Neutral` que não põe o `Move` a zero. Os testes apanham os seis (2026-11-13). Depois fizemos mais dez, para o número da partida: o anfitrião ignorar o número, aceitar números que não cabem num byte, recusar o 255, `MATCH_NUMBERS` a 255, um cabeçalho de dois bytes, o convidado não escrever o número, mandá-lo sozinho quando não há nada a dizer, contar tudo no mesmo contador, contar o datagrama vazio como de outra partida e tirar a verificação do tamanho. Os testes também apanham os dez.
