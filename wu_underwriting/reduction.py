"""Peer elimination for a fixed signed floor table, not for arbitrary objectives."""
import argparse
from itertools import product
from .build import (OUTPUT, PACKAGE, CLOCKS, MODES, check, digest, read, rates,
                    sources, materialize)
from .core import CAP, DEADLINE, RUNGS, SETUP, SLOT, rate_check, curve, paths
from .diagnosis import CAPACITY

OUT = PACKAGE/'results'/'reduction_v1'


def peer_schedule(costs, table):
    rate_check(table)
    return [min((r for r in RUNGS if table[t][r] >= 0), key=lambda r: (costs[t][r], r))
            for t in range(2, 6)]


def reduced(costs, table, eta):
    """Enumerate only the recipient; the peer is cheapest among floor-safe rungs."""
    if eta not in MODES.values() or any(2*row[2] > CAP for row in costs[2:]):
        raise ValueError('Outside fixed service domain')
    peers = peer_schedule(costs, table)
    reserve = sum(2*row[2] for row in costs[2:])
    stages = []
    for t, b in enumerate(peers, 2):
        stages.append([a for a in RUNGS if table[t][a] >= 0 and costs[t][a]+costs[t][b] <= CAP])
    candidates = []
    for selected in product(*stages):
        total = credit = request = end = 0
        for t, (a, b) in enumerate(zip(selected, peers), 2):
            x, y = costs[t][a], costs[t][b]
            total += max(0, x+y-2*costs[t][2])
            end = max(end, request+SETUP+x+min(x,y))+SLOT+eta
            request += max(SLOT, SETUP+x+y)
            if end <= DEADLINE:
                credit += table[t][a]*SLOT
        if total <= reserve:
            candidates.append((total, -credit, selected))
    frontier = []
    for total, negative, chosen in sorted(candidates):
        if not frontier or -negative > frontier[-1]['credit']:
            frontier.append(dict(extra=total, credit=-negative,
                                 path=[[r, p] for r, p in zip(chosen, peers)]))
    return dict(peer=peers, resource_and_floor_safe=len(candidates), frontier=frontier)


def values(frontier):
    return [(r['extra'], r['credit']) for r in frontier]


def audit():
    _, datasets, _ = sources()
    full = read(OUTPUT/'capacity.json')
    check(digest(full) == CAPACITY, 'Wrong capacity file')
    records = []
    for c, p, a in zip(full['clips'], *datasets, strict=True):
        if not c['eligible']:
            continue
        for mode, eta in MODES.items():
            original = paths(p['costs'], eta)
            for clock, record in zip(CLOCKS, (p, a)):
                for name, table in rates(record).items():
                    result = reduced(p['costs'], table, eta)
                    ref = c['modes'][mode][clock]['curves'][name]
                    check(values(result['frontier']) == values(ref), 'Peer reduction mismatch')
                    # Same value frontier is not necessarily the same tied path.
                    fixed = [r for r in original if all(b == 2 for _, b in r['path'])]
                    same = values(curve(fixed, table)) == values(ref)
                    records.append(dict(clip=c['clip'], mode=mode, clock=clock, rate=name,
                        full_paths=len(original), fixed_peer_values_match=same, **result))
    check(len(records) == 120, 'Missing rate or timing configuration')
    return dict(scope='post hoc peer elimination; not a general peer-reference assumption',
                capacity_sha256=CAPACITY, curves=records)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--verify', action='store_true')
    data = audit()
    materialize(OUT, {'reduction.json': data}, parser.parse_args().verify)
    print(digest(data), len(data['curves']), 'curves compared')
