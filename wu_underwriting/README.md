# How much debt can the existing service underwrite?

The [specification](PROTOCOL.md) and executable capacity calculation were
published at 7c0ab0e before the curve evaluation. This reuses exposed data,
including previously known extrema. The later peer-reduction and playback
overlap checks are post hoc. No new content, encodes, traces or playback.

## Operating rule

For a positive completed debt D and reserved excess b, look up the last
step at or below b. If twice the geometric lower credit covers D, a path
is certified under the stated service model. If twice the floor-constrained
response upper is below D, no policy in the specified class can guarantee
success. Otherwise abstain. The first sufficient step gives a reservation;
when the first necessary step has the same cost, no smaller sublimit can
support a universal promise. This changes neither the target nor the full
reserve. Maintain base streaming on a withheld compensation promise.

## Fixed event results

Conditional execution (0.5 s/parent); capacities are the largest **initial
debts** certified by the lower bound, in MSE-seconds. The final column
is actual minimum primary debt over the original histories, rounded for
display. Values shown are not rounded inputs to admission. Six metadata
exclusions remain in the artifact, not as zero-capacity clips.

|Clip|Primary capacity|Aligned capacity|Final step, extra bytes|Min primary debt|
|---|---:|---:|---:|---:|
|e1v01|182.45408|182.41070|1784262|924.583|
|e1v03|88.04328|88.04328|405491|1052.434|
|e1v04|30.55254|31.06350|954832|819.653|
|e1v05|0|0|0|251.203|
|e1v06|0|0|0|723.275|
|e2v01|42.85790|42.87270|832999|1596.404|
|e2v03|169.72836|169.72836|933981|1580.281|
|e2v06|0|0|0|1645.897|
|e2v07|496.34180|496.34180|1372394|1310.403|
|e2v08|0|0|0|69.505|

Every original pair still exceeds even its upper capacity in both execution
modes under both reference conventions (0/452 admissions; fulfillment
undefined). Six clips have nonzero underwriting capacity. Geometry beats
the single-recipient-upgrade limit on four, and the convex certificate on
six. Across all budget breakpoints and both modes the debt bracket width
is at most 0.00012 MSE-seconds. The two reference conventions give the same
cost and path sequence, not the same credit values. Ideal timing changes
full capacity only on e1v01. None of these capacities is a demand estimate.

For example e2v07 can certify initial debt up to 1.28072, 277.08526 and
496.34180 MSE-seconds at successively 8235, 630670 and 1372394 excess bytes.
That last step uses two recipient upgrades. No original e2v07 debt is that
small. One cannot reclassify partial repayment as a half-debt success.

## Why a smaller search suffices here

For any fixed rate table, choose the cheapest floor-safe peer at each stage.
Replacing a safe peer choice by this rung cannot increase pair cost, excess,
recipient arrival, next release or recipient completion. Induction preserves
every formerly on-time recipient gain; the peer has a floor, not a completion
deadline. Conversely the reduced paths are a subset of full paths. Thus
the credit-versus-cost frontier agrees in both directions. This argument
does not apply to arbitrary peer utilities or coupled future constraints.

The reduced search uses at most 4^4 recipient sequences rather than 16^4
paired paths. At the primary conditional setting the original catalogue has
7360 resource-valid paths before floor filtering; the reduced geometric
search retains 34 after both resource and floor checks. This is a candidate
count, not measured runtime. All 120 curves (10 clips, 2 clocks, 2 overhead
modes, 3 rate tables) agree. Fixing the peer at rung 2 also matches all values
on this catalogue but is not guaranteed generally; a constructed test
exhibits the failure. The reference is not always the cheapest safe peer.

## Clock compatibility, not a deployment trial

Three of 14 positive conditional steps match unbuffered 10-second proposed
playback paths exactly, all cost-greedy on e1v01, e1v03 and e2v03. Across
nine saved executions, 72/72 paired parent ends are within the conditional
envelope (least slack 0.447 s rounded). All nine ledgers respect both floor
and guaranteed credit checks under both clocks, yet none reaches the original
half-debt target. Eleven steps have no such timing observations. This does
not certify a latency envelope or a positive operational result.

## Reproduce from repository root

    python -m unittest wu_underwriting.test_core wu_underwriting.test_results
    python -m wu_underwriting.build --verify
    python -m wu_underwriting.diagnosis --verify
    python -m wu_underwriting.reduction --verify

[Curves and pair records](results/capacity_v1/capacity.json) use micro-MSE
times ticks (divide by 150000000000 for MSE-seconds). [Paired schedules and
saved playback matches](results/diagnosis_v1/diagnosis.json) and
[reduced searches](results/reduction_v1/reduction.json) are separate checks.
