import unittest

import numpy as np

from .core import SLOT
from .event_grid import event, PATTERNS, select, response_pass, frozen_cost_menu
from .test_core import option, rates


class EventTests(unittest.TestCase):
    def test_exhaustive_debt_not_rung_order(self):
        q = [[-5,-7],[-9,-1],[-4,-3]]
        ds = [event(q, tuple(map(int, k)))//SLOT for k in PATTERNS]
        self.assertEqual(ds, [5,1,1,9,5,5,4,0,0])

    def test_no_marginal_substitution(self):
        paths = [option(), option(3), option(5)]
        results = [(np.ones(3, bool), np.array(x)) for x in ([10,0,9], [0,9,9])]
        self.assertEqual(select(paths, results, [18,18]), 2)
        self.assertIsNone(select(paths, results, [20,18]))
        self.assertIsNone(select(paths, results, [0,2]))
        self.assertIsNone(select(paths, None, [2,2]))

    def test_late_or_negative_peer_response(self):
        table = rates()
        table[2][3] = 10
        r = option(2, 3, 4)
        self.assertTrue(response_pass(r, table, 20*SLOT))
        table[2][4] = -1
        self.assertFalse(response_pass(r, table, 20*SLOT))
        table[2][4] = 0
        r['ends'][0][0] += 1
        self.assertFalse(response_pass(r, table, 20*SLOT))

    def test_no_future_history_argument(self):
        record = {'lower': rates(), 'convex_lower': rates(),
                  'native_adversary_responses': [dict(parent=t, recipient_rung=r,
                   negative_micro_mse=[0]*6, signed_credit_rate=0, mask_ids=[0]*10)
                   for t in range(2,6) for r in range(2,6)]}
        _, decision = frozen_cost_menu([option()], record, record, [np.ones((6,60,72))]*2)
        with self.assertRaises(ValueError):
            decision([np.ones((6,2))]*2)
        self.assertIsNone(decision([[[0,1],[2,2]]]*2)['point'])
        self.assertIsNotNone(decision([[[1,1],[2,2]]]*2)['point'])
