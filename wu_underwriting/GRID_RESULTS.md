# Conditional admissions by past-event pattern

[Separate design](EVENT_GRID.md) and implementation published at 8c60962
before evaluating alternative histories. [Fixed service](README.md) and the
primary 00 event remain unchanged. The label grids and their capacity
curves are already exposed; this is an exhaustive counterfactual, not an
independent validation, a chosen operating point or an observed incidence.
A pattern gives the recipient rungs in order (first and second ten-second
parent); the peer stays at reference 2. Pattern 12 thus includes a return
to reference for ten seconds *before* recovery begins, without changing
the episode boundary or giving any free recovery credit. The reference
parent incurs zero debt. It is not a continuous 20 s impairment.

## All nine histories

Each row has the same 452 keys, not 452 new users. All sufficient methods
require one common path meeting both sets of floors and both half-debt
targets under the two quality references. Primary execution uses 0.5 s per
parent. N = zero debt; X = universal promise excluded; C = convex; S = at
most one recipient upgrade; G = geometric; I = ideal-execution geometric;
P = point-forecast offers; F = P failing on at least one reference on the
recorded traces; W = P refuted by at least one admissible response.
F and W are not disjoint, and W is not an observed failure count.
Reject-all offers nothing. In each row N + X + G = 452. Six registered
metadata exclusions were not evaluated.

|History|N|X|C|S|G|I|P|F|W|
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
|00|0|452|0|0|0|0|48|3|48|
|01|0|452|0|0|0|0|75|11|75|
|02|0|452|0|0|0|0|140|27|140|
|10|0|452|0|0|0|0|49|1|49|
|11|0|452|0|0|0|0|123|6|123|
|12|141|213|3|55|98|102|217|1|162|
|20|0|452|0|0|0|0|73|8|73|
|21|0|452|0|0|0|0|133|11|133|
|22|452|0|0|0|0|0|0|0|0|

## Interpretation and minimum reservations

Only 12 supports any conditional admission: 98/452 scheduled, 98/311
positive-debt. On e1v05, e1v06 and e2v08 all 141 first-parent rung-1 labels
are better than rung 2 on both references; the positive-part debt is zero,
not successful repayment. The 98 are two e1v01, 48 e2v03 and 48 e2v07
keys. Equal weighting of the ten clips gives 20.74% of scheduled keys
in 12; dropping one clip at a time gives 12.38–24.26% pooled. No statistical
independence or population coverage is claimed. Ideal execution adds four
e1v01 cases only. The reversed 21 changes which content is impaired; the
difference is not evidence for a causal benefit from impairment order.

On e2v07 the primary 12 debts span 256.22–416.48 MSE-seconds, below the
496.34 capacity. Pattern 21 gives 519.28–910.94, above even the response
upper. All 98 common witnesses satisfy the two recorded ledgers and the
adverse response checks. For each, the least sufficient excess equals the
maximum of the two necessary lower bounds, certifying the minimum byte
sublimit in the stated policy class. The four reservation levels are:

|Clip|Recipient rungs, peer remains at 2|Minimum excess bytes|Keys|
|---|---|---:|---:|
|e1v01|4,4,2,2|1784262|2|
|e2v03|4,2,2,2|923757|48|
|e2v07|2,4,4,2|1372394|41|
|e2v07|2,4,2,2|630670|7|

The 43 incremental certificates over the one-upgrade rule come from
e1v01 (2) and e2v07 (41). For 12 the point rule offers 217; 216 succeed on
both recorded trajectories, but 162 offers fail a permitted response. A
stronger promise is not necessarily preferable to best effort. There is no
demonstrated utility or cost advantage in deployment. The median reservation
is 923757 bytes among the 98, not a measured saving. None of these 98 has
an exact saved unbuffered whole-parent playback match on both directed
identities and path. The nine time checks in the capacity audit are not a
test of these admissions.

## Reproduction

    python -m unittest discover -s wu_underwriting -t .
    python -m wu_underwriting.event_grid --verify
    python -m wu_underwriting.validate_grid --verify

The [summary](results/event_grid_v1/summary.json) and [all decisions](results/event_grid_v1/grid.json.gz)
retain every row including abstentions. A [scalar reconstruction](results/grid_checks_v1/validation.json)
checks 8,136 rows across both modes, 20,850 sufficient-rule selections
and 632 selected reference ledgers. A [table](results/grid_checks_v1/event_grid_rows.tex)
preserves the row order above.
