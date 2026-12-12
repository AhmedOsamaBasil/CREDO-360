"""Offline underwriting curves on the exposed Wu census."""
import argparse
import gzip
import json
from pathlib import Path

import numpy as np

from admission_contract.core import clocks, path_stats
from metric_contract.core import path_arrays
from management_audit.build import load_sources
from wu_alignment.analysis import DEFAULT as ALIGN, bind, materialize, read
from wu_feasibility.spec import EXPORT, digest, text_hash, verify
from .core import DEADLINE, MODES, SLOT, bracket, curve, paths, paired_witness

PACKAGE = Path(__file__).resolve().parent
OUTPUT = PACKAGE/'results'/'capacity_v1'
CLOCKS = ('primary', 'aligned')
SCALE = 150000*10**6


def check(test, msg):
    if not test:
        raise ValueError(msg)


def sources():
    verify()
    base, manifest, _, bindings = load_sources()
    line, _ = bind(ALIGN/'media', manifest)
    evidence = read(ALIGN/'analysis/evidence.json')
    other = json.loads(gzip.decompress((ALIGN/'analysis/analytical.json.gz').read_bytes()))
    check(digest(evidence) == '66f60104710d2c40bfdf9b0171971e53cc263b08f586c567201a942df6053317'
          and digest(line) == evidence['lineage_sha256'] and digest(other) == evidence['analytical_sha256']
          and bindings == evidence['baseline_sources'], 'Input binding')
    for c, a, b in zip(manifest['clips'], base, other, strict=True):
        for k in ('clip', 'condition', 'eligible'):
            check(c[k] == a[k] == b[k], 'Registration changed')
        if c['eligible']:
            costs = [[m['parents'][t]['bytes'] for m in c['media']] for t in range(6)]
            check(costs == a['costs'] == b['costs'], 'Catalogue differs')
            check(a['durations_ticks'] == b['durations_ticks'] == [SLOT]*6, 'Timing differs')
            check(a['reserve_bytes'] == b['reserve_bytes'] ==
                  sum(2*r[2] for r in costs[2:]), 'Reserve changed')
    return manifest, [base, other], digest(evidence)


def rates(record):
    response = [[0]*6 for _ in range(6)]
    seen = set()
    for item in record['native_adversary_responses']:
        t, r = item['parent'], item['recipient_rung']
        q = item['negative_micro_mse']
        check(2 <= t <= 5 and 2 <= r <= 5 and (t, r) not in seen, 'Response index')
        check(len(item['mask_ids']) == 10 and all(0 <= m < 216 for m in item['mask_ids']),
              'Invalid response masks')
        response[t][r] = q[r]-q[2]
        check(response[t][r] == item['signed_credit_rate'] and
              record['convex_lower'][t][r] <= record['lower'][t][r] <= response[t][r],
              'Response rate mismatch')
        seen.add((t, r))
    check(len(seen) == 16, 'Incomplete response')
    return {'convex': record['convex_lower'], 'geometry': record['lower'], 'response': response}


def single(row):
    return all(b == 2 for a, b in row['path']) and sum(a != 2 for a, b in row['path']) <= 1


def checked_curves(record, mode, rows):
    eta = MODES[mode]
    costs = np.array(record['costs'], dtype=np.int64)
    data = path_arrays(costs, 4, record['reserve_bytes'])
    choices = data['choices']
    ends = clocks(costs, choices, [SLOT]*6, eta)
    check(choices.tolist() == [v['path'] for v in rows] and
          ends.tolist() == [v['ends'] for v in rows] and
          data['cost'].tolist() == [v['extra'] for v in rows], 'Independent paths differ')
    tables = rates(record)
    tables['single'] = tables['geometry']
    out = {}
    for key, table in tables.items():
        f = curve([r for r in rows if key != 'single' or single(r)], table)
        safe, gains = path_stats(np.array(table, dtype=np.int64), choices, ends, [SLOT]*6)
        if key == 'single':
            safe &= (choices[:, :, 1] == 2).all(axis=1) & ((choices[:, :, 0] != 2).sum(axis=1) <= 1)
        ids = np.flatnonzero(safe)
        # Independent vector ledger; sort in path order at equal spend and gain.
        order = ids[np.lexsort((ids, -gains[ids], data['cost'][ids]))]
        best = -1
        ref = []
        for i in order:
            if int(gains[i]) > best:
                best = int(gains[i])
                ref.append(dict(rows[int(i)], credit=best))
        check(f == ref, 'Independent staircase differs')
        out[key] = f
    # Audit all breakpoints, including zero and the maximum reserve.
    budgets = sorted({r['extra'] for rows_ in out.values() for r in rows_} | {record['reserve_bytes']})
    for b in budgets:
        totals = {k: max(r['credit'] for r in values if r['extra'] <= b) for k, values in out.items()}
        check(max(totals['convex'], totals['single']) <= totals['geometry'] <= totals['response'],
              'Capacity nesting')
    for pair in record['pairs']:
        original = next(v for v in pair['modes'] if v['execution_mode'] == mode)
        for key in ('convex', 'geometry'):
            cert = original[('geometric' if key == 'geometry' else key)+'_certificate']
            check(cert['lower_max_credit'] == out[key][-1]['credit'], 'Full reserve lower differs')
        check(out['response'][-1]['credit'] <= original['adaptive_upper'], 'Exceeds Bellman bound')
    return out


