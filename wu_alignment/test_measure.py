from fractions import Fraction
import unittest

from .measure import indices


class TimestampTests(unittest.TestCase):
    def test_ties_round_up(self):
        self.assertEqual(indices(list(range(60)), Fraction(1, 30), 2), ([14, 44], [14, 44]))

    def test_exact_rational_grid(self):
        for rate in (16, 25, 30, Fraction(30000, 1001)):
            pts = list(range(int(rate * 60)))
            a, b = indices(pts, 1/Fraction(rate))
            for i, j, k in zip(a, b, range(60)):
                for x, edge in [(i, Fraction(1, 2)), (j, Fraction(29, 60))]:
                    self.assertTrue(x < (k+edge)*rate <= x+1)
            self.assertEqual(a == b, rate in (16, 25, 30))

    def test_irregular(self):
        self.assertEqual(indices([0, 480, 484, 499, 500, 990], Fraction(1, 1000), 1),
                         ([3], [1]))

    def test_invalid(self):
        for pts in ([1, 2], [0, 0, 2], [0, 3, 2], [0], []):
            with self.assertRaises(ValueError):
                indices(pts, Fraction(1, 2), 1)
