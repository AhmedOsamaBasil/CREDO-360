"""Post hoc diagnostics on saved schedules. No new event, encode or player."""
import argparse
from fractions import Fraction
import gzip
import json

from wu_feasibility.spec import ROOT, digest
from .build import (ALIGN, OUTPUT, PACKAGE, CLOCKS, MODES, check,
                    read, sources, materialize)
from .core import curve, paths

CAPACITY = 'd2ee6c30771167115c57d0a91b3f3ec1632c46eca3185c87d4498387590caa75'
REPORT = PACKAGE/'results'/'diagnosis_v1'


def common(primary, aligned):
    """Check (not assume) identical capacity schedules across label conventions."""
    points = []
    for a, b in zip(primary, aligned, strict=True):
        check(all(a[k] == b[k] for k in ('extra', 'path', 'ends')), 'No single common schedule')
        points.append({**{k: a[k] for k in ('extra', 'path', 'ends')},
                       'debt_limits': [2*a['credit'], 2*b['credit']]})
    return points


def worst_gap(group):
    g, u = [group['curves'][k] for k in ('geometry', 'response')]
    budgets = {p['extra'] for p in g+u}
    return max(2*(max(v['credit'] for v in u if v['extra'] <= b)
                  -max(v['credit'] for v in g if v['extra'] <= b)) for b in budgets)


def match(point, clip, candidates, logged, rescored):
    """Only original, unperturbed, unbuffered whole-file executions count."""
    matches = []
    for c in candidates:
        if (c['clip'] != clip or c['path'] != point['path'] or c['unit_seconds'] != 10
                or c['buffered']):
            continue
        check(c['resource']['extra_bytes'] == point['extra'] and
              c['resource']['reserve_ok'] and c['resource']['cap_ok'], 'Resource account mismatch')
        for r in logged:
            if r['case_id'] != c['case_id'] or r['control'] != 'none':
                continue
            alt = rescored[r['index']]
            check(r['valid'] and r['index'] == alt['index'] and alt['case_id'] == c['case_id']
                  and alt['control'] == 'none', 'Session mismatch')
            times = [Fraction(limit)-Fraction(t)
                     for pair, ends in zip(r['ended_ticks'], point['ends'], strict=True)
                     for t, limit in zip(pair, ends, strict=True)]
            check(len(times) == 8, 'Incomplete paired timing record')
            scores = alt['original_parent_account']
            matches.append(dict(index=r['index'], case=c['case_id'], repetition=r['repetition'],
                                times_inside=sum(t >= 0 for t in times),
                                minimum_slack_seconds=str(min(times)/150000),
                                nonnegative_credit_margin=[2*x['credit'] >= lim for x, lim in
                                                           zip(scores, point['debt_limits'], strict=True)],
                                floor_breaches=[x['floor_violations'] for x in scores],
                                original_success=[x['resource_protected_half'] for x in scores]))
    return matches


def audit():
    _, datasets, binding = sources()
    capacity = read(OUTPUT/'capacity.json')
    check(digest(capacity) == CAPACITY, 'Capacity artifact changed')
    base = ROOT/'wu_playback/results'
    plan = json.loads(gzip.decompress((base/'plan_v1/cases.json.gz').read_bytes()))
    logs = json.loads(gzip.decompress((base/'measured_v1/audit.json.gz').read_bytes()))
    aligned = read(ALIGN/'analysis/evidence.json')
    saved = json.loads(gzip.decompress((ALIGN/'analysis/playback.json.gz').read_bytes()))
    check(digest(aligned) == binding and digest(plan) == aligned['playback']['plan_sha256']
          and digest(logs) == aligned['playback']['audit_sha256']
          and digest(saved) == aligned['playback_sha256'], 'Clock binding differs')
    rescored = {r['index']: r for r in saved}
    check(len(rescored) == len(logs['rows']) == 366, 'Session census')
    schedules = []
    comparisons = []
    for clip, a, b in zip(capacity['clips'], *datasets, strict=True):
        if not clip['eligible']:
            continue
        for mode, eta in MODES.items():
            group = clip['modes'][mode]
            rows = paths(a['costs'], eta)
            fixed = [r for r in rows if all(x[1] == 2 for x in r['path'])]
            for k, record in zip(CLOCKS, (a, b)):
                f = curve(fixed, record['lower'])
                ref = group[k]['curves']['geometry']
                comparisons.append(dict(clip=clip['clip'], clock=k, mode=mode,
                    joint_paths=len(rows), fixed_peer_paths=len(fixed),
                    same_entire_curve=f == ref, max_gap=worst_gap(group[k]),
                    joint_witness_hindsight_half=sum(2*p['maximum_witness_hindsight']['credit'] >= p['debt']
                                                     for p in group[k]['pairs']),
                    max_capacity_with_fixed_peer=2*f[-1]['credit']))
            points = common(*(group[k]['curves']['geometry'] for k in CLOCKS))
            for point in points:
                if min(point['debt_limits']) <= 0:
                    continue
                if mode == 'conditional_half_second':
                    point['recorded_matches'] = match(point, clip['clip'], plan['cases'], logs['rows'], rescored)
                schedules.append(dict(clip=clip['clip'], mode=mode, **point))
    main = [s for s in schedules if s['mode'] == 'conditional_half_second']
    matches = [r for s in main for r in s['recorded_matches']]
    check(len({r['index'] for r in matches}) == len(matches), 'Duplicate session')
    totals = dict(positive_steps=len(main), matched_steps=sum(bool(s['recorded_matches']) for s in main),
                  executions=len(matches), within_envelope=sum(r['times_inside'] for r in matches),
                  endpoints=8*len(matches), minimum_slack_seconds=str(min(
                      (Fraction(r['minimum_slack_seconds']) for r in matches), default=None)),
                  both_clock_credit_and_floor_checks=sum(all(r['nonnegative_credit_margin'])
                      and not any(any(u) for u in r['floor_breaches']) for r in matches),
                  identical_fixed_peer_curves=sum(r['same_entire_curve'] for r in comparisons),
                  total_curves=len(comparisons), max_gap=max(r['max_gap'] for r in comparisons))
    return dict(scope='post hoc fixed-peer and unbuffered playback match; not admission outcomes',
                capacity_sha256=CAPACITY, comparisons=comparisons, schedules=schedules, totals=totals)


if __name__ == '__main__':
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--verify', action='store_true')
    evidence = audit()
    materialize(REPORT, {'diagnosis.json': evidence}, ap.parse_args().verify)
    print(digest(evidence), evidence['totals'])
