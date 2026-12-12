"""Independent event-based reduction and verified technical export."""
import argparse
from fractions import Fraction
import gzip
import json
from pathlib import Path
import re
import shutil

from wu_feasibility.spec import canonical, digest, file_hash, text_hash
from .audit import analyze
from .plan import PACKAGE, PLAN, check, read, materialize

OUTPUT = PACKAGE/'results'/'measured_v1'


def validate_one(raw, case, row):
    """Use browser events, not segment records or the primary accounting helpers."""
    events = raw['browser']['events']
    def timeline(kind):
        selected = [e for e in events if e['type'] == kind]
        mapping = {(e['j'], e['u']): Fraction(str(e['at'])) for e in selected}
        check(len(selected) == len(mapping) == 8, 'Event identity mismatch')
        return mapping
    requests, ended, reported = map(timeline, ('request', 'ended', 'report_ready'))
    release = [min(requests[j, u] for u in (0, 1)) for j in range(4)]
    gaps = [y-x for x, y in zip(release, release[1:])]
    check(gaps == list(map(Fraction, row['request_gaps_ms'])), 'Request gaps')
    origin = min(requests.values())
    late = 0
    spend = 0
    done = [Fraction(0), Fraction(0)]
    start = 0
    receipt = {(f['j'], f['u']): f['bytes'] for f in raw['browser']['receipts']}
    for j, unit in enumerate(case['units']):
        pair = receipt[j, 0] + receipt[j, 1]
        check(pair <= 1500000, 'Actual payload cap')
        spend += max(0, pair - sum(unit['baseline_bytes']))
        for u in (0, 1):
            arrival = start + Fraction(13, 100) + Fraction(min(2*receipt[j, u], pair), 150000)
            done[u] = max(done[u], arrival) + Fraction(21, 2)
            actual = (ended[j, u]-origin)/1000
            slack = done[u]-actual
            check(actual*150000 == Fraction(row['ends'][j][u]) and
                  slack*150000 == Fraction(row['slack_ticks'][j][u]), 'Completion drift')
            late += int(slack < 0)
        start += max(10, Fraction(13, 100)+Fraction(pair, 150000))
    check(spend == row['minimum_bytes'] <= case['resource']['reserve_bytes'], 'Actual reserve')
    check(row['missed_ends'] == late and row['cadence'] == (min(gaps) >= 10000), 'Clock drift')
    hits, bounds = [], []
    for clock, label in case['ledgers'].items():
        record = row['reference'][clock]
        check(not any(label['floor_violations']), 'Floor')
        for gains, field, values in [('gains', 'hit_ticks', hits), ('geometric', 'lower_hit_ticks', bounds)]:
            j = next(i for i in range(4) if 2*sum(label[gains][:i+1]) >= label['loss'])
            t = ended[j, 0]-origin
            values.append(t)
            check(t*150 == Fraction(record[field]), 'Crossing drift')
        for events_by_pair, name in [(ended, 'ended'), (reported, 'report_ready')]:
            credit = sum(g for j, g in enumerate(label['gains'])
                         if events_by_pair[j, 0] <= origin+40000)
            check(credit == record['accounts'][name]['credit'], 'Credit drift')
    check(max(hits)*150 == Fraction(row['hit_ticks']) and
          (40000-max(hits))*150 == Fraction(row['deadline_margin_ticks']), 'Margin')
    check(row['protected'] == (max(hits) <= 40000) and row['geometric'] == (max(bounds) <= 40000)
          and row['strict'] == (max(hits+bounds) <= 40000 and min(gaps) >= 10000 and late == 0),
          'Joint endpoint')


def technical(path):
    data = path.read_bytes()
    if path.suffix == '.gz':
        data = gzip.decompress(data)
    if re.search(rb'(?i)(github_pat_|ghp_[A-Za-z0-9]|[a-z]:[/\\]+Users[/\\]|/home/|password\s*[:=]|bearer\s+|@[^ ]+\.(com|org|uk))', data):
        raise ValueError('Unexpected private content: review before export')
    json.loads(data)

def publish(raw, output, verify):
    expected = ['metadata.json', 'completion.json'] + ['session_%03d.json.gz' % i for i in range(98)]
    for name in expected:
        technical(raw/name)
    evidence = analyze(raw)
    cases = json.loads(gzip.decompress((PLAN/'cases.json.gz').read_bytes()))
    for case, row in zip(cases, evidence['rows.json.gz'], strict=True):
        if row['valid']:
            data = json.loads(gzip.decompress((raw/('session_%03d.json.gz' % row['index'])).read_bytes()))
            validate_one(data, case, row)
    if not verify:
        output.mkdir(parents=True, exist_ok=False)
        (output/'raw').mkdir()
        for name in expected:
            shutil.copyfile(raw/name, output/'raw'/name)
    check(sorted(p.name for p in (output/'raw').iterdir()) == sorted(expected), 'Export file set')
    materialize(output/'audit', evidence, verify)
    for name in evidence:
        technical(output/'audit'/name)
    report = evidence['summary.json']
    manifest = dict(raw={k:file_hash(raw/k) for k in expected},
                    summary_sha256=digest(report), registration=report['registration'],
                    replay_code=text_hash(Path(__file__)), independent_checks=report['overall']['valid'])
    path = output/'manifest.json'
    if verify:
        check(path.read_bytes() == canonical(manifest), 'Release manifest')
    else:
        with path.open('xb') as stream:
            stream.write(canonical(manifest))
    return report


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    action = p.add_mutually_exclusive_group(required=True)
    action.add_argument('--verify', action='store_true')
    action.add_argument('--raw', type=Path)
    args = p.parse_args()
    summary = publish(OUTPUT/'raw' if args.verify else args.raw, OUTPUT, args.verify)
    print(digest(summary), summary['overall'])
