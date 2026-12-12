"""Post hoc comparison of offers, reservations and application timestamps.

Consumes the published grid, capacity steps, plans and complete event logs.
No acquisition, fitted parameters, changes to admission, or new path search.
"""
import argparse
from collections import Counter, defaultdict
from fractions import Fraction as F
import gzip
from hashlib import sha256
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
OUT = HERE / "results" / "comparison_v1"
BASE = "ed7b5d4337146f20b42ecd3f85ead7ae6688e1dd"
CERT = "wu_certified/results/"
UW = "wu_underwriting/results/"
PINS = {
    CERT + "plan_v1/cases.json.gz": "ec5dae191554eaba443bbed0c3f16659aa206be5dc63232b83aa1f1bc3aa2061",
    CERT + "measured_v1/manifest.json": "17142d7933f9c74e148be289e110911441be14c0c306cb8072669aaade2c3a11",
    UW + "capacity_v1/capacity.json": "d2ee6c30771167115c57d0a91b3f3ec1632c46eca3185c87d4498387590caa75",
    UW + "event_grid_v1/grid.json.gz": "c86a080c7a2951403aeedc5e094393ba5b3b2c9d9ae78e06f93cb914d9c1ba75",
}
MODE = "conditional_half_second"
REFS = ("primary", "aligned")
HZ = 150000
SLOT = 10 * HZ
SETUP = 19500
H = 40 * HZ


def require(ok, message):
    if not ok:
        raise ValueError(message)


def read(name, digest):
    data = (ROOT / name).read_bytes()
    require(sha256(data).hexdigest() == digest, f"Changed input: {name}")
    if name.endswith(".gz"):
        data = gzip.decompress(data)
    return json.loads(data, parse_float=F)


def fixed_menu(clips):
    """Last geometric step per clip, selected without debt or observed poses."""
    menu = {}
    for clip in clips:
        if not clip["eligible"]:
            continue
        clocks = clip["modes"][MODE]
        final = []
        for name in REFS:
            steps = clocks[name]["curves"]["geometry"]
            require(all(a["credit"] < b["credit"] and a["extra"] < b["extra"]
                        for a, b in zip(steps, steps[1:])), "Unordered curve")
            final.append(steps[-1])
        p, a = final
        require((p["path"], p["extra"]) == (a["path"], a["extra"]),
                "The two final steps do not provide one common path")
        menu[clip["clip"]] = dict(path=p["path"], cost=p["extra"],
                                   ceiling=[2 * r["credit"] for r in final])
    return menu


def fixed_accept(debts, step):
    return all(0 < d <= maximum for d, maximum in zip(debts, step["ceiling"], strict=True))


def classify(row):
    """Refuting one path alone never proves that no policy can succeed."""
    decision = row["evaluation"]
    point, chosen = decision["point"], decision["geometry"]
    if not point:
        return "no_offer"
    if chosen and point["path"] == chosen["path"]:
        require(all(point["response_pass"]) and point["extra"] == chosen["extra"],
                "Conflicting outcomes for one path")
        return "same"
    if not all(point["response_pass"]):
        if chosen:
            return "repair"
        if row["status"] == "no_universal_promise" and None in row["necessary"]:
            return "withhold"
    return "unresolved"


def compare(entries, menu):
    counts = Counter()
    patterns = Counter()
    offers = []
    prices = Counter()
    costs = Counter()
    admits = {}
    seen = set()
    for row in entries:
        if row["mode"] != MODE:
            continue
        pattern, clip = row["pattern"], row["clip"]
        key = ":".join(row[k] for k in ("clip", "recipient", "peer"))
        require((pattern, key) not in seen, "Repeated key within history")
        seen.add((pattern, key))
        patterns[pattern] += 1
        fixed = menu[clip]
        yes = fixed_accept(row["debts"], fixed)
        geo = row["evaluation"]["geometry"]
        require(yes == (row["status"] == "admit") == bool(geo), "Admission mismatch")
        if yes:
            require(pattern == "12" and geo["extra"] == max(row["necessary"])
                    and geo["extra"] <= fixed["cost"], "Inconsistent cost")
            admits[key] = row
            costs[clip, fixed["cost"], geo["extra"]] += 1
        if pattern != "12":
            continue
        group = classify(row)
        counts[group] += 1
        point = row["evaluation"]["point"]
        if point:
            offers.append(dict(key=key, group=group, forecast=point["extra"],
                               minimum=geo["extra"] if geo else None,
                               recorded=all(point["observed_pass"])))
        if group == "repair":
            require(all(point["observed_pass"]) and geo["extra"] > point["extra"]
                    and not row["evaluation"]["single"], "Unexpected repair")
            prices[clip, point["extra"], geo["extra"]] += 1
    require(patterns == {a+b: 452 for a in "012" for b in "012"}, "History coverage")
    require(not counts["unresolved"] and len(admits) == 98, "Unclassified cases")
    fixed_sum = sum(n * b for (_, b, _), n in costs.items())
    minimum = sum(n * b for (_, _, b), n in costs.items())
    report = dict(matches=len(seen), history12=dict(sorted(counts.items())),
                  total_fixed=fixed_sum, total_minimum=minimum,
                  difference=fixed_sum-minimum, fraction=str(F(fixed_sum-minimum, fixed_sum)),
                  by_clip=[[c, b, m, n] for (c, b, m), n in sorted(costs.items())],
                  repairs=[[c, b, m, n] for (c, b, m), n in sorted(prices.items())],
                  premium=sum(n * (m-b) for (_, b, m), n in prices.items()))
    return report, offers, admits



