import math
import unittest

from party.core.interpolation import lerp, lerp_angle


class InterpolationTest(unittest.TestCase):
    def test_lerp_goes_from_start_to_end(self) -> None:
        self.assertEqual([lerp(10.0, 20.0, alpha) for alpha in (0.0, 0.25, 1.0)], [10.0, 12.5, 20.0])

    def test_lerp_angle_takes_the_short_way_across_pi(self) -> None:
        start, end = math.radians(170), math.radians(-170)
        self.assertAlmostEqual(lerp_angle(start, end, 0.5), math.radians(180))
        self.assertAlmostEqual(lerp_angle(start, end, 1.0), math.radians(190))

    def test_lerp_angle_is_lerp_for_small_turns(self) -> None:
        self.assertAlmostEqual(lerp_angle(0.5, 1.0, 0.5), lerp(0.5, 1.0, 0.5))


if __name__ == "__main__":
    unittest.main()
