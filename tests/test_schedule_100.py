import csv
import tempfile
import unittest
from collections import Counter, defaultdict
from itertools import zip_longest
from pathlib import Path

from scripts.simulate_schedule import DATA, schedule, write_csv


class TestFilmSchedule(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with (DATA / "parts.csv").open(newline="", encoding="utf-8") as f:
            cls.parts = list(csv.DictReader(f))

    def test_replay_matches_both_downloads(self):
        for name, tasks, setups, first, last in [
            ("batched", 289, 89, 17, 347),
            ("individual", 632, 402, 9, 583),
        ]:
            with self.subTest(policy=name), tempfile.TemporaryDirectory() as tmp:
                jobs = schedule(reversed(self.parts), batched=name == "batched")
                path = Path(tmp) / f"{name}.csv"
                write_csv(path, jobs)
                self.assertEqual(path.read_text(), (DATA / path.name).read_text())
                self.assertEqual(len(jobs), tasks)
                self.assertEqual(sum(j.setup > 0 for j in jobs), setups)
                done = [j.finish for j in jobs if j.station == "Assembly and inspection"]
                self.assertEqual((min(done), max(done)), (first, last))

    def test_capacity_and_order_traceability(self):
        expected = Counter((p["order"], p["part"]) for p in self.parts)
        self.assertEqual(len(expected), 432)
        for batched in (False, True):
            free, ready = defaultdict(int), defaultdict(int)
            actual, engraved, assembled = Counter(), {}, {}
            for j in schedule(self.parts, batched):
                self.assertGreaterEqual(j.start, free[j.station])
                free[j.station] = j.finish
                if j.parts:
                    for order, part in zip_longest(j.orders, j.parts):
                        actual[order, part] += 1
                        ready[order] = max(ready[order], j.finish)
                elif j.station == "Engraving":
                    self.assertGreaterEqual(j.start, ready[j.task])
                    engraved[j.task] = j.finish
                else:
                    self.assertGreaterEqual(j.start, engraved[j.task])
                    assembled[j.task] = j.finish
            self.assertEqual(len(free), 7)
            self.assertEqual(actual, expected)
            self.assertEqual(len(ready), 100)
            self.assertEqual(set(assembled), set(ready))
            if batched:
                self.assertEqual((ready["O001"], assembled["O001"]), (14, 17))
                self.assertEqual((engraved["O018"], assembled["O018"]), (81, 85))
                self.assertEqual((ready["O090"], assembled["O090"]), (344, 347))

    def test_invalid_batch_is_rejected(self):
        body = self.parts[1]
        for incompatible in (dict(role="Lid"), dict(shape="G999")):
            other = body | {"part": "P999", "order": "O002"} | incompatible
            with self.assertRaises(ValueError):
                schedule([body, other], batched=True)
