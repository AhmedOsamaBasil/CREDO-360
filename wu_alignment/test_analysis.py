import unittest

from .analysis import (transition, shifts, paired, playback, compare, load_sources,
                        EXPORT, ACCOUNTS, MODES)


class PairTests(unittest.TestCase):
    def test_offsetting(self):
        result = transition([(True, False), (False, True), (True, True)])
        self.assertEqual(result, dict(n=3, primary=2, aligned=2, lost=1, gained=1))

    def test_missing_not_false(self):
        with self.assertRaises(ValueError):
            transition([(None, False)])

    def test_key_protection(self):
        a, b = {'id': 1}, {'id': 2}
        self.assertEqual(paired([b, a], [a, b], ['id']), [(a, a), (b, b)])
        for x in ([a, a], [b]):
            with self.assertRaises(ValueError):
                paired(x, [a, b], ['id'])

    def test_relative_change(self):
        row = shifts([(8, 6), (4, 5)])
        self.assertEqual(row['median_relative'], '0')
        self.assertEqual(row['median_absolute_relative'], '1/4')


class IdentityTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = load_sources()

    def test_analytic_identity(self):
        a, b, c, d = self.data
        report, pairs, _ = compare(a, a, b, c, d)
        self.assertEqual(len(pairs), 904)
        for mode in MODES:
            r = report[mode]
            self.assertEqual(r['debt']['changed'], 0)
            self.assertEqual(r['decisions']['strong']['primary'], 328)
            self.assertEqual(r['decisions']['additional']['primary'], 56)
            self.assertEqual(r['decisions']['bellman']['primary'], 452)
            self.assertEqual(len(r['controls']), 11)
            for record in r['controls'].values():
                self.assertEqual(record['executed_path_changes'], 0)
                self.assertEqual(record['status_changes'], 0)

    def test_playback_identity(self):
        a, b, _, _ = self.data
        rows, report = playback(EXPORT, b, a, a)
        self.assertEqual(len(rows), 366)
        for row in rows:
            for key in ACCOUNTS:
                self.assertEqual(row[key][0], row[key][1])
        for key, expected in zip(ACCOUNTS, (36, 24)):
            r = report['groups']['none'][key]['resource_protected_half']
            self.assertEqual(r, dict(n=360, primary=expected, aligned=expected, lost=0, gained=0))