def crossing(ledgers, field):
    """First parent by which both reference-specific thresholds are met."""
    indices = []
    for ref in REFS:
        book = ledgers[ref]
        total = 0
        require(book["loss"] > 0 and len(book[field]) == 4, "Bad debt or timeline")
        for i, gain in enumerate(book[field]):
            total += gain
            if 2 * total >= book["loss"]:
                indices.append(i)
                break
        else:
            raise ValueError("Missing crossing")
    return max(indices)


def timeline(events, kind):
    selected = [e for e in events if e["type"] == kind]
    times = {(e["j"], e["u"]): F(e["at"]) * 150 for e in selected}
    require(len(selected) == 8 and set(times) == {(i, u) for i in range(4) for u in range(2)},
            f"Missing or duplicated {kind}")
    return times


def interval(values):
    # Preserve decimal timestamps exactly. Display units are milliseconds.
    return dict(n=len(values), positive=sum(x > 0 for x in values),
                min_ms=str(F(min(values), 150)), max_ms=str(F(max(values), 150)))


def timing(case, raw):
    require(raw["key"] == case["key"] and raw["status"] == "completed", "Session mismatch")
    browser = raw["browser"]
    req, rc, ready, end = (timeline(browser["events"], k) for k in
                           ("request", "receipt", "verified_receipt", "ended"))
    records = browser["receipts"]
    files = {(r["j"], r["u"]): r for r in records}
    require(len(files) == len(records) == 8, "Receipt count")
    origin = min(req.values())
    start = 0
    prev = [0, 0]
    release = []
    series = defaultdict(list)
    spent = 0
    for j, unit in enumerate(case["units"]):
        h = min(req[j, u] for u in range(2))
        if j:
            require(h >= max(release[-1]+SLOT, ready[j-1, 0], ready[j-1, 1]), "Early release")
        release.append(h)
        series["release_lag"].append(h-origin-start)
        pair = sum(files[j, u]["bytes"] for u in range(2))
        require(pair <= 1500000, "Payload cap")
        spent += max(0, pair - sum(unit["baseline_bytes"]))
        for u in range(2):
            k = (j, u)
            rec, planned = files[k], unit["files"][u]
            require(all(rec[name] == planned[name] for name in ("bytes", "sha256")),
                    "Wrong file")
            require([rec[name]*150 for name in ("request", "receipt", "ready")] ==
                    [req[k], rc[k], ready[k]] and req[k] <= rc[k] <= ready[k] <= end[k],
                    "Receipt events disagree")
            offset = SETUP + min(2 * rec["bytes"], pair)
            nominal = origin + start + offset
            prior = end[j-1, u] if j else origin
            prev[u] = max(prev[u], start + offset) + SLOT + HZ//2
            require(prev[u] == case["ends"][j][u] and
                    end[k] == 150 * browser["segments"][u][j]["ended"], "Clock mismatch")
            series["receipt_after_pair"].append(rc[k] - h - offset)
            series["receipt_after_request"].append(rc[k] - req[k] - offset)
            series["receipt_vs_nominal"].append(rc[k] - nominal)
            series["ready_vs_nominal"].append(ready[k] - nominal)
            series["local_residual"].append(end[k] - max(prior, nominal) - SLOT)
            series["end_slack"].append(origin + prev[u] - end[k])
        start += max(SLOT, SETUP + pair)
    require(spent == case["resource"]["extra_bytes"], "Reservation mismatch")
    ledgers = case["ledgers"]
    a, b = (crossing(ledgers, field) for field in ("gains", "geometric"))
    trace, geom = end[a, 0]-origin, end[b, 0]-origin
    model = case["ends"][b][0]
    require(trace <= geom <= model <= H and min(series["end_slack"]) >= 0,
            "Not a verified strict execution")
    result = dict(key=case["key"], cost=spent, trace_parent=a+1, geometric_parent=b+1,
                  trace_s=str(F(trace, HZ)), geometric_s=str(F(geom, HZ)),
                  model_s=str(F(model, HZ)), intervals={k: interval(v) for k, v in series.items()})
    return result, series


