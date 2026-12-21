"""Fast policy tests. CAD round trips are covered separately in test_cad."""

import contextlib
import csv
import io
import json
import os
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from manufacturing import families, schema
from manufacturing.deepseek import DeepSeek
from manufacturing.report import export
from manufacturing.session import Session, run_rules

ROOT = Path(__file__).resolve().parents[1]
EXAMPLE = ROOT / "examples" / "bottles.json"


class FakeCAD:
    @staticmethod
    def build_and_measure(p, path):
        path.write_text(json.dumps(p))
        return dict(
            valid=True,
            solid_count=4,
            neck_mm=p["neck"],
            gasket_mm=p["gasket"],
            lid_mm=p["target"],
            body_port_mm=p["target"],
            body_height_mm=p["height"],
            body_diameter_mm=p["diameter"],
            neck_to_lid_radial_gap_mm=0.35,
            gasket_to_lid_radial_gap_mm=0.45,
            components=[],
        )

    @staticmethod
    def verify_change(before, after, allowed):
        if len(allowed) != 1:
            raise ValueError("Expected a single parameter")


class AgentTests(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.out = Path(tmp.name)
        self.ps, self.cfg = schema.load(EXAMPLE)
        self.p = self.ps[2]
        self.output = contextlib.redirect_stdout(io.StringIO())
        self.output.__enter__()
        self.addCleanup(self.output.__exit__, None, None, None)

    def session(self):
        s = Session(EXAMPLE, self.ps, self.cfg, self.out, FakeCAD)
        self.addCleanup(s.memory.db.close)
        return s

    def inspect(self, s):
        for tool in ("inspect_orders", "discover_families"):
            self.assertTrue(s.invoke(tool, {})["ok"])

    def test_complete_plan(self):
        s = self.session()
        run_rules(s)
        export(s, dict(model=None))
        self.assertEqual(s.stage, "planned")
        self.assertEqual(s.base["C"]["neck"], 62.7)
        self.assertEqual(s.current["C"]["neck"], 63)
        self.assertEqual(s.changes[0]["eligible_peers"], ["A", "B"])
        self.assertEqual(s.current["C"]["finish"], "powder")
        self.assertEqual(s.memory.db.execute("select count(*) from models").fetchone()[0], 10)
        self.assertEqual(len(s.plan["batches"]), 21)
        with (self.out / "sequence.csv").open(encoding="utf-8-sig") as f:
            rows = list(csv.DictReader(f))
        self.assertEqual([int(x["quantity"]) for x in rows if x["step"] == "3"], [300, 200])
        self.assertEqual(len([x for x in rows if x["step"] == "4"]), 5)
        self.assertEqual(sum(int(x["quantity"]) for x in rows if x["step"] == "7"), 500)
        self.assertTrue((self.out / "verified" / "C.step").exists())
        self.assertEqual(schema.load(self.out / "refined.json")[0][2]["neck"], 63)

    def test_no_unchecked_edits(self):
        s = self.session()
        args = dict(id="C", field="neck", value_mm=63, reference_id="A")
        self.assertFalse(s.invoke("plan_production", {})["ok"])
        self.inspect(s)
        self.assertFalse(s.invoke("repair_interface", args)["ok"])
        self.assertFalse(s.invoke("lookup_evidence", {"id": "../A"})["ok"])
        s.invoke("lookup_evidence", {"id": "C"})
        for override in [
            dict(value_mm=55),
            dict(value_mm=float("nan")),
            dict(reference_id="D"),
            dict(id="B"),
            dict(field="finish"),
            dict(output="/"),
            dict(reference_id="C"),
        ]:
            self.assertFalse(s.invoke("repair_interface", args | override)["ok"])
        self.assertFalse(s.invoke("run_command", {})["ok"])
        self.assertFalse(s.invoke("plan_production", {})["ok"])
        self.assertTrue(s.invoke("repair_interface", args)["ok"])
        self.assertFalse(s.invoke("repair_interface", args)["ok"])
        self.assertTrue(s.invoke("plan_production", {})["ok"])

    def test_locks_and_review_report(self):
        self.p["locked"] = ["neck"]
        s = self.session()
        self.inspect(s)
        s.invoke("lookup_evidence", {"id": "C"})
        self.assertNotIn("repair_interface", s.available())
        s.invoke("request_review", dict(id="C", reason="<script>hold</script>"))
        export(s, dict(model=None))
        self.assertEqual(s.stage, "review")
        self.assertNotIn("<script>", (self.out / "report.html").read_text())
        self.assertFalse((self.out / "plan.json").exists())
        self.assertFalse((self.out / "verified" / "C.step").exists())
        self.assertIn("customer_lock", s.reviews[0]["blocked_by"])

    def test_bad_peers_and_missing_permission(self):
        self.ps = self.ps[2:]
        self.p["auto_repair"] = []
        s = self.session()
        run_rules(s)
        self.assertIn("no_verified_platform_peer", s.reviews[0]["blocked_by"])
        self.assertIn("missing_edit_permission", s.reviews[0]["blocked_by"])

    def test_gasket_repair(self):
        self.p.update(neck=63, gasket=61)
        s = self.session()
        run_rules(s)
        self.assertEqual(s.changes[0]["field"], "gasket")
        self.assertEqual(s.current["C"]["gasket"], 63)

    def test_coupled_mismatch_requires_review(self):
        self.p["gasket"] = 62.7
        s = self.session()
        run_rules(s)
        self.assertIn("require_one_isolated_fault", s.reviews[0]["blocked_by"])
        self.assertIsNone(s.plan)

    def test_rollback_unchanged_source(self):
        s = self.session()
        with patch.object(FakeCAD, "verify_change", side_effect=ValueError("Unrelated change")):
            run_rules(s)
        self.assertIn("verification_failed", s.reviews[0]["blocked_by"])
        self.assertFalse((self.out / "verified" / "C.step").exists())
        self.assertEqual(s.current["C"]["neck"], 62.7)
        self.assertEqual(s.changes, [])

    def test_never_reuse_a_repaired_peer(self):
        self.ps[0]["neck"] = 62.85
        s = self.session()
        run_rules(s)
        self.assertEqual(len(s.changes), 2)
        self.assertEqual(s.evidence["C"]["peers"][0]["id"], "B")
        self.assertEqual(len(s.evidence["C"]["peers"]), 1)

    def test_radial_collision_beats_loose_tolerance(self):
        m = FakeCAD.build_and_measure(self.p, self.out / "sample")
        m.update(neck_mm=63.8, neck_to_lid_radial_gap_mm=-0.05)
        self.assertEqual(families.deviations(self.p, m, 1), ["neck"])

    def test_invalid_manifest(self):
        src = self.out / "bad.json"
        for k, v in [
            ("id", "../cad"),
            ("id", "A"),
            ("qty", True),
            ("target", float("inf")),
            ("locked", ["nek"]),
            ("auto_repair", ["height"]),
            ("source_step", "/etc/passwd"),
        ]:
            src.write_text(json.dumps(self.ps[:1] + [self.p | {k: v}]))
            with self.assertRaises(ValueError):
                schema.load(src)
        src.write_text('{"products":[],"products":[]}')
        with self.assertRaises(ValueError):
            schema.load(src)

    def test_deepseek_tool_loop_and_log_privacy(self):
        s = self.session()
        queue = [
            ("inspect_orders", {}),
            ("discover_families", {}),
            ("lookup_evidence", {"id": "C"}),
            ("repair_interface", dict(id="C", field="neck", value_mm=63, reference_id="B")),
            ("plan_production", {}),
        ]

        def reply(tools):
            name, args = queue.pop(0)
            self.assertIn(name, [t["function"]["name"] for t in tools])
            fn = {"name": name, "arguments": json.dumps(args)}
            msg = {
                "tool_calls": [{"id": "call", "function": fn, "type": "function"}],
                "reasoning_content": "not_for_logs",
            }
            return {"choices": [{"message": msg}], "usage": {"total_tokens": 17}}

        with patch.dict(os.environ, DEEPSEEK_API_KEY="dummy-test-key"):
            client = DeepSeek()
        with patch.object(client, "_call", side_effect=reply):
            client.run(s, 5)
        self.assertEqual(client.usage["total_tokens"], 85)
        self.assertEqual(s.stage, "planned")
        self.assertNotIn("not_for_logs", json.dumps(client.history))
        self.assertNotIn("dummy-test-key", (self.out / "trace.jsonl").read_text())

    def test_no_automatic_fallback(self):
        with patch.dict(os.environ, DEEPSEEK_API_KEY=""):
            with self.assertRaises(RuntimeError):
                DeepSeek()
        with patch.dict(os.environ, DEEPSEEK_API_KEY="dummy-test-key"):
            client = DeepSeek()
        s = self.session()
        with patch.object(client, "_call", return_value={"choices": [{"message": {"content": "text"}}]}):
            with self.assertRaisesRegex(RuntimeError, "round budget"):
                client.run(s, 1)
        self.assertIsNone(s.plan)

    def test_valid_no_edits_and_feedback(self):
        self.ps, self.cfg = schema.load(ROOT / "examples" / "feedback.json")
        s = self.session()
        run_rules(s)
        self.assertTrue(s.plan["suggestions"])
        self.assertEqual(s.current["F"]["target"], 64)
        self.assertEqual(s.changes, [])
