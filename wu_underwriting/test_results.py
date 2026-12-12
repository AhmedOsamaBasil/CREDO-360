from fractions import Fraction
from random import Random
import unittest

from .build import MODES, OUTPUT, SCALE, read, digest
from .core import curve, paths
from .diagnosis import CAPACITY, REPORT
from .reduction import OUT, reduced, values
from .test_core import rates


class PeerElimination(unittest.TestCase):
    def test_cheapest_not_reference(self):
        costs = [[1600000,1600000,600000,400000,1000000,1600000] for _ in range(6)]
        table = rates()
        table[2][4] = 10
        result = reduced(costs, table, 0)
        self.assertEqual(result['peer'], [3]*4)
        self.assertGreater(result['frontier'][-1]['credit'], 0)
        full = paths(costs, 0)
        fixed = [p for p in full if all(b == 2 for _, b in p['path'])]
        self.assertEqual(curve(fixed, table)[-1]['credit'], 0)
        self.assertEqual(values(curve(full, table)), values(result['frontier']))

    def test_cheaper_unsafe_peer(self):
        costs = [[1600000,1600000,600000,400000,1000000,1600000] for _ in range(6)]
        table = rates()
        table[2][4], table[2][3] = 10, -1
        result = reduced(costs, table, 0)
        self.assertEqual(result['peer'][0], 2)
        self.assertEqual(result['frontier'][-1]['credit'], 0)

    def test_both_clocks_small_constructed_catalogues(self):
        rng = Random(31)
        for _ in range(15):
            costs = [[1,1,rng.randrange(200000,750001),rng.randrange(140000,900000),
                      rng.randrange(650000,1400000),2000000] for _ in range(6)]
            table = [[0,0,0]+[rng.randint(-2,5) for _ in range(3)] for _ in range(6)]
            for eta in MODES.values():
                self.assertEqual(values(reduced(costs, table, eta)['frontier']),
                                 values(curve(paths(costs, eta), table)))


class Published(unittest.TestCase):
    def test_scope(self):
        data = read(OUTPUT/'capacity.json')
        self.assertEqual(digest(data), CAPACITY)
        self.assertEqual(len(data['clips']), 16)
        for modes in data['totals'].values():
            for val in modes.values():
                self.assertEqual(val['positive_capacity_clips']['geometry'], 6)
                self.assertEqual(val['geometry_above_single'], 4)
                self.assertEqual(val['original_admissions'], 0)
                self.assertEqual(val['original_excluded'], 452)

    def test_qualification(self):
        data = read(REPORT/'diagnosis.json')
        v = data['totals']
        self.assertEqual((v['positive_steps'], v['matched_steps'], v['executions']), (14, 3, 9))
        self.assertEqual(v['within_envelope'], 72)
        self.assertGreater(Fraction(v['minimum_slack_seconds']), 0)
        self.assertEqual(Fraction(v['max_gap'], SCALE), Fraction(12, 100000))
        for s in data['schedules']:
            for r in s.get('recorded_matches', []):
                self.assertFalse(any(r['original_success']))

    def test_reduced_results(self):
        rows = read(OUT/'reduction.json')['curves']
        self.assertEqual(len(rows), 120)
        self.assertTrue(all(r['fixed_peer_values_match'] for r in rows))
        subset = [r for r in rows if r['clock'] == 'primary' and r['mode'] == 'conditional_half_second'
                  and r['rate'] == 'geometry']
        self.assertEqual(sum(r['resource_and_floor_safe'] for r in subset), 34)
        self.assertEqual(sum(r['full_paths'] for r in subset), 7360)
