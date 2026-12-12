"""Complete, separate enumeration of completed-event histories on exposed labels."""
import argparse
from collections import Counter
from fractions import Fraction
from itertools import product
from statistics import median

import numpy as np

from admission_contract.core import forecast, path_stats
from wu_underwriting.build import (PACKAGE, OUTPUT, EXPORT, ALIGN, MODES, CLOCKS, read, labels,
                                  digest, check, materialize, sources, text_hash, observed, event, rates)
from .core import DEADLINE, SLOT, paths, provision
from .diagnosis import CAPACITY

TARGET = PACKAGE/'results'/'event_grid_v1'
PATTERNS = tuple(''.join(p) for p in product('012', repeat=2))
RULES = ('geometry', 'single', 'convex', 'point', 'reject_all')


def frozen_cost_menu(rows, a, b, maps):
    """Prepare service/quality vectors with zero access to recorded trajectory labels."""
    order = sorted(rows, key=lambda v: (v['extra'], v['path']))
    choices = np.array([v['path'] for v in order], dtype=np.int64)
    ends = np.array([v['ends'] for v in order], dtype=np.int64)
    single = (choices[:, :, 1] == 2).all(axis=1) & ((choices[:, :, 0] != 2).sum(axis=1) <= 1)
    def ledger(table):
        return path_stats(np.array(table, dtype=np.int64), choices, ends, [SLOT]*6)
    safe = {k: [ledger(rates(r)[k]) for r in (a, b)] for k in ('geometry', 'convex')}
    safe['single'] = [(ok & single, gain) for ok, gain in safe['geometry']]
    def menu(past):
        """Only reference history in these forecasts; candidate debt changes by pattern."""
        check(len(past) == 2 and all(np.shape(q) == (2, 2) for q in past), 'Entry history shape')
        result = dict(safe)
        point = []
        for x, q in zip(maps, past, strict=True):
            if min(min(v) for v in q) <= 0:
                break
            f = forecast(x, q)
            point.append(ledger(f-f[:, :, 2:3]))
        result['point'] = point if len(point) == 2 else None
        return result
    return order, menu


def select(order, candidates, debts):
    if not all(debts) or candidates is None:
        return None
    ok = np.ones(len(order), dtype=bool)
    for (safe, gains), debt in zip(candidates, debts, strict=True):
        ok &= safe & (2*gains >= debt)
    valid = np.flatnonzero(ok)
    return int(valid[0]) if valid.size else None


def decide(order, options, debts, original):
    applicable = all(d > 0 for d in debts)
    sufficient, necessary = [], []
    for clock, d in zip(CLOCKS, debts, strict=True):
        f = original[clock]['curves']
        for output, method in ((sufficient, 'geometry'), (necessary, 'response')):
            step = provision(f[method], d)
            output.append(None if step is None else step['extra'])
    chosen = {k: select(order, v, debts) for k, v in options.items()}
    chosen['reject_all'] = None
    decision = chosen['geometry']
    if not applicable:
        status = 'no_event' if max(debts) == 0 else 'mixed_applicability'
    elif decision is not None:
        status = 'admit'
        check(None not in necessary+sufficient and
              max(necessary) <= max(sufficient) <= order[decision]['extra'], 'Inverted costs')
    else:
        status = 'no_universal_promise' if None in necessary else 'unresolved'
    for k in ('convex', 'single'):
        if chosen[k] is not None:
            check(decision is not None and chosen[k] >= decision, 'Comparator nesting')
    return dict(debts=debts, necessary=necessary, sufficient=sufficient, status=status,
                forecast_valid=options['point'] is not None, choices=chosen)


def response_pass(row, table, debt):
    credit = 0
    for t, ((a,b), e) in enumerate(zip(row['path'], row['ends'], strict=True), 2):
        if min(table[t][a], table[t][b]) < 0:
            return False
        if e[0] <= DEADLINE:
            credit += table[t][a]*SLOT
    return 2*credit >= debt


def audit_decision(decision, order, q, response, reserve):
    scored = {}
    for k, idx in decision['choices'].items():
        if idx is None:
            scored[k] = None
            continue
        row = order[idx]
        passes = []
        margins = []
        challenges = []
        for d, (q0, q1), r in zip(decision['debts'], q, response, strict=True):
            ledger = observed(row, q0, q1)
            margins.append(2*ledger['credit']-d)
            passes.append(margins[-1] >= 0 and not any(ledger['breaches']))
            challenges.append(response_pass(row, r, d))
        check(row['extra'] <= reserve, 'Over-reserved')
        if k != 'point':
            check(all(passes+challenges), 'Broken sufficient offer')
        scored[k] = dict(path=row['path'], extra=row['extra'], unallocated=reserve-row['extra'],
                         observed_twice_credit_minus_debt=margins, observed_pass=passes,
                         response_pass=challenges)
    return scored


