"""Build and verify the fixed schedule, without launching a player."""
import argparse
from collections import Counter
from hashlib import sha256
import gzip
import json
from pathlib import Path

from wu_feasibility.spec import ROOT, EXPORT, digest, file_hash, text_hash
from wu_pipeline_v2.audit import contained
from wu_playback.core import ideal, resource, player_entry, TICKS, DEADLINE
from wu_playback.spec import verify
from wu_underwriting.build import ALIGN, CLOCKS, check, event, labels, read, sources, materialize
from wu_underwriting.validate_grid import TARGET, SUMMARY, OUT as CHECKS

PACKAGE = Path(__file__).resolve().parent
PLAN = PACKAGE/'results'/'plan_v1'
MODE = 'conditional_half_second'
VERIFIED = '8d6b54d1dda1dc6ade79ddda79b1f6889f2041d008cde6e7473a1d405e7a217b'
EXPECTED = {('e1v01', 1784262): 2, ('e2v03', 923757): 48,
            ('e2v07', 1372394): 41, ('e2v07', 630670): 7}


def admissions():
    summary = read(TARGET/'summary.json')
    rows = json.loads(gzip.decompress((TARGET/'grid.json.gz').read_bytes()))
    check(digest(summary) == SUMMARY and digest(rows) == summary['rows_sha256'] and
          digest(read(CHECKS/'validation.json')) == VERIFIED, 'Grid binding changed')
    return select(rows)


def select(rows):
    result = {}
    for row in rows:
        if row['mode'] != MODE or row['status'] != 'admit':
            continue
        key = ':'.join(row[k] for k in ('clip', 'recipient', 'peer'))
        choice = row['evaluation']['geometry']
        check(row['pattern'] == '12' and key not in result and min(row['debts']) > 0
              and choice['extra'] == max(row['necessary']), 'Conditional selection changed')
        result[key] = row
    check(Counter((r['clip'], r['evaluation']['geometry']['extra'])
                  for r in result.values()) == EXPECTED, 'Incomplete certificate census')
    return [(key, result[key]) for key in sorted(result, key=lambda k: sha256(k.encode()).digest())]


def media_units(clip, path):
    units = []
    for j, pair in enumerate(path):
        files = []
        for r in pair:
            item = clip['media'][r]['parents'][j+2]
            check(item['duration_ticks'] == 10*TICKS and item['frames'] == 300, 'Wrong media clock')
            files.append({k: item[k] for k in ('relative_path', 'sha256', 'bytes', 'frames')}
                         | {'duration': 10})
        units.append(dict(parent=j, child=0, duration_ticks=10*TICKS, files=files,
                          baseline_bytes=[clip['media'][2]['parents'][j+2]['bytes']]*2))
    return units


def account(row, path, clock, lookup, lower, ends):
    q0, q1 = lookup[row['recipient']], lookup[row['peer']]
    debt = event(q0, (1, 2))
    check(debt == row['debts'][clock] > 0, 'Entry history mismatch')
    actual, floor, guaranteed = [], [0, 0], []
    for t, (a, b) in enumerate(path, 2):
        for u, (q, r) in enumerate(((q0, a), (q1, b))):
            delta = q[r][t] - q[2][t]
            floor[u] += int(delta < 0)
            check(delta >= lower[t][r] >= 0, 'Quality containment or floor failure')
            if not u:
                actual.append(delta*10*TICKS)
                guaranteed.append(lower[t][r]*10*TICKS)
    def credit(gains):
        return sum(g for g, e in zip(gains, ends, strict=True) if e[0] <= DEADLINE)
    saved = row['evaluation']['geometry']
    check(2*credit(guaranteed) >= debt and
          2*credit(actual)-debt == saved['observed_twice_credit_minus_debt'][clock],
          'Frozen ledger or certificate mismatch')
    return dict(loss=debt, gains=actual, geometric=guaranteed, floor_violations=floor)

