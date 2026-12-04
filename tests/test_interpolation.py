import unittest

from party.core.interpolation import lerp


class InterpolationTest(unittest.TestCase):
    def test_lerp_goes_from_start_to_end(self) -> None:
        self.assertEqual([lerp(10.0, 20.0, alpha) for alpha in (0.0, 0.25, 1.0)], [10.0, 12.5, 20.0])


if __name__ == "__main__":
    unittest.main()
