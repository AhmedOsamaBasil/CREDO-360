import gzip
import json
import unittest

from .validate_grid import SUMMARY, OUT, TARGET, read, digest, table
from wu_feasibility.spec import ROOT


class GridResults(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.summary = read(TARGET/'summary.json')
        cls.rows = json.loads(gzip.decompress((TARGET/'grid.json.gz').read_bytes()))

    def test_full_census(self):
        self.assertEqual(digest(self.summary), SUMMARY)
        self.assertEqual(digest(self.rows), self.summary['rows_sha256'])
        self.assertEqual(len(self.rows), 8136)
        self.assertEqual(len(self.summary['retained_exclusions']), 6)
        self.assertEqual((OUT/'event_grid_rows.tex').read_bytes(), table(self.summary))

    def test_falsification(self):
        for r in self.rows:
            if r['pattern'] == '00':
                self.assertEqual(r['status'], 'no_universal_promise')
            if r['pattern'] == '22':
                self.assertEqual(r['status'], 'no_event')
            if r['status'] == 'admit':
                self.assertEqual(r['pattern'], '12')
                w = r['evaluation']['geometry']
                self.assertTrue(all(w['observed_pass'] + w['response_pass']))
                self.assertEqual(max(r['necessary']), w['extra'])
                self.assertTrue(all(x > 0 for x in r['debts']))

    def test_scope_and_concentration(self):
        for mode, n in [('conditional_half_second', 98), ('ideal', 102)]:
            s = self.summary['modes'][mode]
            self.assertEqual(s['patterns']['12']['status']['no_event'], 141)
            self.assertEqual(s['full_grid']['distinct_admitted_pairs'], n)
            self.assertEqual(s['full_grid']['exact_minimum_cost'], n)
            self.assertEqual(s['full_grid']['admitting_clips'], 3)
            self.assertEqual(s['full_grid']['per_clip']['e2v03']+s['full_grid']['per_clip']['e2v07'], 96)
        p = self.summary['modes']['conditional_half_second']['patterns']['12']['rules']
        self.assertEqual([p[k]['offers'] for k in ('convex','single','geometry','point')], [3,55,98,217])
        self.assertEqual([p['point'][k] for k in ('recorded_failures','response_refutations')], [1,162])

    def test_no_matched_primary_clock_for_admitted_pair_and_path(self):
        plan = json.loads(gzip.decompress((ROOT/'wu_playback/results/plan_v1/cases.json.gz').read_bytes()))
        for row in self.rows:
            if row['mode'] != 'conditional_half_second' or row['status'] != 'admit':
                continue
            for case in plan['cases']:
                if (not case['buffered'] and case['unit_seconds'] == 10 and
                        (case['clip'], case['recipient'], case['donor']) ==
                        (row['clip'], row['recipient'], row['peer'])):
                    self.assertNotEqual(case['path'], row['evaluation']['geometry']['path'])
