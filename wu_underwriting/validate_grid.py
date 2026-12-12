"""Second calculation of dual-clock capacity decisions and conditional costs."""
import argparse
from collections import Counter
import gzip
import json

import numpy as np
from wu_feasibility.core import scalar_paths
from wu_underwriting.build import (MODES, EXPORT, ALIGN, PACKAGE, read, check, digest, labels,
                                   sources, materialize)
from .event_grid import TARGET

SUMMARY = '2bab9cead3406235cf1a1d60ccda71d12d4fec72c4acc82e500176b23c7a858b'
OUT = PACKAGE/'results'/'grid_checks_v1'


def independent_frontiers(records, eta):
    base = records[0]
    rows = scalar_paths(np.asarray(base['costs']), [1500000]*6, base['reserve_bytes'], eta)
    candidates = {k: [] for k in ('geometry','response','convex','single')}
    for key, column in [('geometry','lower'), ('convex','convex_lower'), ('response', None)]:
        tables = []
        for r in records:
            if column is None:
                table = {(x['parent'], x['recipient_rung']): x['signed_credit_rate']
                         for x in r['native_adversary_responses']}
            else:
                table = {(t, a): r[column][t][a] for t in range(2,6) for a in range(2,6)}
            tables.append(table)
        for path, extra, ends in rows:
            if any(t[i, a] < 0 or t[i, b] < 0 for i,(a,b) in enumerate(path, 2) for t in tables):
                continue
            credits = [sum(t[j+2, a] for j,(a,b) in enumerate(path) if ends[j][0] <= 6000000)
                       for t in tables]
            candidate = (extra, path, credits, ends)
            candidates[key].append(candidate)
            if key == 'geometry' and all(b == 2 for a,b in path) and sum(a != 2 for a,b in path) <= 1:
                candidates['single'].append(candidate)
    return {k: sorted(v) for k, v in candidates.items()}


def validate():
    s = read(TARGET/'summary.json')
    grid = json.loads(gzip.decompress((TARGET/'grid.json.gz').read_bytes()))
    check(digest(s) == SUMMARY and digest(grid) == s['rows_sha256'], 'Saved grid changed')
    manifest, sets, _ = sources()
    indexed = {(p['clip'],p['mode'],p['recipient'],p['peer'],p['pattern']):p for p in grid}
    counts = Counter()
    minima = {}
    mechanisms = []
    for clip, x, y in zip(manifest['clips'], *sets, strict=True):
        if not clip['eligible']:
            continue
        name = clip['clip']
        q = [labels(root, name) for root in (EXPORT, ALIGN/'media')]
        for mode, eta in MODES.items():
            frontier = independent_frontiers((x,y), eta)
            for pair in clip['pairs']:
                u,v = pair['recipient'], pair['donor']
                for a in range(3):
                    for b in range(3):
                        p = indexed.pop((name,mode,u,v,f'{a}{b}'))
                        d = [max(0, r[u][2][0]-r[u][a][0])+max(0, r[u][2][1]-r[u][b][1]) for r in q]
                        check([n*1500000 for n in d] == p['debts'], 'Debt mismatch')
                        counts['cases'] += 1
                        if not all(d):
                            check(p['status'] == 'no_event' and max(d) == 0 and
                                  not any(p['evaluation'].values()), 'Unexpected non-event')
                            counts['no_event'] += 1
                            continue
                        minima.setdefault(mode, [])
                        best = {}
                        for rule, offers in frontier.items():
                            selected = next((i for i in offers if all(2*g >= n for g,n in zip(i[2], d))), None)
                            best[rule] = selected
                            if rule == 'response':
                                continue
                            logged = p['evaluation'][rule]
                            check((logged is None) == (selected is None), 'Offer mismatch')
                            counts['selection_checks'] += 1
                            if selected:
                                extra,path,credits,ends = selected
                                check(extra == logged['extra'] and [list(i) for i in path] == logged['path'],
                                      'Witness mismatch')
                                margins = []
                                for j,r in enumerate(q):
                                    actual = 0
                                    for t,(i,h) in enumerate(path,2):
                                        check(r[u][i][t] >= r[u][2][t] and r[v][h][t] >= r[v][2][t],
                                              'Recorded floor violation')
                                        if ends[t-2][0] <= 6000000:
                                            actual += r[u][i][t]-r[u][2][t]
                                    check(actual >= credits[j] and 2*actual >= d[j], 'Credit mismatch')
                                    margins.append((2*actual-d[j])*1500000)
                                check(margins == logged['observed_twice_credit_minus_debt'], 'Margin mismatch')
                                counts['selected_ledger_checks'] += 2
                        if best['geometry'] is not None:
                            check(best['response'] is not None and best['response'][0] == best['geometry'][0]
                                  == max(p['necessary']), 'Joint minimum not bracketed')
                            check(p['status'] == 'admit', 'Admission status mismatch')
                            minima[mode].append(best['geometry'][0])
                        else:
                            check(best['response'] is None and None in p['necessary']
                                  and p['status'] == 'no_universal_promise', 'Upper exclusion mismatch')
                            counts['upper_excluded'] += 1
        def interval(t):
            vals = [max(0,r[2][t]-r[1][t])*10 for r in q[0].values()]
            return [min(vals),max(vals)]
        mechanisms.append(dict(clip=name, primary_debt_micro_mse_seconds_12=interval(0),
                               primary_debt_micro_mse_seconds_21=interval(1)))
    check(not indexed and counts['cases'] == 8136, 'Unverified rows')
    return dict(scope='scalar check; no new observations', summary_sha256=SUMMARY, counts=dict(counts),
                first_second_pattern_ranges=mechanisms,
                minimum_excess_bytes={k: dict(Counter(map(str,v))) for k,v in minima.items()})


def table(summary):
    lines = []
    main = summary['modes']['conditional_half_second']['patterns']
    ideal = summary['modes']['ideal']['patterns']
    for k, v in main.items():
        rules = v['rules']
        row = [k, v['status'].get('no_event', 0), v['status'].get('no_universal_promise', 0),
               rules['convex']['offers'], rules['single']['offers'], rules['geometry']['offers'],
               ideal[k]['rules']['geometry']['offers'], rules['point']['offers'],
               rules['point']['recorded_failures'], rules['point']['response_refutations']]
        lines.append(' & '.join(map(str, row))+r' \\')
    return ('\n'.join(lines)+'\n').encode()


if __name__ == '__main__':
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--verify', action='store_true')
    flag = ap.parse_args().verify
    checks = validate()
    materialize(OUT, {'validation.json': checks}, flag)
    rows = table(read(TARGET/'summary.json'))
    artifact = OUT/'event_grid_rows.tex'
    if flag:
        check(artifact.read_bytes() == rows, 'History table differs')
    else:
        with artifact.open('xb') as f:
            f.write(rows)
    print(digest(checks), checks['counts'], checks['minimum_excess_bytes'])
