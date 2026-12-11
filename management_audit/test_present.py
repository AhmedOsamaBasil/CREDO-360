"""Exact figure-data and TeX checks; no figure-dependent scientific selection."""
from copy import deepcopy
import json
import unittest
from .build import assemble, load_sources
from .present import figure_data, tables


class PresentationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):cls.evidence=assemble(*load_sources())

    def test_all_clips_and_counts(self):
        data=figure_data(self.evidence)
        self.assertEqual(len(data['clips']),10)
        self.assertEqual(data['excluded'],[403,440,452,452])
        self.assertEqual(data['target'],'1/2')

    def test_source_bound_rows_and_exact_counts(self):
        out=tables(self.evidence)
        self.assertEqual(len(out),5)
        self.assertEqual(len(out['elementary_bound_rows.tex'].decode().splitlines()),17)
        self.assertIn(b'143 & 185 & 328',out['management_rows.tex'])
        self.assertIn(b'73 & 51 & 124',out['management_rows.tex'])
        self.assertTrue(all(raw.startswith(b'% Existing-data management evidence SHA-256:') for raw in out.values()))

    def test_invalid_schema_rejected(self):
        e=deepcopy(self.evidence);e['schema']='other'
        with self.assertRaises(ValueError):figure_data(e)

    def test_excluded_clips_are_not_zero_effects(self):
        out=tables(self.evidence)['elementary_bound_rows.tex'].decode()
        self.assertIn('e1v07 & -- & -- & -- & -- & --',out)

    def test_case_order_survives_canonical_json(self):
        restored=json.loads(json.dumps(self.evidence,sort_keys=True))
        self.assertEqual(tables(self.evidence),tables(restored))
        out=tables(restored)['management_case_rows.tex'].decode()
        self.assertIn('2 & e1v01 & 41$\\to$42',out)
        self.assertIn('3 & e1v01 & 15$\\to$16',out)


if __name__=='__main__':unittest.main()
