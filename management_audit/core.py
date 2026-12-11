"""Integer-only relaxed bounds; no future recorded trajectory is an input.

The response rates are the published admissible geometric adversary, not an
observed viewer forecast. These are upper bounds on a universal promise, not
strong all-futures impossibility certificates or admission controllers.
"""

TICKS = 150000
CAP = 1500000
SLOT = 10 * TICKS
SETUP = 19500
DEADLINE = 40 * TICKS
RUNGS = tuple(range(2, 6))
MODES = {"conditional_half_second": 75000, "ideal": 0}


def integer(value, name, minimum=None):
    if type(value) is not int or (minimum is not None and value < minimum):
        raise ValueError(f"Invalid integer {name}")
    return value


def validate(costs, durations, response, eta):
    integer(eta, "execution allowance", 0)
    if len(costs) != 6 or len(response) != 6 or len(durations) != 6:
        raise ValueError("Six registered parents required")
    for t in range(6):
        if len(costs[t]) != 6 or len(response[t]) != 6:
            raise ValueError("Six representations required")
        integer(durations[t], "duration", 1)
        if durations[t] != SLOT:
            raise ValueError("This comparator uses the fixed ten-second-parent contract")
        for r in range(6):
            integer(costs[t][r], "full file bytes", 1)
            integer(response[t][r], "native response")
        if response[t][2] != 0:
            raise ValueError("Reference response must be exactly zero")


def relaxed_bounds(costs, durations, response, eta):
    """Independent-parent maxima with increasingly restrictive action filters.

All variants ignore the cumulative reserve, both quality floors and earlier
playback delays. The last also excludes pairs whose optimistic earliest
completion violates the deadline. That screen requires the fixed request
cadence h[t] >= (t-2)*SLOT and empty initial recovery buffers.
"""
    validate(costs, durations, response, eta)
    totals = {name: 0 for name in ("unconstrained", "parent_cap", "parent_cap_and_cadence")}
    stages = []
    for t in range(2, 6):
        feasible = []
        timely = []
        candidates = []
        for a in RUNGS:
            for b in RUNGS:
                total = costs[t][a] + costs[t][b]
                earliest = (t-2)*SLOT + SETUP + min(2*costs[t][a], total) + durations[t] + eta
                cap_ok = total <= CAP
                if cap_ok:
                    feasible.append(a)
                    if earliest <= DEADLINE:
                        timely.append(a)
                candidates.append({"rungs": [a, b], "bytes": total, "cap_ok": cap_ok,
                                   "optimistic_recipient_end_ticks": earliest,
                                   "deadline_ok": earliest <= DEADLINE})
        selected = {"unconstrained": RUNGS, "parent_cap": feasible,
                    "parent_cap_and_cadence": timely}
        gains = {name: durations[t] * max([0] + [response[t][a] for a in rungs])
                 for name, rungs in selected.items()}
        for name, value in gains.items():
            totals[name] += value
        stages.append({"parent": t, "gains": gains, "candidates": candidates})
    if not 0 <= totals["parent_cap_and_cadence"] <= totals["parent_cap"] <= totals["unconstrained"]:
        raise AssertionError("Relaxed-bound nesting failed")
    return {"bounds": totals, "stages": stages}


def rules_out(upper, debt):
    integer(upper, "upper bound", 0)
    integer(debt, "initial debt", 0)
    return debt > 0 and 2 * upper < debt


def triage(debt, geometric_status, cadence_upper):
    """Causal management classification: no recorded future/oracle argument.

Declining a compensation guarantee never authorizes denying base streaming.
The resource and measurement model must already have been validated upstream.
"""
    integer(debt, "initial debt", 0)
    integer(cadence_upper, "upper bound", 0)
    if geometric_status not in ("admit", "impossible", "abstain"):
        raise ValueError("Positive-debt certificate disposition required")
    if debt == 0:
        return "no_event"
    excluded = rules_out(cadence_upper, debt)
    if geometric_status == "admit":
        if excluded:
            raise ValueError("Admission contradicts an admissible-response upper bound")
        return "conditional_admission"
    if geometric_status == "impossible":
        return "decline_fixed_target"
    if excluded:
        return "withhold_universal_promise"
    return "unresolved"


ACTION_MEANINGS = {
    "decline_fixed_target": {
        "commitment": "Do not issue the fixed compensation promise; retain base streaming.",
        "diagnosis": "Even favorable viewports and removal of timing/floor restrictions cannot meet this target with the fixed catalogue and resource limits.",
        "implication": "Prediction or latency improvement alone cannot repair the same four-parent target; a separately justified catalogue, resource or target change would be necessary, not sufficient."},
    "withhold_universal_promise": {
        "commitment": "Do not issue a universal promise under this future class and request-release rule; retain base streaming.",
        "diagnosis": "A universal promise is ruled out, but strong all-futures impossibility was not certified.",
        "implication": "Do not label this target physically impossible. Best effort or a separately justified information/service contract is a different commitment, not an automatic admission."},
    "conditional_admission": {
        "commitment": "A sufficient certificate exists conditional on the stated quality and service model.",
        "diagnosis": "Model assumptions still need operational validation.",
        "implication": "This is not an unconditional deployment guarantee."},
    "unresolved": {
        "commitment": "No decision follows from the elementary upper bound alone.",
        "diagnosis": "Failure to exclude a promise does not certify it.",
        "implication": "Retain abstention or consult a stronger analysis; do not infer admission."},
    "no_event": {
        "commitment": "No positive past deficit to repay.",
        "diagnosis": "Not a recovery success.",
        "implication": "Retain the separate no-event disposition."}}
