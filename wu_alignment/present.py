"""Source-bound transitions and a fixed-path discrepancy audit."""
import argparse
from collections import Counter
from fractions import Fraction
import gzip
import json

from .analysis import DEFAULT, ROOT, EXPORT, ACCOUNTS, read, digest, require, materialize


def format_table(evidence):
    modes = list(evidence['modes'].values())
    decisions = modes[0]['decisions']
    require(len(modes) == 2 and modes[1]['decisions'] == decisions, 'Show both timing modes separately')
    main = evidence['playback']['groups']['none']
    rows = []
    def add(title, x, n):
        require(x['n'] == n and x['primary']-x['lost']+x['gained'] == x['aligned'],
                'Transition identity differs')
        rows.append(title+' & '+' & '.join(str(x[k]) for k in ('primary', 'aligned', 'lost', 'gained'))+r' \\')
    for key, label in [('convex', 'Convex rejection'), ('strong', 'Geometric rejection'),
                       ('additional', 'Geometry only'), ('admission', 'Certified admission'),
                       ('opportunity', 'Known-trace success'), ('unconstrained', 'Unfiltered exclusion'),
                       ('parent_cap', 'Cap-only exclusion'), ('parent_cap_and_cadence', 'Deadline exclusion'),
                       ('bellman', 'Bellman exclusion')]:
        add(label, decisions[key], 452)
    rows.append(r'\midrule')
    for account, name in zip(ACCOUNTS, ('Parent', 'Child')):
        add(name+' floor breach', main[account]['any_floor_violation'], 360)
        add(name+' protected success', main[account]['resource_protected_half'], 360)
    return ('\n'.join(rows)+'\n').encode()


def focus(evidence, sessions, pairs, media):
    require(digest(sessions) == evidence['playback_sha256'] and
            digest(pairs) == evidence['pairs_sha256'], 'Result hashes differ')
    plan = json.loads(gzip.decompress((ROOT/'wu_playback/results/plan_v1/cases.json.gz').read_bytes()))
    require(digest(plan) == evidence['playback']['plan_sha256'], 'Plan changed')
    cases = {c['case_id']: c for c in plan['cases']}
    key, finer = ACCOUNTS
    primary = read(ROOT/'management_audit/results/exposed_v1/evidence.json')['pairs']
    changes = [s for s in sessions if s['control'] == 'none' and
               s[key][0]['resource_protected_half'] != s[key][1]['resource_protected_half']]
    # Descriptive check selected *after* observing all transitions.
    example = cases[changes[0]['case_id']]
    clip = example['clip']
    require(all(cases[s['case_id']]['key'] == example['key'] and
                cases[s['case_id']]['path'] == example['path'] and
                cases[s['case_id']]['unit_seconds'] == 2 and
                s[key][0]['half'] and s[key][1]['half'] and
                s[key][0]['floor_violations'] == [0, 1] and
                s[key][1]['floor_violations'] == [0, 0] and
                s[finer][1]['floor_violations'] == [2, 3] for s in changes),
            'Not a single fixed-path mechanism')
    margins = []
    caps = []
    for root, data in [(EXPORT, primary), (media, pairs)]:
        labels = read(root/clip/'offline_evaluation_labels.json')['rows']
        q = next(r['parent']['negative_micro_mse'] for r in labels if r['source_id'] == example['donor'])
        margins.append([q[b][t]-q[2][t] for t, (_, b) in enumerate(example['path'], 2)])
        group = [p for p in data if p['clip'] == clip and p['mode'] == 'conditional_half_second']
        bound, = {p['bounds']['parent_cap'] for p in group}
        caps.append(dict(upper=bound, debts_at_most_twice_upper=sum(p['debt'] <= 2*bound for p in group),
                         smallest_debt=min(p['debt'] for p in group)))
    third = {c['case_id']: str(Fraction(c['ideal']['end_ticks'][30//c['unit_seconds']-1][0], 150000))
             for c in cases.values() if c['key'] == example['key'] and c['path'] == example['path']}
    return dict(scope='post hoc explanation of all main parent protected-success transitions',
                case=example['key'], changes=dict(Counter(s['case_id'] for s in changes)),
                peer_gain_micro_mse=margins, cap_only_clip=caps,
                third_parent_ideal_recipient_seconds=third, path=example['path'])


def run(check):
    analysis = DEFAULT/'analysis'
    evidence = read(analysis/'evidence.json')
    sessions, pairs = [json.loads(gzip.decompress((analysis/(k+'.json.gz')).read_bytes()))
                       for k in ('playback', 'pairs')]
    detail = focus(evidence, sessions, pairs, DEFAULT/'media')
    directory = DEFAULT/'presentation'
    materialize(directory, {'focus.json': detail | {'source_sha256': digest(evidence)}}, check)
    table = directory/'alignment_rows.tex'
    expected = format_table(evidence)
    if check:
        require(table.read_bytes() == expected, 'Table differs')
    else:
        with table.open('xb') as f:
            f.write(expected)
    print('Verified' if check else 'Created', table.name, digest(evidence))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--verify', action='store_true')
    run(parser.parse_args().verify)
