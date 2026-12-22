"""Audit occurrence coverage, cross-order links and arithmetic without another API request."""

import argparse
import hashlib
import json
from collections import Counter, defaultdict
from pathlib import Path


def require(value, message):
    if not value:
        raise ValueError(message)


def check(folder, source=None):
    def load(name):
        return json.loads((folder / name).read_text(encoding="utf-8"))

    result, meta, original = load("plan.json"), load("status.json"), load("evidence.json")
    require(meta["status"] == "advisory" and meta["production_release"] is False, "Wrong status")
    require(result["orders"] == original["orders"], "Order records changed")
    qty = {o["id"]: o["qty"] for o in result["orders"]}
    parts = {p["id"]: p for p in result["parts"]}
    require(len(qty) == meta["orders"] == len(result["orders"]), "Duplicate or missing orders")
    require(
        len(parts) == meta["parts"] == len(original["parts"]) == len(result["parts"]), "Missing parts"
    )
    require({p["order"] for p in parts.values()} == qty.keys(), "Empty order")
    for p in original["parts"]:
        require(p.items() <= parts[p["id"]].items(), f"Changed observation: {p['id']}")
    if source:
        for o in result["orders"]:
            path = (source / o["source"]).resolve()
            require(path.is_relative_to(source.resolve()), "Unexpected input path")
            require(
                hashlib.sha256(path.read_bytes()).hexdigest() == o["sha256"], f"Changed file: {path}"
            )
    units = load("observations.json")
    require(
        Counter(pid for row in units.values() for pid in row["parts"]) == Counter(parts.keys()),
        "Incomplete or overlapping input units",
    )
    assignments = Counter()
    membership = defaultdict(list)
    for section in ("batches", "families", "reviews", "sequence"):
        require(result[section] == load(section + ".json"), "Inconsistent " + section)
    for key in ("families", "batches"):
        ids = set()
        for group in result[key]:
            gid = group["id"]
            require(gid not in ids, f"Repeated group {gid}")
            ids.add(gid)
            rows = [parts[k] for k in group["parts"]]
            orders = {p["order"] for p in rows}
            require(len(rows) == len(set(group["parts"])), f"Double counted: {gid}")
            require(sorted(orders) == group["orders"] and len(orders) == group["order_count"], gid)
            require(len(orders) / len(qty) == group["commonality"], gid)
            require(sum(qty[p["order"]] for p in rows) == group["quantity"], gid)
            if key == "families":
                require(all(p["family"] == group["name"] for p in rows), gid)
                assignments.update(group["parts"])
            else:
                require(len(orders) > 1, gid)
                if group["kind"] in ("geometry", "approved_spec"):
                    require(len({p["shape"] for p in rows}) == 1 and rows[0]["shape"], gid)
                    require(len({p["family"] for p in rows}) == 1, gid)
                    require(all(p["facts"] == rows[0]["facts"] for p in rows), gid)
                if group["kind"] == "approved_spec":
                    require(all(p["facts"]["approved_spec"] == group["label"] for p in rows), gid)
                for p in rows:
                    membership[p["id"]].append(gid)
    require(
        assignments == Counter(k for k, p in parts.items() if p["family"] != "待辨识"), "Family coverage"
    )
    require(Counter(b["part"] for b in result["bom"]) == Counter(parts.keys()), "BOM coverage")
    for b in result["bom"]:
        p = parts[b["part"]]
        require(b["order"] == p["order"] and b["quantity"] == qty[p["order"]], "BOM order mismatch")
        require(b["batches"] == membership[b["part"]], "Incorrect candidate link")
    for r in result["reviews"]:
        p = parts[r["part"]]
        if r["peer"]:
            q = parts[r["peer"]]
            require(p["family"] == q["family"] and p["order"] != q["order"], "Invalid comparison")
    print(
        f"OK: {len(qty)} orders, {len(parts)} occurrences, {len(units)} observations, "
        f"{len(result['families'])} families. Candidate counts:",
        dict(Counter(b["kind"] for b in result["batches"])),
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("run", type=Path)
    parser.add_argument("--source", type=Path)
    args = parser.parse_args()
    check(args.run, args.source)
