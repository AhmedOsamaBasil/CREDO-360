"""Deterministic descriptive reduction of the frozen audited records."""
import argparse
from fractions import Fraction
import gzip
import json
from statistics import median

from wu_feasibility.spec import canonical
from .release import OUTPUT
from .plan import PACKAGE, PLAN, check, read, digest, file_hash

TARGET = PACKAGE/'results'/'presentation_v1'
REPORT = '005a60ae52b351582c59e1bcbb884586ea35ffcecdcc81f66f079d35c3ca6dc4'


def describe(rows):
    def seconds(x):
        return Fraction(x)/150000
    actual = [seconds(r['hit_ticks']) for r in rows]
    geometric = [max(seconds(x['lower_hit_ticks']) for x in r['reference'].values()) for r in rows]
    check(all(x <= y <= 40 for x, y in zip(actual, geometric, strict=True)), 'Unexpected crossing')
    return dict(n=len(rows), strict=sum(r['strict'] for r in rows),
                earliest=str(min(actual)), latest=str(max(actual)), median=str(median(actual)),
                geometric_latest=str(max(geometric)), geometric_min_margin=str(40-max(geometric)),
                actual_min_margin=str(40-max(actual)),
                min_slack=str(min(seconds(x) for r in rows for p in r['slack_ticks'] for x in p)),
                later_geometric=sum(x < y for x, y in zip(actual, geometric)),
                sessions_reporting_drops=sum(r['drops'] > 0 for r in rows),
                reported_drops=sum(r['drops'] for r in rows),
                credit_mismatches=sum(c['conditional_credit'] != c['accounts']['ended']['credit']
                                      for r in rows for c in r['reference'].values()))


def presentation():
    report = read(OUTPUT/'audit/summary.json')
    rows = json.loads(gzip.decompress((OUTPUT/'audit/rows.json.gz').read_bytes()))
    cases = json.loads(gzip.decompress((PLAN/'cases.json.gz').read_bytes()))
    check(digest(report) == REPORT and digest(rows) == report['rows_sha256'] and
          file_hash(PLAN/'registration.json') == report['registration'] and
          digest(cases) == read(PLAN/'registration.json')['cases_sha256'], 'Input hash mismatch')
    groups, lines = {}, []
    for clip, cost in sorted({(r['clip'], r['minimum_bytes']) for r in rows}):
        group = [r for r in rows if r['clip'] == clip and r['minimum_bytes'] == cost]
        x = describe(group)
        name = f'{clip}:{cost}'
        check(x['n'] == report['by_workload'][name]['scheduled'], 'Workload count')
        groups[name] = x
        cols = [clip, f'{cost:,}', f"{x['strict']}/{x['n']}"]
        cols += [f'{float(Fraction(x[k])):.3f}' for k in ('latest','geometric_latest','min_slack')]
        lines.append(' & '.join(cols) + r' \\')
    data = dict(report_sha256=REPORT, overall=describe(rows), workloads=groups,
                payload=sum(c['resource']['payload_bytes'] for c in cases),
                excess=sum(c['resource']['extra_bytes'] for c in cases))
    return {'certified_rows.tex': ('\n'.join(lines)+'\n').encode(), 'details.json': canonical(data)}


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--verify', action='store_true')
    verify = parser.parse_args().verify
    artifacts = presentation()
    if not verify:
        TARGET.mkdir(parents=True, exist_ok=False)
    for name, data in artifacts.items():
        if verify:
            check((TARGET/name).read_bytes() == data, 'Changed presentation: '+name)
        else:
            with (TARGET/name).open('xb') as out:
                out.write(data)
    print(artifacts['certified_rows.tex'].decode())
    print(json.loads(artifacts['details.json'])['overall'])
