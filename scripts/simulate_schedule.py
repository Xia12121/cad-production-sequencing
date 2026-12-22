"""Recreate the film's two schedules from the recorded 100-design case, using only Python."""

import argparse
import csv
from collections import defaultdict
from pathlib import Path
from typing import NamedTuple

DATA = Path(__file__).resolve().parents[1] / "demo-data" / "cad100"
# Hypothetical setup minutes and minutes per piece, after engineering approval.
FABRICATION = {"Body": (4, 2), "Neck": (3, 1), "Seal": (2, 0.5), "Lid": (3, 1), "Sleeve": (2, 1)}
FINISHING = {"Engraving": 1, "Assembly and inspection": 2}


class Job(NamedTuple):
    station: str
    task: str
    start: float
    setup: int
    unit: float
    orders: tuple[str, ...]
    shape: str = ""
    parts: tuple[str, ...] = ()

    @property
    def finish(self):
        return self.start + self.setup + self.unit * len(self.orders)


def schedule(parts, batched):
    queues = {role: defaultdict(list) for role in FABRICATION}
    groups = {}
    seen = set()
    for p in sorted(parts, key=lambda row: row["order"]):
        role, part = p["role"], p["part"]
        task = (p["batch"] or part) if batched else part
        spec = role, p["shape"]
        if role not in queues or part in seen or groups.setdefault(task, spec) != spec:
            raise ValueError(f"Check role, part ID and batch compatibility for {part}")
        seen.add(part)
        # First insertion sets dispatch priority to the lowest order ID in this task.
        queues[role][task].append(p)

    ready = defaultdict(int)
    jobs = []
    for role, (setup, unit) in FABRICATION.items():
        available, previous = 0, None
        for task, members in queues[role].items():
            shape = members[0]["shape"]
            orders = tuple(p["order"] for p in members)
            ids = tuple(p["part"] for p in members)
            job = Job(role, task, available, 0 if shape == previous else setup, unit, orders, shape, ids)
            jobs.append(job)
            available, previous = job.finish, shape
            for order in orders:  # The entire lot leaves together.
                ready[order] = max(ready[order], available)

    free = dict.fromkeys(FINISHING, 0)
    for order in sorted(ready, key=lambda key: (ready[key], key)):
        earliest = ready[order]
        for station, minutes in FINISHING.items():
            job = Job(station, order, max(earliest, free[station]), 0, minutes, (order,))
            jobs.append(job)
            earliest = free[station] = job.finish
    return jobs


def clock(minutes):
    hours, seconds = divmod(int(minutes * 60), 3600)
    return f"{8 + hours:02d}:{seconds // 60:02d}" + (":30" if seconds % 60 else "")


def write_csv(path, jobs):
    with path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f, lineterminator="\n")
        writer.writerow(["station", "task", "start", "setup_min", "run_start", "finish",
                         "unit_min", "quantity", "shape", "orders", "parts"])
        for j in jobs:
            writer.writerow([j.station, j.task, clock(j.start), j.setup, clock(j.start + j.setup),
                             clock(j.finish), j.unit, len(j.orders), j.shape,
                             " ".join(j.orders), " ".join(j.parts)])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=Path("runs/cad100"), help="Output directory")
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    with (DATA / "parts.csv").open(newline="", encoding="utf-8") as f:
        parts = list(csv.DictReader(f))
    for name in ("individual", "batched"):
        jobs = schedule(parts, batched=name == "batched")
        path = args.out / f"{name}.csv"
        write_csv(path, jobs)
        done = [j.finish for j in jobs if j.station == "Assembly and inspection"]
        print(f"{path} | {sum(j.setup > 0 for j in jobs)} setups | "
              f"first {clock(min(done))} | last {clock(max(done))}")


if __name__ == "__main__":
    main()
