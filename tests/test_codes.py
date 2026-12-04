import unittest
from collections.abc import Iterable

from party.core.codes import (
    ALPHABET,
    OTHER_KEY,
    START,
    CodeRecogniser,
    CodeState,
    build_transitions,
)

CODES: tuple[str, ...] = ("coral", "cobre", "ciano")  # all start with C, and two with CO


def _type(recogniser: CodeRecogniser, symbols: Iterable[str]) -> list[str]:
    """Every code recognised while `symbols` are read, in order."""
    return [code for symbol in symbols for code in recogniser.read(symbol)]


class TransitionsTest(unittest.TestCase):
    def setUp(self) -> None:
        self.table: dict[tuple[CodeState, str], frozenset[CodeState]] = build_transitions(CODES)

    def test_a_shared_first_letter_has_several_next_states(self) -> None:
        self.assertEqual(
            self.table[(START, "c")],
            {START, CodeState("coral", 1), CodeState("cobre", 1), CodeState("ciano", 1)},
        )

    def test_the_start_goes_back_to_itself_on_every_symbol(self) -> None:
        for symbol in ALPHABET:
            with self.subTest(symbol=symbol):
                self.assertIn(START, self.table[(START, symbol)])

    def test_inside_a_branch_only_the_next_letter_goes_on(self) -> None:
        self.assertEqual(self.table[(CodeState("cobre", 2), "b")], {CodeState("cobre", 3)})
        self.assertNotIn((CodeState("cobre", 2), "r"), self.table)  # "cor": that path dies, coral's lives

    def test_a_complete_code_has_no_way_on(self) -> None:
        done = CodeState("coral", len("coral"))
        self.assertFalse([pair for pair in self.table if pair[0] == done])

    def test_the_table_has_the_start_row_and_one_rule_per_letter_after_the_first(self) -> None:
        rules = len(ALPHABET) + sum(len(code) - 1 for code in CODES)
        self.assertEqual(len(self.table), rules)


class CodeRecogniserTest(unittest.TestCase):
    def setUp(self) -> None:
        self.codes: CodeRecogniser = CodeRecogniser(CODES)

    def test_it_starts_in_the_start_state_only(self) -> None:
        self.assertEqual(self.codes.active, {START})

    def test_each_code_typed_alone_is_recognised_on_its_last_letter(self) -> None:
        for code in CODES:
            with self.subTest(code=code):
                self.codes.reset()
                self.assertEqual([self.codes.read(letter) for letter in code[:-1]], [()] * (len(code) - 1))
                self.assertEqual(self.codes.read(code[-1]), (code,))

    def test_the_trace_holds_every_code_still_possible(self) -> None:
        """As the trace of P5 p.13: the set after each symbol."""
        self.codes.read("c")
        self.assertEqual(
            self.codes.active, {START, CodeState("coral", 1), CodeState("cobre", 1), CodeState("ciano", 1)}
        )
        self.codes.read("o")
        self.assertEqual(self.codes.active, {START, CodeState("coral", 2), CodeState("cobre", 2)})
        self.codes.read("b")
        self.assertEqual(self.codes.active, {START, CodeState("cobre", 3)})

    def test_a_wrong_letter_kills_only_the_paths_it_breaks(self) -> None:
        self.assertEqual(_type(self.codes, "cobral"), [])
        self.assertEqual(self.codes.active, {START})

    def test_a_code_can_start_on_the_letter_that_broke_another(self) -> None:
        """No reset: q0 is always in the set, so the C that breaks "co" starts every code again."""
        self.assertEqual(_type(self.codes, "cocoral"), ["coral"])

    def test_a_code_inside_other_keys_is_recognised(self) -> None:
        self.assertEqual(_type(self.codes, ["x", OTHER_KEY, *"ciano", OTHER_KEY]), ["ciano"])

    def test_another_key_in_the_middle_breaks_the_code(self) -> None:
        self.assertEqual(_type(self.codes, ["c", "o", OTHER_KEY, "r", "a", "l"]), [])

    def test_a_code_typed_twice_is_recognised_twice(self) -> None:
        self.assertEqual(_type(self.codes, "coralcoral"), ["coral", "coral"])

    def test_a_complete_code_leaves_the_set_on_the_next_symbol(self) -> None:
        _type(self.codes, "coral")
        self.assertIn(CodeState("coral", 5), self.codes.active)
        self.codes.read(OTHER_KEY)
        self.assertEqual(self.codes.active, {START})

    def test_a_code_that_ends_another_is_recognised_with_it(self) -> None:
        codes = CodeRecogniser(("bre", "cobre"))
        self.assertEqual(_type(codes, "cobre"), ["bre", "cobre"])

    def test_reset_goes_back_to_the_start(self) -> None:
        _type(self.codes, "cor")
        self.codes.reset()
        self.assertEqual(self.codes.active, {START})
        self.assertEqual(_type(self.codes, "al"), [])

    def test_with_no_codes_nothing_is_ever_recognised(self) -> None:
        codes = CodeRecogniser(())
        self.assertEqual(_type(codes, "coral"), [])
        self.assertEqual(codes.active, {START})

    def test_a_symbol_outside_the_alphabet_is_refused(self) -> None:
        for symbol in ("C", "1", "", "co"):
            with self.subTest(symbol=symbol):
                with self.assertRaises(ValueError):
                    self.codes.read(symbol)

    def test_a_code_must_be_a_word_of_small_letters_given_once(self) -> None:
        for codes in (("",), ("Coral",), ("co ral",), ("c?",), ("coral", "coral")):
            with self.subTest(codes=codes):
                with self.assertRaises(ValueError):
                    CodeRecogniser(codes)


if __name__ == "__main__":
    unittest.main()
