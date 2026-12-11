"""Source-bound post hoc reduction of existing Wu evidence, not a new campaign."""
import argparse
from collections import Counter
from fractions import Fraction
import gzip
import json
from pathlib import Path

from wu_feasibility.spec import canonical, digest, file_hash, text_hash
from .core import ACTION_MEANINGS, MODES, relaxed_bounds, rules_out, triage

ROOT = Path(__file__).resolve().parents[1]
PACKAGE = Path(__file__).resolve().parent
FEAS = ROOT / 'wu_feasibility/results/attempt_01'
PREP = ROOT / 'wu_pipeline_v2/results/attempt_01'
NAMES = ('unconstrained', 'parent_cap', 'parent_cap_and_cadence', 'bellman')


def independent_bounds(costs, durations, responses, eta):
    """Separate rational-seconds implementation; no core timing/filter reuse."""
    free = cap = local = 0
    for t in range(2, 6):
        rates = [0]; feasible = [0]; timely = [0]
        for rung in range(2, 6):
            rate = responses[t][rung]
            rates.append(rate)
            valid_pairs = [(costs[t][rung], costs[t][peer]) for peer in range(2, 6)
                           if costs[t][rung] + costs[t][peer] <= 1500000]
            if valid_pairs:
                feasible.append(rate)
            earliest = []
            for recipient, peer in valid_pairs:
                # Equal service until the smaller file finishes, then full service.
                transfer = (Fraction(2*recipient, 150000) if recipient <= peer
                            else Fraction(2*peer, 150000) + Fraction(recipient-peer, 150000))
                earliest.append(Fraction((t-2)*10) + Fraction(13, 100) + transfer
                                + Fraction(durations[t], 150000) + Fraction(eta, 150000))
            if earliest and min(earliest) <= 40:
                timely.append(rate)
        free += durations[t] * max(rates)
        cap += durations[t] * max(feasible)
        local += durations[t] * max(timely)
    return dict(zip(NAMES[:3], (free, cap, local)))


def load_sources():
    paths = [FEAS/'metadata.json', FEAS/'summary.json', PREP/'manifest.json',
             ROOT/'wu_feasibility/registration.json']
    meta = json.loads(paths[0].read_text())
    summary = json.loads(paths[1].read_text())
    manifest = json.loads(paths[2].read_text())
    if not meta['complete'] or digest(summary) != meta['summary_sha256']:
        raise ValueError('Incomplete or changed published summary')
    if digest(json.loads(paths[3].read_text())) != meta['registration_sha256']:
        raise ValueError('Source registration binding differs')
    records = []
    for item in manifest['clips']:
        path = FEAS / (item['clip']+'.json.gz')
        raw = gzip.decompress(path.read_bytes()); record = json.loads(raw)
        if raw != canonical(record) or digest(record) != meta['clip_sha256'][item['clip']]:
            raise ValueError('Published per-clip binding differs')
        if record['clip'] != item['clip'] or record['eligible'] != item['eligible']:
            raise ValueError('Manifest and feasibility eligibility differ')
        records.append(record); paths.append(path)
    if len(records) != 16 or len({r['clip'] for r in records}) != 16:
        raise ValueError('Retain every original registration')
    return records, manifest, summary, {p.relative_to(ROOT).as_posix(): file_hash(p) for p in paths}


