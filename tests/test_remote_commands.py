import random
import unittest
from collections.abc import Sequence

from party.core.commands import Aim, Charge, Command, Move, Neutral, PlayerIntent, Release, unpack_command
from party.core.loop import TICK_NS, FixedStep, GameLoop
from party.minigames.hockey.simulation import HockeySimulation
from party.minigames.hockey.state import HockeyState
from party.net.match import MATCH_HEADER, MATCH_NUMBERS
from party.net.remote_commands import RESEND_TICKS, CommandSender, NetworkController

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
# How often the random player does each thing in a tick.
MOVE_CHANCE: float = 0.1
AIM_CHANCE: float = 0.05
SHOT_CHANCE: float = 0.05  # a Charge, or a Release while charging
NEUTRAL_CHANCE: float = 0.01
AXES: tuple[float, ...] = (-1.0, 0.0, 1.0)


def _unpack_all(datagram: bytes) -> list[Command]:
    """What a datagram carries after its match number, in order."""
    commands: list[Command] = []
    offset = MATCH_HEADER.size
    while offset < len(datagram):
        command, offset = unpack_command(datagram, offset)
        commands.append(command)
    return commands


def _random_commands(rng: random.Random, tick: int, charging: bool) -> list[Command]:
    """One tick of a random player, with the commands the keyboard makes."""
    commands: list[Command] = []
    if rng.random() < MOVE_CHANCE:
        commands.append(Move(tick, rng.choice(AXES), rng.choice(AXES)))
    if rng.random() < AIM_CHANCE:
        commands.append(Aim(tick, rng.choice(AXES)))
    if rng.random() < SHOT_CHANCE:
        commands.append(Release(tick) if charging else Charge(tick))
    if rng.random() < NEUTRAL_CHANCE:
        commands.append(Neutral(tick))
    return commands


def _held(intent: PlayerIntent) -> tuple[float, float, float, bool]:
    """What lasts in an intent from tick to tick; `released` is cleared after every tick."""
    return intent.move_x, intent.move_y, intent.turn, intent.charging


class CommandSenderTest(unittest.TestCase):
    def setUp(self) -> None:
        self.sender = CommandSender(MATCH)

    def send(self, tick: int, *commands: Command) -> list[Command]:
        return _unpack_all(self.sender.datagram(tick, commands))

    def test_nothing_to_say_gives_an_empty_datagram(self) -> None:
        self.assertEqual(self.sender.datagram(1, ()), b"")

    def test_a_datagram_is_the_match_number_then_the_commands(self) -> None:
        self.assertEqual(self.sender.datagram(1, [Charge(1)]), bytes([MATCH]) + Charge(1).pack())

    def test_the_current_move_and_aim_go_in_every_datagram(self) -> None:
        self.send(1, Move(1, 1.0, 0.0), Aim(1, 0.5))
        self.send(2, Move(2, 0.0, -1.0))
        self.assertEqual(self.send(500), [Move(2, 0.0, -1.0), Aim(1, 0.5)])

    def test_a_one_off_command_goes_for_one_second_then_stops(self) -> None:
        self.send(1, Charge(1))
        self.assertEqual(self.send(RESEND_TICKS), [Charge(1)])
        self.assertEqual(self.send(RESEND_TICKS + 1), [])

    def test_one_off_commands_keep_their_order(self) -> None:
        self.send(1, Charge(1))
        self.assertEqual(self.send(2, Release(2), Charge(2)), [Charge(1), Release(2), Charge(2)])

    def test_neutral_also_zeroes_the_move_and_the_aim(self) -> None:
        self.send(1, Move(1, 1.0, 0.0), Aim(1, -1.0))
        self.assertEqual(self.send(2, Neutral(2)), [Neutral(2), Move(2, 0.0, 0.0), Aim(2, 0.0)])

    def test_neutral_before_any_move_adds_no_move(self) -> None:
        self.assertEqual(self.send(1, Neutral(1)), [Neutral(1)])

    def test_a_tick_that_does_not_go_up_is_refused(self) -> None:
        self.send(5)
        with self.assertRaises(ValueError):
            self.sender.datagram(5, ())

    def test_a_command_for_another_tick_is_refused(self) -> None:
        with self.assertRaises(ValueError):
            self.sender.datagram(5, [Charge(4)])

    def test_the_match_number_must_fit_in_one_byte(self) -> None:
        for match_number in ONE_BYTE_ENDS:
            with self.subTest(match_number=match_number):
                self.assertEqual(CommandSender(match_number).datagram(1, [Charge(1)])[0], match_number)
        for match_number in JUST_OUTSIDE:
            with self.subTest(match_number=match_number), self.assertRaises(ValueError):
                CommandSender(match_number)


