"""Paired, descriptive downstream comparisons; all decisions remain offline."""
import argparse
from collections import Counter
from fractions import Fraction
import gzip
import importlib.util
import json
from pathlib import Path
from statistics import median

import numpy as np

from wu_feasibility.spec import ROOT, EXPORT, canonical, digest, file_hash, verify
from wu_feasibility.run import summarize
from wu_feasibility.replication import differences, witness_only
from geometric_admission.geometry import family, validate_family
from management_audit.build import assemble, load_sources, MODES
from wu_pipeline_v2.audit import validate_labels, verify_export
from wu_playback.build import clip_cases
from wu_playback.core import scores, scalar_scores
from .measure import PACKAGE, CONTROLS, method, require

DEFAULT = PACKAGE / 'results' / 'sensitivity_v1'
ACCOUNTS = ('original_parent_account', 'secondary_chunk_account')


def read(path):
    return json.loads(path.read_bytes())


def transition(pairs):
    counts = Counter(pairs)
    require(all(type(x) is bool for pair in counts for x in pair), 'Boolean endpoint required')
    return dict(n=sum(counts.values()), primary=counts[True, True]+counts[True, False],
                aligned=counts[True, True]+counts[False, True],
                lost=counts[True, False], gained=counts[False, True])


def shifts(pairs):
    values = [Fraction(b-a, a) for a, b in pairs]
    return dict(n=len(values), changed=sum(v != 0 for v in values),
                reduced=sum(v < 0 for v in values), increased=sum(v > 0 for v in values),
                median_relative=str(median(values)), median_absolute_relative=str(median(map(abs, values))),
                minimum_relative=str(min(values)), maximum_relative=str(max(values)))


def label_comparison(before, after, identities):
    groups = {}
    for obj in (before, after):
        validate_labels(obj, identities)
    for key, start in [('parent', 2), ('child', 10)]:
        a, b = [np.array([r[key]['negative_micro_mse'] for r in obj['rows']], dtype=np.int64)
                for obj in (before, after)]
        # Exclude the reference itself and rungs outside the recovery catalogue.
        x, y = [(q[:, 3:, start:] < q[:, 2:3, start:]).ravel().tolist() for q in (a, b)]
        groups[key] = dict(cells=a.size, changed=int((a != b).sum()),
                           absolute_micro_mse_shift=int(np.abs(a-b).sum()),
                           recovery_floor_violation=transition(zip(x, y)))
    return groups


def bind(media, manifest):
    lineage = read(media / 'lineage.json')
    require(lineage['method'] == method() and lineage['baseline'] == verify_export(EXPORT),
            'Source or clock method binding differs')
    clips = [c for c in manifest['clips'] if c['eligible']]
    expected = {c['clip']+'/'+name for c in clips for name in
                ('offline_evaluation_labels.json', 'sender_maps.npz')}
    require(expected == set(lineage['files']) and len(lineage['clips']) == 10, 'Media census differs')
    for key, h in lineage['files'].items():
        require(file_hash(media / key) == h, 'Derived media input differs')
    labels = {}
    for c, row in zip(clips, lineage['clips']):
        name = c['clip']
        require(row['clip'] == name and row['source_sha256'] == c['source_sha256'] and
                row['original_phase_bins'] == c['phase_diagnostic']['different_sample_bins'] and
                row['maximum_scalar_error'] <= 1e-9 and row['scalar_cells'] == 216*len(c['source_ids']),
                'Clip binding or scalar replay differs')
        require(all(len(row[k]) == 60 for k in ('direct_indices', 'aligned_indices', 'direct_pts',
                                                 'aligned_pts', 'shift_ticks')), 'Missing bins')
        tb = Fraction(row['time_base'])
        for k, (x, y, a, b, delta) in enumerate(zip(row['direct_indices'], row['aligned_indices'],
                                                   row['direct_pts'], row['aligned_pts'], row['shift_ticks'])):
            require(0 <= y <= x and b-a == delta <= 0 and (x == y) == (delta == 0)
                    and int(a*tb+Fraction(1, 2)) == k and int(b*tb*30+Fraction(1, 2)) <= k*30+14
                    and (x == y or int(a*tb*30+Fraction(1, 2)) > k*30+14), 'Invalid lineage')
        require(row['changed_indices'] == sum(t != 0 for t in row['shift_ticks']), 'Index count differs')
        with np.load(EXPORT/name/'sender_maps.npz', allow_pickle=False) as a, \
                np.load(media/name/'sender_maps.npz', allow_pickle=False) as b:
            unequal = a['mse'] != b['mse']
            require(int(unequal.sum()) == row['changed_tiles'] and
                    not np.any(np.delete(unequal, row['changed_gray_bins'], axis=1)),
                    'Unexpected map difference')
        src = Path(name) / 'offline_evaluation_labels.json'
        labels[name] = label_comparison(read(EXPORT/src), read(media/src), c['source_ids'])
        if name in CONTROLS:
            require(not row['changed_tiles'] and read(EXPORT/src) == read(media/src), 'Control differs')
    return lineage, labels