def build():
    old = verify()
    manifest, data, evidence = sources()
    inputs = {}
    for clip, p, a in zip(manifest['clips'], *data, strict=True):
        name = clip['clip']
        if name in ('e1v01', 'e2v03', 'e2v07'):
            inputs[name] = clip, [p, a], [labels(root, name) for root in (EXPORT, ALIGN/'media')]
    cases, delivery = [], []
    for index, (key, row) in enumerate(admissions()):
        name = row['clip']
        clip, records, lookup = inputs[name]
        choice = row['evaluation']['geometry']
        path = choice['path']
        units = media_units(clip, path)
        budget = resource(units, records[0]['reserve_bytes'])
        check(len(units) == 4 and budget['extra_bytes'] == choice['extra'] and
              budget['cap_ok'] and budget['reserve_ok'], 'Invalid reservation')
        times = ideal(units, False)
        ends = []
        for arrivals in times['arrival_ticks']:
            prev = ends[-1] if ends else (0, 0)
            ends.append([max(t, e)+10*TICKS+TICKS//2 for t, e in zip(arrivals, prev)])
        ledgers = {c: account(row, path, i, lookup[i], records[i]['lower'], ends)
                   for i, c in enumerate(CLOCKS)}
        session = dict(index=index, case_id='history12:'+key, repetition=0, control='none')
        case = dict(key=key, clip=name, condition=row['condition'], policy='common_minimum',
                    path=path, resource=budget, ends=ends, units=units, ledgers=ledgers,
                    buffered=False, unit_seconds=10, session=session)
        cases.append(case)
        delivery.append(player_entry(case, session))
    check(len({(c['clip'], digest(c['path'])) for c in cases}) == 4, 'Workload count')
    runtime = dict(old['runtime'], node_sha256='1a0b831fd79bf8efc7ef214d6a54a8ccd93c474fb58ae240751126885ef7f67c')
    files = ['wu_certified/'+n for n in ('plan.py','measure.cjs','PROTOCOL.md','audit.py')]
    files += ['wu_underwriting/build.py','wu_underwriting/validate_grid.py','wu_alignment/analysis.py']
    reg = dict(schema='certified-execution-v1', original_registration=digest(old),
               bindings={n: text_hash(ROOT/n) for n in files}, runtime=runtime,
               grid=SUMMARY, scalar_validation=VERIFIED, evidence=evidence,
               sessions=len(delivery), delivery_sha256=digest(delivery), cases_sha256=digest(cases))
    return reg, cases, delivery


def verify_plan(freeze=False):
    reg, cases, delivery = build()
    materialize(PLAN, {'registration.json': reg, 'cases.json.gz': cases,
                       'delivery.json': delivery}, not freeze)
    return reg, cases, delivery


def preflight(private, activation):
    reg, _, delivery = verify_plan()
    check(activation == digest(reg), 'Exact activation required')
    check(file_hash(private/'manifest.json') == file_hash(EXPORT/'manifest.json'), 'Private manifest')
    files = {}
    for entry in delivery:
        for unit in entry['units']:
            for f in unit['files']:
                k = f['relative_path']
                check(files.setdefault(k, f) == f, 'File identity conflict')
    for k, f in files.items():
        source = contained(private, k)
        check(source.stat().st_size == f['bytes'] and file_hash(source) == f['sha256'], 'Private media')
    return dict(registration_sha256=activation, delivery_sha256=reg['delivery_sha256'],
                checked_files=len(files), sessions=len(delivery))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--freeze', action='store_true')
    parser.add_argument('--private', type=Path)
    parser.add_argument('--activate')
    args = parser.parse_args()
    if args.private or args.activate:
        check(args.private and args.activate and not args.freeze, 'Use separate verification')
        print(json.dumps(preflight(args.private, args.activate)))
    else:
        print(digest(verify_plan(args.freeze)[0]))
