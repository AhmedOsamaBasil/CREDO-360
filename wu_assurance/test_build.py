"""Check the distinctions underlying the saved comparison."""
import json
from tempfile import TemporaryDirectory
import unittest

from .build import (F, MODE, OUT, Path, classify, crossing, fixed_accept, fixed_menu,
                    interval, publish, read, timeline)


class Rules(unittest.TestCase):
    def test_both_clocks_and_positive_debt(self):
        step = dict(ceiling=[10, 12])
        self.assertTrue(fixed_accept([10, 12], step))
        self.assertFalse(fixed_accept([10, 13], step))
        self.assertFalse(fixed_accept([0, 0], step))

    def test_distinct_final_paths_cannot_be_pooled(self):
        def clock(path):
            return dict(curves=dict(geometry=[dict(path=path, extra=1, credit=1)]))
        clip = dict(clip="x", eligible=True, modes={MODE: dict(primary=clock(1), aligned=clock(2))})
        with self.assertRaisesRegex(ValueError, "one common path"):
            fixed_menu([clip])

    def test_refutation_alone_insufficient(self):
        q = dict(path=[1], extra=1, response_pass=[True, False])
        row = dict(status="unresolved", necessary=[1, 1], evaluation=dict(point=q, geometry=None))
        self.assertEqual(classify(row), "unresolved")
        row.update(status="no_universal_promise", necessary=[None, 1])
        self.assertEqual(classify(row), "withhold")
        row["evaluation"]["geometry"] = dict(path=[2], extra=2)
        self.assertEqual(classify(row), "repair")

    def test_inconsistent_same_path(self):
        point = dict(path=[1], extra=1, response_pass=[False, True])
        with self.assertRaisesRegex(ValueError, "Conflicting"):
            classify(dict(evaluation=dict(point=point, geometry=point)))

    def test_threshold_and_later_clock(self):
        books = dict(primary=dict(loss=4, gains=[2, 0, 0, 0]),
                     aligned=dict(loss=5, gains=[2, 0, 1, 0]))
        self.assertEqual(crossing(books, "gains"), 2)
        books["aligned"]["loss"] = 7
        with self.assertRaisesRegex(ValueError, "Missing crossing"):
            crossing(books, "gains")

    def test_complete_nonduplicated_times(self):
        events = [dict(j=i, u=u, at=F("1.1"), type="ended") for i in range(4) for u in range(2)]
        self.assertEqual(timeline(events, "ended")[0, 1], 165)
        for bad in (events[:-1], events+[events[0]], events[:-1]+[events[0]]):
            with self.assertRaises(ValueError):
                timeline(bad, "ended")

    def test_sign_and_units(self):
        self.assertEqual(interval([F(-1), 0, 300]),
                         dict(n=3, positive=1, min_ms="-1/150", max_ms="2"))

    def test_tampering_and_no_overwrite(self):
        with TemporaryDirectory() as tmp:
            folder = Path(tmp)/"new"
            publish({"x": b"1"}, folder, False)
            with self.assertRaises(FileExistsError):
                publish({"x": b"2"}, folder, False)
            with self.assertRaisesRegex(ValueError, "Changed result"):
                publish({"x": b"2"}, folder, True)
            with self.assertRaisesRegex(ValueError, "Changed input"):
                read(folder/"x", "bad")


class SavedResults(unittest.TestCase):
    def test_budgets_and_offers(self):
        d = json.loads((OUT/"summary.json").read_bytes())["decisions"]
        self.assertEqual(d["matches"], 9*452)
        self.assertEqual(d["history12"], dict(no_offer=235, same=55, repair=43, withhold=119))
        self.assertEqual(d["difference"], 48*10224 + 7*741724)
        self.assertEqual(d["premium"], 2*1093748 + 41*741724)
        self.assertEqual(d["total_minimum"], 108591704)

    def test_nominal_vs_observed_endpoints(self):
        t = json.loads((OUT/"summary.json").read_bytes())["timing"]
        self.assertEqual((t["n"], t["later_parent"]), (98, 43))
        for key in ("receipt_after_pair", "receipt_after_request", "end_slack"):
            self.assertEqual(t["intervals"][key]["positive"], 784)
        self.assertEqual(F(t["margins_s"]["model_s"]), 40-F(5853700, 150000))
        self.assertAlmostEqual(float(F(t["margins_s"]["geometric_s"])), 1.4107)
        self.assertAlmostEqual(float(F(t["margins_s"]["trace_s"])), 12.0756)
