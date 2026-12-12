# Which forecast offers can a service guarantee?

This is a post hoc analysis of [the nine histories](../wu_underwriting/GRID_RESULTS.md)
and [98 measured sessions](../wu_certified/README.md) at
`ed7b5d4337146f20b42ecd3f85ead7ae6688e1dd`. No new path search, content,
measurements, fitted constants or changes to the earlier endpoints.
All comparisons use the 0.5 s per-parent allowance. The original history
00 still has no universal admissions among 452 directed pairs.

## Match offers on the same directed key

History 12 means ten seconds at rung 1 followed by ten at reference rung 2.
Of 452 cases, 235 get no point offer. The 217 offers split as follows:

- 55 select the same path as the minimum-cost certificate.
- 43 succeed on the recorded poses but fail a permitted response. A different
  certified schedule works: 41 e2v07 cases need 1,372,394 instead of 630,670
  excess bytes, and two e1v01 cases need 1,784,262 instead of 690,514. This
  adds 32,598,180 bytes summed over separate episodes.
- 119 fail a permitted response and the independent necessary-cost bound
  rules out the promise even for other policies. Failure on a single path
  alone would not prove this.

## Compare with a single precomputed schedule per clip

Take the last step of each clip's geometric curve (cheapest among those
giving maximum guaranteed credit). The two reference conventions select
the same final path on each clip. If not, the check stops rather than
pooling different paths. With the full allowance, apply each convention's
half-debt test to that path and require both debts positive.

The fixed and minimum-cost rules agree on all 4,068 admission indicators.
Across the 98 admitted cases their summed excess reservations are 114,274,524
and 108,591,704 bytes. The difference is 48 x 10,224 (e2v03) plus 7 x 741,724
(e2v07), or 4.97% of the fixed total. The other 43 tie. This measures sizing
within the same geometry, not a claim of greater coverage at full budget,
concurrent demand, measured traffic savings or deployment advantage.

## Receipt versus completion

Use the browser clock from the first request; transfers are full MP4 payloads.
For file size b and paired total B, nominal delay is 0.13 + min(2b,B)/150000
seconds. Subtract it from the time between the earliest request of the pair
and the pre-hash browser payload receipt: all 784 residuals are positive
(1.667 to 23.433 ms). These are application timestamps, not wire measurements.
With the model's earliest releases, the range becomes 2.227 to 47.753 ms.
Local residual = observed end minus max(previous observed end, modeled
arrival) minus 10 s. Its maximum is 79.927 ms, not a bound for future runs.

All 784 completions precede their conditional bounds. The last half-debt
crossing across 98 executions is 27.924 s for observed ends and recorded
gains, 38.589 s for observed ends and geometric lower gains, and 39.025 s
for modeled ends and geometric lower gains. Neither the model's remaining
0.975 s nor the measured 1.411 s establishes a network jitter tolerance.
All peers use reference quality. Only four distinct file schedules occur.

## Reproduce without activating a browser

Use Python 3.10+ from the repository root. The standalone comparison uses
only the standard library; the two upstream checks use the project's analysis
dependencies. Verification is read-only. To generate in a checkout without
the comparison results, use `python -m wu_assurance.build --build` once;
it refuses to replace an existing directory.

    python -m wu_underwriting.validate_grid --verify
    python -m wu_certified.release --verify
    python -m wu_assurance.build --verify
    python -m unittest wu_assurance.test_build

[Summary](results/comparison_v1/summary.json) pins the grid, capacity data,
plan, upstream raw-file manifest and reduction code by SHA-256.
[Offers](results/comparison_v1/offers.json) and [fixed schedules](results/comparison_v1/fixed.json)
give the matches and ceilings. [Per-execution checks](results/comparison_v1/executions.json)
use exact fractions of seconds for crossings and milliseconds for intervals;
the [typesetting values](results/comparison_v1/assurance_values.tex) round only
for display. In the summary, by_clip rows are [clip, fixed, minimum, count];
repairs rows are [clip, forecast, minimum, count]. All costs are excess bytes.
