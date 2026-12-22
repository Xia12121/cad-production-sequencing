"""Offline contract tests. No network, no inferred role is supplied by the application."""

import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import cadquery as cq

from manufacturing.deepseek import DeepSeek
from manufacturing.discovery import CLASSIFY, SYSTEM, classify, evidence_units, validate_groups
from manufacturing.discovery_plan import assemble, inventory, validate_plan
from manufacturing.existing import run_directory
from manufacturing.intake import check_facts, collect

PLAN = dict(reviews=[], batches=[], sequence=[dict(stage="核验", detail="按原图纸逐单核验")])


def grouped(ids, name="振动传感器"):
    return dict(families=[dict(name=name, basis="互相独立的观察", members=ids)], unknown=[])


class Stub:
    model = "test"

    def __init__(self, *answers):
        self.answers = iter(answers)
        self.calls = 0
        self.usage = {}
        self.messages = []

    def structured(self, messages):
        self.calls += 1
        self.messages.append(messages)
        return next(self.answers)


def silent(*args):
    pass


class DiscoveryTests(unittest.TestCase):
    def setUp(self):
        area = tempfile.TemporaryDirectory()
        self.addCleanup(area.cleanup)
        self.base = Path(area.name)
        self.src = self.base / "src"
        self.out = self.base / "result"
        self.src.mkdir()

    def scad(self, file="Alice.scad", text="module custom(q){cube([7, q, 3]);} custom(103.125);"):
        path = self.src / file
        path.parent.mkdir(exist_ok=True)
        path.write_text(text, encoding="utf8")
        return path

    def step(self, file, bore):
        shape = cq.Workplane("XY").circle(21.125).circle(bore).extrude(4.375).val()
        obj = cq.Assembly(name="unknown")
        obj.add(shape, name="misleadingrole")
        obj.add(shape.translate((0, 0, 13.25)), name="other")
        obj.export(str(self.src / file), exportType="STEP")

    def test_no_template_or_role_inference(self):
        self.step("personal-a.step", 17.25)
        self.step("personal-b.stp", 17.25)
        self.step("personal-c.stp", 16)
        with patch("manufacturing.schema.load", side_effect=AssertionError("template access")):
            data = collect(self.src)
        items = data["parts"]
        self.assertEqual(len(items), 6)
        self.assertEqual(len({p["shape"] for p in items}), 2)
        units = evidence_units(items)
        self.assertEqual(sum(len(group) for _, group in units.values()), 6)
        self.assertEqual(len(units), 2)
        stub = Stub(grouped(list(units)))
        classify(items, stub, silent, 2)
        payload = json.dumps(stub.messages)
        for secret in [
            "personal-",
            "misleadingrole",
            "source_reference",
            "role=",
            "gasket",
            "lid family",
        ]:
            self.assertNotIn(secret, payload)
        self.assertIn("4.375", payload)
        self.assertNotIn("63 mm", SYSTEM + CLASSIFY)
        self.assertEqual({p["family"] for p in items}, {"振动传感器"})
        self.assertTrue(all("role" not in p["evidence"] for p in items))
        self.assertEqual(items[1]["evidence"]["bbox_mm"][0][2], 13.25)
        report = assemble(data, Stub(PLAN), silent, 2)
        self.assertEqual(len(report["batches"]), 1)
        self.assertEqual(report["batches"][0]["quantity"], 4)
        self.assertEqual(report["families"][0]["order_count"], 3)
        self.assertTrue(report["reviews"])
        self.assertEqual(report["batches"][0]["kind"], "geometry")

    def test_exact_scad_coverage_and_no_file_names(self):
        original = self.scad()
        self.scad("client2/x.SCAD")
        content = original.read_bytes()
        client = Stub(grouped(["U1", "U1"]), grouped(["U1", "U2"]), PLAN)
        with patch("manufacturing.existing.DeepSeek", return_value=client):
            self.assertEqual(run_directory(self.src, self.out), 0)
        data = json.loads((self.out / "plan.json").read_text())
        self.assertEqual(client.calls, 3)
        self.assertEqual(data["families"][0]["name"], "振动传感器")
        self.assertEqual(data["batches"], [])
        self.assertEqual(len(data["bom"]), 2)
        self.assertEqual(original.read_bytes(), content)
        self.assertNotIn("Alice", str(client.messages))
        self.assertNotIn("client2", str(client.messages))
        self.assertIn("103.125", str(client.messages))
        self.assertTrue((self.out / "report.html").is_file())

    def test_unresolved_and_failure_closed(self):
        self.scad(text="cube(25);")
        data = collect(self.src)
        batch = {k: v for k, (v, _) in evidence_units(data["parts"]).items()}
        for invalid in [grouped(["U1"]), grouped(["U2"]), dict(families=[], unknown=[])]:
            with self.assertRaises(ValueError):
                validate_groups(invalid, batch)
        unknown = dict(families=[], unknown=["U1"])
        classify(data["parts"], Stub(unknown), silent, 2)
        report = assemble(data, Stub(PLAN), silent, 2)
        self.assertFalse(report["families"])
        self.assertEqual(report["reviews"][0]["part"], "P1")
        with patch("manufacturing.existing.DeepSeek", return_value=Stub({}, {}, {})):
            with self.assertRaisesRegex(RuntimeError, "Repeated invalid"):
                run_directory(self.src, self.out)
        self.assertFalse((self.out / "plan.json").exists())
        self.assertEqual(json.loads((self.out / "status.json").read_text())["status"], "failed")

    def test_inspection_without_key_and_invalid_source(self):
        self.scad()
        with patch.dict(os.environ, {"DEEPSEEK_API_KEY": ""}):
            run_directory(self.src, self.out, inspect_only=True)
            with self.assertRaisesRegex(RuntimeError, "DEEPSEEK_API_KEY"):
                run_directory(self.src, self.base / "absent")
        self.assertTrue((self.out / "observations.json").exists())
        self.assertFalse((self.out / "plan.json").exists())
        with self.assertRaises(ValueError):
            run_directory(self.src, self.src / "bad", inspect_only=True)
        (self.src / "alias.scad").symlink_to(self.src / "Alice.scad")
        with self.assertRaisesRegex(ValueError, "symlink"):
            collect(self.src)

    def test_same_data_different_model_decisions_change_groups(self):
        self.scad()
        self.scad("other.scad")
        data = collect(self.src)
        for answer, expected in [
            (grouped(["U1", "U2"]), 1),
            (
                dict(
                    families=grouped(["U1"])["families"] + grouped(["U2"], "可拆薄膜")["families"],
                    unknown=[],
                ),
                2,
            ),
        ]:
            classify(data["parts"], Stub(answer), silent, 1)
            self.assertEqual(len(inventory(data["parts"], {"O001": 1, "O002": 1})), expected)

    def test_facts_and_checked_spec(self):
        self.step("a.step", 17.25)
        self.step("b.step", 17.25)
        data = collect(self.src)
        facts = dict(material="A", interface="T", tolerance="C", approved_spec="EXAMPLE")
        file = self.base / "facts.json"
        file.write_text(
            json.dumps(
                {
                    o["source"]: dict(qty=3, sha256=o["sha256"], parts={"1": facts})
                    for o in data["orders"]
                }
            )
        )
        data = collect(self.src, file)
        for p in data["parts"]:
            p.update(family="test", basis="test")
        result = assemble(data, Stub(PLAN), silent, 1)
        approved = [b for b in result["batches"] if b["kind"] == "approved_spec"]
        self.assertEqual(len(approved), 1)
        self.assertEqual(approved[0]["quantity"], 6)
        self.assertEqual(result["families"][0]["quantity"], 12)
        self.assertEqual(result["families"][0]["commonality"], 1)
        data["parts"][0]["facts"]["material"] = "B"
        result = assemble(data, Stub(PLAN), silent, 1)
        self.assertFalse(any(b["kind"] == "approved_spec" for b in result["batches"]))
        with self.assertRaises(ValueError):
            validate_plan(
                PLAN | dict(batches=[dict(kind="stock", label="test", members=["F1"], reason="test")]),
                data["parts"],
                result["families"],
            )
        with self.assertRaises(ValueError):
            check_facts({"parts": {"1": facts}}, "bad", 2)

    def test_invalid_model_claims_do_not_produce_batches(self):
        self.scad()
        self.scad("d.scad")
        data = collect(self.src)
        classify(data["parts"], Stub(grouped(["U1", "U2"])), silent, 1)
        families = inventory(data["parts"], {"O001": 1, "O002": 1})
        for kind, members in [
            ("approved_spec", ["F1"]),
            ("geometry", ["F1"]),
            ("stock", ["P2"]),
            ("process", ["P1", "P2", "P2"]),
            ("stock", ["P1", "P777"]),
        ]:
            plan = PLAN | dict(batches=[dict(kind=kind, label="test", members=members, reason="test")])
            with self.assertRaises(ValueError):
                validate_plan(plan, data["parts"], families)
        for peer in ["P1", "P99"]:
            with self.assertRaises(ValueError):
                validate_plan(
                    PLAN | dict(reviews=[dict(part="P1", peer=peer, reason="test", action="test")]),
                    data["parts"],
                    families,
                )

    def test_no_secret_or_legacy_context(self):
        with patch.dict(os.environ, {"DEEPSEEK_API_KEY": "private_example"}):
            client = DeepSeek(discovery=True)
        self.assertFalse(client.history)
        with patch.object(
            client, "_post", return_value={"choices": [{"message": {"content": '{"a":0,"a":1}'}}]}
        ) as post:
            with self.assertRaises(ValueError):
                client.structured([])
        self.assertNotIn("private_example", str(post.call_args))