def assemble(records, manifest, old_summary, sources):
    media = {c['clip']: c for c in manifest['clips']}
    old = {c['clip']: c for c in old_summary['clips']}
    clips = []; pairs = []; scalar_checks = 0
    for record in sorted(records, key=lambda c: c['clip']):
        row = {k: record[k] for k in ('clip', 'condition', 'eligible', 'disposition')}
        if not record['eligible']:
            clips.append(row | {'modes': [], 'action_catalogue': [], 'pairs': 0})
            continue
        costs = record['costs']; durations = record['durations_ticks']
        by_rung = {m['rung']: m for m in media[record['clip']]['media']}
        for t in range(6):
            if costs[t] != [by_rung[r]['parents'][t]['bytes'] for r in range(6)]:
                raise ValueError('Costs differ from separately published media manifest')
        response = [[0]*6 for _ in range(6)]
        seen = set()
        for item in record['native_adversary_responses']:
            t, r = item['parent'], item['recipient_rung']
            if (t, r) in seen or t not in range(2, 6) or r not in range(2, 6):
                raise ValueError('Duplicate/invalid response')
            seen.add((t, r)); q = item['negative_micro_mse']
            response[t][r] = q[r]-q[2]
            if response[t][r] != item['signed_credit_rate']:
                raise ValueError('Native response arithmetic differs')
        if len(seen) != 16:
            raise ValueError('Complete response census required')
        modes = []
        applicable = [p for p in record['pairs'] if p['disposition'] == 'evaluated']
        if len(applicable) != old[record['clip']]['primary_denominator']:
            raise ValueError('Pair denominator differs')
        for mode, eta in MODES.items():
            core = relaxed_bounds(costs, durations, response, eta)
            if core['bounds'] != independent_bounds(costs, durations, response, eta):
                raise ValueError('Independent rational bound disagrees')
            scalar_checks += 1
            context = next(c for c in record['contexts'] if c['execution_mode'] == mode)
            bounds = core['bounds'] | {'bellman': context['adaptive_bound']['credit_upper']}
            if not 0 <= bounds['bellman'] <= bounds['parent_cap_and_cadence']:
                raise ValueError('Saved coupled bound exceeds the relaxation')
            selected = []
            for pair in sorted(applicable, key=lambda p: (p['recipient'], p['donor'])):
                d = pair['loss']; integer_mode = next(m for m in pair['modes'] if m['execution_mode'] == mode)
                if d <= 0 or integer_mode['adaptive_upper'] != bounds['bellman']:
                    raise ValueError('Positive-debt/saved-upper mismatch')
                geometric = integer_mode['geometric_certificate']
                convex = integer_mode['convex_certificate']
                strong = geometric['status'] == 'impossible'
                if strong != rules_out(geometric['upper_credit'], d):
                    raise ValueError('Strong-rejection arithmetic differs')
                diagnosis = triage(d, geometric['status'], bounds['parent_cap_and_cadence'])
                # Future labels are used only AFTER the operational diagnosis.
                observed = integer_mode['known_trace_feasible']
                if observed != (2*integer_mode['known_max'] >= d) or (strong and observed):
                    raise ValueError('Hindsight oracle/strong impossibility conflict')
                item = {'clip': record['clip'], 'condition': record['condition'],
                    'recipient': pair['recipient'], 'peer': pair['donor'], 'mode': mode,
                    'debt': d, 'bounds': bounds, 'rules_out': {n: rules_out(v, d) for n, v in bounds.items()},
                    'geometric_status': geometric['status'], 'strong_upper': geometric['upper_credit'],
                    'convex_strong': convex['status'] == 'impossible',
                    'additional_strong_rejection': strong and convex['status'] != 'impossible',
                    'management_diagnosis': diagnosis,
                    'hindsight_only': {'known_trace_feasible': observed, 'known_max': integer_mode['known_max']}}
                selected.append(item); pairs.append(item)
            counts = Counter(p['management_diagnosis'] for p in selected)
            modes.append({'mode': mode, 'bounds': bounds, 'stages': core['stages'],
                'denominator': len(selected), 'excluded': {n: sum(p['rules_out'][n] for p in selected) for n in NAMES},
                'maximum_fraction_of_debt': {n: str(max(Fraction(v, p['debt']) for p in selected)) for n, v in bounds.items()},
                'management_counts': dict(counts),
                'simple_equals_bellman': bounds['parent_cap_and_cadence'] == bounds['bellman'],
                'additional_strong_rejections': sum(p['additional_strong_rejection'] for p in selected),
                'known_trace_feasible_hindsight_only': sum(p['hindsight_only']['known_trace_feasible'] for p in selected)})
        catalogue = []
        for t in range(2, 6):
            allowed = [r for r in range(2, 6) if any(costs[t][r]+costs[t][b] <= 1500000 for b in range(2, 6))]
            catalogue.append({'parent': t, 'feasible_recipient_rungs': allowed,
                'reference_least_cost': costs[t][2] == min(costs[t][2:]),
                'r2_r3_identical_decode': by_rung[2]['parents'][t]['decoded_sha256'] == by_rung[3]['parents'][t]['decoded_sha256']})
        clips.append(row | {'modes': modes, 'pairs': len(applicable), 'action_catalogue': catalogue})
    totals = {}
    for mode in MODES:
        group = [p for p in pairs if p['mode'] == mode]
        total = {'pairs': len(group), 'excluded': {n: sum(p['rules_out'][n] for p in group) for n in NAMES},
                 'management_counts': dict(Counter(p['management_diagnosis'] for p in group)),
                 'additional_strong_rejections': sum(p['additional_strong_rejection'] for p in group),
                 'known_trace_feasible_hindsight_only': sum(p['hindsight_only']['known_trace_feasible'] for p in group),
                 'same_upper_pairs': sum(p['bounds']['bellman'] == p['bounds']['parent_cap_and_cadence'] for p in group)}
        if total['pairs'] != 452:
            raise ValueError('Original total pair denominator differs')
        totals[mode] = total
    primary = [p for p in pairs if p['mode'] == 'conditional_half_second']
    predicates = {
        'additional_strong_rejection': lambda p: p['additional_strong_rejection'],
        'opportunity_without_universal_promise': lambda p: p['management_diagnosis'] == 'withhold_universal_promise' and p['hindsight_only']['known_trace_feasible'],
        'no_observed_opportunity_without_strong_proof': lambda p: p['management_diagnosis'] == 'withhold_universal_promise' and not p['hindsight_only']['known_trace_feasible']}
    examples = {label: next((p for p in primary if predicate(p)), None) for label, predicate in predicates.items()}
    stages = [s for c in clips for s in c['action_catalogue']]
    return {'schema': 'fixed-contract-management-audit-v1', 'analysis': 'post hoc; existing exposed data only',
        'new_measurements': False, 'contract_changed': False, 'fresh_holdout': False,
        'economic_or_deployment_benefit_measured': False, 'base_stream_denial_authorized': False,
        'policy_scope': 'Deterministic whole-parent choices before current-parent samples; paired requests with minimum ten-second cadence; fixed service/execution realization; unrestricted future masks.',
        'sources': sources, 'clips': clips, 'pairs': pairs, 'totals': totals,
        'independent_rational_checks': scalar_checks,
        'action_catalogue': {'recovery_parents': len(stages),
            'rung4_available': sum(4 in s['feasible_recipient_rungs'] for s in stages),
            'rung5_available': sum(5 in s['feasible_recipient_rungs'] for s in stages)},
        'management_actions': ACTION_MEANINGS,
        'illustrations': {'selection': 'first lexicographic (clip, recipient, peer) in each retrospective category; not independent validation', 'cases': examples}}


def run(output, verify=False):
    evidence = assemble(*load_sources())
    files = [p for p in PACKAGE.iterdir() if p.suffix in ('.py', '.md')]
    metadata = {'schema': 'management-audit-metadata-v1', 'evidence_sha256': digest(evidence),
                'source_sha256': digest(evidence['sources']),
                'code_sha256': {p.name: text_hash(p) for p in sorted(files)}}
    values = {'evidence.json': evidence, 'metadata.json': metadata}
    if not verify:
        output.mkdir(parents=True, exist_ok=False)
    for name, value in values.items():
        path = output/name
        if verify:
            if path.read_bytes() != canonical(value):
                raise ValueError('Saved management evidence differs: '+name)
        else:
            with path.open('xb') as stream:
                stream.write(canonical(value))
    print(json.dumps({'evidence_sha256': digest(evidence), 'totals': evidence['totals'],
                      'independent_rational_checks': evidence['independent_rational_checks']}))
    return evidence


if __name__ == '__main__':
    parser = argparse.ArgumentParser(__doc__)
    parser.add_argument('--output', type=Path, default=PACKAGE/'results/exposed_v1')
    parser.add_argument('--verify', action='store_true')
    args = parser.parse_args()
    run(args.output, args.verify)
