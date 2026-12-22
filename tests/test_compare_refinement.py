"""Check traceability and the two separate contrasts in the 100-order film."""

import csv
import json
import tempfile
import unittest
from pathlib import Path
from shutil import copyfile

from scripts.compare_refinement import RECORDED, compare, inputs
from scripts.simulate_schedule import DATA


class TestComparison(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.out = Path(tmp.name)
        self.cad = RECORDED / "cad"

    def test_all_four_schedules(self):
        summary = compare(self.cad, self.out)
        self.assertEqual(summary["minutes_saved_by_refinement"], {"individual": 8, "batched": 32})
        self.assertTrue(summary["before_is_hypothetical"])
        self.assertEqual(summary["verified_repairs"], 8)
        before, after = summary["scenarios"].values()
        for row, jobs, setups, end in [
            (before["batched"], 97, 44, "14:19"),
            (after["batched"], 89, 36, "13:47"),
            (before["individual"], 432, 97, "17:51"),
            (after["individual"], 432, 95, "17:43"),
        ]:
            self.assertEqual((row["fabrication_jobs"], row["body_setups"], row["last_complete"]),
                             (jobs, setups, end))
            self.assertEqual(row["body_run_min"], 200)
            self.assertEqual(row["body_setup_min"], 4 * setups)
        self.assertEqual(after["individual"]["elapsed_min"] - after["batched"]["elapsed_min"], 236)
        for name in ("individual.csv", "batched.csv"):
            self.assertEqual((self.out / "after" / name).read_bytes(), (DATA / name).read_bytes())
        for path in self.out.rglob("*"):
            if path.is_file():
                self.assertEqual(path.read_bytes(), (RECORDED / path.relative_to(self.out)).read_bytes())

    def test_order_effects_and_part_coverage(self):
        summary = compare(self.cad, self.out)
        self.assertEqual(summary["batched_order_completions"], {"earlier": 59, "unchanged": 11, "later": 30})
        with (self.out / "orders.csv").open() as f:
            orders = {r["order"]: r for r in csv.DictReader(f)}
        self.assertEqual(len(orders), 100)
        self.assertEqual(list(orders["O026"].values()),
                         ["O026", "P108", "P108", "B002", "11:32", "08:14", "11:39", "10:23", "76"])
        self.assertEqual(orders["O001"]["minutes_earlier"], "-2")
        with (DATA / "parts.csv").open() as f:
            expected = [(p["order"], p["part"]) for p in csv.DictReader(f)]
        for path in self.out.glob("*/*.csv"):
            with path.open() as f:
                actual = [(o, p) for j in csv.DictReader(f) if j["parts"]
                          for o, p in zip(j["orders"].split(), j["parts"].split())]
            self.assertCountEqual(expected, actual)

    def test_reject_unverified_or_unrelated_changes(self):
        for name in ("before.csv", "after.csv", "report.json"):
            copyfile(self.cad / name, self.out / name)
        report = json.loads((self.out / "report.json").read_text())
        change = report["changes"][0]
        for bad in ({"verified": False}, {"reference_part": "P3"}, {"after_mm": 100.0}):
            with self.subTest(bad), self.assertRaisesRegex(ValueError, "Unverified"):
                report["changes"][0] = change | bad
                (self.out / "report.json").write_text(json.dumps(report))
                inputs(self.out)
        copyfile(self.cad / "report.json", self.out / "report.json")
        path = self.out / "before.csv"
        path.write_text(path.read_text().replace("B003", "B999", 1))
        with self.assertRaisesRegex(ValueError, "outside"):
            inputs(self.out)