def labels(root, clip):
    rows = read(root/clip/'offline_evaluation_labels.json')['rows']
    return {r['source_id']: r['parent']['negative_micro_mse'] for r in rows}


def observed(row, q0, q1):
    """Post-decision evaluation only: caller must fix the path before this step."""
    gains, breaches = 0, [0, 0]
    for t, ((a, b), end) in enumerate(zip(row['path'], row['ends'], strict=True), 2):
        for u, (q, r) in enumerate(((q0, a), (q1, b))):
            diff = q[r][t] - q[2][t]
            breaches[u] += int(diff < 0)
            if u == 0 and end[0] <= DEADLINE:
                gains += SLOT*max(0, diff)
    return {'credit': gains, 'breaches': breaches}


def event(q, pattern):
    return sum(max(0, q[2][t]-q[r][t])*SLOT for t, r in enumerate(pattern))


def capacity(record, root, mode, rows):
    curves = checked_curves(record, mode, rows)
    g, w = curves['geometry'], curves['response']
    labels_by_id = labels(root, record['clip'])
    outcomes = []
    for p in record['pairs']:
        a, b = p['recipient'], p['donor']
        q0, q1 = labels_by_id[a], labels_by_id[b]
        debt = event(q0, (0, 0))
        decision = bracket(g, w, debt)
        check(debt == p['loss'] and decision['status'] == 'no_universal_promise', 'Original event differs')
        hindsight = observed(g[-1], q0, q1)
        check(not any(hindsight['breaches']) and hindsight['credit'] >= g[-1]['credit'],
              'Claim contradicted by recorded mask sequence')
        outcomes.append(dict(recipient=a, peer=b, debt=debt, decision=decision['status'],
                             maximum_witness_hindsight=hindsight))
    return dict(paths=len(rows), curves=curves, pairs=outcomes,
                maximum_debt={k: 2*f[-1]['credit'] for k, f in curves.items()},
                upper_minus_lower=2*(w[-1]['credit']-g[-1]['credit']),
                minimum_observed_debt=min(p['debt'] for p in outcomes))


def assemble():
    manifest, sets, binding = sources()
    data = []
    for c, a, b in zip(manifest['clips'], *sets, strict=True):
        entry = {k: c[k] for k in ['clip', 'eligible', 'condition', 'parent_exclusion_reasons']}
        data.append(entry)
        if not c['eligible']:
            continue
        entry['modes'] = {}
        for mode, eta in MODES.items():
            rows = paths(a['costs'], eta)
            item = {clock: capacity(rec, root, mode, rows)
                    for clock, rec, root in zip(CLOCKS, (a,b), (EXPORT, ALIGN/'media'))}
            for p, q in zip(item['primary']['pairs'], item['aligned']['pairs'], strict=True):
                check((p['recipient'], p['peer']) == (q['recipient'], q['peer']), 'Unpaired data')
                check(paired_witness(rows, [a['lower'], b['lower']], [p['debt'], q['debt']]) is None,
                      'Common primary admission conflict')
            entry['modes'][mode] = item
    eligible = [c for c in data if c['eligible']]
    totals = {}
    for mode in MODES:
        totals[mode] = {}
        for clock in CLOCKS:
            group = [c['modes'][mode][clock] for c in eligible]
            check(len(data) == 16 and len(group) == 10 and sum(len(x['pairs']) for x in group) == 452,
                  'Incomplete census')
            totals[mode][clock] = dict(
                positive_capacity_clips={k: sum(v['maximum_debt'][k] > 0 for v in group)
                                         for k in group[0]['curves']},
                geometry_above_single=sum(v['maximum_debt']['geometry'] > v['maximum_debt']['single']
                                          for v in group),
                geometry_above_convex=sum(v['maximum_debt']['geometry'] > v['maximum_debt']['convex']
                                          for v in group),
                maximum_debt_gap=max(x['upper_minus_lower'] for x in group),
                original_admissions=0, original_excluded=452)
    return dict(schema='fixed-service-underwriting-v1', baseline_evidence=binding,
                scope='offline capacity; no changed event, new media or execution',
                method={n: text_hash(PACKAGE/n) for n in ('PROTOCOL.md', 'core.py', 'build.py')},
                clips=data, totals=totals)


def run(output, verify_saved):
    evidence = assemble()
    materialize(output, {'capacity.json': evidence}, verify_saved)
    print('Evidence:', digest(evidence), 'Summary:', evidence['totals'])


if __name__ == '__main__':
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--verify', action='store_true')
    ap.add_argument('--output', type=Path, default=OUTPUT)
    args = ap.parse_args()
    run(args.output, args.verify)
