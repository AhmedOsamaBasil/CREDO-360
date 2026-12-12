"""Strict endpoints computed from saved playback events only."""
import argparse
from fractions import Fraction
import gzip
import json
from pathlib import Path
from wu_feasibility.spec import file_hash, digest
from wu_playback.audit import audit
from wu_playback.core import TICKS, DEADLINE, scores, ideal, resource
from .plan import CLOCKS, verify_plan, check, read, materialize


def crossing(gains, loss, ends):
    check(loss > 0 and len(gains) == len(ends) == 4, 'Missing positive-debt ledger')
    total = 0
    for gain, pair in zip(gains, ends, strict=True):
        total += gain
        if 2*total >= loss:
            return pair[0]
    return None


def adapted(case, ledger):
    merged = {**case, 'loss': ledger['loss'], 'parent_gains': ledger['gains'],
              'chunk_gains': ledger['gains'], 'parent_floor_violations': ledger['floor_violations'],
              'chunk_floor_violations': ledger['floor_violations']}
    timing = ideal(case['units'], False)
    return dict(merged, ideal={**timing, **scores(merged, timing['end_ticks'])})


def evaluate(raw, case):
    budget = case['resource']
    check(resource(case['units'], budget['reserve_bytes']) == budget and
          budget['cap_ok'] and budget['reserve_ok'], 'Budget changed')
    receipts = raw['browser']['receipts']
    starts = [min(Fraction(str(r['request'])) for r in receipts if r['j'] == j)
              for j in range(4)]
    gaps = [b-a for a, b in zip(starts, starts[1:])]
    check(all(starts[j+1] >= max(Fraction(str(r['ready'])) for r in receipts if r['j'] == j)
              for j in range(3)), 'Release before both verified receipts')
    times = []
    results = {}
    for name in CLOCKS:
        label = case['ledgers'][name]
        score = audit(raw, adapted(case, label), case['session'])
        check(score['valid'], 'Failed raw audit')
        ends = [[Fraction(t) for t in pair] for pair in score['ended_ticks']]
        times.append(ends)
        per = {k: v['original_parent_account'] for k, v in score['request_aligned_accounts'].items()}
        hit = crossing(label['gains'], label['loss'], ends)
        lower = crossing(label['geometric'], label['loss'], ends)
        check(hit is not None and lower is not None and hit <= lower and
              per['ended']['half'] == (hit <= DEADLINE), 'Credit crossing mismatch')
        results[name] = dict(accounts=per, hit_ticks=str(hit), lower_hit_ticks=str(lower),
                             conditional_credit=sum(g for g, e in zip(label['gains'], case['ends'])
                                                    if e[0] <= DEADLINE))
    check(times[0] == times[1], 'Reference-specific browser times')
    slacks = [[b-t for b, t in zip(bound, pair)] for bound, pair in zip(case['ends'], ends)]
    missed = sum(s < 0 for pair in slacks for s in pair)
    def both(account):
        return all(x['accounts'][account]['resource_protected_half'] for x in results.values())
    passed = both('ended')
    geometric = all(Fraction(x['lower_hit_ticks']) <= DEADLINE for x in results.values())
    reach = max(Fraction(x['hit_ticks']) for x in results.values())
    return dict(valid=True, protected=passed, geometric=geometric,
                strict=passed and geometric and not missed and min(gaps) >= 10000,
                cadence=min(gaps) >= 10000, request_gaps_ms=list(map(str, gaps)),
                report_ready=both('report_ready'), callback_tail=both('callback_tail'),
                missed_ends=missed, slack_ticks=[list(map(str, pair)) for pair in slacks],
                hit_ticks=str(reach), deadline_margin_ticks=str(DEADLINE-reach),
                ends=score['ended_ticks'], reference=results, browser_version=raw['browserVersion'],
                callbacks=score['callback_count'], drops=score['reported_dropped_frames'],
                missing_tails=score['missing_tail_witnesses'], checks=score['checks'])

def summarize(rows):
    good = [r for r in rows if r['valid']]
    out = dict(scheduled=len(rows), valid=len(good), invalid=len(rows)-len(good))
    for name in ('protected','strict','geometric','cadence','report_ready','callback_tail',
                 'missed_ends','callbacks','drops','missing_tails'):
        out[name] = sum(r[name] for r in good)
    out['ends_checked'] = 8*len(good)
    out['sessions_with_late_ends'] = sum(bool(r['missed_ends']) for r in good)
    if good:
        for key in ('hit_ticks','deadline_margin_ticks'):
            vals = [Fraction(r[key]) for r in good]
            out[key+'_range'] = [str(min(vals)), str(max(vals))]
        out['minimum_slack_ticks'] = str(min(Fraction(v) for r in good for pair in r['slack_ticks'] for v in pair))
        out['minimum_gap_ms'] = str(min(Fraction(v) for r in good for v in r['request_gaps_ms']))
    return out


def analyze(folder):
    reg, cases, delivery = verify_plan()
    meta = read(folder/'metadata.json')
    completion = read(folder/'completion.json')
    files = {f['relative_path'] for e in delivery for u in e['units'] for f in u['files']}
    check(meta == dict(preflight=dict(registration_sha256=digest(reg), delivery_sha256=digest(delivery),
                                     checked_files=len(files), sessions=98),
                       runtime=reg['runtime'], automatic_retries=0), 'Metadata mismatch')
    check([r['index'] for r in completion] == list(range(98)) and
          len(list(folder.glob('session_*.json.gz'))) == 98, 'Incomplete batch')
    rows = []
    for c, st in zip(cases, completion, strict=True):
        path = folder/('session_%03d.json.gz' % st['index'])
        check(file_hash(path) == st['sha256'], 'Raw capture changed')
        raw = json.loads(gzip.decompress(path.read_bytes()))
        check(raw['status'] == st['status'] and all(raw[k] == v for k, v in c['session'].items()),
              'Schedule or completion mismatch')
        entry = dict(**st, key=c['key'], clip=c['clip'], path=c['path'],
                     minimum_bytes=c['resource']['extra_bytes'])
        if raw['status'] == 'completed':
            try:
                entry.update(evaluate(raw, c))
            except (ValueError, KeyError, TypeError, IndexError, ArithmeticError) as err:
                entry.update(valid=False, audit_error=str(err))
        else:
            entry.update(valid=False)
        rows.append(entry)
    groups = {f"{r['clip']}:{r['minimum_bytes']}" for r in rows}
    grouped = {k: summarize([r for r in rows if f"{r['clip']}:{r['minimum_bytes']}" == k])
               for k in sorted(groups)}
    summary = dict(registration=digest(reg), rows_sha256=digest(rows), overall=summarize(rows),
                   by_workload=grouped, metadata_sha256=file_hash(folder/'metadata.json'),
                   completion_sha256=file_hash(folder/'completion.json'))
    return {'rows.json.gz': rows, 'summary.json': summary}


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--raw', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--verify', action='store_true')
    args = parser.parse_args()
    values = analyze(args.raw)
    materialize(args.output, values, args.verify)
    print(values['summary.json']['overall'], digest(values['summary.json']))
