"""Regression of the complete already exposed corpus and causal API boundary."""
from copy import deepcopy
import unittest
from .build import assemble, load_sources


class ArtifactTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.inputs = load_sources()
        cls.result = assemble(*cls.inputs)

    def test_complete_census_and_original_exclusions(self):
        self.assertEqual(len(self.result['clips']),16)
        self.assertEqual(sum(c['eligible'] for c in self.result['clips']),10)
        self.assertEqual(len(self.result['pairs']),904)
        self.assertEqual(self.result['independent_rational_checks'],20)

    def test_published_comparator_counts_both_modes(self):
        for row in self.result['totals'].values():
            self.assertEqual(row['excluded'], {'unconstrained':403,'parent_cap':440,
                'parent_cap_and_cadence':452,'bellman':452})
            self.assertEqual(row['same_upper_pairs'],425)
            self.assertEqual(row['management_counts'], {'decline_fixed_target':328,'withhold_universal_promise':124})
            self.assertEqual(row['known_trace_feasible_hindsight_only'],50)
            self.assertEqual(row['additional_strong_rejections'],56)

    def test_effective_ladder(self):
        self.assertEqual(self.result['action_catalogue'], {'recovery_parents':40,'rung4_available':12,'rung5_available':0})

    def test_hindsight_does_not_change_management_diagnosis(self):
        records, manifest, summary, sources = deepcopy(self.inputs)
        p=next(p for r in records if r['eligible'] for p in r['pairs']
               if p['modes'][0]['geometric_certificate']['status']=='abstain')
        for m in p['modes']:
            m['known_trace_feasible']=not m['known_trace_feasible']
            m['known_max']=p['loss'] if m['known_trace_feasible'] else 0
        changed=assemble(records,manifest,summary,sources)
        self.assertEqual([p['management_diagnosis'] for p in changed['pairs']],
                         [p['management_diagnosis'] for p in self.result['pairs']])

    def test_tampered_costs_rejected(self):
        records, manifest, summary, sources=deepcopy(self.inputs)
        next(r for r in records if r['eligible'])['costs'][2][3]+=1
        with self.assertRaises(ValueError): assemble(records,manifest,summary,sources)

    def test_tampered_response_rejected(self):
        records, manifest, summary, sources=deepcopy(self.inputs)
        next(r for r in records if r['eligible'])['native_adversary_responses'][0]['signed_credit_rate']+=1
        with self.assertRaises(ValueError): assemble(records,manifest,summary,sources)

    def test_tampered_upper_rejected(self):
        records, manifest, summary, sources=deepcopy(self.inputs)
        next(r for r in records if r['eligible'])['contexts'][0]['adaptive_bound']['credit_upper']=10**30
        with self.assertRaises(ValueError): assemble(records,manifest,summary,sources)

    def test_examples_are_reproducible_not_new_validation(self):
        cases=self.result['illustrations']['cases']
        self.assertEqual(len(cases),3)
        self.assertTrue(all(c is not None for c in cases.values()))
        for name,item in cases.items():
            self.assertEqual(item['mode'],'conditional_half_second')
            self.assertTrue(item['rules_out']['parent_cap_and_cadence'])


if __name__=='__main__': unittest.main()
