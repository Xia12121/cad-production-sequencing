"""Integration tests use a real STEP round trip and no external CAD files."""

import json
import unittest
from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory

import cadquery as cq

from manufacturing import cad


class BottleCADTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        tmp = TemporaryDirectory()
        cls.addClassCleanup(tmp.cleanup)
        cls.root = Path(tmp.name)
        cls.design = dict(
            id="trial-07",
            diameter=72,
            height=188,
            material="steel",
            target=63,
            neck=62.7,
            gasket=55,
            lid="straw",
            finish="matte",
            accessory="none",
        )
        cls.source = cls.root / "raw" / "bottle.step"
        cls.before = cad.build_and_measure(cls.design, cls.source)
        corrected = dict(cls.design, neck=63, gasket=63)
        cls.after = cad.build_and_measure(corrected, cls.root / "new.step")

    def test_measures_geometry_even_with_stale_metadata(self):
        stale = dict(self.design, neck=59, target=58, gasket=57)
        measured = cad.measure(stale, self.source)
        self.assertEqual(measured, self.before)
        self.assertEqual(measured["neck_mm"], 62.7)
        self.assertEqual(measured["gasket_mm"], 55)
        self.assertEqual(measured["lid_mm"], 63)
        self.assertEqual(measured["body_port_mm"], 63)
        self.assertEqual(measured["body_diameter_mm"], 72)
        self.assertEqual(measured["body_height_mm"], 188)
        self.assertTrue(measured["valid"])
        self.assertEqual(measured["solid_count"], len(measured["components"]))
        self.assertEqual(json.loads(json.dumps(measured, allow_nan=False)), measured)

    def test_only_the_two_approved_parts_change(self):
        self.assertEqual(self.after["neck_mm"], 63)
        self.assertEqual(self.after["gasket_mm"], 63)
        self.assertAlmostEqual(self.after["neck_to_lid_radial_gap_mm"], 0.35)
        self.assertAlmostEqual(self.after["gasket_to_lid_radial_gap_mm"], 0.45)
        cad.verify_change(self.before, self.after, {"neck", "gasket"})
        for missing in ["neck", "gasket"]:
            with self.subTest(missing=missing), self.assertRaisesRegex(ValueError, missing):
                cad.verify_change(self.before, self.after, {"neck", "gasket"} - {missing})

    def test_refuses_unrelated_change_or_missing_component(self):
        changed = deepcopy(self.after)
        body = next(c for c in changed["components"] if c["role"] == "body")
        body["fingerprint"] = "changed"
        with self.assertRaisesRegex(ValueError, "body"):
            cad.verify_change(self.before, changed, {"neck", "gasket"})
        changed["components"].remove(body)
        with self.assertRaisesRegex(ValueError, "inventory"):
            cad.verify_change(self.before, changed, {"neck", "gasket"})
        with self.assertRaisesRegex(ValueError, "Only"):
            cad.verify_change(self.before, self.after, {"body"})

    def test_edit_permission_does_not_cover_color_or_duplicate_parts(self):
        changed = deepcopy(self.after)
        neck = next(c for c in changed["components"] if c["role"] == "neck")
        neck["rgba"] = [0.0, 1.0, 0.0, 1.0]
        with self.assertRaisesRegex(ValueError, "color"):
            cad.verify_change(self.before, changed, {"neck", "gasket"})
        changed["components"].append(neck)
        with self.assertRaisesRegex(ValueError, "inventory"):
            cad.verify_change(self.before, changed, {"neck", "gasket"})

    def test_rejects_missing_parts_and_wrong_body_dimensions(self):
        with self.assertRaisesRegex(ValueError, "Missing STEP components"):
            cad.measure(dict(self.design, accessory="sleeve"), self.source)
        with self.assertRaisesRegex(ValueError, "body diameter"):
            cad.measure(dict(self.design, diameter=75), self.source)

    def test_never_overwrites_input_or_publishes_failed_edit(self):
        original = self.source.read_bytes()
        with self.assertRaises(FileExistsError):
            cad.build_and_measure(self.design, self.source)
        self.assertEqual(self.source.read_bytes(), original)
        output = self.root / "bad.step"
        with self.assertRaisesRegex(ValueError, "dimension"):
            cad.build_and_measure(dict(self.design, neck=float("nan")), output)
        self.assertFalse(output.exists())


class CrossPlatformTests(unittest.TestCase):
    def test_legacy_flip_lid_matches_native_regeneration(self):
        # The original STEP was produced on macOS. Linux integrates the
        # unedited lid splines slightly differently after re-generation.
        fixtures = Path(__file__).resolve().parents[1] / "examples"
        dataset = json.loads((fixtures / "from_step.json").read_text())
        original = next(p for p in dataset["products"] if p["id"] == "C")
        source = fixtures / original["source_step"]
        before = cad.measure(original, source)
        with TemporaryDirectory() as tmp:
            revised = dict(original, neck=original["target"])
            after = cad.build_and_measure(revised, Path(tmp) / "C.step")
            self.assertEqual((before["neck_mm"], after["neck_mm"]), (62.7, 63))
            cad.verify_change(before, after, {"neck"})

    def test_bidirectional_cut_rejects_real_geometry_changes(self):
        part = cq.Workplane("XY").box(10, 15, 30).val()
        larger = cq.Workplane("XY").box(10, 15.0001, 30).val()
        moved = part.translate((0.001, 0, 0))
        self.assertTrue(cad._same_volume(part, part))
        self.assertFalse(cad._same_volume(part, larger))
        self.assertFalse(cad._same_volume(larger, part))
        self.assertFalse(cad._same_volume(part, moved))


if __name__ == "__main__":
    unittest.main()
