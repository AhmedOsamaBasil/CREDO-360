"""No observed future labels or identity inputs. Rates are signed micro-MSE."""
from bisect import bisect_left
from itertools import product

from management_audit.core import CAP, DEADLINE, MODES, RUNGS, SETUP, SLOT, integer


def paths(costs, eta):
    """Complete resource-feasible paths in rung order, with both users' clocks."""
    if type(eta) is not int or eta not in MODES.values():
        raise ValueError('Require one of the registered execution modes')
    if len(costs) != 6 or any(len(row) != 6 for row in costs):
        raise ValueError('Expected full catalogue')
    for row in costs:
        for b in row:
            integer(b, 'file size', 1)
    if any(2*row[2] > CAP for row in costs[2:]):
        raise ValueError('Infeasible reference')
    reserve = sum(2*row[2] for row in costs[2:])
    def extend(t, used, release, path, ends):
        if t == 6:
            yield {'path': path, 'extra': used, 'ends': ends}
            return
        for a, b in product(RUNGS, repeat=2):
            x, y = costs[t][a], costs[t][b]
            total = x+y
            spent = used+max(0, total-2*costs[t][2])
            if total > CAP or spent > reserve:
                continue
            prev = ends[-1] if ends else (0, 0)
            finish = [max(e, release+SETUP+min(2*n, total))+SLOT+eta
                      for e, n in zip(prev, (x, y))]
            yield from extend(t+1, spent, release+max(SLOT, SETUP+total),
                              path+[[a, b]], ends+[finish])
    return list(extend(2, 0, 0, [], []))


def score(row, rates):
    """Return a raw guarantee (or response credit); None means a violated floor."""
    credit = 0
    for t, ((a, b), end) in enumerate(zip(row['path'], row['ends'], strict=True), 2):
        if rates[t][a] < 0 or rates[t][b] < 0:
            return None
        if end[0] <= DEADLINE:
            credit += rates[t][a]*SLOT
    return credit


def rate_check(rates):
    if len(rates) != 6 or any(len(row) != 6 for row in rates):
        raise ValueError('Rate shape')
    for row in rates[2:]:
        for r in RUNGS:
            integer(row[r], 'rate')
        if row[2] != 0:
            raise ValueError('Nonzero reference rate')


def curve(rows, rates):
    """Keep one cheapest witness per increasing step; zero is not an admission."""
    rate_check(rates)
    best = {}
    for row in rows:
        value = score(row, rates)
        if value is None:
            continue
        candidate = dict(row, credit=value)
        incumbent = best.get(row['extra'])
        if incumbent is None or (-value, row['path']) < (-incumbent['credit'], incumbent['path']):
            best[row['extra']] = candidate
    if 0 not in best:
        raise ValueError('Missing zero-excess fallback')
    frontier = []
    for cost in sorted(best):
        row = best[cost]
        if not frontier or row['credit'] > frontier[-1]['credit']:
            frontier.append(row)
    return frontier


def provision(frontier, debt):
    """Least extra-byte threshold within this curve, or no witness."""
    integer(debt, 'debt', 0)
    if not debt:
        return None
    i = bisect_left(frontier, (debt+1)//2, key=lambda x: x['credit'])
    return None if i == len(frontier) else frontier[i]


def bracket(lower, upper, debt):
    """Lower curve guarantees; the response curve gives necessary conditions."""
    left, right = provision(lower, debt), provision(upper, debt)
    if debt == 0:
        return {'status': 'no_event'}
    if left and (not right or left['extra'] < right['extra']):
        raise ValueError('Inverted underwriting interval')
    return {'status': 'admit' if left else 'unresolved' if right else 'no_universal_promise',
            'necessary_bytes': right['extra'] if right else None,
            'sufficient_bytes': left['extra'] if left else None,
            'witness': left['path'] if left else None}


def paired_witness(rows, clocks, debts):
    """One common path, checked separately under both quality conventions."""
    if len(clocks) != 2 or len(debts) != 2:
        raise ValueError('Two reference conventions required')
    for rates in clocks:
        rate_check(rates)
    for debt in debts:
        integer(debt, 'debt', 0)
    if not all(debts):
        return None
    for row in sorted(rows, key=lambda x: (x['extra'], x['path'])):
        gains = [score(row, rates) for rates in clocks]
        if all(v is not None and 2*v >= d for v, d in zip(gains, debts)):
            return dict(row, credits=gains)
    return None
