# Timing sensitivity of the Wu reference

[Protocol](PROTOCOL.md) and measurement code published at e48809e before
aligned measurement; downstream comparison at cffdd22 before evaluating the
paired outcomes. This is post hoc analysis of the same exposed catalogue,
not a second media or browser campaign. The primary remains unchanged.

## Reproduce from this repository root

Use the existing project environment (Python and NumPy); no media, player or
GPU is needed to verify the saved sensitivity. The full recomputation repeats
the finite searches, checking every non-witness field, then repeats paired
reductions and playback scoring. Omit --recompute for the latter checks alone.

    python -m unittest wu_alignment.test_measure wu_alignment.test_analysis wu_alignment.test_results
    python -m wu_alignment.analysis --verify --recompute
    python -m wu_alignment.present --verify

For independent regeneration with lawful access to the *same* original MP4s,
vr-dataset.zip and the existing v2 rendition tree (not distributed here),
use the v2 FFmpeg/FFprobe binary hashes, Python 3.14.4 and NumPy 2.3.5.
Supply new empty destinations that do not already exist:

    python -m wu_alignment.measure --originals SOURCE_DIR --renditions V2_ATTEMPT_DIR --output NEW_MEDIA_DIR
    python -m wu_alignment.analysis --media NEW_MEDIA_DIR --output NEW_ANALYSIS_DIR

Compare canonical evidence to the saved version on the corresponding platform.
The Windows analytical output is primary for this sensitivity. Linux recompute
differs on four extremum witness IDs (one e1v05, three e2v01); the independent
extremum checks pass and all remaining fields agree. This is not byte identity.
The media reduction itself ran under Linux. No new video encoding or playback.

## What changed

Of 600 one-second bins, 156 select one frame earlier (3003/90000 s), 26
on each of six affected sources. Only 155 gray images change: one e1v06
index shift gives identical pixels. All four negative-control clips retain
their labels and decisions. All original tile maps reproduce exactly;
independent aligned aggregation agrees on all 97,632 integer cells.
6,264/16,272 parent and 21,930/81,360 child labels change. Across recovery
rungs 3–5 versus reference rung 2, floor violations resolve/appear in
74/9 of 5,424 parent and 373/145 of 27,120 child comparisons.

Debt changes in 262/452 cases (211 higher, 51 lower). The pooled median
absolute relative change is 0.0089%, but the largest increase is 62.06%.
Do not infer invariance from the median. In both overhead modes:

- Strong geometric rejections rise 328 to 331 (+3 e2v06), convex rejections
  fall 272 to 270 (−2 e2v01), so the geometric increment rises 56 to 61.
  The other 121 lack a universal promise, not proof of impossibility on every
  future. The same 50 pairs have future-known opportunities. No admissions.
- Independent exclusions are 403/452/452 without filters, with the cap and
  with local timing respectively (primary 403/440/452). All twelve new
  cap-only exclusions are e1v05. There the cap upper stays 21,829,095,000,000
  micro-MSE ticks; the smallest debt rises from 37,680,523,500,000 to
  47,105,905,500,000, crossing twice that upper. Bellman still excludes all.
- Nash and max-min each change 28 proposed paths (27 e1v01, one e1v05).
  The executed paths after the entry gate do not change. Neither promises
  nor fulfilled counts for the point, greedy, Nash and max-min rules change.

## Same paths, same clocks, different ledger

We rescore saved request-aligned ended events, not simulated times for
reselected paths. Original-parent measured-minus-matching-ideal differences
remain zero on all 360 main executions, although 216 capped credits change
between references. The three late-recipient controls still lose parent
credit and the three background controls still tie. The secondary account
has six nonzero main differences under either reference.

Parent resource-protected successes rise 36 to 48. The 12 gains are four
two-second Nash/max-min and startup configurations repeated three times on
the first e1v05 pair. Its peer's first parent margin moves from −0.491472
to +5.931529 MSE units. Both references repay half on those paths. The
aligned child ledger still counts two recipient and three peer breaches on
each; child-account protected successes remain 24. These are ungated
executions, not twelve independent users or new admissions. Whole-parent
ideal third completion on that path is 40.076 s; two-second delivery finishes
that parent at 33.502 or 33.654 s ideally. Child transfer clocks are outside
the whole-parent proof and oracle. The explanatory case is retrospective.

[Evidence](results/sensitivity_v1/analysis/evidence.json) binds the temporal
lineage, aligned search, pair and session ledgers. See also the
[paired table](results/sensitivity_v1/presentation/alignment_rows.tex) and
[fixed-path detail](results/sensitivity_v1/presentation/focus.json).
These outcomes qualify the original reference, not the pose convention,
perceptual validity, service guarantees in deployment or population risk.
