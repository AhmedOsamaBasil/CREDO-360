import unittest
from .analysis import DEFAULT, read, bind, load_sources, ACCOUNTS, CONTROLS
from .present import run


class PublishedTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.r = read(DEFAULT/'analysis/evidence.json')

    def test_lineage(self):
        line, labels = bind(DEFAULT/'media', load_sources()[1])
        self.assertEqual(self.r['labels'], labels)
        self.assertEqual(sum(c['changed_indices'] for c in line['clips']), 156)
        self.assertEqual(sum(len(c['changed_gray_bins']) for c in line['clips']), 155)
        self.assertEqual(sum(c['scalar_cells'] for c in line['clips']), 97632)
        for c in line['clips']:
            if c['clip'] in CONTROLS:
                self.assertEqual(c['direct_pts'], c['aligned_pts'])
        for field, lost, gained in [('parent', 74, 9), ('child', 373, 145)]:
            f = [v[field]['recovery_floor_violation'] for v in labels.values()]
            self.assertEqual([sum(t[k] for t in f) for k in ('lost', 'gained')], [lost, gained])

    def test_decisions(self):
        for r in self.r['modes'].values():
            self.assertEqual(r['debt']['changed'], 262)
            for key, a, b in [('strong', 328, 331), ('convex', 272, 270),
                              ('additional', 56, 61), ('admission', 0, 0),
                              ('parent_cap', 440, 452), ('opportunity', 50, 50),
                              ('parent_cap_and_cadence', 452, 452), ('bellman', 452, 452)]:
                d = r['decisions'][key]
                self.assertEqual((d['primary'], d['aligned'], d['lost']+d['gained']), (a, b, abs(a-b)))
            self.assertEqual(r['clip']['e1v05']['decisions']['parent_cap']['gained'], 12)
            self.assertEqual(r['clip']['e2v06']['decisions']['strong']['gained'], 3)
            for key in ('maxmin', 'rolling_nash'):
                self.assertEqual(r['controls'][key]['proposed_path_changes'], 28)
                self.assertEqual(r['controls'][key]['executed_path_changes'], 0)

    def test_saved_clocks(self):
        g = self.r['playback']['groups']
        for key, n, count in zip(ACCOUNTS, (48, 24), (0, 6)):
            group = g['none'][key]
            self.assertEqual(group['resource_protected_half']['aligned'], n)
            self.assertEqual(group['nonzero_delta']['aligned'], count)
        self.assertEqual(g['late_recipient'][ACCOUNTS[0]]['nonzero_delta']['aligned'], 3)
        self.assertEqual(g['background'][ACCOUNTS[0]]['nonzero_delta']['aligned'], 0)

    def test_presentation(self):
        run(True)
        f = read(DEFAULT/'presentation/focus.json')
        self.assertEqual(sum(f['changes'].values()), 12)
        self.assertEqual([x[0] for x in f['peer_gain_micro_mse']], [-491472, 5931529])
