# Elementary recovery bounds and management diagnosis

This is an explicitly **post hoc analysis of already exposed, published data**.
It introduces no new media, measurement, forecast, holdout, contract, resource
entitlement, or controller experiment. Frozen predecessors remain unchanged.

The independent-parent comparators isolate how much work the coupled Bellman
calculation contributes. The management case is an offline diagnostic of a
compensation commitment, **not permission to deny base streaming** and not a
measured operational/economic improvement.

## Comparators and interpretation

The inputs are fixed sender byte costs, durations, and the previously published
action-conditioned geometric response. Future recorded viewer trajectories
are not arguments to `relaxed_bounds` or `triage`.

- `unconstrained`: sum each parent's best nonnegative response gain over all
  recovery rungs. Ignore resources, floors and completion.
- `parent_cap`: restrict the parent action to the actual two-file byte cap,
  but ignore the cumulative reserve, floors and completion.
- `parent_cap_and_cadence`: also exclude actions that cannot complete even at
  an optimistic parent-local time under the fixed ten-second request cadence.
  Earlier playback delays and cumulative-reserve coupling remain relaxed.

These are upper bounds on a universal promise against the specified response,
not strong impossibility for every future. The bound above the target is
inconclusive, not admission. See [the proof and scope](THEORY.md).

The management decision gives priority to a valid strong geometric certificate.
It distinguishes a target that cannot succeed even with favorable viewports
from one that cannot be universally promised under the information/clock model.
Recorded-trace opportunity is added **after** classification, as retrospective
evaluation only. There is no hidden future oracle in the operational API.

## Saved-data result

The independent maxima exclude a universal promise for 403/452 pairs without
resource or timing restrictions, 440/452 with the parent cap, and 452/452 after
the optimistic per-parent deadline screen. Both execution modes give those
counts. The full Bellman analysis adds no target classifications; its numeric
upper value is tighter on e1v01 and equal on the other nine clips (425 pairs).
This does not establish that Bellman is redundant on every possible instance.

The management partition is 328 strong-impossibility episodes and 124 further
no-universal-promise episodes. Fifty of the latter have a future-known feasible
path; 74 do not, but failure on that particular recorded future is not strong
all-futures impossibility. There are no certified admissions. Geometry adds
56 strong diagnoses relative to the convex bound. Perfect prediction or lower
latency alone cannot repair a strong-impossibility episode with the same four
parents, target, catalogue and byte constraints: that bound already relaxes
both timing and floors. A catalogue, resource or target change would be
necessary, not sufficient; this analysis does not authorize or evaluate one.

The highest recovery rung is cap-infeasible in all 40 recovery parents. Rung 4
is feasible with some peer choice in only 12. Thus the effective ladder and
fixed contract are central to interpretation. The first lexicographic example
in each retrospective diagnostic category is retained, together with all 904
pair/mode records, all sixteen registrations and all exclusions.

## Reproduction

From the repository root, with the existing Python dependencies installed:

```sh
python -m unittest management_audit.test_core management_audit.test_artifact management_audit.test_present -v
python -m management_audit.build --verify
python -m management_audit.present --verify
```

`build --verify` re-reduces the saved inputs and compares exact canonical JSON.
It does not rerun the original feasibility experiment or launch a browser.
The independent validator uses rational seconds rather than the production
integer-tick screen. Tests include boundary cases, nonmonotone file costs,
empty candidate sets, large integers, and exhaustive constructed paths.

New output directories can be generated with `--output NEW_PATH` (omit
`--verify`). Output creation is exclusive; published artifacts are never
overwritten by the command. `present` writes source-bound TeX fragments and a
vector PDF/PNG comparison figure. Its verification checks exact data/table
bytes and saved figure hashes rather than claiming pixel-identical rendering
across different font runtimes.

## Limitations retained

The contract is the original two-user, four-ten-second-parent model. The future
mask class is unrestricted; the cadence is a policy/release constraint, not a
generic consequence of a byte cap. The finite geometric metric and the six
phase-affected clips remain as published. No alignment sensitivity has been run.
The earlier 366-session software batch still has zero main measured-minus-ideal
credit differences. This diagnostic does not create positive admissions,
controller superiority, subjective QoE evidence, independent browser replication,
or measured cost savings. Counts describe this finite corpus, not a population.