def clip_grid(clip, a, b, capacity, mode):
    name = clip['clip']
    rows = paths(a['costs'], MODES[mode])
    maps = []
    lookup = []
    for root in (EXPORT, ALIGN/'media'):
        with np.load(root/name/'sender_maps.npz', allow_pickle=False) as data:
            maps.append(data['mse'].reshape(6,60,72).astype(np.float64))
        lookup.append(labels(root, name))
    response = [rates(rec)['response'] for rec in (a,b)]
    order, menu = frozen_cost_menu(rows, a, b, maps)
    decisions = []
    for pair, pa, pb in zip(clip['pairs'], a['pairs'], b['pairs'], strict=True):
        u, v = pair['recipient'], pair['donor']
        check(all((p['recipient'], p['donor']) == (u,v) for p in (pa,pb)), 'Identity mismatch')
        entry = [[[-q[u][2][t], -q[v][2][t]] for t in (0,1)] for q in lookup]
        options = menu(entry)
        for pattern in PATTERNS:
            debts = [event(q[u], tuple(map(int, pattern))) for q in lookup]
            answer = decide(order, options, debts, capacity)
            if pattern == '00':
                check(debts == [pa['loss'], pb['loss']] and answer['status'] == 'no_universal_promise',
                      'Original event changed')
            if pattern == '22':
                check(debts == [0,0] and answer['status'] == 'no_event', 'Null control changed')
            decisions.append(dict(answer, clip=name, recipient=u, peer=v, condition=clip['condition'],
                                  pattern=pattern, mode=mode))
    # No rescoring feeds back into any of the above decisions.
    for item in decisions:
        q = [(x[item['recipient']], x[item['peer']]) for x in lookup]
        item['evaluation'] = audit_decision(item, order, q, response, a['reserve_bytes'])
        del item['choices']
    return decisions


def describe(items):
    clips = Counter(p['clip'] for p in items)
    by_clip = Counter(p['clip'] for p in items if p['status'] == 'admit')
    admitted = [p for p in items if p['status'] == 'admit']
    result = dict(rows=len(items), status=dict(Counter(p['status'] for p in items)),
                  separate_offers=[sum(p['sufficient'][i] is not None for p in items) for i in range(2)],
                  forecast_invalid=sum(not p['forecast_valid'] for p in items),
                  exact_minimum_cost=sum(max(p['necessary']) == p['evaluation']['geometry']['extra']
                                         for p in admitted),
                  distinct_admitted_pairs=len({(p['clip'],p['recipient'],p['peer']) for p in admitted}),
                  admitting_clips=len(by_clip),
                  per_clip={k: by_clip[k] for k in sorted(clips)},
                  equal_clip_admission=str(sum(Fraction(by_clip[k], clips[k]) for k in clips)/len(clips)),
                  leave_one_clip_out={k: str(Fraction(len(admitted)-by_clip[k], len(items)-clips[k]))
                                      for k in sorted(clips) if len(items) > clips[k]})
    result['rules'] = {}
    for rule in RULES:
        candidates = [p['evaluation'][rule] for p in items if p['evaluation'][rule] is not None]
        n = len(candidates)
        result['rules'][rule] = dict(offers=n, recorded_failures=sum(not all(x['observed_pass']) for x in candidates),
            response_refutations=sum(not all(x['response_pass']) for x in candidates),
            median_extra_bytes=str(median(x['extra'] for x in candidates)) if n else None,
            median_unallocated_bytes=str(median(x['unallocated'] for x in candidates)) if n else None,
            worst_observed_twice_credit_margin=min((min(x['observed_twice_credit_minus_debt'])
                                                    for x in candidates), default=None))
    return result


def assemble_grid():
    manifest, datasets, source = sources()
    cap = read(OUTPUT/'capacity.json')
    check(digest(cap) == CAPACITY, 'Wrong capacity version')
    rows = []
    modes = {}
    for mode in MODES:
        group = []
        for c, a, b, bound in zip(manifest['clips'], *datasets, cap['clips'], strict=True):
            check(c['clip'] == bound['clip'], 'Clip order')
            if c['eligible']:
                group.extend(clip_grid(c, a, b, bound['modes'][mode], mode))
        check(len(group) == len({(v['clip'],v['recipient'],v['peer'],v['pattern']) for v in group})
              == 452*9, 'Grid census')
        strata = {k: describe([r for r in group if r['pattern'] == k]) for k in PATTERNS}
        check(all(row['rows'] == 452 and len(row['per_clip']) == 10 for row in strata.values()), 'Stratum')
        modes[mode] = dict(patterns=strata, full_grid=describe(group))
        rows.extend(group)
    return rows, dict(scope='separate counterfactual past histories, not measured admissions',
        original_evidence=source, capacity_sha256=CAPACITY, rows_sha256=digest(rows),
        retained_exclusions=[c['clip'] for c in manifest['clips'] if not c['eligible']],
        method={n: text_hash(PACKAGE/n) for n in ('event_grid.py','EVENT_GRID.md')}, modes=modes)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--verify', action='store_true')
    rows, summary = assemble_grid()
    materialize(TARGET, {'grid.json.gz': rows, 'summary.json': summary}, parser.parse_args().verify)
    print('Saved-evidence digest:', digest(summary))
