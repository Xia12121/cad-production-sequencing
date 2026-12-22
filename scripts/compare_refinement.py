"""Compare both dispatch policies on the same 100 orders before and after local STEP repair."""

import argparse
import csv
import json
from pathlib import Path

if __package__:
    from .simulate_schedule import DATA, FABRICATION, clock, schedule, write_csv
else:
    from simulate_schedule import DATA, FABRICATION, clock, schedule, write_csv

RECORDED = DATA.parent / "refinement100"


def read_parts(path):
    with path.open(encoding="utf-8", newline="") as f:
        rows = list(csv.DictReader(f))
    result = {r["part"]: r for r in rows}
    if len(rows) != len(result) or not rows:
        raise ValueError(f"Empty or duplicate parts in {path}")
    return result


def inputs(cad):
    """Accept only a complete, verified comparison for this specific controlled experiment."""
    report = json.loads((cad / "report.json").read_text(encoding="utf-8"))
    before, after = (read_parts(cad / f"{key}.csv") for key in ("before", "after"))
    changes = {change["part"]: change for change in report["changes"]}
    if len(changes) != len(report["changes"]) or not changes or report.get("reviews"):
        raise ValueError("Expected verified changes with no outstanding reviews")
    if before.keys() != after.keys() or after != read_parts(DATA / "parts.csv"):
        raise ValueError("Order, part or batch mismatch against the original 100-design fixture")
    if {part for part in after if before[part] != after[part]} != changes.keys():
        raise ValueError("Assignments changed outside the recorded repairs")
    for part, record in changes.items():
        old, new = before[part], after[part]
        peer = after.get(record["reference_part"])
        if not (
            record["verified"] is True
            and record["order"] == old["order"] == new["order"]
            and old["role"] == new["role"] == "Body"
            and not old["batch"] and new["batch"]
            and old["shape"] != new["shape"]
            and peer and peer["order"] != new["order"]
            and peer["batch"] == new["batch"] and peer["shape"] == new["shape"]
            and peer["part"] not in changes
            and abs(record["after_mm"] - record["target_mm"]) <= record["tolerance_mm"]
        ):
            raise ValueError(f"Unverified repair or incompatible reference for {part}")
    return {"before": before.values(), "after": after.values()}, changes


def metrics(jobs):
    body = [job for job in jobs if job.station == "Body"]
    done = [job.finish for job in jobs if job.station == "Assembly and inspection"]
    return {
        "fabrication_jobs": sum(job.station in FABRICATION for job in jobs),
        "setups": sum(job.setup > 0 for job in jobs),
        "body_setups": sum(job.setup > 0 for job in body),
        "body_setup_min": sum(job.setup for job in body),
        "body_run_min": sum(job.unit * len(job.parts) for job in body),
        "first_complete": clock(min(done)),
        "last_complete": clock(max(done)),
        "elapsed_min": max(done),
    }


def order_trace(jobs):
    bodies = {order: job for job in jobs if job.station == "Body" for order in job.orders}
    done = {j.task: j.finish for j in jobs if j.station == "Assembly and inspection"}
    return {order: (body, done[order]) for order, body in bodies.items()}


def compare(cad, out):
    states, changes = inputs(cad)
    summary = {"simulation_only": True, "before_is_hypothetical": True,
               "verified_repairs": len(changes), "scenarios": {}, "minutes_saved_by_refinement": {}}
    traces = {}
    for state, parts in states.items():
        folder = out / state
        folder.mkdir(exist_ok=True, parents=True)
        results = summary["scenarios"][state] = {}
        for mode in ("individual", "batched"):
            jobs = schedule(parts, batched=mode == "batched")
            write_csv(folder / f"{mode}.csv", jobs)
            results[mode] = metrics(jobs)
            if mode == "batched":
                traces[state] = order_trace(jobs)
    for mode in ("individual", "batched"):
        old, new = (summary["scenarios"][s][mode] for s in states)
        summary["minutes_saved_by_refinement"][mode] = old["elapsed_min"] - new["elapsed_min"]
    changed = {c["order"]: part for part, c in changes.items()}
    deltas = []
    with (out / "orders.csv").open("w", encoding="utf-8", newline="") as f:
        writer = csv.writer(f, lineterminator="\n")
        writer.writerow(["order", "repaired_part", "body_job_before", "body_job_after",
                         "body_ready_before", "body_ready_after", "finish_before",
                         "finish_after", "minutes_earlier"])
        for order in sorted(traces["before"]):
            (a, finish_a), (b, finish_b) = (traces[s][order] for s in states)
            deltas.append(finish_a - finish_b)
            writer.writerow([order, changed.get(order, ""), a.task, b.task,
                             clock(a.finish), clock(b.finish), clock(finish_a), clock(finish_b),
                             finish_a - finish_b])
    summary["batched_order_completions"] = {
        "earlier": sum(d > 0 for d in deltas),
        "unchanged": deltas.count(0),
        "later": sum(d < 0 for d in deltas),
    }
    (out / "comparison.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    return summary


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=Path("runs/refinement100"))
    parser.add_argument("--cad", type=Path, default=RECORDED / "cad", help="Use a saved CAD run")
    args = parser.parse_args()
    result = compare(args.cad, args.out)
    for state, scenarios in result["scenarios"].items():
        for policy, row in scenarios.items():
            print(f"{state:6}  {policy:10}  {row['fabrication_jobs']:3} fabrication jobs  "
                  f"{row['body_setups']:2} body setups  last order {row['last_complete']}")
    print("Minutes saved at fixed dispatch policy:", result["minutes_saved_by_refinement"])


if __name__ == "__main__":
    main()