class NetworkControllerTest(unittest.TestCase):
    def setUp(self) -> None:
        self.sender = CommandSender(MATCH)
        self.controller = NetworkController(MATCH)

    def datagram(self, tick: int, *commands: Command) -> bytes:
        return self.sender.datagram(tick, commands)

    def poll(self, *datagrams: bytes) -> list[Command]:
        for datagram in datagrams:
            self.controller.receive(datagram)
        return list(self.controller.poll(1, STATE))  # a copy: the controller reuses its list

    def test_a_lost_release_arrives_with_the_next_datagram(self) -> None:
        self.poll(self.datagram(4, Charge(4)))
        self.datagram(5, Release(5))  # this datagram is lost
        self.assertEqual(self.poll(self.datagram(6)), [Release(5)])

    def test_a_repeated_release_is_taken_once(self) -> None:
        datagram = self.datagram(5, Charge(5), Release(5))
        self.assertEqual(self.poll(datagram), [Charge(5), Release(5)])
        self.assertEqual(self.poll(datagram), [])

    def test_an_older_datagram_after_a_newer_one_adds_nothing(self) -> None:
        older = self.datagram(1, Charge(1))
        newer = self.datagram(2, Release(2))
        self.assertEqual(self.poll(newer), [Charge(1), Release(2)])
        self.assertEqual(self.poll(older), [])

    def test_datagrams_that_arrive_together_are_taken_in_order(self) -> None:
        first = self.datagram(1, Charge(1))
        second = self.datagram(RESEND_TICKS + 1, Release(RESEND_TICKS + 1))  # no longer repeats the Charge
        self.assertEqual(self.poll(first, second), [Charge(1), Release(RESEND_TICKS + 1)])

    def test_the_watermark_keeps_the_newest_tick_when_the_move_is_older(self) -> None:
        self.datagram(5, Move(5, 1.0, 0.0))  # this datagram is lost
        self.assertEqual(self.poll(self.datagram(6, Charge(6))), [Charge(6), Move(5, 1.0, 0.0)])
        self.assertEqual(self.poll(self.datagram(7)), [])

    def test_charge_and_release_in_the_same_tick_both_run_in_order(self) -> None:
        intent = PlayerIntent()
        for command in self.poll(self.datagram(3, Charge(3), Release(3))):
            command.execute(intent)
        self.assertEqual((intent.charging, intent.released), (False, True))

    def test_a_datagram_with_anything_invalid_is_dropped_whole_and_counted(self) -> None:
        self.assertEqual(self.poll(bytes([MATCH]) + Charge(100).pack() + b"\xff"), [])
        self.assertEqual(self.controller.dropped, 1)
        self.assertEqual(self.poll(self.datagram(2, Charge(2))), [Charge(2)])  # the watermark did not move

    def test_late_datagrams_from_the_match_before_are_skipped_and_counted(self) -> None:
        before = CommandSender((MATCH - 1) % MATCH_NUMBERS)  # sends until the rematch reaches it
        late = 100 * RESEND_TICKS  # a hundred seconds into the match before
        taken = self.poll(
            before.datagram(late, [Charge(late)]),
            self.datagram(1, Charge(1)),
            before.datagram(late + 1, [Release(late + 1)]),  # in this match, a shot nobody made
            self.datagram(2, Release(2)),
        )
        self.assertEqual(taken, [Charge(1), Release(2)])
        self.assertEqual((self.controller.other_match, self.controller.dropped), (2, 0))

    def test_an_empty_datagram_is_dropped_and_counted(self) -> None:
        self.assertEqual(self.poll(b""), [])
        self.assertEqual((self.controller.other_match, self.controller.dropped), (0, 1))

    def test_a_datagram_with_only_the_match_number_brings_nothing(self) -> None:
        self.assertEqual(self.poll(bytes([MATCH])), [])
        self.assertEqual((self.controller.other_match, self.controller.dropped), (0, 0))

    def test_two_shots_in_one_poll_reach_the_minigame_as_one(self) -> None:
        # A known limit: after a network spike, both shots come in the same tick.
        taken = self.poll(self.datagram(1, Charge(1), Release(1)), self.datagram(2, Charge(2), Release(2)))
        self.assertEqual(taken, [Charge(1), Release(1), Charge(2), Release(2)])
        intent = PlayerIntent()
        for command in taken:
            command.execute(intent)
        self.assertEqual((intent.charging, intent.released), (False, True))  # one flag: one shot this tick

    def test_after_a_gap_of_over_a_second_the_move_comes_back_but_one_off_commands_are_lost(self) -> None:
        self.poll(self.datagram(1, Move(1, 1.0, 0.0), Charge(1)))
        self.datagram(2, Neutral(2))  # alt-tab, and then every datagram for over a second is lost
        self.assertEqual(self.poll(self.datagram(RESEND_TICKS + 3)), [Move(2, 0.0, 0.0)])

    def test_the_match_number_must_fit_in_one_byte(self) -> None:
        for match_number in ONE_BYTE_ENDS:
            with self.subTest(match_number=match_number):
                controller = NetworkController(match_number)
                controller.receive(CommandSender(match_number).datagram(1, [Charge(1)]))
                self.assertEqual(controller.poll(1, STATE), [Charge(1)])
        for match_number in JUST_OUTSIDE:
            with self.subTest(match_number=match_number), self.assertRaises(ValueError):
                NetworkController(match_number)