def evaluate(manifest, media):
    # A private module namespace: no edits/patches to the registered implementation.
    spec = importlib.util.spec_from_file_location('wu_feasibility._aligned', ROOT/'wu_feasibility/run.py')
    runner = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(runner)
    runner.EXPORT = media
    masks = family()
    validate_family(masks)
    require(len(masks) == 216, 'Invalid mask family')
    for clip in manifest['clips']:
        print('Checking', clip['clip'], flush=True)
        yield runner.evaluate_clip(clip, masks)


def index(items, names):
    result = {tuple(i[k] for k in names): i for i in items}
    require(len(result) == len(items), 'Duplicate key')
    return result


def paired(left, right, keys):
    a, b = [index(group, keys) for group in (left, right)]
    require(a.keys() == b.keys(), 'Pair census differs')
    return [(a[k], b[k]) for k in sorted(a)]


def endpoints(p):
    return {'strong': p['geometric_status'] == 'impossible',
            'convex': p['convex_strong'], 'additional': p['additional_strong_rejection'],
            'admission': p['geometric_status'] == 'admit',
            'withheld': p['management_diagnosis'] == 'withhold_universal_promise',
            'opportunity': p['hindsight_only']['known_trace_feasible'], **p['rules_out']}


def compare_group(group):
    flags = [(endpoints(a), endpoints(b)) for a, b in group]
    return dict(debt=shifts([(a['debt'], b['debt']) for a, b in group]),
                decisions={k: transition((a[k], b[k]) for a, b in flags) for k in flags[0][0]},
                max_bellman_share=[str(max(Fraction(p[i]['bounds']['bellman'], p[i]['debt'])
                                           for p in group)) for i in range(2)])


def control_flags(p):
    score = p['score']
    admitted = p['status'] == 'admit'
    return dict(admit=admitted, fulfilled=admitted and score['protected_half_by_deadline'],
                false_promise=admitted and not score['protected_half_by_deadline'],
                floor_violation=bool(score['recipient_floor_violations'] or score['donor_floor_violations']))


def controls(before, after, mode):
    groups = {}
    for c, d in paired(before, after, ['clip']):
        for a, b in paired(c['pairs'], d['pairs'], ['recipient', 'donor']):
            x, y = [next(m for m in r['modes'] if m['execution_mode'] == mode) for r in (a, b)]
            for p, q in paired(x['controls'], y['controls'], ['method']):
                groups.setdefault(p['method'], []).append((p, q))
    result = {}
    for name, group in groups.items():
        flags = [(control_flags(a), control_flags(b)) for a, b in group]
        result[name] = {k: transition((a[k], b[k]) for a, b in flags) for k in flags[0][0]}
        for key in ('proposed_path', 'executed_path', 'status'):
            result[name][key+'_changes'] = sum(a[key] != b[key] for a, b in group)
    return result


def playback(media, manifest, before, after):
    root = ROOT/'wu_playback/results'
    plan = json.loads(gzip.decompress((root/'plan_v1/cases.json.gz').read_bytes()))
    audit = json.loads(gzip.decompress((root/'measured_v1/audit.json.gz').read_bytes()))
    metadata = read(root/'measured_v1/export_metadata.json')
    require(digest(plan) == metadata['plan_sha256'] and digest(audit) == metadata['audit_sha256']
            and audit['valid'] == len(audit['rows']) == len(plan['sessions']) == 366, 'Clock input differs')
    cases = index(plan['cases'], ['case_id'])
    changed = []
    for c, d in paired(before, after, ['clip']):
        if not c['eligible']:
            continue
        src = next(x for x in manifest['clips'] if x['clip'] == c['clip'])
        # Substitute only aligned debt and labels, NEVER the new proposed paths.
        both = paired(c['pairs'], d['pairs'], ['recipient', 'donor'])
        view = dict(c, pairs=[dict(a, loss=b['loss']) for a, b in both])
        changed.extend(clip_cases(src, view, read(media/c['clip']/'offline_evaluation_labels.json')))
    new = index(changed, ['case_id'])
    require(new.keys() == cases.keys() and len(cases) == 120, 'Playback case census differs')
    for key, case in cases.items():
        for field in case:
            if field not in ('loss', 'parent_gains', 'parent_floor_violations', 'chunk_gains',
                             'chunk_floor_violations', 'ideal'):
                require(new[key][field] == case[field], 'Fixed path or service changed')
        for field in case['ideal'].keys() - set(ACCOUNTS):
            require(new[key]['ideal'][field] == case['ideal'][field], 'Ideal clock changed')
    sessions = []
    for s, r in paired(plan['sessions'], audit['rows'], ['index', 'control', 'case_id', 'repetition']):
        ends = [[Fraction(t) for t in row] for row in r['ended_ticks']]
        k = (s['case_id'],)
        primary = scores(cases[k], ends)
        aligned = scores(new[k], ends)
        independent = scalar_scores(new[k], ends)
        require(primary == r['request_aligned_accounts']['ended'] and
                all(aligned[a][key] == v for a in independent for key, v in independent[a].items()),
                'Playback ledger mismatch')
        if r['clip'] in CONTROLS:
            require(primary == aligned, 'Playback control differs')
        record = dict(s, clip=r['clip'])
        for account in ACCOUNTS:
            pair = []
            for result, case in [(primary, cases[k]), (aligned, new[k])]:
                val = result[account]
                diff = val['capped_credit']-case['ideal'][account]['capped_credit']
                pair.append(dict(val, delta_ticks_micro_mse=diff, nonzero_delta=diff != 0,
                                 any_floor_violation=any(val['floor_violations'])))
            record[account] = pair
        sessions.append(record)
    summary = {}
    for control in sorted({s['control'] for s in sessions}):
        group = [s for s in sessions if s['control'] == control]
        summary[control] = {}
        for account in ACCOUNTS:
            values = [s[account] for s in group]
            summary[control][account] = {
                key: transition((x[key], y[key]) for x, y in values)
                for key in ('resource_protected_half', 'protected_half', 'half', 'any_floor_violation', 'nonzero_delta')}
            summary[control][account].update(
                changed_credit=sum(x['capped_credit'] != y['capped_credit'] for x, y in values),
                changed_fraction=sum(x['fraction_repaid'] != y['fraction_repaid'] for x, y in values),
                floor_count=[sum(sum(v[i]['floor_violations']) for v in values) for i in range(2)],
                success_clips=[dict(Counter(s['clip'] for s in group if
                                            s[account][i]['resource_protected_half'])) for i in range(2)])
    return sessions, dict(plan_sha256=digest(plan), audit_sha256=digest(audit), groups=summary)


