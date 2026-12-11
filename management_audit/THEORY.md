# Fixed-release policy scope and elementary upper bounds

Let recovery parents be t=2,...,5, each of duration d_t=10 seconds. Each paired
request commits whole-parent rungs a,b in {2,3,4,5} before observing any quality
sample of that parent. Request releases obey

    h_2 >= 0,
    h_(t+1) >= max(h_t + 10, A_(t,0), A_(t,1)).

Both initial recovery buffers are empty. Equal sharing followed by residual
full service at 150,000 payload bytes/second gives

    A_(t,0) = h_t + 0.13 + min(2*b_(t,a), b_(t,a)+b_(t,b))/150000.

Completion follows the already specified max/add playback recurrence, with
an allowed per-parent execution realization eta>=0. These are restrictions
of the analyzed policy/service class. An earlier pipelined release is not a
nonnegative wait in this class. Neither a byte cap nor whole-parent commitment
alone implies the ten-second release spacing. Actual arbitrary ABR players
are not covered unless they obey this entire information/release/service model.

Let delta_(t,a) be the signed native-quality gain obtained by the existing
action-conditioned geometric response. It is recomputed from separately
rounded reference and selected qualities on the SAME adversarial mask sequence.
For every deterministic policy that commits before current-parent observations,
that response constructs one admissible future for that policy. This is a
counterexample to a universal promise, not an empirical model of head motion.

## Three nested independent-parent bounds

Define A_t^cap as all rung pairs with b_(t,a)+b_(t,b)<=1,500,000 bytes. Define

    ell_(t,a,b)^eta = 10*(t-2) + 0.13
                     + min(2*b_(t,a), b_(t,a)+b_(t,b))/150000 + 10 + eta,
    A_t^eta = {(a,b) in A_t^cap: ell_(t,a,b)^eta <= 40}.

The local optimistic finish ell is a LOWER bound on actual finish: the release
cadence implies h_t>=10*(t-2), and dropping prior playback delays can only make
completion earlier. Therefore any action actually credited by the deadline
belongs to A_t^eta. Empty maxima below are zero:

    B_0   = sum_t d_t max(0, max_a delta_(t,a)),
    B_cap = sum_t d_t max(0, max_(a,b in A_t^cap) delta_(t,a)),
    B_eta = sum_t d_t max(0, max_(a,b in A_t^eta) delta_(t,a)).

The sums independently choose the best action per parent; they ignore cumulative
reserve coupling, both quality floors and all preceding-playback delay. If V_eta
is the published coupled Bellman value against the same response, then

    sup_pi inf_omega C(pi,omega) <= min(D,V_eta)
                                <= min(D,B_eta)
                                <= min(D,B_cap)
                                <= min(D,B_0).

Proof: Fix a deterministic policy and construct its admissible adverse future
in commitment order. Each earned parent reward is bounded by that parent's
independent maximum, because its executed pair is byte-feasible and on time.
Relaxing cross-parent reserve, previous-playback state and floors cannot reduce
the resulting upper bound. Sum over parents and cap at D. The same argument
applies to every action path considered by V_eta, establishing nesting.
Taking the worst admissible future and then the supremum over policies gives
the first bound. The unrestricted future class is essential: earlier feedback
does not exclude a later adverse mask. No assumption of statistical independence
of actual human motion is made.

Consequently, 2*B_eta<D excludes a universal half-debt promise. If the test fails,
no admission follows. It is not an exact minimax value. The earlier geometric
strong upper U_all has different quantifiers: 2*U_all<D excludes the target
even for the most favorable future, with timing and floors removed. Strong
all-futures impossibility is a stronger conclusion, not a weaker one; its
sufficient test may classify fewer cases.

Computing B_eta from already available response rates examines four parents
times sixteen rung pairs (64 candidate checks) per execution mode. This count
EXCLUDES mask enumeration/native-response preparation and the separate strong
certificate optimization. It is not an end-to-end runtime or deployment claim.

## Management meaning without hindsight leakage

1. Validate source eligibility, the declared metric and service/release model.
   Preserve reference-infeasible and zero-debt outcomes separately.
2. Retain a sufficient conditional admission certificate if one exists.
3. A strong geometric impossibility certificate means the fixed target cannot
   be repaired by better prediction or lower latency alone, keeping the same
   four media parents, catalogue, target and resource constraints. Consider a
   different commitment only as a separately authorized design, not a promise
   that more resources will necessarily solve it.
4. Otherwise, if B_eta is below the target, withhold only the universal recovery
   promise. Do not infer that every particular future must fail.
5. Otherwise abstain or consult the coupled bound; a loose upper bound above
   target is not evidence of feasible service.

Every outcome retains base streaming. The existing future-known oracle is used
only afterward to annotate the diagnostic on saved data, never in those five
steps. The case study measures classification coverage and agreement, not cost
savings, user benefit, or a newly deployed admission service.

## Related-method boundary

Quality-aware admission and deficit prioritization predate this audit:
[Chen et al., JSTSP 2015](https://doi.org/10.1109/JSTSP.2014.2337277).
Deadline-safe video admission and existing-client protection also appear in
[El Marai et al., GLOBECOM 2019](https://doi.org/10.1109/GLOBECOM38437.2019.9013633).
Its deterministic-network-calculus formulation does not specify this past-loss
repayment contract, but those individual ideas are not new here. Generic robust
dynamic programming is likewise established. The present contribution is a
contract-specific, source-bound comparison and diagnostic interpretation, not
a new general Bellman theorem or a superior streaming controller.
