"""Regression and refusal tests for the 100-order shoulder correction experiment."""

import csv
import json
import unittest
from collections import defaultdict
from dataclasses import replace
from pathlib import Path
from tempfile import TemporaryDirectory

from manufacturing.refinement import Assembly, references, regroup, same_place
from manufacturing.step_geometry import Piece
from scripts.refine_100 import FIXTURE, ORIGINAL, PARTS, generate, run

RECORDED = PARTS.parents[1] / "refinement100" / "cad"


class TestShoulderRefinement(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.policy = json.loads((FIXTURE / "spec.json").read_text())["policy"]
        cls.rows = defaultdict(list)
        with PARTS.open(newline="") as stream:
            for row in csv.DictReader(stream):
                cls.rows[row["order"]].append(row)
        cls.files = dict(zip(sorted(cls.rows), sorted(ORIGINAL.glob("*.step")), strict=True))
        cls.input = Assembly.read(FIXTURE / "before/O026.step", cls.rows["O026"])
        cls.output = Assembly.read(RECORDED / "after/O026.step", cls.rows["O026"])
        cls.peers = [Assembly.read(cls.files[o], cls.rows[o]) for o in ["O001", "O038", "O042", "O098"]]

    def test_replay_all_432_from_step(self):
        with TemporaryDirectory() as folder:
            out = Path(folder) / "run"
            report = run(out)
            self.assertEqual((report["orders"], report["parts"], len(report["changes"])), (100, 432, 8))
            self.assertEqual(report, json.loads((RECORDED / "report.json").read_text()))
            self.assertEqual((out / "before.csv").read_bytes(), (RECORDED / "before.csv").read_bytes())
            self.assertEqual((out / "after.csv").read_bytes(), PARTS.read_bytes())
            for change in report["changes"]:
                order = change["order"]
                with self.subTest(order=order):
                    self.assertTrue(change["verified"])
                    self.assertEqual(len(change["peers"]), 4)
                    self.assertEqual((change["before_land_mm"], change["after_land_mm"]), (1.6, 2))
                    original = Assembly.read(self.files[order], self.rows[order])
                    for path in [RECORDED, out]:
                        result = Assembly.read(path / "after" / f"{order}.step", self.rows[order])
                        for pid in original.pieces:
                            same_place(original.pieces[pid].solid, result.pieces[pid].solid, pid)

    def test_regenerate_and_measure_assembly(self):
        with TemporaryDirectory() as folder:
            target = Path(folder) / "trial"
            generate({"orders": ["O026"], "joint_od_offset_mm": -0.8}, self.files, self.rows, target)
            result = Assembly.read(target / "O026.step", self.rows["O026"])
            self.assertEqual(result.profile, self.input.profile)
        self.input.verify(self.output, 48.0)
        self.assertEqual((self.input.od, self.input.neck_od), (47.2, 48.0))
        self.assertEqual([p.part for p in references(self.input, self.peers, self.policy)],
                         ["P2", "P161", "P176", "P423"])
        self.assertEqual(references(self.output, self.peers, self.policy), [])

    def test_no_repair_without_permission_and_consensus(self):
        for override, msg in [({"locked_orders": ["O026"]}, "locked"), ({"editable": []}, "authorized")]:
            with self.subTest(msg=msg), self.assertRaisesRegex(ValueError, msg):
                references(self.input, self.peers, self.policy | override)
        with self.assertRaisesRegex(ValueError, "insufficient"):
            references(self.input, self.peers[:1], self.policy)
        with self.assertRaisesRegex(ValueError, "consensus"):
            references(replace(self.input, neck_od=48.2), self.peers, self.policy)

    def test_no_edit_for_small_permitted_difference(self):
        profile = self.input.profile.copy()
        profile[3] = [23.95, 201.0]
        borderline = replace(self.input, profile=profile)
        self.assertEqual(references(borderline, [], self.policy), [])
        self.assertFalse(borderline.conforms(self.policy | {"minimum_land_mm": 1.96}))

    def test_reject_displaced_lid_on_readback(self):
        lid = self.output.pieces["P107"].solid.translate((0, 0, 0.1))
        other = replace(self.output, pieces=self.output.pieces | {"P107": Piece(lid)})
        with self.assertRaisesRegex(ValueError, "P107"):
            self.input.verify(other, 48.0)

    def test_group_from_geometry_without_expected_assignment(self):
        # Withhold the selected body's original labels from both grouping passes.
        peer = self.peers[0]
        rows = [row for row in self.rows["O001"] if row["role"] == "Body"]
        rows.append({"order": "O026", "part": "P108", "role": "Body"})
        for trial, expected in [(self.input, ""), (self.output, "B002")]:
            grouped, _ = regroup(rows, {"O001": peer, "O026": trial}, {"P108"})
            self.assertEqual(grouped[-1]["batch"], expected)
