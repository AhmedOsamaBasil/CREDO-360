# Temporal reference sensitivity on the exposed Wu census

Secondary, post hoc sensitivity; not a replacement for the registered primary,
a fresh holdout or a new playback campaign. Baseline: 524a6cdfb09f815a3c35a91690eb40f662d4026b.
Fix this specification before inspecting aligned quality. No encoder or new
inputs. Retain all 16 registrations and their exclusions, all ten eligible
clips, six rungs, 60 one-second bins, 452 directed pairs, both overhead
variants and both accounting resolutions. Four primary pixel-phase controls
(e1v03, e2v03, e2v07, e2v08) must remain unchanged. No tuning or replacements.

## Single intervention

For nonnegative decoded source presentation times t_i relative to a zero
origin, R(x)=floor(x+1/2). In bin k=0,...,59 the primary direct fps=1
sampler retains the last i with R(t_i)<=k. The corresponding rendition
sample at 30 fps has index j=30k+14 (not 30k+15). Use the last source
i with R(30 t_i)<=j, by applying fps=30,fps=1 to the original BEFORE the
same Lanczos 960x480 grayscale measurement conversion. This simulates the
encoder time grid only, not its spatial filter. See FFmpeg's
[fps documentation](https://ffmpeg.org/ffmpeg-filters.html#fps) and
[8.0 implementation](https://ffmpeg.org/doxygen/8.0/vf__fps_8c_source.html).
Keep original pose times, tiles, weights, rounding, bytes, episode, loss
definition, deadlines, floors, cadence, reserve and action set fixed.
Do not infer timestamp equality from identical pixels or claim display sync.

Validate media/runtime hashes, decoded source PTS and all rendition grids.
Independently select the union of the predicted source frame indices by
decode order and compare pixels against BOTH filter chains. Check that each
original map is reproduced exactly from the very same decoded renditions.
Check parent and child aligned labels via independent scalar pose replay.
Report index changes, time shifts and measured pixel changes separately.
Stop on mismatch; preserve failures. Only derived maps, labels, lineage,
digests, decisions and reductions may be released, never video or raw poses.

## Paired endpoints (no outcome selection)

1. Count altered labels, entry debts and same-rung recovery floor comparisons
   at both resolutions. Report debt magnitude and clip-level breakdowns.
2. Re-evaluate the existing finite catalogue from aligned entry observations
   and sender maps. Pair by clip, directed identities and overhead. Report
   both directions of transitions for geometric strong rejection, convex
   rejection, geometry-only increment, universal-promise screens including
   Bellman, known-trace feasibility, admissions and entry-planned controls.
   Keep zero-debt cases explicitly separate if present. No policy expansion.
3. Separately rescore the same 360 main and six perturbation records with
   aligned labels on the ORIGINAL paths and saved completion clocks. Report
   resource-protected half-debt, floor violations and measured-minus-ideal
   credit at both resolutions. No counterfactual timing for new decisions.

Descriptive census only, no independent-observation tests. Report stability
and changes separately for each claim, including masks of offsetting changes;
no generalization to population risk, subjective quality or operational benefit.
An unchanged admission count does not imply unchanged debts or diagnoses.
