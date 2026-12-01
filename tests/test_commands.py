import math
import unittest

from party.core.commands import (
    COMMAND_TYPES,
    Aim,
    Charge,
    Command,
    Move,
    Neutral,
    PlayerIntent,
    Release,
    Undo,
    unpack_command,
)
from party.core.state import MAX_TICK


class PackTest(unittest.TestCase):
    def test_every_command_survives_pack_and_unpack(self) -> None:
        commands: list[Command] = [
            Move(7, -1.0, 0.5), Aim(8, 0.25), Charge(9), Release(10), Neutral(11), Undo(12),
        ]
        for command in commands:
            with self.subTest(command=command):
                packed = command.pack()
                decoded, end = unpack_command(packed)
                self.assertEqual(decoded, command)
                self.assertEqual(end, len(packed))

    def test_axes_cross_the_network_as_float32(self) -> None:
        decoded, _ = unpack_command(Move(5, 0.1, -0.3).pack())
        assert isinstance(decoded, Move)
        self.assertNotEqual(decoded.x, 0.1)
        self.assertTrue(math.isclose(decoded.x, 0.1, rel_tol=1e-6))
        self.assertTrue(math.isclose(decoded.y, -0.3, rel_tol=1e-6))

    def test_commands_read_back_to_back(self) -> None:
        commands: list[Command] = [Move(1, 1.0, 0.0), Charge(1), Aim(2, -0.5)]
        data = b"".join(command.pack() for command in commands)
        offset = 0
        decoded: list[Command] = []
        while offset < len(data):
            command, offset = unpack_command(data, offset)
            decoded.append(command)
        self.assertEqual(decoded, commands)

    def test_type_ids_are_unique(self) -> None:
        type_ids = [command.TYPE_ID for command in COMMAND_TYPES]
        self.assertEqual(len(type_ids), len(set(type_ids)))

    def test_unknown_type_id_is_rejected(self) -> None:
        with self.assertRaises(ValueError):
            unpack_command(bytes([99, 0, 0, 0, 0]))

    def test_truncated_data_is_rejected(self) -> None:
        packed = Move(3, 0.5, 0.5).pack()
        for size in (2, len(packed) - 1):
            with self.subTest(size=size), self.assertRaises(ValueError):
                unpack_command(packed[:size])

    def test_negative_offset_is_rejected(self) -> None:
        packed = Move(3, 0.5, 0.5).pack()
        with self.assertRaises(ValueError):
            unpack_command(packed, -len(packed))

    def test_tick_outside_four_bytes_is_rejected(self) -> None:
        for tick in (-1, MAX_TICK + 1):
            with self.subTest(tick=tick):
                with self.assertRaises(ValueError):
                    Charge(tick)
                with self.assertRaises(ValueError):
                    Move(tick, 0.0, 0.0)

    def test_axis_outside_range_is_rejected(self) -> None:
        for bad in (1.5, -1.01, float("nan")):
            with self.subTest(bad=bad):
                with self.assertRaises(ValueError):
                    Move(0, bad, 0.0)
                with self.assertRaises(ValueError):
                    Aim(0, bad)


class ExecuteTest(unittest.TestCase):
    def test_move_and_aim_write_only_their_fields(self) -> None:
        intent = PlayerIntent()
        Move(0, 0.5, -1.0).execute(intent)
        Aim(0, 1.0).execute(intent)
        self.assertEqual(intent, PlayerIntent(move_x=0.5, move_y=-1.0, turn=1.0))

    def test_release_ends_the_charge_until_edges_clear(self) -> None:
        intent = PlayerIntent()
        Charge(0).execute(intent)
        self.assertTrue(intent.charging)
        Release(1).execute(intent)
        self.assertFalse(intent.charging)
        self.assertTrue(intent.released)
        intent.clear_edges()
        self.assertFalse(intent.released)

    def test_neutral_drops_everything_without_a_shot(self) -> None:
        intent = PlayerIntent()
        Move(0, 1.0, -1.0).execute(intent)
        Aim(0, -1.0).execute(intent)
        Release(0).execute(intent)
        Charge(1).execute(intent)
        Undo(1).execute(intent)
        Neutral(2).execute(intent)
        self.assertEqual(intent, PlayerIntent())

    def test_undo_lasts_until_edges_clear_and_touches_nothing_else(self) -> None:
        intent = PlayerIntent()
        Charge(0).execute(intent)
        Undo(1).execute(intent)
        self.assertEqual(intent, PlayerIntent(charging=True, undo=True))
        intent.clear_edges()
        self.assertEqual(intent, PlayerIntent(charging=True))


if __name__ == "__main__":
    unittest.main()
