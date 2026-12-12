# Targeted execution of the 98 common-reference certificates

[Protocol and schedule](PROTOCOL.md) published before measurement at
`0dd9f8db8d1eb9594c6789612cb6b88256f926aa`. The [selection](../wu_underwriting/GRID_RESULTS.md)
was already published. The [older playback study](../wu_playback/RESULTS.md)
and all its methods and results are unchanged.

One serial Windows batch finished all 98 sessions without errors, exclusions
or retries. All 98 met protected half-debt under both reference conventions
and passed the stricter joint check. Each scheduled directed pair had its own
run. Only four different media workloads occur, on three clips. This is a
targeted execution test, not 98 independent workloads, a population success
rate, a new holdout or evidence that a network can enforce this service.

| Clip | Extra bytes | Strict pass | Latest recorded crossing (s) | Latest geometric crossing (s) | Least end slack (s) |
|---|---:|---:|---:|---:|---:|
| e1v01 | 1,784,262 | 2/2 | 20.136 | 30.151 | 0.461 |
| e2v03 | 923,757 | 48/48 | 19.822 | 19.822 | 0.443 |
| e2v07 | 630,670 | 7/7 | 27.914 | 27.914 | 0.448 |
| e2v07 | 1,372,394 | 41/41 | 27.924 | 38.589 | 0.420 |

Each crossing is the first measured recipient completion by which both
reference-specific half-debt thresholds are reached, using the respective
recorded-pose or conservative geometric rates. Completion is measured;
the debt and objective quality come from existing offline maps and labels.
The history was not induced in the player. Gains are credited only through
40 s, not through the end of the fourth parent. Minimum remaining margins:
12.076 s recorded and 1.411 s geometric. In 43 runs the geometric threshold
requires another completed parent. All 784 user-parent ends were within
the conditional envelope. Minimum gap between paired releases was 10.0021 s.
Strict success additionally requires all eight bounds, geometric repayment
and the ten-second cadence, not just successful recorded-trajectory replay.

All 784 receipts match the planned bytes and hashes. Total observed media
payload was 356,068,528 bytes, including 108,591,704 bytes of positive excess
summed over executions. Every path consumed its computed minimum sublimit.
Neither total estimates traffic savings. All 196 recorded-reference credits
equal their conditional predictions. Report-ready and callback-tail checks
also pass 98/98. There were 208,122 frame callbacks, no missing tail witnesses
and 81 reported dropped frames across 32 sessions. Callbacks are not proof
of flawless physical display; dropped frames do not alter offline labels.
This exercise says nothing about subjective experience, comparative utility,
or the likelihood of history 12. The original history 00 still admits 0/452.

## Reproduction without measurement

From repository root with the existing analysis dependencies:

    python -m wu_certified.plan
    python -m pytest -q wu_certified
    python -m wu_certified.release --verify
    python -m wu_certified.present --verify

The [plan](results/plan_v1) binds the grid and both clocks. The
[technical logs](results/measured_v1/raw) exclude source media and raw poses.
The [audit](results/measured_v1/audit) preserves exact rational clocks.
The second reduction reads browser event arrays and receipts rather than
segment end fields and independently evaluates service in rational seconds.
The [presentation](results/presentation_v1) additionally summarizes the
geometric crossing times and formats the table after measurement. Windows
and WSL reproduce the same audit SHA-256
`005a60ae52b351582c59e1bcbb884586ea35ffcecdcc81f66f079d35c3ca6dc4`;
this is one Windows acquisition, not a second Linux playback experiment.

## Acquisition boundary

This is not part of normal verification. The historical run used private
Wu v2 media, the exact runtime in the registration, Chromium 151.0.7922.34,
and the environment variables PLAYER_BROWSER, PLAYWRIGHT_MODULE and WU_PYTHON
as in the earlier harness. The launcher took an explicit activation digest,
private media root and new output directory outside the repository:

    node wu_certified/measure.cjs REGISTRATION_SHA256 PRIVATE_MEDIA NEW_DIRECTORY

The batch does not resume or overwrite. A Windows PowerShell wrapper was
blocked by local script policy before launch; the existing other PowerShell
runtime ran that wrapper without changing security settings. There was
only one measurement attempt. In a clean release workspace without existing
measured or presentation outputs, export using
`python -m wu_certified.release --raw NEW_DIRECTORY` followed by
`python -m wu_certified.present`. A different environment or attempt needs a
separate version, not a replacement of these results. The verifier deliberately
pins the published measurements.
