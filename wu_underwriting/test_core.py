import unittest

from .core import SLOT, DEADLINE, paths, curve, score, provision, paired_witness, bracket


def rates():
    return [[0]*6 for _ in range(6)]


def option(cost=0, a=2, b=2):
    return {'path': [[a,b]]+[[2,2]]*3, 'extra': cost, 'ends': [[DEADLINE, DEADLINE]]*4}


class UnderwritingTests(unittest.TestCase):
    def test_floor_filters_both_late_users(self):
        for u in (0, 1):
            row = option(a=3)
            row['path'][3][u] = 4
            row['ends'][-1] = [DEADLINE+1]*2
            lo = rates()
            lo[2][3], lo[5][4] = 10, -1
            self.assertIsNone(score(row, lo))

    def test_deadline_and_target_inclusive(self):
        lo = rates()
        lo[2][3] = 7
        eq = option(5, 3)
        f = curve([eq, option()], lo)
        self.assertIsNone(provision(f, 0))
        self.assertEqual(provision(f, 14*SLOT)['extra'], 5)
        self.assertIsNone(provision(f, 14*SLOT+1))
        eq['ends'][0][0] += 1
        self.assertEqual(score(eq, lo), 0)

    def test_cheapest_lex_ties_and_dominance(self):
        lo = rates()
        lo[2][3:] = [1, 3, 3]
        f = curve([option(), option(5,5), option(5,4), option(6,3), option(3,3)], lo)
        self.assertEqual([r['extra'] for r in f], [0, 3, 5])
        self.assertEqual(f[-1]['path'][0], [4, 2])
        self.assertEqual(provision(f, SLOT)['extra'], 3)

    def test_common_path_not_separate_witnesses(self):
        a, b = rates(), rates()
        a[2][3], b[2][4] = 2, 3
        rows = [option(), option(1,3), option(2,4)]
        self.assertTrue(all(provision(curve(rows, x), SLOT) for x in (a,b)))
        self.assertIsNone(paired_witness(rows, [a,b], [SLOT,SLOT]))
        a[2][4] = 1
        self.assertEqual(paired_witness(rows, [a,b], [2*SLOT,6*SLOT])['extra'], 2)
        self.assertIsNone(paired_witness(rows, [a,b], [0,6*SLOT]))

    def test_unresolved_is_not_decline(self):
        r = rates()
        rows = [option(), option(0, 3)]
        low = curve(rows, r)
        r[2][3] = 1
        high = curve(rows, r)
        self.assertEqual(bracket(low, high, 0)['status'], 'no_event')
        self.assertEqual(bracket(low, high, 1)['status'], 'unresolved')
        self.assertEqual(bracket(high, high, 1)['sufficient_bytes'], 0)
        self.assertEqual(bracket(low, high, 2*SLOT+1)['status'], 'no_universal_promise')
        with self.assertRaises(ValueError):
            bracket(high, low, 1)

    def test_nonrefilling_and_nonmonotone(self):
        c = [[1000000]*6 for _ in range(6)]
        for row in c:
            row[2:4] = [100000, 90000]
        c[2][5], c[3][4] = 910000, 900000
        rows = paths(c, 75000)
        self.assertTrue(any(r['extra'] == 800000 for r in rows))
        self.assertFalse(any(r['extra'] > 800000 for r in rows))
        self.assertFalse(any(r['path'][0] == [5, 2] for r in rows))
        c[4][2] = 750001
        with self.assertRaises(ValueError):
            paths(c, 0)

    def test_validate_rate(self):
        for v in (True, 1.0, 2):
            x = rates()
            x[2][2] = v
            with self.assertRaises(ValueError):
                curve([option()], x)
