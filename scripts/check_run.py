"""Verify a planned run offline using its on-disk evidence and an independent replay."""

import csv
import json
import sqlite3
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from manufacturing import cad, families, planning, schema  # noqa: E402


def require(ok, message):
    if not ok:
        raise ValueError(message)


def check(folder):
    def read(name):
        return json.loads((folder / name).read_text())

    meta = read("status.json")
    require(meta["status"] == "planned", "Run was not planned")
    initial, cfg = schema.load(folder / "input.json")
    revised, cfg2 = schema.load(folder / "refined.json")
    require(cfg == cfg2 and len(initial) == len(revised), "Inputs changed")
    changes = {r["id"]: r for r in meta["changes"]}
    require(meta["changes"] == read("refinement.json")["changes"], "Repair log changed")
    observations = {}
    final = {}
    for p, q in zip(initial, revised, strict=True):
        pid = p["id"]
        a = cad.measure(p, folder / p["source_step"])
        b = cad.measure(q, folder / q["source_step"])
        families.check_source(p, a)
        families.check_source(q, b)
        observations[pid] = a
        final[pid] = b
        require(not families.deviations(q, b, cfg["tolerance_mm"]), f"{pid}: unresolved fit")
        changed = {k for k in p if k != "source_step" and q.get(k) != p[k]}
        require((pid in changes) == bool(changed) and len(changed) <= 1, f"{pid}: edit mismatch")
        if changed:
            r = changes[pid]
            k = r["field"]
            require(
                changed == {k} and p[k] == r["before_mm"] and q[k] == r["after_mm"] == p["target"], pid
            )
        cad.verify_change(a, b, changed)
        print(
            f"{pid}  neck {a['neck_mm']:g} -> {b['neck_mm']:g} mm  |  {b['solid_count']} solids",
            flush=True,
        )
    src = {p["id"]: p for p in initial}
    for pid, r in changes.items():
        evidence = families.evidence(pid, src, observations, cfg["tolerance_mm"])
        require(
            not evidence["blocked_by"] and r["reference_id"] in [a["id"] for a in evidence["peers"]],
            f"{pid}: invalid reference or constraint",
        )
    for stage, ps, ms in [("before", initial, observations), ("after", revised, final)]:
        require(
            read(f"families_{stage}.json") == families.groups(ps, ms, cfg["tolerance_mm"]),
            "Group mismatch",
        )
    replay = planning.plan(revised, cfg)
    require(read("plan.json") == replay and read("bom.json") == replay["bom"], "Plan or BOM changed")
    with (folder / "sequence.csv").open(encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)
        for x, y in zip(reader, replay["batches"], strict=True):
            require(
                all(
                    x[k] == ("|".join(y[k]) if k == "ids" else str(y[k]))
                    for k in (
                        "step",
                        "operation",
                        "spec",
                        "ids",
                        "quantity",
                        "setup_min",
                        "setup_cost_usd",
                    )
                ),
                "CSV mismatch",
            )
    db = sqlite3.connect((folder / "memory.sqlite").as_uri() + "?mode=ro", uri=True)
    try:
        require(db.execute("PRAGMA integrity_check").fetchone()[0] == "ok", "Bad SQLite file")
        require(
            db.execute("SELECT count(*) FROM models").fetchone()[0] == 2 * len(src), "Missing snapshots"
        )
    finally:
        db.close()
    print("PASS", replay["comparison"]["optimized"])


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit("Usage: .venv/bin/python scripts/check_run.py runs/<run>")
    check(Path(sys.argv[1]).resolve())
