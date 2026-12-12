"""Evidence and constructed timing checks, never a browser activation."""
from fractions import Fraction
import unittest
from wu_playback.test_audit import example
from wu_playback.core import TICKS, DEADLINE
from .audit import crossing, evaluate, summarize
from .plan import admissions, select, CLOCKS, build, digest


def fixture():
    raw, case, session = example()
    raw['browserVersion'] = 'fixture'
    case['session'] = session
    case['ends'] = [[(12+11*j)*TICKS]*2 for j in range(4)]
    case['ledgers'] = {name: dict(loss=10, gains=[3, 3, 3, 0],
                                 geometric=[2, 2, 2, 0], floor_violations=[0, 0])
                       for name in CLOCKS}
    return raw, case


class Validation(unittest.TestCase):
    def test_complete(self):
        reg, cases, entries = build()
        self.assertEqual(len(cases), 98)
        self.assertEqual(len({e['key'] for e in entries}), 98)
        self.assertEqual(len({digest(e['units']) for e in entries}), 4)
        self.assertEqual(reg['delivery_sha256'], digest(entries))
        self.assertTrue(all(e['buffered'] is False and e['unit_seconds'] == 10 for e in entries))
        self.assertTrue(all('ledgers' not in e and 'loss' not in e for e in entries))

    def test_no_replacement(self):
        rows = [r for _, r in admissions()]
        self.assertEqual(select(rows), select(reversed(rows)))
        for altered in (rows[1:], rows + rows[:1], [dict(rows[0], pattern='00')] + rows[1:]):
            with self.assertRaises(ValueError):
                select(altered)

    def test_exact_deadline(self):
        for t in (DEADLINE, DEADLINE+Fraction(1,100000)):
            self.assertEqual(crossing([0, 5, 0, 0], 10, [[1,2], [t,2], [t,2], [t,2]]), t)

    def test_timing(self):
        raw, case = fixture()
        result = evaluate(raw, case)
        self.assertTrue(result['strict'])
        self.assertEqual(Fraction(result['hit_ticks']), Fraction(21180*150))
        self.assertEqual(Fraction(result['deadline_margin_ticks']), DEADLINE-21180*150)
        case['ends'][-1][1] -= 3*TICKS
        changed = evaluate(raw, case)
        self.assertTrue(changed['protected'])
        self.assertFalse(changed['strict'])
        self.assertEqual(changed['missed_ends'], 1)

    def test_two_references(self):
        raw, case = fixture()
        case['ledgers']['aligned'].update(gains=[0, 0, 0, 10], geometric=[0, 0, 0, 8])
        result = evaluate(raw, case)
        self.assertFalse(result['protected'])
        self.assertFalse(result['geometric'])
        self.assertFalse(result['strict'])

    def test_measured_lower(self):
        raw, case = fixture()
        case['ledgers']['aligned']['geometric'] = [1, 1, 1, 2]
        result = evaluate(raw, case)
        self.assertTrue(result['protected'])
        self.assertFalse(result['geometric'])
        self.assertFalse(result['strict'])

    def test_missing_tail(self):
        raw, case = fixture()
        for f in raw['browser']['frames'][0]:
            f['mediaTime'] = 1
        result = evaluate(raw, case)
        self.assertTrue(result['protected'])
        self.assertFalse(result['callback_tail'])

    def test_wrong_receipt(self):
        raw, case = fixture()
        raw['browser']['receipts'][0]['sha256'] = 'changed'
        with self.assertRaises(ValueError):
            evaluate(raw, case)

    def test_resource_change(self):
        raw, case = fixture()
        case['resource']['extra_bytes'] += 1
        with self.assertRaises(ValueError):
            evaluate(raw, case)

    def test_failures_retained(self):
        r = evaluate(*fixture())
        summary = summarize([r, dict(valid=False)])
        self.assertEqual((summary['scheduled'], summary['valid'], summary['strict']), (2, 1, 1))
        self.assertNotIn('hit_ticks_range', summarize([dict(valid=False)]))