def summarize(rows, series):
    latest = {name: max(F(row[name]) for row in rows)
              for name in ("trace_s", "geometric_s", "model_s")}
    return dict(n=len(rows), latest_s={k: str(v) for k, v in latest.items()},
                margins_s={k: str(40-v) for k, v in latest.items()},
                later_parent=sum(r["geometric_parent"] > r["trace_parent"] for r in rows),
                intervals={k: interval(v) for k, v in series.items()})


def assemble():
    cases, manifest, capacity, grid = (read(k, v) for k, v in PINS.items())
    menu = fixed_menu(capacity["clips"])
    decisions, offers, admitted = compare(grid, menu)
    require(len(cases) == len(admitted) and {c["key"] for c in cases} == set(admitted),
            "Coverage drift")
    rows = []
    totals = defaultdict(list)
    for i, case in enumerate(cases):
        decision = admitted[case["key"]]["evaluation"]["geometry"]
        require(case["path"] == decision["path"] and
                case["resource"]["extra_bytes"] == decision["extra"], "Selection drift")
        name = f"session_{i:03}.json.gz"
        raw = read(CERT + "measured_v1/raw/" + name, manifest["raw"][name])
        require(raw["index"] == i, "Wrong order")
        row, series = timing(case, raw)
        rows.append(row)
        for k, values in series.items():
            totals[k].extend(values)
    summary = dict(base=BASE, inputs=PINS, method=sha256(Path(__file__).read_bytes()).hexdigest(),
                   decisions=decisions, timing=summarize(rows, totals),
                   peer_at_reference=sum(all(b == 2 for _, b in c["path"]) for c in cases),
                   identical_ledgers=sum(c["ledgers"]["primary"] == c["ledgers"]["aligned"]
                                         for c in cases))
    return dict(summary=summary, fixed=menu, offers=offers, executions=rows)



def latex(summary):
    d, t = summary["decisions"], summary["timing"]
    counts = d["history12"]
    values = {
        "OffersSame": counts["same"], "OffersRepair": counts["repair"],
        "OffersDecline": counts["withhold"], "RepairPremium": f'{d["premium"]:,}',
        "FixedBudget": f'{d["total_fixed"]:,}', "SizedBudget": f'{d["total_minimum"]:,}',
        "BudgetDelta": f'{d["difference"]:,}', "BudgetPercent": f'{100*float(F(d["fraction"])):.2f}',
    }
    for name, key in (("Trace", "trace_s"), ("Geom", "geometric_s"), ("Model", "model_s")):
        values[name+"Latest"] = f'{float(F(t["latest_s"][key])):.3f}'
        values[name+"Margin"] = f'{float(F(t["margins_s"][key])):.3f}'
    for name, key in (("Receipt", "receipt_after_pair"), ("Local", "local_residual")):
        for bound in ("min", "max"):
            x = F(t["intervals"][key][bound+"_ms"])
            values[name+bound.title()] = f"{float(x):.3f}"
    return "".join("\\newcommand{\\" + k + "}{" + str(v) + "}\n" for k, v in values.items())


def outputs():
    report = assemble()
    data = {k+".json": (json.dumps(v, indent=2, sort_keys=True)+"\n").encode()
            for k, v in report.items()}
    data["assurance_values.tex"] = latex(report["summary"]).encode()
    return data


def publish(data, folder, verify):
    if verify:
        require({p.name for p in folder.iterdir()} == set(data), "Different file set")
        for name, content in data.items():
            require((folder/name).read_bytes() == content, f"Changed result: {name}")
    else:
        folder.mkdir(parents=True, exist_ok=False)
        for name, content in data.items():
            with (folder/name).open("xb") as f:
                f.write(content)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    action = parser.add_mutually_exclusive_group(required=True)
    action.add_argument("--verify", action="store_true")
    action.add_argument("--build", action="store_true")
    args = parser.parse_args()
    artifacts = outputs()
    publish(artifacts, OUT, args.verify)
    print(sha256(artifacts["summary.json"]).hexdigest(), "verified" if args.verify else "built")
