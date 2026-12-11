"""Constructed fixtures only; no measurement, tuning, or new media outcomes."""
from copy import deepcopy
from itertools import product
import random
import unittest

from .core import relaxed_bounds, rules_out, triage, SLOT
from .build import independent_bounds


def fixture():
    costs = [[100000]*6 for _ in range(6)]
    durations = [SLOT]*6
    responses = [[0, 0, 0, 10, 20, 30] for _ in range(6)]
    return costs, durations, responses


class BoundsTests(unittest.TestCase):
    def test_fourth_parent_cannot_finish(self):
        x = relaxed_bounds(*fixture(), 0)['bounds']
        self.assertEqual(x, {'unconstrained': 120*SLOT, 'parent_cap': 120*SLOT,
                             'parent_cap_and_cadence': 90*SLOT})

    def test_negative_rates_and_empty_deadline_set(self):
        c, d, q = fixture()
        q = [[0, 0, 0, -1, -2, -3] for _ in range(6)]
        self.assertEqual(relaxed_bounds(c, d, q, 100*SLOT)['bounds']['parent_cap_and_cadence'], 0)

    def test_no_feasible_pairs_returns_zero_not_error(self):
        c, d, q = fixture(); c = [[900000]*6 for _ in range(6)]
        self.assertEqual(relaxed_bounds(c, d, q, 0)['bounds']['parent_cap'], 0)

    def test_exact_cap_inclusive(self):
        c, d, q = fixture(); c = [[750000]*6 for _ in range(6)]
        result = relaxed_bounds(c, d, q, 0)
        self.assertTrue(all(a['cap_ok'] for a in result['stages'][0]['candidates']))
        self.assertEqual(result['bounds']['parent_cap'], 120*SLOT)

    def test_exact_deadline_inclusive(self):
        c, d, q = fixture(); c[4] = [740250]*6
        x = relaxed_bounds(c, d, q, 0)
        self.assertEqual(x['stages'][2]['candidates'][0]['optimistic_recipient_end_ticks'], 40*150000)
        self.assertEqual(x['stages'][2]['gains']['parent_cap_and_cadence'], 30*SLOT)
        self.assertEqual(relaxed_bounds(c, d, q, 1)['stages'][2]['gains']['parent_cap_and_cadence'], 0)

    def test_nonmonotone_costs_allowed(self):
        c, d, q = fixture(); c[2][2] = 800000; c[2][3] = 300000
        x = relaxed_bounds(c, d, q, 0)
        self.assertTrue(any(a['rungs']==[2, 3] and a['cap_ok'] for a in x['stages'][0]['candidates']))

    def test_large_integers_not_floats(self):
        c, d, q = fixture(); q[2][5] = 2**64+1
        x = relaxed_bounds(c, d, q, 0)['bounds']
        self.assertEqual(x['unconstrained'], (2**64+1+90)*SLOT)
        self.assertEqual(x, independent_bounds(c, d, q, 0))

    def test_input_validation(self):
        for kind in ('short', 'float', 'boolean', 'zero_cost', 'duration', 'reference', 'negative_eta'):
            with self.subTest(kind=kind):
                c, d, q = fixture(); eta=0
                if kind=='short': c.pop()
                if kind=='float': c[2][3]=1.5
                if kind=='boolean': q[2][3]=True
                if kind=='zero_cost': c[2][3]=0
                if kind=='duration': d[2]=SLOT-1
                if kind=='reference': q[2][2]=1
                if kind=='negative_eta': eta=-1
                with self.assertRaises(ValueError): relaxed_bounds(c,d,q,eta)

    def test_independent_rational_random_fixtures(self):
        rng=random.Random(38101)
        for i in range(50):
            with self.subTest(i=i):
                c=[[rng.randrange(1, 1600000) for _ in range(6)] for _ in range(6)]
                q=[[0,0,0]+[rng.randrange(-100,200) for _ in range(3)] for _ in range(6)]
                eta=rng.randrange(0, 100000)
                self.assertEqual(relaxed_bounds(c,[SLOT]*6,q,eta)['bounds'], independent_bounds(c,[SLOT]*6,q,eta))

    def test_all_paths_below_bound_with_resource_and_clock_coupling(self):
        # Exhaustively inspect all 16^4 paths for three constructed catalogues.
        rng=random.Random(761)
        for case in range(3):
            c=[[rng.randrange(1,9)*100000 for _ in range(6)] for _ in range(6)]
            for row in c: row[2]=100000
            q=[[0,0,0]+[rng.randrange(-10,100) for _ in range(3)] for _ in range(6)]
            eta=case*37500; reserve=sum(2*c[t][2] for t in range(2,6))
            upper=relaxed_bounds(c,[SLOT]*6,q,eta)['bounds']['parent_cap_and_cadence']
            best=0
            for path in product(tuple(product(range(2,6), repeat=2)),repeat=4):
                spent=h=end=credit=0
                for t,(a,b) in enumerate(path,2):
                    total=c[t][a]+c[t][b]; spent+=max(0,total-2*c[t][2])
                    if total>1500000 or spent>reserve: break
                    arrival=h+19500+min(2*c[t][a],total)
                    end=max(end,arrival)+SLOT+eta
                    if end<=6000000: credit+=max(0,q[t][a])*SLOT
                    h=max(h+SLOT,h+19500+total)
                else: best=max(best,credit)
            self.assertLessEqual(best,upper)


class TriageTests(unittest.TestCase):
    def test_strict_target_and_zero_debt(self):
        self.assertFalse(rules_out(5,10)); self.assertTrue(rules_out(4,10))
        self.assertFalse(rules_out(0,0))

    def test_meanings_and_no_hindsight_inputs(self):
        self.assertEqual(triage(10,'impossible',0),'decline_fixed_target')
        self.assertEqual(triage(10,'abstain',4),'withhold_universal_promise')
        self.assertEqual(triage(10,'abstain',5),'unresolved')
        self.assertEqual(triage(10,'admit',5),'conditional_admission')
        self.assertEqual(triage(0,'abstain',0),'no_event')
        with self.assertRaises(ValueError): triage(10,'admit',4)
        with self.assertRaises(TypeError): triage(10,'abstain',4,True)

    def test_invalid_disposition(self):
        with self.assertRaises(ValueError): triage(10,'success',5)


if __name__ == '__main__':
    unittest.main()