class LossyChannelTest(unittest.TestCase):
    def test_every_one_off_command_is_taken_once_in_order_and_the_intents_end_equal(self) -> None:
        rng = random.Random(SEED)
        sender = CommandSender(MATCH)
        controller = NetworkController(MATCH)
        guest = PlayerIntent()
        host = PlayerIntent()
        arrivals: dict[int, list[tuple[int, bytes]]] = {}  # arrival tick -> (tick sent, datagram)
        sent: list[Command] = []  # the one-off commands, as the guest made them
        taken: list[Command] = []  # the one-off commands, as the host took them
        lost = repeated = swapped = very_late = 0
        newest_delivered = 0
        for tick in range(1, CHANNEL_TICKS + 2):
            final = tick > CHANNEL_TICKS  # one last datagram that gets through; old copies may follow it
            if final:
                commands: list[Command] = [Move(tick, 1.0, -1.0), Aim(tick, 1.0)]  # so the end is not all zeros
            else:
                commands = _random_commands(rng, tick, guest.charging)
            for command in commands:
                command.execute(guest)
            sent.extend(command for command in commands if not isinstance(command, (Move, Aim)))
            datagram = sender.datagram(tick, commands)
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
            due = [arrival for arrival in sorted(arrivals) if arrival <= tick or final]
            for arrival in due:
                for sent_tick, received in arrivals.pop(arrival):
                    swapped += sent_tick < newest_delivered
                    newest_delivered = max(newest_delivered, sent_tick)
                    controller.receive(received)
            for command in controller.poll(tick, STATE):
                if not isinstance(command, (Move, Aim)):
                    taken.append(command)
                command.execute(host)
            host.clear_edges()  # as the game loop does after every tick
        releases = sum(isinstance(command, Release) for command in sent)
        for what_happened in (lost, repeated, swapped, very_late, releases):
            self.assertGreater(what_happened, 0)  # the channel did its worst, and there was a lot to lose
        self.assertEqual(taken, sent)
        self.assertEqual(_held(host), _held(guest))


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


class _Idle:
    def poll(self, tick: int, state: HockeyState) -> list[Command]:
        return []


class GameLoopTest(unittest.TestCase):
    def test_the_remote_player_plays_through_the_same_contract_as_the_keyboard(self) -> None:
        hockey = _RecordingHockey()
        network = NetworkController(MATCH)
        loop = GameLoop(hockey, [network, _Idle()], FixedStep())
        network.receive(CommandSender(MATCH).datagram(1, [Move(1, 1.0, 0.0)]))
        loop.advance(TICK_NS)
        self.assertEqual(hockey.first_seat_moves, [(1.0, 0.0)])


if __name__ == "__main__":
    unittest.main()