def compare(before, after, manifest, summary, sources):
    original = assemble(before, manifest, summary, sources)
    require(digest(original) == 'b5ccaf0dbb67092c4cbdb9f832f44b265a8636f6dd2ed01da05a225656867830',
            'Original management audit changed')
    updated = summarize(after)
    # Do not silently filter zero-debt or non-evaluable cases.
    require(sum(c['primary_denominator'] for c in updated['clips']) == 452,
            'Eligibility changed; report non-events separately before pairing')
    aligned = assemble(after, manifest, updated, sources)
    for c, d in paired(before, after, ['clip']):
        if not c['eligible'] or c['clip'] in CONTROLS:
            require(witness_only(differences(c, d)), 'Control or retained exclusion differs')
    results = {}
    pairs = paired(original['pairs'], aligned['pairs'], ['clip', 'recipient', 'peer', 'mode'])
    for mode in MODES:
        g = [(a, b) for a, b in pairs if a['mode'] == mode]
        report = compare_group(g)
        report['controls'] = controls(before, after, mode)
        for label in ('clip', 'condition'):
            report[label] = {k: compare_group([(a, b) for a, b in g if a[label] == k])
                             for k in sorted({a[label] for a, b in g})}
        results[mode] = report
    return results, aligned['pairs'], updated['checks']


def materialize(output, values, check):
    if not check:
        output.mkdir(parents=True, exist_ok=False)
    for key, obj in values.items():
        path = output/key
        if check:
            raw = path.read_bytes()
            if key.endswith('.gz'):
                raw = gzip.decompress(raw)
            require(raw == canonical(obj), 'Saved result differs: '+key)
        else:
            with path.open('xb') as f:
                raw = canonical(obj)
                f.write(gzip.compress(raw, mtime=0) if key.endswith('.gz') else raw)


def run(media, output, check=False, recompute=False):
    verify()
    before, manifest, summary, sources = load_sources()
    lineage, labels = bind(media, manifest)
    if check:
        after = json.loads(gzip.decompress((output/'analytical.json.gz').read_bytes()))
        if recompute:
            for saved, recalculated in zip(after, evaluate(manifest, media), strict=True):
                delta = differences(saved, recalculated)
                require(witness_only(delta), 'Non-witness analytic output differs')
                if delta:
                    print(saved['clip'], 'extremum witness ID differences:', len(delta))
    else:
        after = list(evaluate(manifest, media))
    results, pairs, checks = compare(before, after, manifest, summary, sources)
    sessions, replay = playback(media, manifest, before, after)
    evidence = dict(schema='paired-temporal-reference-v1', analysis='post hoc, existing media only',
                    lineage_sha256=digest(lineage), analytical_sha256=digest(after),
                    pairs_sha256=digest(pairs), playback_sha256=digest(sessions),
                    baseline_sources=sources, labels=labels, modes=results, checks=checks, playback=replay)
    materialize(output, {'analytical.json.gz': after, 'pairs.json.gz': pairs, 'playback.json.gz': sessions,
                         'evidence.json': evidence}, check)
    print('Evidence', digest(evidence), 'verified' if check else 'created')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--media', type=Path, default=DEFAULT/'media')
    parser.add_argument('--output', type=Path, default=DEFAULT/'analysis')
    parser.add_argument('--verify', action='store_true')
    parser.add_argument('--recompute', action='store_true', help='Also repeat the finite search during verification')
    args = parser.parse_args()
    if args.recompute and not args.verify:
        parser.error('--recompute requires --verify')
    run(args.media, args.output, args.verify, args.recompute)
