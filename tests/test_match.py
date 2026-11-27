import unittest

from party.net.match import MATCH_HEADER, match_header


class MatchHeaderTest(unittest.TestCase):
    def test_the_header_is_one_byte_with_the_match_number(self) -> None:
        self.assertEqual(MATCH_HEADER.size, 1)
        self.assertEqual(match_header(0), b"\x00")
        self.assertEqual(match_header(255), b"\xff")

    def test_a_number_that_does_not_fit_the_header_is_refused(self) -> None:
        for number in (-1, 256):  # by hand, not from the module: a wrong constant would agree with itself
            with self.subTest(number=number), self.assertRaises(ValueError):
                match_header(number)


if __name__ == "__main__":
    unittest.main()
